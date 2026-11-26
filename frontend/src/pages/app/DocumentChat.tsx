import { useState, useRef, useEffect } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/lib/api-client'
import {
  sendDocumentChat,
  INDIAN_STATES,
  LANGUAGES,
  type DocumentChatResponse,
} from '@/lib/legalApi'
import { Send, Loader2, AlertCircle, FileText, ExternalLink, ArrowLeft } from 'lucide-react'
import SourceCard from '@/components/legal/SourceCard'

type ChatMessage = {
  role: 'user' | 'assistant'
  text: string
  meta?: DocumentChatResponse
}

export default function DocumentChat() {
  const { id } = useParams()
  const documentId = Number(id)
  const [message, setMessage] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [conversationId, setConversationId] = useState<number | undefined>()
  const [state, setState] = useState('')
  const [language, setLanguage] = useState('en')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  const { data: doc, isLoading: docLoading, error: docError } = useQuery({
    queryKey: ['document', id],
    queryFn: async () => (await api.get(`/documents/${id}`)).data,
    enabled: !!id && !isNaN(documentId),
    staleTime: 10000,
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const send = async () => {
    if (!message.trim() || isNaN(documentId)) return
    const text = message.trim()
    setMessages((m) => [...m, { role: 'user', text }])
    setMessage('')
    setLoading(true)
    setError('')
    try {
      const res = await sendDocumentChat(documentId, {
        message: text,
        conversation_id: conversationId,
        state: state || undefined,
        language,
      })
      setConversationId(res.conversation_id)
      setMessages((m) => [...m, { role: 'assistant', text: res.answer, meta: res }])
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string }
      const msg = err.response?.data?.detail || err.message || 'Could not get a response.'
      setError(msg)
      setMessages((m) => [...m, { role: 'assistant', text: 'Sorry, I could not answer that right now.' }])
    } finally {
      setLoading(false)
    }
  }

  if (docLoading) {
    return (
      <div className="flex items-center justify-center h-64 text-gray-500">
        <Loader2 className="w-6 h-6 animate-spin mr-2" /> Loading document...
      </div>
    )
  }

  if (docError || !doc) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
        Document not found. <Link to="/app/documents" className="underline">Back to documents</Link>
      </div>
    )
  }

  const clauses = doc.clauses || []

  return (
    <div className="h-[calc(100vh-8rem)] flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <Link to="/app/documents" className="p-2 hover:bg-gray-100 rounded-lg transition">
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <h1 className="text-xl font-bold">{doc.filename}</h1>
            <p className="text-xs text-gray-500">Document Chat — clauses + Indian law</p>
          </div>
        </div>
        <div className="flex gap-2">
          <select
            value={state}
            onChange={(e) => setState(e.target.value)}
            className="border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">All states</option>
            {INDIAN_STATES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
          <select
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="border rounded-lg px-2 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {LANGUAGES.map((l) => (
              <option key={l.code} value={l.code}>{l.label}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex-1 grid lg:grid-cols-2 gap-4 min-h-0">
        {/* Document panel */}
        <div className="bg-white border rounded-xl flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b bg-gray-50 flex items-center gap-2">
            <FileText className="w-4 h-4 text-gray-500" />
            <span className="text-sm font-semibold">Document Clauses</span>
            <span className="text-xs text-gray-400">({clauses.length})</span>
          </div>
          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {clauses.length === 0 ? (
              <p className="text-sm text-gray-400 text-center py-8">No clauses extracted yet.</p>
            ) : (
              clauses.map((c: { clause_id: string; heading?: string; clause_text: string; page_number?: number }) => (
                <div key={c.clause_id} className="border rounded-lg p-3 text-sm">
                  <div className="flex justify-between mb-1">
                    <span className="font-medium text-gray-800">{c.heading || c.clause_id}</span>
                    {c.page_number && <span className="text-xs text-gray-400">p.{c.page_number}</span>}
                  </div>
                  <p className="text-gray-600 text-xs line-clamp-4">{c.clause_text}</p>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Chat panel */}
        <div className="bg-white border rounded-xl flex flex-col overflow-hidden">
          <div className="px-4 py-3 border-b bg-gray-50">
            <span className="text-sm font-semibold">Legal Chat</span>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {messages.length === 0 && (
              <div className="text-center text-gray-400 text-sm py-12">
                Ask about clauses, obligations, or how Indian law applies to this document.
              </div>
            )}
            {messages.map((msg, i) => (
              <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[90%] px-4 py-3 rounded-xl text-sm ${
                  msg.role === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-50 text-gray-800 border'
                }`}>
                  <div className="whitespace-pre-wrap">{msg.text}</div>
                  {msg.meta && (
                    <div className="mt-3 pt-3 border-t border-gray-200 space-y-2">
                      <div className="text-xs text-gray-500">
                        {msg.meta.document_clauses_used} clause(s) · {msg.meta.legal_sources_used} legal source(s)
                      </div>
                      {msg.meta.acts?.length > 0 && (
                        <div className="space-y-1">
                          {msg.meta.acts.map((a, j) => (
                            <SourceCard
                              key={j}
                              law={{ act: a.act, section: '', relevance: '', source: '', url: a.url }}
                              compact
                            />
                          ))}
                        </div>
                      )}
                      {msg.meta.judgments?.length > 0 && (
                        <div className="space-y-1">
                          {msg.meta.judgments.map((j, k) => (
                            <a
                              key={k}
                              href={j.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="flex items-center gap-1 text-xs text-indigo-600 hover:underline"
                            >
                              <ExternalLink className="w-3 h-3" />
                              {j.case_name}
                            </a>
                          ))}
                        </div>
                      )}
                      {msg.meta.warning && (
                        <p className="text-xs text-amber-600">{msg.meta.warning}</p>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
            {loading && (
              <div className="flex justify-start">
                <div className="bg-gray-50 border px-4 py-2 rounded-xl flex items-center gap-2 text-sm text-gray-600">
                  <Loader2 className="w-4 h-4 animate-spin" /> Researching...
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {error && (
            <div className="mx-4 mb-2 px-3 py-2 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-center gap-2">
              <AlertCircle className="w-3.5 h-3.5" />
              {error}
            </div>
          )}

          <div className="p-4 border-t flex gap-2">
            <input
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send()}
              placeholder="Ask about this document..."
              className="flex-1 border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              disabled={loading}
            />
            <button
              onClick={send}
              disabled={loading || !message.trim()}
              className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition"
            >
              <Send className="w-4 h-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
