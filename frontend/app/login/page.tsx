"use client";

import { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { storeSession, StoredUser } from "@/lib/auth";
import { GoogleSignInButton } from "@/components/GoogleSignInButton";

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}

function LoginForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const sessionExpired = searchParams.get("reason") === "session-expired";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const data = await api<{ token: string; user: StoredUser }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      storeSession(data.token, data.user);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    }
  }

  async function handleGoogleCredential(credential: string) {
    setError("");
    try {
      const data = await api<{ token: string; user: StoredUser }>("/auth/google", {
        method: "POST",
        body: JSON.stringify({ credential }),
      });
      storeSession(data.token, data.user);
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed.");
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-[#f6f7ef] px-6">
      <form onSubmit={submit} className="w-full max-w-md border-2 border-ink bg-white p-8 shadow-crisp">
        <h1 className="text-3xl font-black">Login</h1>
        {sessionExpired && (
          <p className="mt-4 border-2 border-ink bg-amber px-4 py-3 font-bold">
            Your session timed out — please log in again to continue.
          </p>
        )}
        <input className="mt-6 w-full border-2 border-ink px-4 py-3" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <input className="mt-3 w-full border-2 border-ink px-4 py-3" placeholder="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p className="mt-3 font-bold text-coral">{error}</p>}
        <button className="press-crisp mt-6 w-full border-2 border-ink bg-mint px-4 py-3 font-black shadow-crisp">Login</button>

        <div className="my-5 flex items-center gap-3">
          <div className="h-px flex-1 bg-ink/20" />
          <span className="text-xs font-bold uppercase text-[#64748b]">or</span>
          <div className="h-px flex-1 bg-ink/20" />
        </div>
        <GoogleSignInButton text="signin_with" onCredential={handleGoogleCredential} onError={setError} />

        <p className="mt-5 font-semibold">
          New here? <Link className="font-black underline" href="/signup">Create an account</Link>
        </p>
      </form>
    </main>
  );
}
