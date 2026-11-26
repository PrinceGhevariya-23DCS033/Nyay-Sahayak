import React, { useState, useEffect } from 'react'
import { Sparkles, ShieldCheck, ChevronRight, ChevronLeft, Scale } from 'lucide-react'

const STAGE_TITLES: Record<string, string> = {
  uploading: 'Securing & Transmitting Document...',
  downloading: 'Preparing Document Stream...',
  ocr: 'Reading Document Text & Page Structure...',
  document_intelligence: 'Analyzing Document Format & Language...',
  classification: 'Identifying Contract Type & Scope...',
  clause_segmentation: 'Segmenting Terms, Sections & Obligations...',
  entity_extraction: 'Extracting Key Parties, Dates & Financial Terms...',
  rule_engine: 'Scanning for Red Flags & Compliance Risks...',
  clause_explanation: 'Generating AI Legal Explanations...',
  ai_analysis: 'Deep AI Risk & Rights Analysis...',
  summarization: 'Synthesizing Detailed Document Summary...',
  risk_scoring: 'Calculating LLM Risk Exposure Score...',
  human_review_queue: 'Verifying Quality Benchmarks...',
  vector_indexing: 'Indexing Document for AI Legal Assistant Chat...',
  finalizing: 'Finalizing Interactive Legal Analysis...',
  processing_sync: 'Analyzing Document Structure...',
}

const LEGAL_TIPS = [
  {
    icon: '💡',
    tag: 'Pro Contract Tip',
    text: 'Always check for Indemnification Caps — uncapped liability can expose your organization to unlimited financial exposure.',
  },
  {
    icon: '📜',
    tag: 'Indian Law Insight',
    text: 'Under Section 27 of the Indian Contract Act, non-compete clauses post-employment are generally unenforceable.',
  },
  {
    icon: '🛡️',
    tag: 'Risk Prevention',
    text: 'Beware of Automatic Renewal clauses. Set calendar reminders 60 days before the notice deadline.',
  },
  {
    icon: '⚖️',
    tag: 'Dispute Resolution',
    text: 'Ensure jurisdiction clauses state exclusive court locations and mandate mutual mediation prior to arbitration.',
  },
  {
    icon: '🔍',
    tag: 'Termination Rights',
    text: 'Verify whether Termination for Convenience is mutual and requires at least 30 to 60 days prior written notice.',
  },
  {
    icon: '🏛️',
    tag: 'Force Majeure',
    text: 'A well-drafted Force Majeure clause should explicitly cover epidemics, natural disasters, and government regulations.',
  },
  {
    icon: '💼',
    tag: 'IP Protection',
    text: 'Ensure IP rights transfer occurs strictly upon receipt of full payment to safeguard your work product.',
  },
]

interface Props {
  stage?: string
  progress?: number
  message?: string
}

export default function EngagingLoader({ stage = '', progress, message }: Props) {
  const [tipIndex, setTipIndex] = useState(0)

  useEffect(() => {
    const timer = setInterval(() => {
      setTipIndex((prev) => (prev + 1) % LEGAL_TIPS.length)
    }, 4000)
    return () => clearInterval(timer)
  }, [])

  const currentStageTitle = STAGE_TITLES[stage] || (stage ? stage.replace(/_/g, ' ') : 'Deep AI Document Analysis...')
  const currentTip = LEGAL_TIPS[tipIndex]

  return (
    <div className="bg-[#102f27] text-white rounded-2xl p-6 sm:p-8 shadow-xl border border-[#24483e] relative overflow-hidden">
      {/* Background Decorative Glow */}
      <div className="absolute -top-24 -right-24 w-60 h-60 bg-[#dcefe7]/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-24 -left-24 w-60 h-60 bg-[#c98535]/10 rounded-full blur-3xl pointer-events-none" />

      {/* Header & Status Spinner */}
      <div className="flex flex-col sm:flex-row items-center gap-5 mb-6">
        <div className="relative flex items-center justify-center shrink-0">
          <div className="w-16 h-16 rounded-full border-4 border-indigo-500/30 border-t-blue-400 animate-spin" />
          <div className="absolute inset-0 flex items-center justify-center text-blue-400">
            <Scale className="w-6 h-6 animate-pulse" />
          </div>
        </div>

        <div className="text-center sm:text-left flex-1">
          <div className="flex items-center justify-center sm:justify-start gap-2 text-xs font-semibold uppercase tracking-wider text-blue-400 mb-1">
            <Sparkles className="w-3.5 h-3.5" />
            AI Legal Assistant Working
          </div>
          <h3 className="text-lg sm:text-xl font-bold text-white capitalize">{currentStageTitle}</h3>
          <p className="text-xs text-indigo-200/80 mt-1">{message || 'Analyzing document clauses, evaluating risk factors & extracting key insights...'}</p>
        </div>

        {typeof progress === 'number' && (
          <div className="text-right shrink-0">
            <div className="text-2xl font-extrabold text-blue-400">{progress}%</div>
            <div className="text-[10px] text-indigo-300 uppercase tracking-widest font-medium">Completed</div>
          </div>
        )}
      </div>

      {/* Progress Bar */}
      {typeof progress === 'number' && (
        <div className="w-full bg-slate-800/80 rounded-full h-2.5 mb-6 overflow-hidden p-0.5 border border-indigo-500/20">
          <div
            className="bg-gradient-to-r from-blue-500 to-indigo-400 h-full rounded-full transition-all duration-500 ease-out shadow-sm"
            style={{ width: `${Math.min(Math.max(progress, 5), 100)}%` }}
          />
        </div>
      )}

      {/* Interactive Legal Fact & Tip Carousel */}
      <div className="bg-slate-800/60 backdrop-blur border border-indigo-500/20 rounded-xl p-4 sm:p-5 relative">
        <div className="flex items-center justify-between gap-2 mb-2">
          <div className="flex items-center gap-2">
            <span className="text-lg">{currentTip.icon}</span>
            <span className="text-xs font-bold uppercase tracking-wider text-indigo-300">{currentTip.tag}</span>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setTipIndex((prev) => (prev === 0 ? LEGAL_TIPS.length - 1 : prev - 1))}
              className="p-1 rounded-md text-indigo-300 hover:text-white hover:bg-slate-700/50 transition"
              title="Previous tip"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <span className="text-[11px] text-indigo-300 font-mono">
              {tipIndex + 1}/{LEGAL_TIPS.length}
            </span>
            <button
              onClick={() => setTipIndex((prev) => (prev + 1) % LEGAL_TIPS.length)}
              className="p-1 rounded-md text-indigo-300 hover:text-white hover:bg-slate-700/50 transition"
              title="Next tip"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>

        <p className="text-sm text-indigo-100 font-medium leading-relaxed transition-all duration-300">{currentTip.text}</p>

        <div className="flex items-center gap-1.5 text-[11px] text-indigo-300/70 mt-3 pt-2 border-t border-indigo-500/10">
          <ShieldCheck className="w-3.5 h-3.5 text-blue-400 shrink-0" />
          <span>Engaging legal insight powered by AI Legal Assistant</span>
        </div>
      </div>
    </div>
  )
}
