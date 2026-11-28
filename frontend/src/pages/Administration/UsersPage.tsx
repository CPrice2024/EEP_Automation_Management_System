import { LoadingSkeleton } from '../../components/Shared/LoadingSkeleton'
import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { ArrowUpRight, MapPinned, Settings2, ShieldCheck, UserRoundPlus, UsersRound } from 'lucide-react'
import ScopeAudit from '../../staging/ScopeAudit'
import { request } from '../../services/api'
import type { Account, Case, Surveyor, Scope, Page } from '../../types/workspace'

export default function AdminWorkspace({ csrf, cases, surveyors }: { csrf: string; cases: Case[]; surveyors: Surveyor[] }) {
  const [accounts, setAccounts] = useState<Account[]>([])
  const [scopes, setScopes] = useState<Scope[]>([])
  const [username, setUsername] = useState('')
  const [scopeName, setScopeName] = useState('')
  const [kind, setKind] = useState<'TEAM' | 'REGION'>('TEAM')
  const [scopeId, setScopeId] = useState('')
  const [editingAccount, setEditingAccount] = useState<Account | null>(null)
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [subjectId, setSubjectId] = useState('')
  const [resource, setResource] = useState<'grants' | 'cases' | 'surveyors'>('grants')
  const [invitation, setInvitation] = useState('')
  const [credentials, setCredentials] = useState<{ email: string; password: string } | null>(null)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showAudit, setShowAudit] = useState(false)
  const [loadingAccounts, setLoadingAccounts] = useState(true)
  const [accountLoadFailed, setAccountLoadFailed] = useState(false)
  const refresh = useCallback(async () => {
    try {
      const [users, assignedScopes] = await Promise.all([
        request<Page<Account>>('/auth/local/accounts?limit=100'),
        request<Page<Scope>>('/api/secure-dispatch/scopes?limit=100'),
      ])
      setAccounts(users.items); setScopes(assignedScopes.items); setAccountLoadFailed(false)
    } catch (err) { setAccounts([]); setScopes([]); setAccountLoadFailed(true); throw err }
  }, [])
  useEffect(() => { void refresh().catch(err => setError(String(err))).finally(() => setLoadingAccounts(false)) }, [refresh])
  async function createAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setInvitation(''); setCredentials(null); setMessage('')
    const email = username.trim()
    const bytes = crypto.getRandomValues(new Uint8Array(24))
    const password = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
    try {
      const result = await request<{ invitation_token: string }>('/auth/local/invitations', { method: 'POST', body: { username: email }, csrf })
      setInvitation(result.invitation_token)
      try {
        await request('/auth/local/activate', { method: 'POST', body: { token: result.invitation_token, password } })
      } catch {
        setError('Account created but password setup failed. Use the invitation code below to activate it, or reinvite the account.')
        return
      }
      setInvitation(''); setCredentials({ email, password }); setUsername('')
      try { await refresh() } catch { setError('Account created, but the account list could not be refreshed.') }
    } catch (err) { setError(String(err)) } finally { setBusy(false) }
  }
  async function createScope(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(''); setMessage('')
    try { await request('/api/secure-dispatch/scopes', { method: 'POST', body: { kind, label: scopeName }, csrf }); setScopeName(''); setMessage('Scope created.'); await refresh() }
    catch (err) { setError(String(err)) } finally { setBusy(false) }
  }
  async function changeMapping(method: 'POST' | 'DELETE') {
    if (!scopeId || !subjectId.trim()) { setError('Choose a scope and enter a record ID.'); return }
    setBusy(true); setError(''); setMessage('')
    try {
      await request(`/api/secure-dispatch/scopes/${encodeURIComponent(scopeId)}/${resource}/${encodeURIComponent(subjectId.trim())}`, { method, csrf })
      setMessage(method === 'POST' ? 'Scope link added.' : 'Scope link removed.'); setSubjectId('')
    } catch (err) { setError(String(err)) } finally { setBusy(false) }
  }
  async function manageAccount(action: 'reinvite' | 'deactivate', account: Account) {
    if (!window.confirm(`Confirm ${action} for ${account.username}?`)) return
    setBusy(true); setError(''); setMessage(''); setInvitation('')
    try {
      const result = await request<{ invitation_token?: string }>(
        `/auth/local/accounts/${encodeURIComponent(account.id)}/${action}`, { method:'POST', csrf })
      setInvitation(result.invitation_token || '')
      setMessage(action === 'deactivate' ? 'Account deactivated and scope grants removed.' : 'A single-use code was issued.')
      await refresh()
    } catch (err) { setError(String(err)) } finally { setBusy(false) }
  }
  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!editingAccount) return
    if (newPassword !== confirmPassword) { setError('Passwords do not match.'); return }
    if (!window.confirm(`Set a new password for ${editingAccount.username}? Existing sessions will be signed out.`)) return
    setBusy(true); setError(''); setMessage(''); setInvitation(''); setCredentials(null)
    try {
      const result = await request<{ reset_token: string }>(`/auth/local/accounts/${encodeURIComponent(editingAccount.id)}/reset`, { method:'POST', csrf })
      try {
        await request('/auth/local/reset', { method:'POST', body:{ token:result.reset_token, password:newPassword } })
      } catch {
        setInvitation(result.reset_token)
        setError('Password update did not complete. The previous password is disabled. Use the reset code below on the Reset password sign-in page, or issue another reset.')
        return
      }
      setMessage(`Password updated for ${editingAccount.username}. Share it securely and ask the user to change it after signing in.`)
      setEditingAccount(null)
    } catch { setError('Unable to start the password reset. Check the account and try again.') }
    finally { setNewPassword(''); setConfirmPassword(''); setBusy(false) }
  }
  return <section className="stage2-panel stage2-admin" id="administration"><div className="stage2-section-heading"><span className="stage2-section-icon"><Settings2 size={19} aria-hidden="true" /></span><div><span className="stage2-eyebrow">ACCESS MANAGEMENT</span><h2>Administration</h2><p>Manage test accounts and explicit region or team links.</p></div></div>
    {error && <p className="stage2-error" role="alert">{error}</p>}{message && <p role="status">{message}</p>}
    <div className="stage2-admin-grid"><form className="stage2-admin-card" onSubmit={createAccount}><div className="stage2-card-heading"><span className="stage2-card-icon"><UserRoundPlus size={18} aria-hidden="true" /></span><div><h3>Create IT Support account</h3><p>Use their email as the username and generate a temporary password.</p></div></div><label>Email address<input required type="email" maxLength={254} value={username} onChange={event => setUsername(event.target.value)} placeholder="name@example.com" /></label><button disabled={busy}>Create account <ArrowUpRight size={15} aria-hidden="true" /></button></form>
    <form className="stage2-admin-card" onSubmit={createScope}><div className="stage2-card-heading"><span className="stage2-card-icon"><MapPinned size={18} aria-hidden="true" /></span><div><h3>Create an access scope</h3><p>Define a team or region for assignments.</p></div></div><div className="stage2-scope-fields"><label>Type<select value={kind} onChange={event => setKind(event.target.value as 'TEAM' | 'REGION')}><option value="TEAM">Team</option><option value="REGION">Region</option></select></label><label>Name<input required maxLength={120} value={scopeName} onChange={event => setScopeName(event.target.value)} placeholder="Enter a scope name" /></label></div><button disabled={busy}>Create scope <ArrowUpRight size={15} aria-hidden="true" /></button></form></div>
    {invitation && <div className="stage2-code" role="status"><strong>Single-use account code</strong><p>Copy it now and deliver it through an approved secure channel. It will not be shown again.</p><code>{invitation}</code><button type="button" onClick={() => setInvitation('')}>Hide</button></div>}
    {credentials && <div className="stage2-code" role="status"><strong>IT Support sign-in details</strong><p>Copy these details and send them through an approved secure channel. Ask the person to change their password after signing in. The password will not be shown again after closing this message.</p><p>Username: <strong>{credentials.email}</strong></p><p>Temporary password:</p><code>{credentials.password}</code><button type="button" onClick={() => setCredentials(null)}>Close</button></div>}
    <div className="stage2-admin-card stage2-admin-grid-spaced"><div className="stage2-card-heading"><span className="stage2-card-icon"><UsersRound size={18} aria-hidden="true" /></span><div><h3>IT Support accounts</h3><p>Manage each account directly. Existing passwords cannot be viewed.</p></div></div>{loadingAccounts ? <LoadingSkeleton kind="table" label="Loading accounts" columns={["Email / username", "Status", "Actions"]} /> : <div className="stage2-table-scroll"><table><thead><tr><th scope="col">Email / username</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead><tbody>{accounts.filter(account => account.role === 'IT_SUPPORT').map(account => <tr key={account.id}><td data-label="Email / username"><strong>{account.username}</strong><small>{account.id}</small></td><td data-label="Status"><span className={`stage2-status ${account.active ? 'is-active' : ''}`}>{account.active ? 'Active' : 'Inactive'}</span></td><td data-label="Actions"><div className="stage2-actions">{account.active ? <><button className="stage2-button-secondary" type="button" disabled={busy} onClick={() => { setEditingAccount(account); setNewPassword(''); setConfirmPassword(''); setError('') }}>Edit password</button><button className="stage2-button-danger" type="button" disabled={busy} onClick={() => void manageAccount('deactivate', account)}>Deactivate</button></> : <button className="stage2-button-secondary" type="button" disabled={busy} onClick={() => void manageAccount('reinvite', account)}>Reinvite</button>}</div></td></tr>)}{!accounts.some(account => account.role === 'IT_SUPPORT') && <tr><td colSpan={3}>{loadingAccounts ? 'Loading accounts…' : accountLoadFailed ? 'Accounts could not be loaded.' : 'No IT Support accounts yet.'}</td></tr>}</tbody></table></div>}
    {editingAccount && <form className="stage2-password-editor" onSubmit={resetPassword}><h3>Edit password for {editingAccount.username}</h3><p>Setting a new password signs out this account’s existing sessions.</p><div className="stage2-security-fields"><label>New password<input required minLength={12} maxLength={1024} type="password" autoComplete="new-password" value={newPassword} onChange={event => setNewPassword(event.target.value)} /></label><label>Confirm new password<input required minLength={12} maxLength={1024} type="password" autoComplete="new-password" value={confirmPassword} onChange={event => setConfirmPassword(event.target.value)} /></label></div><div className="stage2-actions"><button disabled={busy}>Save password</button><button className="stage2-button-secondary" type="button" disabled={busy} onClick={() => { setEditingAccount(null); setNewPassword(''); setConfirmPassword('') }}>Cancel</button></div></form>}</div>
    <div className="stage2-admin-card stage2-mapping"><div className="stage2-card-heading"><span className="stage2-card-icon"><ShieldCheck size={18} aria-hidden="true" /></span><div><h3>Assign a scope</h3><p>Link an account, case, or surveyor to a team or region.</p></div></div><div className="stage2-mapping-fields"><label>Scope<select aria-label="Scope" value={scopeId} onChange={event => setScopeId(event.target.value)}><option value="">Choose scope</option>{scopes.map(scope => <option key={scope.id} value={scope.id}>{scope.kind}: {scope.label}</option>)}</select></label><label>Record type<select value={resource} onChange={event => { setResource(event.target.value as 'grants' | 'cases' | 'surveyors'); setSubjectId('') }}><option value="grants">IT Support account</option><option value="cases">Case</option><option value="surveyors">Surveyor</option></select></label>{resource === 'grants' ? <label>IT Support account<select aria-label="IT Support account" value={subjectId} onChange={event => setSubjectId(event.target.value)}><option value="">Choose IT Support account</option>{accounts.filter(account => account.role === 'IT_SUPPORT' && account.active).map(account => <option key={account.id} value={account.id}>{account.username}</option>)}</select></label> : resource === 'cases' ? <label>Case<select value={cases.some(item => item.case_id === subjectId) ? subjectId : ''} onChange={event => setSubjectId(event.target.value)}><option value="">Choose a case</option>{cases.map(item => <option key={item.case_id} value={item.case_id}>{item.title} - {item.case_id}</option>)}</select></label> : <label>Surveyor<select value={surveyors.some(item => item.staff_id === subjectId) ? subjectId : ''} onChange={event => setSubjectId(event.target.value)}><option value="">Choose a surveyor</option>{surveyors.map(item => <option key={item.staff_id} value={item.staff_id}>{item.display_name} - {item.staff_id}</option>)}</select></label>}</div>{resource !== 'grants' && <label>Or enter a record ID<input value={subjectId} onChange={event => setSubjectId(event.target.value)} placeholder="Record ID" /></label>}<div className="stage2-actions"><button type="button" onClick={() => void changeMapping('POST')} disabled={busy}>Assign scope</button><button className="stage2-button-secondary" type="button" onClick={() => void changeMapping('DELETE')} disabled={busy}>Remove link</button></div></div>
    <div className="stage2-admin-footer"><small>Showing up to 100 accounts and scopes. Permissions are enforced by the server.</small><button className="stage2-button-secondary" type="button" aria-expanded={showAudit} onClick={() => setShowAudit(value => !value)}>{showAudit ? 'Hide access history' : 'View access history'}</button></div>{showAudit && <ScopeAudit />}
  </section>
}
