/**
 * A deadline written in words inside the title: «Позвонить бухгалтеру завтра», «Отчёт к пятнице», «Pay rent on Dec 5».
 *
 * Deliberately small and predictable:
 *  - only Russian and English (other interface languages simply do not parse — nothing is guessed);
 *  - only whole words, so «завтрак» or «Monday.com» are not dates;
 *  - the deadline is a day (the app has no time of day), so «в 15:00» is left in the title untouched;
 *  - a weekday means the nearest one AFTER today («в пятницу» said on a Friday is next Friday);
 *  - a date already past this year means next year («5 января» said in December);
 *  - if several phrases match, the last one wins (people add the deadline at the end).
 * The caller shows the result as a chip the user can dismiss, and removes the phrase only on submit.
 */

export interface Found { date: Date; start: number; end: number }

const RU_DOW: Record<string, number> = {
  понедельник: 1, вторник: 2, среду: 3, среда: 3, четверг: 4, пятницу: 5, пятница: 5, субботу: 6, суббота: 6, воскресенье: 7,
  понедельника: 1, вторника: 2, среды: 3, четверга: 4, пятницы: 5, субботы: 6, воскресенья: 7,
  понедельнику: 1, вторнику: 2, четвергу: 4, пятнице: 5, субботе: 6, воскресенью: 7,
}
const EN_DOW: Record<string, number> = { monday: 1, tuesday: 2, wednesday: 3, thursday: 4, friday: 5, saturday: 6, sunday: 7 }
const RU_MON: Record<string, number> = {
  января: 1, февраля: 2, марта: 3, апреля: 4, мая: 5, июня: 6, июля: 7, августа: 8, сентября: 9, октября: 10, ноября: 11, декабря: 12,
}
const EN_MON: Record<string, number> = {
  jan: 1, january: 1, feb: 2, february: 2, mar: 3, march: 3, apr: 4, april: 4, may: 5, jun: 6, june: 6, jul: 7, july: 7,
  aug: 8, august: 8, sep: 9, sept: 9, september: 9, oct: 10, october: 10, nov: 11, november: 11, dec: 12, december: 12,
}

const day0 = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate())
const plus = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)

function nextDow(today: Date, iso: number) {
  const cur = ((today.getDay() + 6) % 7) + 1
  return plus(today, ((iso - cur + 7) % 7) || 7)
}

function dayMonth(today: Date, d: number, m: number, y?: number): Date | null {
  const year = y ?? today.getFullYear()
  const x = new Date(year, m - 1, d)
  if (x.getMonth() !== m - 1 || x.getDate() !== d) return null // 31.02 and the like
  if (y === undefined && x < today) return new Date(year + 1, m - 1, d)
  return x
}

function unitDays(n: number, unit: string) {
  if (/^(нед|week)/.test(unit)) return n * 7
  return n
}

// Word boundary that also works for Cyrillic: start/end of text or a non-letter, non-digit.
const B = '(?<![\\p{L}\\p{N}])'
const E = '(?![\\p{L}\\p{N}]|\\.[\\p{L}\\p{N}])'

type Rule = { re: RegExp; date: (m: RegExpExecArray, today: Date) => Date | null }

const RU_N: Record<string, number> = { один: 1, одну: 1, два: 2, две: 2, три: 3, четыре: 4, пять: 5, шесть: 6, семь: 7, десять: 10 }
const num = (s: string) => (/^\d+$/.test(s) ? Number(s) : RU_N[s] ?? NaN)

const RU: Rule[] = [
  { re: new RegExp(`${B}(?:до |к |на )?сегодня${E}`, 'giu'), date: (_m, t) => t },
  { re: new RegExp(`${B}(?:до |к |на )?послезавтра${E}`, 'giu'), date: (_m, t) => plus(t, 2) },
  { re: new RegExp(`${B}(?:до |к |на )?завтра${E}`, 'giu'), date: (_m, t) => plus(t, 1) },
  { re: new RegExp(`${B}(?:во? |до |к |на )(${Object.keys(RU_DOW).join('|')})${E}`, 'giu'), date: (m, t) => nextDow(t, RU_DOW[m[1].toLowerCase()]) },
  { re: new RegExp(`${B}через (\\d{1,3}|${Object.keys(RU_N).join('|')}) (дн(?:я|ей)|день|недел[июь]|неделю)${E}`, 'giu'),
    date: (m, t) => { const n = num(m[1].toLowerCase()); return Number.isFinite(n) ? plus(t, unitDays(n, m[2].toLowerCase())) : null } },
  { re: new RegExp(`${B}через неделю${E}`, 'giu'), date: (_m, t) => plus(t, 7) },
  { re: new RegExp(`${B}(?:до |к |на )?(\\d{1,2}) (${Object.keys(RU_MON).join('|')})${E}`, 'giu'), date: (m, t) => dayMonth(t, Number(m[1]), RU_MON[m[2].toLowerCase()]) },
  { re: new RegExp(`${B}(?:до |к |на )?(\\d{1,2})\\.(\\d{1,2})(?:\\.(\\d{4}))?${E}`, 'giu'),
    date: (m, t) => dayMonth(t, Number(m[1]), Number(m[2]), m[3] ? Number(m[3]) : undefined) },
]

const EN: Rule[] = [
  { re: new RegExp(`${B}(?:by |on )?today${E}`, 'giu'), date: (_m, t) => t },
  { re: new RegExp(`${B}(?:by |on )?tomorrow${E}`, 'giu'), date: (_m, t) => plus(t, 1) },
  { re: new RegExp(`${B}(?:by |on |next |this )(${Object.keys(EN_DOW).join('|')})${E}`, 'giu'), date: (m, t) => nextDow(t, EN_DOW[m[1].toLowerCase()]) },
  { re: new RegExp(`${B}in (\\d{1,3}) (days?|weeks?)${E}`, 'giu'), date: (m, t) => plus(t, unitDays(Number(m[1]), m[2].toLowerCase())) },
  { re: new RegExp(`${B}(?:by |on )?(${Object.keys(EN_MON).join('|')}) (\\d{1,2})${E}`, 'giu'), date: (m, t) => dayMonth(t, Number(m[2]), EN_MON[m[1].toLowerCase()]) },
  { re: new RegExp(`${B}(?:by |on )?(\\d{1,2}) (${Object.keys(EN_MON).join('|')})${E}`, 'giu'), date: (m, t) => dayMonth(t, Number(m[1]), EN_MON[m[2].toLowerCase()]) },
]

export function findDate(text: string, lang: string, now = new Date()): Found | null {
  const rules = lang.startsWith('ru') ? RU : lang.startsWith('en') ? EN : null
  if (!rules) return null
  const today = day0(now)
  let best: Found | null = null
  for (const r of rules) {
    r.re.lastIndex = 0
    let m: RegExpExecArray | null
    while ((m = r.re.exec(text))) {
      const date = r.date(m, today)
      if (date && (!best || m.index >= best.start)) {
        // a longer phrase at the same place wins («послезавтра» over «завтра»)
        if (!best || m.index > best.start || m[0].length > best.end - best.start) best = { date, start: m.index, end: m.index + m[0].length }
      }
    }
  }
  return best
}

/** The title without the phrase, tidy: no double spaces, no dangling comma or dash at the end. */
export function stripDate(text: string, f: Found): string {
  return (text.slice(0, f.start) + ' ' + text.slice(f.end))
    .replace(/\s{2,}/g, ' ').replace(/\s+([,;:.!?])/g, '$1').replace(/^[\s,;:–—-]+|[\s,;:–—-]+$/gu, '').trim()
}
