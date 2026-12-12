import { useEffect, useRef } from 'react'
import { useMap } from 'react-leaflet'
import L from 'leaflet'
import { calculateBounds } from '../../services/radarService'
import { getFreshness } from '../../utils/freshness'

/* zIndex: orden de dibujo entre radares (el mayor queda encima en el solape) */
export default function RadarOverlay({ record, radarId, opacity, visible, isLive, zIndex = 1 }) {
  const map = useMap()
  const overlayRef = useRef(null)
  const prevUrlRef = useRef(null)

  useEffect(() => {
    return () => {
      if (overlayRef.current) {
        map.removeLayer(overlayRef.current)
        overlayRef.current = null
      }
    }
  }, [map])

  useEffect(() => {
    const freshness = record ? getFreshness(record.timestamp) : 'no-data'
    const shouldHide = !record || !visible || (isLive && freshness === 'offline')

    if (shouldHide) {
      if (overlayRef.current) {
        map.removeLayer(overlayRef.current)
        overlayRef.current = null
        prevUrlRef.current = null
      }
      return
    }

    const bounds = calculateBounds(radarId, record)
    const effectiveOpacity = isLive && freshness === 'stale'
      ? (opacity * 0.6) / 100
      : opacity / 100

    if (overlayRef.current) {
      if (prevUrlRef.current !== record.url) {
        overlayRef.current.setUrl(record.url)
        prevUrlRef.current = record.url
      }
      overlayRef.current.setBounds(bounds)
      overlayRef.current.setOpacity(effectiveOpacity)
      overlayRef.current.setZIndex(zIndex)
    } else {
      overlayRef.current = L.imageOverlay(record.url, bounds, {
        opacity: effectiveOpacity,
        interactive: false,
        className: 'radar-overlay-image',
        zIndex,
      }).addTo(map)
      prevUrlRef.current = record.url
    }
  }, [record, radarId, visible, opacity, isLive, zIndex, map])

  return null
}
