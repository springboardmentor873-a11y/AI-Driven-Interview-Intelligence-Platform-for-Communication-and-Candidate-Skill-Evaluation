import { api } from "./api";

export interface FcmConfigResponse {
  enabled: boolean;
  server_ready: boolean;
  config: {
    apiKey: string;
    authDomain: string;
    projectId: string;
    storageBucket: string;
    messagingSenderId: string;
    appId: string;
  } | null;
  vapidKey: string;
}

export async function getFcmStatus(): Promise<FcmConfigResponse> {
  return api<FcmConfigResponse>("/api/notifications/fcm-config");
}

export async function enableBrowserPushNotifications(): Promise<{ ok: boolean; message: string }> {
  if (typeof window === "undefined" || !("Notification" in window) || !("serviceWorker" in navigator)) {
    return { ok: false, message: "Browser push notifications are not supported in this browser." };
  }
  const cfg = await getFcmStatus();
  if (!cfg.enabled || !cfg.config || !cfg.vapidKey) {
    return {
      ok: false,
      message: "Firebase Web Push is not configured yet (set FIREBASE_* environment variables).",
    };
  }
  const perm = await Notification.requestPermission();
  if (perm !== "granted") {
    return { ok: false, message: "Browser notification permission was denied." };
  }
  await navigator.serviceWorker.register("/firebase-messaging-sw.js");
  // Dynamically load Firebase modular SDK from official CDN only when opted in and configured
  const appUrl = "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
  const msgUrl = "https://www.gstatic.com/firebasejs/10.12.2/firebase-messaging.js";
  const { initializeApp, getApps } = await import(/* @vite-ignore */ appUrl);
  const { getMessaging, getToken } = await import(/* @vite-ignore */ msgUrl);
  const app = getApps().length ? getApps()[0] : initializeApp(cfg.config);
  const messaging = getMessaging(app);
  const swReg = await navigator.serviceWorker.ready;
  const fcmToken = await getToken(messaging, {
    vapidKey: cfg.vapidKey,
    serviceWorkerRegistration: swReg,
  });
  if (!fcmToken) {
    return { ok: false, message: "Could not obtain an FCM device token from the browser." };
  }
  await api("/api/notifications/device-token", {
    method: "POST",
    body: JSON.stringify({ token: fcmToken, platform: "web" }),
  });
  localStorage.setItem("smarthire_fcm_token", fcmToken);
  return { ok: true, message: "Browser push notifications enabled for this device." };
}

export async function disableBrowserPushNotifications(): Promise<void> {
  const tok = localStorage.getItem("smarthire_fcm_token");
  if (tok) {
    await api(`/api/notifications/device-token?token=${encodeURIComponent(tok)}`, {
      method: "DELETE",
    }).catch(() => {});
    localStorage.removeItem("smarthire_fcm_token");
  }
  await api("/api/notifications/preferences", {
    method: "PUT",
    body: JSON.stringify({ push_enabled: false }),
  }).catch(() => {});
}
