import { CheckCircle2, ArrowRight } from 'lucide-react'
import type { ActionStep, LegalSource } from '@/lib/legalApi'

export default function ActionPlan({
  steps,
  sources = [],
}: {
  steps: ActionStep[]
  sources?: LegalSource[]
}) {
  if (!steps.length) return null

  const sourceMap = Object.fromEntries(
    sources.map((s, i) => [`src_${i}`, s]),
  )

  return (
    <div className="space-y-0">
      {steps.map((step, idx) => (
        <div key={step.step} className="flex gap-4">
          <div className="flex flex-col items-center">
            <div className="w-8 h-8 rounded-full bg-blue-600 text-white flex items-center justify-center text-sm font-bold shrink-0">
              {step.step}
            </div>
            {idx < steps.length - 1 && (
              <div className="w-0.5 flex-1 bg-blue-200 my-1" />
            )}
          </div>
          <div className={`pb-6 ${idx === steps.length - 1 ? 'pb-0' : ''}`}>
            <div className="flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-blue-600 mt-0.5 shrink-0" />
              <div>
                <p className="font-medium text-sm text-gray-900">{step.action}</p>
                <p className="text-xs text-gray-600 mt-1">{step.reason}</p>
                {step.source_ids && step.source_ids.length > 0 && (
                  <div className="flex flex-wrap gap-2 mt-2">
                    {step.source_ids.map((sid) => {
                      const src = sourceMap[sid]
                      if (!src?.url) return null
                      return (
                        <a
                          key={sid}
                          href={src.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline"
                        >
                          <ArrowRight className="w-3 h-3" />
                          {src.source_name}
                        </a>
                      )
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}
