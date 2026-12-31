import type { components } from "@/types/api.generated";

export type ChatTurn = components["schemas"]["ChatTurn"];
export type Guidance = components["schemas"]["Guidance"];
export type Session = components["schemas"]["Session"];
type ChatRequest = components["schemas"]["ChatRequest"];
type ApiErrorBody = components["schemas"]["ApiError"];

/**
 * Backend base URL, e.g. http://127.0.0.1:8000/api/v1 (set in frontend/.env.local).
 * When it is not set, the chat keeps using the scripted demo replies.
 */
const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "";

export const CHAT_BACKEND_ENABLED = API_BASE.length > 0;

/** Error carrying the backend's error code, e.g. "session_expired". */
export class ChatApiError extends Error {
  code: string;

  /**
   * Store the backend's code next to its customer-facing message.
   * @param code Backend error code.
   * @param message Message safe to show to the customer.
   */
  constructor(code: string, message: string) {
    super(message);
    this.code = code;
  }
}

/**
 * POST JSON to the backend and turn its {"error": {...}} replies into ChatApiError.
 * @param path Path after the API base, starting with "/".
 * @param body Optional JSON body.
 * @returns The parsed JSON reply.
 */
async function postJson<T>(path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ChatApiError(
      "network_error",
      "We couldn't reach the assistant. Check that the backend is running and try again.",
    );
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const error = (data as ApiErrorBody | null)?.error;
    throw new ChatApiError(
      error?.code ?? "http_error",
      error?.message ?? "Something went wrong. Please try again.",
    );
  }
  return data as T;
}

/**
 * Start a new conversation. Call once when the chat opens, and again after
 * a "session_expired" error.
 * @returns The session with its ID and expiry time.
 */
export async function startSession(): Promise<Session> {
  return postJson<Session>("/sessions");
}

/**
 * Send one customer message and get the assistant's turn back.
 * @param sessionId ID from startSession.
 * @param message The customer's text (1 to 2,000 characters).
 * @param requestId New ID per message; reuse the same ID only to retry that message.
 * @returns The user and assistant messages, guidance card and actions.
 */
export async function sendMessage(
  sessionId: string,
  message: string,
  requestId: string = crypto.randomUUID(),
): Promise<ChatTurn> {
  const request: ChatRequest = {
    session_id: sessionId,
    request_id: requestId,
    message,
  };
  return postJson<ChatTurn>("/chat", request);
}
