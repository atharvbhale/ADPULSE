import { ArrowUpRight, ShieldAlert, Sparkles } from 'lucide-react'
import type { ConversionIntelligence } from '../lib/api'

type Props = { data: ConversionIntelligence | null | undefined }

const labels: Record<string, string> = {
  pain_point_recognition: 'Pain point recognition',
  problem_agitation: 'Problem agitation',
  solution_problem_fit: 'Solution–problem fit',
  offer_desirability: 'Offer desirability',
  trust_and_proof: 'Trust and proof',
  objection_removal: 'Objection removal',
  action_motivation: 'Action motivation',
  cta_conversion_clarity: 'CTA and conversion clarity',
}

export default function ConversionPanel({ data }: Props) {
  if (!data) {
    return (
      <section className="conversion-panel conversion-empty">
        <div className="section-subhead"><b><Sparkles size={14} /> CONVERSION PERSUASION</b><span>SEPARATE FROM CREATIVE QUALITY</span></div>
        <p>Conversion Intelligence is not available for this saved analysis. Run X-Ray again to generate a persuasion assessment.</p>
      </section>
    )
  }

  const offer = data.offer_intelligence
  const assessed = Object.values(data.dimensions || {}).filter(item => item.score !== null && item.score !== undefined).length

  return (
    <section className="conversion-panel">
      <div className="section-subhead"><b><Sparkles size={14} /> CONVERSION PERSUASION</b><span>CREATIVE HEURISTIC · NOT PERFORMANCE</span></div>
      <div className="conversion-hero">
        <div>
          <span className="eyebrow">PERSUASION REVIEW</span>
          <div className="conversion-coverage">{assessed}/8 dimensions have a returned assessment</div>
          <small className="conversion-coverage">{data.confidence} confidence · No composite score or performance prediction</small>
        </div>
        <p>{data.summary}</p>
      </div>

      <div className="conversion-profile">
        <div className="conversion-profile-head"><b>Persuasion profile</b><span>{assessed}/8 dimensions have a score</span></div>
        <div className="conversion-profile-track"><i style={{ width: `${assessed / 8 * 100}%` }} /></div>
        <div className="conversion-category-legend"><span className="message">MESSAGE & FIT</span><span className="emotion">EMOTION</span><span className="offer">OFFER & ACTION</span><span className="trust">TRUST & RESISTANCE</span></div>
      </div>
      <div className="conversion-dimensions">
        {Object.entries(labels).map(([key, label]) => {
          const item = data.dimensions?.[key]
          const category = /pain_point|problem_agitation|solution_problem_fit/i.test(key) ? 'Message & fit'
            : /offer|cta|action/i.test(key) ? 'Offer & action'
              : /emotion/i.test(key) ? 'Emotion' : 'Trust & resistance'
          const categoryClass = category === 'Message & fit' ? 'message' : category === 'Offer & action' ? 'offer' : category === 'Emotion' ? 'emotion' : 'trust'
          return (
            <div className="conversion-dimension" key={key}>
              <div className="conversion-dimension-head">
                <span>{label}</span>
                <b>{item?.score === null || item?.score === undefined ? 'N/A' : `${item.score}/5`}</b>
              </div>
              <div className={`bar conversion-${categoryClass}`}><i style={{ width: `${(item?.score ?? 0) * 20}%` }} /></div>
              <div className="conversion-dimension-meta"><span className={categoryClass}>{category}</span><small>{item?.rationale || 'Not established from the supplied material.'}</small></div>
            </div>
          )
        })}
      </div>

      <div className="conversion-detail-grid">
        <div className="conversion-detail">
          <h4><ShieldAlert size={14} /> CUSTOMER RESISTANCE</h4>
          {data.customer_resistance?.length ? data.customer_resistance.map((item, index) => (
            <div className="resistance-item" key={`${item.objection}-${index}`}>
              <div className="resistance-head"><b>{item.objection}</b><span className="conversion-mini-tag">OBJECTION</span></div>
              <p>{item.rationale}</p>
              <small>{item.confidence.toUpperCase()} CONFIDENCE · HYPOTHESIS, NOT CUSTOMER RESEARCH</small>
            </div>
          )) : <p className="conversion-muted">No material resistance hypotheses returned.</p>}
        </div>
        <div className="conversion-detail">
          <h4>OFFER INTELLIGENCE</h4>
          {offer ? <>
            <dl>
              <dt>Stated price</dt><dd>{offer.stated_price || 'Not established'}</dd>
              <dt>Commitment</dt><dd>{offer.stated_commitment || 'Not established'}</dd>
              <dt>Perceived value</dt><dd>{offer.perceived_value || 'Not established'}</dd>
              <dt>Urgency claim</dt><dd>{offer.urgency_claim || 'Not established'}</dd>
            </dl>
            {!!offer.unresolved_terms?.length && <div className="unresolved-terms"><b>TERMS TO VERIFY · SOURCE GAP</b><div className="unresolved-term-grid">{offer.unresolved_terms.map((term, i) => <span key={i}>{term}</span>)}</div></div>}
          </> : <p className="conversion-muted">Offer details could not be assessed.</p>}
        </div>
      </div>

      {!!data.improvement_priorities?.length && <div className="conversion-priorities">
        <h4>HIGHEST-IMPACT IMPROVEMENTS</h4>
        {data.improvement_priorities.slice(0, 3).map((item, index) => <p key={index}><span>0{index + 1}</span>{item}</p>)}
      </div>}
      {!!data.limitations?.length && <p className="conversion-limitation">{data.limitations.join(' · ')}</p>}
      <p className="conversion-disclaimer"><ArrowUpRight size={12} /> This qualitative profile describes persuasive message components in the supplied material. It does not estimate actual conversions or predict campaign results.</p>
    </section>
  )
}
