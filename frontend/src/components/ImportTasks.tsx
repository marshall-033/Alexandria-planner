import { useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiError } from '../api'
import { errorText } from '../session'
import { shortDate, useInvalidateStickers } from '../stickers'

interface Preview { kind: string; count: number; sample: { title: string; quadrant: string; deadline: string | null }[] }

async function send(file: File, dry: boolean): Promise<Preview> {
  const res = await fetch(`api/import${dry ? '?dry=true' : ''}`, { method: 'POST', body: file, credentials: 'same-origin' })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new ApiError(res.status, data.detail)
  return data
}

/** Profile: move tasks over from Trello, Todoist or a spreadsheet. Shows what will come in before doing it. */
export default function ImportTasks() {
  const { t, i18n } = useTranslation()
  const refresh = useInvalidateStickers()
  const input = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [pre, setPre] = useState<Preview | null>(null)
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)

  const pick = async (f: File | undefined) => {
    setPre(null); setMsg(null); setFile(f ?? null)
    if (!f) return
    try { setPre(await send(f, true)) } catch (e) { setMsg({ ok: false, text: errorText(t, e) }) }
  }
  const go = async () => {
    if (!file) return
    setBusy(true)
    try {
      const r = await send(file, false)
      refresh()
      setMsg({ ok: true, text: t('import.done', { count: r.count }) })
      setPre(null); setFile(null)
    } catch (e) {
      setMsg({ ok: false, text: errorText(t, e) })
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="stack">
      <input ref={input} type="file" className="sr" accept=".json,.csv,.tsv,.txt" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = '' }} />
      <div><button type="button" className="btn" onClick={() => input.current?.click()}>{file ? file.name : t('import.pick')}</button></div>
      {pre && (
        <div className="imp-pre">
          <b>{t(`import.kind.${pre.kind}`)} · {t('import.count', { count: pre.count })}</b>
          <ul>
            {pre.sample.map((s, i) => (
              <li key={i}><span>{s.title}</span><small>{t(`quadrant.short.${s.quadrant}`)}{s.deadline ? ` · ${shortDate(s.deadline, i18n.language)}` : ''}</small></li>
            ))}
            {pre.count > pre.sample.length && <li className="muted">…</li>}
          </ul>
          <div><button type="button" className="btn primary" disabled={busy} onClick={go}>{t('import.go', { count: pre.count })}</button></div>
        </div>
      )}
      {msg && <p className={msg.ok ? 'notice' : 'error'}>{msg.text}</p>}
    </div>
  )
}
