import { Moon, ShieldCheck, Sun } from 'lucide-react'
import type { Session } from '../../types/workspace'
import ownerLogo from '../../assets/environiqa-logo-black.png'

export default function Header({ session, busy, onLogout, theme, onToggleTheme }: { session: Session; busy: boolean; onLogout: () => void; theme: 'day' | 'night'; onToggleTheme: () => void }) {
  const target = theme === 'day' ? 'night' : 'day'
  return <header><div className="stage2-brand"><span className="stage2-brand-mark"><img src={ownerLogo} alt="" /></span><div><strong>Environiqa Engineering</strong></div></div><div className="stage2-header-actions"><span className="stage2-role-badge"><ShieldCheck size={14} aria-hidden="true" /> {session.role === 'ADMIN' ? 'Administrator' : 'IT Support'}</span><button className="stage2-theme-toggle" type="button" onClick={onToggleTheme} aria-label={`Switch to ${target} mode`} title={`Switch to ${target} mode`}>{theme === 'day' ? <Moon size={17} aria-hidden="true" /> : <Sun size={17} aria-hidden="true" />}<span>{theme === 'day' ? 'Night mode' : 'Day mode'}</span></button><button className="stage2-signout" type="button" onClick={onLogout} disabled={busy}>Sign out</button></div></header>
}
