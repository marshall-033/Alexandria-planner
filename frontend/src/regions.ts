// Where the installation is used. Chosen first in the setup wizard, changeable in Admin → Mode.
// A region puts its own languages and time zones first; nothing else depends on it.
// The backend keeps the same table in app/regions.py (tests/test_regions.py compares them),
// so every entry must stay on one line in this exact shape.
import { LANGS, type Lang } from './i18n'
import { intlLang } from './dates'

export type Region = { code: string; langs: Lang[]; zones: string[] }

export const REGION_GROUPS = [
  { key: 'europe', codes: ['poland', 'czechia', 'dach', 'france', 'spain', 'portugal', 'italy', 'uk_ie', 'baltics', 'europe'] },
  { key: 'east', codes: ['ukraine', 'russia', 'belarus', 'kazakhstan', 'central_asia', 'georgia', 'caucasus', 'turkey'] },
  { key: 'asia', codes: ['china', 'japan', 'korea', 'india'] },
  { key: 'other', codes: ['north_america', 'latam', 'brazil', 'australia', 'world'] },
] as const

export const REGIONS: Region[] = [
  { code: 'poland', langs: ['pl', 'en'], zones: ['Europe/Warsaw'] },
  { code: 'czechia', langs: ['cs', 'en'], zones: ['Europe/Prague'] },
  { code: 'dach', langs: ['de', 'en'], zones: ['Europe/Berlin', 'Europe/Vienna', 'Europe/Zurich'] },
  { code: 'france', langs: ['fr', 'en'], zones: ['Europe/Paris', 'Europe/Brussels', 'Europe/Luxembourg', 'Europe/Monaco'] },
  { code: 'spain', langs: ['es', 'en'], zones: ['Europe/Madrid', 'Atlantic/Canary'] },
  { code: 'portugal', langs: ['pt', 'en'], zones: ['Europe/Lisbon', 'Atlantic/Madeira', 'Atlantic/Azores'] },
  { code: 'italy', langs: ['it', 'en'], zones: ['Europe/Rome'] },
  { code: 'uk_ie', langs: ['en'], zones: ['Europe/London', 'Europe/Dublin'] },
  { code: 'baltics', langs: ['en', 'ru'], zones: ['Europe/Vilnius', 'Europe/Riga', 'Europe/Tallinn'] },
  { code: 'europe', langs: ['en', 'de', 'fr', 'es', 'it', 'pl', 'cs'], zones: ['Europe/Amsterdam', 'Europe/Copenhagen', 'Europe/Oslo', 'Europe/Stockholm', 'Europe/Helsinki', 'Europe/Bratislava', 'Europe/Budapest', 'Europe/Ljubljana', 'Europe/Zagreb', 'Europe/Belgrade', 'Europe/Sarajevo', 'Europe/Skopje', 'Europe/Tirane', 'Europe/Podgorica', 'Europe/Bucharest', 'Europe/Sofia', 'Europe/Athens', 'Europe/Chisinau', 'Asia/Nicosia', 'Europe/Malta', 'Atlantic/Reykjavik'] },
  { code: 'ukraine', langs: ['uk', 'en'], zones: ['Europe/Kyiv'] },
  { code: 'russia', langs: ['ru', 'en'], zones: ['Europe/Moscow', 'Europe/Kaliningrad', 'Europe/Samara', 'Asia/Yekaterinburg', 'Asia/Omsk', 'Asia/Novosibirsk', 'Asia/Krasnoyarsk', 'Asia/Irkutsk', 'Asia/Yakutsk', 'Asia/Vladivostok', 'Asia/Magadan', 'Asia/Kamchatka'] },
  { code: 'belarus', langs: ['be', 'ru', 'en'], zones: ['Europe/Minsk'] },
  { code: 'kazakhstan', langs: ['kk', 'ru', 'en'], zones: ['Asia/Almaty', 'Asia/Aqtau'] },
  { code: 'central_asia', langs: ['ru', 'en'], zones: ['Asia/Tashkent', 'Asia/Samarkand', 'Asia/Bishkek', 'Asia/Dushanbe', 'Asia/Ashgabat'] },
  { code: 'georgia', langs: ['ka', 'en', 'ru'], zones: ['Asia/Tbilisi'] },
  { code: 'caucasus', langs: ['ru', 'en'], zones: ['Asia/Yerevan', 'Asia/Baku'] },
  { code: 'turkey', langs: ['tr', 'en'], zones: ['Europe/Istanbul'] },
  { code: 'china', langs: ['zh', 'en'], zones: ['Asia/Shanghai', 'Asia/Urumqi', 'Asia/Hong_Kong', 'Asia/Macau'] },
  { code: 'japan', langs: ['ja', 'en'], zones: ['Asia/Tokyo'] },
  { code: 'korea', langs: ['ko', 'en'], zones: ['Asia/Seoul'] },
  { code: 'india', langs: ['en'], zones: ['Asia/Kolkata'] },
  { code: 'north_america', langs: ['en', 'es', 'fr'], zones: ['America/New_York', 'America/Chicago', 'America/Denver', 'America/Phoenix', 'America/Los_Angeles', 'America/Anchorage', 'Pacific/Honolulu', 'America/Toronto', 'America/Vancouver', 'America/Edmonton', 'America/Winnipeg', 'America/Halifax', 'America/St_Johns'] },
  { code: 'latam', langs: ['es', 'pt', 'en'], zones: ['America/Mexico_City', 'America/Bogota', 'America/Lima', 'America/Santiago', 'America/Argentina/Buenos_Aires', 'America/Caracas', 'America/Guayaquil', 'America/Montevideo', 'America/Asuncion', 'America/La_Paz', 'America/Panama', 'America/Costa_Rica', 'America/Guatemala', 'America/El_Salvador', 'America/Tegucigalpa', 'America/Managua', 'America/Havana', 'America/Santo_Domingo', 'America/Puerto_Rico', 'America/Tijuana', 'America/Cancun'] },
  { code: 'brazil', langs: ['pt', 'en'], zones: ['America/Sao_Paulo', 'America/Manaus', 'America/Fortaleza', 'America/Recife', 'America/Bahia', 'America/Belem', 'America/Cuiaba', 'America/Campo_Grande', 'America/Porto_Velho', 'America/Boa_Vista', 'America/Rio_Branco', 'America/Noronha'] },
  { code: 'australia', langs: ['en'], zones: ['Australia/Sydney', 'Australia/Melbourne', 'Australia/Brisbane', 'Australia/Adelaide', 'Australia/Perth', 'Australia/Darwin', 'Australia/Hobart', 'Pacific/Auckland'] },
  { code: 'world', langs: ['en'], zones: [] },
]

