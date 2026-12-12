/* Interface texts in English. Same keys as es.js. */
const en = {
  // Document
  'app.title': 'Multi-Radar Viewer - UTPL',

  // Language switch
  'lang.toggle': 'Switch language to Spanish',

  // Header
  'header.title': 'Meteorological Multi-Radar System',
  'header.subtitle': 'Climate Observatory - UTPL',
  'live.connected': 'Live',
  'live.connecting': 'Connecting…',
  'live.disconnected': 'Reconnecting…',
  'live.error': 'No connection',
  'status.noDataLower': 'no data',
  'status.noData': 'No data',

  // Data age
  'age.now': 'now',
  'age.min': '{m} min ago',
  'age.hm': '{h}h {m}m ago',
  'age.h': '{h}h ago',
  'age.d': '{d}d ago',

  // Legend
  'legend.regionDesktop': 'dBZ reflectivity legend',
  'legend.regionMobile': 'dBZ intensity legend',
  'legend.title': 'Reflectivity (dBZ)',
  'legend.axis': 'Reflectivity factor (dBZ)',
  'legend.transparent': 'transparent',
  'legend.showRain': 'Show rain categories',
  'legend.hideRain': 'Hide rain categories',
  'legend.show': 'Show legend',
  'legend.minimize': 'Minimize legend',
  'legend.scaleTapCategories': 'Reflectivity scale; tap to show category names',
  'legend.scaleTapNote': 'Reflectivity scale; tap to show the threshold note',
  'legend.cat.veryHeavy.l1': 'Very heavy',
  'legend.cat.veryHeavy.l2': 'rain',
  'legend.cat.heavy.l1': 'Heavy',
  'legend.cat.heavy.l2': 'rain',
  'legend.cat.moderate.l1': 'Moderate',
  'legend.cat.moderate.l2': 'rain',
  'legend.cat.light.l1': 'Light',
  'legend.cat.light.l2': 'rain',

  // Animation bar
  'anim.region': 'Animation controls',
  'anim.preloading': 'Preloading {loaded}/{total}',
  'anim.loading': 'Loading…',
  'anim.first': 'First frame',
  'anim.prev': 'Previous',
  'anim.pause': 'Pause',
  'anim.play': 'Play',
  'anim.next': 'Next',
  'anim.last': 'Last frame',
  'anim.speed': 'Speed',
  'anim.period': 'Period',
  'anim.liveModeAuto': 'Live mode — auto-refresh on',
  'anim.liveMode': 'Live mode',
  'anim.backToLive': 'Back to real time',
  'anim.live': 'Live',
  'anim.date': 'Date',
  'anim.dateInputTitle': 'End date — the previous {period}h will be loaded',
  'anim.loadTitle': 'Load the {period}h before the selected date',
  'anim.load': 'Load',
  'anim.fewerOptions': 'Fewer options',
  'anim.moreOptions': 'More options',
  'anim.errSelectDate': 'Select a date and time.',
  'anim.errFutureDate': 'The date cannot be in the future.',
  'anim.warnOldData': 'Older data (>30 days) may not be available.',
  'timeline.label': 'Timeline',

  // Floating buttons
  'fab.animOn': 'Enable animation',
  'fab.animOff': 'Disable animation',
  'fab.refresh': 'Refresh data',
  'fab.location': 'My location',
  'fab.settings': 'Settings',

  // Side panel
  'sidebar.region': 'Settings panel',
  'sidebar.title': 'Settings',
  'sidebar.close': 'Close (Esc)',
  'sidebar.radars': 'Radars',
  'sidebar.display': 'Display',
  'sidebar.markers': 'Markers',
  'sidebar.coverageFill': 'Coverage fill',
  'sidebar.opacity': 'Opacity',
  'sidebar.opacityAria': 'Opacity: {value}%',
  'sidebar.onTop': 'On top in overlap',
  'sidebar.onTopTitle': 'Draw {radar} above the other radar',
  // Status of each radar during the animation (frame shown)
  'sidebar.frameShown': 'frame shown: {date}, {time} LT',
  'sidebar.noFrameNow': 'no data at this time step',
  'sidebar.baseMap': 'Base map',
  'sidebar.techInfo': 'Technical information',

  // Radar technical data (panel and popups)
  'radar.coverage': 'Coverage',
  'radar.resolution': 'Resolution',
  'radar.update': 'Update interval',
  'radar.coords': 'Coords',
  // Product type of each layer (note under the radar name in the panel)
  // \u00a0 = non-breaking space: «time = scan start» stays on one line
  'radar.product.loxx': 'Maximum of 5 elevations · time\u00a0=\u00a0scan\u00a0start',
  'radar.product.guaxx': 'Single elevation, 5-min mean · time\u00a0=\u00a0scan\u00a0end',
  // Short version for the legend (\u2060 = word joiner: no line break after the hyphen)
  'radar.productShort.loxx': 'max. of 5 elevations, 4.6-\u2060min\u00a0scan',
  'radar.productShort.guaxx': '1 elevation, 5-\u2060min\u00a0mean',

  // Radars-offline notice
  'banner.title': 'Message from clima.utpl.edu.ec',
  'banner.close': 'Close notice',
  'banner.body1': 'The weather radars ',
  'banner.body2': ' and ',
  'banner.body3': " are not transmitting data at the moment. The equipment may be undergoing maintenance or experiencing a temporary signal interruption. The viewer will update the data automatically once transmission is restored. Thank you for your interest in UTPL's weather monitoring.",

  // Notifications and loading messages
  'toast.close': 'Close notification',
  'toast.dataUpdated': 'Data updated',
  'load.latest': 'Loading latest data...',
  'load.noRecent': 'No recent data found',
  'load.error': 'Error loading data: ',
  'load.animation': 'Loading animation data...',
  'load.noPeriodData': 'No data available for the selected period',
  'load.preloadImages': 'Preloading images...',
  'load.framesLoaded': '{count} frames loaded successfully',
  'load.animError': 'Error loading animation: ',
  'load.refreshError': 'Error updating frames: ',
  'geo.unavailable': 'Geolocation is not available in this browser',
  'geo.error': 'Location error: ',
}

export default en
