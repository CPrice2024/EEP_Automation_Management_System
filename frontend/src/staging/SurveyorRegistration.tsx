import { useEffect, useState, type FormEvent } from 'react'
import { LoadingSkeleton } from '../components/Shared/LoadingSkeleton'

type Scope = { id:string; kind:string; label:string }

export default function SurveyorRegistration({ csrf, onCreated, samplePersistent }: { csrf:string; onCreated:() => void; samplePersistent:boolean }) {
  const [scopes, setScopes] = useState<Scope[] | null>(null)
  const [scope, setScope] = useState('')
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [scopeError, setScopeError] = useState('')
  const [retry, setRetry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    setScopes(null); setScopeError('')
    void fetch('/api/preview/surveyor-scopes', { credentials:'same-origin', cache:'no-store', signal:controller.signal })
      .then(async response => { if (!response.ok) throw new Error('Unable to load scopes.'); return await response.json() as {items:Scope[]} })
      .then(result => { if (!controller.signal.aborted) setScopes(result.items) })
      .catch(() => { if (!controller.signal.aborted) setScopeError('Unable to load assigned scopes. Sign in again or contact the administrator.') })
    return () => controller.abort()
  }, [retry])
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setNotice('')
    try {
      const response = await fetch('/api/preview/surveyors', { method:'POST', credentials:'same-origin', cache:'no-store',
        headers:{'Content-Type':'application/json','X-CSRF-Token':csrf}, body:JSON.stringify({display_name:name, phone, scope_id:scope}) })
      if (!response.ok) throw new Error('Registration failed. Check the name, phone number, and assigned scope.')
      setName(''); setPhone(''); setNotice('Sample surveyor registered.'); onCreated()
    } catch (reason) { setError(reason instanceof Error ? reason.message : 'Registration failed.') }
    finally { setBusy(false) }
  }
  return <section className="stage2-admin-card"><h3>Register a sample surveyor</h3><p>Sample data only. {samplePersistent ? 'Changes persist in the Atlas test namespace.' : 'Changes are discarded when the preview stops.'}</p>
    {error && <p className="stage2-error" role="alert">{error}</p>}{notice && <p role="status">{notice}</p>}
    {scopeError ? <div><p className="stage2-error" role="alert">{scopeError}</p><button type="button" className="stage2-button-secondary" onClick={() => setRetry(value => value + 1)}>Try again</button></div> : !scopes ? <LoadingSkeleton kind="form" label="Loading registration form" /> : scopes.length === 0 ? <p>No team or region is assigned. Ask an administrator for access.</p> : <form onSubmit={submit}>
      <label>Name<input required maxLength={120} value={name} onChange={event => setName(event.target.value)} /></label>
      <label>Phone number<input required type="tel" maxLength={30} value={phone} onChange={event => setPhone(event.target.value)} placeholder="+251 911 234 567" /></label>
      <label>Team or region<select required value={scope} onChange={event => setScope(event.target.value)}><option value="">Choose a scope</option>{scopes?.map(item => <option key={item.id} value={item.id}>{item.kind}: {item.label}</option>)}</select></label>
      <button disabled={busy || !scopes}>{busy ? 'Registering...' : 'Register sample surveyor'}</button>
    </form>}
  </section>
}
