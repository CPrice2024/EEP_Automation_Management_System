import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import Sidebar from './Sidebar'
import OwnerCredit from './OwnerCredit'

type Link = { id: string; label: string; icon: LucideIcon }

export default function MainLayout({ links, page, children }: { links: Link[]; page: string; children: ReactNode }) {
  return <div className="stage2-workspace-layout">
    <a className="stage2-skip-link" href="#workspace-content" onClick={event => { event.preventDefault(); document.getElementById('workspace-content')?.focus() }}>Skip to page content</a>
    <Sidebar links={links} page={page} />
    <div id="workspace-content" tabIndex={-1} className="stage2-page-content">{children}<OwnerCredit /></div>
  </div>
}
