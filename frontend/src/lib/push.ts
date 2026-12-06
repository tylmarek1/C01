/** Browser side of Web Push (ADR-005): registering `/sw.js`, subscribing
 * with the server's VAPID key and telling the backend about the subscription. */
import { api } from "@/lib/api"

/** Whether this browser can do Web Push at all (service workers + PushManager). */
export function isPushSupported(): boolean {
  return typeof window !== "undefined" && "serviceWorker" in navigator && "PushManager" in window
}

/** The browser Push API wants the VAPID public key as a raw Uint8Array, but
 * hands it out (and we store/transmit it) as base64url text. */
function urlBase64ToUint8Array(base64Url: string): Uint8Array {
  const padding = "=".repeat((4 - (base64Url.length % 4)) % 4)
  const base64 = (base64Url + padding).replace(/-/g, "+").replace(/_/g, "/")
  const raw = atob(base64)
  return Uint8Array.from([...raw].map((char) => char.charCodeAt(0)))
}

/** This browser's current push subscription, or `null` when push is
 * unsupported, `/sw.js` isn't registered, or nothing is subscribed. */
export async function getExistingPushSubscription(): Promise<PushSubscription | null> {
  if (!isPushSupported()) return null
  const registration = await navigator.serviceWorker.getRegistration("/sw.js")
  if (!registration) return null
  return registration.pushManager.getSubscription()
}

/** Turns on push notifications for the signed-in user in this browser.
 *
 * Asks for notification permission, registers `/sw.js`, subscribes with the
 * server's VAPID public key and posts the endpoint + keys to the backend.
 * Throws when push is unsupported, permission is not granted, or the
 * browser returns a subscription without endpoint/keys. */
export async function subscribeToPush(token: string): Promise<void> {
  if (!isPushSupported()) throw new Error("Push notifications aren't supported in this browser")

  const permission = await Notification.requestPermission()
  if (permission !== "granted") throw new Error("Notification permission was not granted")

  const registration = await navigator.serviceWorker.register("/sw.js")
  const { public_key: publicKey } = await api.getPushPublicKey()
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(publicKey) as BufferSource,
  })

  const json = subscription.toJSON()
  if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) {
    throw new Error("Browser returned an incomplete push subscription")
  }
  await api.subscribeToPush(token, {
    endpoint: json.endpoint,
    p256dh: json.keys.p256dh,
    auth: json.keys.auth,
  })
}

/** Unsubscribes this browser (if subscribed) and then removes the
 * subscription on the backend by its endpoint. A no-op when there is none. */
export async function unsubscribeFromPush(token: string): Promise<void> {
  const subscription = await getExistingPushSubscription()
  if (!subscription) return
  const endpoint = subscription.endpoint
  await subscription.unsubscribe()
  await api.unsubscribeFromPush(token, endpoint)
}
