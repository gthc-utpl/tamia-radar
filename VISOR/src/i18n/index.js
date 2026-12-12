import { useCallback } from 'react'
import useStore from '../store/useStore'
import es from './es'
import en from './en'

const DICTS = { es, en }

/* Locale para fechas y horas. 'en-GB' conserva el formato de 24 h y día-mes
   del español; la zona horaria (America/Guayaquil) la fija cada formateador. */
const LOCALES = { es: 'es-EC', en: 'en-GB' }

export function translate(lang, key, params) {
  const dict = DICTS[lang] || es
  let text = dict[key] ?? es[key] ?? key
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      text = text.split(`{${k}}`).join(String(v))
    }
  }
  return text
}

/* Para código fuera de componentes (toasts, formateadores): idioma actual */
export function t(key, params) {
  return translate(useStore.getState().lang, key, params)
}

export function getLocale(lang = useStore.getState().lang) {
  return LOCALES[lang] || LOCALES.es
}

/* Hook para componentes: se vuelve a renderizar al cambiar de idioma */
export function useT() {
  const lang = useStore((s) => s.lang)
  return useCallback((key, params) => translate(lang, key, params), [lang])
}
