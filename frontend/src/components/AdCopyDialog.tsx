import { useState } from 'react'
import { Save, X } from 'lucide-react'
import type { Ad } from '../lib/api'

export type AdCopyValues = {
  ad_text: string
  headline: string
  description: string
  call_to_action: string
}

type Props = {
  ad: Ad
  busy?: boolean
  onClose: () => void
  onSave: (values: AdCopyValues) => void
}

export default function AdCopyDialog({ ad, busy = false, onClose, onSave }: Props) {
  const [values, setValues] = useState<AdCopyValues>({
    ad_text: ad.ad_text || '',
    headline: ad.headline || '',
    description: ad.description || '',
    call_to_action: ad.call_to_action || '',
  })

  function update(field: keyof AdCopyValues, value: string) {
    setValues(current => ({ ...current, [field]: value }))
  }

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={event => {
      if (event.target === event.currentTarget && !busy) onClose()
    }}>
      <section className="import-dialog copy-dialog" role="dialog" aria-modal="true" aria-labelledby="copy-dialog-title">
        <div className="dialog-heading">
          <div className="dialog-icon"><Save size={17} /></div>
          <button className="icon-btn" type="button" aria-label="Close copy editor" onClick={onClose} disabled={busy}><X size={16} /></button>
        </div>
        <span className="eyebrow accent">SOURCE CAPTURE / MANUAL</span>
        <h2 id="copy-dialog-title">Add the captured ad copy.</h2>
        <p className="dialog-intro">Enter only what is visible or audible in the original advertisement. ADPULSE will keep this as user-provided source material.</p>
        <div className="copy-fields">
          <label>PRIMARY TEXT<textarea rows={4} value={values.ad_text} onChange={event => update('ad_text', event.target.value)} placeholder="Paste the ad's primary text…" /></label>
          <label>HEADLINE<input value={values.headline} onChange={event => update('headline', event.target.value)} placeholder="Captured headline" /></label>
          <label>DESCRIPTION<input value={values.description} onChange={event => update('description', event.target.value)} placeholder="Supporting description" /></label>
          <label>CALL TO ACTION<input value={values.call_to_action} onChange={event => update('call_to_action', event.target.value)} placeholder="e.g. Learn More, Sign Up" /></label>
        </div>
        <div className="dialog-actions">
          <button className="secondary-btn" type="button" onClick={onClose} disabled={busy}>Cancel</button>
          <button className="primary-btn" type="button" onClick={() => onSave(values)} disabled={busy || !Object.values(values).some(value => value.trim())}>
            <Save size={14} /> {busy ? 'Saving copy…' : 'Save captured copy'}
          </button>
        </div>
      </section>
    </div>
  )
}
