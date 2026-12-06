import type { LeadDetail as Detail } from '../api/types'
import { useApi } from '../api/useApi'
import { formatDateTime, maskContact, sourceLabel } from '../format'
import { CopyButton } from './CopyButton'
import { ResourceView } from './Panel'

export function LeadDetail({ companyId }: { companyId: number }) {
  const resource = useApi<Detail>(`/leads/${companyId}`)
  return (
    <div className="detail">
      <ResourceView resource={resource}>{(lead) => <DetailBody lead={lead} />}</ResourceView>
    </div>
  )
}

function DetailBody({ lead }: { lead: Detail }) {
  const facts = lead.enrichment?.facts
  const cities = [...new Set(lead.signals.map((s) => s.location).filter((l): l is string => Boolean(l)))]
  const contacts = facts?.public_contacts ?? []

  return (
    <div className="detail-grid">
      <section>
        <h3>Why this lead</h3>
        {lead.reasons.length ? (
          <ul className="reasons">
            {lead.reasons.map((reason) => (
              <li key={reason}>{reason}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">Not scored yet.</p>
        )}

        <h3>Company</h3>
        {facts?.summary && <p>{facts.summary}</p>}
        <dl className="facts">
          <dt>Industry</dt>
          <dd>{facts?.industry ?? '—'}</dd>
          <dt>Size</dt>
          <dd>{facts?.size ?? '—'}</dd>
          <dt>City</dt>
          <dd>{cities.join(', ') || '—'}</dd>
          <dt>Website</dt>
          <dd>
            {lead.enrichment?.website ? (
              <a href={lead.enrichment.website} target="_blank" rel="noreferrer">
                {lead.enrichment.website.replace(/^https?:\/\//, '')}
              </a>
            ) : (
              '—'
            )}
          </dd>
          <dt>Contacts</dt>
          <dd>
            {contacts.length
              ? contacts.map((contact) => (
                  <span key={contact} className="contact">
                    {maskContact(contact)}
                  </span>
                ))
              : '—'}
          </dd>
        </dl>
      </section>

      <section>
        <h3>Job postings</h3>
        <ul className="signals">
          {lead.signals.map((signal) => (
            <li key={signal.id}>
              {signal.url ? (
                <a href={signal.url} target="_blank" rel="noreferrer">
                  {signal.title}
                </a>
              ) : (
                signal.title
              )}
              {signal.is_routine && <span className="pill">routine</span>}
              <span className="muted">
                {[
                  signal.location,
                  sourceLabel(signal.source),
                  signal.posted_at && formatDateTime(signal.posted_at),
                ]
                  .filter(Boolean)
                  .join(' · ')}
              </span>
            </li>
          ))}
        </ul>

        <div className="draft-head">
          <h3>Outreach draft</h3>
          {lead.outreach_draft && <CopyButton text={lead.outreach_draft} />}
        </div>
        {lead.outreach_draft ? (
          <>
            <pre className="draft">{lead.outreach_draft}</pre>
            <p className="muted small">
              Draft only, never sent automatically{lead.model && ` · ${lead.model}`}
            </p>
          </>
        ) : (
          <p className="muted">No draft yet.</p>
        )}
      </section>
    </div>
  )
}
