import { useState } from 'react'
import { Search, Loader2, AlertCircle, BookOpen, Scale, Landmark } from 'lucide-react'
import {
  searchLegal,
  INDIAN_STATES,
  type LegalSearchResult,
} from '@/lib/legalApi'
import SourceCard from '@/components/legal/SourceCard'
import JudgmentCard from '@/components/legal/JudgmentCard'

type Tab = 'all' | 'acts' | 'judgments' | 'constitution'

export default function LegalSearch() {
  const [query, setQuery] = useState('')
  const [state, setState] = useState('')
  const [court, setCourt] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [results, setResults] = useState<LegalSearchResult | null>(null)
  const [tab, setTab] = useState<Tab>('all')

  const search = async () => {
    if (query.trim().length < 3) {
      setError('Enter at least 3 characters to search.')
      return
    }
    setLoading(true)
    setError('')
    setResults(null)
    try {
      const data = await searchLegal({
        query: query.trim(),
        state: state || undefined,
        court: court || undefined,
        date_from: dateFrom || undefined,
        date_to: dateTo || undefined,
      })
      setResults(data)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string }
      setError(err.response?.data?.detail || err.message || 'Search failed.')
    } finally {
      setLoading(false)
    }
  }

  const tabs: { id: Tab; label: string; icon: React.ReactNode; count: number }[] = [
    { id: 'all', label: 'All', icon: <Search className="w-4 h-4" />, count: results?.total ?? 0 },
    { id: 'acts', label: 'Acts & Sections', icon: <BookOpen className="w-4 h-4" />, count: results?.acts.length ?? 0 },
    { id: 'judgments', label: 'Judgments', icon: <Scale className="w-4 h-4" />, count: results?.judgments.length ?? 0 },
    { id: 'constitution', label: 'Constitution', icon: <Landmark className="w-4 h-4" />, count: results?.constitutional_refs.length ?? 0 },
  ]

  return (
    <div className="max-w-5xl mx-auto space-y-7">
      <div>
        <div className="eyebrow mb-2">Legal guidance & research</div>
        <h1 className="text-3xl lg:text-4xl font-semibold">Legal Search</h1>
        <p className="text-sm text-gray-500">Search Indian Acts, Sections, Judgments, and Constitutional provisions</p>
      </div>

      <div className="app-surface p-6 space-y-4">
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && search()}
              placeholder="Search e.g. Payment of Wages Act, Section 498A IPC..."
              className="w-full pl-10 pr-4 py-2.5 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              disabled={loading}
            />
          </div>
          <button
            onClick={search}
            disabled={loading || query.trim().length < 3}
            className="px-6 py-2.5 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 transition flex items-center gap-2"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            Search
          </button>
        </div>

        <div className="grid md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">State</label>
            <select
              value={state}
              onChange={(e) => setState(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All states</option>
              {INDIAN_STATES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">Court</label>
            <select
              value={court}
              onChange={(e) => setCourt(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            >
              <option value="">All courts</option>
              <option value="Supreme Court">Supreme Court</option>
              <option value="High Court">High Court</option>
              <option value="District Court">District Court</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">From</label>
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-500 mb-1">To</label>
            <input
              type="date"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="w-full border rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            {error}
          </div>
        )}
      </div>

      {results && (
        <div className="space-y-4">
          <div className="flex gap-2 border-b">
            {tabs.map((t) => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex items-center gap-2 px-4 py-2 text-sm font-medium border-b-2 transition ${
                  tab === t.id
                    ? 'border-blue-600 text-blue-700'
                    : 'border-transparent text-gray-500 hover:text-gray-700'
                }`}
              >
                {t.icon}
                {t.label}
                <span className="text-xs bg-gray-100 px-1.5 py-0.5 rounded-full">{t.count}</span>
              </button>
            ))}
          </div>

          {(tab === 'all' || tab === 'acts') && results.acts.length > 0 && (
            <section>
              <h2 className="text-sm font-semibold text-gray-700 mb-3">Acts & Sections</h2>
              <div className="grid gap-3">
                {results.acts.map((act, i) => (
                  <SourceCard
                    key={i}
                    law={{
                      act: String(act.title || act.act_name || act.name || 'Unknown Act'),
                      section: String(act.section || act.section_number || ''),
                      relevance: String(act.snippet || act.summary || act.text || ''),
                      source: String(act.source || 'India Code'),
                      url: String(act.url || act.source_url || ''),
                    }}
                  />
                ))}
              </div>
            </section>
          )}

          {(tab === 'all' || tab === 'judgments') && results.judgments.length > 0 && (
            <section>
              <h2 className="text-sm font-semibold text-gray-700 mb-3">Judgments</h2>
              <div className="grid gap-3">
                {results.judgments.map((j, i) => (
                  <JudgmentCard
                    key={i}
                    judgment={{
                      case_name: String(j.case_name || j.title || 'Unknown Case'),
                      court: String(j.court || 'Unknown Court'),
                      date: String(j.date || j.judgment_date || ''),
                      citation: String(j.citation || ''),
                      why_relevant: String(j.snippet || j.summary || j.why_relevant || ''),
                      source_url: String(j.url || j.source_url || ''),
                      relevance_score: Number(j.relevance_score ?? j.score ?? 0.5),
                    }}
                  />
                ))}
              </div>
            </section>
          )}

          {(tab === 'all' || tab === 'constitution') && results.constitutional_refs.length > 0 && (
            <section>
              <h2 className="text-sm font-semibold text-gray-700 mb-3">Constitutional References</h2>
              <div className="grid gap-3">
                {results.constitutional_refs.map((ref, i) => (
                  <SourceCard
                    key={i}
                    law={{
                      act: String(ref.title || ref.article || 'Constitution of India'),
                      section: String(ref.part || ref.article_number || ''),
                      relevance: String(ref.text || ref.summary || ''),
                      source: 'Constitution of India',
                      url: String(ref.url || ''),
                    }}
                  />
                ))}
              </div>
            </section>
          )}

          {results.total === 0 && (
            <div className="text-center py-12 text-gray-400">
              No results found for &ldquo;{results.query}&rdquo;. Try different keywords.
            </div>
          )}
        </div>
      )}
    </div>
  )
}
