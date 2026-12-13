import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, type User } from '../api'
import { errorText } from '../session'
import { ago } from '../dates'

interface Hook {
  id: number; name: string; user_id: number; user_name: string; urgent: boolean; important: boolean
  enabled: boolean; count: number; last_used_at: string | null; url: string | null
}

/** Admin: the ways stickers come from outside the app. */
export default function AdminIntegrations({ extra }: { extra?: ReactNode }) {
  return (
    <div className="integ">
      <Hooks />
      <Mail />
      {extra}
    </div>
  )
}

function Copy({ text }: { text: string }) {
  const { t } = useTranslation()
  const [done, setDone] = useState(false)
  return (
    <div className="calurl">
      <input readOnly value={text} onFocus={(e) => e.target.select()} />
      <button type="button" className="btn" onClick={() => { navigator.clipboard?.writeText(text); setDone(true); setTimeout(() => setDone(false), 1500) }}>
        {done ? t('integ.copied') : t('integ.copy')}
      </button>
    </div>
  )
}

const QUADS = [[true, true], [false, true], [true, false], [false, false]] as const
const qKey = (u: boolean, i: boolean) => (u && i ? 'do' : i ? 'plan' : u ? 'delegate' : 'drop')

function Hooks() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const hooks = useQuery({ queryKey: ['admin', 'hooks'], queryFn: () => api<Hook[]>('admin/hooks') })
  const users = useQuery({ queryKey: ['admin', 'users'], queryFn: () => api<User[]>('admin/users') })
  const people = (users.data ?? []).filter((u) => u.is_active)
  const [f, setF] = useState({ name: '', user_id: 0, q: 'plan' })
  const [fresh, setFresh] = useState<Record<number, string>>({})
  const [err, setErr] = useState('')
  const run = async (fn: () => Promise<Hook | unknown>) => {
    setErr('')
    try {
      const r = await fn()
      if (r && typeof r === 'object' && 'url' in r && (r as Hook).url) setFresh((x) => ({ ...x, [(r as Hook).id]: (r as Hook).url! }))
    } catch (e) {
      setErr(errorText(t, e))
    }
    qc.invalidateQueries({ queryKey: ['admin', 'hooks'] })
  }
  const add = (e: FormEvent) => {
    e.preventDefault()
    const [urgent, important] = QUADS.find(([u, i]) => qKey(u, i) === f.q)!
    run(() => api<Hook>('admin/hooks', { body: { name: f.name, user_id: f.user_id || people[0]?.id, urgent, important } }))
      .then(() => setF({ ...f, name: '' }))
  }
  return (
    <section className="card stack">
      <h2>{t('integ.hooks')}</h2>
      <p className="muted">{t('integ.hooksHint')}</p>
      {(hooks.data ?? []).map((h) => (
        <div key={h.id} className={`hook ${h.enabled ? '' : 'off'}`}>
          <div className="hook-top">
            <b>{h.name}</b>
            <span className="muted small">→ {h.user_name} · {t(`quadrant.${qKey(h.urgent, h.important)}`)}</span>
            <span className="muted small hook-n">
              {t('integ.count', { count: h.count })}{h.last_used_at ? ` · ${ago(h.last_used_at, i18n.language)}` : ''}
            </span>
          </div>
          {fresh[h.id] && (
            <div className="stack hook-url">
              <small>{t('integ.urlOnce')}</small>
              <Copy text={fresh[h.id]} />
              <details>
                <summary className="small">{t('integ.example')}</summary>
                <pre className="code">{`curl -X POST '${fresh[h.id]}' \\\n  -H 'Content-Type: application/json' \\\n  -d '{"title": "Problem: switch down", "body": "sw-01 unreachable"}'`}</pre>
              </details>
            </div>
          )}
          <div className="hook-act">
            <button type="button" className="linkish" onClick={() => run(() => api(`admin/hooks/${h.id}`, { method: 'PATCH', body: { enabled: !h.enabled } }))}>
              {h.enabled ? t('integ.pause') : t('integ.resume')}
            </button>
            <button type="button" className="linkish" onClick={() => run(() => api<Hook>(`admin/hooks/${h.id}/token`, { method: 'POST' }))}>{t('integ.renew')}</button>
            <button type="button" className="linkish danger" onClick={() => run(() => api(`admin/hooks/${h.id}`, { method: 'DELETE' }))}>{t('integ.remove')}</button>
          </div>
        </div>
      ))}
      <form className="hook-new" onSubmit={add}>
        <label className="field">{t('integ.name')}
          <input required maxLength={60} placeholder="Zabbix" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
        </label>
        <label className="field">{t('integ.to')}
          <select value={f.user_id || people[0]?.id || ''} onChange={(e) => setF({ ...f, user_id: Number(e.target.value) })}>
            {people.map((u) => <option key={u.id} value={u.id}>{u.display_name}</option>)}
          </select>
        </label>
        <label className="field">{t('integ.quadrant')}
          <select value={f.q} onChange={(e) => setF({ ...f, q: e.target.value })}>
            {QUADS.map(([u, i]) => <option key={qKey(u, i)} value={qKey(u, i)}>{t(`quadrant.${qKey(u, i)}`)}</option>)}
          </select>
        </label>
        <button className="btn primary">{t('integ.add')}</button>
      </form>
      {err && <p className="error">{err}</p>}
    </section>
  )
}

