import { QRCodeSVG } from "qrcode.react";
import { type FormEvent, useEffect, useState } from "react";

import {
  type AuthSessionResponse,
  type MfaSetupResponse,
  enableMfa,
  loginUser,
  recoverMfa,
  registerUser,
  setupMfa,
  verifyMfa,
} from "../../api/client";

interface AuthMfaCardProps {
  session: AuthSessionResponse | null;
  pendingRecoveryCodes: string[] | null;
  onSessionUpdated: (next: AuthSessionResponse) => void;
  onMfaEnabled: (next: AuthSessionResponse, recoveryCodes: string[]) => void;
  onAcknowledgeRecoveryCodes: () => void;
}

export function AuthMfaCard({
  session,
  pendingRecoveryCodes,
  onSessionUpdated,
  onMfaEnabled,
  onAcknowledgeRecoveryCodes,
}: AuthMfaCardProps) {
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState<string>("");
  const [password, setPassword] = useState<string>("");

  const [mfaSetup, setMfaSetup] = useState<MfaSetupResponse | null>(null);
  const [setupLoading, setSetupLoading] = useState<boolean>(false);

  const [totpCode, setTotpCode] = useState<string>("");
  const [useRecoveryCode, setUseRecoveryCode] = useState<boolean>(false);
  const [recoveryInput, setRecoveryInput] = useState<string>("");

  const [busy, setBusy] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedLabel, setCopiedLabel] = useState<string | null>(null);

  const needsEnrollment =
    session !== null &&
    !session.user.mfa_enabled &&
    pendingRecoveryCodes === null;
  const activeToken = session?.access_token ?? null;

  useEffect(() => {
    if (!needsEnrollment || !activeToken) {
      setMfaSetup(null);
      return;
    }

    let cancelled = false;
    setSetupLoading(true);
    setError(null);

    void setupMfa(activeToken)
      .then((data) => {
        if (!cancelled) {
          setMfaSetup(data);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : "Failed to provision TOTP secret",
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setSetupLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [needsEnrollment, activeToken]);

  async function copyToClipboard(text: string, label: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedLabel(label);
      window.setTimeout(() => {
        setCopiedLabel((current) => (current === label ? null : current));
      }, 2000);
    } catch {
      // Clipboard API unavailable.
    }
  }

  async function handleCredentialSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const nextSession =
        authMode === "register"
          ? await registerUser({ email, password })
          : await loginUser({ email, password });
      setPassword("");
      setTotpCode("");
      setRecoveryInput("");
      setUseRecoveryCode(false);
      onSessionUpdated(nextSession);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleEnableMfa(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session || busy) {
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const result = await enableMfa(session.access_token, { code: totpCode });
      setTotpCode("");
      onMfaEnabled(result.session, result.recovery_codes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "MFA verification failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyChallenge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!session || busy) {
      return;
    }

    setBusy(true);
    setError(null);
    try {
      const upgraded = useRecoveryCode
        ? await recoverMfa(session.access_token, {
            recovery_code: recoveryInput,
          })
        : await verifyMfa(session.access_token, { code: totpCode });
      setTotpCode("");
      setRecoveryInput("");
      onSessionUpdated(upgraded);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Second-factor verification failed",
      );
    } finally {
      setBusy(false);
    }
  }

  if (pendingRecoveryCodes !== null) {
    return (
      <section className="rounded-xl border border-amber-500/40 bg-slate-900/60 p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <h2 className="text-sm font-semibold text-amber-300">
              Save Your Single-Use Backup Recovery Codes
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              TOTP MFA is now active! Store these 8 single-use recovery codes in
              a safe place. Each code can be used once to sign in if you lose
              access to your authenticator app.
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              void copyToClipboard(pendingRecoveryCodes.join("\n"), "codes")
            }
            className="shrink-0 rounded-md border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:bg-slate-700"
          >
            {copiedLabel === "codes" ? "Copied!" : "Copy All Codes"}
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2 rounded-lg border border-slate-800 bg-slate-950/80 p-4 font-mono text-xs text-emerald-300 sm:grid-cols-4">
          {pendingRecoveryCodes.map((code) => (
            <div
              key={code}
              className="rounded border border-slate-800/90 bg-slate-900/70 px-2.5 py-1.5 text-center"
            >
              {code}
            </div>
          ))}
        </div>

        <div className="mt-5 flex justify-end">
          <button
            type="button"
            onClick={onAcknowledgeRecoveryCodes}
            className="rounded-md bg-emerald-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-emerald-500"
          >
            I&apos;ve Saved My Recovery Codes — Continue
          </button>
        </div>
      </section>
    );
  }

  if (session === null) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-sm font-medium text-slate-200">
              Authentication Required (`/api/v1/auth`)
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Sign in or create an account with Argon2id + TOTP MFA to unlock
              protected Items CRUD.
            </p>
          </div>
          <div className="inline-flex rounded-lg border border-slate-800 bg-slate-950 p-1 text-xs">
            <button
              type="button"
              onClick={() => {
                setAuthMode("login");
                setError(null);
              }}
              className={`rounded-md px-3 py-1 font-medium transition ${
                authMode === "login"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setAuthMode("register");
                setError(null);
              }}
              className={`rounded-md px-3 py-1 font-medium transition ${
                authMode === "register"
                  ? "bg-slate-800 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              Create Account
            </button>
          </div>
        </div>

        <form
          onSubmit={(event) => void handleCredentialSubmit(event)}
          className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-12"
        >
          <input
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="you@example.com"
            required
            autoComplete="email"
            aria-label="Email address"
            className="rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none sm:col-span-5"
          />
          <input
            type="password"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder={
              authMode === "register"
                ? "Password (min 8 characters)"
                : "Password"
            }
            minLength={authMode === "register" ? 8 : 1}
            maxLength={128}
            required
            autoComplete={
              authMode === "register" ? "new-password" : "current-password"
            }
            aria-label="Password"
            className="rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none sm:col-span-5"
          />
          <button
            type="submit"
            disabled={busy || !email.trim() || !password}
            className="rounded-md bg-emerald-600 px-3 py-2 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50 sm:col-span-2"
          >
            {busy
              ? "Submitting..."
              : authMode === "register"
                ? "Sign Up"
                : "Sign In"}
          </button>
        </form>

        {error && (
          <div className="mt-4 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {error}
          </div>
        )}
      </section>
    );
  }

  if (!session.user.mfa_enabled) {
    return (
      <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
        <h2 className="text-sm font-medium text-slate-200">
          Enroll TOTP Multi-Factor Authentication (`/api/v1/auth/mfa/setup`)
        </h2>
        <p className="mt-1 text-xs text-slate-400">
          Scan the QR code below with Google Authenticator, Microsoft
          Authenticator, 1Password, or Authy, then enter the 6-digit code to
          activate MFA and unlock Items CRUD.
        </p>

        {setupLoading ? (
          <p className="mt-5 font-mono text-xs text-slate-400">
            Provisioning TOTP secret...
          </p>
        ) : (
          mfaSetup && (
            <div className="mt-5 flex flex-col items-start gap-6 sm:flex-row sm:items-center">
              <div className="rounded-xl bg-white p-3 shadow">
                <QRCodeSVG value={mfaSetup.otpauth_uri} size={168} />
              </div>

              <div className="flex-1 space-y-4">
                <div>
                  <p className="text-xs font-medium text-slate-300">
                    Manual Setup Key (Base32)
                  </p>
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <code className="rounded-md border border-slate-800 bg-slate-950 px-3 py-1.5 font-mono text-xs text-emerald-300">
                      {mfaSetup.secret}
                    </code>
                    <button
                      type="button"
                      onClick={() =>
                        void copyToClipboard(mfaSetup.secret, "secret")
                      }
                      className="rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1.5 text-xs text-slate-200 transition hover:bg-slate-700"
                    >
                      {copiedLabel === "secret" ? "Copied!" : "Copy Key"}
                    </button>
                  </div>
                </div>

                <form
                  onSubmit={(event) => void handleEnableMfa(event)}
                  className="flex flex-wrap items-center gap-2.5"
                >
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    value={totpCode}
                    onChange={(event) => setTotpCode(event.target.value)}
                    placeholder="6-digit code (e.g. 123456)"
                    maxLength={12}
                    required
                    aria-label="6-digit authenticator code"
                    className="w-52 rounded-md border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
                  />
                  <button
                    type="submit"
                    disabled={busy || totpCode.trim().length < 6}
                    className="rounded-md bg-emerald-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {busy ? "Verifying..." : "Verify & Enable MFA"}
                  </button>
                </form>
              </div>
            </div>
          )
        )}

        {error && (
          <div className="mt-4 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {error}
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/50 p-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-sm font-medium text-slate-200">
            Second-Factor Verification Required
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            {useRecoveryCode
              ? "Enter one of your single-use XXXX-XXXX backup recovery codes."
              : `Enter the current 6-digit code from your authenticator app for ${session.user.email}.`}
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setUseRecoveryCode((prev) => !prev);
            setError(null);
          }}
          className="self-start text-xs font-medium text-emerald-400 underline-offset-4 hover:underline sm:self-center"
        >
          {useRecoveryCode
            ? "Use 6-digit authenticator code instead"
            : "Use a backup recovery code instead"}
        </button>
      </div>

      <form
        onSubmit={(event) => void handleVerifyChallenge(event)}
        className="mt-5 flex flex-wrap items-center gap-2.5"
      >
        {useRecoveryCode ? (
          <input
            type="text"
            value={recoveryInput}
            onChange={(event) => setRecoveryInput(event.target.value)}
            placeholder="XXXX-XXXX"
            maxLength={32}
            required
            aria-label="Backup recovery code"
            className="w-56 rounded-md border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs uppercase text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
        ) : (
          <input
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            value={totpCode}
            onChange={(event) => setTotpCode(event.target.value)}
            placeholder="6-digit code"
            maxLength={12}
            required
            aria-label="6-digit authenticator code"
            className="w-56 rounded-md border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-xs text-slate-100 placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
        )}
        <button
          type="submit"
          disabled={
            busy ||
            (useRecoveryCode
              ? recoveryInput.trim().length < 4
              : totpCode.trim().length < 6)
          }
          className="rounded-md bg-emerald-600 px-4 py-2 text-xs font-medium text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Verifying..." : "Verify & Unlock"}
        </button>
      </form>

      {error && (
        <div className="mt-4 rounded-md border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {error}
        </div>
      )}
    </section>
  );
}
