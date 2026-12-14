/**
 * Typed HTTP client backed directly by generated OpenAPI contracts (`./schema.d.ts`).
 */

import type { components } from "./schema";

export type HealthResponse = components["schemas"]["HealthResponse"];
export type ItemCreate = components["schemas"]["ItemCreate"];
export type ItemUpdate = components["schemas"]["ItemUpdate"];
export type ItemResponse = components["schemas"]["ItemResponse"];

async function parseErrorMessage(response: Response): Promise<string> {
  const fallback = `HTTP ${response.status} ${response.statusText}`.trim();
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.length > 0) {
      return body.detail;
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      const first = body.detail[0] as { msg?: unknown } | undefined;
      if (first && typeof first.msg === "string") {
        return first.msg;
      }
    }
  } catch {
    // Ignore non-JSON error payloads (e.g. proxy 500 text).
  }
  return fallback;
}

export async function fetchHealth(
  signal?: AbortSignal,
): Promise<HealthResponse> {
  const response = await fetch("/api/v1/health", { signal });
  if (!response.ok) {
    throw new Error(`HTTP ${response.status} ${response.statusText}`.trim());
  }
  return (await response.json()) as HealthResponse;
}

export async function fetchItems(
  signal?: AbortSignal,
): Promise<ItemResponse[]> {
  const response = await fetch("/api/v1/items", { signal });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ItemResponse[];
}

export async function createItem(payload: ItemCreate): Promise<ItemResponse> {
  const response = await fetch("/api/v1/items", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ItemResponse;
}

export async function updateItem(
  itemId: number,
  payload: ItemUpdate,
): Promise<ItemResponse> {
  const response = await fetch(`/api/v1/items/${itemId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ItemResponse;
}

export async function deleteItem(itemId: number): Promise<void> {
  const response = await fetch(`/api/v1/items/${itemId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
}
