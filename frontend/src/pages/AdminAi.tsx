import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError } from '../api'
import { errorText } from '../session'

interface Cfg { enabled: boolean; url: string; model: string; has_key: boolean }
const PRESETS = [
  { key: 'ollama', url: 'http://ollama:11434', model: 'qwen2.5:7b' },
  { key: 'lmstudio', url: 'http://localhost:1234/v1', model: '' },
  { key: 'openai', url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
]

/** Admin: connect an AI model (own Ollama / LM Studio, or any OpenAI-compatible service). */
export default function AdminAi() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const cfg = useQuery({ queryKey: ['admin', 'ai'], queryFn: () => api<Cfg>('admin/ai') })
  const [f, setF] = useState<{ url?: string; model?: string; api_key?: string }>({})
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const c = cfg.data
  if (!c) return null
  const url = f.url ?? c.url
  const model = f.model ?? c.model
  const refreshMe = () => { qc.invalidateQueries({ queryKey: ['admin', 'ai'] }); qc.invalidateQueries({ queryKey: ['me'] }) }
  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setMsg(null)
    try {
      await api('admin/ai', { method: 'PUT', body: { url, model, api_key: f.api_key || null } })
      setMsg({ ok: true, text: t('aiAdmin.ok') })
      setF({})
      refreshMe()
    } catch (x) {
      const k = x instanceof ApiError ? x.keys[0] ?? '' : ''
      setMsg({ ok: false, text: k.startsWith('ai.failed:') ? `${t('aiAdmin.failed')} ${k.slice(10)}` : errorText(t, x) })
    } finally {
      setBusy(false)
    }
  }
  const off = async () => { await api('admin/ai', { method: 'DELETE' }); setMsg(null); refreshMe() }
  return (
    <div className="integ">
      <section className="card stack">
        <h2>{t('aiAdmin.title')}</h2>
        <p className="muted">{t('aiAdmin.hint')}</p>
        <p className="muted small">{t('aiAdmin.privacy')}</p>
        {c.enabled && <p className="small"><span className="dot ok" aria-hidden /> {t('aiAdmin.on', { model: c.model })}</p>}
        <form className="stack" onSubmit={save}>
          <div className="seg" role="group" aria-label={t('aiAdmin.where')}>
            {PRESETS.map((p) => (
              <button key={p.key} type="button" className={url === p.url ? 'on' : ''} onClick={() => setF({ ...f, url: p.url, model: p.model || model })}>{t(`aiAdmin.preset.${p.key}`)}</button>
            ))}
          </div>
          <label className="field">{t('aiAdmin.url')}<input required placeholder="http://ollama:11434" value={url} onChange={(e) => setF({ ...f, url: e.target.value })} /></label>
          <div className="grid2">
            <label className="field">{t('aiAdmin.model')}<input required placeholder="qwen2.5:7b" value={model} onChange={(e) => setF({ ...f, model: e.target.value })} /></label>
            <label className="field">{t('aiAdmin.key')}<input type="password" autoComplete="off" placeholder={c.has_key ? '••••••••' : t('aiAdmin.keyPh')} value={f.api_key ?? ''} onChange={(e) => setF({ ...f, api_key: e.target.value })} /></label>
          </div>
          {msg && <p className={msg.ok ? 'notice' : 'error'}>{msg.text}</p>}
          <div className="hook-act">
            <button className="btn primary" disabled={busy}>{busy ? t('ai.thinking') : t('aiAdmin.save')}</button>
            {c.enabled && <button type="button" className="btn danger" onClick={off}>{t('aiAdmin.off')}</button>}
          </div>
        </form>
      </section>
    </div>
  )
}
