import { useEffect, useState } from 'react'

const HOLD = 1500  // the logo is fully on screen
const FADE = 600   // then the page shows through

/**
 * The title screen of the intro, for about two seconds on every full page load (not on moves inside the app):
 * the lighthouse and the name, then a soft fade into the page, which loads underneath meanwhile.
 * Skipped with reduced motion; a click or a key ends it early.
 */
export default function Splash() {
  const [phase, setPhase] = useState<'in' | 'out' | 'done'>(() =>
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'done' : 'in')

  useEffect(() => {
    if (phase === 'done') return
    if (phase === 'out') {
      const t = setTimeout(() => setPhase('done'), FADE)
      return () => clearTimeout(t)
    }
    const t = setTimeout(() => setPhase('out'), HOLD)
    const skip = () => setPhase('out')
    window.addEventListener('keydown', skip)
    return () => { clearTimeout(t); window.removeEventListener('keydown', skip) }
  }, [phase])

  if (phase === 'done') return null
  return (
    <div className={`splash ${phase}`} aria-hidden onClick={() => setPhase('out')}>
      <div className="splash-mark">
        <img src="alexandria-planner-logo.svg" alt="" />
        <b>Alexandria Planner</b>
        <span>nothing gets lost</span>
      </div>
    </div>
  )
}
