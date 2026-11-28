import { useState, type FormEvent } from 'react'
import { KeyRound } from 'lucide-react'
import { request } from '../../services/api'
import type { Session } from '../../types/workspace'

export default function SecurityControls({ session, onPasswordChanged }: { session: Session; onPasswordChanged: () => void }) {
  const [current, setCurrent] = useState('')
  const [replacement, setReplacement] = useState('')
  const [code, setCode] = useState('')
  const [expires, setExpires] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setCode('')
    try {
      await request('/auth/local/change-password', { method:'POST', csrf:session.csrf_token,
        body:{ current_password:current, new_password:replacement } })
      setCurrent(''); setReplacement(''); onPasswordChanged()
    } catch { setError('Password change failed. Check your current password.') }
    finally { setCurrent(''); setReplacement(''); setBusy(false) }
  }
  async function createRecovery() {
    if (!current) { setError('Enter your current password first.'); return }
    setBusy(true); setError(''); setCode('')
    try {
      const result = await request<{ recovery_code:string; expires_at:number }>('/auth/local/admin-recovery-code',
        { method:'POST', csrf:session.csrf_token, body:{ current_password:current } })
      setCode(result.recovery_code); setExpires(result.expires_at)
    } catch { setError('Could not create a recovery code. Check your current password.') }
    finally { setCurrent(''); setBusy(false) }
  }
  return <section className="stage2-panel stage2-security" id="security"><div className="stage2-section-heading"><span className="stage2-section-icon"><KeyRound size={19} aria-hidden="true" /></span><div><span className="stage2-eyebrow">YOUR ACCOUNT</span><h2>Account security</h2><p>Changing your password signs out all sessions.</p></div></div>{error && <p className="stage2-error" role="alert">{error}</p>}<form onSubmit={change}><div className="stage2-security-fields"><label>Current password<input required type="password" autoComplete="current-password" value={current} onChange={event => setCurrent(event.target.value)} /></label><label>New password<input required minLength={12} maxLength={1024} type="password" autoComplete="new-password" value={replacement} onChange={event => setReplacement(event.target.value)} /></label></div><div className="stage2-actions"><button disabled={busy}>Change password</button>{session.role === 'ADMIN' && <button className="stage2-button-secondary" type="button" disabled={busy} onClick={() => void createRecovery()}>Create recovery code</button>}</div></form>{code && <div className="stage2-code" role="status"><strong>Store this recovery code securely outside the application.</strong><p>It is single-use and expires {expires ? new Date(expires * 1000).toLocaleString() : 'at the configured time'}. Anyone with it can recover this account.</p><code>{code}</code><button type="button" onClick={() => setCode('')}>Hide</button></div>}</section>
}
