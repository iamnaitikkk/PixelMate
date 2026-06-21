"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { storeSession, StoredUser } from "@/lib/auth";
import { GoogleSignInButton } from "@/components/GoogleSignInButton";

export default function SignupPage() {
  const router = useRouter();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const data = await api<{ token: string; user: StoredUser }>("/auth/signup", {
        method: "POST",
        body: JSON.stringify(form),
      });
      storeSession(data.token, data.user);
      router.push("/create");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed.");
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
      router.push("/create");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Google sign-in failed.");
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-[#f6f7ef] px-6">
      <form onSubmit={submit} className="w-full max-w-md border-2 border-ink bg-white p-8 shadow-crisp">
        <h1 className="text-3xl font-black">Sign Up</h1>
        <input className="mt-6 w-full border-2 border-ink px-4 py-3" placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <input className="mt-3 w-full border-2 border-ink px-4 py-3" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        <input className="mt-3 w-full border-2 border-ink px-4 py-3" placeholder="Password" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        {error && <p className="mt-3 font-bold text-coral">{error}</p>}
        <button className="press-crisp mt-6 w-full border-2 border-ink bg-mint px-4 py-3 font-black shadow-crisp">Create Account</button>

        <div className="my-5 flex items-center gap-3">
          <div className="h-px flex-1 bg-ink/20" />
          <span className="text-xs font-bold uppercase text-[#64748b]">or</span>
          <div className="h-px flex-1 bg-ink/20" />
        </div>
        <GoogleSignInButton text="signup_with" onCredential={handleGoogleCredential} onError={setError} />

        <p className="mt-5 font-semibold">
          Already have one? <Link className="font-black underline" href="/login">Login</Link>
        </p>
      </form>
    </main>
  );
}
