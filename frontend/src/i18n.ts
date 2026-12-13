import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'
import ru from './locales/ru.json'
import en from './locales/en.json'
import be from './locales/be.json'
import kk from './locales/kk.json'
import ka from './locales/ka.json'
import cs from './locales/cs.json'
import de from './locales/de.json'
import pl from './locales/pl.json'
import uk from './locales/uk.json'
import es from './locales/es.json'
import pt from './locales/pt.json'
import fr from './locales/fr.json'
import it from './locales/it.json'
import tr from './locales/tr.json'
import zh from './locales/zh.json'
import ja from './locales/ja.json'
import ko from './locales/ko.json'

// Interface languages. Each name is written in its own language, as in the switcher.
export const LANGS = [
  { code: 'ru', name: 'Русский' },
  { code: 'en', name: 'English' },
  { code: 'de', name: 'Deutsch' },
  { code: 'cs', name: 'Čeština' },
  { code: 'be', name: 'Беларуская' },
  { code: 'kk', name: 'Қазақша' },
  { code: 'ka', name: 'ქართული' },
  { code: 'pl', name: 'Polski' },
  { code: 'uk', name: 'Українська' },
  { code: 'es', name: 'Español' },
  { code: 'pt', name: 'Português' },
  { code: 'fr', name: 'Français' },
  { code: 'it', name: 'Italiano' },
  { code: 'tr', name: 'Türkçe' },
  { code: 'zh', name: '中文' },
  { code: 'ja', name: '日本語' },
  { code: 'ko', name: '한국어' },
] as const
export type Lang = (typeof LANGS)[number]['code']
const CODES: readonly string[] = LANGS.map((l) => l.code)

const resources = Object.fromEntries(Object.entries({ ru, en, be, kk, ka, cs, de, pl, uk, es, pt, fr, it, tr, zh, ja, ko }).map(([k, v]) => [k, { translation: v }]))

const saved = (() => {
  try { return localStorage.getItem('lang') } catch { return null }
})()
const browser = navigator.languages.map((l) => l.slice(0, 2)).find((l) => CODES.includes(l))

i18n.use(initReactI18next).init({
  resources,
  lng: saved && CODES.includes(saved) ? saved : browser ?? 'en',
  fallbackLng: 'en',
  interpolation: { escapeValue: false },
  showSupportNotice: false,
})
document.documentElement.lang = i18n.language

export function setLanguage(lng: Lang) {
  i18n.changeLanguage(lng)
  document.documentElement.lang = lng
  document.title = `Alexandria ${i18n.t('app.name')}`
  try { localStorage.setItem('lang', lng) } catch { /* private mode */ }
}

document.title = `Alexandria ${i18n.t('app.name')}`

/** The user guide exists in these languages; others open the English one. */
const GUIDE_LANGS = ['ru', 'en', 'de', 'cs', 'be', 'kk', 'ka']
export const guideHref = (lang: string) => `guide/${GUIDE_LANGS.includes(lang) ? lang : 'en'}/`

export default i18n
