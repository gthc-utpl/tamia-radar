# main.py - API central de TAMIA (tiempo real, V2.3)
# Incluye: WebSockets, filtro temporal, API Key y schemas Pydantic.
#
# Rutas (5):
#   POST /upload/{radar_id}   subida de un frame desde un nodo (cabecera X-Api-Key)
#   GET  /frames/{radar_id}   frames de las últimas N horas (hours_back, end_date)
#   GET  /radars              catálogo de radares
#   GET  /data/...            PNG almacenados (archivos estáticos)
#   WS   /ws/radar/updates    notificaciones NEW_RADAR_FRAME en tiempo real
# La documentación automática (/docs, /redoc, /openapi.json) está desactivada:
# esas rutas responden 404.
#
# V2.3: POST /upload es idempotente. Si ya existe un frame con el mismo
# (radar_id, timestamp_local, data_type), responde 201 {"status": "duplicate"}
# sin reescribir el archivo, sin insertar otra fila y sin notificar de nuevo.
#
# Variables de entorno (.env):
#   DATABASE_URL          conexión a PostgreSQL (ver database.py)
#   RADAR_API_KEY         clave compartida con los nodos (OBLIGATORIA)
#   RADAR_CORS_ORIGINS    orígenes permitidos para el visor, separados por comas
#                         (por defecto "*"; en producción, el dominio del visor)
#   RADAR_API_ACCESS_LOG  archivo del registro de accesos (por defecto
#                         access.log junto a este archivo)

from fastapi import (
    FastAPI,
    Depends,
    UploadFile,
    File,
    HTTPException,
    Form,
    WebSocket,
    WebSocketDisconnect,
    Header,
    Query,
    Request
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from pydantic import BaseModel
from typing import List, Optional
import json
import os
import shutil
from pathlib import Path

# Importar lógica de Base de Datos
from database import SessionLocal, engine
import models

# Asegurar carpetas de almacenamiento para las imágenes
UPLOAD_DIR = Path("data/radar")

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Crear tablas en DB si no existen
models.Base.metadata.create_all(bind=engine)

# API Key para proteger el endpoint de subida (configurar en .env)
API_KEY = os.getenv("RADAR_API_KEY")
if not API_KEY:
    raise RuntimeError("RADAR_API_KEY no está configurada — el servicio no puede iniciar")

app = FastAPI(
    title="TAMIA Central API - Real Time",
    version="2.3.0",
    root_path_in_servers=False,
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"detail": "Bad request"})

@app.get("/docs", include_in_schema=False)
@app.get("/redoc", include_in_schema=False)
@app.get("/openapi.json", include_in_schema=False)
def docs_disabled():
    raise HTTPException(status_code=404, detail="Documentación no disponible")

# Habilitar CORS para que el Visor React pueda consultar la API (solo GET).
# Orígenes desde RADAR_CORS_ORIGINS (separados por comas); por defecto "*".
CORS_ORIGINS = [o.strip() for o in os.getenv("RADAR_CORS_ORIGINS", "*").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)

LOG_FILE = os.getenv("RADAR_API_ACCESS_LOG") or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'access.log')

@app.middleware("http")
async def log_access(request: Request, call_next):
    response = await call_next(request)
    ip = request.headers.get("x-real-ip", request.client.host if request.client else "-")
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{datetime.now().isoformat()} | {ip} | {request.method} {request.url.path} | {response.status_code}\n")
    return response

# Servir imágenes de radar como archivos estáticos
app.mount("/data", StaticFiles(directory="data"), name="static_data")


# ============================================================================
# SCHEMAS PYDANTIC (para serialización correcta de respuestas)
# ============================================================================

class RadarOut(BaseModel):
    id: str
    name: str
    location: Optional[str] = None
    latitude: float
    longitude: float
    coverage_km: Optional[int] = None
    color_hex: Optional[str] = None
    is_active: bool = True

    class Config:
        from_attributes = True  # SQLAlchemy 2.x compatibility

class RadarFrameOut(BaseModel):
    id: int
    radar_id: str
    filename: str
    relative_path: str
    timestamp_local: datetime
    timestamp_utc: datetime
    size_bytes: Optional[int] = None
    data_type: str = "DBZH"
    bounds: Optional[list] = None
    center: Optional[list] = None

    class Config:
        from_attributes = True

# ============================================================================
# DEPENDENCIAS
# ============================================================================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_api_key(x_api_key: str = Header(...)):
    """Verifica que el request del radar Edge tenga la clave correcta."""
    if x_api_key != API_KEY:
        raise HTTPException(status_code=403, detail="API Key inválida")
    return x_api_key

