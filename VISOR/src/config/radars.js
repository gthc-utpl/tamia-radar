export const RADARS = {
  guaxx: {
    id: 'guaxx',
    name: 'GUAXX',
    location: 'Celica',
    // Coordenadas UTM: 625225, 9553840 (EPSG:32717) → WGS84
    lat: -4.0333,
    lon: -79.8667,
    coverageKm: 100,
    dataPath: 'data/guaxx',
    color: 'rgba(255, 165, 0, 0.7)',
    colorHex: '#FFA500',
    scaleFactor: 1,
    zIndex: 201,
    resolution: '250m',
    frequency: '5 min',
    // Tipo de producto (clave i18n): PPI de una elevación, media de 5 min; hora = fin
    productNoteKey: 'radar.product.guaxx',
    productShortKey: 'radar.productShort.guaxx', // versión corta (leyenda)
  },
  loxx: {
    id: 'loxx',
    name: 'LOXX',
    location: 'Loja',
    // Coordenadas UTM: 705920, 9558850 (EPSG:32717) → WGS84
    // Corregido: antes era -3.98687, -79.14434 (desviado ~250m)
    lat: -3.989060,
    lon: -79.145308,
    coverageKm: 70.4,
    dataPath: 'data/loxx',
    color: 'rgba(30, 144, 255, 0.7)',
    colorHex: '#1E90FF',
    // scaleFactor removido (ahora los bounds vienen directos de la API)
    scaleFactor: 1,
    zIndex: 200,
    resolution: '250m',
    frequency: '5 min',
    // Tipo de producto (clave i18n): máximo de 5 elevaciones; hora = inicio
    productNoteKey: 'radar.product.loxx',
    productShortKey: 'radar.productShort.loxx', // versión corta (leyenda)
  },
}

export const MAP_CONFIG = {
  center: [-4.01, -79.5],
  defaultZoom: 9,
  minZoom: 7,
  maxZoom: 12,
}

export const ANIMATION_CONFIG = {
  periods: [
    { value: 1, label: '1h' },
    { value: 2, label: '2h' },
    { value: 4, label: '4h' },
  ],
  speeds: [
    { value: 0.5, label: '0.5x' },
    { value: 1, label: '1x' },
    { value: 2, label: '2x' },
    { value: 4, label: '4x' },
  ],
  defaultSpeed: 2,
  defaultPeriod: 4,
  batchSize: 10,
  frameTolerance: 10, // minutes
  maxCacheSize: 100,
  baseInterval: 1000, // ms at 1x speed
  autoRefreshInterval: 3 * 60 * 1000, // ms — auto-refresh during live animation
}

export const DBZ_LEGEND = [
  { range: '8-10', color: '#000080', description: 'Muy débil' },
  { range: '10-15', color: '#0000B4', description: 'Débil' },
  { range: '15-20', color: '#0060FF', description: 'Ligera' },
  { range: '20-25', color: '#00C8F0', description: 'Ligera-moderada' },
  { range: '25-30', color: '#00E0A0', description: 'Moderada baja' },
  { range: '30-35', color: '#00C800', description: 'Moderada' },
  { range: '35-40', color: '#80E000', description: 'Moderada-fuerte' },
  { range: '40-45', color: '#FFF000', description: 'Fuerte' },
  { range: '45-50', color: '#FFC000', description: 'Muy fuerte' },
  { range: '50-55', color: '#FF8000', description: 'Intensa' },
  { range: '55-60', color: '#FF3800', description: 'Muy intensa' },
  { range: '60-65', color: '#E00000', description: 'Extrema' },
  { range: '65-70', color: '#900000', description: 'Extrema / granizo' },
]


export const BASE_LAYERS = {
  osm: {
    name: 'OpenStreetMap',
    url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '&copy; OpenStreetMap contributors',
  },
  dark: {
    name: 'CartoDB Dark',
    url: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
    attribution: '&copy; CartoDB',
  },
  light: {
    name: 'CartoDB Positron',
    url: 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
    attribution: '&copy; CartoDB',
  },
}

export const RADAR_FRESHNESS = {
  freshMinutes: 15,
  staleMinutes: 60,
}
