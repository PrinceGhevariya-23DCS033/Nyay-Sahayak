
import { useAuthStore } from '@/store/auth'

export default function Settings() {
  const user = useAuthStore((s) => s.user)

  return (
    <div className="max-w-3xl mx-auto">
      <div className="eyebrow mb-2">Workspace</div><h1 className="text-3xl lg:text-4xl font-semibold mb-7">Settings</h1>
      <div className="app-surface p-6 max-w-xl">
        <h2 className="font-semibold mb-4">Account</h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">Email</label>
            <div className="px-3 py-2 bg-gray-50 border rounded-lg text-sm">{user?.email}</div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-600 mb-1">Full Name</label>
            <div className="px-3 py-2 bg-gray-50 border rounded-lg text-sm">{user?.full_name || '—'}</div>
          </div>
        </div>
      </div>
    </div>
  )
}
