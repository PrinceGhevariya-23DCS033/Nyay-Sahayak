import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api-client'
import { Download, Loader2, AlertCircle } from 'lucide-react'
import { useState } from 'react'

export default function Reports() {
  const [downloading, setDownloading] = useState<number | null>(null)
  const { data: docs, isLoading, error } = useQuery({
    queryKey: ['documents'],
    queryFn: async () => (await api.get('/documents/')).data,
    refetchOnWindowFocus: false,
  })

  const completed = docs?.filter((d: any) => d.status === 'completed') || []

  const downloadReport = async (doc: any) => {
    setDownloading(doc.id)
    try {
      const response = await api.get(`/report/${doc.id}`, { responseType: 'blob' })
      const blob = new Blob([response.data], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `${doc.filename.replace(/\.[^.]+$/, '')}-report.json`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } finally {
      setDownloading(null)
    }
  }

  return (
    <div className="max-w-5xl mx-auto">
      <div className="eyebrow mb-2">Document analysis</div><h1 className="text-3xl lg:text-4xl font-semibold mb-7">Reports</h1>
      {isLoading && <div className="flex items-center gap-2 text-gray-500"><Loader2 className="w-5 h-5 animate-spin" /> Loading reports...</div>}
      {error && <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700 flex items-center gap-2"><AlertCircle className="w-4 h-4" /> Failed to load reports.</div>}
      {!isLoading && !error && <div className="space-y-3">
        {completed.length === 0 ? <p className="text-gray-500">No completed documents yet.</p> : completed.map((d: any) => (
          <div key={d.id} className="app-surface p-4 flex items-center justify-between gap-4">
            <div>
              <div className="font-medium">{d.filename}</div>
              <div className="text-xs text-gray-500">{d.document_type || 'Unknown type'} • Risk: {d.risk_score ?? '—'}</div>
            </div>
            <button onClick={() => downloadReport(d)} disabled={downloading === d.id} className="flex items-center gap-2 px-3 py-1.5 text-sm border rounded-lg hover:bg-gray-50 disabled:opacity-50">
              {downloading === d.id ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
              {downloading === d.id ? 'Downloading...' : 'JSON Report'}
            </button>
          </div>
        ))}
      </div>}
    </div>
  )
}
