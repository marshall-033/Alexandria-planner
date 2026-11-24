import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { errorText } from '../session'
import { ruleText, shortDate, useDirectory, type Repeat, type Template } from '../stickers'
import { RepeatIcon } from './Checklist'

/** Profile: one's repeating stickers and templates — see, pause, resume, delete. Created from the «New sticker» window. */
export function RepeatsList() {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const people = useDirectory()
  const q = useQuery({ queryKey: ['repeats'], queryFn: () => api<Repeat[]>('repeats') })
  const [err, setErr] = useState<unknown>(null)
  const run = async (fn: () => Promise<unknown>) => {
    setErr(null)
    try { await fn() } catch (x) { setErr(x) }
    qc.invalidateQueries({ queryKey: ['repeats'] })
  }
  if (!q.data?.length) return <p className="muted small">{t('repeat.emptyList')}</p>
  const who = (r: Repeat) => r.personal ? t('sticker.forMe')
    : r.recipient_ids.length ? r.recipient_ids.map((id) => people.data?.find((u) => u.id === id)?.display_name ?? '…').join(', ') : t('repeat.toManager')
  return (
    <div className="rlist">
      {q.data.map((r) => (
        <div key={r.id} className={`rrow ${r.active ? '' : 'off'}`}>
          <span className="ri"><RepeatIcon size={16} /></span>
          <span className="w">
            <b>{r.title}</b>
            <small>
              {ruleText(r.rule, t, i18n.language)} · {who(r)}
              {r.active ? ` · ${t('repeat.next', { date: shortDate(r.next_date, i18n.language) })}` : ` · ${t('repeat.paused')}`}
              {r.error && <> · <span className="error">{t('repeat.stopped')}: {t(r.error, { defaultValue: r.error })}</span></>}
            </small>
            {r.last_sticker_id && <Link className="small" to={`/?s=${r.last_sticker_id}`}>{t('repeat.lastOne')}</Link>}
          </span>
          <button type="button" className="btn small-btn" onClick={() => run(() => api(`repeats/${r.id}`, { method: 'PATCH', body: { active: !r.active } }))}>
            {t(r.active ? 'repeat.pause' : 'repeat.resume')}
          </button>
          <button type="button" className="btn small-btn danger" onClick={() => window.confirm(t('repeat.deleteConfirm')) && run(() => api(`repeats/${r.id}`, { method: 'DELETE' }))}>
            {t('common.delete')}
          </button>
        </div>
      ))}
      {err !== null && <p className="error">{errorText(t, err)}</p>}
    </div>
  )
}

export function TemplatesList() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: ['templates'], queryFn: () => api<Template[]>('templates') })
  if (!q.data?.length) return <p className="muted small">{t('template.emptyList')}</p>
  return (
    <div className="rlist">
      {q.data.map((tp) => (
        <div key={tp.id} className="rrow">
          <span className="w">
            <b>{tp.name}</b>
            <small>{tp.title}{tp.checklist.length ? ` · ${t('template.steps', { count: tp.checklist.length })}` : ''}</small>
          </span>
          <button type="button" className="btn small-btn danger" onClick={async () => {
            if (!window.confirm(t('template.deleteConfirm'))) return
            await api(`templates/${tp.id}`, { method: 'DELETE' })
            qc.invalidateQueries({ queryKey: ['templates'] })
          }}>{t('common.delete')}</button>
        </div>
      ))}
    </div>
  )
}
