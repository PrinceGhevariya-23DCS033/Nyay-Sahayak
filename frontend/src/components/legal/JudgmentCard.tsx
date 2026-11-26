import { Scale, ExternalLink, Calendar, Building2 } from 'lucide-react'
import type { Judgment } from '@/lib/legalApi'

export default function JudgmentCard({ judgment, limitations }: { judgment: Judgment; limitations?: string[] }) {
  const scorePct = Math.round(judgment.relevance_score * 100)

  return (
    <div className="border border-[#dfe6e1] rounded-2xl bg-white p-4 hover:border-[#9fc4b7] transition-shadow">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="p-2 bg-[#e9e8f4] rounded-lg shrink-0">
            <Scale className="w-4 h-4 text-[#5b587e]" />
          </div>
          <div className="min-w-0">
            <h4 className="font-semibold text-sm text-gray-900">{judgment.case_name}</h4>
            <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-1 text-xs text-gray-500">
              <span className="flex items-center gap-1">
                <Building2 className="w-3 h-3" />
                {judgment.court}
              </span>
              <span className="flex items-center gap-1">
                <Calendar className="w-3 h-3" />
                {judgment.date}
              </span>
              {judgment.citation && (
                <span className="font-mono bg-gray-100 px-1.5 py-0.5 rounded">{judgment.citation}</span>
              )}
            </div>
            <p className="text-xs text-gray-600 mt-2">{judgment.why_relevant}</p>
            <div className="mt-2 flex items-center gap-2">
              <div className="flex-1 h-1.5 bg-gray-100 rounded-full overflow-hidden max-w-[120px]">
                <div
                  className="h-full bg-indigo-500 rounded-full"
                  style={{ width: `${scorePct}%` }}
                />
              </div>
              <span className="text-xs text-gray-500">{scorePct}% relevant</span>
            </div>
            {limitations && limitations.length > 0 && (
              <p className="text-xs text-amber-600 mt-2 italic">
                Note: {limitations[0]}
              </p>
            )}
          </div>
        </div>
        {judgment.source_url && (
          <a
            href={judgment.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 p-2 text-indigo-600 hover:bg-indigo-50 rounded-lg transition"
            title="View judgment"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
        )}
      </div>
    </div>
  )
}
