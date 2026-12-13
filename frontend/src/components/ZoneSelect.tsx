import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { zoneLabel } from '../regions'

/** Time zone picker: the region's own zones first, then every other zone. */
export default function ZoneSelect({ groups, value, region, onChange, id }: {
  groups: { own: string[]; rest: string[] }; value: string; region: string | null | undefined; onChange: (z: string) => void; id?: string
}) {
  const { t, i18n } = useTranslation()
  const lang = i18n.language
  const own = useMemo(() => groups.own.map((z) => ({ z, label: zoneLabel(z, lang) })), [groups.own, lang])
  const rest = useMemo(() => groups.rest.map((z) => ({ z, label: zoneLabel(z, lang) })), [groups.rest, lang])
  const opt = ({ z, label }: { z: string; label: string }) => <option key={z} value={z}>{label}</option>
  return (
    <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
      {own.length > 0
        ? <>
            <optgroup label={t(`region.${region}`)}>{own.map(opt)}</optgroup>
            <optgroup label={t('region.otherZones')}>{rest.map(opt)}</optgroup>
          </>
        : rest.map(opt)}
    </select>
  )
}
