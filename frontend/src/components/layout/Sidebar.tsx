
import { NavLink } from 'react-router-dom'
import { LayoutDashboard, Upload, Files, AlertCircle, FileText, Settings, Scale, Search, PenLine } from 'lucide-react'

const links = [
  { to: '/app', label: 'Home', icon: <LayoutDashboard className="w-5 h-5" /> },
  { to: '/app/upload', label: 'Upload', icon: <Upload className="w-5 h-5" /> },
  { to: '/app/documents', label: 'Documents', icon: <Files className="w-5 h-5" /> },
  { to: '/app/legal-guidance', label: 'Legal Guidance', icon: <Scale className="w-5 h-5" /> },
  { to: '/app/legal-search', label: 'Legal Search', icon: <Search className="w-5 h-5" /> },
  { to: '/app/legal-documents', label: 'Doc Generator', icon: <PenLine className="w-5 h-5" /> },
  { to: '/app/human-review', label: 'Human Review', icon: <AlertCircle className="w-5 h-5" /> },
  { to: '/app/reports', label: 'Reports', icon: <FileText className="w-5 h-5" /> },
  { to: '/app/settings', label: 'Settings', icon: <Settings className="w-5 h-5" /> },
]

export default function Sidebar() {
  return (
    <aside className="app-sidebar w-64 bg-[#102f27] text-white border-r border-[#24483e] flex flex-col shrink-0">
      <div className="sidebar-brand h-20 flex items-center px-6 border-b border-[#24483e] font-semibold gap-3">
        <div className="w-9 h-9 rounded-xl bg-[#dcefe7] text-[#17624d] flex items-center justify-center"><Scale className="w-5 h-5" /></div>
        <div><div className="tracking-tight">Nyay-Sahayak</div><div className="text-[10px] text-[#9fc4b7] tracking-[.14em] uppercase">Legal intelligence</div></div>
      </div>
      <nav className="flex-1 p-4 space-y-1">
        {links.map((l) => (
          <NavLink
            key={l.to}
            to={l.to}
            end
            className={({ isActive }) =>
              `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition ${isActive ? 'bg-[#dcefe7] text-[#0e3f33]' : 'text-[#b4cec5] hover:bg-[#1b493d] hover:text-white'}`
            }
          >
            {l.icon}
            {l.label}
          </NavLink>
        ))}
      </nav>
    </aside>
  )
}
