// Shows a reminder when it arrives, even with the page closed, and opens the plan when it is tapped.
self.addEventListener('install', () => self.skipWaiting()); self.addEventListener('activate', e => e.waitUntil(clients.claim()));
self.addEventListener('push', e => { let m = {}; try { m = e.data.json(); } catch { } e.waitUntil(self.registration.showNotification(m.title || 'Tenpiece', { body: m.body || 'Open your plan.', icon: '/icon-192.png', tag: m.tag || 'tenpiece', renotify: !m.silent, silent: !!m.silent })); });
self.addEventListener('notificationclick', e => { e.notification.close(); e.waitUntil(clients.matchAll({ type: 'window', includeUncontrolled: true }).then(l => l.length ? l[0].focus() : clients.openWindow('/#chat'))); });
