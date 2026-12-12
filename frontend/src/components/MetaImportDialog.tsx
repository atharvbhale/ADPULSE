import { useState } from 'react'
import type { FormEvent } from 'react'
import { ArrowUpRight, LoaderCircle, Link2, X } from 'lucide-react'
import { api } from '../lib/api'
import type { MetaAdImportResult } from '../lib/api'

type Props = {
  onClose: () => void
  onImported: (result: MetaAdImportResult) => void
  workspaceId: number
}

export default function MetaImportDialog({ onClose, onImported, workspaceId }: Props) {
  const [url, setUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const detectedAdId = (() => {
    try {
      const parsed = new URL(url.trim())
      if (parsed.protocol !== 'https:' || !['facebook.com', 'www.facebook.com', 'm.facebook.com'].includes(parsed.hostname.toLowerCase())) return ''
      if (!['/ads/library', '/ads/library/', '/ads/archive', '/ads/archive/', '/ads/archive/render_ad', '/ads/archive/render_ad/'].includes(parsed.pathname)) return ''
      const ids = parsed.searchParams.getAll('id')
      return ids.length === 1 && /^\d{1,40}$/.test(ids[0]) ? ids[0] : ''
    } catch { return '' }
  })()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const result = await api.importMetaUrl(url.trim(), workspaceId)
      onImported(result)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not import this link.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={event => {
      if (event.target === event.currentTarget && !busy) onClose()
    }}>
      <section className="import-dialog" role="dialog" aria-modal="true" aria-labelledby="meta-import-title">
        <div className="dialog-heading">
          <div className="dialog-icon"><Link2 size={18} /></div>
          <button className="icon-btn" type="button" aria-label="Close import dialog" onClick={onClose} disabled={busy}>
            <X size={16} />
          </button>
        </div>
        <span className="eyebrow accent">SOURCE INGESTION / META</span>
        <h2 id="meta-import-title">Bring an ad into the library.</h2>
        <p className="dialog-intro">Paste an ad link. ADPULSE will save the reference, then try the configured official Meta API for metadata. If Meta does not expose this ad to the API, the source is still saved and you can complete the capture manually.</p>
        <form onSubmit={submit}>
          <label className="field-label" htmlFor="meta-ad-url">META AD LIBRARY URL</label>
          <input
            id="meta-ad-url"
            className="dialog-input"
            type="url"
            inputMode="url"
            autoFocus
            required
            maxLength={2048}
            placeholder="https://www.facebook.com/ads/library/?id=..."
            value={url}
            onChange={event => setUrl(event.target.value)}
          />
          {detectedAdId && <div className="import-detected" role="status"><span className="detected-dot" /> Ad ID detected <b>{detectedAdId}</b></div>}
          {error && <div className="dialog-error" role="alert">{error}</div>}
          <div className="import-note">
            <b>What happens after import</b>
            <span>1. Validate and save the ad ID. 2. Attempt an official API lookup when a Meta token is configured and the ad is within API coverage. 3. Keep the original link and guide you to attach media or copy if automatic access is unavailable.</span>
          </div>
          <p className="dialog-footnote">The public Meta page is not scraped. The Ad Library API has limited coverage; ordinary commercial ads in India may require assisted capture.</p>
          <div className="dialog-actions">
            <button className="secondary-btn" type="button" onClick={onClose} disabled={busy}>Cancel</button>
            <button className="primary-btn" type="submit" disabled={busy || !url.trim()}>
              {busy ? <LoaderCircle size={15} className="spin" /> : <Link2 size={15} />}
              {busy ? 'Importing ad…' : 'Import ad'}
              {!busy && <ArrowUpRight size={14} />}
            </button>
          </div>
        </form>
        <p className="dialog-footnote">Source references are preserved for traceability. Imported metadata is never treated as proof of ad performance.</p>
      </section>
    </div>
  )
}