export const region = (code: string | null | undefined) => REGIONS.find((r) => r.code === code)

// Browsers report legacy names for some zones.
const ALIASES: Record<string, string> = { 'Europe/Kiev': 'Europe/Kyiv', 'America/Montreal': 'America/Toronto' }
export const browserZone = () => {
  const z = Intl.DateTimeFormat().resolvedOptions().timeZone
  return ALIASES[z] ?? z
}

/** The region this browser is most likely in, by its time zone; 'world' if none fits. */
export function guessRegion(): string {
  const z = browserZone()
  return REGIONS.find((r) => r.zones.includes(z))?.code ?? 'world'
}

export const ALL_ZONES: string[] = (() => {
  try {
    return (Intl as unknown as { supportedValuesOf(k: string): string[] }).supportedValuesOf('timeZone')
  } catch {
    return ['Europe/Moscow', 'UTC']
  }
})()

export function zoneLabel(z: string, lang: string) {
  let off = ''
  try {
    off = new Intl.DateTimeFormat(intlLang(lang), { timeZone: z, timeZoneName: 'shortOffset' }).formatToParts(new Date()).find((p) => p.type === 'timeZoneName')?.value ?? ''
  } catch { /* unknown zone */ }
  return `${z.split('/').pop()!.replace(/_/g, ' ')} (${off})`
}

/** Time zones split into the region's own and all the rest; `keep` is always included. */
export function zoneGroups(code: string | null | undefined, keep?: string) {
  const own = region(code)?.zones ?? []
  const all = keep && !ALL_ZONES.includes(keep) && !own.includes(keep) ? [keep, ...ALL_ZONES] : ALL_ZONES
  return { own, rest: all.filter((z) => !own.includes(z)) }
}

/** The zone to preselect: the browser's if it belongs to the region, else the region's first. */
export function defaultZone(code: string) {
  const z = browserZone()
  const own = region(code)?.zones ?? []
  return own.length === 0 || own.includes(z) ? z : own[0]
}

/** Interface languages split into the region's own (in its order) and the rest. */
export function langGroups(code: string | null | undefined) {
  const own = region(code)?.langs ?? []
  return {
    own: own.map((c) => LANGS.find((l) => l.code === c)!),
    rest: LANGS.filter((l) => !own.includes(l.code)),
  }
}

/** Regions where Telegram may be blocked: only there the WireGuard backup route is offered.
 *  Installs set up before regions existed (null) keep seeing it. */
export const TUNNEL_REGIONS = ['russia', 'belarus', 'kazakhstan', 'central_asia', 'caucasus']
export const tunnelOffered = (code: string | null | undefined) => !code || TUNNEL_REGIONS.includes(code)

/** Clock and calendar habits that differ by region: 12-hour time and Sunday-first weeks (US, Canada). */
const H12_REGIONS = ['north_america']
export const regionFormats = (code: string | null | undefined) => ({
  hour12: H12_REGIONS.includes(code ?? ''),
  sundayFirst: H12_REGIONS.includes(code ?? ''),
})
