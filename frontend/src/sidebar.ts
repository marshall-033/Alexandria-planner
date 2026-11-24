import { useSyncExternalStore } from 'react'

/** How the sidebar sits on a desktop screen, remembered per device (a narrow laptop and a wide monitor want
 *  different things): full width, icons only, or hidden at the left edge and sliding out on hover. */
export type SideMode = 'full' | 'compact' | 'auto'
export const SIDE_MODES: SideMode[] = ['full', 'compact', 'auto']

const KEY = 'planner.sidebar'
const EVENT = 'planner-sidebar'

function read(): SideMode {
  try {
    const v = localStorage.getItem(KEY)
    return v === 'compact' || v === 'auto' ? v : 'full'
  } catch {
    return 'full'  // private mode
  }
}

export function setSideMode(m: SideMode) {
  try { localStorage.setItem(KEY, m) } catch { /* private mode: still applies until reload */ }
  memo = m
  window.dispatchEvent(new Event(EVENT))
}

let memo: SideMode | null = null
const snapshot = () => (memo ??= read())
function subscribe(cb: () => void) {
  const onStorage = (e: StorageEvent) => { if (e.key === KEY) { memo = null; cb() } }  // another tab
  window.addEventListener(EVENT, cb)
  window.addEventListener('storage', onStorage)
  return () => { window.removeEventListener(EVENT, cb); window.removeEventListener('storage', onStorage) }
}

export function useSideMode(): SideMode {
  return useSyncExternalStore(subscribe, snapshot, () => 'full' as SideMode)
}
