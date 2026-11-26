import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '@/lib/api-client'
import { Upload, FileText, AlertTriangle, Clock, Loader2 } from 'lucide-react'

export default function Home() {
  const { data: docs, isLoading, error } = useQuery({
    queryKey: ['documents'],
    queryFn: async () => (await api.get('/documents/')).data,
    staleTime: 10000,
    refetchOnWindowFocus: false,
  })

  const recent = docs?.slice(0, 5) || []
  const highRisk = docs?.filter((d: any) => (d.risk_score || 0) > 60).length || 0
  const processing = docs?.filter((d: any) => d.status === 'processing' || d.status === 'uploaded').length || 0

  return (
    <div className="space-y-7 max-w-7xl mx-auto">
      <div><div className="eyebrow mb-2">Your legal workspace</div><h1 className="text-3xl lg:text-4xl font-semibold">Good to see you.</h1><p className="text-[#66736f] mt-2">A clear view of your documents and the work still in motion.</p></div>
      <div className="grid md:grid-cols-4 gap-4">
        <StatCard icon={<FileText className="w-6 h-6 text-blue-600" />} label="Total Documents" value={docs?.length || 0} loading={isLoading} />
        <StatCard icon={<AlertTriangle className="w-6 h-6 text-red-500" />} label="High Risk" value={highRisk} loading={isLoading} />
        <StatCard icon={<Clock className="w-6 h-6 text-amber-500" />} label="Processing" value={processing} loading={isLoading} />
        <Link to="/app/upload" className="flex items-center justify-center gap-2 bg-[#17624d] text-white rounded-xl p-4 hover:bg-[#0e3f33] font-semibold transition shadow-sm">
          <Upload className="w-5 h-5" /> Upload New
        </Link>
      </div>

      {error && (
        <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
          Failed to load dashboard data. Please refresh the page.
        </div>
      )}

      <div className="app-surface overflow-hidden">
        <div className="px-6 py-5 border-b border-[#dfe6e1] flex items-center justify-between"><div><div className="font-semibold">Recent documents</div><div className="text-xs text-[#66736f] mt-1">Your latest analysis activity</div></div><Link to="/app/documents" className="text-sm text-[#17624d] font-semibold">View all</Link></div>
        {recent.length === 0 ? (
          <div className="p-8 text-center text-gray-500">No documents yet. Upload your first legal document.</div>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-[#f7f8f5] text-[#66736f]">
              <tr>
                <th className="text-left px-6 py-3">Name</th>
                <th className="text-left px-6 py-3">Type</th>
                <th className="text-left px-6 py-3">Risk</th>
                <th className="text-left px-6 py-3">Status</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((d: any) => (
                <tr key={d.id} className="border-t border-[#dfe6e1] hover:bg-[#f7f8f5]">
                  <td className="px-6 py-3">
                    <Link to={`/app/documents/${d.id}`} className="text-[#17624d] hover:underline font-medium">{d.filename}</Link>
                  </td>
                  <td className="px-6 py-3">{d.document_type || '—'}</td>
                  <td className="px-6 py-3">
                    <span className={`px-2 py-1 rounded-full text-xs font-medium ${(d.risk_score || 0) > 60 ? 'bg-red-100 text-red-700' : (d.risk_score || 0) > 30 ? 'bg-amber-100 text-amber-700' : 'bg-green-100 text-green-700'}`}>
                      {d.risk_score ?? '—'}
                    </span>
                  </td>
                  <td className="px-6 py-3 capitalize">
                    <span className={`text-xs font-medium ${d.status === 'completed' ? 'text-green-600' : d.status === 'failed' ? 'text-red-600' : 'text-amber-600'}`}>
                      {d.status}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}

function StatCard({ icon, label, value, loading }: { icon: React.ReactNode; label: string; value: number; loading?: boolean }) {
  return (
    <div className="app-surface p-4 flex items-center gap-4">
      <div className="p-3 bg-[#dcefe7] rounded-xl">{icon}</div>
      <div>
        {loading ? (
          <Loader2 className="w-5 h-5 animate-spin text-gray-400" />
        ) : (
          <div className="text-2xl font-bold">{value}</div>
        )}
        <div className="text-sm text-gray-500">{label}</div>
      </div>
    </div>
  )
}
