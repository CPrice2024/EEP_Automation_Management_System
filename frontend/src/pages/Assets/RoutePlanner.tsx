import { useEffect, useRef, useState } from 'react'

type Station = { id: string; substation: string; asset_code: string; latitude: number | null; longitude: number | null }
export type RoadRoute = { coordinates: [number, number][]; distance: number; duration: number }
type Props = { stations: Station[]; selectedId: string | null; loading: boolean; loadError: string; onRoute: (route: RoadRoute | null) => void; onClose: () => void }

function routerUrl(): string | null {
  const value = import.meta.env.VITE_ROAD_ROUTER_URL as string | undefined
  if (!value) return null
  try {
    const url = new URL(value)
    if (url.protocol !== 'https:' || url.username || url.password || url.search || url.hash) return null
    return url.toString().replace(/\/+$/, '')
  } catch { return null }
}

export default function RoutePlanner({ stations, selectedId, loading, loadError, onRoute, onClose }: Props) {
  const [origin, setOrigin] = useState('')
  const [destination, setDestination] = useState(selectedId || '')
  const [route, setRoute] = useState<RoadRoute | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const requestRef = useRef<AbortController | null>(null)
  const base = routerUrl()
  useEffect(() => () => requestRef.current?.abort(), [])
  function clear() { requestRef.current?.abort(); requestRef.current = null; setBusy(false); setRoute(null); onRoute(null); setError('') }
  async function calculate() {
    const from = stations.find(item => item.id === origin)
    const to = stations.find(item => item.id === destination)
    if (!base || !from || !to || from.id === to.id || from.longitude == null || from.latitude == null || to.longitude == null || to.latitude == null) return
    requestRef.current?.abort()
    const controller = new AbortController()
    requestRef.current = controller
    setBusy(true); setError(''); setRoute(null); onRoute(null)
    try {
      const response = await fetch(`${base}/route/v1/driving/${from.longitude},${from.latitude};${to.longitude},${to.latitude}?overview=full&geometries=geojson`, { signal: controller.signal, credentials: 'omit' })
      if (!response.ok) throw new Error('The routing service could not calculate this route.')
      const data = await response.json() as { code?: string; routes?: { distance: number; duration: number; geometry?: { coordinates?: unknown } }[] }
      const result = data.routes?.[0]
      const coordinates = result?.geometry?.coordinates
      if (data.code !== 'Ok' || !result || !Array.isArray(coordinates) || coordinates.length < 2 || !coordinates.every((pair: unknown) => Array.isArray(pair) && pair.length >= 2 && Number.isFinite(pair[0]) && Number.isFinite(pair[1]) && Math.abs(pair[0]) <= 180 && Math.abs(pair[1]) <= 90) || !Number.isFinite(result.distance) || !Number.isFinite(result.duration) || result.distance < 0 || result.duration < 0) throw new Error('No road route is available for these locations.')
      if (!controller.signal.aborted) { const next = { coordinates: coordinates.map((pair: number[]) => [pair[0], pair[1]] as [number, number]), distance: result.distance, duration: result.duration }; setRoute(next); onRoute(next) }
    } catch (reason) { if (!controller.signal.aborted) setError(reason instanceof Error && reason.name !== 'TypeError' ? reason.message : 'The routing service is unavailable. Please try again.') }
    finally { if (requestRef.current === controller) { requestRef.current = null; setBusy(false) } }
  }
  const label = (station: Station) => `${station.substation || station.asset_code} (${station.asset_code})`
  return <section className="gis-route-panel" aria-label="Road route planner"><div className="gis-route-heading"><h2>Road route</h2><button type="button" className="stage2-button-secondary" onClick={onClose}>Close</button></div>
    {!base && <p className="gis-route-notice" role="status">Road routing is unavailable. Ask an administrator to configure the routing service.</p>}
    {loading ? <p role="status">Loading mapped locations?</p> : loadError ? <p role="alert">Locations could not be loaded. Refresh the map and try again.</p> : stations.length < 2 ? <p>At least two mapped locations are needed to plan a route.</p> : null}
    <label>Starting location<select disabled={loading || !!loadError || !stations.length} value={origin} onChange={event => { clear(); setOrigin(event.target.value) }}><option value="">Choose a mapped asset</option>{stations.map(station => <option key={station.id} value={station.id}>{label(station)}</option>)}</select></label>
    <label>Destination<select disabled={loading || !!loadError || !stations.length} value={destination} onChange={event => { clear(); setDestination(event.target.value) }}><option value="">Choose a mapped asset</option>{stations.map(station => <option key={station.id} value={station.id}>{label(station)}</option>)}</select></label>
    <div className="gis-route-actions"><button type="button" onClick={() => void calculate()} disabled={!base || !origin || !destination || origin === destination || busy}>{busy ? 'Calculating…' : 'Show route'}</button><button type="button" className="stage2-button-secondary" onClick={clear} disabled={!route && !busy}>Clear</button></div>
    {error && <p className="stage2-error" role="alert">{error}</p>}
    {route && <div className="gis-route-result" role="status"><strong>{(route.distance / 1000).toFixed(1)} km</strong><span>Estimated drive: {Math.max(1, Math.round(route.duration / 60))} min</span></div>}
    <p>Routing sends the selected coordinates to the configured service. Estimates do not include live traffic.</p><p>Road data © <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>.</p>
  </section>
}
