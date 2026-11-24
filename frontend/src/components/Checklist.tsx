import { useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api } from '../api'
import { errorText } from '../session'
import { useInvalidateStickers, type StickerDetail } from '../stickers'

/** Steps inside an opened sticker. Each change is saved at once; the server answer replaces the sticker. */
export default function Checklist({ s }: { s: StickerDetail }) {
  const { t } = useTranslation()
  const refresh = useInvalidateStickers()
  const [text, setText] = useState('')
  const [busy, setBusy] = useState<number | 'add' | null>(null)
  const [err, setErr] = useState<unknown>(null)
  // a tick shows at once; the server answer (or an error) settles it
  const [ticks, setTicks] = useState<Record<number, boolean>>({})
  const input = useRef<HTMLInputElement>(null)
  const items = s.checklist
  if (!items.length && !s.can_check) return null

  const call = async (key: number | 'add', path: string, method: string, body?: unknown) => {
    setBusy(key)
    setErr(null)
    try {
      refresh(await api<StickerDetail>(`stickers/${s.id}/checklist${path}`, { method, body }))
      return true
    } catch (x) {
      setErr(x)
      return false
    } finally {
      setBusy(null)
      if (typeof key === 'number') setTicks((m) => { const next = { ...m }; delete next[key]; return next })
    }
  }
  const tick = (id: number, done: boolean) => {
    setTicks((m) => ({ ...m, [id]: done }))
    void call(id, `/${id}`, 'PATCH', { done })
  }
  const add = async (e: FormEvent) => {
    e.preventDefault()
    if (!text.trim()) return
    if (await call('add', '', 'POST', { text: text.trim() })) {
      setText('')
      input.current?.focus()
    }
  }
  const move = (i: number, d: -1 | 1) => {
    const ids = items.map((x) => x.id)
    ;[ids[i], ids[i + d]] = [ids[i + d], ids[i]]
    void call(ids[i], '/order', 'PUT', { ids })
  }
  const isDone = (x: { id: number; done: boolean }) => ticks[x.id] ?? x.done
  const done = items.filter(isDone).length

  return (
    <section className="check" aria-label={t('checklist.title')}>
      <div className="check-head">
        <span className="label">{t('checklist.title')}</span>
        {items.length > 0 && <span className="check-n">{t('checklist.progress', { done, total: items.length })}</span>}
      </div>
      {items.length > 0 && (
        <div className="check-bar" aria-hidden><i style={{ width: `${(done / items.length) * 100}%` }} /></div>
      )}
      <ul>
        {items.map((it, i) => (
          <li key={it.id} className={isDone(it) ? 'done' : ''}>
            <label>
              <input type="checkbox" checked={isDone(it)} disabled={!s.can_check || busy === it.id}
                onChange={(e) => tick(it.id, e.target.checked)} />
              <span>{it.text}</span>
            </label>
            {s.can_check && (
              <span className="check-tools">
                <button type="button" className="ic" disabled={i === 0 || busy !== null} onClick={() => move(i, -1)} aria-label={t('checklist.up')} title={t('checklist.up')}>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M6 15l6-6 6 6" /></svg>
                </button>
                <button type="button" className="ic" disabled={i === items.length - 1 || busy !== null} onClick={() => move(i, 1)} aria-label={t('checklist.down')} title={t('checklist.down')}>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M6 9l6 6 6-6" /></svg>
                </button>
                <button type="button" className="ic" disabled={busy !== null} onClick={() => void call(it.id, `/${it.id}`, 'DELETE')} aria-label={t('checklist.remove')} title={t('checklist.remove')}>
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg>
                </button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {s.can_check && items.length < 50 && (
        <form className="check-add" onSubmit={add}>
          <input ref={input} value={text} maxLength={300} onChange={(e) => setText(e.target.value)} placeholder={t('checklist.addPh')} aria-label={t('checklist.add')} />
          <button type="submit" className="btn" disabled={!text.trim() || busy !== null}>{t('checklist.add')}</button>
        </form>
      )}
      {err !== null && <p className="error">{errorText(t, err)}</p>}
    </section>
  )
}

/** Short "☑ 2/5" for the small sticker on the board. */
export function CheckBadge({ done, total }: { done: number; total: number }) {
  const { t } = useTranslation()
  if (!total) return null
  return (
    <span className={`chk ${done === total ? 'all' : ''}`} title={t('checklist.progress', { done, total })}>
      <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden><rect x="3.5" y="3.5" width="17" height="17" rx="4" /><path d="M8 12.5l3 3 5-6" /></svg>
      {done}/{total}
    </span>
  )
}

export const RepeatIcon = ({ size = 12 }: { size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
    <path d="M17 2l3 3-3 3" /><path d="M4 11V9a4 4 0 0 1 4-4h12M7 22l-3-3 3-3" /><path d="M20 13v2a4 4 0 0 1-4 4H4" />
  </svg>
)
