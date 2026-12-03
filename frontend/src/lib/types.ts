// Contratos da API v1 (espelham app/schemas no backend).

export type Role = 'owner' | 'admin' | 'analyst' | 'viewer'
export type ProcessingStatus = 'queued' | 'processing' | 'ready' | 'failed'
export type JobStatus = 'queued' | 'running' | 'succeeded' | 'failed'
export type GroundingStatus =
  | 'grounded'
  | 'partially_grounded'
  | 'insufficient_evidence'
  | 'failed_validation'

export interface Organization {
  id: string
  name: string
  slug: string
}

export interface Me {
  id: string
  email: string
  full_name: string
  memberships: { organization: Organization; role: Role }[]
}

export interface Company {
  id: string
  name: string
  ticker: string | null
}

export interface Version {
  id: string
  version_number: number
  original_filename: string
  mime_type: string
  size_bytes: number
  page_count: number | null
  status: ProcessingStatus
  error_code: string | null
  error_message: string | null
  extracted_metadata: {
    chunks?: number
    parents?: number
    metrics?: number
    warnings?: string[]
    embedding_model?: string
    embedding_is_mock?: boolean
    ocr_pages?: number[]
  }
  created_at: string
  processed_at: string | null
}

export interface DocumentItem {
  id: string
  title: string
  document_type: string
  fiscal_year: number | null
  fiscal_period: string | null
  currency: string | null
  status: ProcessingStatus
  company: Company | null
  current_version: Version | null
  created_at: string
  updated_at: string
}

export interface Page<T> {
  items: T[]
  next_cursor: string | null
  total: number | null
}

export interface Job {
  id: string
  status: JobStatus
  stage: string
  progress: number
  attempts: number
  error_code: string | null
  error_message: string | null
}

export interface PageText {
  page_number: number
  page_label: string | null
  text: string
  ocr_used: boolean
}

export interface Chunk {
  id: string
  level: 'parent' | 'child'
  chunk_index: number
  chunk_type: 'text' | 'table'
  content: string
  section_title: string | null
  section_path: string[]
  page_start: number | null
  page_end: number | null
  token_count: number
  metadata: { injection_signals?: string[]; ocr?: boolean }
}

export interface Citation {
  marker: string
  chunk_id: string | null
  document_id: string | null
  document_title: string
  page_number: number | null
  section_title: string | null
  excerpt: string
  rerank_score: number | null
  verified: boolean
  unverified_figures: string[]
}

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  status: 'streaming' | 'complete' | 'failed'
  grounding_status: GroundingStatus | null
  llm_provider: string | null
  llm_model: string | null
  is_mock: boolean
  latency_ms: number | null
  created_at: string
  citations: Citation[]
}

export interface Scope {
  document_ids: string[]
  company_ids: string[]
  fiscal_years: number[]
}

export interface Conversation {
  id: string
  title: string
  scope: Scope
  created_at: string
  updated_at: string
}

export interface ConversationDetail extends Conversation {
  messages: Message[]
}

export interface SearchHit {
  chunk_id: string
  document_id: string
  document_title: string
  company: string | null
  period: string | null
  page_start: number | null
  page_end: number | null
  section_title: string | null
  chunk_type: string
  content: string
  vector_rank: number | null
  fts_rank: number | null
  fused_score: number
  rerank_score: number | null
}

export interface SearchResponse {
  hits: SearchHit[]
  trace: Record<string, unknown> & { fallbacks: string[]; reranker: string; embedding_model: string }
  timings_ms: Record<string, number>
}

export type MetricType =
  | 'revenue'
  | 'operating_income'
  | 'net_income'
  | 'ebitda'
  | 'total_assets'
  | 'total_liabilities'
  | 'total_debt'
  | 'operating_cash_flow'
  | 'operating_expenses'
  | 'gross_profit'

export type VerificationStatus = 'unverified' | 'source_verified' | 'user_verified' | 'rejected'

export interface Metric {
  id: string
  document_id: string
  chunk_id: string | null
  metric_type: MetricType
  label_raw: string
  value_raw: string
  value: string
  currency: string | null
  scale: string
  period_label: string | null
  fiscal_year: number | null
  fiscal_period: string | null
  consolidation: string
  page_number: number | null
  extraction_method: string
  confidence: number
  verification_status: VerificationStatus
}

export interface ComparisonResponse {
  columns: { document_id: string; title: string; company: string | null; period: string | null; fiscal_year: number | null }[]
  rows: {
    metric_type: MetricType
    cells: {
      document_id: string
      metric_id: string | null
      value: string | null
      currency: string | null
      verification_status: VerificationStatus | null
      page_number: number | null
      confidence: number | null
      marker: string | null
    }[]
    changes: { from: string; to: string; comparable: boolean; abs_change?: string; pct_change?: string | null; reason: string | null }[]
  }[]
  notes: string[]
}

export interface ProviderInfo {
  kind: 'llm' | 'embedding' | 'reranker'
  name: string
  models: string[]
  configured: boolean
  is_mock: boolean
  env_vars: string[]
  label: string | null
  allows_custom_model: boolean
  accepts_saved_key: boolean
  accepts_base_url: boolean
  key_saved: boolean
  key_hint: string | null
  base_url: string | null
}

export interface RAGConfig {
  vector_top_k: number
  fts_top_k: number
  use_vector: boolean
  use_fts: boolean
  fusion: 'rrf' | 'weighted'
  rrf_k: number
  candidates_to_rerank: number
  final_sources: number
  query_rewriting: boolean
  query_expansion: boolean
  multi_query: boolean
  parent_expansion: boolean
  reranker: string
  context_token_budget: number
  [key: string]: unknown
}

export interface AISettings {
  llm_provider: string
  llm_model: string
  embedding_provider: string
  embedding_model: string
  reranker: string
  rag_config: RAGConfig
}

export interface DashboardSummary {
  documents: { total: number; by_status: Partial<Record<ProcessingStatus, number>> }
  active_jobs: number
  recent_documents: { id: string; title: string; status: ProcessingStatus; company: string | null; fiscal_year: number | null; created_at: string }[]
  recent_conversations: { id: string; title: string; updated_at: string }[]
  recent_activity: { action: string; resource_type: string | null; resource_id: string | null; created_at: string }[]
}

export interface EvaluationRun {
  id: string
  dataset_name: string
  status: string
  providers: { embedding?: string; llm?: string | null }
  summary_metrics: {
    retrieval: Record<string, Record<string, number>>
    generation: Record<string, number | null> | null
    generation_is_mock: boolean
  }
  created_at: string
  results?: { question_id: string; question: string; answer: string | null; metrics: Record<string, unknown> }[]
}
