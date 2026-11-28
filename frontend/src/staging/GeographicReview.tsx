import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'
import { useEffect, useState } from 'react'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

type Asset = { id: string; asset_code: string; substation: string; latitude: number | null; longitude: number | null; status: string }

export default function GeographicReview() {
  const [assets, setAssets] = useState<Asset[] | null>(null)
  const [total, setTotal] = useState(0)
  const [error, setError] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    void fetch('/api/secure-dispatch/assets?limit=100', { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => {
        if (response.status === 403) throw new Error('Ask an administrator to assign your team or region.')
        if (!response.ok) throw new Error('The map data could not be loaded.')
        return await response.json() as { total:number; items:Asset[] }
      }).then(result => { if (!controller.signal.aborted) { setAssets(result.items); setTotal(result.total) } })
      .catch(reason => { if (!controller.signal.aborted) setError(String(reason.message || reason)) })
    return () => controller.abort()
  }, [])
  const located = (assets || []).filter((asset): asset is Asset & { latitude:number; longitude:number } =>
    typeof asset.latitude === 'number' && Number.isFinite(asset.latitude) && Math.abs(asset.latitude) <= 90 &&
    typeof asset.longitude === 'number' && Number.isFinite(asset.longitude) && Math.abs(asset.longitude) <= 180 &&
    !(asset.latitude === 0 && asset.longitude === 0))
  return <section className="stage2-panel"><span className="stage2-eyebrow">ASSET MANAGEMENT</span><h2>Geographic review</h2>
    <p>Read-only locations from accessible case-linked assets. Coordinates are not verified locations.</p>
    {error ? <p className="stage2-error" role="alert">{error}</p> : assets === null ? <LoadingSkeleton kind="block" label="Loading locations" /> : <><p>{located.length} mapped location(s) from the first {assets.length} of {total} accessible assets.</p><MapContainer center={[9.03, 38.75]} zoom={7} scrollWheelZoom={false} style={{ height: 420, width:'100%', borderRadius: 10 }}><TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />{located.map(asset => <CircleMarker key={asset.id} center={[asset.latitude, asset.longitude]} radius={7}><Popup><strong>{asset.asset_code}</strong><br />{asset.substation}<br />QC: {asset.status}</Popup></CircleMarker>)}</MapContainer><p>Map tiles require internet access. Use Asset submissions to review the full paginated list.</p></>}
  </section>
}
