# radar_edge_uploader_guaxx.py (V4 - cola ordenada)
# Monitorea archivos .nc4 del radar GUAXX (Celica), los procesa y los envía a la
# API central. Misma cola que el nodo LOXX, con el orden del ciclo
# procesar -> encolar -> vaciar.
#
# - API key y rutas desde un .env junto al script o desde variables de entorno
#   (RADAR_API_KEY, RADAR_API_URL, GUAXX_WATCH_DIR, GUAXX_PROCESSOR_SCRIPT,
#   GUAXX_OUTPUT_PNG). Sin clave, el servicio no arranca.
# - Archivos .nc4, vigilancia recursiva del árbol de salida de Rainview, marca
#   de tiempo desde el nombre (YYYYMMDDHHMM...), procesador generar_png_radar.py
#   llamado con --file <archivo detectado>, metadata radar_latest_metadata.json
#   (bounds, center, file) y respaldo de bounds fijos de GUAXX.
#
# Cola de reintentos persistente en disco (output/upload_retry_queue.json):
# 1. La cola se envía EN ORDEN cronológico y se detiene en el primer fallo de
#    red. Se guarda tras cada entrega.
# 2. El vaciado de la cola va DESPUÉS de generar el PNG: el frame nuevo se
#    encola detrás de los pendientes y se vacía la cola (un solo intento por
#    ciclo). También se vacía al arrancar y, si el ciclo no llega a subir
#    (archivo inestable, fallo o timeout del procesador), en el finally.
# 3. Un rechazo definitivo de la API (400/413/422 con JSON {"detail": ...})
#    descarta la entrada; otro rechazo repetido (p. ej. 500) MAX_INTENTOS_HTTP
#    veces la aparta a upload_dead_letter.json, salvo fallo general de la API.
# 4. Cola guardada de forma atómica (temporal + os.replace); cola ilegible
#    apartada a .ilegible_<fecha>; cola bloqueada por otro proceso: los frames
#    se retienen en memoria y se vuelcan detrás cuando se libera.
# 5. is_file_stable con tope de tiempo (no bucle infinito).
# 6. Registro en archivo con fecha y rotación (logs/uploader.log).
# 7. Instancia única con un mutex con nombre de Windows propio de GUAXX (en
#    otros sistemas operativos no se aplica).

import os
import sys
import json
import time
import shutil
import ctypes
import builtins
import logging
import subprocess
from logging.handlers import RotatingFileHandler
from pathlib import Path
from datetime import datetime, timedelta

import requests
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ============================================================================
# CARGA DE CONFIGURACIÓN DESDE .env (sin dependencias externas)
# ============================================================================

def load_env(env_path):
    """Carga pares CLAVE=VALOR de un archivo .env al entorno del proceso.
    No sobrescribe variables ya presentes en el entorno. Ignora comentarios
    (#) y líneas vacías. Sin dependencia de python-dotenv."""
    if not os.path.exists(env_path):
        return
    try:
        with open(env_path, 'r', encoding='utf-8') as f:
            for raw in f:
                line = raw.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, _, val = line.partition('=')
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except Exception as e:
        builtins.print(f"Advertencia: no se pudo leer {env_path}: {e}")


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
load_env(os.path.join(SCRIPT_DIR, '.env'))

# ============================================================================
# CONFIGURACIÓN DEL RADAR GUAXX (valores sensibles / de nodo vienen de .env)
# ============================================================================

# URL de la API Central (fijar RADAR_API_URL en .env para producción).
API_URL = os.environ.get('RADAR_API_URL', 'http://localhost:8000')

# Clave de seguridad: OBLIGATORIA vía .env / entorno. Sin valor por defecto.
API_KEY = os.environ.get('RADAR_API_KEY', '').strip()

