import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, type Department, type User } from '../api'
import { weekdays } from '../dates'
import { findDate, stripDate } from '../quickdate'
import { errorText, useMe, useSolo } from '../session'
import { AiSuggest } from './Ai'
import { useHolidays } from '../holidays'
import {
  isoDate, ruleText, shortDate, uploadFile, useDirectory, useInvalidateStickers,
  type Freq, type Rule, type StickerDetail, type Template,
} from '../stickers'
import { FileIcon } from './StickerSheet'
import { RepeatIcon } from './Checklist'

const WEEK = ['1', '2', '3', '4', '5', '6', '7']

/** Local calendar arithmetic (never via UTC milliseconds: a date input value is a local day). */
function daysFromToday(n: number) {
  const d = new Date()
  return new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)
}
function daysUntil(iso: string) {
  const [y, m, d] = iso.split('-').map(Number)
  const now = new Date()
  return Math.round((Date.UTC(y, m - 1, d) - Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())) / 86_400_000)
}

// ISO weekday 1..7 (Monday first); own names for be/ka/kk, which Chrome's ICU lacks
const weekdayName = (iso: string, lang: string) => weekdays(lang)[Number(iso) - 1]

export default function Compose({ user, onClose, onCreated, initial }: { user: User; onClose: () => void; onCreated: (id: number | null) => void; initial?: { title: string; body: string; files: File[] } }) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const people = useDirectory()
  const depts = useQuery({ queryKey: ['departments'], queryFn: () => api<Department[]>('directory/departments'), staleTime: 60_000 })
  const templates = useQuery({ queryKey: ['templates'], queryFn: () => api<Template[]>('templates') })
  const qc = useQueryClient()
  const refresh = useInvalidateStickers()
  const solo = useSolo()
  const myDept = depts.data?.find((d) => d.id === user.department_id)
  const defaultTo = myDept?.manager_id && myDept.manager_id !== user.id ? myDept.manager_id : null

  const [title, setTitle] = useState(initial?.title ?? '')
  const [body, setBody] = useState(initial?.body ?? '')
  const [urgent, setUrgent] = useState(false)
  const [important, setImportant] = useState(false)
  const [deadline, setDeadline] = useState('')
  const [to, setTo] = useState<number | 'me' | null>(null) // null = department manager
  const [files, setFiles] = useState<File[]>(initial?.files ?? [])
  const [steps, setSteps] = useState<string[]>([])
  const [step, setStep] = useState('')
  const [freq, setFreq] = useState<Freq | ''>('')
  const [every, setEvery] = useState(1)
  const [days, setDays] = useState(() => String(((new Date().getDay() + 6) % 7) + 1))
  const [monthday, setMonthday] = useState(() => new Date().getDate())
  const [ignored, setIgnored] = useState<string | null>(null) // title for which the user dismissed the word date
  const [busy, setBusy] = useState(false)
  const aiOn = !!useMe().data?.ai
  const hol = useHolidays()
  const [err, setErr] = useState<unknown>(null)
  const [saved, setSaved] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  const target: number | 'me' = solo ? 'me' : to ?? defaultTo ?? 'me'
  const others = (people.data ?? []).filter((u) => u.id !== user.id)
  const managers = others.filter((u) => u.role === 'manager')
  const colleagues = others.filter((u) => u.role !== 'manager')
  const picked = typeof target === 'number' ? others.find((u) => u.id === target) : undefined
  const stand = picked?.away_now_until ? (people.data ?? []).find((u) => u.id === picked.away_deputy_id) : undefined

  // a deadline written in the title, offered only while the date field is empty
  const found = useMemo(() => (deadline || ignored === title ? null : findDate(title, lang)), [title, lang, deadline, ignored])
  const rule: Rule | null = freq ? { freq, every: freq === 'weekdays' ? 1 : every, weekdays: freq === 'weekly' ? days : '', monthday: freq === 'monthly' ? monthday : null } : null
  const ruleOk = !rule || (rule.freq !== 'weekly' || rule.weekdays.length > 0)

  const addStep = () => {
    const v = step.trim()
    if (v && steps.length < 50) setSteps([...steps, v])
    setStep('')
  }

  const applyTemplate = (id: string) => {
    const tp = templates.data?.find((x) => String(x.id) === id)
    if (!tp) return
    setTitle(tp.title)
    setBody(tp.body)
    setUrgent(tp.urgent)
    setImportant(tp.important)
    setSteps(tp.checklist)
    setDeadline(tp.deadline_days !== null ? isoDate(daysFromToday(tp.deadline_days)) : '')
    if (!solo) setTo(tp.personal ? 'me' : tp.recipient_id ?? null)
  }

  const saveTemplate = async () => {
    const name = window.prompt(t('template.namePrompt'), title.trim().slice(0, 80))
    if (!name || !name.trim()) return
    setErr(null)
    try {
      await api('templates', {
        body: {
          name: name.trim().slice(0, 80), title: (found ? stripDate(title, found) : title).trim(), body, urgent, important,
          personal: target === 'me', recipient_id: typeof target === 'number' ? target : null,
          checklist: steps, deadline_days: deadline ? Math.max(0, daysUntil(deadline)) : null,
        },
      })
      qc.invalidateQueries({ queryKey: ['templates'] })
      setSaved(true)
    } catch (x) {
      setErr(x)
    }
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    const finalTitle = found ? stripDate(title, found) || title : title
    const finalDeadline = deadline || (found ? isoDate(found.date) : '')
    const pending = step.trim() ? [...steps, step.trim()] : steps
    const payload = {
      title: finalTitle, body, urgent, important, deadline: finalDeadline || null,
      personal: target === 'me', recipient_ids: typeof target === 'number' ? [target] : [], checklist: pending,
    }
    try {
      let created: StickerDetail | null
      if (rule) {
        created = (await api<{ sticker: StickerDetail | null }>('repeats', { body: { ...payload, rule } })).sticker
      } else {
        created = await api<StickerDetail>('stickers', { body: payload })
      }
      if (created) for (const f of files) await uploadFile(created.id, f)
      refresh()
      onCreated(created ? created.id : null)
    } catch (x) {
      setErr(x)
      setBusy(false)
    }
  }

  return (
    <div className="scrim" onClick={onClose}>
      <div className="sheet narrow" role="dialog" aria-modal="true" aria-label={t('compose.heading')} onClick={(e) => e.stopPropagation()}>
        <form className="panel form" onSubmit={submit}>
          <div className="panel-top">
            <h2 style={{ margin: 0 }}>{t('compose.heading')}</h2>
            {(templates.data?.length ?? 0) > 0 && (
              <select className="tpl" aria-label={t('template.use')} value="" onChange={(e) => applyTemplate(e.target.value)}>
                <option value="">{t('template.use')}</option>
                {templates.data!.map((tp) => <option key={tp.id} value={tp.id}>{tp.name}</option>)}
              </select>
            )}
            <button type="button" className="close" onClick={onClose} aria-label={t('common.close')}>
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg>
            </button>
          </div>
          {!solo && <div className="field">
            <label htmlFor="c-to">{t('compose.to')}</label>
            <select id="c-to" value={String(target)}
              onChange={(e) => setTo(e.target.value === 'me' ? 'me' : Number(e.target.value))}>
              {managers.length > 0 && (
                <optgroup label={t('compose.managers')}>
                  {managers.map((u) => <option key={u.id} value={u.id}>{u.display_name}{u.id === defaultTo ? ` · ${t('compose.myManager')}` : ''}</option>)}
                </optgroup>
              )}
              {colleagues.length > 0 && (
                <optgroup label={t('compose.colleagues')}>
                  {colleagues.map((u) => <option key={u.id} value={u.id}>{u.display_name}</option>)}
                </optgroup>
              )}
              <option value="me">{t('compose.toMe')}</option>
            </select>
            {target === 'me' && <p className="hint">{t('compose.toMeHint')}</p>}
            {picked?.away_now_until && (
              <p className="hint away">
                {t('compose.away', { date: shortDate(picked.away_now_until, lang) })}
                {stand && stand.id !== user.id ? ` · ${t('compose.awayDeputy', { name: stand.display_name })}` : ''}
              </p>
            )}
          </div>}
          <div className="field">
            <label htmlFor="c-title">{t('compose.title')}</label>
            <input id="c-title" className="big" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} placeholder={t('compose.titlePh')} autoFocus />
            {found && (
              <p className="qdate">
                <span className="chip">{t('compose.wordDate', { date: shortDate(isoDate(found.date), lang) })}</span>
                <button type="button" className="linkish" onClick={() => setIgnored(title)}>{t('compose.wordDateNo')}</button>
              </p>
            )}
          </div>
          <div className="field">
            <label htmlFor="c-body">{t('compose.body')}</label>
            <textarea id="c-body" value={body} onChange={(e) => setBody(e.target.value)} placeholder={t('compose.bodyPh')} />
          </div>
          <div className="field">
            <label htmlFor="c-step">{t('checklist.title')}</label>
            {steps.length > 0 && (
              <ul className="steps-new">
                {steps.map((x, i) => (
                  <li key={`${i}-${x}`}>
                    <span>{x}</span>
                    <button type="button" className="ic" onClick={() => setSteps(steps.filter((_, j) => j !== i))} aria-label={t('checklist.remove')}>
                      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden><path d="M6 6l12 12M18 6L6 18" /></svg>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <div className="row">
              <input id="c-step" value={step} maxLength={300} placeholder={t('checklist.addPh')} onChange={(e) => setStep(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addStep() } }} />
              <button type="button" className="btn" onClick={addStep} disabled={!step.trim()}>{t('checklist.add')}</button>
            </div>
          </div>
          <div>
            <div className="label-row">
              <p className="label">{t(target === 'me' ? 'compose.selfEstimate' : 'compose.estimate')}</p>
              {aiOn && <AiSuggest title={title} body={body} onPick={(q, dl) => {
                setUrgent(q === 'do' || q === 'delegate'); setImportant(q === 'do' || q === 'plan')
                if (dl && !deadline) setDeadline(dl)
              }} />}
            </div>
            <div className="toggles">
              <button type="button" className={`tgl ${urgent ? 'on' : ''}`} aria-pressed={urgent} onClick={() => setUrgent(!urgent)}>{t('compose.urgent')}</button>
              <button type="button" className={`tgl ${important ? 'on' : ''}`} aria-pressed={important} onClick={() => setImportant(!important)}>{t('compose.important')}</button>
            </div>
            {target !== 'me' && <p className="hint">{t('compose.estimateHint')}</p>}
          </div>
          <div className="row">
            <div className="field">
              <label htmlFor="c-deadline">{t(rule ? 'repeat.deadline' : 'compose.deadline')}</label>
              <input id="c-deadline" type="date" value={deadline} min={isoDate(new Date())} onChange={(e) => setDeadline(e.target.value)} />
              {hol.get(deadline || (found ? isoDate(found.date) : '')) && <p className="hint hol">{t('holidays.onDeadline', { name: hol.get(deadline || (found ? isoDate(found.date) : '')) })}</p>}
            </div>
            <div className="field">
              <label>{t('compose.files')}</label>
              <button type="button" className="btn" onClick={() => input.current?.click()}><FileIcon />{files.length ? t('compose.nFiles', { count: files.length }) : t('sheet.attach')}</button>
              <input ref={input} type="file" multiple hidden onChange={(e) => setFiles(Array.from(e.target.files ?? []))} />
            </div>
          </div>
          <div className="field">
            <label htmlFor="c-repeat"><RepeatIcon size={13} /> {t('repeat.title')}</label>
            <div className="row">
              <select id="c-repeat" value={freq} onChange={(e) => setFreq(e.target.value as Freq | '')}>
                <option value="">{t('repeat.none')}</option>
                <option value="daily">{t('repeat.optDaily')}</option>
                <option value="weekdays">{t('repeat.weekdays')}</option>
                <option value="weekly">{t('repeat.optWeekly')}</option>
                <option value="monthly">{t('repeat.optMonthly')}</option>
              </select>
              {(freq === 'daily' || freq === 'weekly' || freq === 'monthly') && (
                <label className="every">
                  {t('repeat.every')}
                  <input type="number" min={1} max={12} value={every} onChange={(e) => setEvery(Math.min(12, Math.max(1, Number(e.target.value) || 1)))} />
                  {t(`repeat.unit.${freq}`, { count: every })}
                </label>
              )}
              {freq === 'monthly' && (
                <label className="every">
                  {t('repeat.onDay')}
                  <input type="number" min={1} max={31} value={monthday} onChange={(e) => setMonthday(Math.min(31, Math.max(1, Number(e.target.value) || 1)))} />
                </label>
              )}
            </div>
            {freq === 'weekly' && (
              <div className="toggles days" role="group" aria-label={t('repeat.optWeekly')}>
                {WEEK.map((d) => (
                  <button key={d} type="button" className={`tgl ${days.includes(d) ? 'on' : ''}`} aria-pressed={days.includes(d)}
                    onClick={() => setDays(days.includes(d) ? days.replace(d, '') : [...days, d].sort().join(''))}>{weekdayName(d, lang)}</button>
                ))}
              </div>
            )}
            {rule && ruleOk && <p className="hint">{ruleText(rule, t, lang)}. {t('repeat.hint')}</p>}
          </div>
          {err !== null && <p className="error">{errorText(t, err)}</p>}
          {saved && <p className="notice">{t('template.saved')}</p>}
          <div className="actions">
            <button type="submit" className="btn primary" disabled={busy || !title.trim() || !target || !ruleOk}>
              {t(rule ? 'repeat.create' : target === 'me' ? 'compose.add' : 'compose.send')}
            </button>
            <button type="button" className="btn" onClick={onClose}>{t('common.cancel')}</button>
            <span className="spacer" />
            <button type="button" className="linkish" disabled={!title.trim()} onClick={saveTemplate}>{t('template.save')}</button>
          </div>
        </form>
      </div>
    </div>
  )
}
