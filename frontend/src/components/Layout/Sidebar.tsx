import { ShieldCheck, type LucideIcon } from 'lucide-react'

type Link = { id: string; label: string; icon: LucideIcon }

export default function Sidebar({ links, page }: { links: Link[]; page: string }) {
  return <aside className="stage2-sidebar"><div className="stage2-sidebar-heading">WORKSPACE <span className="stage2-nav-hint">Swipe to see more</span></div><nav className="stage2-sidebar-nav" aria-label="Workspace pages">{links.map(link => <a key={link.id} href={`#${link.id}`} className={page === link.id ? 'is-active' : ''} aria-current={page === link.id ? 'page' : undefined}><link.icon size={18} aria-hidden="true" /><span>{link.label}</span></a>)}</nav><div className="stage2-sidebar-footer"><ShieldCheck size={17} aria-hidden="true" /><span>Staging workspace<small>Restricted access</small></span></div></aside>
}
