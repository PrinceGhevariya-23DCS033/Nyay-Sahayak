
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '@/lib/api-client'
import { CheckCircle, XCircle } from 'lucide-react'

export default function HumanReview() {
  const qc = useQueryClient()
  const { data: queue } = useQuery({
    queryKey: ['human-review'],
    queryFn: async () => (await api.get('/human-review/')).data
  })

  const mutation = useMutation({
    mutationFn: ({ docId, clauseId, status }: any) =>
      api.post(`/human-review/${docId}/review/${clauseId}?status=${status}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['human-review'] })
  })

  if (!queue || queue.length === 0) return <div className="app-surface p-8 text-center text-gray-500">No items pending human review.</div>

  return (
    <div className="max-w-5xl mx-auto">
      <div className="eyebrow mb-2">Quality review</div><h1 className="text-3xl lg:text-4xl font-semibold mb-7">Human Review Queue</h1>
      <div className="space-y-3">
        {queue.map((item: any) => (
          <div key={item.clause_id + item.document_id} className="app-surface p-4 flex items-center justify-between gap-4">
            <div>
              <div className="font-semibold text-sm">{item.filename} — {item.category}</div>
              <div className="text-xs text-gray-500">Clause {item.clause_id} • {item.reason}</div>
            </div>
            <div className="flex gap-2">
              <button onClick={() => mutation.mutate({ docId: item.document_id, clauseId: item.clause_id, status: 'reviewed' })} className="flex items-center gap-1 px-3 py-1.5 text-xs bg-green-100 text-green-700 rounded-lg hover:bg-green-200"><CheckCircle className="w-3 h-3" /> Reviewed</button>
              <button onClick={() => mutation.mutate({ docId: item.document_id, clauseId: item.clause_id, status: 'dismissed' })} className="flex items-center gap-1 px-3 py-1.5 text-xs bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200"><XCircle className="w-3 h-3" /> Dismiss</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
