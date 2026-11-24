import { useEffect, useRef, useState, type PointerEvent as RPointerEvent } from 'react'
import { createPortal } from 'react-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { ApiError, type User } from '../api'
import { errorText } from '../session'
import { avaStyle, avaText } from '../stickers'

const OUT = 256    // size of the saved square picture
const VIEW = 240   // size of the circle in the dialog

async function send(method: 'PUT' | 'DELETE', blob?: Blob): Promise<User> {
  let body: FormData | undefined
  if (blob) {
    body = new FormData()
    body.append('file', blob, blob.type === 'image/webp' ? 'avatar.webp' : 'avatar.jpg')
  }
  const res = await fetch('api/profile/avatar', { method, body, credentials: 'same-origin' })
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? null)
  return data as User
}

/** The photo is cropped and shrunk here, in the browser: the server only ever stores a small square picture. */
function toBlob(img: HTMLImageElement, zoom: number, off: { x: number; y: number }): Promise<Blob | null> {
  const c = document.createElement('canvas')
  c.width = c.height = OUT
  const g = c.getContext('2d')!
  const base = OUT / Math.min(img.naturalWidth, img.naturalHeight)
  const s = base * zoom
  const k = OUT / VIEW
  g.imageSmoothingQuality = 'high'
  g.drawImage(img, OUT / 2 - (img.naturalWidth * s) / 2 + off.x * k, OUT / 2 - (img.naturalHeight * s) / 2 + off.y * k, img.naturalWidth * s, img.naturalHeight * s)
  return new Promise((done) => c.toBlob((b) => {
    if (b && b.type === 'image/webp') done(b)
    else c.toBlob(done, 'image/jpeg', 0.88)  // Safari cannot write WebP
  }, 'image/webp', 0.86))
}

export default function AvatarEditor({ user }: { user: User }) {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const input = useRef<HTMLInputElement>(null)
  const [img, setImg] = useState<HTMLImageElement | null>(null)
  const [zoom, setZoom] = useState(1)
  const [off, setOff] = useState({ x: 0, y: 0 })
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const drag = useRef<{ x: number; y: number; ox: number; oy: number } | null>(null)

  useEffect(() => () => { if (img) URL.revokeObjectURL(img.src) }, [img])

  // keep the picture covering the whole circle whatever the zoom
  const clamp = (o: { x: number; y: number }, z = zoom) => {
    if (!img) return o
    const s = (VIEW / Math.min(img.naturalWidth, img.naturalHeight)) * z
    const mx = Math.max(0, (img.naturalWidth * s - VIEW) / 2)
    const my = Math.max(0, (img.naturalHeight * s - VIEW) / 2)
    return { x: Math.min(mx, Math.max(-mx, o.x)), y: Math.min(my, Math.max(-my, o.y)) }
  }

  const pick = (f: File | undefined) => {
    setErr('')
    if (!f) return
    if (!f.type.startsWith('image/')) { setErr(t('avatar.bad_type')); return }
    const i = new Image()
    i.onload = () => { setZoom(1); setOff({ x: 0, y: 0 }); setImg(i) }
    i.onerror = () => setErr(t('avatar.bad_type'))
    i.src = URL.createObjectURL(f)
  }

  const done = async (fn: () => Promise<User>) => {
    setBusy(true)
    setErr('')
    try {
      const u = await fn()
      qc.setQueryData(['me'], (m: { user: User } | undefined) => (m ? { ...m, user: u } : m))
      await qc.invalidateQueries()
      setImg(null)
    } catch (x) {
      setErr(errorText(t, x))
    } finally {
      setBusy(false)
    }
  }
  const save = () => img && done(async () => {
    const b = await toBlob(img, zoom, off)
    if (!b) throw new ApiError(415, 'avatar.bad_type')
    return send('PUT', b)
  })

  const down = (e: RPointerEvent) => { (e.target as Element).setPointerCapture(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, ox: off.x, oy: off.y } }
  const move = (e: RPointerEvent) => {
    const d = drag.current
    if (d) setOff(clamp({ x: d.ox + e.clientX - d.x, y: d.oy + e.clientY - d.y }))
  }

  const s = img ? (VIEW / Math.min(img.naturalWidth, img.naturalHeight)) * zoom : 1
  return (
    <>
      <button type="button" className="avatar big ava-edit" style={avaStyle(user)} onClick={() => input.current?.click()}
        aria-label={t('avatar.change')} title={t('avatar.change')}>
        {avaText(user)}
        <span className="ava-cam" aria-hidden>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></svg>
        </span>
      </button>
      <input ref={input} type="file" accept="image/*" hidden onChange={(e) => { pick(e.target.files?.[0]); e.target.value = '' }} />
      {user.avatar_rev ? <button type="button" className="linkish ava-remove" disabled={busy} onClick={() => done(() => send('DELETE'))}>{t('avatar.remove')}</button> : null}
      {err && !img && <p className="error">{err}</p>}
      {img && createPortal(
        <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && !busy && setImg(null)}>
          <div className="card modal stack ava-dialog" role="dialog" aria-modal aria-labelledby="ava-title">
            <h2 id="ava-title">{t('avatar.title')}</h2>
            <div className="ava-crop" onPointerDown={down} onPointerMove={move} onPointerUp={() => { drag.current = null }} onPointerCancel={() => { drag.current = null }}
              onWheel={(e) => { const z = Math.min(4, Math.max(1, zoom * (e.deltaY < 0 ? 1.08 : 1 / 1.08))); setZoom(z); setOff((o) => clamp(o, z)) }}>
              <img src={img.src} alt="" draggable={false}
                style={{ width: img.naturalWidth * s, height: img.naturalHeight * s, transform: `translate(calc(-50% + ${off.x}px), calc(-50% + ${off.y}px))` }} />
            </div>
            <label className="field ava-zoom">{t('avatar.zoom')}
              <input type="range" min={1} max={4} step={0.01} value={zoom} onChange={(e) => { const z = Number(e.target.value); setZoom(z); setOff((o) => clamp(o, z)) }} />
            </label>
            <p className="hint">{t('avatar.hint')}</p>
            {err && <p className="error">{err}</p>}
            <div className="row">
              <button type="button" className="ghost" onClick={() => input.current?.click()} disabled={busy}>{t('avatar.other')}</button>
              <span className="spacer" />
              <button type="button" className="ghost" onClick={() => setImg(null)} disabled={busy}>{t('common.cancel')}</button>
              <button type="button" className="primary" onClick={save} disabled={busy}>{t('common.save')}</button>
            </div>
          </div>
        </div>,
        document.body,
      )}
    </>
  )
}
