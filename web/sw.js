self.addEventListener('install', () => self.skipWaiting())
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()))
// Never cache account responses or private documents.
self.addEventListener('fetch', event => {
  if (event.request.mode === 'navigate') event.respondWith(fetch(event.request).catch(() =>
    new Response('FareSight is offline. Reconnect to view trip information.', {headers:{'Content-Type':'text/plain'}})))
})
self.addEventListener('push', event => {
  event.waitUntil(self.registration.showNotification('FareSight', {
    body:'Sign in to see your update.',icon:'/icon-192.png',tag:'faresight-update'
  }))
})
self.addEventListener('notificationclick', event => {
  event.notification.close()
  event.waitUntil(self.clients.openWindow('/#trips'))
})
