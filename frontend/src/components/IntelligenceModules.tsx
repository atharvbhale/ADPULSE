import { useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  Activity, AudioLines, BadgeCheck, BrainCircuit, ChartNoAxesColumnIncreasing,
  CircleAlert, Eye, FlaskConical, Layers3, Plus, Radar, ShieldAlert,
  Sparkles, Target,
} from 'lucide-react'
import { api } from '../lib/api'
import type { Ad, Analysis, Evidence, ProductFactRecord, WorkflowExperiment, EvidenceReviewRecord, OpportunityRecord } from '../lib/api'

type AnalysisRecord = { ad: Ad; analysis: Analysis }
type ProductFact = { id: string | number; text: string; source: string; createdAt: string; factType?: string }
type Props = {
  moduleName: string
  records: AnalysisRecord[]
  selectedAd: Ad | null
  selectedAnalysis: Analysis | null
  ads: Ad[]
  workspaceId: number | null
  demoMode: boolean
  onSelectAd: (adId: number) => void
}

type Tone = 'lime' | 'blue' | 'amber' | 'violet' | 'muted' | 'red'

const textOf = (analysis: Analysis) => {
  const r = analysis.result
  return [
    r.summary,
    r.hook,
    r.primary_message,
    r.value_proposition,
    r.target_audience,
    r.emotional_angle,
    ...((r.timeline || []).flatMap(e => [e.on_screen_text, e.spoken_content, e.visual_description])),
    ...((r.transcript || []).map(segment => segment.text)),
  ].filter(Boolean).join(' ')
}

const compact = (value: string | null | undefined, fallback = 'Not returned by analysis') =>
  value?.trim() || fallback

function CategoryPill({ label, tone = 'muted', icon }: { label: string; tone?: Tone; icon?: ReactNode }) {
  return <span className={`category-pill tone-${tone}`}>{icon}{label}</span>
}

function Metric({ label, value, note }: { label: string; value: string; note: string }) {
  return <div className="module-metric"><span>{label}</span><b>{value}</b><small>{note}</small></div>
}

function ModuleCard({ title, eyebrow, icon, children }: { title: string; eyebrow: string; icon: ReactNode; children: ReactNode }) {
  return <section className="module-card"><div className="module-card-head"><div><span>{eyebrow}</span><h3>{title}</h3></div><div className="module-card-icon">{icon}</div></div>{children}</section>
}

function Empty({ text }: { text: string }) {
  return <div className="module-empty">{text}</div>
}

function ProgressBar({ value, max = 100, tone = 'lime' }: { value: number; max?: number; tone?: Tone }) {
  const percentage = max > 0 ? Math.max(0, Math.min(100, value / max * 100)) : 0
  return <div className="visual-progress"><i className={`progress-${tone}`} style={{ width: `${percentage}%` }} /></div>
}

function BarList({ items, total }: { items: [string, number][]; total: number }) {
  return <div className="visual-bar-list">
    {items.length ? items.map(([label, count]) => <div className="visual-bar-row" key={label}>
      <div className="visual-bar-label"><span>{label}</span><b>{count}</b></div>
      <ProgressBar value={count} max={Math.max(total, count)} />
    </div>) : <small className="visual-empty">No returned categories yet.</small>}
  </div>
}

function StackedBar({ segments, total }: { segments: { label: string; value: number; tone: Tone }[]; total: number }) {
  return <div className="stacked-visual" role="img" aria-label={segments.map(segment => `${segment.label}: ${segment.value}`).join(', ')}>
    {segments.map(segment => <i key={segment.label} className={`stacked-${segment.tone}`} style={{ width: `${total ? segment.value / total * 100 : 0}%` }} title={`${segment.label}: ${segment.value}`} />)}
  </div>
}

function latestByAd(records: AnalysisRecord[]) {
  const latest = new Map<number, AnalysisRecord>()
  for (const record of [...records].sort((a, b) => a.analysis.created_at.localeCompare(b.analysis.created_at))) {
    latest.set(record.ad.id, record)
  }
  return [...latest.values()]
}

/**
 * The media asset is the creative identity when present. input_sha256 also
 * includes captured copy, so using it alone incorrectly turns a copy-capture
 * change into a new media creative. Copy-only records still use the input hash.
 */
type CreativeGroup = { key: string; record: AnalysisRecord; runs: number }
function groupCreativeRecords(records: AnalysisRecord[]): CreativeGroup[] {
  const groups = new Map<string, CreativeGroup>()
  const ordered = [...records].sort((a, b) => a.analysis.created_at.localeCompare(b.analysis.created_at))

  ordered.forEach(record => {
    const mediaId = record.analysis.media_asset_id
    const copyHash = record.analysis.input_sha256?.trim() || 'unknown-input'
    const key = mediaId != null
      ? `ad:${record.ad.id}:media:${mediaId}`
      : `ad:${record.ad.id}:copy:${copyHash}`
    const existing = groups.get(key)
    if (existing) {
      existing.record = record
      existing.runs += 1
    } else {
      groups.set(key, { key, record, runs: 1 })
    }
  })

  return [...groups.values()].sort((a, b) => b.record.analysis.created_at.localeCompare(a.record.analysis.created_at))
}

