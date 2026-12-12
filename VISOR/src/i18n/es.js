/* Textos de la interfaz en español (idioma por defecto).
   Deben coincidir exactamente con los textos originales del visor. */
const es = {
  // Documento
  'app.title': 'Visor Multiradar - UTPL',

  // Selector de idioma
  'lang.toggle': 'Cambiar idioma a inglés',

  // Cabecera
  'header.title': 'Sistema Multi-Radar Meteorológico',
  'header.subtitle': 'Observatorio de Clima - UTPL',
  'live.connected': 'En vivo',
  'live.connecting': 'Conectando…',
  'live.disconnected': 'Reconectando…',
  'live.error': 'Sin conexión',
  'status.noDataLower': 'sin datos',
  'status.noData': 'Sin datos',

  // Antigüedad del dato
  'age.now': 'ahora',
  'age.min': 'hace {m} min',
  'age.hm': 'hace {h}h {m}m',
  'age.h': 'hace {h}h',
  'age.d': 'hace {d}d',

  // Leyenda
  'legend.regionDesktop': 'Leyenda de reflectividad dBZ',
  'legend.regionMobile': 'Leyenda de intensidad dBZ',
  'legend.title': 'Reflectividad (dBZ)',
  'legend.axis': 'Factor de reflectividad (dBZ)',
  'legend.transparent': 'transparente',
  'legend.showRain': 'Mostrar categorías de lluvia',
  'legend.hideRain': 'Ocultar categorías de lluvia',
  'legend.show': 'Mostrar leyenda',
  'legend.minimize': 'Minimizar leyenda',
  'legend.scaleTapCategories': 'Escala de reflectividad; tocar para ver nombres de categoría',
  'legend.scaleTapNote': 'Escala de reflectividad; tocar para ver la nota de umbral',
  'legend.cat.veryHeavy.l1': 'Lluvia',
  'legend.cat.veryHeavy.l2': 'muy fuerte',
  'legend.cat.heavy.l1': 'Lluvia',
  'legend.cat.heavy.l2': 'fuerte',
  'legend.cat.moderate.l1': 'Lluvia',
  'legend.cat.moderate.l2': 'moderada',
  'legend.cat.light.l1': 'Lluvia',
  'legend.cat.light.l2': 'ligera',

  // Barra de animación
  'anim.region': 'Controles de animación',
  'anim.preloading': 'Precargando {loaded}/{total}',
  'anim.loading': 'Cargando…',
  'anim.first': 'Primer frame',
  'anim.prev': 'Anterior',
  'anim.pause': 'Pausar',
  'anim.play': 'Reproducir',
  'anim.next': 'Siguiente',
  'anim.last': 'Último frame',
  'anim.speed': 'Velocidad',
  'anim.period': 'Intervalo',
  'anim.liveModeAuto': 'Modo en vivo — auto-actualización activa',
  'anim.liveMode': 'Modo en vivo',
  'anim.backToLive': 'Volver a tiempo real',
  'anim.live': 'En vivo',
  'anim.date': 'Fecha',
  'anim.dateInputTitle': 'Fecha final — se cargarán {period}h previas',
  'anim.loadTitle': 'Cargar {period}h previas a la fecha seleccionada',
  'anim.load': 'Cargar',
  'anim.fewerOptions': 'Menos opciones',
  'anim.moreOptions': 'Más opciones',
  'anim.errSelectDate': 'Seleccione una fecha y hora.',
  'anim.errFutureDate': 'La fecha no puede ser futura.',
  'anim.warnOldData': 'Datos antiguos (>30 días) podrían no estar disponibles.',
  'timeline.label': 'Línea de tiempo',

  // Botones flotantes
  'fab.animOn': 'Activar animación',
  'fab.animOff': 'Desactivar animación',
  'fab.refresh': 'Actualizar datos',
  'fab.location': 'Mi ubicación',
  'fab.settings': 'Configuración',

  // Panel lateral
  'sidebar.region': 'Panel de configuración',
  'sidebar.title': 'Configuración',
  'sidebar.close': 'Cerrar (Esc)',
  'sidebar.radars': 'Radares',
  'sidebar.display': 'Visualización',
  'sidebar.markers': 'Marcadores',
  'sidebar.coverageFill': 'Relleno cobertura',
  'sidebar.opacity': 'Opacidad',
  'sidebar.opacityAria': 'Opacidad: {value}%',
  'sidebar.onTop': 'Encima en el solape',
  'sidebar.onTopTitle': 'Dibujar {radar} encima del otro radar',
  // Estado de cada radar durante la animación (frame mostrado)
  'sidebar.frameShown': 'frame mostrado: {date}, {time} LT',
  'sidebar.noFrameNow': 'sin dato en este instante',
  'sidebar.baseMap': 'Mapa base',
  'sidebar.techInfo': 'Información técnica',

  // Datos técnicos del radar (panel y popups)
  'radar.coverage': 'Cobertura',
  'radar.resolution': 'Resolución',
  'radar.update': 'Actualización',
  'radar.coords': 'Coords',
  // Tipo de producto de cada capa (nota bajo el nombre del radar en el panel)
  // \u00a0 = espacio duro: «hora = inicio del barrido» no se parte entre líneas
  'radar.product.loxx': 'Máximo de 5 elevaciones · hora\u00a0=\u00a0inicio\u00a0del\u00a0barrido',
  'radar.product.guaxx': 'Una elevación, media de 5 min · hora\u00a0=\u00a0fin\u00a0del\u00a0barrido',
  // Versión corta para la leyenda
  'radar.productShort.loxx': 'máx. de 5 elevaciones, barrido\u00a04.6\u00a0min',
  'radar.productShort.guaxx': '1 elevación, media\u00a05\u00a0min',

  // Aviso de radares fuera de servicio
  'banner.title': 'Mensaje de clima.utpl.edu.ec',
  'banner.close': 'Cerrar aviso',
  'banner.body1': 'Los radares meteorológicos ',
  'banner.body2': ' y ',
  'banner.body3': ' no están transmitiendo información en este momento. Es posible que los equipos se encuentren en proceso de mantenimiento o presenten una interrupción temporal en la señal. El visor actualizará los datos automáticamente cuando se restablezca la transmisión. Agradecemos tu interés en el monitoreo meteorológico de la UTPL.',

  // Notificaciones y mensajes de carga
  'toast.close': 'Cerrar notificación',
  'toast.dataUpdated': 'Datos actualizados',
  'load.latest': 'Cargando datos más recientes...',
  'load.noRecent': 'No se encontraron datos recientes',
  'load.error': 'Error al cargar datos: ',
  'load.animation': 'Cargando datos para animación...',
  'load.noPeriodData': 'No hay datos disponibles para el periodo seleccionado',
  'load.preloadImages': 'Precargando imágenes...',
  'load.framesLoaded': '{count} frames cargados correctamente',
  'load.animError': 'Error al cargar animación: ',
  'load.refreshError': 'Error al actualizar frames: ',
  'geo.unavailable': 'Geolocalización no disponible en este navegador',
  'geo.error': 'Error de ubicación: ',
}

export default es
