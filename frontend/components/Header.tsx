"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Sparkles, LogOut, User } from "lucide-react";
import { clearSession, useCurrentUser } from "@/lib/auth";

export function Header() {
  const router = useRouter();
  const { user, ready } = useCurrentUser();

  function logout() {
    clearSession();
    router.push("/login");
  }

  return (
    <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-6 py-5">
      <Link href="/" className="flex items-center gap-2 text-xl font-black text-ink">
        <Sparkles className="h-6 w-6 text-coral" />
        PixelMate
      </Link>
      <nav className="flex items-center gap-3 text-sm font-bold">
        <Link href="/dashboard" className="px-3 py-2 text-ink">
          Dashboard
        </Link>
        <Link href="/playground" className="px-3 py-2 text-ink">
          Playground
        </Link>

        {/* Avoid a login/logout flash on first paint: render nothing in
            this slot until we've checked localStorage client-side. */}
        {!ready ? null : user ? (
          <>
            <span className="press-crisp-sm inline-flex items-center gap-2 border-2 border-ink bg-white px-4 py-2 shadow-[3px_3px_0_#12151f]">
              <User className="h-4 w-4" />
              {user.name}
            </span>
            <button
              onClick={logout}
              title="Log out"
              className="press-crisp-sm inline-flex items-center gap-2 border-2 border-ink bg-coral px-4 py-2 font-black text-white shadow-[3px_3px_0_#12151f]"
            >
              <LogOut className="h-4 w-4" />
              Logout
            </button>
          </>
        ) : (
          <Link href="/login" className="press-crisp-sm border-2 border-ink bg-white px-4 py-2 shadow-crisp">
            Login
          </Link>
        )}
      </nav>
    </header>
  );
}
