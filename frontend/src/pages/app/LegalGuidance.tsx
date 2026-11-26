import { useState } from 'react'
import { Loader2, Scale, ChevronDown, ChevronUp, AlertCircle, HelpCircle, Copy, Check, Sparkles, ShieldCheck, Clock, FileText } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import {
  analyzeGuidance,
  INDIAN_STATES,
  LANGUAGES,
  type GuidanceResponse,
} from '@/lib/legalApi'
import ConfidenceBar from '@/components/legal/ConfidenceBar'
import SourceCard from '@/components/legal/SourceCard'
import JudgmentCard from '@/components/legal/JudgmentCard'
import ActionPlan from '@/components/legal/ActionPlan'

function CollapsibleSection({
  title,
  count,
  defaultOpen = true,
  children,
}: {
  title: string
  count?: number
  defaultOpen?: boolean
  children: React.ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)

  return (
    <div className="border border-gray-200 rounded-xl bg-white shadow-sm overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-5 py-4 hover:bg-gray-50 transition text-left"
      >
        <span className="font-semibold text-gray-900 flex items-center gap-2">
          {title}
          {count !== undefined && count > 0 && (
            <span className="px-2 py-0.5 text-xs font-medium bg-blue-100 text-blue-800 rounded-full">{count}</span>
          )}
        </span>
        {open ? <ChevronUp className="w-4 h-4 text-gray-400" /> : <ChevronDown className="w-4 h-4 text-gray-400" />}
      </button>
      {open && <div className="px-5 pb-5 border-t border-gray-100">{children}</div>}
    </div>
  )
}

