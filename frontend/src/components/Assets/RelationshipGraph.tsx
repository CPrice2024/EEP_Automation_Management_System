import { useEffect, useId, useMemo, useRef, useState } from 'react'
import { Network, X } from 'lucide-react'
import { LoadingSkeleton } from '../Shared/LoadingSkeleton'
import './RelationshipGraph.css'

type Relationship = { relationship_guid: string; from_asset_guid: string; to_asset_guid: string; relationship_type: string; verification_status: string }
type Asset = { id: string; asset_code?: string; substation?: string; asset_type?: string }
type Page<T> = { total: number; items: T[] }

async function getPage<T>(url: string, signal: AbortSignal): Promise<Page<T>> {
  const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', signal })
  if (response.status === 401) throw new Error('Your session has expired. Sign in again.')
  if (response.status === 403) throw new Error('Relationships are not available for your account.')
  if (!response.ok) throw new Error('The relationship map could not be loaded.')
  return await response.json() as Page<T>
}

export function RelationshipGraph() {
  const markerId = `relationship-arrow-${useId().replaceAll(':', '')}`
  const [data, setData] = useState<Page<Relationship> | null>(null)
  const [assets, setAssets] = useState<Asset[]>([])
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const [selected, setSelected] = useState<string | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    setData(null); setError(''); setSelected(null)
    void (async () => {
      try {
        const relationships = await getPage<Relationship>('/api/secure-dispatch/asset-relationships?limit=100&offset=0', controller.signal)
        let records: Asset[] = []
        if (relationships.items.length) {
          try {
            const ids = new Set(relationships.items.flatMap(item => [item.from_asset_guid, item.to_asset_guid]))
            for (let offset = 0; offset < 500; offset += 100) {
              const page = await getPage<Asset>(`/api/secure-dispatch/assets?limit=100&offset=${offset}`, controller.signal)
              records = records.concat(page.items)
              if (records.length >= page.total || ids.size === records.filter(asset => ids.has(asset.id)).length || !page.items.length) break
            }
          } catch { /* The graph can still display the relationship IDs. */ }
        }
        if (!controller.signal.aborted) { setAssets(records); setData(relationships) }
      } catch (reason) { if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'The relationship map could not be loaded.') }
    })()
    return () => controller.abort()
  }, [retry])
  const nodes = useMemo(() => {
    if (!data) return []
    const ids = Array.from(new Set(data.items.flatMap(item => [item.from_asset_guid, item.to_asset_guid])))
    const columns = Math.max(2, Math.ceil(Math.sqrt(ids.length * 1.4)))
    return ids.map((id, index) => ({ id, asset: assets.find(asset => asset.id === id), x: 105 + (index % columns) * 190, y: 90 + Math.floor(index / columns) * 145 }))
  }, [data, assets])
  const width = Math.max(480, ...nodes.map(node => node.x + 105))
  const height = Math.max(300, ...nodes.map(node => node.y + 90))
  const nodeName = (node: typeof nodes[number]) => node.asset?.substation || node.asset?.asset_code || node.id
  const selectedNode = nodes.find(node => node.id === selected)
  return <div className="relationship-graph">
    <div className="relationship-heading"><div><span className="relationship-kicker">ASSET NETWORK</span><h2>Asset relationships</h2></div>{data && <span className="relationship-count">{data.items.length} links · {nodes.length} assets</span>}</div>
    {error ? <div className="relationship-empty"><p role="alert">{error}</p><button type="button" onClick={() => setRetry(value => value + 1)}>Try again</button></div>
      : !data ? <LoadingSkeleton kind="block" label="Loading asset relationship map" />
      : !nodes.length ? <div className="relationship-empty"><Network size={34} aria-hidden="true" /><strong>No relationships available</strong><span>Recorded links within your access scope will appear here.</span></div>
      : <><div className="relationship-canvas"><svg viewBox={`0 0 ${width} ${height}`} style={{ minWidth: width, minHeight: height }} role="group" aria-label="Asset relationship diagram">
        <defs><marker id={markerId} viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" /></marker></defs>
        {data.items.map(link => { const from = nodes.find(node => node.id === link.from_asset_guid); const to = nodes.find(node => node.id === link.to_asset_guid); if (!from || !to) return null; const angle = Math.atan2(to.y - from.y, to.x - from.x); const endX = to.x - Math.cos(angle) * 27; const endY = to.y - Math.sin(angle) * 27; return from.id === to.id ? <path key={link.relationship_guid} className="relationship-line" d={`M ${from.x + 15} ${from.y - 20} C ${from.x + 85} ${from.y - 80}, ${from.x - 85} ${from.y - 80}, ${from.x - 15} ${from.y - 20}`} markerEnd={`url(#${markerId})`}><title>{link.relationship_type} · {link.verification_status}</title></path> : <line key={link.relationship_guid} className="relationship-line" x1={from.x} y1={from.y} x2={endX} y2={endY} markerEnd={`url(#${markerId})`}><title>{link.relationship_type} · {link.verification_status}</title></line> })}
        {nodes.map(node => <g key={node.id} className={`relationship-node${selected === node.id ? ' is-selected' : ''}`} role="button" tabIndex={0} aria-label={`Show ${nodeName(node)}`} onClick={() => setSelected(node.id)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); setSelected(node.id) } }}><circle cx={node.x} cy={node.y} r="25" /><text x={node.x} y={node.y + 5} textAnchor="middle" className="relationship-node-symbol">●</text><text x={node.x} y={node.y + 48} textAnchor="middle" className="relationship-node-label">{nodeName(node).length > 22 ? `${nodeName(node).slice(0, 21)}…` : nodeName(node)}</text><title>{nodeName(node)}</title></g>)}
      </svg></div><div className="relationship-meta"><span>Arrows show recorded direction · Links may be unverified</span>{data.total > data.items.length && <span>Showing {data.items.length} of {data.total} links</span>}</div>{selectedNode && <div className="relationship-selection"><strong>{nodeName(selectedNode)}</strong><span>{selectedNode.asset?.asset_code || selectedNode.id}</span><span>{data.items.filter(item => item.from_asset_guid === selected || item.to_asset_guid === selected).length} connected links</span></div>}</>}
  </div>
}

export function RelationshipOverlay({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { if (dialog.current && !dialog.current.open) dialog.current.showModal() }, [])
  return <dialog ref={dialog} className="relationship-dialog" aria-label="Asset relationship map" onClose={onClose} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close() }}><div className="relationship-dialog-inner"><button className="relationship-close" type="button" aria-label="Close asset relationship map" onClick={() => dialog.current?.close()}><X size={20} /></button><RelationshipGraph /></div></dialog>
}
