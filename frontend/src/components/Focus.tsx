import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { shortDate, type StickerSummary } from '../stickers'
import { CheckBadge } from './Checklist'

/**
 * Focus mode: only what is urgent and important for me, and a 25/5 minute timer.
 *
 * The timer stores its end time, not a countdown, so it survives a reload, a sleeping laptop or a closed tab
 * (localStorage, per device). When a period ends the tab title and a soft chime tell about it even in the background.
 */
const KEY = 'planner.focus'
const WORK = 25 * 60_000
const BREAK = 5 * 60_000

type Timer = { phase: 'work' | 'break'; endsAt: number | null; left: number }

function load(): Timer {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) || '')
    if (v && (v.phase === 'work' || v.phase === 'break') && typeof v.left === 'number') return v
  } catch { /* nothing saved */ }
  return { phase: 'work', endsAt: null, left: WORK }
}

function chime() {
  try {
    const ctx = new AudioContext()
    const o = ctx.createOscillator()
    const g = ctx.createGain()
    o.frequency.value = 660
    g.gain.setValueAtTime(0.0001, ctx.currentTime)
    g.gain.exponentialRampToValueAtTime(0.15, ctx.currentTime + 0.05)
    g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 1.2)
    o.connect(g).connect(ctx.destination)
    o.start()
    o.stop(ctx.currentTime + 1.25)
  } catch { /* no audio: the title still changes */ }
}

const mmss = (ms: number) => {
  const s = Math.max(0, Math.ceil(ms / 1000))
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}

export default function Focus({ items, onOpen, onClose }: { items: StickerSummary[]; onOpen: (id: number) => void; onClose: () => void }) {
  const { t, i18n } = useTranslation()
  const [timer, setTimer] = useState<Timer>(load)
  const [now, setNow] = useState(() => Date.now())
  const left = timer.endsAt ? timer.endsAt - now : timer.left
  const running = timer.endsAt !== null

  useEffect(() => { localStorage.setItem(KEY, JSON.stringify(timer)) }, [timer])
  useEffect(() => {
    if (!running) return
    const id = window.setInterval(() => setNow(Date.now()), 500)
    return () => clearInterval(id)
  }, [running])
  useEffect(() => {
    if (!running || left > 0) return
    const next = timer.phase === 'work' ? 'break' : 'work'
    chime()
    setTimer({ phase: next, endsAt: null, left: next === 'work' ? WORK : BREAK })
  }, [left, running, timer.phase])
  const title = useRef(document.title)
  useEffect(() => {
    document.title = running ? `${mmss(left)} · ${t(`focus.${timer.phase}`)}` : title.current
  }, [left, running, timer.phase, t])
  useEffect(() => { const original = title.current; return () => { document.title = original } }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('.sheet')) onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const start = () => setTimer({ ...timer, endsAt: Date.now() + timer.left })
  const pause = () => setTimer({ ...timer, endsAt: null, left: Math.max(0, left) })
  const reset = () => setTimer({ phase: 'work', endsAt: null, left: WORK })
  const total = timer.phase === 'work' ? WORK : BREAK
  const c = 2 * Math.PI * 88

  return (
    <div className="focus" role="dialog" aria-modal="true" aria-label={t('focus.title')}>
      <div className="focus-in">
        <div className="focus-head">
          <h2>{t('focus.title')}</h2>
          <button type="button" className="btn" onClick={onClose}>{t('focus.exit')}</button>
        </div>
        <div className="focus-grid">
          <div className="focus-timer">
            <svg width="200" height="200" viewBox="0 0 200 200" aria-hidden>
              <circle className="ring-bg" cx="100" cy="100" r="88" fill="none" strokeWidth="10" />
              <circle className={`ring-v ${timer.phase}`} cx="100" cy="100" r="88" fill="none" strokeWidth="10" strokeLinecap="round"
                strokeDasharray={`${(Math.max(0, left) / total) * c} ${c}`} transform="rotate(-90 100 100)" />
            </svg>
            <div className="focus-time" aria-live="polite">
              <b>{mmss(left)}</b>
              <span>{t(`focus.${timer.phase}`)}</span>
            </div>
            <div className="actions">
              {running
                ? <button type="button" className="btn" onClick={pause}>{t('focus.pause')}</button>
                : <button type="button" className="btn primary" onClick={start}>{t(left < total ? 'focus.resume' : timer.phase === 'break' ? 'focus.startBreak' : 'focus.start')}</button>}
              <button type="button" className="btn" onClick={reset} disabled={!running && timer.phase === 'work' && left === WORK}>{t('focus.reset')}</button>
            </div>
          </div>
          <div className="focus-list">
            <p className="label">{t('focus.listTitle', { count: items.length })}</p>
            {!items.length && <p className="muted">{t('focus.empty')}</p>}
            <ul>
              {items.map((s) => (
                <li key={s.id}>
                  <button type="button" className="focus-item" onClick={() => onOpen(s.id)}>
                    <span className="ft">{s.title}</span>
                    <span className="fm">
                      <CheckBadge done={s.checklist_done} total={s.checklist_total} />
                      {s.deadline && <span className={s.overdue ? 'due late' : 'due'}>{shortDate(s.deadline, i18n.language)}</span>}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </div>
        <p className="hint">{t('focus.hint')}</p>
      </div>
    </div>
  )
}
