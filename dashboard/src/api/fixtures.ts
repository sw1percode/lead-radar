// Synthetic data shaped by docs/api.md, for `pnpm dev:fixtures` and tests. Companies and domains are made up.
import { ApiError } from './client'
import type { Lead, LeadDetail, Page, Run, Signal, Stats } from './types'

interface Company {
  id: number
  name: string
  orgNumber: string
  domain: string
  city: string
  industry: string
  size: string
  score: number | null
  service: string | null
  roi: number | null
  roles: string[]
  otherRoles?: string[]
  reasons: string[]
  verdict?: 'take' | 'not_ours'
}

const companies: Company[] = [
  {
    id: 42,
    name: 'Nordfrakt AB',
    orgNumber: '5560000042',
    domain: 'nordfrakt.example',
    city: 'Göteborg',
    industry: 'Logistics',
    size: '50-200',
    score: 84,
    service: 'Document processing',
    roi: 3200,
    roles: ['Orderhandläggare', 'Orderhandläggare, deltid', 'Fakturahandläggare'],
    otherRoles: ['Lastbilschaufför'],
    reasons: [
      '3 open order and invoice handling roles',
      'Invoices handled by hand per the careers page',
      'Freight documents arrive as PDF and e-mail',
    ],
    verdict: 'take',
  },
  {
    id: 57,
    name: 'Vasa Bygghandel AB',
    orgNumber: '5560000057',
    domain: 'vasabygg.example',
    city: 'Västerås',
    industry: 'Wholesale',
    size: '200-500',
    score: 78,
    service: 'RPA',
    roi: 2650,
    roles: ['Ordermottagare', 'Kundtjänstmedarbetare order', 'Inköpsassistent'],
    reasons: ['3 routine order-entry roles in one month', 'ERP named in postings: manual re-keying'],
  },
  {
    id: 63,
    name: 'Kronlund Redovisning AB',
    orgNumber: '5560000063',
    domain: 'kronlund.example',
    city: 'Stockholm',
    industry: 'Accounting',
    size: '20-50',
    score: 76,
    service: 'Document processing',
    roi: 2400,
    roles: ['Ekonomiassistent', 'Reskontraansvarig'],
    reasons: ['Receipts and supplier invoices keyed in by hand', 'Two openings for the same routine task'],
  },
  {
    id: 71,
    name: 'Älvdal Energi AB',
    orgNumber: '5560000071',
    domain: 'alvdalenergi.example',
    city: 'Umeå',
    industry: 'Utilities',
    size: '200-500',
    score: 71,
    service: 'AI agent',
    roi: 2100,
    roles: ['Kundservicemedarbetare', 'Kundservicemedarbetare, vikariat'],
    otherRoles: ['Elnätsingenjör'],
    reasons: ['Seasonal customer-service hiring', 'FAQ-type questions dominate per the support page'],
  },
  {
    id: 88,
    name: 'Sörmark Medical AB',
    orgNumber: '5560000088',
    domain: 'sormark.example',
    city: 'Uppsala',
    industry: 'Healthcare supplies',
    size: '50-200',
    score: 64,
    service: 'CRM/ERP integration',
    roi: 1500,
    roles: ['Administratör order och lager', 'Dataregistrerare'],
    reasons: ['Orders copied between webshop and ERP', 'Data entry role posted twice'],
  },
  {
    id: 93,
    name: 'Ljusbo Fastigheter AB',
    orgNumber: '5560000093',
    domain: 'ljusbo.example',
    city: 'Malmö',
    industry: 'Real estate',
    size: '20-50',
    score: 58,
    service: 'RPA',
    roi: 1100,
    roles: ['Hyresadministratör'],
    otherRoles: ['Fastighetstekniker'],
    reasons: ['Rent ledger administration is rule-based', 'Only one routine role so far'],
    verdict: 'not_ours',
  },
  {
    id: 101,
    name: 'Tallvik E-handel AB',
    orgNumber: '5560000101',
    domain: 'tallvik.example',
    city: 'Jönköping',
    industry: 'E-commerce',
    size: '10-20',
    score: 47,
    service: 'AI agent',
    roi: 650,
    roles: ['Kundtjänst e-handel'],
    reasons: ['Small team, one support role'],
  },
  {
    id: 117,
    name: 'Hamnstad Logistik AB',
    orgNumber: '5560000117',
    domain: 'hamnstad.example',
    city: 'Helsingborg',
    industry: 'Logistics',
    size: '50-200',
    score: null,
    service: null,
    roi: null,
    roles: ['Speditionsassistent'],
    reasons: [],
  },
]

const day = (date: number, time: string) => `2026-12-${String(date).padStart(2, '0')}T${time}Z`

function signalsOf(company: Company): Signal[] {
  const titles = [
    ...company.roles.map((t) => [t, true] as const),
    ...(company.otherRoles ?? []).map((t) => [t, false] as const),
  ]
  return titles.map(([title, isRoutine], i) => {
    const id = company.id * 10 + i
    return {
      id,
      source: 'jobtech',
      title,
      url: `https://arbetsformedlingen.se/platsbanken/annonser/${29_000_000 + id}`,
      location: company.city,
      posted_at: day(5 - i, '09:30:00'),
      is_routine: isRoutine,
    }
  })
}

