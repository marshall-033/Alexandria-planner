import { useQuery } from '@tanstack/react-query'
import { api } from './api'

type Holiday = { date: string; name: string }

/** The organisation's public holidays from a month ago to a year ahead, by date. Empty map when switched off. */
export function useHolidays() {
  const { data } = useQuery({
    queryKey: ['holidays'], staleTime: 6 * 3600_000,
    queryFn: () => {
      const iso = (d: Date) => d.toISOString().slice(0, 10)
      const now = Date.now()
      return api<Holiday[]>(`holidays?start=${iso(new Date(now - 31 * 864e5))}&end=${iso(new Date(now + 400 * 864e5))}`)
    },
  })
  return new Map((data ?? []).map((h) => [h.date, h.name]))
}