function useBrandFacts(brand: string, workspaceId: number | null, demoMode: boolean) {
  const storageKey = `adpulse:v1.4:demo-product-facts:${brand.toLowerCase()}`
  const [facts, setFacts] = useState<ProductFact[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    if (demoMode) {
      try {
        const parsed = JSON.parse(localStorage.getItem(storageKey) || 'null')
        const initial: ProductFact[] = Array.isArray(parsed) ? parsed : [
          { id: 'demo-fact-1', text: 'Seven-day guided speaking practice is included in the starter plan.', source: 'Illustrative Lingo Loop product brief', createdAt: new Date().toISOString(), factType: 'Offer' },
          { id: 'demo-fact-2', text: 'Learners can practise spoken English with an AI conversation tutor.', source: 'Illustrative Lingo Loop product brief', createdAt: new Date().toISOString(), factType: 'Capability' },
          { id: 'demo-fact-3', text: 'Practice sessions include pronunciation feedback.', source: 'Illustrative Lingo Loop product brief', createdAt: new Date().toISOString(), factType: 'Capability' },
        ]
        setFacts(initial)
        if (!parsed) localStorage.setItem(storageKey, JSON.stringify(initial))
      } catch {
        setFacts([])
      }
      setLoading(false)
      return () => { active = false }
    }
    if (workspaceId === null) {
      setFacts([])
      setLoading(false)
      return () => { active = false }
    }
    api.productFacts(workspaceId, brand).then(rows => {
      if (active) setFacts(rows.map((row: ProductFactRecord) => ({
        id: row.id, text: row.statement, source: row.source_reference,
        createdAt: row.created_at, factType: row.fact_type,
      })))
    }).catch(cause => {
      if (active) setError(cause instanceof Error ? cause.message : 'Could not load product facts')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [brand, workspaceId, demoMode, storageKey])

  async function addFact(text: string, source: string) {
    if (!text.trim() || !source.trim()) return
    const kind = factKind(text).toLowerCase().replace('proof point', 'proof') as ProductFactRecord['fact_type']
    if (!demoMode && workspaceId !== null) {
      const row = await api.createProductFact({
        workspace_id: workspaceId,
        brand_name: brand,
        title: text.trim().slice(0, 180),
        statement: text.trim(),
        fact_type: ['capability', 'proof', 'offer', 'constraint'].includes(kind) ? kind as ProductFactRecord['fact_type'] : 'other',
        source_reference: source.trim(),
      })
      setFacts(current => [...current, { id: row.id, text: row.statement, source: row.source_reference, createdAt: row.created_at, factType: row.fact_type }])
      return
    }
    const next = [...facts, { id: `${Date.now()}`, text: text.trim(), source: source.trim(), createdAt: new Date().toISOString(), factType: factKind(text) }]
    setFacts(next)
    try { localStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Demo browser storage is optional. */ }
  }

  async function removeFact(fact: ProductFact) {
    if (!demoMode && typeof fact.id === 'number') await api.deleteProductFact(fact.id)
    const next = facts.filter(item => item.id !== fact.id)
    setFacts(next)
    if (demoMode) {
      try { localStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Demo browser storage is optional. */ }
    }
  }

  return { facts, addFact, removeFact, loading, error }
}

function CreativeLibrary({ ads, records, onSelectAd }: { ads: Ad[]; records: AnalysisRecord[]; onSelectAd: (adId: number) => void }) {
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('all')
  const analysed = new Set(records.map(record => record.ad.id))
  const rows = ads.filter(ad => {
    const matchesQuery = `${ad.page_name || ''} ${ad.headline || ''} ${ad.ad_text || ''} ${ad.source_ad_id}`.toLowerCase().includes(query.toLowerCase())
    const matchesStatus = status === 'all' || (status === 'analysed' ? analysed.has(ad.id) : !analysed.has(ad.id))
    return matchesQuery && matchesStatus
  })
  return <div className="module-stack">
    <div className="module-note"><Layers3 size={16} /> Creative Library shows the most recently loaded records from the selected workspace (up to 200). Select a creative to inspect its saved X-Ray and source evidence.</div>
    <div className="library-toolbar"><input className="module-input" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search advertiser, headline, copy or ID" /><select className="module-input" value={status} onChange={event => setStatus(event.target.value)}><option value="all">All creatives</option><option value="analysed">Analysed</option><option value="pending">Awaiting analysis</option></select></div>
    <div className="module-metrics"><Metric label="ADS LOADED" value={String(ads.length)} note="Most recent API result Â· up to 200" /><Metric label="WITH SAVED ANALYSIS" value={String(analysed.size)} note="Any historical analysis" /><Metric label="AWAITING ANALYSIS" value={String(Math.max(ads.length - analysed.size, 0))} note="Not yet analysed" /></div>
    <div className="library-grid">{rows.map(ad => {
      const latest = [...records].filter(record => record.ad.id === ad.id).sort((a, b) => b.analysis.created_at.localeCompare(a.analysis.created_at))[0]
      return <button className="library-card" key={ad.id} onClick={() => onSelectAd(ad.id)}>
        <div className="library-card-top"><CategoryPill label={ad.source.replaceAll('_', ' ')} tone="blue"/><CategoryPill label={latest ? 'Analysed' : 'Not analysed'} tone={latest ? 'lime' : 'amber'}/></div>
        <b>{ad.page_name || 'Unnamed advertiser'}</b><strong>{ad.headline || ad.ad_text || `Creative ${ad.source_ad_id}`}</strong>
        <p>{ad.ad_text || 'No captured copy available.'}</p>
        <small>{ad.source_ad_id} Â· {ad.media_type || 'Media not specified'}</small>
        {latest && <small>Latest analysis #{latest.analysis.id} Â· {latest.analysis.analysis_basis.replaceAll('_', ' ')}</small>}
        <span className="library-card-action">Open in X-Ray â†’</span>
      </button>
    })}{!rows.length && <Empty text="No creatives match the current search and filter." />}</div>
  </div>
}

function CreativeCompare({ records }: { records: AnalysisRecord[] }) {
  const unique = useMemo(() => groupCreativeRecords(records), [records])
  const [selectedIds, setSelectedIds] = useState<number[]>([])
  useEffect(() => {
    if (!selectedIds.length && unique.length >= 2) setSelectedIds(unique.slice(0, 2).map(item => item.record.ad.id))
  }, [unique, selectedIds.length])
  const selected = selectedIds.map(id => unique.find(item => item.record.ad.id === id)?.record).filter((item): item is AnalysisRecord => Boolean(item)).slice(0, 4)
  function toggle(id: number) {
    setSelectedIds(current => current.includes(id) ? current.filter(item => item !== id) : current.length < 4 ? [...current, id] : current)
  }
  const fields: [string, (item: AnalysisRecord) => string][] = [
    ['Hook', item => item.analysis.result.hook || 'Not returned'],
    ['Hook type', item => item.analysis.result.hook_type || 'Not returned'],
    ['Primary message', item => item.analysis.result.primary_message || 'Not returned'],
    ['Value proposition', item => item.analysis.result.value_proposition || 'Not returned'],
    ['Audience hypothesis', item => item.analysis.result.target_audience || 'Not returned'],
    ['Emotional angle', item => item.analysis.result.emotional_angle || 'Not returned'],
    ['Offer', item => item.analysis.result.offer || 'Not returned'],
    ['CTA assessment', item => item.analysis.result.cta_assessment || 'Not returned'],
    ['Evidence items', item => String(item.analysis.result.evidence?.length || 0)],
    ['Analysis basis', item => item.analysis.analysis_basis.replaceAll('_', ' ')],
  ]
  return <div className="module-stack">
    <div className="module-note"><Layers3 size={16}/> Compare two to four saved creative analyses side by side. This compares model interpretations and source coverageâ€”not campaign performance or statistical winners.</div>
    <ModuleCard title="Choose creatives" eyebrow="2â€“4 ANALYSES RECOMMENDED" icon={<Target size={16}/> }>
      <div className="compare-picker">{unique.map(({ record }) => <label key={record.ad.id}><input type="checkbox" checked={selectedIds.includes(record.ad.id)} onChange={() => toggle(record.ad.id)} disabled={!selectedIds.includes(record.ad.id) && selectedIds.length >= 4}/><span><b>{record.ad.page_name || 'Unnamed advertiser'}</b><small>{record.ad.headline || record.ad.source_ad_id} Â· Analysis #{record.analysis.id}</small></span></label>)}</div>
      <p className="module-footnote">Selected {selected.length} of up to 4. Comparisons are meaningful only when creatives have sufficient source coverage and comparable contexts.</p>
    </ModuleCard>
    {selected.length >= 2 ? <div className="compare-table-wrap"><table className="compare-table"><thead><tr><th>Dimension</th>{selected.map(item => <th key={item.ad.id}>{item.ad.page_name}<small>{item.ad.source_ad_id}</small></th>)}</tr></thead><tbody>{fields.map(([label, getter]) => <tr key={label}><th>{label}</th>{selected.map(item => <td key={item.ad.id}>{getter(item)}</td>)}</tr>)}</tbody></table></div> : <Empty text="Select at least two creatives with saved analyses to compare their hooks, messages, offers and evidence." />}
    <p className="module-footnote">A difference in wording or rubric score is not evidence of higher conversion. Add actual results to the Experiment Ledger before evaluating outcomes.</p>
  </div>
}

function countLabels(values: Array<string | null | undefined>, missingLabel = 'Not captured'): [string, number][] {
  const counts = new Map<string, number>()
  values.forEach(value => {
    const clean = value?.trim()
    const label = clean ? clean.replaceAll('_', ' ') : missingLabel
    counts.set(label, (counts.get(label) || 0) + 1)
  })
  const sorted = [...counts.entries()].sort((a, b) => b[1] - a[1])
  if (sorted.length <= 6) return sorted
  const visible = sorted.slice(0, 5)
  const otherCount = sorted.slice(5).reduce((sum, [, count]) => sum + count, 0)
  return [...visible, ['Other captured labels', otherCount]]
}

function Overview({ ads, records }: { ads: Ad[]; records: AnalysisRecord[] }) {
  const latest = [...records].sort((a, b) => b.analysis.created_at.localeCompare(a.analysis.created_at))[0]
  const brands = new Set(ads.map(ad => ad.page_name?.trim()).filter((name): name is string => Boolean(name)))
  const latestRecords = latestByAd(records)
  const analysedIds = new Set(latestRecords.map(record => record.ad.id))
  const pending = Math.max(ads.length - analysedIds.size, 0)
  const basis = [
    { label: 'Video', value: latestRecords.filter(item => item.analysis.analysis_basis.startsWith('video')).length, tone: 'lime' as Tone },
    { label: 'Image', value: latestRecords.filter(item => item.analysis.analysis_basis.startsWith('image')).length, tone: 'blue' as Tone },
    { label: 'Copy only', value: latestRecords.filter(item => item.analysis.analysis_basis === 'copy_only').length, tone: 'violet' as Tone },
  ]
  const confidence = [
    { label: 'High confidence', value: latestRecords.filter(item => item.analysis.result.confidence === 'high').length, tone: 'lime' as Tone },
    { label: 'Medium confidence', value: latestRecords.filter(item => item.analysis.result.confidence === 'medium').length, tone: 'amber' as Tone },
    { label: 'Low confidence', value: latestRecords.filter(item => item.analysis.result.confidence === 'low').length, tone: 'red' as Tone },
  ]
  const sourceMix = countLabels(ads.map(ad => ad.source || 'unknown'), 'Source not captured')
  const formatMix = countLabels(ads.map(ad => ad.media_type || 'unknown'), 'Format not captured')
  const ctaMix = countLabels(ads.map(ad => ad.call_to_action), 'CTA not captured')
  const advertiserMix = countLabels(ads.map(ad => ad.page_name), 'Advertiser not captured')
  const captureDateCounts = new Map<string, number>()
  ads.forEach(ad => {
    const timestamp = Date.parse(ad.created_at)
    const date = Number.isFinite(timestamp) ? new Date(timestamp).toISOString().slice(0, 10) : 'Date unavailable'
    captureDateCounts.set(date, (captureDateCounts.get(date) || 0) + 1)
  })
  const captureDates = [...captureDateCounts.entries()]
    .filter(([date]) => date !== 'Date unavailable')
    .sort((a, b) => b[0].localeCompare(a[0]))
    .slice(0, 7)
    .sort((a, b) => a[0].localeCompare(b[0]))

  return <div className="module-stack">
    <div className="module-metrics">
      <Metric label="ADS LOADED" value={String(ads.length)} note="Most recent API result Â· up to 200" />
      <Metric label="X-RAY RUNS LOADED" value={String(records.length)} note="Saved analysis history for loaded ads" />
      <Metric label="ADVERTISERS REPRESENTED" value={String(brands.size)} note="In the loaded record set" />
    </div>
    <div className="module-grid two">
      <ModuleCard title="Library composition" eyebrow="SOURCE COVERAGE" icon={<ChartNoAxesColumnIncreasing size={16} />}>
        <div className="viz-summary-row"><span>Ads with a saved analysis</span><b>{analysedIds.size}/{ads.length}</b></div>
        <ProgressBar value={analysedIds.size} max={ads.length} />
        <div className="visual-legend"><CategoryPill label={`${analysedIds.size} analysed`} tone="lime" /><CategoryPill label={`${pending} awaiting analysis`} tone="amber" /></div>
        <div className="visual-chart-block"><b>Latest analysis input</b><StackedBar segments={basis} total={latestRecords.length} /><div className="visual-legend">{basis.map(item => <CategoryPill key={item.label} label={`${item.label} Â· ${item.value}`} tone={item.tone} />)}</div></div>
        <div className="visual-chart-block"><b>Evidence coverage confidence</b><StackedBar segments={confidence} total={latestRecords.length} /><div className="visual-legend">{confidence.map(item => <CategoryPill key={item.label} label={`${item.label.replace(' confidence', '')} Â· ${item.value}`} tone={item.tone} />)}</div></div>
        <p className="module-footnote">Counts use the latest saved analysis per ad. Confidence describes evidence coverage, not truth or performance.</p>
      </ModuleCard>
      <div className="module-stack nested-stack">
        <ModuleCard title="Latest analysis" eyebrow="MOST RECENT SAVED RESULT" icon={<Activity size={16} />}>
          {latest ? <div className="fingerprint">
            <div className="fingerprint-top"><b>{latest.ad.page_name || 'Unnamed advertiser'}</b><span>Analysis #{latest.analysis.id}</span></div>
            <p>{latest.analysis.result.summary}</p>
            <div className="fingerprint-tags"><CategoryPill label={latest.analysis.analysis_basis.replaceAll('_', ' ')} tone="blue" /><CategoryPill label={`${latest.analysis.result.confidence} confidence`} tone={latest.analysis.result.confidence === 'high' ? 'lime' : latest.analysis.result.confidence === 'medium' ? 'amber' : 'red'} /><CategoryPill label={latest.analysis.model_name} tone="muted" /></div>
          </div> : <Empty text="No saved analysis yet. Import an ad, attach its original creative and run X-Ray." />}
        </ModuleCard>
        <ModuleCard title="Interpretation boundaries" eyebrow="WHAT THIS WORKSPACE CAN SUPPORT" icon={<ShieldAlert size={16} />}>
          <div className="radar-explain">
            <div><b>Observed records</b><p>Counts describe ads saved in this workspace. They are not estimates of an advertiser's total activity or market share.</p></div>
            <div><b>Model interpretation</b><p>Hooks, audience and emotional-angle labels are hypotheses. Inspect their source evidence before using them as claims.</p></div>
            <div><b>Performance outcomes</b><p>Reach, spend, CTR, conversions and ROAS are unavailable unless a verified authorised performance source is connected.</p></div>
          </div>
        </ModuleCard>
      </div>
    </div>
    <div className="module-grid two">
      <ModuleCard title="Capture mix" eyebrow="SAVED SOURCE METADATA" icon={<Layers3 size={16} />}>
        <div className="visual-chart-block"><b>Collection source</b><BarList items={sourceMix} total={ads.length} /></div>
        <div className="visual-chart-block"><b>Creative format metadata</b><BarList items={formatMix} total={ads.length} /></div>
        <p className="module-footnote">Missing source or format metadata is counted as â€œnot capturedâ€; it is never treated as zero activity.</p>
      </ModuleCard>
      <ModuleCard title="Message metadata" eyebrow="CAPTURED LABELS, NOT OUTCOMES" icon={<Target size={16} />}>
        <div className="visual-chart-block"><b>Most common captured CTAs</b><BarList items={ctaMix} total={ads.length} /></div>
        <div className="visual-chart-block"><b>Advertisers represented</b><BarList items={advertiserMix} total={ads.length} /></div>
        <p className="module-footnote">These are counts in the current saved library, not spend share, impression share, reach, or competitive market share.</p>
      </ModuleCard>
    </div>
    <div className="module-grid two">
      <ModuleCard title="Capture cadence" eyebrow="DATABASE SAVE DATE Â· LAST 7 UTC DATES" icon={<Activity size={16} />}>
        <BarList items={captureDates} total={captureDates.reduce((sum, [, count]) => sum + count, 0)} />
        <p className="module-footnote">This chart groups the latest seven UTC dates when ADPULSE saved records. Records without a parseable save timestamp are excluded. It does not represent campaign start dates or ad delivery activity.</p>
      </ModuleCard>
      <ModuleCard title="Reading this dashboard" eyebrow="DECISION SAFEGUARDS" icon={<ShieldAlert size={16} />}>
        <div className="radar-explain">
          <div><b>Compare like with like</b><p>Keep image, video and copy-only analyses separate when reviewing dimension summaries.</p></div>
          <div><b>Check sample size</b><p>Repeated runs of one creative do not increase the number of distinct creatives in a pattern.</p></div>
          <div><b>Test before concluding</b><p>Use the Experiment Ledger to record observed results and context; ADPULSE does not infer causal lift.</p></div>
        </div>
      </ModuleCard>
    </div>
  </div>
}

function Genome({ records }: { records: AnalysisRecord[] }) {
  const scored = records.filter(item => item.analysis.result)
  const creatives = useMemo(() => groupCreativeRecords(scored), [scored])
  const withEvidence = creatives.filter(item => (item.record.analysis.result.evidence || []).length > 0).length
  const tallies = (values: string[]) => {
    const counts = new Map<string, number>()
    values.filter(Boolean).forEach(value => counts.set(value, (counts.get(value) || 0) + 1))
    return [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 5)
  }
  const latestResults = creatives.map(group => group.record.analysis.result)
  const hooks = tallies(latestResults.map(result => result.hook_type || ''))
  const emotions = tallies(latestResults.map(result => result.emotional_angle || ''))
  const audiences = tallies(latestResults.map(result => result.target_audience || ''))

  return <div className="module-stack">
    <div className="module-metrics">
      <Metric label="UNIQUE CREATIVE VERSIONS" value={String(creatives.length)} note="Grouped by uploaded media identity" />
      <Metric label="ANALYSIS RUNS" value={String(scored.length)} note="Repeat analyses remain history" />
      <Metric label="WITH SOURCE EVIDENCE" value={String(withEvidence)} note="Unique creative versions with at least one saved evidence item" />
    </div>
    <div className="module-grid two">
      <ModuleCard title="Creative fingerprints" eyebrow="DISTINCT SOURCE VERSIONS" icon={<Layers3 size={16} />}>
        {creatives.length ? creatives.slice(0, 12).map(({ record, runs, key }) => {
          const { ad, analysis } = record
          const format = analysis.analysis_basis.startsWith('video') ? 'Video' : analysis.analysis_basis.startsWith('image') ? 'Image' : 'Copy only'
          return <div className="fingerprint" key={key}>
            <div className="fingerprint-top"><b>{ad.page_name || 'Unnamed advertiser'}</b><span>#{analysis.id} Â· {format}</span></div>
            <p>{compact(analysis.result.hook, 'No hook returned')}</p>
            <div className="fingerprint-tags">
              <CategoryPill label={compact(analysis.result.hook_type, 'Hook type unavailable')} tone="violet" />
              <CategoryPill label={compact(analysis.result.emotional_angle, 'Emotion unavailable')} tone="blue" />
              <CategoryPill label={`${runs} ${runs === 1 ? 'run' : 'runs'}`} tone="lime" />
            </div>
            <small>{analysis.model_name} Â· {new Date(analysis.created_at).toLocaleString()}</small>
          </div>
        }) : <Empty text="No saved X-Ray analyses yet. Run Creative X-Ray to create the first fingerprint." />}
      </ModuleCard>
      <ModuleCard title="Pattern distribution" eyebrow="LATEST RESULT PER CREATIVE" icon={<Sparkles size={16} />}>
        {creatives.length < 2 && <div className="module-note"><ShieldAlert size={15} /> Only {creatives.length} distinct creative version{creatives.length === 1 ? '' : 's'} is represented. Re-running the same source does not increase the sample; add another creative before interpreting a repeated pattern.</div>}
        <PatternList title="Hook types" items={hooks} total={creatives.length} />
        <PatternList title="Emotional angles" items={emotions} total={creatives.length} />
        <PatternList title="Audience hypotheses" items={audiences} total={creatives.length} />
        <p className="module-footnote">Bars count distinct creatives, not repeated analysis runs. These are model interpretations, not audience research or performance correlations.</p>
      </ModuleCard>
    </div>
  </div>
}

function normalizeLanguage(value: string) {
  return value.toLocaleLowerCase().normalize('NFKC').replace(/[^a-z0-9\u0900-\u097f]+/g, ' ').trim().replace(/\s+/g, ' ')
}

const STOP_WORDS = new Set([
  'the', 'and', 'for', 'with', 'that', 'this', 'from', 'can', 'will', 'your', 'you',
  'are', 'our', 'their', 'into', 'has', 'have', 'had', 'was', 'were', 'its', 'of',
  'to', 'in', 'on', 'at', 'a', 'an', 'is', 'be', 'by', 'or', 'as', 'it', 'we',
  'kar', 'hai', 'hain', 'mein', 'me', 'ka', 'ki', 'ke', 'ko', 'se', 'aur',
])

function factKind(value: string) {
  if (/trial|price|offer|subscription|autopay|discount|billing|â‚¹/i.test(value)) return 'Offer'
  if (/proof|download|rating|review|testimonial|learner|customer|result/i.test(value)) return 'Proof point'
  return 'Capability'
}

function factCoverage(fact: ProductFact, corpus: string) {
  const normalizedFact = normalizeLanguage(fact.text)
  const normalizedCorpus = normalizeLanguage(corpus)
  const tokens = [...new Set(normalizedFact.split(' ').filter(token => token.length > 2 && !STOP_WORDS.has(token)))]
  const corpusTokens = new Set(normalizedCorpus.split(' '))
  const found = tokens.filter(token => corpusTokens.has(token))
  const ratio = tokens.length ? found.length / tokens.length : 0
  const exact = Boolean(normalizedFact && normalizedCorpus.includes(normalizedFact))
  const status = exact ? 'Exact wording' : ratio >= 0.6 && found.length >= 2
    ? 'Strong wording overlap'
    : ratio >= 0.3 && found.length >= 1
      ? 'Partial wording overlap'
      : 'Not detected'
  return { ...fact, status, found, total: tokens.length, ratio, kind: factKind(fact.text) }
}

function RadarWorkspace({ brand, records, workspaceId, demoMode }: { brand: string; records: AnalysisRecord[]; workspaceId: number | null; demoMode: boolean }) {
  const factStore = useBrandFacts(brand, workspaceId, demoMode)
  const { facts, addFact: saveFact, removeFact, loading: factsLoading, error: factsError } = factStore
  const [factText, setFactText] = useState('')
  const [source, setSource] = useState('')
  const distinctCreatives = useMemo(() => groupCreativeRecords(records), [records])
  const corpus = distinctCreatives.map(item => textOf(item.record.analysis)).join(' ')
  const matches = useMemo(() => facts.map(fact => factCoverage(fact, corpus)), [facts, corpus])
  const counts = [
    { label: 'Exact / strong', value: matches.filter(item => item.status === 'Exact wording' || item.status === 'Strong wording overlap').length, tone: 'lime' as Tone },
    { label: 'Partial', value: matches.filter(item => item.status === 'Partial wording overlap').length, tone: 'amber' as Tone },
    { label: 'Not detected', value: matches.filter(item => item.status === 'Not detected').length, tone: 'red' as Tone },
  ]

  async function addFact() {
    if (!factText.trim() || !source.trim()) return
    try {
      await saveFact(factText, source)
      setFactText('')
      setSource('')
    } catch (cause) {
      window.alert(cause instanceof Error ? cause.message : 'Could not save product fact')
    }
  }

  return <div className="module-stack">
    <div className="module-note"><ShieldAlert size={16} /> Radar compares only the distinct creatives imported into this workspace with product facts you add. It reports wording overlap, not semantic understanding, competitor coverage or market-wide opportunity.</div>
    <div className="module-metrics">
      <Metric label="DISTINCT CREATIVES" value={String(distinctCreatives.length)} note="Latest analysis per media version" />
      <Metric label="DOCUMENTED FACTS" value={String(facts.length)} note="User-provided, source-referenced" />
      <Metric label="STRONG WORDING OVERLAP" value={`${counts[0].value}/${facts.length}`} note="Exact or strong keyword overlap only" />
    </div>
    <div className="module-grid two">
      <ModuleCard title="Add a source-backed product fact" eyebrow="USER-PROVIDED PRODUCT TRUTH" icon={<Plus size={16} />}>
        <label className="module-label">Product capability, proof point or offer fact</label>
        <textarea className="module-textarea" rows={3} value={factText} onChange={e => setFactText(e.target.value)} placeholder="Example: Learners can practise spoken English with an AI tutor at any time." />
        <label className="module-label">Source reference (URL, document or internal reference)</label>
        <input className="module-input" value={source} onChange={e => setSource(e.target.value)} placeholder="Paste the source or describe where this fact is documented" />
        <div className="fact-preview"><CategoryPill label={factKind(factText)} tone="blue" /><CategoryPill label="USER-PROVIDED" tone="amber" /></div>
        <button className="module-action" onClick={() => void addFact()} disabled={!factText.trim() || !source.trim() || factsLoading}><Plus size={14} /> Add product fact</button>
        <p className="module-footnote">{demoMode ? 'Demo facts are stored locally in this browser and are illustrative.' : 'Facts are saved to this organisation workspace and remain USER_PROVIDED until independently reviewed.'}</p>{factsError && <p className="module-footnote footnote-amber">{factsError}</p>}
      </ModuleCard>
      <ModuleCard title="Messaging coverage" eyebrow="WORDING OVERLAP Â· NOT SEMANTIC MATCH" icon={<Radar size={16} />}>
        <div className="coverage-visual-head"><b>{facts.length ? `${counts[0].value}/${facts.length}` : '0/0'}</b><span>facts with exact or strong wording overlap</span></div>
        <StackedBar segments={counts} total={facts.length} />
        <div className="visual-legend">{counts.map(item => <CategoryPill key={item.label} label={`${item.label} Â· ${item.value}`} tone={item.tone} />)}</div>
        {matches.length ? matches.map(fact => <div className="fact-row" key={fact.id}>
          <div>
            <div className="fact-title-line"><b>{fact.text}</b><CategoryPill label={fact.kind} tone={fact.kind === 'Offer' ? 'amber' : fact.kind === 'Proof point' ? 'violet' : 'blue'} /></div>
            <small>{fact.source}</small>
            <div className="fact-overlap-line"><span>{fact.found.length}/{fact.total} key terms matched</span><b>{Math.round(fact.ratio * 100)}%</b></div>
            <ProgressBar value={fact.ratio * 100} tone={fact.status === 'Not detected' ? 'amber' : fact.status === 'Partial wording overlap' ? 'blue' : 'lime'} />
            {!!fact.found.length && <div className="matched-tokens">{fact.found.map(token => <span key={token}>{token}</span>)}</div>}
          </div>
          <span className={`status-tag ${fact.status === 'Not detected' ? 'status-gap' : 'status-found'}`}>{fact.status}</span>
          <button className="text-button" onClick={() => void removeFact(fact).catch(cause => window.alert(cause instanceof Error ? cause.message : 'Could not remove fact'))}>Remove fact</button>
        </div>) : <Empty text="Add documented product facts to compare their wording against the imported creatives." />}
      </ModuleCard>
    </div>
    <ModuleCard title="Interpret the radar" eyebrow="WHAT THE VISUALS MEAN" icon={<ShieldAlert size={16} />}>
      <div className="radar-explain"><div><b>Can identify</b><p>Exact phrases and partial keyword overlap between your documented facts and imported analysis text. A wording gap is a prompt for review, not proof of a strategic opportunity.</p></div><div><b>Cannot establish</b><p>Semantic equivalence, competitor coverage, consumer demand, market whitespace, product truth or likely campaign performance.</p></div></div>
    </ModuleCard>
  </div>
}

type ExperimentBrief = {
  title: string
  category: string
  status: 'evidence-linked' | 'hypothesis' | 'source-gap'
  change: string
  hypothesis: string
  metric: string
  guardrail: string
  evidence: Evidence[]
  evidenceNote: string
}

type Topic = 'offer' | 'proof' | 'cta' | 'visual' | 'message'

function priorityTopic(priority: string): Topic {
  if (/cta|call to action|platform button|placement button|meta button/i.test(priority)) return 'cta'
  if (/screen|visual|scene|demo|demonstration|video|app footage|interface|interaction/i.test(priority)) return 'visual'
  if (/price|trial|autopay|renew|billing|subscription|cancel|commitment|offer/i.test(priority)) return 'offer'
  if (/trust|proof|download|learner|testimonial|review|rating|social proof/i.test(priority)) return 'proof'
  return 'message'
}

function modalitySet(item: Evidence) {
  return new Set([item.source, ...(item.source_refs || [])].flatMap(value => value.toLowerCase().split(/[+,]/)).map(value => value.trim()).filter(Boolean))
}

function normalizeEvidence(value: string) {
  return value.toLocaleLowerCase().normalize('NFKC').replace(/[^a-z0-9\u0900-\u097fâ‚¹]+/g, ' ').trim().replace(/\s+/g, ' ')
}

function dedupeEvidence(items: Evidence[]): Evidence[] {
  const unique: Evidence[] = []
  for (const item of items) {
    const identity = normalizeEvidence(item.quote || item.claim)
    const modalities = modalitySet(item)
    const duplicate = unique.some(prior => {
      const priorIdentity = normalizeEvidence(prior.quote || prior.claim)
      const sharedModality = [...modalities].some(value => modalitySet(prior).has(value))
      if (!identity || identity !== priorIdentity || !sharedModality) return false
      if (item.start_seconds == null || item.end_seconds == null
        || prior.start_seconds == null || prior.end_seconds == null) return true
      return Math.max(item.start_seconds, prior.start_seconds) <= Math.min(item.end_seconds, prior.end_seconds)
    })
    if (!duplicate) unique.push(item)
  }
  return unique
}

function matchingEvidence(analysis: Analysis, topic: Topic): Evidence[] {
  // The Evidence Inspector's top-level list is the canonical source list. Do
  // not pull loose dimension-level paraphrases that can misattach evidence.
  const items = dedupeEvidence(analysis.result.evidence || [])
  return items.filter(item => {
    const modalities = modalitySet(item)
    const words = `${item.claim} ${item.quote || ''}`
    if (topic === 'offer') return /trial|price|â‚¹|autopay|cancel|renew|billing|subscription|offer/i.test(words)
    if (topic === 'proof') return /download|learner|purchased|practice daily|people|review|rating|testimonial/i.test(words)
    if (topic === 'cta') return (modalities.has('ad_copy') || modalities.has('copy')) && /cta|button|call to action|install|start|click/i.test(words)
    if (topic === 'visual') return (modalities.has('visual') || modalities.has('video') || modalities.has('image')) && /screen|interface|avatar|play store|in app|app ui|interaction|demonstration/i.test(words)
    return /hook|message|value proposition|benefit|problem|pain point|audience/i.test(words)
  }).slice(0, 3)
}

function evidenceNote(topic: Topic, evidence: Evidence[]) {
  if (evidence.length) return 'Source-linked context for this topic. It supports what was observed, not the expected impact of the proposed test.'
  if (topic === 'cta') return 'Source gap: Meta placement CTA metadata was not captured. Spoken audio CTA is not evidence of the platform button label; verify the placement before testing.'
  if (topic === 'visual') return 'Hypothesis only: no direct source-linked in-app interaction evidence was captured. Review the original media before concluding what is or is not shown.'
  return 'No directly matched source item was returned for this topic. Treat this as an analyst hypothesis, not a source-proven finding.'
}

function buildExperiments(analysis: Analysis | null): ExperimentBrief[] {
  if (!analysis) return []
  const conversion = analysis.result.conversion_intelligence
  const offer = conversion?.offer_intelligence
  const terms = offer?.unresolved_terms || []
  const priorities = conversion?.improvement_priorities || []
  const ideas: ExperimentBrief[] = []

  if (terms.some(term => /renewal|recurring|trial duration|billing frequency|autopay/i.test(term))) {
    const evidence = matchingEvidence(analysis, 'offer')
    ideas.push({
      title: 'Make the full trial commitment explicit',
      category: 'Offer clarity',
      status: evidence.length ? 'evidence-linked' : 'hypothesis',
      change: 'Test an offer panel that states trial duration, renewal amount, billing frequency and the cancellation process alongside the entry price.',
      hypothesis: 'Clearer commitment details may reduce price uncertainty before trial start.',
      metric: 'Trial-start rate and checkout completion',
      guardrail: 'Post-trial cancellation, refund and support-contact rates',
      evidence,
      evidenceNote: evidenceNote('offer', evidence),
    })
  }

  priorities.slice(0, 3).forEach(priority => {
    const topic = priorityTopic(priority)
    // The structured offer brief already covers trial length, renewal price,
    // billing cadence and cancellation; do not create a near-duplicate test.
    if (topic === 'offer' && ideas.some(item => item.category === 'Offer clarity')) return
    const evidence = matchingEvidence(analysis, topic)
    const status = evidence.length ? 'evidence-linked' : topic === 'cta' ? 'source-gap' : 'hypothesis'
    ideas.push({
      title: `Creative test ${ideas.length + 1}: ${priority.length > 70 ? `${priority.slice(0, 67)}â€¦` : priority}`,
      category: topic === 'cta' ? 'CTA clarity' : topic === 'visual' ? 'Visual demonstration' : topic === 'proof' ? 'Trust & proof' : topic === 'offer' ? 'Offer clarity' : 'Core message',
      status,
      change: priority,
      hypothesis: 'A focused creative variant may improve message comprehension or remove the identified friction; this must be measured in a controlled test.',
      metric: 'Qualified click-through rate or downstream conversion rate, chosen before launch',
      guardrail: 'Spend, audience mix and downstream quality must remain comparable.',
      evidence,
      evidenceNote: evidenceNote(topic, evidence),
    })
  })

  const seen = new Set<string>()
  return ideas.filter(item => {
    const key = normalizeEvidence(`${item.category} ${item.change}`)
    if (seen.has(key)) return false
    seen.add(key)
    return true
  }).slice(0, 4)
}

function Forge({ analysis, workspaceId, selectedAd, demoMode }: { analysis: Analysis | null; workspaceId: number | null; selectedAd: Ad | null; demoMode: boolean }) {
  const experiments = useMemo(() => buildExperiments(analysis), [analysis])
  const [saved, setSaved] = useState<WorkflowExperiment[]>([])
  const [learnings, setLearnings] = useState<Array<{ id: number; statement: string; confidence: string }>>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [busyKey, setBusyKey] = useState('')
  const [resultDrafts, setResultDrafts] = useState<Record<number, string>>({})
  const [learningDraft, setLearningDraft] = useState('')

  const [opportunities, setOpportunities] = useState<OpportunityRecord[]>([])
  const [opportunityDraft, setOpportunityDraft] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    if (demoMode) {
      try {
        const stored = JSON.parse(localStorage.getItem('adpulse:demo:experiments') || '[]')
        if (active) setSaved(Array.isArray(stored) ? stored : [])
        const storedLearnings = JSON.parse(localStorage.getItem('adpulse:demo:learnings') || '[]')
        if (active) setLearnings(Array.isArray(storedLearnings) ? storedLearnings : [])
      } catch { if (active) { setSaved([]); setLearnings([]) } }
      return () => { active = false }
    }
    if (workspaceId === null) { setSaved([]); setLearnings([]); return () => { active = false } }
    setLoading(true)
    Promise.all([api.experiments(workspaceId), api.learnings(workspaceId), api.opportunities(workspaceId)]).then(([rows, notes, opportunityRows]) => {
      if (active) { setSaved(rows); setLearnings(notes); setOpportunities(opportunityRows) }
    }).catch(cause => {
      if (active) setError(cause instanceof Error ? cause.message : 'Could not load experiment records')
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [workspaceId, demoMode])

  async function savePlan(item: ExperimentBrief, index: number) {
    if (workspaceId === null) { setError('Select a workspace before saving an experiment.'); return }
    setBusyKey(`save-${index}`); setError('')
    try {
      if (demoMode) {
        const fake: WorkflowExperiment = {
          id: -(Date.now() + index), workspace_id: workspaceId, ad_id: selectedAd?.id ?? null,
          analysis_id: analysis?.id ?? null, opportunity_id: null, title: item.title,
          category: item.category, hypothesis: item.hypothesis, change_description: item.change,
          primary_metric: item.metric, guardrail_metric: item.guardrail, status: 'planned',
          owner_user_id: 0, starts_on: null, ends_on: null, created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(), variants: [], results: [],
        }
        const next = [...saved, fake]; setSaved(next)
        try { localStorage.setItem('adpulse:demo:experiments', JSON.stringify(next)) } catch { /* demo storage optional */ }
      } else {
        const created = await api.createExperiment({
          workspace_id: workspaceId,
          ...(selectedAd ? { ad_id: selectedAd.id } : {}),
          ...(analysis ? { analysis_id: analysis.id } : {}),
          ...(opportunityDraft ? { opportunity_id: Number(opportunityDraft) } : {}),
          title: item.title, category: item.category,
          hypothesis: item.hypothesis, change_description: item.change,
          primary_metric: item.metric, guardrail_metric: item.guardrail,
        })
        setSaved(current => [created, ...current])
        setOpportunityDraft('')
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save experiment') }
    finally { setBusyKey('') }
  }

  async function changeStatus(item: WorkflowExperiment, status: WorkflowExperiment['status']) {
    setBusyKey(`status-${item.id}`)
    try {
      if (demoMode) {
        const next = saved.map(row => row.id === item.id ? { ...row, status, updated_at: new Date().toISOString() } : row)
        setSaved(next); localStorage.setItem('adpulse:demo:experiments', JSON.stringify(next))
      } else {
        await api.updateExperiment(item.id, { status })
        setSaved(current => current.map(row => row.id === item.id ? { ...row, status } : row))
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not update experiment') }
    finally { setBusyKey('') }
  }

  async function createVariants(item: WorkflowExperiment) {
    if (item.variants.length) return
    setBusyKey(`variants-${item.id}`)
    try {
      if (demoMode) {
        const next = saved.map(row => row.id === item.id ? { ...row, variants: [
          { id: item.id * -1, experiment_id: item.id, name: 'Control', description: 'Existing creative', is_control: true, created_at: new Date().toISOString() },
          { id: item.id * -1 - 1, experiment_id: item.id, name: 'Variant A', description: 'Proposed creative change', is_control: false, created_at: new Date().toISOString() },
        ] } : row)
        setSaved(next); localStorage.setItem('adpulse:demo:experiments', JSON.stringify(next))
      } else {
        await api.createVariant(item.id, { name: 'Control', description: 'Existing creative', is_control: true })
        await api.createVariant(item.id, { name: 'Variant A', description: item.change_description, is_control: false })
        const rows = workspaceId !== null ? await api.experiments(workspaceId) : []
        setSaved(rows)
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not create variants') }
    finally { setBusyKey('') }
  }

  async function recordResult(item: WorkflowExperiment) {
    const raw = resultDrafts[item.id]?.trim()
    const value = Number(raw)
    if (!raw || !Number.isFinite(value)) { setError('Enter a finite numeric result before saving.'); return }
    setBusyKey(`result-${item.id}`); setError('')
    try {
      if (demoMode) {
        const next = saved.map(row => row.id === item.id ? { ...row, results: [...row.results, {
          id: -(Date.now()), experiment_id: row.id, variant_id: row.variants[1]?.id ?? null,
          metric_name: row.primary_metric, metric_value: value, unit: 'user-entered', sample_size: null,
          period_start: null, period_end: null, source: 'manual', source_reference: null,
          note: 'Demo-only entered value. Not a real campaign result.', illustrative: true, created_at: new Date().toISOString(),
        }] } : row)
        setSaved(next); localStorage.setItem('adpulse:demo:experiments', JSON.stringify(next))
      } else {
        await api.createExperimentResult(item.id, {
          ...(item.variants[1] ? { variant_id: item.variants[1].id } : {}),
          metric_name: item.primary_metric, metric_value: value, unit: 'user-entered', source: 'manual',
          note: 'Entered by workspace user; interpret with the recorded test design and sample context.',
        })
        const rows = workspaceId !== null ? await api.experiments(workspaceId) : []
        setSaved(rows)
      }
      setResultDrafts(current => ({ ...current, [item.id]: '' }))
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save result') }
    finally { setBusyKey('') }
  }

  async function importCsv(item: WorkflowExperiment, file: File) {
    if (demoMode) { setError('CSV import is available in an authenticated live workspace. Demo results remain illustrative and browser-local.'); return }
    setBusyKey(`csv-${item.id}`); setError(''); setNotice('')
    try {
      const response = await api.importExperimentResults(item.id, file)
      const rows = workspaceId !== null ? await api.experiments(workspaceId) : []
      setSaved(rows)
      setNotice(`${response.imported} result row(s) imported. ${response.notice}`)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not import results CSV') }
    finally { setBusyKey('') }
  }

  async function saveLearning(item: WorkflowExperiment) {
    if (!learningDraft.trim() || workspaceId === null) return
    setBusyKey(`learning-${item.id}`)
    try {
      if (demoMode) {
        const next = [...learnings, { id: -Date.now(), statement: learningDraft.trim(), confidence: 'low' }]
        setLearnings(next); localStorage.setItem('adpulse:demo:learnings', JSON.stringify(next))
      } else {
        const created = await api.createLearning({ workspace_id: workspaceId, experiment_id: item.id,
          statement: learningDraft.trim(), scope: 'workspace', confidence: 'low',
          source_reference: `Experiment #${item.id}` })
        setLearnings(current => [created, ...current])
      }
      setLearningDraft('')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save learning') }
    finally { setBusyKey('') }
  }

  const linked = experiments.filter(item => item.status === 'evidence-linked').length
  const gaps = experiments.filter(item => item.status === 'source-gap').length
  const hypotheses = experiments.filter(item => item.status === 'hypothesis').length
  return <div className="module-stack">
    <div className="module-note"><FlaskConical size={16} /> Plans are hypotheses, not outcome predictions. Saved experiments belong to the selected workspace. Results are observations entered by a user, not automatic winning-variant claims. {demoMode ? 'Demo changes stay in this browser and are labelled illustrative.' : ''}</div>
    {error && <div className="module-note footnote-amber">{error}</div>}
    {notice && <div className="module-note">{notice}</div>}
    {!demoMode && opportunities.length > 0 && <label className="module-label">Link new experiments to a reviewed opportunity<select className="module-input" value={opportunityDraft} onChange={event => setOpportunityDraft(event.target.value)}><option value="">Create without an opportunity link</option>{opportunities.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select></label>}
    {analysis && <div className="module-metrics"><Metric label="SOURCE ANALYSIS" value={`#${analysis.id}`} note={analysis.analysis_basis.replaceAll('_', ' ')} /><Metric label="SOURCE DIMENSIONS" value={String(Object.keys(analysis.result.conversion_intelligence || {}).length)} note="Returned review dimensions; not a performance score" /><Metric label="PROPOSED TESTS" value={String(experiments.length)} note="Drafted from the saved analysis" /></div>}
    {experiments.length > 0 && <ModuleCard title="Draft experiment opportunities" eyebrow="SOURCE STATUS AT A GLANCE" icon={<Target size={16} />}>
      <div className="forge-status-grid"><div><b>{linked}</b><span>Evidence-linked</span><i className="status-dot-lime" /></div><div><b>{hypotheses}</b><span>Hypotheses</span><i className="status-dot-violet" /></div><div><b>{gaps}</b><span>Source gaps</span><i className="status-dot-amber" /></div></div>
      <StackedBar segments={[{ label: 'Evidence-linked', value: linked, tone: 'lime' }, { label: 'Hypothesis', value: hypotheses, tone: 'violet' }, { label: 'Source gap', value: gaps, tone: 'amber' }]} total={experiments.length} />
      <div className="experiment-flow"><span>Observed context</span><i /> <span>Hypothesis</span><i /> <span>Controlled test</span><i /> <span>Measure</span></div>
    </ModuleCard>}
    {experiments.length ? <div className={`module-grid ${experiments.length === 1 ? 'single' : 'two'}`}>{experiments.map((item, index) => <ModuleCard key={`${index}-${item.title}`} title={item.title} eyebrow={`DRAFT BRIEF / 0${index + 1}`} icon={<FlaskConical size={16} />}>
      <div className="experiment-tags"><CategoryPill label={item.category} tone="blue" /><CategoryPill label={item.status === 'evidence-linked' ? 'Evidence-linked' : item.status === 'source-gap' ? 'Metadata gap' : 'Hypothesis'} tone={item.status === 'evidence-linked' ? 'lime' : item.status === 'source-gap' ? 'amber' : 'violet'} /></div>
      <div className="experiment-field"><b>CHANGE TO TEST</b><p>{item.change}</p></div><div className="experiment-field"><b>HYPOTHESIS</b><p>{item.hypothesis}</p></div>
      <div className="experiment-two-col"><div className="experiment-field"><b>PRIMARY METRIC</b><p>{item.metric}</p></div><div className="experiment-field"><b>GUARDRAIL</b><p>{item.guardrail}</p></div></div>
      {item.evidence.length > 0 && <div className="experiment-evidence"><b>SUPPORTING SOURCE MATERIAL Â· {item.evidence.length}</b>{item.evidence.map((e, i) => <blockquote key={`${e.source}-${e.quote}-${i}`}>{e.quote || e.claim}<small>{e.verification} Â· {e.confidence || 'low'} confidence</small></blockquote>)}</div>}
      <p className={`module-footnote ${item.status === 'source-gap' ? 'footnote-amber' : ''}`}>{item.evidenceNote}</p>
      <button className="module-action" disabled={busyKey === `save-${index}`} onClick={() => void savePlan(item, index)}><Plus size={14}/>{busyKey === `save-${index}` ? 'Savingâ€¦' : 'Save experiment plan'}</button>
    </ModuleCard>)}</div> : <Empty text="Run Creative X-Ray to derive draft experiments from the selected creative. The app will not invent campaign outcomes." />}
    <ModuleCard title="Saved experiment ledger" eyebrow="PERSISTED WORKSPACE RECORDS" icon={<Layers3 size={16} />}>
      {loading ? <Empty text="Loading experimentsâ€¦" /> : saved.length ? saved.map(item => <div className="fingerprint" key={item.id}>
        <div className="fingerprint-top"><b>{item.title}</b><CategoryPill label={item.status} tone={item.status === 'completed' ? 'lime' : item.status === 'running' ? 'blue' : 'amber'} /></div>
        <p>{item.hypothesis}</p><small>Primary: {item.primary_metric} Â· Guardrail: {item.guardrail_metric}</small>
        <div className="experiment-tags"><button className="text-button" onClick={() => void changeStatus(item, 'running')}>Mark running</button><button className="text-button" onClick={() => void changeStatus(item, 'completed')}>Mark completed</button><button className="text-button" onClick={() => void createVariants(item)} disabled={Boolean(item.variants.length) || busyKey === `variants-${item.id}`}>Add Control / Variant A</button></div>
        {item.variants.length > 0 && <div className="module-footnote">{item.variants.map(variant => `${variant.name}${variant.is_control ? ' (control)' : ''}`).join(' Â· ')}</div>}
        <div className="result-entry"><input className="module-input" type="number" step="any" value={resultDrafts[item.id] || ''} onChange={event => setResultDrafts(current => ({ ...current, [item.id]: event.target.value }))} placeholder={`Enter ${item.primary_metric} observation`} /><button className="module-action" onClick={() => void recordResult(item)} disabled={!resultDrafts[item.id]?.trim() || busyKey === `result-${item.id}`}>Record result</button></div>
        {item.results.map(result => <div className="module-footnote" key={result.id}>{result.metric_name}: {result.metric_value} {result.unit} Â· {result.source}{result.illustrative ? ' Â· illustrative demo data' : ''}</div>)}
        {!demoMode && <label className="module-label">Import results CSV<input className="module-input" type="file" accept=".csv,text/csv" disabled={busyKey === `csv-${item.id}`} onChange={event => { const file = event.currentTarget.files?.[0]; if (file) void importCsv(item, file); event.currentTarget.value = '' }} /><small>Upload a CSV with a variant, metric name, numeric value and optional unit/sample/date/source fields. Imported values are observations, not automatic winners.</small></label>}
        <label className="module-label">Learning from this experiment</label><textarea className="module-textarea" rows={2} value={learningDraft} onChange={event => setLearningDraft(event.target.value)} placeholder="What did the team learn? Include context and limitations." /><button className="module-action" onClick={() => void saveLearning(item)} disabled={!learningDraft.trim() || busyKey === `learning-${item.id}`}>Save learning</button>
      </div>) : <Empty text="No experiments saved yet. Save a draft above to start a persistent test ledger." />}
    </ModuleCard>
    <ModuleCard title="Learning library" eyebrow="REUSABLE WORKSPACE NOTES" icon={<BrainCircuit size={16}/>}>{learnings.length ? learnings.map(item => <div className="fingerprint" key={item.id}><p>{item.statement}</p><small>Confidence: {item.confidence} Â· Review the original experiment and source before reusing this insight.</small></div>) : <Empty text="No learnings recorded yet. Add a learning from a saved experiment after recording what happened." />}</ModuleCard>
  </div>
}

function sourceCategory(item: Evidence) {
  const sources = modalitySet(item)
  if (sources.has('audio') || sources.has('transcript')) return { label: 'Audio transcript', tone: 'blue' as Tone, icon: <AudioLines size={11} /> }
  if (sources.has('visual') || sources.has('image') || sources.has('video')) return { label: 'Visual observation', tone: 'lime' as Tone, icon: <Eye size={11} /> }
  if (sources.has('ad_copy') || sources.has('copy')) return { label: 'Captured ad copy', tone: 'violet' as Tone, icon: <Layers3 size={11} /> }
  return { label: 'Other / hypothesis', tone: 'amber' as Tone, icon: <CircleAlert size={11} /> }
}

function Challenge({ analysis, workspaceId, demoMode }: { analysis: Analysis | null; workspaceId: number | null; demoMode: boolean }) {
  const evidence = useMemo(() => dedupeEvidence(analysis?.result.evidence || []), [analysis?.id, analysis?.result.evidence])
  const [reviews, setReviews] = useState<Record<number, EvidenceReviewRecord['decision']>>({})
  const [editedClaims, setEditedClaims] = useState<Record<number, string>>({})
  const [opportunities, setOpportunities] = useState<Array<{ id: number; title: string; rationale: string }>>([])
  const [busyKey, setBusyKey] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    setReviews({}); setOpportunities([]); setMessage(''); setError('')
    if (!analysis) return () => { active = false }
    if (demoMode) {
      try {
        const reviewData = JSON.parse(localStorage.getItem(`adpulse:demo:reviews:${analysis.id}`) || '{}')
        const opportunityData = JSON.parse(localStorage.getItem(`adpulse:demo:opportunities:${analysis.id}`) || '[]')
        if (active) { setReviews(reviewData); setOpportunities(opportunityData) }
      } catch { /* Demo state can be reset if local storage is unavailable. */ }
      return () => { active = false }
    }
    Promise.all([api.evidenceReviews(analysis.id), workspaceId === null ? Promise.resolve([]) : api.opportunities(workspaceId)]).then(([reviewRows, opportunityRows]) => {
      if (!active) return
      const mapped: Record<number, EvidenceReviewRecord['decision']> = {}
      const claims: Record<number, string> = {}
      reviewRows.forEach(row => {
        mapped[row.evidence_index] = row.decision
        if (row.edited_claim) claims[row.evidence_index] = row.edited_claim
      })
      setReviews(mapped)
      setEditedClaims(claims)
      setOpportunities(opportunityRows.filter(row => row.analysis_id === analysis.id))
    }).catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Could not load review records') })
    return () => { active = false }
  }, [analysis?.id, workspaceId, demoMode])

  async function decide(item: Evidence, displayIndex: number, decision: EvidenceReviewRecord['decision']) {
    if (!analysis) return
    const sourceIndex = (analysis.result.evidence || []).indexOf(item)
    if (sourceIndex < 0) { setError('Could not map this displayed finding to its saved evidence reference.'); return }
    if (decision === 'edited' && !editedClaims[sourceIndex]?.trim()) { setError('Enter the corrected claim before saving an edited review.'); return }
    setBusyKey(`review-${displayIndex}`); setError(''); setMessage('')
    try {
      if (demoMode) {
        const next = { ...reviews, [sourceIndex]: decision }
        setReviews(next)
        localStorage.setItem(`adpulse:demo:reviews:${analysis.id}`, JSON.stringify(next))
        setMessage('Demo review saved in this browser. It is not part of a live client workspace.')
      } else {
        await api.createEvidenceReview({
          analysis_id: analysis.id, evidence_index: sourceIndex, decision,
          ...(decision === 'edited' ? { edited_claim: editedClaims[sourceIndex].trim() } : {}),
          note: 'Human review decision. A source match does not establish external truth.',
        })
        setReviews(current => ({ ...current, [sourceIndex]: decision }))
        setMessage('Review decision saved to this workspace.')
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not save review') }
    finally { setBusyKey('') }
  }

  async function createOpportunity(item: Evidence, displayIndex: number) {
    if (!analysis) return
    const sourceIndex = (analysis.result.evidence || []).indexOf(item)
    if (sourceIndex < 0) return
    if (!reviews[sourceIndex] || reviews[sourceIndex] === 'rejected') { setError('Accept or edit this evidence before creating an opportunity.'); return }
    const title = `Review opportunity ${displayIndex + 1}: ${(item.claim || 'Evidence finding').slice(0, 110)}`
    const rationale = 'Created from a specific saved evidence item. This is a hypothesis for human review, not a validated market opportunity.'
    setBusyKey(`opportunity-${displayIndex}`); setError(''); setMessage('')
    try {
      if (demoMode) {
        const next = [...opportunities, { id: -Date.now(), title, rationale }]
        setOpportunities(next)
        localStorage.setItem(`adpulse:demo:opportunities:${analysis.id}`, JSON.stringify(next))
        setMessage('Illustrative demo opportunity saved in this browser.')
      } else {
        const created = await api.createOpportunity({ analysis_id: analysis.id, evidence_index: sourceIndex, title, rationale })
        setOpportunities(current => [created, ...current])
        setMessage('Evidence-linked opportunity saved to this workspace.')
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Could not create opportunity') }
    finally { setBusyKey('') }
  }

  const reviewed = evidence.filter(item => reviews[(analysis?.result.evidence || []).indexOf(item)]).length
  const modalityCounts = {
    audio: evidence.filter(item => modalitySet(item).has('audio') || modalitySet(item).has('transcript')).length,
    visual: evidence.filter(item => modalitySet(item).has('visual') || modalitySet(item).has('video') || modalitySet(item).has('image')).length,
    other: evidence.filter(item => !['audio', 'transcript', 'visual', 'video', 'image'].some(source => modalitySet(item).has(source))).length,
  }

  return <div className="module-stack">
    <div className="module-note"><BrainCircuit size={16} /> Human review: accept, edit or reject each evidence interpretation. A matching quote is not proof of the underlying claim. {demoMode ? 'Demo actions are local and illustrative.' : 'Decisions are persisted against the analysis and organisation.'}</div>
    {error && <div className="module-note footnote-amber">{error}</div>}
    {message && <div className="module-note">{message}</div>}
    {!evidence.length ? <Empty text="No evidence items are available. Run Creative X-Ray first." /> : <>
      <div className="module-metrics"><Metric label="EVIDENCE ITEMS" value={String(evidence.length)} note="From the saved analysis" /><Metric label="HUMAN REVIEWED" value={`${reviewed}/${evidence.length}`} note="Accept, edit or reject decisions" /><Metric label="OPPORTUNITIES" value={String(opportunities.length)} note="Linked to reviewed evidence" /></div>
      <ModuleCard title="Review queue" eyebrow="HUMAN DECISION Â· SOURCE PROVENANCE" icon={<BadgeCheck size={16} />}>
        <div className="quiz-progress-head"><span>{reviewed} of {evidence.length} evidence items reviewed</span><b>{Math.round(reviewed / evidence.length * 100)}%</b></div>
        <ProgressBar value={reviewed} max={evidence.length} />
        <div className="visual-legend"><CategoryPill label={`Audio Â· ${modalityCounts.audio}`} tone="blue" /><CategoryPill label={`Visual Â· ${modalityCounts.visual}`} tone="lime" /><CategoryPill label={`Other Â· ${modalityCounts.other}`} tone="amber" /></div>
      </ModuleCard>
      <div className="module-grid two">{evidence.map((item, index) => {
        const category = sourceCategory(item)
        const sourceIndex = (analysis?.result.evidence || []).indexOf(item)
        const decision = reviews[sourceIndex]
        return <ModuleCard key={`${analysis?.id}-${sourceIndex}`} title={`Finding ${index + 1}`} eyebrow={`EVIDENCE / ${index + 1}`} icon={<Eye size={16} />}>
          <p className="challenge-claim">â€œ{item.quote || item.claim}â€</p>
          <div className="challenge-categories"><CategoryPill label={category.label} tone={category.tone} icon={category.icon} /><CategoryPill label={(item.classification || 'MODEL_HYPOTHESIS').replaceAll('_', ' ')} tone="muted" /></div>
          <p className="module-footnote">{item.verification.replaceAll('_', ' ')} Â· {item.confidence || 'low'} confidence. {item.limitations?.join(' ')}</p>
          {decision && <div className="experiment-tags"><CategoryPill label={`Human review: ${decision}`} tone={decision === 'accepted' ? 'lime' : decision === 'rejected' ? 'red' : 'amber'} /></div>}
          {decision === 'edited' && <p className="experiment-field"><b>REVISED CLAIM</b><br/>{editedClaims[sourceIndex] || 'Revision saved in the review record.'}</p>}
          <label className="module-label">Corrected claim (required only when choosing Edit)</label>
          <textarea className="module-textarea" rows={2} value={editedClaims[sourceIndex] || ''} onChange={event => setEditedClaims(current => ({ ...current, [sourceIndex]: event.target.value }))} placeholder="Rewrite the claim so it matches the source and its limitations." />
          <div className="review-actions">
            <button className="module-action" disabled={busyKey === `review-${index}`} onClick={() => void decide(item, index, 'accepted')}>Accept</button>
            <button className="module-action secondary-action" disabled={busyKey === `review-${index}`} onClick={() => void decide(item, index, 'edited')}>Save edit</button>
            <button className="module-action danger-action" disabled={busyKey === `review-${index}`} onClick={() => void decide(item, index, 'rejected')}>Reject</button>
          </div>
          <button className="text-button" onClick={() => void createOpportunity(item, index)} disabled={busyKey === `opportunity-${index}` || !decision || decision === 'rejected'}>{busyKey === `opportunity-${index}` ? 'Creatingâ€¦' : 'Create evidence-linked opportunity'}</button>
        </ModuleCard>
      })}</div>
      <ModuleCard title="Opportunity board" eyebrow="FINDING â†’ HYPOTHESIS" icon={<Target size={16} />}>
        {opportunities.length ? opportunities.map(item => <div className="fingerprint" key={item.id}><b>{item.title}</b><p>{item.rationale}</p><small>Source-linked opportunity Â· Validate with a controlled experiment.</small></div>) : <Empty text="No opportunities yet. Create one from a specific finding above." />}
      </ModuleCard>
    </>}
  </div>
}

function PatternList({ title, items, total }: { title: string; items: [string, number][]; total: number }) {
  return <div className="pattern-list"><b>{title}</b><BarList items={items} total={total} /></div>
}

export default function IntelligenceModules({ moduleName, records, selectedAd, selectedAnalysis, ads, workspaceId, demoMode, onSelectAd }: Props) {
  const brand = selectedAd?.page_name || 'unassigned-workspace'
  const brandRecords = useMemo(() => records.filter(item =>
    !selectedAd?.page_name || item.ad.page_name?.toLowerCase() === selectedAd.page_name.toLowerCase()
  ), [records, selectedAd?.page_name])
  const activeAnalysis = selectedAnalysis || brandRecords.find(item => item.ad.id === selectedAd?.id)?.analysis || null

  return <div className="intelligence-module">
    {moduleName === 'Overview' && <Overview ads={ads} records={records} />}
    {moduleName === 'Creative Library' && <CreativeLibrary ads={ads} records={records} onSelectAd={onSelectAd} />}
    {moduleName === 'Creative Compare' && <CreativeCompare records={records} />}
    {moduleName === 'Creative Genome' && <Genome records={brandRecords} />}
    {moduleName === 'White-Space Radar' && <RadarWorkspace key={`${brand.toLowerCase()}-${workspaceId ?? 'none'}-${demoMode}`} brand={brand} records={brandRecords} workspaceId={workspaceId} demoMode={demoMode} />}
    {moduleName === 'Experiment Forge' && <Forge analysis={activeAnalysis} workspaceId={workspaceId} selectedAd={selectedAd} demoMode={demoMode} />}
    {moduleName === 'Creative Challenge' && <Challenge analysis={activeAnalysis} workspaceId={workspaceId} demoMode={demoMode} />}
    <div className="module-disclaimer">ADPULSE v1.6.0 Â· Outputs are derived from saved source material. No ad-performance outcomes or external market facts are inferred.</div>
  </div>
}