interface MailCfg {
  configured: boolean; host?: string; port?: number | null; ssl?: boolean; user?: string; folder?: string; user_id?: number
  urgent?: boolean; important?: boolean; enabled?: boolean; address?: string; has_password?: boolean
  error?: string | null; checked_at?: string | null; count?: number; waiting?: number
}

/** The server's own words after "mail.failed:", e.g. AUTHENTICATIONFAILED. */
function mailError(t: (k: string) => string, e: unknown) {
  if (e instanceof ApiError) {
    const k = e.keys[0] ?? ''
    if (k.startsWith('mail.failed:')) return `${t('mail.failed')} ${k.slice('mail.failed:'.length)}`
  }
  return errorText(t, e)
}

function Mail() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const cfg = useQuery({ queryKey: ['admin', 'mail'], queryFn: () => api<MailCfg>('admin/mail') })
  const users = useQuery({ queryKey: ['admin', 'users'], queryFn: () => api<User[]>('admin/users') })
  const people = (users.data ?? []).filter((u) => u.is_active)
  const [f, setF] = useState<Record<string, string | boolean | number>>({})
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const c = cfg.data
  if (!c) return null
  const v = <K extends keyof MailCfg>(k: K, d: MailCfg[K]) => (k in f ? f[k as string] : c[k] ?? d) as NonNullable<MailCfg[K]>
  const set = (k: string, val: string | boolean | number) => setF({ ...f, [k]: val })
  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setMsg(null)
    try {
      const body = {
        host: v('host', ''), port: v('port', 0) || null, ssl: v('ssl', true), user: v('user', ''), folder: v('folder', 'INBOX'),
        user_id: Number(v('user_id', 0)) || people[0]?.id, important: v('important', true), urgent: v('urgent', false),
        enabled: v('enabled', true), address: v('address', ''), password: (f.password as string) || null,
      }
      const r = await api<MailCfg>('admin/mail', { method: 'PUT', body })
      setMsg({ ok: true, text: t('mail.ok', { count: r.waiting ?? 0 }) })
      setF({})
      qc.invalidateQueries({ queryKey: ['admin', 'mail'] })
    } catch (x) {
      setMsg({ ok: false, text: mailError(t, x) })
    } finally {
      setBusy(false)
    }
  }
  const off = async () => {
    await api('admin/mail', { method: 'DELETE' })
    setF({}); setMsg(null)
    qc.invalidateQueries({ queryKey: ['admin', 'mail'] })
  }
  return (
    <section className="card stack">
      <h2>{t('mail.title')}</h2>
      <p className="muted">{t('mail.hint')}</p>
      {c.configured && (
        <p className="small">
          <span className={`dot ${c.error ? '' : 'ok'}`} aria-hidden /> {c.error ? `${t('mail.failed')} ${c.error}` : t('mail.working')}
          {c.checked_at ? ` · ${t('mail.checked')} ${ago(c.checked_at, i18n.language)}` : ''}{c.count ? ` · ${t('integ.count', { count: c.count })}` : ''}
        </p>
      )}
      <form className="stack" onSubmit={save}>
        <div className="grid3">
          <label className="field">{t('mail.host')}<input required placeholder="imap.example.com" value={v('host', '')} onChange={(e) => set('host', e.target.value)} /></label>
          <label className="field">{t('mail.port')}<input inputMode="numeric" placeholder={v('ssl', true) ? '993' : '143'} value={v('port', 0) || ''} onChange={(e) => set('port', Number(e.target.value) || 0)} /></label>
          <label className="field">{t('mail.folder')}<input value={v('folder', 'INBOX')} onChange={(e) => set('folder', e.target.value)} /></label>
        </div>
        <div className="grid2">
          <label className="field">{t('mail.user')}<input required autoComplete="off" value={v('user', '')} onChange={(e) => set('user', e.target.value)} /></label>
          <label className="field">{t('mail.password')}
            <input type="password" autoComplete="new-password" placeholder={c.has_password ? '••••••••' : ''} value={(f.password as string) ?? ''} onChange={(e) => set('password', e.target.value)} />
          </label>
        </div>
        <label className="check"><input type="checkbox" checked={v('ssl', true)} onChange={(e) => set('ssl', e.target.checked)} />{t('mail.ssl')}</label>
        <div className="grid2">
          <label className="field">{t('mail.address')}<input type="email" placeholder="planner@example.com" value={v('address', '')} onChange={(e) => set('address', e.target.value)} /></label>
          <label className="field">{t('integ.to')}
            <select value={Number(v('user_id', 0)) || people[0]?.id || ''} onChange={(e) => set('user_id', Number(e.target.value))}>
              {people.map((u) => <option key={u.id} value={u.id}>{u.display_name}</option>)}
            </select>
          </label>
        </div>
        <p className="muted small">{t('mail.how')}</p>
        {msg && <p className={msg.ok ? 'notice' : 'error'}>{msg.text}</p>}
        <div className="hook-act">
          <button className="btn primary" disabled={busy}>{c.configured ? t('mail.save') : t('mail.connect')}</button>
          {c.configured && <button type="button" className="btn danger" onClick={off}>{t('mail.off')}</button>}
        </div>
      </form>
    </section>
  )
}
