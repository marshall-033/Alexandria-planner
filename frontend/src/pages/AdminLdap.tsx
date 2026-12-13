import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { api, ApiError, type Department } from '../api'
import { errorText } from '../session'

interface Cfg {
  enabled: boolean; url: string; starttls: boolean; verify_cert: boolean; bind_dn: string; has_password: boolean; base_dn: string
  user_filter: string; attr_first: string; attr_last: string; attr_mail: string; auto_create: boolean; department_id: number | null
}
const PRESETS = {
  ad: { user_filter: '(&(objectClass=user)(sAMAccountName={login}))', attr_first: 'givenName', attr_last: 'sn', attr_mail: 'mail' },
  openldap: { user_filter: '(&(objectClass=inetOrgPerson)(uid={login}))', attr_first: 'givenName', attr_last: 'sn', attr_mail: 'mail' },
}

/** Admin: people sign in with their work login and password from Active Directory or another LDAP directory. */
export default function AdminLdap() {
  const { t } = useTranslation()
  const qc = useQueryClient()
  const cfg = useQuery({ queryKey: ['admin', 'ldap'], queryFn: () => api<Cfg>('admin/ldap') })
  const depts = useQuery({ queryKey: ['admin', 'departments'], queryFn: () => api<Department[]>('admin/departments') })
  const [f, setF] = useState<Partial<Cfg> & { bind_password?: string; test_login?: string }>({})
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const c = cfg.data
  if (!c) return null
  const v = <K extends keyof Cfg>(k: K): Cfg[K] => (k in f ? (f as Cfg)[k] : c[k])
  const set = (patch: Partial<Cfg> & { bind_password?: string; test_login?: string }) => setF({ ...f, ...patch })
  const save = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setMsg(null)
    try {
      const body = { ...c, ...f, enabled: true, bind_password: f.bind_password || null, test_login: f.test_login || null }
      const r = await api<Cfg & { test: { found?: boolean; name?: string; disabled?: boolean } }>('admin/ldap', { method: 'PUT', body })
      const tt = r.test
      setMsg({ ok: true, text: f.test_login ? (tt.found ? t('ldap.okFound', { name: tt.name }) + (tt.disabled ? ` ${t('ldap.isDisabled')}` : '') : t('ldap.okNotFound')) : t('ldap.ok') })
      setF({})
      qc.invalidateQueries({ queryKey: ['admin', 'ldap'] })
    } catch (x) {
      const k = x instanceof ApiError ? x.keys[0] ?? '' : ''
      setMsg({ ok: false, text: k.startsWith('ldap.failed:') ? `${t('ldap.failed')} ${k.slice(12)}` : errorText(t, x) })
    } finally {
      setBusy(false)
    }
  }
  const off = async () => {
    await api('admin/ldap', { method: 'DELETE' })
    qc.invalidateQueries({ queryKey: ['admin', 'ldap'] })
    setMsg(null)
  }
  return (
    <div className="integ">
      <section className="card stack">
        <h2>{t('ldap.title')}</h2>
        <p className="muted">{t('ldap.hint')}</p>
        {c.enabled && <p className="small"><span className="dot ok" aria-hidden /> {t('ldap.on')}</p>}
        <form className="stack" onSubmit={save}>
          <div className="seg" role="group" aria-label={t('ldap.kind')}>
            {(['ad', 'openldap'] as const).map((k) => (
              <button key={k} type="button" className={v('user_filter') === PRESETS[k].user_filter ? 'on' : ''} onClick={() => set(PRESETS[k])}>{t(`ldap.preset.${k}`)}</button>
            ))}
          </div>
          <label className="field">{t('ldap.url')}<input required placeholder="ldaps://dc.example.local" value={v('url')} onChange={(e) => set({ url: e.target.value })} /></label>
          <div className="grid2">
            <label className="field">{t('ldap.bindDn')}<input placeholder="CN=planner,OU=Service,DC=example,DC=local" value={v('bind_dn')} onChange={(e) => set({ bind_dn: e.target.value })} /></label>
            <label className="field">{t('ldap.bindPassword')}<input type="password" autoComplete="new-password" placeholder={c.has_password ? '••••••••' : ''} value={f.bind_password ?? ''} onChange={(e) => set({ bind_password: e.target.value })} /></label>
          </div>
          <label className="field">{t('ldap.baseDn')}<input required placeholder="OU=Staff,DC=example,DC=local" value={v('base_dn')} onChange={(e) => set({ base_dn: e.target.value })} /></label>
          <details>
            <summary className="small">{t('ldap.more')}</summary>
            <div className="stack" style={{ marginTop: 10 }}>
              <label className="field">{t('ldap.filter')}<input value={v('user_filter')} onChange={(e) => set({ user_filter: e.target.value })} /></label>
              <div className="grid3">
                <label className="field">{t('ldap.attrFirst')}<input value={v('attr_first')} onChange={(e) => set({ attr_first: e.target.value })} /></label>
                <label className="field">{t('ldap.attrLast')}<input value={v('attr_last')} onChange={(e) => set({ attr_last: e.target.value })} /></label>
                <label className="field">{t('ldap.attrMail')}<input value={v('attr_mail')} onChange={(e) => set({ attr_mail: e.target.value })} /></label>
              </div>
              <label className="check"><input type="checkbox" checked={v('starttls')} onChange={(e) => set({ starttls: e.target.checked })} />{t('ldap.starttls')}</label>
              <label className="check"><input type="checkbox" checked={v('verify_cert')} onChange={(e) => set({ verify_cert: e.target.checked })} />{t('ldap.verify')}</label>
            </div>
          </details>
          <label className="check"><input type="checkbox" checked={v('auto_create')} onChange={(e) => set({ auto_create: e.target.checked })} />{t('ldap.autoCreate')}</label>
          {v('auto_create') && (
            <label className="field">{t('ldap.team')}
              <select value={v('department_id') ?? ''} onChange={(e) => set({ department_id: e.target.value ? Number(e.target.value) : null })}>
                <option value="">{t('ldap.noTeam')}</option>
                {(depts.data ?? []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </label>
          )}
          <label className="field">{t('ldap.testLogin')}<input placeholder="ivan.petrov" value={f.test_login ?? ''} onChange={(e) => set({ test_login: e.target.value })} /></label>
          {msg && <p className={msg.ok ? 'notice' : 'error'}>{msg.text}</p>}
          <div className="hook-act">
            <button className="btn primary" disabled={busy}>{t('ldap.save')}</button>
            {c.enabled && <button type="button" className="btn danger" onClick={off}>{t('ldap.off')}</button>}
          </div>
        </form>
      </section>
    </div>
  )
}
