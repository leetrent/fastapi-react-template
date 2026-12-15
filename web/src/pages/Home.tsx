import { type FormEvent, useCallback, useEffect, useState } from "react";

import {
  ApiError,
  type AuthSessionResponse,
  type HealthResponse,
  type ItemResponse,
  createItem,
  deleteItem,
  fetchCurrentSession,
  fetchHealth,
  fetchItems,
  getStoredToken,
  logoutUser,
  setStoredToken,
  updateItem,
} from "../api/client";
import { AuthMfaCard } from "../components/ui/AuthMfaCard";

type HealthState =
  | { kind: "loading" }
  | { kind: "online"; data: HealthResponse }
  | { kind: "error"; message: string };

export function Home() {
  const [health, setHealth] = useState<HealthState>({ kind: "loading" });

  const [session, setSession] = useState<AuthSessionResponse | null>(null);
  const [authRestoring, setAuthRestoring] = useState<boolean>(true);
  const [pendingRecoveryCodes, setPendingRecoveryCodes] = useState<
    string[] | null
  >(null);

  const [items, setItems] = useState<ItemResponse[]>([]);
  const [itemsLoading, setItemsLoading] = useState<boolean>(false);
  const [itemsError, setItemsError] = useState<string | null>(null);

  const [newTitle, setNewTitle] = useState<string>("");
  const [newDescription, setNewDescription] = useState<string>("");
  const [submitting, setSubmitting] = useState<boolean>(false);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState<string>("");
  const [editDescription, setEditDescription] = useState<string>("");
  const [busyItemId, setBusyItemId] = useState<number | null>(null);

  const clearClientSession = useCallback(() => {
    setStoredToken(null);
    setSession(null);
    setPendingRecoveryCodes(null);
    setItems([]);
    setItemsError(null);
  }, []);

  const applySession = useCallback((next: AuthSessionResponse) => {
    setStoredToken(next.access_token);
    setSession(next);
  }, []);

  const checkHealth = useCallback(async (signal?: AbortSignal) => {
    setHealth({ kind: "loading" });
    try {
      const data = await fetchHealth(signal);
      setHealth({ kind: "online", data });
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        return;
      }
      const message =
        err instanceof Error ? err.message : "Unable to reach backend API";
      setHealth({ kind: "error", message });
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void checkHealth(controller.signal);

    const savedToken = getStoredToken();
    if (!savedToken) {
      setAuthRestoring(false);
    } else {
      void fetchCurrentSession(savedToken, controller.signal)
        .then((restored) => {
          setSession(restored);
        })
        .catch((err: unknown) => {
          if (err instanceof DOMException && err.name === "AbortError") {
            return;
          }
          setStoredToken(null);
          setSession(null);
        })
        .finally(() => {
          setAuthRestoring(false);
        });
    }

    return () => {
      controller.abort();
    };
  }, [checkHealth]);

  const activeMfaToken =
    session && session.user.mfa_enabled && session.mfa_verified
      ? session.access_token
      : null;

  const loadItems = useCallback(
    async (token: string, signal?: AbortSignal) => {
      setItemsLoading(true);
      setItemsError(null);
      try {
        const data = await fetchItems(token, signal);
        setItems(data);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        if (err instanceof ApiError && err.status === 401) {
          clearClientSession();
          return;
        }
        const message =
          err instanceof Error ? err.message : "Unable to load items";
        setItemsError(message);
      } finally {
        setItemsLoading(false);
      }
    },
    [clearClientSession],
  );

  useEffect(() => {
    if (!activeMfaToken) {
      setItems([]);
      return;
    }
    const controller = new AbortController();
    void loadItems(activeMfaToken, controller.signal);
    return () => {
      controller.abort();
    };
  }, [activeMfaToken, loadItems]);

  async function handleLogout() {
    const token = session?.access_token;
    clearClientSession();
    if (token) {
      try {
        await logoutUser(token);
      } catch {
        // Local state is already cleared.
      }
    }
  }

  async function handleCreateItem(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeMfaToken || !newTitle.trim() || submitting) {
      return;
    }

    setSubmitting(true);
    setItemsError(null);
    try {
      const created = await createItem(activeMfaToken, {
        title: newTitle,
        description: newDescription,
        completed: false,
      });
      setItems((prev) => [created, ...prev]);
      setNewTitle("");
      setNewDescription("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearClientSession();
        return;
      }
      setItemsError(
        err instanceof Error ? err.message : "Failed to create item",
      );
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleCompleted(item: ItemResponse) {
    if (!activeMfaToken) {
      return;
    }
    setBusyItemId(item.id);
    setItemsError(null);
    try {
      const updated = await updateItem(activeMfaToken, item.id, {
        completed: !item.completed,
      });
      setItems((prev) =>
        prev.map((row) => (row.id === updated.id ? updated : row)),
      );
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearClientSession();
        return;
      }
      setItemsError(
        err instanceof Error ? err.message : "Failed to update item",
      );
    } finally {
      setBusyItemId(null);
    }
  }

  function startEditing(item: ItemResponse) {
    setEditingId(item.id);
    setEditTitle(item.title);
    setEditDescription(item.description);
    setItemsError(null);
  }

  function cancelEditing() {
    setEditingId(null);
    setEditTitle("");
    setEditDescription("");
  }

  async function handleSaveEdit(itemId: number) {
    if (!activeMfaToken) {
      return;
    }
    if (!editTitle.trim()) {
      setItemsError("Item title must not be blank.");
      return;
    }

    setBusyItemId(itemId);
    setItemsError(null);
    try {
      const updated = await updateItem(activeMfaToken, itemId, {
        title: editTitle,
        description: editDescription,
      });
      setItems((prev) =>
        prev.map((row) => (row.id === updated.id ? updated : row)),
      );
      cancelEditing();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearClientSession();
        return;
      }
      setItemsError(err instanceof Error ? err.message : "Failed to save item");
    } finally {
      setBusyItemId(null);
    }
  }

  async function handleDeleteItem(itemId: number) {
    if (!activeMfaToken) {
      return;
    }
    setBusyItemId(itemId);
    setItemsError(null);
    try {
      await deleteItem(activeMfaToken, itemId);
      setItems((prev) => prev.filter((row) => row.id !== itemId));
      if (editingId === itemId) {
        cancelEditing();
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        clearClientSession();
        return;
      }
      setItemsError(
        err instanceof Error ? err.message : "Failed to delete item",
      );
    } finally {
      setBusyItemId(null);
    }
  }

  const showItemsCrud =
    activeMfaToken !== null && pendingRecoveryCodes === null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/60 px-6 py-4">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">
              app
            </h1>
            <p className="text-xs text-slate-400">
              Full-Stack FastAPI + React TypeScript Monorepo Starter
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {session && (
              <>
                <div className="flex items-center gap-2 rounded-full border border-slate-800 bg-slate-950/80 px-3 py-1 text-xs">
                  <span className="text-slate-300">{session.user.email}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${
                      session.mfa_verified
                        ? "bg-emerald-500/15 text-emerald-300"
                        : "bg-amber-500/15 text-amber-300"
                    }`}
                  >
                    {session.mfa_verified ? "MFA Verified" : "MFA Pending"}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => void handleLogout()}
                  className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-medium text-slate-100 transition hover:border-rose-500/40 hover:bg-rose-500/15 hover:text-rose-200"
                >
                  Log Out
                </button>
              </>
            )}
            <StatusBadge health={health} />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl space-y-8 px-6 py-10">
        <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
          <div className="flex items-center justify-between gap-4">
            <div>
              <h2 className="text-sm font-medium text-slate-200">
                Backend Connectivity (`GET /api/v1/health`)
              </h2>
              <p className="mt-1 text-xs text-slate-400">
                End-to-end health verification via Vite `/api` dev proxy.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void checkHealth()}
              className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
            >
              Refresh Status
            </button>
          </div>

          <div className="mt-5 rounded-lg border border-slate-800/80 bg-slate-950/70 p-4 font-mono text-xs">
            {health.kind === "loading" && (
              <p className="text-slate-400">Checking backend health...</p>
            )}
            {health.kind === "online" && (
              <dl className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <div>
                  <dt className="text-slate-500">status</dt>
                  <dd className="mt-0.5 text-emerald-400">
                    {health.data.status}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">service</dt>
                  <dd className="mt-0.5 text-slate-200">
                    {health.data.service}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500">version</dt>
                  <dd className="mt-0.5 text-slate-200">
                    {health.data.version}
                  </dd>
                </div>
              </dl>
            )}
            {health.kind === "error" && (
              <p className="text-rose-400">
                Backend unreachable: {health.message}
              </p>
            )}
          </div>
        </section>

        {authRestoring ? (
          <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6 font-mono text-xs text-slate-400">
            Restoring authenticated session...
          </section>
        ) : !showItemsCrud ? (
          <AuthMfaCard
            session={session}
            pendingRecoveryCodes={pendingRecoveryCodes}
            onSessionUpdated={applySession}
            onMfaEnabled={(upgraded, codes) => {
              applySession(upgraded);
              setPendingRecoveryCodes(codes);
            }}
            onAcknowledgeRecoveryCodes={() => setPendingRecoveryCodes(null)}
          />
        ) : (
          <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
            <div className="flex items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <h2 className="text-sm font-medium text-slate-200">
                    Protected Items Persistence (`/api/v1/items`)
                  </h2>
                  <span className="rounded-full border border-slate-700 bg-slate-800/80 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                    {items.length}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-400">
                  User-scoped CRUD gated behind an Argon2id + TOTP MFA-verified
                  session.
                </p>
              </div>
              <button
                type="button"
                onClick={() => void loadItems(activeMfaToken)}
                className="rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
              >
                Refresh Items
              </button>
            </div>

            <form
              onSubmit={(event) => void handleCreateItem(event)}
              className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-12"
            >
              <input
                type="text"
                value={newTitle}
                onChange={(event) => setNewTitle(event.target.value)}
                placeholder="Item title (required)"
                maxLength={200}
                required
                aria-label="Item title"
                className="rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none sm:col-span-4"
              />
              <input
                type="text"
                value={newDescription}
                onChange={(event) => setNewDescription(event.target.value)}
                placeholder="Optional description"
                maxLength={1000}
                aria-label="Item description"
                className="rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none sm:col-span-6"
              />
              <button
                type="submit"
                disabled={submitting || !newTitle.trim()}
                className="rounded-md bg-emerald-600 px-3 py-2 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50 sm:col-span-2"
              >
                {submitting ? "Adding..." : "Add Item"}
              </button>
            </form>

            {itemsError && (
              <div className="mt-4 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                {itemsError}
              </div>
            )}

            <div className="mt-5 space-y-2.5">
              {itemsLoading ? (
                <p className="rounded-lg border border-slate-800/80 bg-slate-950/70 p-4 font-mono text-xs text-slate-400">
                  Loading your items...
                </p>
              ) : items.length === 0 ? (
                <p className="rounded-lg border border-slate-800/80 bg-slate-950/70 p-4 text-xs text-slate-400">
                  No items persisted for your account yet. Add an item above to
                  verify MFA-protected CRUD.
                </p>
              ) : (
                items.map((item) => {
                  const isEditing = editingId === item.id;
                  const isBusy = busyItemId === item.id;

                  return (
                    <div
                      key={item.id}
                      className="rounded-lg border border-slate-800/90 bg-slate-950/70 p-4"
                    >
                      {isEditing ? (
                        <div className="space-y-3">
                          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                            <input
                              type="text"
                              value={editTitle}
                              onChange={(event) =>
                                setEditTitle(event.target.value)
                              }
                              maxLength={200}
                              aria-label="Edit item title"
                              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100 focus:border-emerald-500 focus:outline-none"
                            />
                            <input
                              type="text"
                              value={editDescription}
                              onChange={(event) =>
                                setEditDescription(event.target.value)
                              }
                              maxLength={1000}
                              placeholder="Optional description"
                              aria-label="Edit item description"
                              className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                            />
                          </div>
                          <div className="flex items-center justify-end gap-2">
                            <button
                              type="button"
                              onClick={cancelEditing}
                              disabled={isBusy}
                              className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-300 transition hover:bg-slate-700"
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleSaveEdit(item.id)}
                              disabled={isBusy || !editTitle.trim()}
                              className="rounded-md bg-emerald-600 px-2.5 py-1 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:opacity-50"
                            >
                              {isBusy ? "Saving..." : "Save"}
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                          <div className="flex items-start gap-3">
                            <input
                              type="checkbox"
                              checked={item.completed}
                              disabled={isBusy}
                              onChange={() => void handleToggleCompleted(item)}
                              aria-label={`Mark ${item.title} completed`}
                              className="mt-0.5 h-4 w-4 cursor-pointer rounded border-slate-600 bg-slate-900 accent-emerald-500"
                            />
                            <div>
                              <div className="flex items-center gap-2">
                                <span
                                  className={`text-sm font-medium ${
                                    item.completed
                                      ? "text-slate-500 line-through"
                                      : "text-slate-100"
                                  }`}
                                >
                                  {item.title}
                                </span>
                                <span className="font-mono text-[11px] text-slate-500">
                                  #{item.id}
                                </span>
                              </div>
                              {item.description && (
                                <p className="mt-0.5 text-xs text-slate-400">
                                  {item.description}
                                </p>
                              )}
                            </div>
                          </div>

                          <div className="flex items-center gap-2 self-end sm:self-center">
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => startEditing(item)}
                              className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              disabled={isBusy}
                              onClick={() => void handleDeleteItem(item.id)}
                              className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2.5 py-1 text-xs text-rose-300 transition hover:bg-rose-500/20 disabled:opacity-50"
                            >
                              Delete
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function StatusBadge({ health }: { health: HealthState }) {
  if (health.kind === "loading") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-slate-700 bg-slate-800/80 px-3 py-1 text-xs text-slate-300">
        <span className="h-2 w-2 animate-pulse rounded-full bg-amber-400" />
        Connecting
      </span>
    );
  }

  if (health.kind === "online") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs text-emerald-300">
        <span className="h-2 w-2 rounded-full bg-emerald-400" />
        Backend Online (v{health.data.version})
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-rose-500/30 bg-rose-500/10 px-3 py-1 text-xs text-rose-300">
      <span className="h-2 w-2 rounded-full bg-rose-400" />
      Backend Offline
    </span>
  );
}
