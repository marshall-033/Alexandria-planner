import { guideHref } from '../i18n'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, type Me } from '../api'
import { useSolo } from '../session'
import type { StickerSummary } from '../stickers'

type Item = { key: string; label: string; hint?: string; run: () => void }

/**
 * Ctrl+K (⌘K): one box to jump anywhere, start any action, or find any sticker by words or number.
 * ↑/↓ choose, Enter runs, Esc closes.
 */
export default function Palette({ me }: { me: Me }) {
  const { t } = useTranslation()
  const nav = useNavigate()
  const solo = useSolo()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLUListElement>(null)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'k' || e.key.toLowerCase() === 'л')) {
        e.preventDefault()
        setOpen((v) => !v)
      }
    }
    window.addEventListener('keydown', onKey)
    const onOpen = () => setOpen(true)
    window.addEventListener('planner:palette', onOpen)
    return () => { window.removeEventListener('keydown', onKey); window.removeEventListener('planner:palette', onOpen) }
  }, [])
  useEffect(() => { if (open) { setQ(''); setSel(0); setTimeout(() => input.current?.focus(), 0) } }, [open])

  const term = q.trim()
  const found = useQuery({
    queryKey: ['search', term], enabled: open && term.length >= 2, staleTime: 10_000,
    queryFn: () => api<StickerSummary[]>(`search?q=${encodeURIComponent(term)}`),
  })

  const go = (to: string) => () => { setOpen(false); nav(to) }
  const commands: Item[] = useMemo(() => [
    { key: 'new', label: t('palette.new'), hint: 'N', run: go('/?new=1') },
    { key: 'review', label: t('review.title'), run: go('/?review=1') },
    { key: 'board', label: t('nav.board'), run: go('/') },
    ...(solo ? [] : [{ key: 'sent', label: t('nav.sent'), run: go('/sent') }, { key: 'stats', label: t('nav.stats'), run: go('/stats') }]),
    { key: 'archive', label: t('nav.archive'), run: go('/archive') },
    { key: 'profile', label: t('nav.profile'), run: go('/profile') },
    ...(me.user.is_admin ? [
      { key: 'admin', label: t('nav.admin'), run: go('/admin') },
      { key: 'integ', label: `${t('nav.admin')} · ${t('integ.tab')}`, run: go('/admin/integrations') },
      { key: 'backup', label: `${t('nav.admin')} · ${t('backup.tab')}`, run: go('/admin/backup') },
    ] : []),
    { key: 'guide', label: t('profile.guide'), run: () => { setOpen(false); window.open(guideHref(document.documentElement.lang), '_blank') } },
  // eslint-disable-next-line react-hooks/exhaustive-deps
  ], [t, solo, me.user.is_admin])

  const low = term.toLowerCase()
  const items: Item[] = [
    ...commands.filter((c) => !low || c.label.toLowerCase().includes(low)),
    ...(term.length >= 2 ? (found.data ?? []).map((s) => ({
      key: `s${s.id}`, label: s.title, hint: `№${s.id}`, run: go(`/?s=${s.id}`),
    })) : []),
  ]
  useEffect(() => { setSel(0) }, [term])
  useEffect(() => { listRef.current?.querySelector('.on')?.scrollIntoView({ block: 'nearest' }) }, [sel])

  if (!open) return null
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setSel((s) => Math.min(items.length - 1, s + 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setSel((s) => Math.max(0, s - 1)) }
    else if (e.key === 'Enter') { e.preventDefault(); items[sel]?.run() }
    else if (e.key === 'Escape') setOpen(false)
  }
  const nCommands = commands.filter((c) => !low || c.label.toLowerCase().includes(low)).length
  return (
    <div className="scrim palette-scrim" onClick={() => setOpen(false)}>
      <div className="palette" role="dialog" aria-modal="true" aria-label={t('palette.title')} onClick={(e) => e.stopPropagation()}>
        <div className="pal-in">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></svg>
          <input ref={input} value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={onKey} placeholder={t('palette.placeholder')}
            role="combobox" aria-expanded="true" aria-controls="pal-list" aria-activedescendant={items[sel] ? `pal-${items[sel].key}` : undefined} />
          <kbd>Esc</kbd>
        </div>
        <ul id="pal-list" ref={listRef} role="listbox">
          {items.map((it, i) => (
            <li key={it.key}>
              {i === nCommands && <div className="pal-sec">{t('palette.stickers')}</div>}
              <button id={`pal-${it.key}`} type="button" role="option" aria-selected={i === sel} className={i === sel ? 'on' : ''}
                onMouseEnter={() => setSel(i)} onClick={it.run}>
                <span>{it.label}</span>{it.hint && <small>{it.hint}</small>}
              </button>
            </li>
          ))}
          {term.length >= 2 && found.isFetched && !found.data?.length && <li className="pal-empty">{t('palette.nothing')}</li>}
        </ul>
      </div>
    </div>
  )
}
