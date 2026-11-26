import { useState, useRef, useEffect } from 'react'
import { api } from '@/lib/api-client'
import { Send, Loader2, AlertCircle } from 'lucide-react'

export default function ChatInterface({ documentId }: { documentId: string }) {
  const [question, setQuestion] = useState('')
  const [messages, setMessages] = useState<{ role: 'user' | 'ai'; text: string; citations?: any[] }[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const ask = async () => {
    if (!question.trim()) return
    const q = question.trim()
    setMessages((m) => [...m, { role: 'user', text: q }])
    setLoading(true)
    setError('')
    setQuestion('')
    try {
      const res = await api.post('/chat/', { document_id: documentId, question: q }, { timeout: 60000 })
      setMessages((m) => [...m, { role: 'ai', text: res.data.answer, citations: res.data.citations }])
    } catch (e: any) {
      const msg = e.response?.data?.detail || e.message || 'Sorry, I could not answer that right now.'
      setError(msg)
      setMessages((m) => [...m, { role: 'ai', text: 'Sorry, I could not answer that right now.' }])
    }
    setLoading(false)
  }

  return (
    <div className="flex flex-col h-[500px]">
      <div className="flex-1 overflow-y-auto space-y-3 mb-4 pr-1">
        {messages.length === 0 && (
          <div className="text-center text-gray-400 text-sm py-8">
            Ask a question about this document to get started.
          </div>
        )}
        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}>
            <div className={`max-w-[80%] px-4 py-2 rounded-lg text-sm ${msg.role === 'user' ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-800'}`}>
              <div className="whitespace-pre-wrap">{msg.text}</div>
              {msg.citations && msg.citations.length > 0 && (
                <div className="mt-2 text-xs opacity-80">
                  Cited: {msg.citations.map((c: any) => `${c.clause_id} (p.${c.page_number})`).join(', ')}
                </div>
              )}
            </div>
          </div>
        ))}
        {loading && (
          <div className="flex justify-start">
            <div className="bg-gray-100 px-4 py-2 rounded-lg flex items-center gap-2 text-sm text-gray-600">
              <Loader2 className="w-4 h-4 animate-spin" /> Thinking...
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {error && (
        <div className="mb-2 px-3 py-2 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700 flex items-center gap-2">
          <AlertCircle className="w-3.5 h-3.5" />
          {error}
        </div>
      )}

      <div className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && ask()}
          placeholder="Ask about this document..."
          className="flex-1 border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          disabled={loading}
        />
        <button onClick={ask} disabled={loading || !question.trim()} className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 transition">
          <Send className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
