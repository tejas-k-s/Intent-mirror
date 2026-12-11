import type {
  AnalyzeRequest,
  AnalyzeResponse,
  ChatRequest,
  ChatResponse,
  HealthResponse,
  RewriteRequest,
  RewriteResponse,
  SimulationRequest,
  SimulationResponse,
} from "./types";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL?.trim() || "/api"
).replace(/\/$/, "");

const REQUEST_TIMEOUT_MS = 120_000;

export class ApiError extends Error {
  readonly status: number;
  readonly details: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

function detailToMessage(detail: unknown): string | null {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const record = item as { msg?: unknown; loc?: unknown };
          const location = Array.isArray(record.loc)
            ? record.loc.filter((part) => part !== "body").join(".")
            : "";
          return location ? `${location}: ${String(record.msg)}` : String(record.msg);
        }
        return null;
      })
      .filter((item): item is string => Boolean(item));
    if (messages.length) return messages.join(" ");
  }
  return null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
    });

    const raw = await response.text();
    let payload: unknown = null;
    if (raw) {
      try {
        payload = JSON.parse(raw);
      } catch {
        payload = raw;
      }
    }

    if (!response.ok) {
      const detail =
        payload && typeof payload === "object" && "detail" in payload
          ? (payload as { detail: unknown }).detail
          : payload;
      const message =
        detailToMessage(detail) ||
        `The request failed (HTTP ${response.status}). Please try again.`;
      throw new ApiError(message, response.status, detail);
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError(
        "The request took too long. The model may be busy — please try again.",
        0,
      );
    }
    throw new ApiError(
      "Could not reach the IntentMirror API. Check that the backend is running and VITE_API_BASE_URL is correct.",
      0,
      error,
    );
  } finally {
    window.clearTimeout(timer);
  }
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  analyze: (body: AnalyzeRequest) =>
    request<AnalyzeResponse>("/analyze", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  simulate: (body: SimulationRequest) =>
    request<SimulationResponse>("/simulate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  rewrite: (body: RewriteRequest) =>
    request<RewriteResponse>("/rewrite", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  chat: (body: ChatRequest) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}
