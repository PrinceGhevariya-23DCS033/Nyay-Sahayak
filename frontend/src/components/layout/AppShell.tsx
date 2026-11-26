
import Sidebar from './Sidebar'
import Navbar from './Navbar'

export default function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="app-frame flex h-screen bg-[#f7f8f5]">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <Navbar />
        <main className="app-main flex-1 overflow-y-auto p-7 lg:p-9">{children}</main>
      </div>
    </div>
  )
}
