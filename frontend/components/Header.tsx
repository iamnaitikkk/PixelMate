"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, User, Sun, Moon, Gamepad2 } from "lucide-react";
import { clearSession, useCurrentUser } from "@/lib/auth";
import { useEffect, useState } from "react";

export function Header() {
  const router = useRouter();
  const { user, ready } = useCurrentUser();
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("pm-theme");
    if (saved === "dark") { document.documentElement.classList.add("dark"); setDark(true); }
  }, []);

  function toggleTheme() {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("pm-theme", next ? "dark" : "light");
  }

  function logout() {
    clearSession();
    router.push("/login");
  }

  return (
    <header className="w-full border-b-2 border-[var(--border)] bg-[var(--bg-card)] px-6 py-4">
      <div className="mx-auto flex max-w-6xl items-center justify-between">
        {/* Logo */}
        <Link href="/" className="flex items-center gap-2 font-pixel text-sm text-[var(--text)]">
          <div className="border-2 border-[var(--border)] bg-[var(--mint)] p-1.5 shadow-theme-sm">
            <Gamepad2 className="h-4 w-4 text-[var(--text)]" />
          </div>
          PixelMate
        </Link>

        {/* Nav */}
        <nav className="flex items-center gap-2 text-xs font-black">
          <Link href="/dashboard"
            className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-2 shadow-theme-sm text-[var(--text)] hover:bg-[var(--amber)] transition-colors">
            DASHBOARD
          </Link>
          <Link href="/feed"
            className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-2 shadow-theme-sm text-[var(--text)] hover:bg-[var(--coral)] transition-colors">
            FEED
          </Link>
          <Link href="/playground"
            className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-2 shadow-theme-sm text-[var(--text)] hover:bg-[var(--mint)] transition-colors">
            PLAYGROUND
          </Link>

          {/* Theme toggle */}
          <button onClick={toggleTheme}
            className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--amber)] p-2 shadow-theme-sm">
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {!ready ? null : user ? (
            <>
              <span className="press-crisp-sm inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-2 shadow-theme-sm text-[var(--text)]">
                <User className="h-3.5 w-3.5" />{user.name}
              </span>
              <button onClick={logout}
                className="press-crisp-sm inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--coral)] px-3 py-2 font-black text-white shadow-theme-sm">
                <LogOut className="h-3.5 w-3.5" />LOGOUT
              </button>
            </>
          ) : (
            <Link href="/login"
              className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-2 shadow-theme-sm text-[var(--text)]">
              LOGIN
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
