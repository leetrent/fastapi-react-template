/**
 * Typed HTTP client backed directly by generated OpenAPI contracts (`./schema.d.ts`).
 */

import type { components } from "./schema";

export type HealthResponse = components["schemas"]["HealthResponse"];
export type RegisterRequest = components["schemas"]["RegisterRequest"];
export type LoginRequest = components["schemas"]["LoginRequest"];
export type UserResponse = components["schemas"]["UserResponse"];
export type AuthSessionResponse = components["schemas"]["AuthSessionResponse"];
export type MfaSetupResponse = components["schemas"]["MfaSetupResponse"];
export type MfaVerifyRequest = components["schemas"]["MfaVerifyRequest"];
export type MfaEnableResponse = components["schemas"]["MfaEnableResponse"];
export type MfaRecoveryRequest = components["schemas"]["MfaRecoveryRequest"];
export type ItemCreate = components["schemas"]["ItemCreate"];
export type ItemUpdate = components["schemas"]["ItemUpdate"];
export type ItemResponse = components["schemas"]["ItemResponse"];

const TOKEN_STORAGE_KEY = "app_session_token";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browsing contexts.
  }
}

function authHeaders(token: string, json = false): HeadersInit {
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
  };
  if (json) {
    headers["Content-Type"] = "application/json";
  }
  return headers;
}

async function toApiError(response: Response): Promise<ApiError> {
  const fallback = `HTTP ${response.status} ${response.statusText}`.trim();
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.length > 0) {
      return new ApiError(response.status, body.detail);
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: unknown } | undefined;
      if (first && typeof first.msg === "string") {
        return new ApiError(response.status, first.msg);
      }
    }
  } catch {
    // Ignore non-JSON error payloads.
  }
  return new ApiError(response.status, fallback);
}

export async function fetchHealth(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  const response = await fetch("/api/v1/health", { signal });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as HealthResponse;
}

export async function registerUser(
  payload: RegisterRequest,
): Promise<AuthSessionResponse> {
  const response = await fetch("/api/v1/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as AuthSessionResponse;
}

export async function loginUser(
  payload: LoginRequest,
): Promise<AuthSessionResponse> {
  const response = await fetch("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as AuthSessionResponse;
}

export async function fetchCurrentSession(
  token: string,
  signal?: AbortSignal,
): Promise<AuthSessionResponse> {
  const response = await fetch("/api/v1/auth/me", {
    headers: authHeaders(token),
    signal,
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as AuthSessionResponse;
}

export async function logoutUser(token: string): Promise<void> {
  const response = await fetch("/api/v1/auth/logout", {
    method: "POST",
    headers: authHeaders(token),
  });
  if (!response.ok && response.status !== 401) {
    throw await toApiError(response);
  }
}

export async function setupMfa(
  token: string,
  regenerate = false,
): Promise<MfaSetupResponse> {
  const query = regenerate ? "?regenerate=true" : "";
  const response = await fetch(`/api/v1/auth/mfa/setup${query}`, {
    method: "POST",
    headers: authHeaders(token),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as MfaSetupResponse;
}

export async function enableMfa(
  token: string,
  payload: MfaVerifyRequest,
): Promise<MfaEnableResponse> {
  const response = await fetch("/api/v1/auth/mfa/enable", {
    method: "POST",
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as MfaEnableResponse;
}

export async function verifyMfa(
  token: string,
  payload: MfaVerifyRequest,
): Promise<AuthSessionResponse> {
  const response = await fetch("/api/v1/auth/mfa/verify", {
    method: "POST",
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as AuthSessionResponse;
}

export async function recoverMfa(
  token: string,
  payload: MfaRecoveryRequest,
): Promise<AuthSessionResponse> {
  const response = await fetch("/api/v1/auth/mfa/recover", {
    method: "POST",
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as AuthSessionResponse;
}

export async function fetchItems(
  token: string,
  signal?: AbortSignal,
): Promise<ItemResponse[]> {
  const response = await fetch("/api/v1/items", {
    headers: authHeaders(token),
    signal,
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as ItemResponse[];
}

export async function createItem(
  token: string,
  payload: ItemCreate,
): Promise<ItemResponse> {
  const response = await fetch("/api/v1/items", {
    method: "POST",
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as ItemResponse;
}

export async function updateItem(
  token: string,
  itemId: number,
  payload: ItemUpdate,
): Promise<ItemResponse> {
  const response = await fetch(`/api/v1/items/${itemId}`, {
    method: "PATCH",
    headers: authHeaders(token, true),
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
  return (await response.json()) as ItemResponse;
}

export async function deleteItem(
  token: string,
  itemId: number,
): Promise<void> {
  const response = await fetch(`/api/v1/items/${itemId}`, {
    method: "DELETE",
    headers: authHeaders(token),
  });
  if (!response.ok) {
    throw await toApiError(response);
  }
}