function leadOf(company: Company): Lead {
  const signals = signalsOf(company)
  const scoredAt = company.score === null ? null : day(6, '06:03:40')
  return {
    company_id: company.id,
    name: company.name,
    country: 'SE',
    org_number: company.orgNumber,
    city: company.city,
    domain: company.domain,
    score: company.score,
    service: company.service,
    roi_monthly_usd: company.roi,
    signal_count: signals.length,
    routine_signal_count: company.roles.length,
    sources: ['jobtech'],
    latest_signal_at: signals[0]?.posted_at ?? null,
    scored_at: scoredAt,
    verdict: company.verdict ?? null,
    changed_at: company.verdict ? day(6, '08:15:00') : (scoredAt ?? day(6, '06:01:12')),
  }
}

function detailOf(company: Company): LeadDetail {
  const scored = company.score !== null
  return {
    ...leadOf(company),
    reasons: company.reasons,
    outreach_draft: scored
      ? `Hi ${company.name.replace(/ AB$/, '')} team,\n\nWe noticed you are hiring for ${company.roles[0]?.toLowerCase()}. ` +
        `Teams like yours usually hand this work to an automation that runs around the clock and keeps people ` +
        `for the exceptions.\n\nWould a 20-minute call next week be useful?\n\nBest regards,\nRobomate`
      : null,
    model: scored ? 'claude-sonnet-5-5' : null,
    enrichment: scored
      ? {
          website: `https://${company.domain}`,
          facts: {
            summary: `${company.industry} company based in ${company.city}.`,
            industry: company.industry,
            size: company.size,
            public_contacts: [`info@${company.domain}`, `sales@${company.domain}`, '+46 31 000 00 00'],
          },
          fetched_at: day(6, '06:02:10'),
        }
      : null,
    signals: signalsOf(company),
    feedback: company.verdict
      ? [{ verdict: company.verdict, channel: 'telegram', created_at: day(6, '08:15:00') }]
      : [],
  }
}

const runs: Run[] = [
  {
    id: 18,
    kind: 'process',
    idempotency_key: 'process-2026-12-06',
    status: 'succeeded',
    stats: { routine_signals: 21, companies_touched: 9, enriched: 7, scored: 7, llm_calls: 21 },
    error: null,
    started_at: day(6, '06:01:20'),
    finished_at: day(6, '06:04:02'),
  },
  {
    id: 17,
    kind: 'collect',
    idempotency_key: 'collect-2026-12-06',
    status: 'succeeded',
    stats: { fetched: 120, new_signals: 34 },
    error: null,
    started_at: day(6, '06:00:00'),
    finished_at: day(6, '06:01:12'),
  },
  {
    id: 16,
    kind: 'process',
    idempotency_key: 'process-2026-12-05',
    status: 'failed',
    stats: { routine_signals: 14, companies_touched: 6, enriched: 3, scored: 0, llm_calls: 3 },
    error: 'LLM budget check failed: provider timeout',
    started_at: day(5, '06:01:05'),
    finished_at: day(5, '06:02:40'),
  },
  {
    id: 15,
    kind: 'collect',
    idempotency_key: 'collect-2026-12-05',
    status: 'succeeded',
    stats: { fetched: 98, new_signals: 27 },
    error: null,
    started_at: day(5, '06:00:00'),
    finished_at: day(5, '06:00:58'),
  },
]

const stats: Stats = {
  agency: 'Robomate',
  hot_threshold: 70,
  funnel: { signals: 340, routine_signals: 128, companies: 61, enriched: 40, scored: 40, hot: 12, taken: 3 },
  signals_by_source: [{ source: 'jobtech', count: 340 }],
  signals_by_country: [{ country: 'SE', count: 340 }],
  llm_cost: {
    month_usd: 1.84,
    budget_usd: 10,
    by_purpose: [
      { purpose: 'extraction', calls: 40, cost_usd: 0.41 },
      { purpose: 'scoring', calls: 40, cost_usd: 0.92 },
      { purpose: 'outreach', calls: 22, cost_usd: 0.51 },
    ],
    by_day: [
      { date: '2026-12-04', cost_usd: 0.62 },
      { date: '2026-12-05', cost_usd: 0.91 },
      { date: '2026-12-06', cost_usd: 0.31 },
    ],
  },
  last_runs: { collect: runs[1] ?? null, process: runs[0] ?? null },
}

function page<T>(items: T[], params: URLSearchParams): Page<T> {
  const offset = Number(params.get('offset') ?? 0)
  const limit = Number(params.get('limit') ?? 50)
  return { items: items.slice(offset, offset + limit), total: items.length }
}

export function fixtureGet(path: string): unknown {
  const url = new URL(path, 'http://fixtures')
  const detailMatch = /^\/leads\/(\d+)$/.exec(url.pathname)
  if (detailMatch) {
    const company = companies.find((c) => c.id === Number(detailMatch[1]))
    if (!company) throw new ApiError(404, 'Lead not found')
    return detailOf(company)
  }
  switch (url.pathname) {
    case '/stats':
      return stats
    case '/leads':
      return page(companies.map(leadOf), url.searchParams)
    case '/runs':
      return page(runs, url.searchParams)
    default:
      throw new ApiError(404, `No fixture for ${path}`)
  }
}
