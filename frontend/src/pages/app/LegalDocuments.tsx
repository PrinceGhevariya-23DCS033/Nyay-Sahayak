import { useState, useRef } from 'react'
import {
  Loader2,
  FileText,
  MessageSquare,
  AlertCircle,
  Download,
  Edit3,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Scale,
  Copy,
  Check,
  Clock,
  ShieldCheck,
  BookOpen,
  Gavel,
  ExternalLink,
} from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import {
  generateNotice,
  generateComplaint,
  generateReply,
  exportDocx,
  exportPdf,
  INDIAN_STATES,
  type DocumentResponse,
  type DocumentLaw,
  type DocumentJudgment,
  type UserFacts,
} from '@/lib/legalApi'

// ─────────────────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────────────────

type DocType = 'notice' | 'complaint' | 'reply'
type Step = 'input' | 'facts' | 'generating' | 'review'

// ─────────────────────────────────────────────────────────────────────────────
// Collapsible section
// ─────────────────────────────────────────────────────────────────────────────

function CollapsibleSection({
  title,
  count,
  defaultOpen = true,
  icon,
  children,
}: {
  title: string
  count?: number
  defaultOpen?: boolean
  icon?: React.ReactNode
  children: React.ReactNode
}) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border border-gray-200 rounded-xl bg-white shadow-sm overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-5 py-3.5 hover:bg-gray-50 transition text-left"
      >
        <span className="font-semibold text-gray-900 flex items-center gap-2 text-sm">
          {icon}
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

// ─────────────────────────────────────────────────────────────────────────────
// Law card
// ─────────────────────────────────────────────────────────────────────────────

