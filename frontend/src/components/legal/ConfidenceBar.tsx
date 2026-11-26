import { ShieldCheck, ShieldAlert, ShieldQuestion } from 'lucide-react'

type ConfidenceLevel = 'HIGH' | 'MEDIUM' | 'LOW'

function scoreToLevel(score: number): ConfidenceLevel {
  if (score >= 0.7) return 'HIGH'
  if (score >= 0.4) return 'MEDIUM'
  return 'LOW'
}

const CONFIG: Record<ConfidenceLevel, { label: string; color: string; bg: string; icon: React.ReactNode; width: string }> = {
  HIGH: {
    label: 'High Confidence',
    color: 'text-green-700',
    bg: 'bg-green-500',
    icon: <ShieldCheck className="w-4 h-4" />,
    width: 'w-full',
  },
  MEDIUM: {
    label: 'Medium Confidence',
    color: 'text-amber-700',
    bg: 'bg-amber-500',
    icon: <ShieldAlert className="w-4 h-4" />,
    width: 'w-2/3',
  },
  LOW: {
    label: 'Low Confidence',
    color: 'text-red-700',
    bg: 'bg-red-500',
    icon: <ShieldQuestion className="w-4 h-4" />,
    width: 'w-1/3',
  },
}

export default function ConfidenceBar({ score, className = '' }: { score: number; className?: string }) {
  const level = scoreToLevel(score)
  const cfg = CONFIG[level]
  const pct = Math.round(score * 100)

  return (
    <div className={`space-y-2 ${className}`}>
      <div className="flex items-center justify-between text-sm">
        <span className={`flex items-center gap-1.5 font-medium ${cfg.color}`}>
          {cfg.icon}
          {cfg.label}
        </span>
        <span className="text-gray-500 tabular-nums">{pct}%</span>
      </div>
      <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ease-out ${cfg.bg} ${cfg.width}`}
        />
      </div>
    </div>
  )
}
