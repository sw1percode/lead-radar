import type { Stats } from '../api/types'
import { formatCost, formatCount } from '../format'

export function Kpis({ stats }: { stats: Stats }) {
  const { funnel, llm_cost: cost } = stats
  const budgetShare = cost.budget_usd > 0 ? cost.month_usd / cost.budget_usd : 0

  return (
    <dl className="kpis">
      <Kpi
        label="Signals found"
        value={formatCount(funnel.signals)}
        note={`${formatCount(funnel.routine_signals)} routine`}
      />
      <Kpi
        label="Companies"
        value={formatCount(funnel.companies)}
        note={`${formatCount(funnel.scored)} scored`}
      />
      <Kpi
        label="Hot leads"
        value={formatCount(funnel.hot)}
        note={`score ≥ ${stats.hot_threshold} · ${formatCount(funnel.taken)} taken`}
        accent
      />
      <div className="kpi">
        <dt>LLM cost this month</dt>
        <dd className="kpi-value">
          {formatCost(cost.month_usd)}
          <span className="kpi-of"> / {formatCost(cost.budget_usd)}</span>
        </dd>
        <dd>
          <meter
            className="budget"
            min={0}
            max={1}
            low={0.6}
            high={0.85}
            optimum={0}
            value={Math.min(budgetShare, 1)}
            aria-label="Share of the monthly LLM budget used"
          />
        </dd>
      </div>
    </dl>
  )
}

function Kpi({
  label,
  value,
  note,
  accent,
}: {
  label: string
  value: string
  note: string
  accent?: boolean
}) {
  return (
    <div className={accent ? 'kpi kpi-accent' : 'kpi'}>
      <dt>{label}</dt>
      <dd className="kpi-value">{value}</dd>
      <dd className="kpi-note">{note}</dd>
    </div>
  )
}
