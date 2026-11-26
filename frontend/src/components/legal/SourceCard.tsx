import { ExternalLink, BookOpen, Calendar } from 'lucide-react'
import type { LegalSource, RelevantLaw } from '@/lib/legalApi'

type SourceCardProps = {
  source?: LegalSource
  law?: RelevantLaw
  compact?: boolean
}

export default function SourceCard({ source, law, compact = false }: SourceCardProps) {
  const name = law?.act || source?.source_name || 'Unknown Source'
  const section = law?.section
  const url = law?.url || source?.url
  const authority = source?.authority_level || 'primary'
  const retrieved = source?.retrieved_at
  const relevance = law?.relevance

  return (
    <div className={`border border-[#dfe6e1] rounded-2xl bg-white hover:border-[#9fc4b7] transition-shadow ${compact ? 'p-3' : 'p-4'}`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className="p-2 bg-[#dcefe7] rounded-lg shrink-0">
            <BookOpen className="w-4 h-4 text-[#17624d]" />
          </div>
          <div className="min-w-0">
            <h4 className="font-semibold text-sm text-gray-900 truncate">{name}</h4>
            {section && (
              <p className="text-xs text-[#17624d] font-medium mt-0.5">Section {section}</p>
            )}
            {relevance && !compact && (
              <p className="text-xs text-gray-600 mt-1 line-clamp-2">{relevance}</p>
            )}
            <div className="flex flex-wrap items-center gap-2 mt-2">
              <span className="text-xs px-2 py-0.5 bg-gray-100 text-gray-600 rounded-full capitalize">
                {authority}
              </span>
              {retrieved && (
                <span className="text-xs text-gray-400 flex items-center gap-1">
                  <Calendar className="w-3 h-3" />
                  {new Date(retrieved).toLocaleDateString()}
                </span>
              )}
            </div>
          </div>
        </div>
        {url && (
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="shrink-0 p-2 text-blue-600 hover:bg-blue-50 rounded-lg transition"
            title="View source"
          >
            <ExternalLink className="w-4 h-4" />
          </a>
        )}
      </div>
    </div>
  )
}
