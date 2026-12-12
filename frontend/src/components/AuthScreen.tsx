import { useState } from 'react'
import type { FormEvent } from 'react'
import { Activity, ArrowRight, Building2, LockKeyhole, Mail } from 'lucide-react'
import { api } from '../lib/api'

type Props = { onAuthenticated: () => Promise<void>; onDemo: () => void; initialError?: string }

export default function AuthScreen({ onAuthenticated, onDemo, initialError = '' }: Props) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [organization, setOrganization] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(initialError)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      if (mode === 'register') await api.register(email, password, organization)
      else await api.login(email, password)
      await onAuthenticated()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Authentication failed.')
    } finally {
      setBusy(false)
    }
  }

  return <main className="auth-shell">
    <section className="auth-card">
      <div className="auth-brand"><span className="auth-mark"><Activity size={20} /></span><span><b>ADPULSE</b><small>CREATIVE INTELLIGENCE</small></span></div>
      <span className="eyebrow accent">EVIDENCE-FIRST CREATIVE INTELLIGENCE</span>
      <h1>{mode === 'login' ? <>Welcome <em>back.</em></> : <>Build your <em>workspace.</em></>}</h1>
      <p className="auth-intro">Understand the creative. Prove the evidence. Learn what to test next.</p>
      <div className="auth-tabs" role="tablist" aria-label="Account access">
        <button type="button" role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'active' : ''} onClick={() => { setMode('login'); setError('') }}>Sign in</button>
        <button type="button" role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'active' : ''} onClick={() => { setMode('register'); setError('') }}>Create account</button>
      </div>
      <form onSubmit={submit} className="auth-form">
        {mode === 'register' && <label><span>ORGANISATION</span><div><Building2 size={16}/><input value={organization} onChange={event => setOrganization(event.target.value)} placeholder="Your agency or team" minLength={2} maxLength={160} required /></div></label>}
        <label><span>EMAIL ADDRESS</span><div><Mail size={16}/><input type="email" autoComplete="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="you@company.com" maxLength={320} required /></div></label>
        <label><span>PASSWORD {mode === 'register' && '· 12 CHARACTERS MINIMUM'}</span><div><LockKeyhole size={16}/><input type="password" autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={event => setPassword(event.target.value)} minLength={mode === 'register' ? 12 : 1} maxLength={256} placeholder="Your password" required /></div></label>
        {error && <div role="alert" className="auth-error">{error}</div>}
        <button className="auth-submit" type="submit" disabled={busy}>{busy ? 'SECURING SESSION…' : mode === 'login' ? 'SIGN IN' : 'CREATE SECURE ACCOUNT'} <ArrowRight size={16}/></button>
      </form>
      <button type="button" className="auth-demo" onClick={onDemo}>Skip sign in · Explore demo <ArrowRight size={15}/></button>
      <p className="auth-demo-note">Demo mode is read-only and uses sample data. Sign in to access your saved workspace.</p>
      <div className="auth-footnote"><LockKeyhole size={13}/> Sessions use server-side revocable cookies. Your organisation's records are scoped on the API.</div>
    </section>
    <div className="auth-side-note"><b>ADPULSE / v1.6.0</b><span>OBSERVE CLEARLY. DECIDE WITH EVIDENCE.</span></div>
  </main>
}