RADAR_ID = 'guaxx'
# Carpeta que vigila el nodo (árbol de salida .nc4 de Rainview Analyzer).
# Fijar GUAXX_WATCH_DIR en .env; por defecto, ./data_in junto a este script.
WATCH_DIR = os.environ.get('GUAXX_WATCH_DIR') or os.path.join(SCRIPT_DIR, 'data_in')
PROCESSOR_SCRIPT = os.environ.get('GUAXX_PROCESSOR_SCRIPT', './generar_png_radar.py')
OUTPUT_PNG_PATH = os.environ.get('GUAXX_OUTPUT_PNG', r'./output/radar_latest.png')

# Directorio de salida del generador (radar_latest.png, PNG con timestamp y
# metadata JSON). La cola de reintentos y el dead-letter se guardan ahí mismo.
OUTPUT_DIR = os.path.dirname(os.path.abspath(OUTPUT_PNG_PATH))
METADATA_PATH = os.path.join(OUTPUT_DIR, 'radar_latest_metadata.json')
RETRY_QUEUE_PATH = os.path.join(OUTPUT_DIR, 'upload_retry_queue.json')
DEAD_LETTER_PATH = os.path.join(OUTPUT_DIR, 'upload_dead_letter.json')
LOG_PATH = os.environ.get('RADAR_UPLOADER_LOG') or os.path.join(SCRIPT_DIR, 'logs', 'uploader.log')
if not os.path.isabs(LOG_PATH):
    LOG_PATH = os.path.join(SCRIPT_DIR, LOG_PATH)

# Respuestas de la API que no tiene sentido reintentar (la entrada es inválida).
# Solo se descarta si el cuerpo es el JSON de error de la API ({"detail": ...}):
# un 400 vacío de nginx con el enlace degradado se reintenta.
HTTP_DESCARTAR = (400, 413, 422)
# Códigos que NO cuentan como rechazo de la entrada (enlace, clave, API caída
# o mal configurada): se reintentan sin límite.
HTTP_NO_CUENTA = (401, 403, 404, 408, 429, 502, 503, 504)
# Una entrada que la API rechaza con otro código (p. ej. 500) este número de
# veces (cuenta acumulada, guardada en la cola) se aparta a
# upload_dead_letter.json para no bloquear la cola, salvo que la entrada
# siguiente también falle: entonces el fallo es de la API y no se aparta nada.
MAX_INTENTOS_HTTP = 12             # ~1 h con un intento por ciclo de 5 min

# ============================================================================
# REGISTRO EN ARCHIVO (además de la salida estándar)
# ============================================================================

def _crear_logger():
    try:
        if os.path.dirname(LOG_PATH):
            os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        h = RotatingFileHandler(LOG_PATH, maxBytes=5 * 1024 * 1024,
                                backupCount=5, encoding='utf-8')
        h.setFormatter(logging.Formatter('%(asctime)s %(message)s',
                                         '%Y-%m-%d %H:%M:%S'))
        lg = logging.getLogger('uploader')
        lg.setLevel(logging.INFO)
        lg.addHandler(h)
        lg.propagate = False
        return lg
    except Exception as e:
        builtins.print(f"Advertencia: sin registro en archivo: {e}")
        return None


_LOG = _crear_logger()


def print(*args, **kwargs):
    """Igual que print, y además escribe la línea en el archivo de registro."""
    try:
        builtins.print(*args, **kwargs)
    except Exception:
        pass                       # sin consola (servicio): el archivo basta
    if _LOG is not None:
        texto = ' '.join(str(a) for a in args).strip()
        if texto and set(texto) != {'='}:
            _LOG.info(texto)

# Parámetros de detección
STABLE_CHECKS = 3
STABLE_INTERVAL_SEC = 1.0
STABLE_MAX_WAIT_SEC = 120          # tope: nunca esperar más de esto
FILE_EXT = '.nc4'
UPLOAD_TIMEOUT_SEC = 30
PROCESS_TIMEOUT_SEC = 300

# ============================================================================
# INSTANCIA ÚNICA (evita watchers duplicados/huérfanos si el gestor de
# servicios relanza el proceso sin que el anterior haya terminado realmente)
# ============================================================================

