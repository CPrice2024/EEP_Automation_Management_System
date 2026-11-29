import { useEffect, useRef, useState } from 'react'
import { Activity, Cable, CircuitBoard, Gauge, RadioTower, ToggleLeft, X, Zap } from 'lucide-react'
import './SubstationDiagram.css'

const components = [
  { name: 'Incoming transmission line', Icon: RadioTower },
  { name: 'Disconnect switch', Icon: ToggleLeft },
  { name: 'Circuit breaker', Icon: CircuitBoard },
  { name: 'Power transformer', Icon: Zap },
  { name: 'Busbar', Icon: Cable },
  { name: 'Outgoing feeder', Icon: Activity },
  { name: 'Metering', Icon: Gauge },
]

export default function SubstationDiagram({ onClose }: { onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [selected, setSelected] = useState<string | null>(null)
  useEffect(() => { if (dialog.current && !dialog.current.open) dialog.current.showModal() }, [])
  return <dialog ref={dialog} className="relationship-dialog substation-dialog" aria-label="Substation diagram" onClose={onClose} onClick={event => { if (event.target === event.currentTarget) event.currentTarget.close() }}>
    <div className="relationship-dialog-inner">
      <button className="relationship-close" type="button" aria-label="Close substation diagram" onClick={() => dialog.current?.close()}><X size={20} /></button>
      <div className="substation-heading"><span className="relationship-kicker">SUBSTATION</span><h2>Substation components</h2><p>Hover, focus or tap a component to see its name.</p></div>
      <div className="substation-canvas" role="group" aria-label="Illustrative substation components">
        <div className="substation-components">{components.map(({ name, Icon }) => <button key={name} type="button" className={`substation-component${selected === name ? ' is-selected' : ''}`} aria-label={name} aria-pressed={selected === name} onClick={() => setSelected(name)}>
          <span className="substation-icon"><Icon size={28} strokeWidth={1.6} aria-hidden="true" /></span><span className="substation-tooltip">{name}</span>
        </button>)}</div>
      </div>
      <div className="substation-diagram-footer"><span>Illustrative schematic · not a live asset record</span><strong aria-live="polite">{selected || 'Select a component'}</strong></div>
    </div>
  </dialog>
}