export default function LegalGuidance() {
  const [situation, setSituation] = useState('')
  const [state, setState] = useState('')
  const [language, setLanguage] = useState('en')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)
  const [result, setResult] = useState<GuidanceResponse | null>(null)

  const quickPrompts = [
    { label: "Employer holding original documents", text: "My employer is withholding my original educational certificates and identity documents after I submitted my resignation. They refuse to return them unless I pay a bond." },
    { label: "Unpaid salary dispute", text: "My employer has not paid my salary for 3 months. I worked in Ahmedabad, Gujarat and left the company after formal notice." },
    { label: "Security deposit refund", text: "My landlord is withholding ₹40,000 from my security deposit claiming minor wall wear. We have move-out photos and chat receipts." }
  ]

  const submit = async () => {
    if (situation.trim().length < 10) {
      setError('Please describe your situation in at least 10 characters.')
      return
    }
    setLoading(true)
    setError('')
    setResult(null)
    try {
      const data = await analyzeGuidance({
        situation: situation.trim(),
        state: state || undefined,
        language,
      })
      setResult(data)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string }
      setError(err.response?.data?.detail || err.message || 'Analysis failed. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  const handleCopy = () => {
    if (!result?.summary) return
    navigator.clipboard.writeText(result.summary)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="max-w-5xl mx-auto space-y-7">
      <div>
      <div className="eyebrow mb-2">Legal guidance & research</div>
        <div className="flex items-center gap-3 mb-2">
          <div className="p-2.5 bg-gradient-to-br from-blue-600 to-indigo-700 text-white rounded-xl shadow-md">
            <Scale className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-3xl lg:text-4xl font-semibold text-gray-900">Legal Guidance Assistant</h1>
            <p className="text-sm text-gray-500">Evidence-backed Indian legal research & procedural guidance</p>
          </div>
        </div>
      </div>

      <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm space-y-4">
        <div>
          <div className="flex justify-between items-center mb-1.5">
            <label className="block text-sm font-semibold text-gray-800">Your Legal Situation</label>
            <span className="text-xs text-gray-400">Describe in your own words</span>
          </div>
          <textarea
            value={situation}
            onChange={(e) => setSituation(e.target.value)}
            rows={4}
            placeholder="E.g. My company is not returning my original educational certificates submitted during hiring..."
            className="w-full border border-gray-300 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent resize-none transition"
            disabled={loading}
          />
        </div>

        {/* Quick prompt suggestions */}
        <div>
          <span className="text-xs font-medium text-gray-500 mb-2 block">Quick Examples:</span>
          <div className="flex flex-wrap gap-2">
            {quickPrompts.map((qp, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setSituation(qp.text)}
                className="text-xs px-3 py-1.5 bg-blue-50/80 hover:bg-blue-100 text-blue-700 rounded-lg font-medium transition border border-blue-200/60"
              >
                + {qp.label}
              </button>
            ))}
          </div>
        </div>

        <div className="grid md:grid-cols-2 gap-4 pt-2 border-t border-gray-100">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">State / Jurisdiction (optional)</label>
            <select
              value={state}
              onChange={(e) => setState(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              disabled={loading}
            >
              <option value="">All India / Central Law</option>
              {INDIAN_STATES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Response Language</label>
            <select
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              disabled={loading}
            >
              {LANGUAGES.map((l) => (
                <option key={l.code} value={l.code}>{l.label}</option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3.5 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-500" />
            {error}
          </div>
        )}

        <button
          onClick={submit}
          disabled={loading || situation.trim().length < 10}
          className="w-full py-3.5 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-semibold hover:from-blue-700 hover:to-indigo-700 disabled:opacity-50 shadow-sm transition flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <Loader2 className="w-5 h-5 animate-spin" />
              Analyzing situation & Indian laws...
            </>
          ) : (
            <>
              <Sparkles className="w-5 h-5" />
              Get Legal Analysis & Guidance
            </>
          )}
        </button>
      </div>

      {result && (
        <div className="space-y-5 animate-in fade-in duration-300">
          {/* Main Legal Analysis Header Card */}
          <div className="bg-gradient-to-br from-slate-900 via-blue-950 to-indigo-950 text-white border border-blue-900/40 rounded-2xl p-6 shadow-xl relative overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-white/10 pb-4 mb-5">
              <div className="flex items-center gap-2">
                <span className="p-1.5 bg-blue-500/20 text-blue-400 rounded-lg border border-blue-500/30">
                  <ShieldCheck className="w-5 h-5" />
                </span>
                <div>
                  <h2 className="text-lg font-bold text-white">Indian Legal Analysis & Guidance</h2>
                  <p className="text-xs text-blue-200/80">Structured 9-Section Evidence Report</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={handleCopy}
                  className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white/10 hover:bg-white/20 text-white rounded-lg transition border border-white/10"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-green-400" /> : <Copy className="w-3.5 h-3.5" />}
                  {copied ? 'Copied' : 'Copy Analysis'}
                </button>
              </div>
            </div>

            {/* Markdown rendered response */}
            <div className="prose prose-invert max-w-none text-slate-100 text-sm leading-relaxed space-y-3">
              <ReactMarkdown
                components={{
                  h1: ({ node, ...props }) => <h1 className="text-lg font-bold text-blue-300 border-b border-white/10 pb-1 mt-4 mb-2" {...props} />,
                  h2: ({ node, ...props }) => <h2 className="text-base font-bold text-indigo-300 border-b border-white/10 pb-1 mt-4 mb-2" {...props} />,
                  h3: ({ node, ...props }) => <h3 className="text-sm font-semibold text-blue-200 mt-3 mb-1" {...props} />,
                  p: ({ node, ...props }) => <p className="text-sm text-slate-200 leading-relaxed mb-2" {...props} />,
                  ul: ({ node, ...props }) => <ul className="list-disc list-inside space-y-1 my-2 text-sm text-slate-200" {...props} />,
                  ol: ({ node, ...props }) => <ol className="list-decimal list-inside space-y-1 my-2 text-sm text-slate-200" {...props} />,
                  li: ({ node, ...props }) => <li className="text-sm text-slate-200" {...props} />,
                  blockquote: ({ node, ...props }) => <blockquote className="border-l-4 border-blue-400 pl-4 py-1.5 my-2 bg-blue-950/40 text-sm italic text-blue-100 rounded-r" {...props} />,
                  strong: ({ node, ...props }) => <strong className="font-semibold text-white" {...props} />,
                  code: ({ node, ...props }) => <code className="bg-slate-800 text-pink-300 px-1.5 py-0.5 rounded text-xs font-mono" {...props} />,
                }}
              >
                {result.summary}
              </ReactMarkdown>
            </div>

            <div className="mt-6 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-3 text-xs text-blue-200/70">
              <div className="w-full sm:w-auto">
                <ConfidenceBar score={result.confidence} />
              </div>
              {result.latency_ms && (
                <span className="flex items-center gap-1">
                  <Clock className="w-3.5 h-3.5" />
                  Analyzed in {(result.latency_ms / 1000).toFixed(1)}s
                </span>
              )}
            </div>
          </div>

          {result.relevant_laws.length > 0 && (
            <CollapsibleSection title="Relevant Acts & Statutes" count={result.relevant_laws.length}>
              <div className="grid gap-3 pt-4">
                {result.relevant_laws.map((law, i) => (
                  <SourceCard key={i} law={law} />
                ))}
              </div>
            </CollapsibleSection>
          )}

          {result.judgments.length > 0 && (
            <CollapsibleSection title="Court Precedents & Case Law" count={result.judgments.length}>
              <div className="grid gap-3 pt-4">
                {result.judgments.map((j, i) => (
                  <JudgmentCard key={i} judgment={j} limitations={result.limitations} />
                ))}
              </div>
            </CollapsibleSection>
          )}

          {result.action_plan.length > 0 && (
            <CollapsibleSection title="Step-by-Step Action Plan" count={result.action_plan.length}>
              <div className="pt-4">
                <ActionPlan steps={result.action_plan} sources={result.sources} />
              </div>
            </CollapsibleSection>
          )}

          {result.sources.length > 0 && (
            <CollapsibleSection title="Verified Legal Sources" count={result.sources.length} defaultOpen={false}>
              <div className="grid gap-3 pt-4">
                {result.sources.map((s, i) => (
                  <SourceCard key={i} source={s} compact />
                ))}
              </div>
            </CollapsibleSection>
          )}

          {result.questions_to_clarify.length > 0 && (
            <CollapsibleSection title="Questions to Clarify" count={result.questions_to_clarify.length} defaultOpen={false}>
              <ul className="pt-4 space-y-2">
                {result.questions_to_clarify.map((q, i) => (
                  <li key={i} className="flex items-start gap-2 text-sm text-gray-700">
                    <HelpCircle className="w-4 h-4 text-amber-500 mt-0.5 shrink-0" />
                    {q}
                  </li>
                ))}
              </ul>
            </CollapsibleSection>
          )}

          {result.limitations.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
              <h3 className="font-semibold text-sm text-amber-800 mb-2">Legal Disclaimer & Notes</h3>
              <ul className="space-y-1">
                {result.limitations.map((l, i) => (
                  <li key={i} className="text-xs text-amber-700">• {l}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