function LawCard({ law }: { law: DocumentLaw }) {
  return (
    <div className="bg-blue-50 border border-blue-200 rounded-lg p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-blue-900 text-sm">{law.act}</p>
          <p className="text-xs text-blue-700 mt-0.5">Section {law.section}</p>
          {law.relevance && <p className="text-xs text-gray-600 mt-1">{law.relevance}</p>}
        </div>
        {law.url && (
          <a
            href={law.url}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 text-blue-500 hover:text-blue-700"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Judgment card
// ─────────────────────────────────────────────────────────────────────────────

function JudgmentCard({ j }: { j: DocumentJudgment }) {
  return (
    <div className="bg-purple-50 border border-purple-200 rounded-lg p-3.5">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-semibold text-purple-900 text-sm">{j.case_name}</p>
          <p className="text-xs text-purple-700 mt-0.5">
            {j.court} • {j.date}
          </p>
          {j.why_relevant && <p className="text-xs text-gray-600 mt-1">{j.why_relevant}</p>}
        </div>
        {j.source_url && (
          <a
            href={j.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 text-purple-500 hover:text-purple-700"
          >
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        )}
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Export buttons
// ─────────────────────────────────────────────────────────────────────────────

function ExportButtons({
  documentText,
  title,
}: {
  documentText: string
  title: string
}) {
  const [exporting, setExporting] = useState<null | 'docx' | 'pdf'>(null)
  const [exportError, setExportError] = useState('')

  const doExport = async (format: 'docx' | 'pdf') => {
    setExporting(format)
    setExportError('')
    try {
      const blob =
        format === 'docx'
          ? await exportDocx({ document_text: documentText, title })
          : await exportPdf({ document_text: documentText, title })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `${title.replace(/\s+/g, '_')}.${format}`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string }
      setExportError(err.response?.data?.detail || err.message || 'Export failed')
    } finally {
      setExporting(null)
    }
  }

  return (
    <div className="space-y-2">
      <div className="flex gap-2 flex-wrap">
        <button
          onClick={() => doExport('docx')}
          disabled={!!exporting}
          className="flex items-center gap-1.5 px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition"
        >
          {exporting === 'docx' ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Download className="w-4 h-4" />
          )}
          Download DOCX
        </button>
        <button
          onClick={() => doExport('pdf')}
          disabled={!!exporting}
          className="flex items-center gap-1.5 px-4 py-2 bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white rounded-lg text-sm font-medium transition"
        >
          {exporting === 'pdf' ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Download className="w-4 h-4" />
          )}
          Download PDF
        </button>
      </div>
      {exportError && (
        <p className="text-xs text-red-600 flex items-center gap-1">
          <AlertCircle className="w-3.5 h-3.5" />
          {exportError}
        </p>
      )}
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Document type selector
// ─────────────────────────────────────────────────────────────────────────────

const DOC_TYPES: {
  type: DocType
  label: string
  emoji: string
  desc: string
  placeholder: string
}[] = [
  {
    type: 'notice',
    label: 'Legal Notice',
    emoji: '⚖️',
    desc: 'Send a formal legal notice demanding action from the other party',
    placeholder:
      'I paid ₹75,000 for a laptop online. The seller promised delivery within 7 days. More than 30 days have passed and the laptop was never delivered. The seller stopped responding and has not refunded my money. I have the invoice, UPI payment receipt, order confirmation, emails and screenshots.',
  },
  {
    type: 'complaint',
    label: 'Complaint',
    emoji: '📄',
    desc: 'File a formal complaint before the appropriate authority or court',
    placeholder:
      'I booked a flat worth ₹45 lakhs. The builder promised possession within 2 years. It has been 4 years and the flat is not ready. The builder is giving false timelines and not refunding the money. I have the sale agreement and payment receipts.',
  },
  {
    type: 'reply',
    label: 'Reply',
    emoji: '📨',
    desc: 'Draft a formal reply to a received legal notice or complaint',
    placeholder:
      'I received a legal notice claiming I owe ₹2 lakhs for breach of a vendor agreement. The allegations are partially false. I have already paid ₹1.5 lakhs as agreed and the remaining amount was withheld due to their failure to deliver goods on time.',
  },
]

// ─────────────────────────────────────────────────────────────────────────────
// Facts panel
// ─────────────────────────────────────────────────────────────────────────────

function FactsPanel({
  docType,
  facts,
  onChange,
  receivedDocText,
  onReceivedDocChange,
}: {
  docType: DocType
  facts: UserFacts
  onChange: (f: UserFacts) => void
  receivedDocText: string
  onReceivedDocChange: (v: string) => void
}) {
  const f = (key: keyof UserFacts) => (
    <div>
      <label className="block text-xs font-medium text-gray-600 mb-1 capitalize">
        {key.replace(/_/g, ' ')}
      </label>
      <input
        type="text"
        value={(facts[key] as string) || ''}
        onChange={(e) => onChange({ ...facts, [key]: e.target.value })}
        placeholder={`[${key.replace(/_/g, ' ')}]`}
        className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
      />
    </div>
  )

  return (
    <div className="space-y-4">
      <div className="grid sm:grid-cols-2 gap-3">
        {f('sender_name')}
        {f('sender_address')}
        {f('recipient_name')}
        {f('recipient_address')}
        {f('amount')}
        {f('date_of_incident')}
        {f('order_number')}
        {f('payment_method')}
        {f('evidence_available')}
        {f('requested_remedy')}
        {f('previous_communications')}
      </div>
      <div>
        <label className="block text-xs font-medium text-gray-600 mb-1">Any other important details</label>
        <textarea
          value={facts.other || ''}
          onChange={(e) => onChange({ ...facts, other: e.target.value })}
          rows={2}
          placeholder="Any other relevant facts..."
          className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
        />
      </div>

      {docType === 'reply' && (
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">
            Paste text of received Notice / Complaint (optional but recommended)
          </label>
          <textarea
            value={receivedDocText}
            onChange={(e) => onReceivedDocChange(e.target.value)}
            rows={5}
            placeholder="Paste the full text of the notice or complaint you received here..."
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none"
          />
        </div>
      )}
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Document review panel
// ─────────────────────────────────────────────────────────────────────────────

function DocumentReview({
  result,
  docType,
  onEdit,
  onRegenerate,
}: {
  result: DocumentResponse
  docType: DocType
  onEdit: (text: string) => void
  onRegenerate: () => void
}) {
  const [editing, setEditing] = useState(false)
  const [editText, setEditText] = useState(result.document_text)
  const [copied, setCopied] = useState(false)

  const titleMap: Record<DocType, string> = {
    notice: 'Legal Notice',
    complaint: 'Complaint',
    reply: 'Reply',
  }
  const title = titleMap[docType]

  const handleSaveEdit = () => {
    onEdit(editText)
    setEditing(false)
  }

  const handleCopy = () => {
    navigator.clipboard.writeText(editing ? editText : result.document_text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const researchOk = result.research_status === 'VERIFIED_RESULTS'
  const displayText = editing ? editText : result.document_text

  return (
    <div className="space-y-5">
      {/* Status bar */}
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <span
          className={`flex items-center gap-1 px-2.5 py-1 rounded-full font-medium ${
            researchOk
              ? 'bg-green-100 text-green-800'
              : 'bg-amber-100 text-amber-800'
          }`}
        >
          {researchOk ? (
            <CheckCircle2 className="w-3.5 h-3.5" />
          ) : (
            <AlertCircle className="w-3.5 h-3.5" />
          )}
          Research: {result.research_status}
        </span>
        <span className="flex items-center gap-1 text-gray-500">
          <Clock className="w-3.5 h-3.5" />
          {(result.latency_ms / 1000).toFixed(1)}s
        </span>
        <span className="text-gray-500">Provider: {result.provider}</span>
      </div>

      {/* Document card */}
      <div className="bg-white border border-gray-200 rounded-2xl overflow-hidden shadow-sm">
        <div className="flex items-center justify-between px-5 py-3 bg-gray-50 border-b border-gray-200">
          <span className="font-semibold text-gray-800 text-sm flex items-center gap-2">
            <FileText className="w-4 h-4 text-blue-600" />
            {title} Draft
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={handleCopy}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white hover:bg-gray-100 text-gray-700 rounded-lg border border-gray-200 transition"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-green-500" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              onClick={() => {
                setEditText(result.document_text)
                setEditing(!editing)
              }}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-lg border transition ${
                editing
                  ? 'bg-blue-600 text-white border-blue-600'
                  : 'bg-white hover:bg-gray-100 text-gray-700 border-gray-200'
              }`}
            >
              <Edit3 className="w-3.5 h-3.5" />
              {editing ? 'Editing…' : 'Edit'}
            </button>
            <button
              onClick={onRegenerate}
              className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white hover:bg-gray-100 text-gray-700 rounded-lg border border-gray-200 transition"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Regenerate
            </button>
          </div>
        </div>

        {editing ? (
          <div className="p-4">
            <textarea
              value={editText}
              onChange={(e) => setEditText(e.target.value)}
              rows={30}
              className="w-full font-mono text-xs text-gray-800 border border-gray-300 rounded-lg p-3 focus:outline-none focus:ring-2 focus:ring-blue-500 resize-y"
            />
            <div className="flex justify-end gap-2 mt-3">
              <button
                onClick={() => setEditing(false)}
                className="px-4 py-2 text-sm text-gray-600 hover:text-gray-800 border border-gray-300 rounded-lg"
              >
                Cancel
              </button>
              <button
                onClick={handleSaveEdit}
                className="px-4 py-2 text-sm font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700"
              >
                Save Changes
              </button>
            </div>
          </div>
        ) : (
          <div className="p-6 max-h-[600px] overflow-y-auto">
            <div className="prose prose-sm max-w-none text-gray-800 leading-relaxed">
              <ReactMarkdown
                components={{
                  h1: ({ ...props }) => <h1 className="text-base font-bold text-gray-900 mt-4 mb-2 border-b pb-1" {...props} />,
                  h2: ({ ...props }) => <h2 className="text-sm font-bold text-gray-900 mt-3 mb-1.5 border-b pb-0.5" {...props} />,
                  h3: ({ ...props }) => <h3 className="text-sm font-semibold text-gray-800 mt-2 mb-1" {...props} />,
                  p: ({ ...props }) => <p className="text-sm text-gray-700 leading-relaxed mb-2" {...props} />,
                  ul: ({ ...props }) => <ul className="list-disc list-inside space-y-1 my-2 text-sm text-gray-700" {...props} />,
                  ol: ({ ...props }) => <ol className="list-decimal list-inside space-y-1 my-2 text-sm text-gray-700" {...props} />,
                  li: ({ ...props }) => <li className="text-sm text-gray-700" {...props} />,
                  strong: ({ ...props }) => <strong className="font-semibold text-gray-900" {...props} />,
                  blockquote: ({ ...props }) => (
                    <blockquote className="border-l-4 border-blue-400 pl-4 py-1 my-2 bg-blue-50 text-sm italic text-blue-800 rounded-r" {...props} />
                  ),
                }}
              >
                {displayText}
              </ReactMarkdown>
            </div>
          </div>
        )}
      </div>

      {/* Export */}
      <div className="bg-gray-50 border border-gray-200 rounded-xl p-4">
        <h3 className="text-sm font-semibold text-gray-800 mb-3 flex items-center gap-2">
          <Download className="w-4 h-4" />
          Export Document
        </h3>
        <ExportButtons documentText={editing ? editText : result.document_text} title={title} />
      </div>

      {/* Legal basis panel */}
      {(result.acts.length > 0 || result.judgments.length > 0) && (
        <CollapsibleSection
          title="Legal Basis & Sources"
          count={result.acts.length + result.judgments.length}
          defaultOpen={false}
          icon={<ShieldCheck className="w-4 h-4 text-green-600" />}
        >
          <div className="pt-4 space-y-4">
            {result.acts.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1">
                  <BookOpen className="w-3.5 h-3.5" />
                  Acts & Sections
                </h4>
                <div className="grid gap-2">
                  {result.acts.map((law, i) => (
                    <LawCard key={i} law={law} />
                  ))}
                </div>
              </div>
            )}
            {result.judgments.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-2 flex items-center gap-1">
                  <Gavel className="w-3.5 h-3.5" />
                  Court Precedents
                </h4>
                <div className="grid gap-2">
                  {result.judgments.map((j, i) => (
                    <JudgmentCard key={i} j={j} />
                  ))}
                </div>
              </div>
            )}
          </div>
        </CollapsibleSection>
      )}

      {result.questions_to_clarify.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
          <h3 className="font-semibold text-sm text-amber-800 mb-2">
            Consider clarifying these points before sending:
          </h3>
          <ul className="space-y-1">
            {result.questions_to_clarify.map((q, i) => (
              <li key={i} className="text-xs text-amber-700">• {q}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Disclaimer */}
      <div className="bg-gray-50 border border-gray-200 rounded-xl p-4">
        <p className="text-xs text-gray-500">
          ⚠️ This document was generated by an AI system using verified Indian legal research. It is a starting draft — review
          all facts, legal provisions, and demands carefully before sending. All [Placeholder] fields must be filled in.
          This is not a substitute for advice from a qualified Indian lawyer.
        </p>
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Main page
// ─────────────────────────────────────────────────────────────────────────────

export default function LegalDocuments() {
  const [docType, setDocType] = useState<DocType>('notice')
  const [step, setStep] = useState<Step>('input')
  const [situation, setSituation] = useState('')
  const [state, setState] = useState('')
  const [facts, setFacts] = useState<UserFacts>({})
  const [receivedDocText, setReceivedDocText] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<DocumentResponse | null>(null)

  const topRef = useRef<HTMLDivElement>(null)

  const selectedType = DOC_TYPES.find((d) => d.type === docType)!

  const handleTypeChange = (t: DocType) => {
    setDocType(t)
    setStep('input')
    setResult(null)
    setError('')
  }

  const handleGenerate = async () => {
    if (situation.trim().length < 20) {
      setError('Please describe your situation in at least 20 characters.')
      return
    }
    setLoading(true)
    setError('')
    setStep('generating')

    try {
      const cleanFacts = Object.fromEntries(
        Object.entries(facts).filter(([, v]) => v && String(v).trim())
      ) as UserFacts

      let data: DocumentResponse
      if (docType === 'notice') {
        data = await generateNotice({
          situation: situation.trim(),
          user_facts: Object.keys(cleanFacts).length ? cleanFacts : undefined,
          state: state || undefined,
        })
      } else if (docType === 'complaint') {
        data = await generateComplaint({
          situation: situation.trim(),
          user_facts: Object.keys(cleanFacts).length ? cleanFacts : undefined,
          state: state || undefined,
        })
      } else {
        data = await generateReply({
          situation: situation.trim(),
          received_document_text: receivedDocText.trim() || undefined,
          user_facts: Object.keys(cleanFacts).length ? cleanFacts : undefined,
          state: state || undefined,
        })
      }

      setResult(data)
      setStep('review')
      setTimeout(() => topRef.current?.scrollIntoView({ behavior: 'smooth' }), 100)
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } }; message?: string }
      setError(err.response?.data?.detail || err.message || 'Document generation failed. Please try again.')
      setStep('facts')
    } finally {
      setLoading(false)
    }
  }

  const handleRegenerate = () => {
    setStep('facts')
    setResult(null)
    setError('')
  }

  const handleEditResult = (text: string) => {
    if (result) {
      setResult({ ...result, document_text: text })
    }
  }

  // ── Step: input ────────────────────────────────────────────────────────────
  const renderInputStep = () => (
    <div className="space-y-5">
      {/* Document type selector */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {DOC_TYPES.map((dt) => (
          <button
            key={dt.type}
            type="button"
            onClick={() => handleTypeChange(dt.type)}
            className={`rounded-xl p-4 border-2 text-left transition ${
              docType === dt.type
                ? 'border-blue-600 bg-blue-50'
                : 'border-gray-200 bg-white hover:border-blue-300 hover:bg-blue-50/30'
            }`}
          >
            <div className="text-2xl mb-1">{dt.emoji}</div>
            <div className={`font-semibold text-sm ${docType === dt.type ? 'text-blue-700' : 'text-gray-800'}`}>
              {dt.label}
            </div>
            <div className="text-xs text-gray-500 mt-0.5 leading-tight">{dt.desc}</div>
          </button>
        ))}
      </div>

      {/* Situation input */}
      <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm space-y-4">
        <div>
          <div className="flex justify-between items-center mb-1.5">
            <label className="block text-sm font-semibold text-gray-800">
              Describe Your Situation
            </label>
            <span className="text-xs text-gray-400">Be as detailed as possible</span>
          </div>
          <textarea
            value={situation}
            onChange={(e) => setSituation(e.target.value)}
            rows={5}
            placeholder={selectedType.placeholder}
            className="w-full border border-gray-300 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none transition"
            disabled={loading}
          />
        </div>

        {/* State selector */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">
            State / Jurisdiction (optional)
          </label>
          <select
            value={state}
            onChange={(e) => setState(e.target.value)}
            className="w-full border border-gray-300 rounded-lg px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            <option value="">All India / Central Law</option>
            {INDIAN_STATES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        {error && (
          <div className="flex items-start gap-2 p-3.5 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-500" />
            {error}
          </div>
        )}

        <button
          onClick={() => {
            if (situation.trim().length < 20) {
              setError('Please describe your situation in at least 20 characters.')
              return
            }
            setError('')
            setStep('facts')
          }}
          disabled={situation.trim().length < 20}
          className="w-full py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-semibold hover:from-blue-700 hover:to-indigo-700 disabled:opacity-50 shadow-sm transition"
        >
          Next: Add Details →
        </button>
      </div>
    </div>
  )

  // ── Step: facts ────────────────────────────────────────────────────────────
  const renderFactsStep = () => (
    <div className="space-y-5">
      <div className="bg-white border border-gray-200 rounded-2xl p-6 shadow-sm space-y-5">
        <div>
          <h2 className="font-semibold text-gray-900 text-sm mb-1">
            Step 2: Add Details (Optional — improves document quality)
          </h2>
          <p className="text-xs text-gray-500">
            Fill in as many fields as you can. Missing fields will appear as [Placeholder] in the document and can be
            filled in before sending.
          </p>
        </div>

        <FactsPanel
          docType={docType}
          facts={facts}
          onChange={setFacts}
          receivedDocText={receivedDocText}
          onReceivedDocChange={setReceivedDocText}
        />

        {error && (
          <div className="flex items-start gap-2 p-3.5 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 text-red-500" />
            {error}
          </div>
        )}

        <div className="flex gap-3">
          <button
            onClick={() => {
              setStep('input')
              setError('')
            }}
            className="px-4 py-2.5 border border-gray-300 text-gray-700 rounded-xl text-sm hover:bg-gray-50 transition"
          >
            ← Back
          </button>
          <button
            onClick={handleGenerate}
            disabled={loading}
            className="flex-1 py-3 bg-gradient-to-r from-blue-600 to-indigo-600 text-white rounded-xl font-semibold hover:from-blue-700 hover:to-indigo-700 disabled:opacity-50 shadow-sm transition flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Researching Indian law & generating document…
              </>
            ) : (
              <>
                <Scale className="w-5 h-5" />
                Generate {selectedType.label}
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  )

  // ── Step: generating ───────────────────────────────────────────────────────
  const renderGeneratingStep = () => (
    <div className="bg-white border border-gray-200 rounded-2xl p-12 shadow-sm flex flex-col items-center gap-6">
      <div className="relative">
        <div className="w-16 h-16 rounded-full bg-blue-100 flex items-center justify-center">
          <Scale className="w-8 h-8 text-blue-600" />
        </div>
        <Loader2 className="w-6 h-6 text-blue-600 animate-spin absolute -bottom-1 -right-1" />
      </div>
      <div className="text-center">
        <h2 className="font-semibold text-gray-900 text-lg">Generating Your {selectedType.label}</h2>
        <p className="text-sm text-gray-500 mt-1 max-w-sm">
          Researching Indian law through IndiaCode, retrieving verified Acts & judgments, then drafting your document…
        </p>
      </div>
      <div className="w-full max-w-xs space-y-2">
        {[
          'Extracting legal issues from your situation',
          'Researching applicable Indian Acts (IndiaCode)',
          'Retrieving relevant court precedents',
          'Generating professional document',
        ].map((step, i) => (
          <div key={i} className="flex items-center gap-2 text-xs text-gray-500">
            <Loader2 className="w-3.5 h-3.5 text-blue-400 animate-spin" />
            {step}
          </div>
        ))}
      </div>
    </div>
  )

  // ── Step: review ───────────────────────────────────────────────────────────
  const renderReviewStep = () =>
    result ? (
      <DocumentReview
        result={result}
        docType={docType}
        onEdit={handleEditResult}
        onRegenerate={handleRegenerate}
      />
    ) : null

  // ── Breadcrumbs ────────────────────────────────────────────────────────────
  const STEPS = [
    { id: 'input', label: 'Describe' },
    { id: 'facts', label: 'Details' },
    { id: 'review', label: 'Review & Export' },
  ]

  const stepIdx = step === 'generating' ? 2 : STEPS.findIndex((s) => s.id === step)

  return (
    <div className="max-w-5xl mx-auto space-y-7" ref={topRef}>
      {/* Header */}
      <div>
          <div className="eyebrow mb-2">Legal document generator</div><div className="flex items-center gap-3 mb-2">
          <div className="p-2.5 bg-gradient-to-br from-blue-600 to-indigo-700 text-white rounded-xl shadow-md">
            <FileText className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-3xl lg:text-4xl font-semibold text-gray-900">Legal Document Generator</h1>
            <p className="text-sm text-gray-500">
              Generate submission-ready legal notices, complaints & replies — backed by verified Indian law research
            </p>
          </div>
        </div>
      </div>

      {/* Step indicator — only when not in review */}
      {step !== 'review' && (
        <div className="flex items-center gap-1 text-xs">
          {STEPS.filter((s) => s.id !== 'review').map((s, i) => (
            <div key={s.id} className="flex items-center gap-1">
              <span
                className={`px-3 py-1 rounded-full font-medium ${
                  STEPS[stepIdx]?.id === s.id || (step === 'generating' && i === 1)
                    ? 'bg-blue-600 text-white'
                    : stepIdx > i
                    ? 'bg-green-100 text-green-800'
                    : 'bg-gray-100 text-gray-500'
                }`}
              >
                {i + 1}. {s.label}
              </span>
              {i < 1 && <span className="text-gray-300">→</span>}
            </div>
          ))}
          <span className="text-gray-300 mx-1">→</span>
          <span className="px-3 py-1 rounded-full font-medium bg-gray-100 text-gray-500">
            3. Review & Export
          </span>
        </div>
      )}

      {/* Content */}
      {step === 'input' && renderInputStep()}
      {step === 'facts' && renderFactsStep()}
      {step === 'generating' && renderGeneratingStep()}
      {step === 'review' && renderReviewStep()}

      {/* Back to start from review */}
      {step === 'review' && (
        <div className="flex justify-center">
          <button
            onClick={() => {
              setStep('input')
              setResult(null)
              setSituation('')
              setFacts({})
              setReceivedDocText('')
              setError('')
            }}
            className="flex items-center gap-2 px-5 py-2.5 bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-xl text-sm font-medium transition"
          >
            <MessageSquare className="w-4 h-4" />
            Generate Another Document
          </button>
        </div>
      )}
    </div>
  )
}
