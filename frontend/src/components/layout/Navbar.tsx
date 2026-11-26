
import { useAuthStore } from '@/store/auth'
import { LogOut, User } from 'lucide-react'
import { useLocation } from 'react-router-dom'

export default function Navbar() {
  const logout = useAuthStore((s) => s.logout)
  const user = useAuthStore((s) => s.user)
  const location = useLocation()
  const section = location.pathname.includes('legal-guidance') ? 'Legal guidance' : location.pathname.includes('legal-search') ? 'Legal research' : location.pathname.includes('legal-documents') ? 'Document generator' : location.pathname.includes('upload') ? 'Document analysis' : 'Workspace'

  return (
    <header className="app-navbar h-20 bg-[#f7f8f5]/95 backdrop-blur border-b border-[#dfe6e1] flex items-center justify-between px-6 lg:px-9">
      <div><div className="eyebrow">{section}</div><div className="text-sm text-[#66736f] mt-1">Clarity for every legal decision</div></div>
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-2 text-sm text-[#14251f]">
          <span className="w-8 h-8 rounded-full bg-[#dcefe7] text-[#17624d] flex items-center justify-center"><User className="w-4 h-4" /></span>
          <span className="hidden sm:inline">{user?.email || 'User'}</span>
        </div>
        <button onClick={logout} aria-label="Log out" title="Log out" className="text-[#66736f] hover:text-[#b94b45] transition">
          <LogOut className="w-5 h-5" />
        </button>
      </div>
    </header>
  )
}
