import { api } from '@/lib/api-client'

// ---------- Types ----------

export interface LegalIssue {
  issue: string
  confidence: number
}

export interface RelevantLaw {
  act: string
  section: string
  relevance: string
  source: string
  url: string
  status?: string
}

export interface Judgment {
  case_name: string
  court: string
  date: string
  citation: string
  why_relevant: string
  source_url: string
  relevance_score: number
}

export interface ActionStep {
  step: number
  action: string
  reason: string
  source_ids?: string[]
}

export interface LegalSource {
  source_name: string
  source_type: string
  url: string
  authority_level?: string
  jurisdiction?: string
  retrieved_at?: string
}

export interface GuidanceResponse {
  request_id: string
  summary: string
  legal_issues: LegalIssue[]
  relevant_laws: RelevantLaw[]
  constitutional_references: Record<string, unknown>[]
  judgments: Judgment[]
  action_plan: ActionStep[]
  questions_to_clarify: string[]
  limitations: string[]
  confidence: number
  sources: LegalSource[]
  latency_ms?: number
}

export interface LegalSearchResult {
  query: string
  acts: Record<string, unknown>[]
  judgments: Record<string, unknown>[]
  constitutional_refs: Record<string, unknown>[]
  total: number
}

export interface LegalChatResponse {
  conversation_id: number
  request_id?: string
  answer: string
  legal_issues: LegalIssue[]
  relevant_laws: RelevantLaw[]
  judgments: Judgment[]
  action_plan: ActionStep[]
  questions_to_clarify: string[]
  confidence: number
  sources: LegalSource[]
  limitations: string[]
  latency_ms?: number
}

export interface DocumentChatResponse {
  conversation_id: number
  answer: string
  document_clauses_used: number
  legal_sources_used: number
  acts: { act: string; url: string }[]
  judgments: { case_name: string; url: string }[]
  latency_ms?: number
  warning?: string
}

// ---------- API functions ----------

export async function analyzeGuidance(params: {
  situation: string
  state?: string
  language?: string
  document_id?: number
}): Promise<GuidanceResponse> {
  const res = await api.post('/guidance/analyze', params, { timeout: 120000 })
  return res.data
}

export async function searchLegal(params: {
  query: string
  state?: string
  court?: string
  date_from?: string
  date_to?: string
  include_judgments?: boolean
  include_constitution?: boolean
}): Promise<LegalSearchResult> {
  const res = await api.post('/legal/search', params, { timeout: 60000 })
  return res.data
}

export async function searchJudgments(params: {
  query: string
  court?: string
  act?: string
  section?: string
  state?: string
  date_from?: string
  date_to?: string
  limit?: number
}): Promise<{ query: string; judgments: Record<string, unknown>[]; total: number }> {
  const res = await api.post('/legal/judgments/search', params, { timeout: 60000 })
  return res.data
}

export async function sendLegalChat(params: {
  message: string
  conversation_id?: number
  state?: string
  language?: string
}): Promise<LegalChatResponse> {
  const res = await api.post('/legal/chat', params, { timeout: 120000 })
  return res.data
}

export async function sendDocumentChat(
  documentId: number,
  params: {
    message: string
    conversation_id?: number
    state?: string
    language?: string
  },
): Promise<DocumentChatResponse> {
  const res = await api.post(`/documents/${documentId}/chat`, params, { timeout: 120000 })
  return res.data
}

// ---------------------------------------------------------------------------
// Module 3 — Legal Document Generator
// ---------------------------------------------------------------------------

export interface UserFacts {
  sender_name?: string
  sender_address?: string
  recipient_name?: string
  recipient_address?: string
  amount?: string
  date_of_incident?: string
  order_number?: string
  payment_method?: string
  evidence_available?: string
  requested_remedy?: string
  previous_communications?: string
  other?: string
}

export interface DocumentLaw {
  act: string
  section: string
  relevance: string
  source?: string
  url?: string
  status?: string
}

export interface DocumentJudgment {
  case_name: string
  court: string
  date: string
  citation?: string
  why_relevant: string
  source_url?: string
  relevance_score?: number
}

export interface DocumentSource {
  source_name: string
  source_type: string
  url: string
  authority_level?: string
  jurisdiction?: string
}

export interface DocumentResponse {
  request_id: string
  document_type: string
  document_text: string
  research_status: string
  status: string
  acts: DocumentLaw[]
  judgments: DocumentJudgment[]
  sources: DocumentSource[]
  questions_to_clarify: string[]
  provider: string
  model: string
  latency_ms: number
}

export async function generateNotice(params: {
  situation: string
  user_facts?: UserFacts
  state?: string
}): Promise<DocumentResponse> {
  const res = await api.post('/module3/notice', params, { timeout: 150000 })
  return res.data
}

export async function generateComplaint(params: {
  situation: string
  user_facts?: UserFacts
  state?: string
}): Promise<DocumentResponse> {
  const res = await api.post('/module3/complaint', params, { timeout: 150000 })
  return res.data
}

export async function generateReply(params: {
  situation: string
  received_document_text?: string
  received_document_id?: number
  user_facts?: UserFacts
  state?: string
}): Promise<DocumentResponse> {
  const res = await api.post('/module3/reply', params, { timeout: 150000 })
  return res.data
}

export async function exportDocx(params: {
  document_text: string
  title?: string
}): Promise<Blob> {
  const res = await api.post(
    '/module3/export/docx',
    { document_text: params.document_text, title: params.title ?? 'Legal Document' },
    {
      responseType: 'blob',
      timeout: 60000,
    },
  )
  return res.data
}

export async function exportPdf(params: {
  document_text: string
  title?: string
}): Promise<Blob> {
  const res = await api.post(
    '/module3/export/pdf',
    { document_text: params.document_text, title: params.title ?? 'Legal Document' },
    {
      responseType: 'blob',
      timeout: 60000,
    },
  )
  return res.data
}

export const INDIAN_STATES = [
  'Andhra Pradesh', 'Arunachal Pradesh', 'Assam', 'Bihar', 'Chhattisgarh',
  'Goa', 'Gujarat', 'Haryana', 'Himachal Pradesh', 'Jharkhand', 'Karnataka',
  'Kerala', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram',
  'Nagaland', 'Odisha', 'Punjab', 'Rajasthan', 'Sikkim', 'Tamil Nadu',
  'Telangana', 'Tripura', 'Uttar Pradesh', 'Uttarakhand', 'West Bengal',
  'Delhi', 'Jammu and Kashmir', 'Ladakh', 'Puducherry',
]

export const LANGUAGES = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'Hindi' },
  { code: 'gu', label: 'Gujarati' },
]
