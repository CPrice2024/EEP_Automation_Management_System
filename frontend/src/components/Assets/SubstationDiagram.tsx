import { useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import './SubstationDiagram.css'

type Component = { id: string; name: string; description: string; x: number; y: number; art: 'tower' | 'switch' | 'breaker' | 'transformer' | 'bus' | 'meter' | 'ground' | 'control' }
const components: Component[] = [
  { id: 'station', name: 'Substation', description: 'A facility that connects, switches and transforms electrical power.', x: 48, y: 45, art: 'control' },
  { id: 'line', name: 'Incoming line', description: 'Carries power from the transmission network to the substation.', x: 13, y: 24, art: 'tower' },
  { id: 'arrester', name: 'Surge arrester', description: 'Helps protect equipment from voltage surges such as lightning.', x: 26, y: 12, art: 'ground' },
  { id: 'disconnector', name: 'Disconnect switch', description: 'Provides visible isolation when equipment is taken out of service.', x: 30, y: 29, art: 'switch' },
  { id: 'breaker', name: 'Circuit breaker', description: 'Interrupts current during switching and fault protection.', x: 24, y: 58, art: 'breaker' },
  { id: 'ct', name: 'Current transformer', description: 'Provides scaled current measurements for metering and protection.', x: 10, y: 76, art: 'meter' },
  { id: 'transformer', name: 'Power transformer', description: 'Changes voltage levels between parts of the power network.', x: 68, y: 24, art: 'transformer' },
  { id: 'cooling', name: 'Cooling system', description: 'Helps remove heat from a power transformer during operation.', x: 84, y: 12, art: 'control' },
  { id: 'busbar', name: 'Busbar', description: 'A common conductor that connects circuits within a substation.', x: 73, y: 53, art: 'bus' },
  { id: 'feeder', name: 'Outgoing feeder', description: 'Carries power from the substation to the connected network.', x: 91, y: 66, art: 'tower' },
  { id: 'vt', name: 'Voltage transformer', description: 'Provides scaled voltage measurements for monitoring and protection.', x: 84, y: 83, art: 'meter' },
  { id: 'relay', name: 'Protection relay', description: 'Detects abnormal electrical conditions and initiates protection.', x: 52, y: 78, art: 'breaker' },
  { id: 'control', name: 'Control room', description: 'Houses equipment used to monitor and control the substation.', x: 33, y: 85, art: 'control' },
  { id: 'earth', name: 'Earthing system', description: 'Connects equipment to earth to help manage fault currents.', x: 13, y: 94, art: 'ground' },
]
const links: [string, string][] = [['station','line'], ['station','disconnector'], ['line','arrester'], ['line','disconnector'], ['disconnector','breaker'], ['breaker','ct'], ['breaker','station'], ['station','transformer'], ['transformer','cooling'], ['transformer','busbar'], ['busbar','feeder'], ['busbar','vt'], ['station','relay'], ['relay','control'], ['control','earth'], ['relay','busbar']]

function ComponentImage({ art }: { art: Component['art'] }) {
  return <svg viewBox="0 0 48 48" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
    {art === 'tower' && <path d="M24 7 14 41m10-34 10 34M17 31h14M19 23h10M21 15h6M12 19h24M15 13h18M15 37l17-12M33 37 16 25" />}
    {art === 'switch' && <><circle cx="12" cy="31" r="3"/><circle cx="36" cy="31" r="3"/><path d="M15 29 31 16M7 31H3m42 0h-6M31 16l4-3"/></>}
    {art === 'breaker' && <><rect x="13" y="9" width="22" height="30" rx="3"/><path d="M24 4v5m0 30v5m-6-23h12m-12 6h12M20 14h8"/></>}
    {art === 'transformer' && <><circle cx="19" cy="24" r="10"/><circle cx="29" cy="24" r="10"/><path d="M5 24h4m30 0h4"/></>}
    {art === 'bus' && <path d="M6 18h36M6 24h36M6 30h36M13 12v24m22-24v24"/>}
    {art === 'meter' && <><circle cx="24" cy="24" r="15"/><path d="M15 29a10 10 0 0 1 18 0M24 27l6-8m-6 8h.1M19 34h10"/></>}
    {art === 'ground' && <path d="M24 6v19m-11 0h22m-18 5h14m-10 5h6M20 6h8M19 13h10"/>}
    {art === 'control' && <><rect x="10" y="11" width="28" height="28" rx="3"/><path d="M16 18h6v6h-6zm10 0h6v6h-6zM16 29h16M20 39v4m8-4v4"/></>}
  </svg>
}

export default function SubstationDiagram({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [selected, setSelected] = useState('station')
  const active = components.find(component => component.id === selected) ?? components[0]
  useEffect(() => { if (dialog.current && !dialog.current.open) dialog.current.showModal() }, [])
  return <dialog ref={dialog} className="relationship-dialog substation-dialog" aria-label="Substation diagram" onClose={onClose} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close() }}>
    <div className="relationship-dialog-inner">
      <button className="relationship-close" type="button" aria-label="Close substation diagram" onClick={() => dialog.current?.close()}><X size={20} /></button>
      <div className="substation-heading"><span className="relationship-kicker">ASSET INTELLIGENCE</span><h2>Substation network</h2><p>Explore the components of a typical substation.</p></div>
      <div className="substation-canvas" role="group" aria-label="Illustrative substation components">
        <div className="substation-network">
          <svg className="substation-connections" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{links.map(([a,b]) => { const from = components.find(item => item.id === a)!; const to = components.find(item => item.id === b)!; return <line key={`${a}-${b}`} x1={from.x} y1={from.y} x2={to.x} y2={to.y} /> })}</svg>
          {components.map(item => <button key={item.id} type="button" className={`substation-component${selected === item.id ? ' is-selected' : ''}${item.id === 'station' ? ' is-central' : ''}`} style={{ left: `${item.x}%`, top: `${item.y}%` }} aria-label={item.name} aria-pressed={selected === item.id} onMouseEnter={() => setSelected(item.id)} onFocus={() => setSelected(item.id)} onClick={() => setSelected(item.id)}><span className="substation-component-image"><ComponentImage art={item.art} /></span><span className="substation-component-label">{item.name}</span></button>)}
        </div>
        <div className="substation-info" aria-live="polite"><span className="substation-info-image"><ComponentImage art={active.art} /></span><div><span className="substation-info-kicker">COMPONENT</span><strong>{active.name}</strong><p>{active.description}</p></div></div>
      </div>
      <div className="substation-diagram-footer"><span>Illustrative network · not a live asset record</span><span>Hover, focus or tap a component</span></div>
    </div>
  </dialog>
}
