// Checks frontend/src/quickdate.ts. Run: npm test (bundles the module with esbuild, then runs these cases).
import { findDate, stripDate } from './quickdate.mjs'
const now = new Date(2026, 10, 24) // Tue 24 Nov 2026

const iso = (d) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`
const cases = [
 ['ru','Позвонить бухгалтеру завтра','2026-11-25','Позвонить бухгалтеру'],
 ['ru','Отчёт послезавтра','2026-11-26','Отчёт'],
 ['ru','Купить завтрак',null],
 ['ru','Отчёт к пятнице','2026-11-27','Отчёт'],
 ['ru','Встреча во вторник','2026-12-01','Встреча'],
 ['ru','Созвон в среду в 15:00','2026-11-25','Созвон в 15:00'],
 ['ru','Счета через 3 дня','2026-11-27','Счета'],
 ['ru','Ревизия через две недели','2026-12-08','Ревизия'],
 ['ru','Сдать до 5 декабря','2026-12-05','Сдать'],
 ['ru','Продлить домен 10 января','2027-01-10','Продлить домен'],
 ['ru','Оплата 31.02',null],
 ['ru','Оплата 15.12.2026','2026-12-15','Оплата'],
 ['ru','Отчёт сегодня, срочно','2026-11-24','Отчёт, срочно'],
 ['ru','Пятница — день отчёта',null],
 ['en','Pay rent on Dec 5','2026-12-05','Pay rent'],
 ['en','Call Bob tomorrow','2026-11-25','Call Bob'],
 ['en','Review in 2 weeks','2026-12-08','Review'],
 ['en','Ship by friday','2026-11-27','Ship'],
 ['en','Fix Monday.com sync',null],
 ['de','Morgen anrufen',null],
]
let bad = 0
for (const [l, txt, want, title] of cases) {
  const f = findDate(txt, l, now)
  const got = f ? iso(f.date) : null
  const t = f ? stripDate(txt, f) : txt
  const ok = got === want && (!f || !title || t === title)
  if (!ok) { bad++; console.log('FAIL', l, JSON.stringify(txt), got, JSON.stringify(t)) }
}
console.log('quickdate:', cases.length - bad, 'of', cases.length, 'ok')
if (bad) process.exit(1)
