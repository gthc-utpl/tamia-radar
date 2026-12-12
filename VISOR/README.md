# Web viewer (React 19 + Vite + Leaflet)

Single-page application that overlays the georeferenced PNG frames of the LOXX
and GUAXX radars on an OpenStreetMap base map, with a reflectivity legend, a
settings panel and a temporal animation bar.

---

## Running

```bash
cd VISOR
npm install
cp .env.example .env          # VITE_API_BASE, VITE_ENABLE_WS
npm run dev                   # development
npm run build                 # production build -> dist/
```

| Variable | Meaning |
|----------|---------|
| `VITE_API_BASE` | Base URL of the central API (default `http://localhost:8000`). |
| `VITE_ENABLE_WS` | `true` enables the real-time WebSocket (`/ws/radar/updates`); otherwise the viewer refreshes by polling every 3 minutes. Polling stays active as a fallback when the WebSocket is on. |

`index.html` sets a Content-Security-Policy whose `img-src` / `connect-src`
list the production domain; add your API origin there when serving the viewer
against another API.

---

## Legend and product notes

- The legend shows reflectivity only: the 13-class bar of the Furuno WR110
  "v8" scale (8–70 dBZ, transparent below 8 dBZ) with its dBZ marks. The four
  rain-intensity categories are hidden by default; a small button shows or hides
  them and the choice is kept in `localStorage['tamia.legend.showRainCategories']`.
- The desktop legend names the product of each radar (LOXX: maximum of 5
  elevations, 4.6-min scan; GUAXX: 1 elevation, 5-min mean).
- The settings panel adds, under each radar, its product and the reference of
  its timestamp (LOXX: start of the scan; GUAXX: end of the scan).
- The texts come from the i18n keys `radar.product.*` / `radar.productShort.*`,
  referenced by `productNoteKey` / `productShortKey` in `src/config/radars.js`.

---

## Language (ES / EN)

The interface is available in Spanish (default) and English. An `ES | EN`
button in the header switches the language; the choice is stored in
`localStorage['tamia.lang']`. The URL parameter `?lang=en` / `?lang=es` takes
precedence and is not stored. Texts are in `src/i18n/es.js` and `src/i18n/en.js`
(same keys); dates and times use `es-EC` or `en-GB` (24 h) in the
`America/Guayaquil` time zone.
