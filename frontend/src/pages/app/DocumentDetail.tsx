import { useParams, NavLink, Routes, Route } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api-client'
import { FileText, Flag, List, Users, MessageSquare, Download, Loader2, AlertCircle, ShieldAlert, CheckCircle2, AlertTriangle, Lightbulb, Info } from 'lucide-react'
import ChatInterface from '@/components/chat/ChatInterface'
import EngagingLoader from '@/components/common/EngagingLoader'
import { useEffect, useRef, useState } from 'react'

export default function DocumentDetail() {
  const { id } = useParams()
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const [pollError, setPollError] = useState('')

  const { data: doc, isLoading, error, refetch } = useQuery({
    queryKey: ['document', id],
    queryFn: async () => (await api.get(`/documents/${id}`, { timeout: 15000 })).data,
    staleTime: 5000,
    refetchOnWindowFocus: false,
  })

  // Poll for status when document is processing
  useEffect(() => {
    if (!doc) return
    if (doc.status === 'completed' || doc.status === 'failed') {
      if (intervalRef.current) {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
      return
    }

    // Document is still processing - poll every 3 seconds
    if (!intervalRef.current) {
      intervalRef.current = setInterval(() => {
        refetch().catch((e: any) => {
          setPollError(e?.response?.data?.detail || 'Failed to refresh status')
        })
      }, 3000)
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current)
        intervalRef.current = null
      }
    }
  }, [doc?.status, doc?.id, refetch])

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading document details...
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-xl flex items-start gap-3">
        <AlertCircle className="w-5 h-5 text-red-600 mt-0.5 shrink-0" />
        <div className="text-sm text-red-700">Failed to load document. {(error as any)?.response?.data?.detail || 'Please try again.'}</div>
      </div>
    )
  }

  if (!doc) return <div className="text-gray-500">Document not found.</div>

  if (doc.status === 'failed') {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">{doc.filename}</h1>
        <div className="p-6 bg-red-50 border border-red-200 rounded-xl flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-600 mt-0.5 shrink-0" />
          <div>
            <div className="text-sm font-semibold text-red-800 mb-1">Processing Failed</div>
            <div className="text-sm text-red-700">{doc.error || 'Document processing failed on the server.'}</div>
          </div>
        </div>
      </div>
    )
  }

  if (doc.status !== 'completed') {
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-bold">{doc.filename}</h1>
        <EngagingLoader stage={doc.processing_stage} message="AI Legal Engine is analyzing document clauses, evaluating risk levels, and generating legal insights..." />
        {pollError && <div className="text-xs text-red-500 mt-1">{pollError}</div>}
      </div>
    )
  }

  const downloadReport = async () => {
    try {
      const response = await api.get(`/report/${id}`, { responseType: 'blob' })
      const url = URL.createObjectURL(new Blob([response.data], { type: 'application/json' }))
      const anchor = document.createElement('a')
      anchor.href = url
      anchor.download = `${doc.filename.replace(/\.[^.]+$/, '')}-report.json`
      document.body.appendChild(anchor)
      anchor.click()
      anchor.remove()
      URL.revokeObjectURL(url)
    } catch (e) {
      setPollError('Unable to download the report.')
    }
  }

  const tabs = [
    { to: `/app/documents/${id}`, end: true, label: 'Detailed Summary', icon: <FileText className="w-4 h-4" /> },
    { to: `/app/documents/${id}/clauses`, label: 'Clauses', icon: <List className="w-4 h-4" /> },
    { to: `/app/documents/${id}/red-flags`, label: 'Risk & Red Flags', icon: <Flag className="w-4 h-4" /> },
    { to: `/app/documents/${id}/entities`, label: 'Entities', icon: <Users className="w-4 h-4" /> },
    { to: `/app/documents/${id}/chat`, label: 'AI Legal Chat', icon: <MessageSquare className="w-4 h-4" /> },
  ]

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">{doc.filename}</h1>
          <p className="text-sm text-gray-500">
            {doc.document_type} • Risk Score:{' '}
            <span className={`font-bold ${doc.risk_score > 60 ? 'text-red-600' : doc.risk_score > 30 ? 'text-amber-600' : 'text-green-600'}`}>
              {doc.risk_score}/100
            </span>
          </p>
        </div>
        <button onClick={downloadReport} className="flex items-center gap-2 px-4 py-2 border rounded-lg hover:bg-gray-50 text-sm font-medium">
          <Download className="w-4 h-4" /> Download Full Report
        </button>
      </div>

      <div className="flex gap-2 border-b">
        {tabs.map((t) => (
          <NavLink
            key={t.to}
            to={t.to}
            end={t.end}
            className={({ isActive }: { isActive: boolean }) =>
              `flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition ${isActive ? 'border-blue-600 text-blue-700' : 'border-transparent text-gray-500 hover:text-gray-700'}`
            }
          >
            {t.icon} {t.label}
          </NavLink>
        ))}
      </div>

      <div className="bg-white border rounded-xl p-6 shadow-sm">
        <Routes>
          <Route index element={<SummaryTab doc={doc} />} />
          <Route path="clauses" element={<ClausesTab doc={doc} />} />
          <Route path="red-flags" element={<RedFlagsTab doc={doc} />} />
          <Route path="entities" element={<EntitiesTab doc={doc} />} />
          <Route path="chat" element={<ChatInterface documentId={id!} />} />
        </Routes>
      </div>
    </div>
  )
}

