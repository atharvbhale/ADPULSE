const API = import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1'
let csrfToken: string | null = null

export type Workspace = {
  id: number
  name: string
  description: string | null
  is_default: boolean
  is_archived: boolean
  created_at: string
  ad_count: number
}

export type AnalysisJob = {
  id: string
  ad_id: number
  status: 'queued' | 'running' | 'completed' | 'failed'
  attempt_count: number
  stage: string
  message: string
  analysis_id: number | null
  error: string | null
  stage_timings: Record<string, number>
  duration_seconds: number | null
  created_at: string
  started_at: string | null
  finished_at: string | null
  updated_at: string
}

export type Ad = {
  id: number
  workspace_id: number
  source: string
  source_ad_id: string
  page_name: string | null
  page_url: string | null
  source_url: string | null
  ad_text: string | null
  headline: string | null
  description: string | null
  call_to_action: string | null
  media_type: string | null
  media_url: string | null
  normalization_status: string
  media_fetch_status: string
  created_at: string
}

export type Evidence = {
  claim: string
  quote: string | null
  source: string
  verification: string
  frame_id?: string | null
  classification?: string
  source_refs?: string[]
  source_quotes?: Record<string, string>
  start_seconds?: number | null
  end_seconds?: number | null
  confidence?: string
  limitations?: string[]
}

export type ConversionDimension = {
  score: number | null
  rationale: string
  evidence: Evidence[]
}

export type ConversionIntelligence = {
  summary: string
  dimensions: Record<string, ConversionDimension>
  customer_resistance: {
    objection: string
    rationale: string
    evidence: Evidence[]
    confidence: string
  }[]
  offer_intelligence: {
    stated_price: string | null
    stated_commitment: string | null
    perceived_value: string | null
    urgency_claim: string | null
    unresolved_terms: string[]
    evidence: Evidence[]
  } | null
  improvement_priorities: string[]
  limitations: string[]
  confidence: string
  score: number | null
  score_coverage: number
}

export type MediaMeta = {
  id: number
  filename: string
  mime_type: string
  media_kind: 'image' | 'video'
  byte_size: number
  sha256: string
  duration_seconds?: number | null
  width?: number | null
  height?: number | null
  frame_rate?: number | null
  video_codec?: string | null
  audio_codec?: string | null
  has_audio?: boolean
}

export type FrameObservation = {
  frame_id: string
  timestamp_seconds: number
  scene_description: string | null
  visible_subjects: string[]
  product_visibility: string | null
  setting: string | null
  visual_elements: string[]
  on_screen_text: string[]
  brand_visibility: string | null
  composition: string | null
  visual_style: string | null
  change_from_previous: string | null
  confidence: string
  limitations: string[]
}

export type Analysis = {
  id: number
  ad_id: number
  provider: string
  model_name: string
  analysis_version: string
  prompt_version?: string
  model_version?: string | null
  input_sha256: string
  input_tokens?: number | null
  output_tokens?: number | null
  total_tokens?: number | null
  estimated_cost_usd?: number | null
  retry_count?: number
  fallback_model?: string | null
  processing_ms?: number | null
  media_asset_id: number | null
  status: string
  analysis_basis: string
  result: {
    summary: string
    hook: string | null
    hook_type: string | null
    primary_message: string | null
    value_proposition: string | null
    target_audience: string | null
    emotional_angle: string | null
    offer: string | null
    cta_assessment: string | null
    visual_analysis: string | null
    creative_format?: string | null
    limitations: string[]
    confidence: string
    evidence: Evidence[]
    dimensions: Record<string, { score: number; rationale: string; evidence: Evidence[] }>
    conversion_intelligence?: ConversionIntelligence | null
    video_analysis?: Record<string, unknown> | null
    timeline?: {
      start_seconds: number
      end_seconds: number
      event_type: string
      visual_description?: string | null
      on_screen_text?: string | null
      spoken_content?: string | null
      strategic_role?: string | null
      confidence: string
    }[]
    transcript?: {
      start_seconds: number
      end_seconds: number
      text: string
      speaker?: string | null
      confidence: string
    }[]
    frame_observations?: FrameObservation[]
    frame_extraction?: {
      status: 'completed' | 'partial' | 'unavailable' | 'failed'
      method: string
      candidate_count: number
      frame_count: number
      discarded_near_duplicates: number
      timestamps_seconds: number[]
      frame_ids: string[]
      warning: string | null
    } | null
  }
  score: number | null
  created_at: string
}

export type MetaAdImportResult = {
  ad: Ad
  created: boolean
  import_status: 'link_saved' | 'already_imported'
  metadata_status: 'imported' | 'not_available' | 'not_configured'
  capture_status: 'manual_capture_required'
  message: string
}

