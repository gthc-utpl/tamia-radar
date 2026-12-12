import { RADAR_FRESHNESS } from '../config/radars'
import { t } from '../i18n'

export function getFreshness(timestamp, now = Date.now()) {
  if (!timestamp) return 'no-data'
  const ageMinutes = (now - new Date(timestamp).getTime()) / 60000
  if (ageMinutes < RADAR_FRESHNESS.freshMinutes) return 'fresh'
  if (ageMinutes < RADAR_FRESHNESS.staleMinutes) return 'stale'
  return 'offline'
}

export function formatAge(timestamp, now = Date.now()) {
  if (!timestamp) return null
  const diff = now - new Date(timestamp).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return t('age.now')
  if (mins < 60) return t('age.min', { m: mins })
  const hrs = Math.floor(mins / 60)
  const remainingMins = mins % 60
  if (hrs < 24) return remainingMins > 0 ? t('age.hm', { h: hrs, m: remainingMins }) : t('age.h', { h: hrs })
  return t('age.d', { d: Math.floor(hrs / 24) })
}
