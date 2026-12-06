import type { Lead, Page, Run, Stats } from './api/types'
import { useApi } from './api/useApi'
import { BarList } from './components/BarList'
import { Kpis } from './components/Kpis'
import { LeadsTable } from './components/LeadsTable'
import { Panel, ResourceView } from './components/Panel'
import { RunsList } from './components/RunsList'
import { countryName, formatCount, sourceLabel } from './format'

export default function App() {
  const stats = useApi<Stats>('/stats')
  const leads = useApi<Page<Lead>>('/leads?limit=50')
  const runs = useApi<Page<Run>>('/runs?limit=6')
  const hotThreshold = stats.status === 'ok' ? stats.data.hot_threshold : null

  return (
    <div className="shell">
      <header className="top">
        <h1>Lead Radar</h1>
        <p className="muted">
          {stats.status === 'ok' ? `${stats.data.agency} · ` : ''}companies hiring for routine work, scored as
          automation leads
        </p>
      </header>

      <main>
        <ResourceView resource={stats}>{(data) => <Kpis stats={data} />}</ResourceView>

        <Panel
          title="Leads"
          resource={leads}
          aside={
            leads.status === 'ok' && <span className="muted">{formatCount(leads.data.total)} companies</span>
          }
        >
          {(page) => <LeadsTable page={page} hotThreshold={hotThreshold} />}
        </Panel>

        <div className="columns">
          <Panel title="Signals by source" resource={stats}>
            {(data) => (
              <BarList
                label="Signals by source"
                bars={data.signals_by_source.map((s) => ({ label: sourceLabel(s.source), count: s.count }))}
              />
            )}
          </Panel>
          <Panel title="Signals by country" resource={stats}>
            {(data) => (
              <BarList
                label="Signals by country"
                bars={data.signals_by_country.map((c) => ({ label: countryName(c.country), count: c.count }))}
              />
            )}
          </Panel>
          <Panel title="Recent runs" resource={runs} className="span-2">
            {(page) => <RunsList runs={page.items} />}
          </Panel>
        </div>
      </main>

      <footer className="footer muted">
        Data: JobTech JobSearch API (Arbetsförmedlingen, CC0). Company-level public contacts only. Outreach
        drafts are never sent automatically.
      </footer>
    </div>
  )
}