export type ProductFactRecord = {
  id: number
  organization_id: number
  workspace_id: number
  brand_name: string
  title: string
  statement: string
  fact_type: 'capability' | 'proof' | 'offer' | 'constraint' | 'other'
  source_reference: string
  status: string
  created_at: string
  updated_at: string
}

export type EvidenceReviewRecord = {
  id: number
  analysis_id: number
  ad_id: number
  evidence_key: string
  evidence_index: number
  evidence_snapshot: Evidence
  decision: 'accepted' | 'edited' | 'rejected'
  edited_claim: string | null
  note: string | null
  reviewer_user_id: number
  created_at: string
}

export type OpportunityRecord = {
  id: number
  workspace_id: number
  ad_id: number
  analysis_id: number
  evidence_key: string
  evidence_snapshot: Evidence
  title: string
  rationale: string
  status: string
  created_at: string
  updated_at: string
}

export type ExperimentVariantRecord = {
  id: number
  experiment_id: number
  name: string
  description: string
  is_control: boolean
  created_at: string
}

export type ExperimentResultRecord = {
  id: number
  experiment_id: number
  variant_id: number | null
  metric_name: string
  metric_value: number
  unit: string
  sample_size: number | null
  period_start: string | null
  period_end: string | null
  source: string
  source_reference: string | null
  note: string | null
  illustrative: boolean
  created_at: string
}

export type WorkflowExperiment = {
  id: number
  workspace_id: number
  ad_id: number | null
  analysis_id: number | null
  opportunity_id: number | null
  title: string
  category: string
  hypothesis: string
  change_description: string
  primary_metric: string
  guardrail_metric: string
  status: 'planned' | 'running' | 'completed' | 'paused' | 'archived'
  owner_user_id: number
  starts_on: string | null
  ends_on: string | null
  created_at: string
  updated_at: string
  variants: ExperimentVariantRecord[]
  results: ExperimentResultRecord[]
}

export type LearningRecord = {
  id: number
  workspace_id: number
  experiment_id: number | null
  statement: string
  scope: string
  confidence: string
  source_reference: string | null
  created_at: string
}

