import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { api } from '../api'
import { dateTime, intlLang } from '../dates'
import { errorText } from '../session'

type UpdateInfo = { version: string; url: string; published_at: string | null }
type UpdaterState = 'idle' | 'pending' | 'running' | 'done' | 'failed'
type UpdaterInfo = {
  available: boolean
  state: UpdaterState
  message: string
  finished_at: string | null
  version: string | null
  request_exists: boolean
}
type UpdatesOut = {
  enabled: boolean
  current: string
  checked_at: string | null
  stable_update: UpdateInfo | null
  beta_update: UpdateInfo | null
  updater: UpdaterInfo
}
type ApplyOut = { accepted: boolean; id: string; target: Kind; version: string }

type Kind = 'stable' | 'beta'
const applying = (s: UpdaterState) => s === 'pending' || s === 'running'

const pick = (d: UpdatesOut) => (
  [
    d.stable_update ? { kind: 'stable' as Kind, ...d.stable_update } : null,
    d.beta_update ? { kind: 'beta' as Kind, ...d.beta_update } : null,
  ].filter((x): x is { kind: Kind } & UpdateInfo => !!x)
)

export default function AdminUpdateNotice({ compact = false }: { compact?: boolean }) {
  const { t, i18n } = useTranslation()
  const qc = useQueryClient()
  const [err, setErr] = useState('')
  const [confirming, setConfirming] = useState<Kind | null>(null)
  const [waitVersion, setWaitVersion] = useState<string | null>(null)
  const [doneVersion, setDoneVersion] = useState<string | null>(null)
  const q = useQuery({
    queryKey: ['admin', 'updates'],
    queryFn: () => api<UpdatesOut>('admin/updates'),
    refetchInterval: (x) => (waitVersion || applying((x.state.data as UpdatesOut | undefined)?.updater.state ?? 'idle') ? 3000 : false),
    retry: false,
  })
  const check = useMutation({
    mutationFn: () => api<UpdatesOut>('admin/updates/check', { method: 'POST' }),
    onSuccess: (data) => {
      setErr('')
      qc.setQueryData(['admin', 'updates'], data)
    },
    onError: (e) => setErr(errorText(t, e)),
  })
  const apply = useMutation({
    mutationFn: (target: Kind) => api<ApplyOut>('admin/updates/apply', { body: { target } }),
    onSuccess: (data, target) => {
      setErr('')
      setConfirming(null)
      setDoneVersion(null)
      if (target === 'stable') setWaitVersion(data.version)
      qc.invalidateQueries({ queryKey: ['admin', 'updates'] })
    },
    onError: (e) => setErr(errorText(t, e)),
  })

  useEffect(() => {
    if (!waitVersion) return
    let closed = false
    const tick = async () => {
      try {
        const h = await api<{ ok: boolean; version: string }>('health')
        if (!closed && h.ok && h.version === waitVersion) {
          setDoneVersion(h.version)
          setWaitVersion(null)
          qc.invalidateQueries({ queryKey: ['admin', 'updates'] })
        }
      } catch {
        // stable app may restart for a short period, keep polling silently
      }
    }
    void tick()
    const id = window.setInterval(() => { void tick() }, 3000)
    return () => {
      closed = true
      window.clearInterval(id)
    }
  }, [waitVersion, qc])

  const d = q.data
  if (!d) return null
  const list = pick(d)
  const busy = apply.isPending || applying(d.updater.state) || !!waitVersion

  if (compact) {
    if (!d.enabled || list.length === 0) return null
    return (
      <div className="update-compact">
        <span>{list.map((u) => `${t('ch.available', { version: `v${u.version}` })}${u.kind === 'beta' ? ` (${t('ch.betaMark')})` : ''}`).join(' · ')}</span>
        <Link to="/admin/updates">{t('ch.openUpdates')}</Link>
      </div>
    )
  }

  if (!d.enabled) return <p className="card muted small">{t('ch.updatesOff')}</p>
  return (
    <div className="update-wrap">
      {list.length > 0 && (
        <div className="card update-card">
          {list.map((u) => (
            <div key={`${u.kind}-${u.version}`} className="update-row">
              <p><b>{t('ch.available', { version: `v${u.version}` })}{u.kind === 'beta' ? ` (${t('ch.betaMark')})` : ''}</b>{' '}<a href={u.url} target="_blank" rel="noopener noreferrer">{t('ch.releaseNotes')}</a></p>
              <p className="hint">{t(u.kind === 'beta' ? 'ch.updateHintBeta' : 'ch.updateHintStable')}</p>
              {d.updater.available && (
                confirming === u.kind ? (
                  <div className="row update-confirm">
                    <span className="small">{t('ch.updateConfirmInline')}</span>
                    <button type="button" className="btn danger" disabled={busy} onClick={() => apply.mutate(u.kind)}>{t('ch.updateConfirmYes')}</button>
                    <button type="button" className="ghost" disabled={busy} onClick={() => setConfirming(null)}>{t('common.cancel')}</button>
                  </div>
                ) : (
                  <div className="row">
                    <button type="button" className="btn" disabled={busy} onClick={() => setConfirming(u.kind)}>{t('ch.updateNow')}</button>
                  </div>
                )
              )}
            </div>
          ))}
          {applying(d.updater.state) && (
            <p className="hint row update-progress"><span className="soft-spinner" aria-hidden />{t(`ch.updateState.${d.updater.state}`)}</p>
          )}
          {!!doneVersion && (
            <div className="row update-done">
              <b>{t('ch.updatedTo', { version: `v${doneVersion}` })}</b>
              <span className="spacer" />
              <button type="button" className="btn" onClick={() => window.location.reload()}>{t('ch.reload')}</button>
            </div>
          )}
          {!doneVersion && !waitVersion && d.updater.state === 'done' && d.updater.version && (
            <p className="hint"><b>{t('ch.updatedTo', { version: `v${d.updater.version}` })}</b></p>
          )}
          {d.updater.state === 'failed' && d.updater.message && (
            <>
              <p className="hint">{t('ch.updateFailed')}</p>
              <pre className="muted small update-log">{d.updater.message}</pre>
            </>
          )}
        </div>
      )}
      <div className="card stack update-status">
      {!d.updater.available && <p className="muted small">{t('ch.updaterHintOff')}</p>}
      <div className="row">
        <span className="muted small">
          {d.checked_at ? t('ch.lastChecked', { time: dateTime(d.checked_at, intlLang(i18n.language)) }) : t('ch.neverChecked')}
        </span>
        <span className="spacer" />
        <button type="button" className="btn" onClick={() => check.mutate()} disabled={check.isPending || busy}>{t(check.isPending ? 'ch.checking' : 'ch.checkNow')}</button>
      </div>
      </div>
      {err && <p className="error">{err}</p>}
    </div>
  )
}
