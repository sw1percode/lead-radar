// Shapes from docs/api.md. Change the contract first, then these.

export type Source = 'dou' | 'jobtech' | 'work_ua' | 'robota_ua'
export type RunKind = 'collect' | 'process'
export type RunStatus = 'running' | 'succeeded' | 'failed'
export type Verdict = 'take' | 'not_ours'
export type Channel = 'telegram' | 'airtable' | 'dashboard'
export type LlmPurpose = 'extraction' | 'scoring' | 'outreach'

export interface Page<T> {
  items: T[]
  total: number
}

export interface Run {
  id: number
  kind: RunKind
  idempotency_key: string
  status: RunStatus
  stats: Record<string, number>
  error: string | null
  started_at: string
  finished_at: string | null
}

export interface Lead {
  company_id: number
  name: string
  country: string
  org_number: string | null
  city: string | null
  domain: string | null
  score: number | null
  service: string | null
  roi_monthly_usd: number | null
  signal_count: number
  routine_signal_count: number
  sources: Source[]
  latest_signal_at: string | null
  scored_at: string | null
  verdict: Verdict | null
  changed_at: string
}

export interface Signal {
  id: number
  source: Source
  title: string
  url: string | null
  location: string | null
  posted_at: string | null
  is_routine: boolean
}

export interface Enrichment {
  website: string | null
  facts: {
    summary: string | null
    industry: string | null
    size: string | null
    public_contacts: string[] | null
  }
  fetched_at: string
}

export interface Feedback {
  verdict: Verdict
  channel: Channel
  created_at: string
}

export interface LeadDetail extends Lead {
  reasons: string[]
  outreach_draft: string | null
  model: string | null
  enrichment: Enrichment | null
  signals: Signal[]
  feedback: Feedback[]
}

export interface Stats {
  agency: string
  hot_threshold: number
  funnel: {
    signals: number
    routine_signals: number
    companies: number
    enriched: number
    scored: number
    hot: number
    taken: number
  }
  signals_by_source: { source: Source; count: number }[]
  signals_by_country: { country: string; count: number }[]
  llm_cost: {
    month_usd: number
    budget_usd: number
    by_purpose: { purpose: LlmPurpose; calls: number; cost_usd: number }[]
    by_day: { date: string; cost_usd: number }[]
  }
  last_runs: Record<RunKind, Run | null>
}
