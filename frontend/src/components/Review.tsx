import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../api'
import { looks, shortDate, useInvalidateStickers, type StickerSummary } from '../stickers'
import { toneOf } from './StickerCard'

interface ReviewData {
  due: boolean; done_this_week: boolean; stale: StickerSummary[]; finished: number; finished_titles: string[]
  created: number; next_week: StickerSummary[]
}

export const useReview = () => useQuery({ queryKey: ['review'], queryFn: () => api<ReviewData>('review'), staleTime: 5 * 60_000 })

const inDays = (n: number) => {
  const d = new Date()
  d.setDate(d.getDate() + n)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/**
 * The weekly review: stickers that have not moved for two weeks, one by one (do now / next week / close / keep),
 * then what the week brought. Keys: 1–4 for the choices, Esc leaves.
 */
export default function Review({ onOpen, onClose, paused }: { onOpen: (id: number) => void; onClose: () => void; paused: boolean }) {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const refresh = useInvalidateStickers()
  const data = useReview().data
  const [queue, setQueue] = useState<StickerSummary[] | null>(null)
  const [pos, setPos] = useState(0)
  const [busy, setBusy] = useState(false)
  useEffect(() => { if (data && queue === null) setQueue(data.stale) }, [data, queue])
  const s = queue?.[pos]

  const act = async (kind: 'now' | 'later' | 'close' | 'keep') => {
    if (!s || busy) return
    setBusy(true)
    try {
      if (kind === 'now') await api(`stickers/${s.id}/place`, { method: 'PUT', body: { quadrant: 'do' } })
      else if (kind === 'later') await api(`stickers/${s.id}`, { method: 'PATCH', body: { deadline: inDays(7) } })
      else if (kind === 'close') {
        await api(`stickers/${s.id}/actions`, {
          body: s.kind === 'personal' ? { action: 'resolve' } : { action: 'resolve', outcome: 'declined', text: t('review.closedText') },
        })
      }
      refresh()
    } catch { /* the sticker changed meanwhile: just move on */ }
    setBusy(false)
    setPos(pos + 1)
  }
  const finish = async () => {
    await api('review/done', { method: 'POST' })
    qc.invalidateQueries({ queryKey: ['review'] })
    onClose()
  }

  useEffect(() => {
    if (paused) return
    const onKey = (e: KeyboardEvent) => {
      if (e.ctrlKey || e.metaKey || e.altKey) return
      const k = ({ '1': 'now', '2': 'later', '3': 'close', '4': 'keep' } as const)[e.key as '1']
      if (k && s) { e.preventDefault(); act(k) } else if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  })

  if (!data || !queue) return null
  const lk = s ? looks(s.id, s.overdue) : null
  const quietDays = s ? Math.floor((Date.now() - new Date(s.updated_at).getTime()) / 86400000) : 0
  return (
    <div className="scrim triage-scrim" onClick={onClose}>
      <div className="triage review" role="dialog" aria-modal="true" aria-label={t('review.title')} onClick={(e) => e.stopPropagation()}>
        <div className="tr-top">
          <b>{t('review.title')}</b>
          <span className="muted">{s ? t('review.step', { n: pos + 1, total: queue.length }) : ''}</span>
          <button type="button" className="close" onClick={onClose} aria-label={t('common.close')}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg>
          </button>
        </div>
        {s && lk ? (
          <>
            <p className="rv-lead">{t('review.quiet', { count: quietDays })}</p>
            <div className={`paperwrap ${toneOf(s.my_quadrant ?? s.quadrant)}`} key={s.id}>
              <article className="paper tr-paper">
                <span className={`att ${lk.mount}`} aria-hidden />
                <h2>{s.title}</h2>
                {s.body && <p className="body">{s.body}</p>}
                <p className="tr-meta">
                  <span className="chip">{t(`quadrant.short.${s.my_quadrant ?? s.quadrant}`)}</span>
                  {s.deadline && <span className={`chip ${s.overdue ? 'late' : ''}`}>{t('sheet.due')} {shortDate(s.deadline, i18n.language)}</span>}
                </p>
              </article>
            </div>
            <div className="tr-q">
              <button type="button" className="qbtn tone-q1" disabled={busy} onClick={() => act('now')}><kbd>1</kbd>{t('review.now')}</button>
              <button type="button" className="qbtn tone-q2" disabled={busy} onClick={() => act('later')}><kbd>2</kbd>{t('review.later')}</button>
              <button type="button" className="qbtn tone-q4" disabled={busy} onClick={() => act('close')}><kbd>3</kbd>{t('review.close')}</button>
              <button type="button" className="qbtn" disabled={busy} onClick={() => act('keep')}><kbd>4</kbd>{t('review.keep')}</button>
            </div>
            <div className="tr-nav">
              <button type="button" className="btn" onClick={() => onOpen(s.id)}>{t('triage.open')}</button>
            </div>
          </>
        ) : (
          <div className="rv-sum">
            <h2>{queue.length ? t('review.allSeen') : t('review.nothingStale')}</h2>
            <div className="rv-grid">
              <div className="kpi"><small>{t('review.finished')}</small><b>{data.finished}</b></div>
              <div className="kpi"><small>{t('review.created')}</small><b>{data.created}</b></div>
              <div className="kpi"><small>{t('review.nextWeek')}</small><b>{data.next_week.length}</b></div>
            </div>
            {data.finished_titles.length > 0 && (
              <ul className="rv-list">{data.finished_titles.map((x, i) => <li key={i}>{x}</li>)}</ul>
            )}
            {data.next_week.length > 0 && (
              <>
                <h3>{t('review.nextWeekList')}</h3>
                <ul className="rv-list due">
                  {data.next_week.map((x) => <li key={x.id}><button type="button" className="linkish" onClick={() => onOpen(x.id)}>{x.title}</button><span>{x.deadline && shortDate(x.deadline, i18n.language)}</span></li>)}
                </ul>
              </>
            )}
            <div className="tr-nav"><button type="button" className="btn primary" onClick={finish}>{t('review.finish')}</button></div>
          </div>
        )}
      </div>
    </div>
  )
}
