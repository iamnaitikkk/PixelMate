"use client";

import { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { api } from "@/lib/api";
import { getToken, useCurrentUser } from "@/lib/auth";
import { Check, X, Loader2, AtSign } from "lucide-react";
import { Header } from "@/components/Header";

type Status = "idle" | "checking" | "available" | "taken" | "invalid";

export default function SetupUsernamePage() {
  const router   = useRouter();
  const { user, ready } = useCurrentUser();
  const [username, setUsername] = useState("");
  const [status,   setStatus]   = useState<Status>("idle");
  const [saving,   setSaving]   = useState(false);
  const [error,    setError]    = useState("");

  // Redirect if already has username
  useEffect(() => {
    if (ready && user?.hasUsername) router.replace("/dashboard");
  }, [ready, user]);

  // Debounced availability check
  const checkAvail = useCallback(
    (() => {
      let t: ReturnType<typeof setTimeout>;
      return (val: string) => {
        clearTimeout(t);
        if (!val) { setStatus("idle"); return; }
        setStatus("checking");
        t = setTimeout(async () => {
          try {
            const res = await fetch(
              `${process.env.NEXT_PUBLIC_API_URL}/auth/check-username/${val}`
            );
            const data = await res.json();
            if (!data.available && data.reason) {
              setStatus("invalid");
            } else {
              setStatus(data.available ? "available" : "taken");
            }
          } catch { setStatus("idle"); }
        }, 450);
      };
    })(),
    []
  );

  function handleChange(val: string) {
    const clean = val.toLowerCase().replace(/[^a-z0-9_]/g, "");
    setUsername(clean);
    setError("");
    checkAvail(clean);
  }

  async function handleSubmit() {
    if (status !== "available") return;
    setSaving(true);
    setError("");
    try {
      await api("/auth/set-username", {
        method: "POST",
        body: JSON.stringify({ username }),
      });
      router.push("/dashboard");
    } catch (e: any) {
      setError(e.message || "Something went wrong");
    } finally {
      setSaving(false);
    }
  }

  const statusIcon = {
    idle:      null,
    checking:  <Loader2 className="h-4 w-4 animate-spin text-[var(--text-mute)]" />,
    available: <Check className="h-4 w-4 text-[var(--mint)]" />,
    taken:     <X className="h-4 w-4 text-[var(--coral)]" />,
    invalid:   <X className="h-4 w-4 text-[var(--coral)]" />,
  }[status];

  const statusText = {
    idle:      "",
    checking:  "Checking...",
    available: "✓ Available!",
    taken:     "Already taken",
    invalid:   "3–32 chars: letters, numbers, underscore only",
  }[status];

  return (
    <main className="min-h-screen bg-[var(--bg)]">
      <Header />
      <div className="mx-auto flex max-w-md flex-col items-center justify-center px-6 py-24">

        <div className="w-full border-2 border-[var(--border)] bg-[var(--bg-card)] p-8 shadow-theme">
          {/* Icon */}
          <div className="mb-6 inline-flex border-2 border-[var(--border)] bg-[var(--mint)] p-3 shadow-theme-sm">
            <AtSign className="h-6 w-6 text-[var(--text)]" />
          </div>

          <h1 className="font-pixel text-sm text-[var(--text)] leading-relaxed">
            Pick your<br />username
          </h1>
          <p className="mt-3 text-sm text-[var(--text-mute)]">
            Your public handle — this is how others find you on PixelMate.
          </p>

          <div className="mt-6">
            <div className={`flex items-center border-2 bg-[var(--bg)] ${
              status === "available" ? "border-[var(--mint)]" :
              status === "taken" || status === "invalid" ? "border-[var(--coral)]" :
              "border-[var(--border)]"
            }`}>
              <span className="pl-3 font-pixel text-[10px] text-[var(--text-mute)]">@</span>
              <input
                className="flex-1 bg-transparent px-2 py-3 font-pixel text-xs text-[var(--text)] outline-none placeholder:text-[var(--text-mute)]"
                placeholder="yourname"
                value={username}
                onChange={e => handleChange(e.target.value)}
                maxLength={32}
                autoFocus
                onKeyDown={e => e.key === "Enter" && handleSubmit()}
              />
              <div className="pr-3">{statusIcon}</div>
            </div>

            {statusText && (
              <p className={`mt-2 font-pixel text-[9px] ${
                status === "available" ? "text-[var(--mint)]" : "text-[var(--coral)]"
              }`}>
                {statusText}
              </p>
            )}
            {error && (
              <p className="mt-2 font-pixel text-[9px] text-[var(--coral)]">{error}</p>
            )}
          </div>

          <p className="mt-4 font-pixel text-[8px] text-[var(--text-mute)]">
            pixelmate.app/u/{username || "yourname"}
          </p>

          <button
            onClick={handleSubmit}
            disabled={status !== "available" || saving}
            className={`press-crisp mt-6 w-full border-2 border-[var(--border)] px-4 py-3 font-pixel text-[10px] shadow-theme transition-opacity ${
              status === "available" && !saving
                ? "bg-[var(--mint)] text-[var(--text)]"
                : "cursor-not-allowed bg-[var(--section-alt)] text-[var(--text-mute)] opacity-60"
            }`}
          >
            {saving ? "Saving..." : "Claim Username →"}
          </button>

          <button
            onClick={() => router.push("/dashboard")}
            className="mt-3 w-full text-center font-pixel text-[8px] text-[var(--text-mute)] underline"
          >
            Skip for now
          </button>
        </div>

        <p className="mt-6 font-pixel text-[8px] text-[var(--text-mute)] text-center leading-relaxed">
          You can change this later from your profile settings.
        </p>
      </div>
    </main>
  );
}
