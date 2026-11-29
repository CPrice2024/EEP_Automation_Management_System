import { useState, type FormEvent } from 'react'
import { KeyRound, ShieldCheck, UserRound } from 'lucide-react'
import { request } from '../../services/api'
import type { Session } from '../../types/workspace'

export default function SecurityControls({ session, onPasswordChanged }: { session: Session; onPasswordChanged: () => void }) {
  const [current, setCurrent] = useState('')
  const [replacement, setReplacement] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [code, setCode] = useState('')
  const [expires, setExpires] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function change(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(''); setCode('')
    if (replacement !== confirmation) { setError('New passwords do not match.'); return }
    setBusy(true)
    try {
      await request('/auth/local/change-password', { method:'POST', csrf:session.csrf_token,
        body:{ current_password:current, new_password:replacement } })
      setCurrent(''); setReplacement(''); onPasswordChanged()
    } catch { setError('Password change failed. Check your current password.') }
    finally { setCurrent(''); setReplacement(''); setConfirmation(''); setBusy(false) }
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
  return <div className="stage2-profile" id="security">
    <section className="stage2-panel stage2-profile-summary" aria-labelledby="profile-heading">
      <div className="stage2-section-heading"><span className="stage2-section-icon"><UserRound size={20} aria-hidden="true" /></span><div><span className="stage2-eyebrow">YOUR ACCOUNT</span><h2 id="profile-heading">Profile</h2></div></div>
      <dl className="stage2-profile-details"><div><dt>Access role</dt><dd><ShieldCheck size={16} aria-hidden="true" />{session.role === 'ADMIN' ? 'Administrator' : 'IT Support'}</dd></div><div><dt>Account ID</dt><dd className="stage2-profile-id">{session.user_id}</dd></div></dl>
    </section>
    <section className="stage2-panel stage2-security" aria-labelledby="password-heading">
      <div className="stage2-section-heading"><span className="stage2-section-icon"><KeyRound size={19} aria-hidden="true" /></span><div><span className="stage2-eyebrow">SECURITY</span><h2 id="password-heading">Change password</h2><p>Changing your password signs out all sessions.</p></div></div>
      {error && <p className="stage2-error" role="alert">{error}</p>}
      <form onSubmit={change}><div className="stage2-security-fields"><label>Current password<input required type="password" autoComplete="current-password" value={current} onChange={event => setCurrent(event.target.value)} /></label><label>New password<input required minLength={12} maxLength={1024} type="password" autoComplete="new-password" value={replacement} onChange={event => setReplacement(event.target.value)} /></label><label>Confirm new password<input required minLength={12} maxLength={1024} type="password" autoComplete="new-password" value={confirmation} onChange={event => setConfirmation(event.target.value)} /></label></div><div className="stage2-actions"><button disabled={busy}>{busy ? 'Please wait…' : 'Change password'}</button>{session.role === 'ADMIN' && <button className="stage2-button-secondary" type="button" disabled={busy} onClick={() => void createRecovery()}>Create recovery code</button>}</div></form>
      {code && <div className="stage2-code" role="status"><strong>Store this recovery code securely outside the application.</strong><p>It is single-use and expires {expires ? new Date(expires * 1000).toLocaleString() : 'at the configured time'}. Anyone with it can recover this account.</p><code>{code}</code><button type="button" onClick={() => setCode('')}>Hide</button></div>}
    </section>
  </div>
}
