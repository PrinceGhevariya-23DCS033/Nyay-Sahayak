import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '@/lib/api-client'
import { Loader2 } from 'lucide-react'

export default function Documents() {
  const { data: docs, isLoading, error } = useQuery({
    queryKey: ['documents'],
    queryFn: async () => (await api.get('/documents/')).data,
    staleTime: 10000,
    refetchOnWindowFocus: false,
  })

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading documents...
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
        Failed to load documents. Please try again.
      </div>
    )
  }

  return (
    <div className="max-w-7xl mx-auto">
      <div className="mb-7"><div className="eyebrow mb-2">Document analysis</div><h1 className="text-3xl lg:text-4xl font-semibold">Your documents</h1><p className="text-[#66736f] mt-2">Open a completed review or keep an eye on processing files.</p></div>
      <div className="app-surface overflow-hidden">
        {(!docs || docs.length === 0) ? (
          <div className="p-8 text-center text-gray-500">No documents found.</div>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-[#f7f8f5] text-[#66736f]">
              <tr><th className="text-left px-6 py-3">Name</th><th className="text-left px-6 py-3">Type</th><th className="text-left px-6 py-3">Risk Score</th><th className="text-left px-6 py-3">Status</th><th className="text-left px-6 py-3">Date</th></tr>
            </thead>
            <tbody>
              {docs.map((d: any) => (
                <tr key={d.id} className="border-t border-[#dfe6e1] hover:bg-[#f7f8f5]">
                  <td className="px-6 py-3"><Link to={`/app/documents/${d.id}`} className="text-[#17624d] hover:underline font-medium">{d.filename}</Link></td>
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
                  <td className="px-6 py-3 text-gray-500">{new Date(d.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
