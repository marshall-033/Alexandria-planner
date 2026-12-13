import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

const SEEN = 'planner.intro'

/** Whether to open the first launch with the intro: once per browser, never with reduced motion. */
export function introWanted() {
  try {
    if (localStorage.getItem(SEEN)) return false
  } catch { /* private mode: show it */ }
  return !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}

/**
 * Game-style intro before the setup wizard: a title screen with a Start button
 * (the click lets the browser play sound), then a short film with the lighthouse.
 * onReveal fires when the film starts fading out, so the wizard can enter underneath.
 */
export default function Intro({ onReveal, onDone }: { onReveal: () => void; onDone: () => void }) {
  // the wizard starts in English, and so does its title screen
  const t = useTranslation().i18n.getFixedT('en')
  const [phase, setPhase] = useState<'title' | 'film' | 'out'>('title')
  const video = useRef<HTMLVideoElement>(null)
  const ended = useRef(false)

  const finish = () => {
    if (ended.current) return
    ended.current = true
    try { localStorage.setItem(SEEN, '1') } catch { /* private mode */ }
    video.current?.pause()
    setPhase('out')
    onReveal()
    setTimeout(onDone, 900)
  }
  const start = () => {
    const v = video.current
    if (!v) return finish()
    setPhase('film')
    v.currentTime = 0
    v.play().catch(() => { v.muted = true; v.play().catch(finish) })
    // watchdog: some machines have no audio output and the film never moves; retry muted, then give up
    setTimeout(() => {
      if (ended.current || v.currentTime > 0.2) return
      v.muted = true
      v.play().catch(finish)
      setTimeout(() => { if (!ended.current && v.currentTime < 0.2) finish() }, 2500)
    }, 2500)
    setTimeout(finish, ((v.duration || 13) + 4) * 1000)
  }

  // full screen: no reserved scrollbar strip while the intro is up
  useEffect(() => {
    const html = document.documentElement
    const old = html.style.scrollbarGutter
    html.style.scrollbarGutter = 'auto'
    html.style.overflow = 'hidden'
    return () => { html.style.scrollbarGutter = old; html.style.overflow = '' }
  }, [])

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') finish()
      else if ((e.key === 'Enter' || e.key === ' ') && phase === 'title') { e.preventDefault(); start() }
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  })

  return (
    <div className={`intro ${phase}`} role="dialog" aria-label="Alexandria Planner">
      <video ref={video} src="intro/intro.mp4" preload="auto" playsInline
        onEnded={finish} onError={() => phase !== 'title' && finish()} />
      <div className="intro-title">
        <img src="alexandria-planner-logo.svg" alt="" />
        <h1>Alexandria Planner</h1>
        <p>nothing gets lost</p>
        <button type="button" className="intro-start" onClick={start} autoFocus>
          <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden><path d="M8 5.5v13l10.5-6.5z" fill="currentColor" /></svg>
          {t('intro.start')}
        </button>
        <button type="button" className="intro-skip-link" onClick={finish}>{t('intro.skipIntro')}</button>
      </div>
      <button type="button" className="intro-skip" onClick={finish}>{t('intro.skip')} ›</button>
    </div>
  )
}