_SINGLE_INSTANCE_MUTEX_NAME = "Global\\RadarEdgeUploaderGuaxx_SingleInstance"
_ERROR_ALREADY_EXISTS = 183
_single_instance_mutex = None  # se mantiene vivo mientras dure el proceso


def ensure_single_instance():
    """Aborta el proceso si ya hay otra instancia viva (mutex de Windows).
    El mutex lo libera el SO automáticamente aunque el proceso muera/crashee,
    así que nunca queda bloqueado por un huérfano real. Solo en Windows."""
    global _single_instance_mutex
    if os.name != 'nt':
        return
    kernel32 = ctypes.windll.kernel32
    _single_instance_mutex = kernel32.CreateMutexW(None, False, _SINGLE_INSTANCE_MUTEX_NAME)
    if kernel32.GetLastError() == _ERROR_ALREADY_EXISTS:
        print("[FATAL] Ya hay una instancia de radar_edge_uploader_guaxx.py en ejecución. Abortando.")
        sys.exit(3)


# ============================================================================
# FUNCIONES AUXILIARES
# ============================================================================

def is_file_stable(path, checks=STABLE_CHECKS, interval=STABLE_INTERVAL_SEC,
                   max_wait=STABLE_MAX_WAIT_SEC):
    """
    Espera a que el tamaño del archivo sea estable 'checks' veces seguidas,
    con un TOPE de tiempo total (max_wait) para no bloquearse indefinidamente.
    """
    if not os.path.exists(path):
        return False
    try:
        prev = os.path.getsize(path)
    except OSError:
        return False

    stable_count = 0
    start = time.time()
    while stable_count < checks:
        if time.time() - start > max_wait:
            print(f"  Tope de espera ({max_wait}s) alcanzado sin estabilidad")
            return False
        time.sleep(interval)
        try:
            cur = os.path.getsize(path)
        except OSError:
            return False
        stable_count = stable_count + 1 if cur == prev else 0
        prev = cur
    return True


def snapshot_existing(root, ext):
    """Devuelve un set con los archivos existentes (para ignorarlos al inicio)."""
    try:
        return {os.path.join(root, f) for f in os.listdir(root)
                if f.lower().endswith(ext)}
    except FileNotFoundError:
        return set()

# ============================================================================
# CLASE PRINCIPAL DE MONITOREO
# ============================================================================

