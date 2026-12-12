import type { Ad, Analysis } from './api'

const now = '2026-12-11T08:00:00.000Z'

export const DEMO_WORKSPACE = {
  id: 0,
  name: 'Northwind Studio · Demo',
  description: 'Interactive sample workspace. All brands, creatives and results are fictional.',
  is_default: true,
  is_archived: false,
  created_at: now,
  ad_count: 8,
}

const demoRows = [
  { id: 9001, page: 'Lingo Loop', label: 'LL-001', headline: 'Stop translating. Start speaking.', copy: 'Practise real English conversations with an AI tutor. Build a daily speaking habit in just ten minutes. Start your seven-day practice challenge.', hook: 'Stop translating. Start speaking.', angle: 'Confidence through practice', priority: 'Show a concrete learner conversation example in the opening message.' },
  { id: 9002, page: 'Lingo Loop', label: 'LL-002', headline: 'Ten minutes of English a day', copy: 'Small daily speaking sessions can help you build a consistent English practice habit. Speak, listen and repeat with guided prompts.', hook: 'Ten minutes of English a day', angle: 'Consistency and habit', priority: 'Test a more specific proof point alongside the daily-practice promise.' },
  { id: 9003, page: 'Lingo Loop', label: 'LL-003', headline: 'Your next conversation starts here', copy: 'Practise introductions, interviews and everyday conversations in a private AI speaking session. Start with a topic that matters to you.', hook: 'Your next conversation starts here', angle: 'Personal relevance', priority: 'Make the intended audience and use case clearer in the first sentence.' },
  { id: 9004, page: 'Parlo', label: 'PA-014', headline: 'Speak with less hesitation', copy: 'Build a routine with short speaking prompts and pronunciation practice. Track your consistency and return to the topics you want to improve.', hook: 'Speak with less hesitation', angle: 'Reduce anxiety', priority: 'Clarify what pronunciation feedback includes and what it does not measure.' },
  { id: 9005, page: 'Parlo', label: 'PA-015', headline: 'Practice before the interview', copy: 'Prepare answers to common interview questions with guided English speaking exercises. Practise at your own pace before the real conversation.', hook: 'Practice before the interview', angle: 'Job preparation', priority: 'Test a concrete interview scenario rather than a broad fluency promise.' },
  { id: 9006, page: 'Parlo', label: 'PA-016', headline: 'A routine you can repeat', copy: 'Use guided daily prompts to practise speaking in English. Pick a topic, speak your answer and keep building a regular habit.', hook: 'A routine you can repeat', angle: 'Habit formation', priority: 'Test clearer differentiation between guided prompts and open conversation.' },
  { id: 9007, page: 'Verbly', label: 'VE-021', headline: 'Make room for daily speaking', copy: 'Find a few minutes for English practice every day. Choose a topic and practise speaking with guided conversation prompts.', hook: 'Make room for daily speaking', angle: 'Low-friction routine', priority: 'Make the product experience more concrete with a specific task example.' },
  { id: 9008, page: 'Verbly', label: 'VE-022', headline: 'Prepare for the words that matter', copy: 'Practise common workplace and travel conversations with short guided speaking exercises. Build familiarity before you need the words.', hook: 'Prepare for the words that matter', angle: 'Situation readiness', priority: 'Test one audience-specific situation per creative instead of combining use cases.' },
] as const

export const DEMO_ADS: Ad[] = demoRows.map(row => ({
  id: row.id,
  workspace_id: 0,
  source: 'demo',
  source_ad_id: row.label,
  page_name: row.page,
  page_url: null,
  source_url: null,
  ad_text: row.copy,
  headline: row.headline,
  description: 'Fictional sample creative supplied for demonstrating the ADPULSE workflow.',
  call_to_action: 'Learn More',
  media_type: 'copy sample',
  media_url: null,
  normalization_status: 'demo_sample',
  media_fetch_status: 'not_applicable',
  created_at: now,
}))

