// What the phone's Share menu handed to the Planner (see public/sw.js), read once and forgotten.
export interface Shared { title: string; body: string; files: File[] }

export async function takeShared(): Promise<Shared | null> {
  if (!('caches' in window)) return null
  const cache = await caches.open('planner-share')
  const metaRes = await cache.match('meta')
  if (!metaRes) return null
  const meta = await metaRes.json() as { title: string; text: string; url: string; files: { i: number; name: string; type: string }[] }
  const files: File[] = []
  for (const f of meta.files) {
    const r = await cache.match(`file/${f.i}`)
    if (r) files.push(new File([await r.blob()], f.name || 'file', { type: f.type }))
  }
  await caches.delete('planner-share')
  // apps share in different shapes: a page title + link, or only text with a link inside
  const text = [meta.text, meta.url && !meta.text.includes(meta.url) ? meta.url : ''].filter(Boolean).join('\n').trim()
  let title = meta.title.trim()
  let body = text
  if (!title) {
    const [first, ...rest] = text.split('\n')
    title = first.length > 120 ? first.slice(0, 117) + '…' : first
    body = first.length > 120 ? text : rest.join('\n').trim()
  }
  if (!title && files.length) title = files[0].name
  return { title, body, files }
}
