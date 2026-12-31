/* SmartHire AI Firebase Cloud Messaging Service Worker (opt-in background notifications) */
self.addEventListener("push", (event) => {
  if (!event.data) return;
  let payload = {};
  try {
    payload = event.data.json();
  } catch {
    payload = { notification: { title: "SmartHire AI", body: event.data.text() } };
  }
  const notif = payload.notification || {};
  const title = notif.title || "SmartHire AI";
  const options = {
    body: notif.body || "You have a new workspace update.",
    icon: "/brand/smarthire-symbol.png",
    badge: "/brand/favicon-32.png",
    data: payload.data || { url: "/" },
  };
  event.waitUntil(self.registration.showNotification(title, options));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const targetUrl = (event.notification.data && event.notification.data.url) || "/";
  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then((windowClients) => {
      for (const client of windowClients) {
        if ("focus" in client) return client.focus();
      }
      if (clients.openWindow) return clients.openWindow(targetUrl);
    })
  );
});
