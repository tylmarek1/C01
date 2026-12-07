/** The single per-tab chat WebSocket (`/ws/chat`, ADR-004) and a tiny
 * pub/sub over it. The socket authenticates with a first `auth` frame,
 * reconnects with exponential backoff (1 s doubling up to 15 s) while a
 * token is set, and fans valid frames out to `onChatEvent` listeners. */
import { API_URL } from "@/lib/api"
import type { Message } from "@/types"

/** A new message was posted to a conversation the user is in. */
interface MessageFrame {
  type: "message"
  conversation_id: string
  message: Message
}

/** A message was deleted (the client should show it as removed). */
interface MessageDeletedFrame {
  type: "message_deleted"
  conversation_id: string
  message_id: string
}

/** Someone added or removed an emoji reaction on a message. */
interface ReactionFrame {
  type: "reaction"
  conversation_id: string
  message_id: string
  emoji: string
  user_id: string
  action: "added" | "removed"
}

/** Any server-to-client frame the chat socket forwards to listeners. */
export type ChatFrame = MessageFrame | MessageDeletedFrame | ReactionFrame

/** Callback registered through {@link onChatEvent}. */
type Listener = (frame: ChatFrame) => void

const listeners = new Set<Listener>()

let socket: WebSocket | null = null
let currentToken: string | null = null
let reconnectDelayMs = 1000
let reconnectTimer: ReturnType<typeof setTimeout> | null = null

/** `ws(s)://…/ws/chat` derived from `API_URL` (http→ws, https→wss). */
function wsUrl(): string {
  return `${API_URL.replace(/^http/, "ws")}/ws/chat`
}

/** Opens a socket, sends the `auth` frame on connect (resetting the backoff),
 * dispatches recognised frames to listeners (malformed ones are ignored), and
 * on close schedules a reconnect unless `disconnectChatSocket` cleared the token. */
function open(token: string) {
  const ws = new WebSocket(wsUrl())
  socket = ws

  ws.onopen = () => {
    ws.send(JSON.stringify({ type: "auth", token }))
    reconnectDelayMs = 1000
  }

  ws.onmessage = (event) => {
    try {
      const frame = JSON.parse(event.data) as ChatFrame
      if (frame.type === "message" || frame.type === "message_deleted" || frame.type === "reaction") {
        listeners.forEach((listener) => listener(frame))
      }
    } catch {
      // Ignore a malformed frame rather than crash the socket handler.
    }
  }

  ws.onclose = () => {
    // A socket replaced by a newer one (token change) must not clear the new
    // one's slot or schedule a second reconnect loop beside it.
    if (socket !== ws) return
    socket = null
    if (!currentToken) return
    reconnectTimer = setTimeout(() => open(currentToken!), reconnectDelayMs)
    reconnectDelayMs = Math.min(reconnectDelayMs * 2, 15_000)
  }
}

/** Connects (or reuses) the single per-tab chat socket for this session.
 * Call once the user is authenticated; safe to call repeatedly. */
export function connectChatSocket(token: string): void {
  if (socket && currentToken === token) return
  currentToken = token
  if (reconnectTimer) clearTimeout(reconnectTimer)
  // A new token (re-login) used to open a second socket and leave the old one
  // connected; each open socket costs the server a connection slot.
  const previous = socket
  socket = null
  previous?.close()
  open(token)
}

/** Closes the socket and stops reconnecting (on logout). Listeners stay registered. */
export function disconnectChatSocket(): void {
  currentToken = null
  if (reconnectTimer) clearTimeout(reconnectTimer)
  const previous = socket
  socket = null
  previous?.close()
}

/** Subscribe to live chat events (new message, delete, reaction). Returns
 * an unsubscribe function. */
export function onChatEvent(listener: Listener): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}