class RadarEdgeUploader(FileSystemEventHandler):
    def __init__(self, api_url, api_key, radar_id, processor_script, output_png, known_paths):
        self.api_url = api_url
        self.api_key = api_key
        self.radar_id = radar_id
        self.processor_script = processor_script
        self.output_png = output_png
        self.known = known_paths
        self.processing = False

    # ---- timestamps y metadata -------------------------------------------

    def get_timestamps(self, filename):
        """Extrae fecha y hora del nombre del archivo .nc4 (formato: YYYYMMDDHHMMdBuZ...)"""
        try:
            base = filename.split("dBuZ")[0]
            if len(base) >= 12:
                dt_utc = datetime(
                    int(base[:4]), int(base[4:6]), int(base[6:8]),
                    int(base[8:10]), int(base[10:12])
                )
                return dt_utc, dt_utc - timedelta(hours=5)
        except Exception:
            pass

        utc = datetime.utcnow()
        return utc, utc - timedelta(hours=5)

    def read_generated_metadata(self):
        """
        Lee bounds, center y nombre del PNG con timestamp desde el metadata JSON
        generado por generar_png_radar.py. Esto asegura que los bounds siempre
        coincidan con la imagen real.
        """
        try:
            if os.path.exists(METADATA_PATH):
                with open(METADATA_PATH, 'r') as f:
                    meta = json.load(f)
                return meta.get('bounds'), meta.get('center'), meta.get('file')
        except Exception as e:
            print(f"Advertencia: No se pudo leer metadata generado: {e}")

        # Fallback: bounds aproximados del radar GUAXX
        return [[-4.9333, -80.7667], [-3.1333, -78.9667]], [-4.0333, -79.8667], None

    # ---- cola de reintentos ----------------------------------------------

    def _load_queue(self):
        """Devuelve la lista de pendientes, o None si el archivo existe pero no
        se puede LEER ahora (otro proceso lo tiene abierto): en ese caso la cola
        no se toca y los frames nuevos se guardan en memoria (self._mem)."""
        if not hasattr(self, '_mem'):
            self._mem = []
        queue = None
        for _ in range(10):
            try:
                if not os.path.exists(RETRY_QUEUE_PATH):
                    queue = []
                    break
                with open(RETRY_QUEUE_PATH, 'r') as f:
                    queue = json.load(f)
                if not isinstance(queue, list):
                    raise ValueError("la cola no es una lista")
                break
            except ValueError as e:        # incluye JSON truncado o corrupto
                print(f"Advertencia: cola de reintentos ilegible: {e}")
                self._apartar_cola_ilegible()
                queue = []
                break
            except OSError:
                time.sleep(0.1)            # archivo bloqueado: reintentar
        if queue is None:
            print("Advertencia: cola bloqueada por otro proceso; no se toca")
            return None
        validas = [e for e in queue if isinstance(e, dict)
                   and isinstance(e.get('metadata'), dict)
                   and e.get('ts_filename')]
        if len(validas) != len(queue):
            print(f"Advertencia: {len(queue) - len(validas)} entrada(s) "
                  f"inválida(s) ignorada(s) en la cola")
        if self._mem:                      # frames retenidos en memoria
            if self._save_queue(validas + self._mem):
                validas = validas + self._mem
                self._mem = []
        return validas

    def _apartar_cola_ilegible(self):
        """Conserva una copia de la cola ilegible antes de que se sobrescriba."""
        try:
            destino = RETRY_QUEUE_PATH + datetime.now().strftime('.ilegible_%Y%m%d%H%M%S_%f')
            os.replace(RETRY_QUEUE_PATH, destino)
            print(f"  Cola ilegible apartada en {destino}")
        except Exception as e:
            print(f"Advertencia: no se pudo apartar la cola ilegible: {e}")

    def _save_queue(self, queue):
        """Guardado atómico: un corte a mitad de escritura no corrompe la cola.
        Devuelve True si la cola quedó escrita."""
        tmp = RETRY_QUEUE_PATH + '.tmp'
        try:
            os.makedirs(os.path.dirname(RETRY_QUEUE_PATH), exist_ok=True)
            with open(tmp, 'w') as f:
                json.dump(queue, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            for _ in range(10):
                try:
                    os.replace(tmp, RETRY_QUEUE_PATH)
                    return True
                except PermissionError:
                    time.sleep(0.1)    # otro proceso tiene la cola abierta
            with open(RETRY_QUEUE_PATH, 'w') as f:   # último recurso, no atómico
                json.dump(queue, f, indent=2)
            print("Advertencia: cola guardada sin reemplazo atómico")
            return True
        except Exception as e:
            print(f"Advertencia: no se pudo guardar la cola: {e}")
            return False

    def _enqueue(self, entry):
        queue = self._load_queue()
        if queue is None or not self._save_queue(queue + [entry]):
            self._mem.append(entry)
            print(f"  Frame retenido en memoria {entry.get('ts_filename')} "
                  f"({len(self._mem)} sin escribir)")
            return
        print(f"  Frame encolado {entry.get('ts_filename')} ({len(queue) + 1} pendiente(s))")

    def flush_queue(self):
        """Envía la cola EN ORDEN y se detiene en el primer fallo reintentable.
        Guarda tras cada entrada resuelta. Devuelve True si la cola quedó vacía."""
        queue = self._load_queue()
        if queue is None:
            return False                   # cola bloqueada: no se envía nada
        if not queue:
            return True
        print(f"Reintentando {len(queue)} subida(s) pendiente(s)...")
        while queue:
            entry = queue[0]
            png = entry.get('png_path')
            if not png or not os.path.exists(png):
                print(f"  Descartado (PNG ausente): {png}")
            else:
                res = self._post(png, entry['metadata'], entry['ts_filename'])
                if res == 'retry':
                    st = self._ultimo_status
                    if st is not None and st not in HTTP_NO_CUENTA:
                        entry['intentos_http'] = entry.get('intentos_http', 0) + 1
                    if entry.get('intentos_http', 0) < MAX_INTENTOS_HTTP:
                        self._save_queue(queue)
                        print(f"  Cola detenida: quedan {len(queue)} pendiente(s)")
                        return False   # se conserva esta entrada y las siguientes
                    # Límite alcanzado. Antes de apartarla se prueba la
                    # siguiente: si también falla, el problema es de la API
                    # (p. ej. base de datos caída), no de esta entrada.
                    prueba = self._probar_siguientes(queue)
                    if prueba is not True:
                        if prueba is False:        # las siguientes también fallan
                            entry['intentos_http'] = 0
                            print(f"  Fallo general de la API (HTTP {st}): no se aparta nada")
                        # prueba is None: no hay con qué comparar; se espera
                        self._save_queue(queue)
                        return False
                    print(f"  Apartada (HTTP {st} x{MAX_INTENTOS_HTTP}): {entry.get('ts_filename')}")
                    self._dead_letter(entry)
                if res == 'discard':
                    print(f"  Descartado (rechazo definitivo): {entry.get('ts_filename')}")
            queue.pop(0)
            self._save_queue(queue)
        print("  Cola vacía")
        return True

    def _probar_siguientes(self, queue, max_pruebas=3):
        """Con la cabeza en el límite de rechazos, prueba hasta max_pruebas
        entradas siguientes para distinguir una entrada mala de un fallo de la
        API. Devuelve True si alguna se resuelve (201 o rechazo definitivo; se
        quita de la cola), False si todas las probadas fallan, y None si no
        hay ninguna que probar. Las entradas sin PNG se descartan al pasar."""
        probadas = 0
        i = 1
        while i < len(queue) and probadas < max_pruebas:
            sig = queue[i]
            png = sig.get('png_path')
            if not png or not os.path.exists(png):
                print(f"  Descartado (PNG ausente): {png}")
                queue.pop(i)
                continue
            if sig.get('intentos_http', 0) > 0:
                i += 1                     # ya falló antes: se prueba una más nueva
                continue
            probadas += 1
            if self._post(png, sig['metadata'], sig['ts_filename']) != 'retry':
                queue.pop(i)
                return True
            st = self._ultimo_status
            if st is not None and st not in HTTP_NO_CUENTA:
                sig['intentos_http'] = sig.get('intentos_http', 0) + 1
            i += 1
        return False if probadas else None

    def _dead_letter(self, entry):
        """Aparta una entrada que la API rechaza una y otra vez (no se borra)."""
        try:
            dl = []
            if os.path.exists(DEAD_LETTER_PATH):
                with open(DEAD_LETTER_PATH) as f:
                    dl = json.load(f)
            if any(isinstance(d, dict) and d.get('ts_filename') == entry.get('ts_filename')
                   for d in dl):
                return                     # ya estaba apartada
            dl.append(entry)
            with open(DEAD_LETTER_PATH, 'w') as f:
                json.dump(dl, f, indent=2)
        except Exception as e:
            print(f"Advertencia: no se pudo apartar la entrada: {e}")

    # ---- subida -----------------------------------------------------------

    def _post(self, png_path, metadata, ts_filename):
        """POST del PNG + metadata. Devuelve 'ok' (201), 'discard' (rechazo
        definitivo de la API) o 'retry' (red, timeout o cualquier otro código)."""
        self._ultimo_status = None
        try:
            with open(png_path, 'rb') as f:
                files = {'file': (ts_filename, f, 'image/png')}
                data = {'metadata': json.dumps(metadata)}
                headers = {'X-Api-Key': self.api_key}
                print(f"Enviando {ts_filename} a {self.api_url}/upload/{self.radar_id}")
                r = requests.post(f"{self.api_url}/upload/{self.radar_id}",
                                  files=files, data=data, headers=headers,
                                  timeout=UPLOAD_TIMEOUT_SEC)
            if r.status_code == 201:
                print(f"[OK] Radar {self.radar_id.upper()} actualizado: {r.text[:100]}")
                return 'ok'
            self._ultimo_status = r.status_code
            print(f"[ERROR] API respondió: {r.status_code} - {r.text[:200]}")
            if r.status_code in HTTP_DESCARTAR:
                try:
                    cuerpo = r.json()
                except Exception:
                    cuerpo = None
                if isinstance(cuerpo, dict) and 'detail' in cuerpo:
                    return 'discard'       # rechazo de la API, no de un proxy
            return 'retry'
        except Exception as e:
            print(f"[ERROR] No se pudo conectar con la API: {e}")
            return 'retry'

    def upload_to_api(self, original_filename):
        """Arma metadata y sube; encola si falla. Sube el PNG con timestamp
        (estable), no el 'latest' que el siguiente frame sobrescribe."""
        dt_utc, dt_local = self.get_timestamps(original_filename)
        bounds, center, gen_file = self.read_generated_metadata()

        # Preferir el PNG con timestamp (estable frente a un nuevo frame)
        png_path = self.output_png
        if gen_file:
            candidate = os.path.join(OUTPUT_DIR, gen_file)
            if os.path.exists(candidate):
                png_path = candidate

        ts_filename = f"radar_{self.radar_id}_{dt_local.strftime('%Y%m%d%H%M%S')}.png"

        # Respaldo: si solo existe el 'latest', el siguiente ciclo lo
        # sobrescribe antes de que este frame salga de la cola. Se fija una
        # copia propia para que cada entrada conserve su imagen.
        if png_path == self.output_png:
            try:
                copia = os.path.join(OUTPUT_DIR, f"pendiente_{ts_filename}")
                shutil.copy2(self.output_png, copia)
                png_path = copia
            except Exception as e:
                print(f"Advertencia: no se pudo fijar copia del PNG: {e}")
        metadata = {
            "timestamp_utc": dt_utc.strftime('%Y-%m-%d %H:%M:%S'),
            "timestamp_local": dt_local.strftime('%Y-%m-%d %H:%M:%S'),
            "data_type": "DBZH",
            "bounds": bounds,
            "center": center,
        }

        entry = {'png_path': png_path, 'ts_filename': ts_filename,
                 'metadata': metadata}

        # Si hay pendientes, el frame nuevo va DETRÁS y se intenta vaciar la
        # cola: así el servidor recibe los frames en orden cronológico.
        cola = self._load_queue()          # None = bloqueada: tampoco se adelanta
        if cola is None or cola or self._mem:
            self._enqueue(entry)
            return self.flush_queue()      # el único intento de red del ciclo

        res = self._post(png_path, metadata, ts_filename)
        if res == 'ok':
            return True
        if res == 'retry':
            self._enqueue(entry)
        else:
            print(f"  Frame no encolado (rechazo definitivo): {ts_filename}")
        return False

    # ---- ciclo principal --------------------------------------------------

    def process_new_file(self, file_path):
        """Detección -> Estabilización -> Procesamiento -> Encolado/Envío"""
        if not file_path.lower().endswith(FILE_EXT) or file_path in self.known:
            return
        if self.processing:
            print(f"En proceso, saltando {os.path.basename(file_path)}")
            return

        self.processing = True
        subida_intentada = False
        try:
            print(f"\n{'='*60}")
            print(f"NUEVO DATO GUAXX: {os.path.basename(file_path)}")

            # La cola NO se vacía antes de procesar: sin enlace, ese intento
            # retrasaba la generación del PNG lo que tarda en fallar la
            # conexión. El único intento del ciclo va después (paso 3), con
            # el frame nuevo ya al final de la cola.

            # 1. Estabilidad (con tope de tiempo)
            print("Esperando estabilidad del archivo...")
            if not is_file_stable(file_path):
                print("Archivo no alcanzó estabilidad, saltando")
                return
            print("[OK] Archivo estable y listo para procesar")
            self.known.add(file_path)

            # 2. Generar PNG del archivo detectado
            print("Generando imagen de reflectividad...")
            res = subprocess.run(
                [sys.executable, self.processor_script, "--file", file_path],
                capture_output=True, text=True, timeout=PROCESS_TIMEOUT_SEC
            )
            if res.returncode == 0 and os.path.exists(self.output_png):
                # 3. Subir: si hay pendientes, el frame nuevo se encola detrás
                #    y la cola se envía en orden (un solo intento por ciclo)
                subida_intentada = True
                if self.upload_to_api(os.path.basename(file_path)):
                    print("PROCESADO Y ENVIADO exitosamente.")
            else:
                print(f"Error en procesamiento (código {res.returncode}):")
                if res.stderr:
                    print(res.stderr[-500:])
        except subprocess.TimeoutExpired:
            print("Timeout en procesamiento (>5 min)")
        except Exception as e:
            print(f"Error inesperado: {e}")
        finally:
            # Si este ciclo no llegó a subir (archivo inestable, fallo o
            # timeout del procesador), los pendientes se reintentan igual.
            if not subida_intentada:
                try:
                    self.flush_queue()
                except Exception as e:
                    print(f"Advertencia: fallo al vaciar la cola: {e}")
            self.processing = False
            print(f"{'='*60}\n")

    def on_created(self, event):
        if not event.is_directory:
            self.process_new_file(event.src_path)

    def on_moved(self, event):
        if not event.is_directory:
            self.process_new_file(event.dest_path)

# ============================================================================
# INICIO DEL SERVICIO EDGE
# ============================================================================

if __name__ == "__main__":
    ensure_single_instance()

    # Verificación de clave: sin API Key, no se arranca (evita usar un secreto
    # por defecto y evita subir datos con credenciales inválidas).
    if not API_KEY:
        print("[FATAL] Falta la API Key. Crea un archivo '.env' junto a este")
        print("        script (copia .env.example) con la línea:")
        print("            RADAR_API_KEY=<la_clave_real>")
        print("        o define la variable de entorno RADAR_API_KEY. Abortando.")
        sys.exit(1)

    print("GUAXX EDGE SERVICE V4 (cola ordenada) - RADAR GUAXX")
    print(f"Vigilando ruta: {WATCH_DIR}")
    print(f"API destino: {API_URL}")
    print(f"Cola de reintentos: {RETRY_QUEUE_PATH}")

    # Snapshot inicial: ignorar archivos preexistentes
    known = snapshot_existing(WATCH_DIR, FILE_EXT)
    if known:
        print(f"Ignorando {len(known)} archivo(s) preexistente(s)")

    handler = RadarEdgeUploader(API_URL, API_KEY, RADAR_ID, PROCESSOR_SCRIPT,
                                OUTPUT_PNG_PATH, known)
    # Reintentar pendientes al arrancar (un fallo aquí no debe tumbar el servicio)
    try:
        handler.flush_queue()
    except Exception as e:
        print(f"Advertencia: fallo al vaciar la cola en el arranque: {e}")

    observer = Observer()
    observer.schedule(handler, path=WATCH_DIR, recursive=True)
    observer.start()
    print("Esperando nuevos archivos .nc4...\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nDeteniendo sistema Edge...")
        observer.stop()
    observer.join()