export type UserIdentity = {
  id: number
  email: string
  organization: { id: number; name: string }
  role: 'owner' | 'admin' | 'strategist' | 'viewer'
  email_verified: boolean
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers)
  const method = (init?.method || 'GET').toUpperCase()
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && csrfToken) {
    headers.set('X-CSRF-Token', csrfToken)
  }
  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), 30_000)
  try {
    // Health/readiness endpoints live outside /api/v1 and are passed as absolute URLs.
    // All ordinary API paths remain relative to the configured API base.
    const isRootSystemRoute = path === '/health' || path === '/ready'
    const url = /^https?:\/\//i.test(path)
      ? path
      : isRootSystemRoute
        ? path
        : `${API}${path}`
    const response = await fetch(url, { ...init, headers, credentials: 'include', signal: controller.signal })
    const nextCsrf = response.headers.get('X-CSRF-Token')
    if (nextCsrf) csrfToken = nextCsrf
    if (response.status === 204) return undefined as T
    if (!response.ok) {
      const body = await response.json().catch(() => ({}))
      const detail = body.detail
      throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`)
    }
    return response.json() as Promise<T>
  } catch (cause) {
    if (controller.signal.aborted) {
      throw new Error('The API request timed out after 30 seconds. Check the service connection and try again.')
    }
    throw cause
  } finally {
    window.clearTimeout(timeoutId)
  }
}

export const api = {
  me: () => request<UserIdentity>('/auth/me'),
  csrf: async () => { await request<{ status: string }>('/auth/csrf'); },
  login: (email: string, password: string) => request<UserIdentity>('/auth/login', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password }),
  }),
  register: (email: string, password: string, organization_name: string) => request<UserIdentity>('/auth/register', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, password, organization_name }),
  }),
  logout: () => request<void>('/auth/logout', { method: 'POST' }),
  workspaces: () => request<Workspace[]>('/workspaces'),
  createWorkspace: (name: string, description?: string) => request<Workspace>('/workspaces', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, description }),
  }),
  updateWorkspace: (id: number, values: { name?: string; description?: string | null }) => request<Workspace>(`/workspaces/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  }),
  archiveWorkspace: (id: number) => request<void>(`/workspaces/${id}`, { method: 'DELETE' }),
  listAds: (workspaceId?: number) => request<Ad[]>(`/ads?limit=200${workspaceId ? `&workspace_id=${workspaceId}` : ''}`),
  analyses: (id: number) => request<Analysis[]>(`/ads/${id}/analyses`),
  importMetaUrl: (url: string, workspaceId = 1) => request<MetaAdImportResult>('/imports/meta/url', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ url, workspace_id: workspaceId }),
  }),
  updateAd: (id: number, values: Partial<Pick<Ad, 'ad_text' | 'headline' | 'description' | 'call_to_action' | 'page_name'>>) => request<Ad>(`/ads/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  }),
  upload: async (id: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<MediaMeta>(`/ads/${id}/media`, { method: 'POST', body: form })
  },
  startAnalysis: (id: number) => request<AnalysisJob>(`/ads/${id}/analysis-jobs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  }),
  analysisJob: (jobId: string) => request<AnalysisJob>(`/ads/analysis-jobs/${jobId}`),
  latestAnalysisJob: (adId: number) => request<AnalysisJob | null>(`/ads/${adId}/analysis-jobs/latest`),
  analyze: (id: number) => request<Analysis>(`/ads/${id}/analyze`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  }),
  health: () => request<{ status: string; service: string; version?: string }>(`${API.replace('/api/v1', '')}/health`),
  readiness: () => request<{ status: string; service: string }>(`${API.replace('/api/v1', '')}/ready`),
  productFacts: (workspaceId: number, brandName?: string) => request<ProductFactRecord[]>(`/workflow/product-facts?workspace_id=${workspaceId}${brandName ? `&brand_name=${encodeURIComponent(brandName)}` : ''}`),
  createProductFact: (values: { workspace_id: number; brand_name: string; title: string; statement: string; fact_type: ProductFactRecord['fact_type']; source_reference: string }) => request<ProductFactRecord>('/workflow/product-facts', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  deleteProductFact: (id: number) => request<void>(`/workflow/product-facts/${id}`, { method: 'DELETE' }),
  evidenceReviews: (analysisId: number) => request<EvidenceReviewRecord[]>(`/workflow/reviews?analysis_id=${analysisId}`),
  createEvidenceReview: (values: { analysis_id: number; evidence_index: number; decision: EvidenceReviewRecord['decision']; edited_claim?: string; note?: string }) => request<EvidenceReviewRecord>('/workflow/reviews', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  opportunities: (workspaceId: number) => request<OpportunityRecord[]>(`/workflow/opportunities?workspace_id=${workspaceId}`),
  createOpportunity: (values: { analysis_id: number; evidence_index: number; title: string; rationale: string }) => request<OpportunityRecord>('/workflow/opportunities', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  experiments: (workspaceId: number) => request<WorkflowExperiment[]>(`/workflow/experiments?workspace_id=${workspaceId}`),
  createExperiment: (values: { workspace_id: number; ad_id?: number; analysis_id?: number; opportunity_id?: number; title: string; category: string; hypothesis: string; change_description: string; primary_metric: string; guardrail_metric: string }) => request<WorkflowExperiment>('/workflow/experiments', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  updateExperiment: (id: number, values: { status?: WorkflowExperiment['status']; title?: string; hypothesis?: string; change_description?: string }) => request<WorkflowExperiment>(`/workflow/experiments/${id}`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  createVariant: (experimentId: number, values: { name: string; description: string; is_control?: boolean }) => request<ExperimentVariantRecord>(`/workflow/experiments/${experimentId}/variants`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  createExperimentResult: (experimentId: number, values: { variant_id?: number; metric_name: string; metric_value: number; unit: string; sample_size?: number; source: 'manual' | 'illustrative'; illustrative?: boolean; note?: string }) => request<ExperimentResultRecord>(`/workflow/experiments/${experimentId}/results`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  importExperimentResults: (experimentId: number, file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<{ imported: number; results: ExperimentResultRecord[]; notice: string }>(`/workflow/experiments/${experimentId}/results/import`, { method: 'POST', body: form })
  },
  learnings: (workspaceId: number) => request<LearningRecord[]>(`/workflow/learnings?workspace_id=${workspaceId}`),
  createLearning: (values: { workspace_id: number; experiment_id?: number; statement: string; scope: 'workspace' | 'brand' | 'creative_type'; confidence: 'low' | 'medium' | 'high'; source_reference?: string }) => request<LearningRecord>('/workflow/learnings', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values),
  }),
  media: (id: number) => `${API}/ads/${id}/media/file`,
  mediaForAnalysis: (adId: number, analysisId: number) => `${API}/ads/${adId}/analyses/${analysisId}/media/file`,
  mediaMeta: (id: number) => request<MediaMeta>(`/ads/${id}/media`),
  mediaMetaForAnalysis: (adId: number, analysisId: number) => request<MediaMeta>(`/ads/${adId}/analyses/${analysisId}/media`),
}