export const DEMO_ANALYSES: Analysis[] = demoRows.map((row, index) => {
  const evidence = [{
    claim: `The captured copy uses the hook “${row.hook}”.`,
    quote: row.hook,
    source: 'ad_copy',
    verification: 'matched_to_captured_copy_demo_fixture',
    classification: 'MODEL_OBSERVATION',
    source_refs: ['ad_copy'],
    source_quotes: { ad_copy: row.hook },
    start_seconds: null,
    end_seconds: null,
    confidence: 'medium',
    limitations: ['Fictional demo record. This evidence only shows that the phrase occurs in the supplied copy.', 'No visual, audio or campaign-performance data is represented.'],
  }]
  const result = {
    summary: `Illustrative copy-only review of ${row.page}'s sample creative. The opening message is “${row.hook}”. The analysis identifies a messaging hypothesis for human review; it does not establish audience response or campaign performance.`,
    hook: row.hook,
    hook_type: index % 2 === 0 ? 'direct benefit' : 'situation-led',
    primary_message: row.copy,
    value_proposition: 'Guided English speaking practice built around short, repeatable sessions.',
    target_audience: index % 3 === 0 ? 'English learners seeking confidence in everyday conversation' : 'People practising spoken English for specific real-world situations',
    emotional_angle: row.angle,
    offer: 'No verified commercial offer is included in this sample record.',
    cta_assessment: 'Learn More is a sample CTA label, not an imported placement-level Meta CTA.',
    visual_analysis: 'Not analysed. This demo fixture contains copy only.',
    creative_format: 'copy-only sample',
    limitations: ['Fictional brand and ad data created for product demonstration.', 'No media asset was supplied, so visual and audio analysis are unavailable.', 'No CTR, CPA, ROAS, conversion or audience results are available.'],
    confidence: 'low',
    evidence,
    dimensions: {
      hook_clarity: { score: 4, rationale: 'The opening line is concise and easy to understand.', evidence },
      value_proposition: { score: 3, rationale: 'The offer is understandable but differentiation needs source-backed support.', evidence },
      audience_fit: { score: 3, rationale: 'The audience is a working hypothesis inferred from copy.', evidence },
    },
    conversion_intelligence: {
      summary: 'Illustrative heuristic only. No performance forecast is available.',
      dimensions: {
        clarity: { score: 3, rationale: 'Sample copy communicates a practice benefit.', evidence },
        proof: { score: 1, rationale: 'No independently sourced outcome proof is included.', evidence: [] },
      },
      customer_resistance: [{ objection: 'What does the learner actually do?', rationale: 'The sample copy describes practice but contains limited product walkthrough detail.', evidence: [], confidence: 'low' }],
      offer_intelligence: { stated_price: null, stated_commitment: null, perceived_value: null, urgency_claim: null, unresolved_terms: [], evidence: [] },
      improvement_priorities: [row.priority],
      limitations: ['Fictional copy-only fixture; validate every hypothesis with original creative and campaign evidence.'],
      confidence: 'low',
      score: 58,
      score_coverage: 0.4,
    },
  }
  return {
    id: 95000 + index,
    ad_id: row.id,
    provider: 'sample_fixture',
    model_name: 'Illustrative demo data · not live AI output',
    analysis_version: 'demo-1.0',
    prompt_version: 'demo-fixture',
    model_version: null,
    input_sha256: `${(index + 1).toString(16).padStart(2, '0').repeat(32)}`,
    input_tokens: null,
    output_tokens: null,
    total_tokens: null,
    estimated_cost_usd: null,
    retry_count: 0,
    fallback_model: null,
    processing_ms: null,
    media_asset_id: null,
    status: 'completed',
    analysis_basis: 'copy_only',
    result,
    score: null,
    created_at: now,
  } as unknown as Analysis
})

export const DEMO_RECORDS = DEMO_ADS.map((ad, index) => ({ ad, analysis: DEMO_ANALYSES[index] }))
