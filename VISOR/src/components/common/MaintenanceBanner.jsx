import { useState, useEffect, useRef } from 'react'
import useStore from '../../store/useStore'
import { getFreshness } from '../../utils/freshness'
import { RADARS } from '../../config/radars'
import { useT } from '../../i18n'

export default function MaintenanceBanner() {
  const latestRecords = useStore((s) => s.latestRecords)
  const animationActive = useStore((s) => s.animationActive)
  const [dismissed, setDismissed] = useState(false)
  const t = useT()
  const prevBothOffline = useRef(false)

  const bothOffline = Object.keys(RADARS).every((id) => {
    const f = getFreshness(latestRecords[id]?.timestamp)
    return f === 'no-data' || f === 'offline'
  })

  // Reset dismissed when radars come back, so banner shows again if they go offline again
  useEffect(() => {
    if (!bothOffline && prevBothOffline.current) {
      setDismissed(false)
    }
    prevBothOffline.current = bothOffline
  }, [bothOffline])

  if (!bothOffline || dismissed || animationActive) return null

  return (
    <div
      className="absolute inset-0 z-[1002] flex items-center justify-center pointer-events-none"
      aria-live="assertive"
    >
      <div className="pointer-events-auto mx-4 w-full max-w-md rounded-lg shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between bg-[#1e478e] px-4 py-2.5">
          <div className="flex items-center gap-2">
            <i className="fas fa-exclamation-triangle text-amber-300 text-sm" />
            <span className="text-white font-semibold text-sm">
              {t('banner.title')}
            </span>
          </div>
          <button
            onClick={() => setDismissed(true)}
            aria-label={t('banner.close')}
            className="text-white/70 hover:text-white transition-colors focus:outline-none focus:ring-2 focus:ring-white/50 rounded"
          >
            <i className="fas fa-times text-sm" />
          </button>
        </div>

        {/* Body */}
        <div className="bg-white px-5 py-4">
          <p className="text-gray-700 text-sm leading-relaxed text-justify">
            {t('banner.body1')}<strong>GUAXX (Celica)</strong>{t('banner.body2')}
            <strong>LOXX (Loja)</strong>{t('banner.body3')}
          </p>
        </div>
      </div>
    </div>
  )
}
