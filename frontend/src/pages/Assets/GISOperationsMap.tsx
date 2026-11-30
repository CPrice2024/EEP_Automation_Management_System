import { useEffect, useMemo, useRef, useState } from 'react'
import Map from '@arcgis/core/Map.js'
import MapView from '@arcgis/core/views/MapView.js'
import GraphicsLayer from '@arcgis/core/layers/GraphicsLayer.js'
import Graphic from '@arcgis/core/Graphic.js'
import Point from '@arcgis/core/geometry/Point.js'
import TileLayer from '@arcgis/core/layers/TileLayer.js'
import WebTileLayer from '@arcgis/core/layers/WebTileLayer.js'
import Basemap from '@arcgis/core/Basemap.js'
import { LocateFixed, MapPin, Search, X } from 'lucide-react'
import '@arcgis/core/assets/esri/themes/light/main.css'
import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import { hasValidCoordinates as validPosition, loadAssetPages } from './gisMapData'
import './GISOperationsMap.css'
import RoutePlanner, { type RoadRoute } from './RoutePlanner'

type Station = { id: string; asset_code: string; asset_type?: string; substation: string; voltage_kv: number | null; voltage_source?: string; latitude: number | null; longitude: number | null; status: string; source_type?: string; created_at?: string; reference_match?: { id: string; asset_code: string; substation: string } | null }
type Page = { total: number; items: Station[] }
type Surveyor = { staff_id: string; display_name: string; phone?: string | null }
type SurveyorPage = { total: number; items: Surveyor[] }
type Tab = 'overview' | 'assets' | 'work' | 'qc'
const basemaps = {
  dark: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer',
  gray: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer',
  satellite: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer',
} as const
const addisView = { center: [38.7578, 9.03] as [number, number], zoom: 11 }
// This synthetic coordinate is the existing isolated preview fixture, not an EEP location.
const demo: Station[] = [{ id: 'demo-substation', asset_code: 'DEMO-SUB-001', substation: 'Demo substation', voltage_kv: null, latitude: 8.98, longitude: 38.75, status: 'UNAVAILABLE' }]
export default function GISOperationsMap() {
  const container = useRef<HTMLDivElement>(null)
  const viewRef = useRef<MapView | null>(null)
  const layerRef = useRef<GraphicsLayer | null>(null)
  const routeLayerRef = useRef<GraphicsLayer | null>(null)
  const roadsRef = useRef<WebTileLayer | null>(null)
  const [records, setRecords] = useState<Station[] | null>(null)
  const [total, setTotal] = useState(0)
  const [error, setError] = useState('')
  const [surveyors, setSurveyors] = useState<Surveyor[] | null>(null)
  const [surveyorTotal, setSurveyorTotal] = useState(0)
  const [surveyorError, setSurveyorError] = useState('')
  const [mapError, setMapError] = useState('')
  const [basemapError, setBasemapError] = useState('')
  const [roadsError, setRoadsError] = useState('')
  const [roadsVisible, setRoadsVisible] = useState(true)
  const [mapReady, setMapReady] = useState(false)
  const [mode, setMode] = useState<'scoped' | 'demo'>('scoped')
  const [basemap, setBasemap] = useState<'dark' | 'gray' | 'satellite'>('dark')
  const [pulses, setPulses] = useState<{ id: string; x: number; y: number }[]>([])
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('overview')
  const [details, setDetails] = useState(false)
  const [retry, setRetry] = useState(0)
  const [routeOpen, setRouteOpen] = useState(false)
  const [roadRoute, setRoadRoute] = useState<RoadRoute | null>(null)

  useEffect(() => {
    const abort = new AbortController()
    setRecords(null); setError('')
    void loadAssetPages<Station>(async (offset, limit) => {
        const response = await fetch(`/api/secure-dispatch/assets?limit=${limit}&offset=${offset}`, { credentials: 'same-origin', cache: 'no-store', signal: abort.signal })
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
        if (!response.ok) throw new Error('Assets could not be loaded. Please try again.')
        return await response.json() as Page
      }).then(data => { if (!abort.signal.aborted) { setRecords(data.items); setTotal(data.total) } })
      .catch((reason: unknown) => { if (!abort.signal.aborted) setError(reason instanceof Error ? reason.message : 'Assets could not be loaded.') })
    setSurveyors(null); setSurveyorError('')
    void fetch('/api/secure-dispatch/surveyors?limit=100&offset=0', { credentials: 'same-origin', cache: 'no-store', signal: abort.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
        if (!response.ok) throw new Error('Surveyors could not be loaded. Please try again.')
        return await response.json() as SurveyorPage
      }).then(data => { if (!abort.signal.aborted) { setSurveyors(data.items); setSurveyorTotal(data.total) } })
      .catch((reason: unknown) => { if (!abort.signal.aborted) setSurveyorError(reason instanceof Error ? reason.message : 'Surveyors could not be loaded.') })
    return () => abort.abort()
  }, [retry])

  useEffect(() => {
    if (!container.current) return
    const layer = new GraphicsLayer()
    const routeLayer = new GraphicsLayer()
    const roads = new WebTileLayer({ urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', copyright: '© OpenStreetMap contributors', opacity: 0.55, title: 'OpenStreetMap' })
    const map = new Map({ basemap: new Basemap({ baseLayers: [new TileLayer({ url: basemaps.dark })] }), layers: [roads, routeLayer, layer] })
    const view = new MapView({ container: container.current, map, ...addisView })
    viewRef.current = view; layerRef.current = layer; routeLayerRef.current = routeLayer; roadsRef.current = roads
    let alive = true
    void view.when(() => { if (alive) setMapReady(true) }).catch(() => { if (alive) setMapError('The map could not be initialized. Check your browser and connection.') })
    void roads.load().catch(() => { if (alive) setRoadsError('OpenStreetMap overlay could not be loaded. Check your internet connection.') })
    const click = view.on('click', event => {
      void view.hitTest(event).then(hit => {
        const match = hit.results.find(result => result.type === 'graphic' && result.graphic.layer === layer)
        if (match?.type === 'graphic' && typeof match.graphic.attributes?.stationId === 'string') {
          setSelectedId(match.graphic.attributes.stationId); setTab('overview'); setDetails(false)
          if (match.graphic.geometry) void view.goTo({ target: match.graphic.geometry, zoom: 13 }).catch(() => {})
        }
      }).catch(() => {})
    })
    return () => { alive = false; click.remove(); viewRef.current = null; layerRef.current = null; routeLayerRef.current = null; roadsRef.current = null; view.destroy() }
  }, [])

  useEffect(() => { if (roadsRef.current) roadsRef.current.visible = roadsVisible }, [roadsVisible])

  useEffect(() => {
    const view = viewRef.current
    if (!view?.map) return
    let alive = true
    const tiles = new TileLayer({ url: basemaps[basemap] })
    setBasemapError('')
    view.map.basemap = new Basemap({ baseLayers: [tiles] })
    void tiles.load().catch(() => { if (alive) setBasemapError('The selected basemap could not be loaded. Check the internet connection and ArcGIS access.') })
    return () => { alive = false }
  }, [basemap])

  const visible = useMemo(() => (mode === 'demo' ? demo : records || []).filter(item => `${item.substation || ''} ${item.asset_code || ''} ${item.asset_type || ''}`.toLowerCase().includes(search.trim().toLowerCase())), [mode, records, search])
  const routeStations = useMemo(() => (mode === 'demo' ? demo : records || []).filter(validPosition), [mode, records])
  const located = useMemo(() => visible.filter(validPosition), [visible])
  const missing = useMemo(() => visible.filter(item => !validPosition(item)), [visible])
  const selected = visible.find(item => item.id === selectedId) || null
  useEffect(() => {
    const layer = layerRef.current
    if (!layer) return
    layer.removeAll()
    layer.addMany(located.map(item => new Graphic({ geometry: { type: 'point', longitude: item.longitude, latitude: item.latitude },
      symbol: { type: 'simple-marker', style: 'circle', color: item.id === selectedId ? '#54d5f1' : '#25a7c9', size: item.id === selectedId ? 17 : 12,
        outline: { color: '#ffffff', width: item.id === selectedId ? 3 : 2 } }, attributes: { stationId: item.id } })))
  }, [located, selectedId, mapReady])

  useEffect(() => {
    const view = viewRef.current
    if (!view || !mapReady) return
    let frame = 0
    const update = () => {
      cancelAnimationFrame(frame)
      frame = requestAnimationFrame(() => {
        const points = located.filter(item => !item.asset_type || item.asset_type.toLowerCase() === 'substation').flatMap(item => {
          const position = view.toScreen(new Point({ longitude: item.longitude, latitude: item.latitude }))
          return position && position.x >= -20 && position.y >= -20 && position.x <= view.width + 20 && position.y <= view.height + 20
            ? [{ id: item.id, x: position.x, y: position.y }] : []
        })
        setPulses(points)
      })
    }
    const extentHandle = view.watch('extent', update)
    const sizeHandle = view.watch('size', update)
    update()
    return () => { cancelAnimationFrame(frame); extentHandle.remove(); sizeHandle.remove() }
  }, [located, mapReady])

  useEffect(() => {
    const layer = routeLayerRef.current
    if (!layer) return
    layer.removeAll()
    if (roadRoute) {
      const graphic = new Graphic({ geometry: { type: 'polyline', paths: [roadRoute.coordinates], spatialReference: { wkid: 4326 } }, symbol: { type: 'simple-line', color: '#34c9f0', width: 4 } })
      layer.add(graphic)
      void viewRef.current?.goTo(graphic).catch(() => {})
    }
  }, [roadRoute, mapReady])

  useEffect(() => {
    if (!selectedId) return
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') { setSelectedId(null); setDetails(false) } }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [selectedId])

  function select(item: Station) {
    setSelectedId(item.id); setTab('overview'); setDetails(false)
    if (validPosition(item)) void viewRef.current?.goTo({ center: [item.longitude, item.latitude], zoom: 13 }).catch(() => {})
    container.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }
  function changeMode(next: 'scoped' | 'demo') { setMode(next); setSelectedId(null); setDetails(false); setSearch(''); setRoadRoute(null) }
  return <section className="gis-map-page" aria-labelledby="gis-map-heading">
    <div className="gis-map-heading"><div><span className="stage2-eyebrow">ASSET MANAGEMENT / GEOSPATIAL</span><h1 id="gis-map-heading">GIS Operations Map</h1><p>{mode === 'demo' ? 'DEMO DATA — synthetic locations, not EEP assets' : 'Scoped asset submissions · locations not verified'}</p></div>
      <div className="gis-mode" aria-label="Data source"><button type="button" aria-pressed={mode === 'scoped'} className={mode === 'scoped' ? 'is-active' : ''} onClick={() => changeMode('scoped')}>Scoped data</button><button type="button" aria-pressed={mode === 'demo'} className={mode === 'demo' ? 'is-active' : ''} onClick={() => changeMode('demo')}>Demo data</button></div></div>
    {mode === 'scoped' && error && <div className="stage2-error" role="alert">{error} <button type="button" className="stage2-button-secondary" onClick={() => setRetry(value => value + 1)}>Try again</button></div>}
    {basemapError && <p className="stage2-error" role="alert">{basemapError}</p>}
    {roadsVisible && roadsError && <p className="stage2-error" role="alert">{roadsError}</p>}
    <div className="gis-toolbar"><label className="gis-search">Search assets<span className="gis-search-control"><Search size={17} aria-hidden="true" /><input type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Name, type or asset code" />{search && <button type="button" className="gis-clear-search" aria-label="Clear search" onClick={() => setSearch('')}><X size={15} aria-hidden="true" /></button>}</span></label><label className="gis-basemap-select">Basemap<select value={basemap} onChange={event => setBasemap(event.target.value as 'dark' | 'gray' | 'satellite')}><option value="dark">Dark gray</option><option value="gray">Light gray</option><option value="satellite">Satellite</option></select></label><button className="stage2-button-secondary" type="button" onClick={() => setRetry(value => value + 1)}>Refresh data</button><div className="gis-count"><strong>{located.length}</strong><span>mapped</span></div><div className="gis-count"><strong>{missing.length}</strong><span>without coordinates</span></div></div>
    {mode === 'scoped' && records && total > records.length && <p className="gis-map-note">Showing the first {records.length} of {total} accessible submissions.</p>}
    {mode === 'scoped' && !records && !error && <LoadingSkeleton kind="list" label="Loading substations" />}
    <div className="gis-map-grid"><div className="gis-map-canvas"><div ref={container} className="gis-map-view" aria-label="Asset map" /><div className="gis-pulses" aria-hidden="true">{pulses.map(pulse => <span key={pulse.id} className="gis-pulse" style={{ left: pulse.x, top: pulse.y }} />)}</div><button type="button" className="gis-recenter" disabled={!mapReady} onClick={() => { void viewRef.current?.goTo(addisView).catch(() => {}) }}><LocateFixed size={16} aria-hidden="true" /> Addis Ababa</button><button type="button" className="gis-osm-toggle" aria-pressed={roadsVisible} onClick={() => setRoadsVisible(value => !value)}>OpenStreetMap {roadsVisible ? 'on' : 'off'}</button><button type="button" className="gis-route-toggle" aria-expanded={routeOpen} onClick={() => setRouteOpen(value => !value)}>Road route</button>{routeOpen && <RoutePlanner key={mode} stations={routeStations} selectedId={selectedId} loading={mode === 'scoped' && !records && !error} loadError={mode === 'scoped' ? error : ''} onRoute={setRoadRoute} onClose={() => { setRouteOpen(false); setRoadRoute(null) }} />}{!mapReady && !mapError && <div className="gis-map-overlay" role="status">Loading map…</div>}{mapError && <div className="gis-map-overlay stage2-error" role="alert">{mapError}</div>}
    {selected && <section className="gis-details gis-asset-overlay" aria-label="Selected asset"><div className="gis-details-heading"><div>{mode === 'demo' && <span className="stage2-eyebrow">DEMO DATA</span>}<h2>{selected.substation || selected.asset_code || 'Unnamed asset'}</h2><p>{selected.asset_type || 'Asset'} · {selected.asset_code}</p></div><button type="button" className="stage2-button-secondary" onClick={() => { setSelectedId(null); setDetails(false) }}>Close</button></div>
      <div className="gis-detail-grid"><div><span>Asset ID</span><strong>{selected.id || 'Not Available'}</strong></div><div><span>Voltage{selected.voltage_source === 'reference_remarks' ? ' · unverified reference' : ''}</span><strong>{selected.voltage_kv == null ? 'Not Available' : `${selected.voltage_kv} kV`}</strong></div><div><span>Location</span><strong>{validPosition(selected) ? `${selected.latitude.toFixed(5)}, ${selected.longitude.toFixed(5)}` : 'Not Available'}</strong></div><div><span>Recorded status</span><strong>{selected.status && selected.status !== 'UNAVAILABLE' ? selected.status.replaceAll('_', ' ') : 'Not available'}</strong></div>{selected.source_type === 'SURVEY123' && selected.reference_match !== undefined && <div><span>Reference match</span><strong>{selected.reference_match ? `${selected.reference_match.substation} (${selected.reference_match.asset_code})` : 'No unique accessible match'}</strong></div>}</div>
      <div className="gis-detail-grid"><div><span>Completion</span><strong>Not Available</strong></div><div><span>Assigned surveyors</span><strong>Not Available</strong></div><div><span>Active / pending tasks</span><strong>Not Available</strong></div><div><span>Open QC issues</span><strong>Not Available</strong></div></div>
      <div className="stage2-actions gis-detail-actions"><button type="button" onClick={() => { setDetails(true); setTab('overview') }}>Open Asset Details</button><button type="button" className="stage2-button-secondary" onClick={() => { setDetails(true); setTab('work') }}>View Surveyors</button><button type="button" className="stage2-button-secondary" onClick={() => { setDetails(true); setTab('work') }}>View Tasks</button><button type="button" className="stage2-button-secondary" onClick={() => { setDetails(true); setTab('assets') }}>View Asset Inventory</button></div>
      {details && <div className="gis-tabs"><nav aria-label="Substation details">{([['overview','Overview'],['assets','Assets'],['work','Surveyors & Tasks'],['qc','QC Findings']] as const).map(([id,label]) => <button key={id} type="button" className={tab === id ? 'is-active' : ''} aria-pressed={tab === id} onClick={() => setTab(id)}>{label}</button>)}</nav>
        {tab === 'overview' && <div><h3>Survey progress</h3><p>Planned assets: Not Available · Surveyed assets: Not Available · Completion: Not Available · Last updated: Not Available</p><p>Source: {mode === 'demo' ? 'Synthetic demo fixture' : selected.source_type === 'ADDIS_UNVERIFIED_REFERENCE' ? 'Addis reference workbook' : 'Scoped submission'} · Verification: Unverified</p></div>}
        {tab === 'assets' && <p>No linked equipment or bay inventory is available for this substation.</p>}
        {tab === 'work' && <p>Assigned surveyors, active tasks and pending tasks: Not Available. Substation-to-task links are not established.</p>}
        {tab === 'qc' && <p>Open QC issue count: Not Available. {selected.status !== 'UNAVAILABLE' ? `Recorded submission QC status: ${selected.status.replaceAll('_', ' ')}.` : ''} QC status is not engineering verification.</p>}
      </div>}
    </section>}
    </div>
    </div>
      <details className="gis-map-side gis-directory"><summary>Asset directory <span className="gis-side-count">{located.length + missing.length}</span></summary><div className="gis-side-heading"><div><span className="gis-side-kicker">MAP DIRECTORY</span><h2>Mapped assets</h2></div><span className="gis-side-count">{located.length}</span></div><p>{mode === 'demo' ? 'Synthetic demonstration' : 'Unverified locations'}</p><div className="gis-station-list">{located.map(item => <button type="button" key={item.id} className={selectedId === item.id ? 'is-selected' : ''} onClick={() => select(item)} aria-pressed={selectedId === item.id}><strong>{item.substation || item.asset_code || 'Unnamed asset'}</strong><span>{item.asset_type || 'Asset'} · {item.asset_code}</span></button>)}{!located.length && <div className="gis-empty"><MapPin size={21} aria-hidden="true" /><strong>{mode === 'scoped' && !records && !error ? 'Loading assets' : search ? 'No matching assets' : 'No mapped assets yet'}</strong><span>{search ? 'Try another name, type or code.' : 'Assets with coordinates appear here.'}</span></div>}</div>
      {missing.length > 0 && <><h3>Without valid coordinates</h3><div className="gis-station-list">{missing.map(item => <button type="button" key={item.id} className={selectedId === item.id ? 'is-selected' : ''} onClick={() => select(item)} aria-pressed={selectedId === item.id}><strong>{item.substation || item.asset_code || 'Unnamed asset'}</strong><span>{item.asset_type || 'Asset'} · {item.asset_code} · Cannot be mapped</span></button>)}</div></>}</details>
    <p className="gis-map-note"><span className="gis-legend-dot" /> Asset location · Unverified. Basemaps require internet access and may require ArcGIS licensing or credentials.</p>
    {mode === 'scoped' && <section className="gis-details" aria-label="Accessible surveyors"><h2>Accessible surveyors</h2><p>Surveyors available to your account; asset assignments are not established.</p>{surveyorError ? <p className="stage2-error" role="alert">{surveyorError}</p> : !surveyors ? <p role="status">Loading surveyors…</p> : surveyors.length ? <div className="gis-station-list">{surveyors.map(person => <div key={person.staff_id}><strong>{person.display_name || 'Unnamed surveyor'}</strong><p>{person.phone || 'Phone not available'}</p></div>)}</div> : <p>No accessible surveyors.</p>}{surveyors && surveyorTotal > surveyors.length && <p>Showing the first {surveyors.length} of {surveyorTotal} accessible surveyors.</p>}</section>}

  </section>
}
