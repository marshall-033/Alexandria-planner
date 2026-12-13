import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useQueryClient } from '@tanstack/react-query'
import { ApiError } from '../api'
import { errorText } from '../session'

/** Admin: download everything as one file, or put a saved file back. */
export default function AdminBackup() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const file = useRef<HTMLInputElement>(null)
  const [picked, setPicked] = useState<File | null>(null)
  const [sure, setSure] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)

  const restore = async () => {
    if (!picked) return
    setBusy(true); setMsg(null)
    try {
      const res = await fetch('api/admin/restore', { method: 'POST', body: picked, credentials: 'same-origin', headers: { 'Content-Type': 'application/zip' } })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new ApiError(res.status, data.detail)
      setMsg({ ok: true, text: t('backup.restored') })
      setTimeout(() => { qc.clear(); location.reload() }, 1800)
    } catch (e) {
      setMsg({ ok: false, text: errorText(t, e) })
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="integ">
      <section className="card stack">
        <h2>{t('backup.save')}</h2>
        <p className="muted">{t('backup.saveHint')}</p>
        <div><a className="btn primary" href="api/admin/backup" download>{t('backup.download')}</a></div>
      </section>
      <section className="card stack">
        <h2>{t('backup.restore')}</h2>
        <p className="muted">{t('backup.restoreHint')}</p>
        <input ref={file} type="file" accept=".zip,application/zip" className="sr" onChange={(e) => { setPicked(e.target.files?.[0] ?? null); setSure(false); setMsg(null) }} />
        <div className="hook-act">
          <button type="button" className="btn" onClick={() => file.current?.click()}>{picked ? picked.name : t('backup.pick')}</button>
        </div>
        {picked && (
          <>
            <label className="check"><input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />{t('backup.sure')}</label>
            <div><button type="button" className="btn danger" disabled={!sure || busy} onClick={restore}>{busy ? t('backup.working') : t('backup.restoreBtn')}</button></div>
          </>
        )}
        {msg && <p className={msg.ok ? 'notice' : 'error'}>{msg.text}</p>}
      </section>
    </div>
  )
}
