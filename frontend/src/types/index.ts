export interface DocumentItem {
  id: number
  filename: string
  status: string
  document_type: string | null
  risk_score: number | null
  created_at: string
}

export interface Clause {
  clause_id: string
  page_number: number
  heading: string
  clause_text: string
  confidence: number
}

export interface RedFlag {
  rule_id: string
  clause_id: string
  category: string
  severity: 'HIGH' | 'MEDIUM' | 'LOW'
  trigger_text: string
}

export interface Entity {
  type: string
  value: string
  clause_id: string | null
  confidence: number
}