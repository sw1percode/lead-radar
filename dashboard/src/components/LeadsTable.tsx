import { Fragment, useState } from 'react'
import type { Lead, Page, Verdict } from '../api/types'
import { countryName, formatCount, formatUsd } from '../format'
import { LeadDetail } from './LeadDetail'

const COLUMNS = 6
const verdictLabels: Record<Verdict, string> = { take: 'Taken', not_ours: 'Not ours' }

export function LeadsTable({ page, hotThreshold }: { page: Page<Lead>; hotThreshold: number | null }) {
  const [open, setOpen] = useState<ReadonlySet<number>>(new Set())

  if (page.items.length === 0)
    return <p className="muted">No leads yet. They appear after the first scored run.</p>

  const toggle = (id: number) =>
    setOpen((current) => {
      const next = new Set(current)
      if (!next.delete(id)) next.add(id)
      return next
    })

  return (
    <>
      <table className="leads">
        <thead>
          <tr>
            <th scope="col">Score</th>
            <th scope="col">Company</th>
            <th scope="col" className="optional">
              Location
            </th>
            <th scope="col" className="optional">
              Service
            </th>
            <th scope="col" className="num">
              Est. ROI / month
            </th>
            <th scope="col" className="num optional">
              Open roles
            </th>
          </tr>
        </thead>
        <tbody>
          {page.items.map((lead) => {
            const isOpen = open.has(lead.company_id)
            const detailId = `lead-${lead.company_id}-detail`
            // The whole row toggles; the button inside makes that reachable by keyboard.
            return (
              <Fragment key={lead.company_id}>
                <tr className={isOpen ? 'lead-row open' : 'lead-row'} onClick={() => toggle(lead.company_id)}>
                  <td>
                    <Score value={lead.score} hotThreshold={hotThreshold} />
                  </td>
                  <td>
                    <button
                      type="button"
                      className="lead-name"
                      aria-expanded={isOpen}
                      aria-controls={detailId}
                    >
                      {lead.name}
                    </button>
                    {lead.verdict && (
                      <span className={`pill verdict-${lead.verdict}`}>{verdictLabels[lead.verdict]}</span>
                    )}
                    {lead.domain && <span className="muted sub">{lead.domain}</span>}
                    <span className="muted mobile-only">
                      {[
                        lead.service,
                        lead.city ?? countryName(lead.country),
                        `${lead.routine_signal_count} ${lead.routine_signal_count === 1 ? 'role' : 'roles'}`,
                      ]
                        .filter(Boolean)
                        .join(' · ')}
                    </span>
                  </td>
                  <td className="optional">
                    {lead.city ?? '—'}
                    <span className="muted sub">{countryName(lead.country)}</span>
                  </td>
                  <td className="optional">{lead.service ?? '—'}</td>
                  <td className="num">
                    {lead.roi_monthly_usd === null ? '—' : formatUsd(lead.roi_monthly_usd)}
                  </td>
                  <td className="num optional" title={`${lead.signal_count} postings in total`}>
                    {formatCount(lead.routine_signal_count)}
                  </td>
                </tr>
                {isOpen && (
                  <tr className="lead-detail-row" id={detailId}>
                    <td colSpan={COLUMNS}>
                      <LeadDetail companyId={lead.company_id} />
                    </td>
                  </tr>
                )}
              </Fragment>
            )
          })}
        </tbody>
      </table>
      {page.total > page.items.length && (
        <p className="muted table-note">
          Showing the top {page.items.length} of {formatCount(page.total)} leads.
        </p>
      )}
    </>
  )
}

function Score({ value, hotThreshold }: { value: number | null; hotThreshold: number | null }) {
  if (value === null) return <span className="score score-none">—</span>
  const hot = hotThreshold !== null && value >= hotThreshold
  return (
    <span className={hot ? 'score score-hot' : 'score'} title={hot ? 'Hot lead' : undefined}>
      {value}
    </span>
  )
}
