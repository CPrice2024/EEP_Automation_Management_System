import { Moon, Network, ShieldCheck, Sun } from 'lucide-react'
import type { Session } from '../../types/workspace'
import ownerLogo from '../../assets/environiqa-logo-black.png'

export default function Header({ session, theme, onToggleTheme, onOpenRelationships }: { session: Session; theme: 'day' | 'night'; onToggleTheme: () => void; onOpenRelationships: () => void }) {
  const target = theme === 'day' ? 'night' : 'day'
  return <header><div className="stage2-brand"><span className="stage2-brand-mark"><img src={ownerLogo} alt="" /></span><div><strong>Environiqa Engineering</strong></div></div><div className="stage2-header-actions"><button className="relationship-trigger" type="button" onClick={onOpenRelationships} aria-haspopup="dialog" aria-label="Open substation diagram"><Network size={17} aria-hidden="true" /><span>Substation diagram</span></button><span className="stage2-role-badge"><ShieldCheck size={14} aria-hidden="true" /> {session.role === 'ADMIN' ? 'Administrator' : 'IT Support'}</span><button className="stage2-theme-toggle" type="button" onClick={onToggleTheme} aria-label={`Switch to ${target} mode`} title={`Switch to ${target} mode`}>{theme === 'day' ? <Moon size={17} aria-hidden="true" /> : <Sun size={17} aria-hidden="true" />}<span>{theme === 'day' ? 'Night mode' : 'Day mode'}</span></button></div></header>
}
