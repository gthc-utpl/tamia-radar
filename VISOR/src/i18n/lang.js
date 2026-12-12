/* Idioma de la interfaz: 'es' (por defecto) o 'en'.
   Prioridad: parámetro de URL ?lang= (no se guarda) > localStorage > 'es'. */
export const LANGS = ['es', 'en']
export const DEFAULT_LANG = 'es'
export const LANG_STORAGE_KEY = 'tamia.lang'

const isLang = (v) => LANGS.includes(v)

export function getInitialLang() {
  try {
    const fromUrl = new URLSearchParams(window.location.search).get('lang')
    if (isLang(fromUrl)) return fromUrl
  } catch {
    /* sin window/URL: se sigue con localStorage */
  }
  try {
    const stored = window.localStorage.getItem(LANG_STORAGE_KEY)
    if (isLang(stored)) return stored
  } catch {
    /* localStorage no disponible */
  }
  return DEFAULT_LANG
}

export function saveLang(lang) {
  try {
    window.localStorage.setItem(LANG_STORAGE_KEY, lang)
  } catch {
    /* localStorage no disponible (modo privado, almacenamiento bloqueado) */
  }
}
