import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError } from '../api'
import { shortDate } from '../stickers'

const todayIso = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const Spark = () => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" /><path d="M19 16l.7 1.8 1.8.7-1.8.7L19 21l-.7-1.8-1.8-.7 1.8-.7z" />
  </svg>
)
const failText = (t: (k: string) => string, e: unknown) => {
  const k = e instanceof ApiError ? e.keys[0] ?? '' : ''
  return k.startsWith('ai.failed') ? t('ai.failed') : t(k || 'error.generic')
}

/** Compose: ask the AI helper where this sticker belongs. The answer is a suggestion with a reason; one click applies it. */
export function AiSuggest({ title, body, onPick }: { title: string; body: string; onPick: (quadrant: string, deadline: string | null) => void }) {
  const { t, i18n } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [res, setRes] = useState<{ quadrant: string; deadline: string | null; reason: string } | null>(null)
  const [err, setErr] = useState('')
  const ask = async () => {
    setBusy(true); setErr(''); setRes(null)
    try {
      const r = await api<{ quadrant: string; deadline: string | null; reason: string }>('ai/suggest', { body: { title, body, today: todayIso() } })
      setRes(r)
    } catch (e) {
      setErr(failText(t, e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="ai-box">
      <button type="button" className="btn ai-btn" disabled={busy || !title.trim()} onClick={ask}><Spark />{busy ? t('ai.thinking') : t('ai.suggest')}</button>
      {res && (
        <div className="ai-out">
          <p><b>{t(`quadrant.${res.quadrant}`)}</b>{res.deadline ? ` · ${t('sheet.due')} ${shortDate(res.deadline, i18n.language)}` : ''}</p>
          {res.reason && <p className="muted">{res.reason}</p>}
          <div className="ai-act">
            <button type="button" className="btn primary" onClick={() => { onPick(res.quadrant, res.deadline); setRes(null) }}>{t('ai.apply')}</button>
            <button type="button" className="btn" onClick={() => setRes(null)}>{t('ai.dismiss')}</button>
          </div>
        </div>
      )}
      {err && <p className="error small">{err}</p>}
    </div>
  )
}

/** Sticker sheet: a few lines on where a long discussion stands. */
export function AiSummary({ id }: { id: number }) {
  const { t } = useTranslation()
  const [busy, setBusy] = useState(false)
  const [text, setText] = useState('')
  const [err, setErr] = useState('')
  const ask = async () => {
    setBusy(true); setErr('')
    try {
      setText((await api<{ text: string }>(`ai/summary/${id}`, { method: 'POST' })).text)
    } catch (e) {
      setErr(failText(t, e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="ai-box">
      {!text && <button type="button" className="btn ai-btn" disabled={busy} onClick={ask}><Spark />{busy ? t('ai.thinking') : t('ai.summarize')}</button>}
      {text && (
        <div className="ai-out">
          <p className="label"><Spark /> {t('ai.summaryTitle')}</p>
          <p className="ai-text">{text}</p>
          <button type="button" className="linkish" onClick={() => setText('')}>{t('ai.hide')}</button>
        </div>
      )}
      {err && <p className="error small">{err}</p>}
    </div>
  )
}