# ============================================================================
# GESTOR DE CONEXIONES EN TIEMPO REAL (WEBSOCKETS)
# ============================================================================

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        """Acepta la conexión del Visor."""
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"Visor conectado. Total activos: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        """Elimina el Visor cuando se cierra la pestaña o pierde conexión."""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"Visor desconectado. Total activos: {len(self.active_connections)}")

    async def broadcast_new_frame(self, message: dict):
        """Envía una notificación JSON a todos los Visores conectados."""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        # Limpiar conexiones muertas
        for conn in disconnected:
            if conn in self.active_connections:
                self.active_connections.remove(conn)

manager = ConnectionManager()

@app.websocket("/ws/radar/updates")
async def websocket_updates_endpoint(websocket: WebSocket):
    """Endpoint al que el Visor React se conectará vía WS."""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# ============================================================================
# ENDPOINTS DE LOS RADARES (UPLOAD / EDGE-RADAR)
# ============================================================================

@app.post("/upload/{radar_id}", status_code=201)
async def upload_radar_frame(
    radar_id: str,
    file: UploadFile = File(...),
    metadata: str = Form(...),
    db: Session = Depends(get_db),
    api_key: str = Depends(verify_api_key)
):
    """
    Recibe un PNG y su metadata. Protegido por API Key.
    Notifica automáticamente a los Visores vía WebSocket.
    """
    # 1. Verificar si el radar existe
    radar = db.query(models.Radar).filter(models.Radar.id == radar_id).first()
    if not radar:
        raise HTTPException(status_code=404, detail="Radar no registrado")

    # 2. Parsear metadata
    try:
        info = json.loads(metadata)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Metadata JSON inválida")

    # 3. Extraer tipo de dato (Por defecto DBZH para compatibilidad hacia atrás)
    data_type = info.get('data_type', 'DBZH')

    # 4. Organizar archivo en disco físicamente
    ts_local = datetime.strptime(info['timestamp_local'], '%Y-%m-%d %H:%M:%S')
    year = ts_local.strftime('%Y')
    julian_day = ts_local.strftime('%j')

    # 4b. IDEMPOTENCIA: si el frame ya está registrado (reintento del nodo tras
    # un timeout cuya petición original sí llegó), no se reescribe el archivo,
    # no se inserta otra fila ni se notifica de nuevo. Se responde 201 porque
    # los uploaders desplegados solo aceptan 201 como éxito.
    # OJO: no añadir ningún await entre esta consulta y el commit; con un solo
    # worker eso es lo que impide que dos envíos simultáneos entren los dos.
    existente = db.query(models.RadarFrame).filter(
        models.RadarFrame.radar_id == radar_id,
        models.RadarFrame.timestamp_local == ts_local,
        models.RadarFrame.data_type == data_type,
    ).first()
    if existente:
        return {"status": "duplicate", "file": existente.filename}

    # NUEVA ESTRUCTURA: radar_id / data_type / year / julian_day
    save_path = UPLOAD_DIR / radar_id / data_type / year / julian_day
    save_path.mkdir(parents=True, exist_ok=True)
    
    file_location = save_path / file.filename
    with open(file_location, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # 5. Registrar en Base de Datos
    new_frame = models.RadarFrame(
        radar_id=radar_id,
        filename=file.filename,
        # La ruta relativa también incluye el data_type
        relative_path=f"radar/{radar_id}/{data_type}/{year}/{julian_day}/{file.filename}",
        timestamp_local=ts_local,
        timestamp_utc=datetime.strptime(info['timestamp_utc'], '%Y-%m-%d %H:%M:%S'),
        size_bytes=os.path.getsize(file_location),
        bounds=info.get('bounds'),
        center=info.get('center'),
        data_type=data_type
    )
    
    db.add(new_frame)
    db.commit()
    db.refresh(new_frame)

    # 5. NOTIFICACIÓN EN TIEMPO REAL
    await manager.broadcast_new_frame({
        "type": "NEW_RADAR_FRAME",
        "radar_id": radar_id,
        "radar_name": radar.name,
        "filename": new_frame.filename,
        "timestamp": new_frame.timestamp_local.strftime('%Y-%m-%d %H:%M:%S'),
        "url": f"/data/{new_frame.relative_path}",
        "bounds": new_frame.bounds
    })

    return {"status": "success", "file": file.filename}

# ============================================================================
# ENDPOINTS DEL VISOR (QUERY / REACT)
# ============================================================================

@app.get("/frames/{radar_id}", response_model=List[RadarFrameOut])
def get_recent_frames(
    radar_id: str,
    hours_back: int = Query(4, ge=1, le=72),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """Obtiene los frames de las últimas N horas con filtro temporal REAL."""
    if end_date:
        try:
            end_dt = datetime.fromisoformat(end_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Formato de end_date inválido")
    else:
        end_dt = datetime.now()

    cutoff = end_dt - timedelta(hours=hours_back)

    frames = db.query(models.RadarFrame) \
               .filter(models.RadarFrame.radar_id == radar_id) \
               .filter(models.RadarFrame.timestamp_local >= cutoff) \
               .filter(models.RadarFrame.timestamp_local <= end_dt) \
               .order_by(models.RadarFrame.timestamp_local.desc()) \
               .all()
    return frames

@app.get("/radars", response_model=List[RadarOut])
def get_system_radars(db: Session = Depends(get_db)):
    """Obtiene el catálogo de radares registrados."""
    return db.query(models.Radar).all()
