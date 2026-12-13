/* Alexandria Planner service worker: Web Push and the phone's Share menu. No offline caching on purpose:
   a stale cached app would talk to a newer server after an update. */
self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', (event) => event.waitUntil(self.clients.claim()))

self.addEventListener('push', (event) => {
  let data = {}
  try { data = event.data ? event.data.json() : {} } catch { data = { title: event.data && event.data.text() } }
  const title = data.title || 'Alexandria'
  event.waitUntil(self.registration.showNotification(title, {
    body: data.body || '',
    tag: data.tag || undefined,
    renotify: Boolean(data.tag),
    icon: 'alexandria-planner-logo-192.png',
    badge: 'alexandria-planner-logo-192.png',
    data: { url: new URL(data.url || './', self.registration.scope).href },
  }))
})

self.addEventListener('notificationclick', (event) => {
  event.notification.close()
  const url = event.notification.data && event.notification.data.url
  event.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true })
    for (const w of wins) {
      if (w.url.startsWith(self.registration.scope)) {
        await w.focus()
        if (url) w.navigate(url)
        return
      }
    }
    if (url) await self.clients.openWindow(url)
  })())
})

/* "Share → Planner" on a phone: the system POSTs the shared text and files here. Keep them for a moment
   in a private cache and open the board, which turns them into a new sticker (nothing is cached for offline). */
self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'POST' || url.href !== new URL('share-target', self.registration.scope).href) return
  event.respondWith((async () => {
    const form = await event.request.formData()
    const cache = await caches.open('planner-share')
    for (const k of await cache.keys()) await cache.delete(k)
    const files = form.getAll('files').filter((f) => typeof f !== 'string' && f.size > 0)
    const meta = { title: form.get('title') || '', text: form.get('text') || '', url: form.get('url') || '', files: files.map((f, i) => ({ i, name: f.name, type: f.type })) }
    await cache.put('meta', new Response(JSON.stringify(meta), { headers: { 'Content-Type': 'application/json' } }))
    for (let i = 0; i < files.length; i++) await cache.put(`file/${i}`, new Response(files[i]))
    return Response.redirect(new URL('./?share=1', self.registration.scope).href, 303)
  })())
})
