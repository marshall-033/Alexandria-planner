import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'

/** Photos of the Caucasus for the Emerald theme, one per day. Credits are required by the licences
 *  (CC BY / CC BY-SA) and are shown in the corner; the full list is in public/wallpapers/CREDITS.md. */
const WALLPAPERS = [
  { key: 'hodz', place: { ru: 'Каньон реки Ходзь, Западный Кавказ', en: 'Khodz River canyon, Western Caucasus' }, author: 'Vyacheslav Argenberg', license: 'CC BY 4.0', url: 'https://commons.wikimedia.org/wiki/File:Мистический_каньон_реки_Ходзь,_парк_Тхач,_Западный_Кавказ.jpg' },
  { key: 'dombay', place: { ru: 'Главный Кавказский хребет, Домбай', en: 'Greater Caucasus Range, Dombay' }, author: 'Vyacheslav Argenberg', license: 'CC BY 4.0', url: 'https://commons.wikimedia.org/wiki/File:Greater_Caucasus_Range,_Caucasus_Mountains,_Dombay,_Karachay-Cherkessia.jpg' },
  { key: 'arkhyz-sunset', place: { ru: 'Архызский заказник', en: 'Arkhyz nature reserve' }, author: 'Илья Бунин', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Два_брата.jpg' },
  { key: 'elbrus', place: { ru: 'Эльбрус с севера', en: 'Elbrus from the north' }, author: 'Lev Kalmykov', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Эльбрус_с_севера.jpg' },
  { key: 'acheshbok', place: { ru: 'Перевал Ачешбок, Адыгея', en: 'Acheshbok pass, Adygea' }, author: 'Vyacheslav Argenberg', license: 'CC BY 4.0', url: 'https://commons.wikimedia.org/wiki/File:Перевал_Ачешбок_с_юга,_Адыгея,_Acheshbok,_Adygea,_Western_Caucasus.jpg' },
  { key: 'waterfall', place: { ru: 'Водопад в предгорьях Большого Кавказа', en: 'Waterfall in the Greater Caucasus foothills' }, author: 'Matti Blume', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Nature,_Oguz_(_1090525).jpg' },
  { key: 'plateau-storm', place: { ru: 'Приэльбрусье перед грозой', en: 'Elbrus region before a storm' }, author: 'NiaPol', license: 'CC BY-SA 4.0', url: 'https://commons.wikimedia.org/wiki/File:Elbrus_region_Приэльбрусье.jpg' },
]

/** The photo changes at 5:00 local time: late in the evening the picture stays, in the morning it is new. */
const SWITCH_HOUR = 5
const FADE_MS = 2500

function wallpaperIndex(now = new Date()): number {
  const d = new Date(now.getTime() - SWITCH_HOUR * 3600_000)
  const day = Math.floor(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 86_400_000)
  return ((day % WALLPAPERS.length) + WALLPAPERS.length) % WALLPAPERS.length
}

function msToNextSwitch(now = new Date()): number {
  const next = new Date(now)
  next.setHours(SWITCH_HOUR, 0, 5, 0)
  if (next <= now) next.setDate(next.getDate() + 1)
  return next.getTime() - now.getTime()
}

const src = (i: number) => `wallpapers/${WALLPAPERS[i].key}.webp`

function preload(i: number): Promise<void> {
  return new Promise((resolve) => {
    const img = new Image()
    img.onload = img.onerror = () => resolve()
    img.src = src(i)
  })
}

/** Two stacked layers: the new photo loads in the back layer, then cross-fades over the old one. */
export default function Wallpaper() {
  const { i18n, t } = useTranslation()
  const [layers, setLayers] = useState<{ a: number | null; b: number | null; top: 'a' | 'b' }>({ a: null, b: null, top: 'a' })
  const current = useRef<number | null>(null)

  useEffect(() => {
    let alive = true
    let timer = 0
    const show = async (i: number) => {
      if (current.current === i) return
      await preload(i)
      if (!alive) return
      current.current = i
      setLayers((l) => (l.top === 'a' ? { ...l, b: i, top: 'b' } : { ...l, a: i, top: 'a' }))
    }
    const schedule = () => {
      timer = window.setTimeout(() => { void show(wallpaperIndex()); schedule() }, msToNextSwitch())
    }
    void show(wallpaperIndex())
    schedule()
    // a laptop that slept through 5:00 gets the new photo as soon as the tab is visible again
    const onVisible = () => { if (document.visibilityState === 'visible') void show(wallpaperIndex()) }
    document.addEventListener('visibilitychange', onVisible)
    return () => { alive = false; clearTimeout(timer); document.removeEventListener('visibilitychange', onVisible) }
  }, [])

  const i = layers.top === 'a' ? layers.a : layers.b
  const w = i === null ? null : WALLPAPERS[i]
  const place = w ? (i18n.language.startsWith('ru') ? w.place.ru : w.place.en) : ''
  const layer = (name: 'a' | 'b') => {
    const n = layers[name]
    return <div className={`wp-layer ${layers.top === name ? 'on' : ''}`} style={{ backgroundImage: n === null ? undefined : `url("${src(n)}")`, transitionDuration: `${FADE_MS}ms` }} />
  }
  return (
    <>
      <div className="wallpaper" aria-hidden>{layer('a')}{layer('b')}</div>
      {w && (
        <a className="wp-credit" href={w.url} target="_blank" rel="noreferrer" title={t('wallpaper.credit')}>
          {place} · {w.author} · {w.license}
        </a>
      )}
    </>
  )
}