function SummaryTab({ doc }: { doc: any }) {
  const s = doc.summary || {}
  const detailedSummary = typeof s === 'string' ? s : (s.detailed_summary || s.executive_summary || 'Detailed summary unavailable.')
  const keyTakeaways = Array.isArray(s.key_takeaways) ? s.key_takeaways : []
  const eli5 = s.eli5 || ''

  return (
    <div className="space-y-6">
      {/* 1 Single Comprehensive Detailed Summary Card */}
      <div className="bg-gradient-to-br from-slate-50 to-blue-50/30 border border-blue-100 rounded-xl p-6 shadow-xs">
        <div className="flex items-center gap-2 mb-4 pb-3 border-b border-blue-100">
          <FileText className="w-5 h-5 text-blue-600" />
          <h2 className="text-lg font-bold text-gray-900">Detailed Document Analysis & Summary</h2>
        </div>
        <div className="text-sm text-gray-800 leading-relaxed whitespace-pre-line font-normal">
          {detailedSummary}
        </div>
      </div>

      {/* Key Takeaways Section if present */}
      {keyTakeaways.length > 0 && (
        <div className="bg-white border rounded-xl p-5 shadow-xs">
          <div className="flex items-center gap-2 mb-3 text-sm font-semibold text-gray-900">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" /> Key Contract Takeaways
          </div>
          <ul className="space-y-2">
            {keyTakeaways.map((item: string, idx: number) => (
              <li key={idx} className="flex items-start gap-2.5 text-sm text-gray-700">
                <span className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-2 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Plain English ELI5 Explanation */}
      {eli5 && (
        <div className="p-4 bg-amber-50/80 border border-amber-200/70 rounded-xl flex items-start gap-3">
          <Lightbulb className="w-5 h-5 text-amber-600 mt-0.5 shrink-0" />
          <div>
            <div className="text-xs uppercase font-bold text-amber-900 mb-0.5">Plain-English Overview (ELI5)</div>
            <div className="text-sm text-amber-800">{eli5}</div>
          </div>
        </div>
      )}
    </div>
  )
}

function ClausesTab({ doc }: { doc: any }) {
  const clauses = doc.clauses || []
  return (
    <div className="space-y-3">
      {clauses.length === 0 ? <p className="text-gray-500">No clauses detected.</p> : clauses.map((c: any) => (
        <div key={c.clause_id} className="border rounded-lg p-4">
          <div className="flex items-center justify-between mb-2">
            <div className="font-semibold text-sm">{c.heading || c.clause_id}</div>
            <div className="text-xs text-gray-400">Page {c.page_number}</div>
          </div>
          <p className="text-sm text-gray-700 line-clamp-3">{c.clause_text}</p>
        </div>
      ))}
    </div>
  )
}

function RedFlagsTab({ doc }: { doc: any }) {
  const flags = doc.red_flags || []
  const explanations = doc.metadata_json?.clause_explanations || []
  const expMap = Object.fromEntries(explanations.map((e: any) => [e.clause_id, e]))
  const llmRisk = doc.metadata_json?.llm_risk_analysis || {}

  const overallExplanation = llmRisk.overall_risk_explanation || ''
  const riskLevel = llmRisk.risk_level || (doc.risk_score > 60 ? 'HIGH' : doc.risk_score > 30 ? 'MEDIUM' : 'LOW')
  const riskDrivers = llmRisk.key_risk_drivers || []
  const mitigations = llmRisk.mitigation_recommendations || []

  return (
    <div className="space-y-6">
      {/* LLM Risk Analysis Header & Explanation Section */}
      <div className="bg-slate-900 text-white rounded-xl p-6 shadow-md border border-slate-800">
        <div className="flex items-center justify-between mb-4 pb-3 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-red-400" />
            <h2 className="text-lg font-bold">AI Legal LLM Risk Analysis & Rationale</h2>
          </div>
          <span className={`px-3 py-1 rounded-full text-xs font-bold uppercase ${riskLevel === 'HIGH' ? 'bg-red-500/20 text-red-400 border border-red-500/30' : riskLevel === 'MEDIUM' ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30' : 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'}`}>
            {riskLevel} RISK ({doc.risk_score}/100)
          </span>
        </div>

        {/* Detailed Risk Explanation */}
        {overallExplanation ? (
          <div className="mb-5 bg-slate-800/80 rounded-lg p-4 text-sm text-slate-200 leading-relaxed border border-slate-700">
            <div className="text-xs font-semibold text-blue-400 uppercase tracking-wider mb-1 flex items-center gap-1.5">
              <Info className="w-3.5 h-3.5" /> LLM Risk Assessment Statement
            </div>
            {overallExplanation}
          </div>
        ) : (
          <div className="mb-5 text-sm text-slate-300">
            Automated legal risk evaluation based on flagged terms and contract obligation analysis.
          </div>
        )}

        {/* Key Risk Drivers Breakdown */}
        {riskDrivers.length > 0 && (
          <div className="mb-5">
            <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Key Identified Risk Drivers</div>
            <div className="grid sm:grid-cols-2 gap-3">
              {riskDrivers.map((driver: any, idx: number) => (
                <div key={idx} className="bg-slate-800/50 border border-slate-700/60 rounded-lg p-3">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-bold text-slate-200">{driver.category}</span>
                    <span className={`text-[10px] font-bold uppercase px-1.5 py-0.5 rounded ${driver.severity === 'HIGH' ? 'bg-red-500/30 text-red-300' : driver.severity === 'MEDIUM' ? 'bg-amber-500/30 text-amber-200' : 'bg-blue-500/30 text-blue-200'}`}>
                      {driver.severity}
                    </span>
                  </div>
                  <p className="text-xs text-slate-300 leading-normal">{driver.explanation}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Mitigation Recommendations */}
        {mitigations.length > 0 && (
          <div className="bg-indigo-950/60 border border-indigo-500/30 rounded-lg p-4">
            <div className="text-xs font-bold text-indigo-300 uppercase tracking-wider mb-2 flex items-center gap-1.5">
              <Lightbulb className="w-4 h-4 text-amber-400" /> Actionable Negotiation & Mitigation Tips
            </div>
            <ul className="space-y-1.5 text-xs text-indigo-100">
              {mitigations.map((tip: string, idx: number) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="text-amber-400 font-bold">•</span>
                  <span>{tip}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Flagged Clauses & Explanations List */}
      <div className="space-y-3">
        <h3 className="text-md font-bold text-gray-900 pt-2">Flagged Clause Explanations</h3>
        {flags.length === 0 ? (
          <p className="text-gray-500 text-sm">No specific clause red flags detected.</p>
        ) : (
          flags.map((f: any) => {
            const exp = expMap[f.clause_id]
            return (
              <div key={f.rule_id + f.clause_id} className="border-l-4 border-red-500 bg-red-50/70 border border-red-100 p-4 rounded-r-lg shadow-xs">
                <div className="flex items-center justify-between mb-2">
                  <span className="font-bold text-sm text-red-900">{f.category}</span>
                  <span className="text-xs font-bold uppercase bg-red-200 text-red-900 px-2 py-0.5 rounded">{f.severity}</span>
                </div>
                <p className="text-sm text-gray-800 mb-2">
                  Trigger Phrase: <span className="font-mono text-xs bg-white px-1.5 py-0.5 rounded border border-red-200">{f.trigger_text}</span>
                </p>
                {exp && (
                  <div className="text-sm space-y-1.5 pt-2 border-t border-red-200/60">
                    <p><span className="font-semibold text-gray-900">LLM Explanation:</span> <span className="text-gray-700">{exp.explanation}</span></p>
                    <p><span className="font-semibold text-gray-900">Why it matters:</span> <span className="text-gray-700">{exp.why_it_matters}</span></p>
                    <p><span className="font-semibold text-gray-900">Negotiation Suggestion:</span> <span className="text-gray-700">{exp.negotiation_suggestion}</span></p>
                  </div>
                )}
              </div>
            )
          })
        )}
      </div>
    </div>
  )
}

function EntitiesTab({ doc }: { doc: any }) {
  const entities = doc.entities || []
  return (
    <div>
      <table className="w-full text-sm">
        <thead className="bg-gray-50 text-gray-600">
          <tr>
            <th className="text-left px-4 py-2">Type</th>
            <th className="text-left px-4 py-2">Value</th>
            <th className="text-left px-4 py-2">Clause</th>
          </tr>
        </thead>
        <tbody>
          {entities.length === 0 ? (
            <tr>
              <td colSpan={3} className="px-4 py-6 text-center text-gray-400">
                No entities found.
              </td>
            </tr>
          ) : (
            entities.map((e: any, i: number) => (
              <tr key={i} className="border-t">
                <td className="px-4 py-2 font-medium">{e.type}</td>
                <td className="px-4 py-2">{e.value}</td>
                <td className="px-4 py-2 text-gray-500">{e.clause_id || '—'}</td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  )
}
