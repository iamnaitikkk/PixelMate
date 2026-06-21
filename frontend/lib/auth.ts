"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

export type StoredUser = { id: number; name: string; email: string };

const TOKEN_KEY = "pixelmate_token";
const USER_KEY = "pixelmate_user";

export function getStoredToken() {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function getStoredUser(): StoredUser | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as StoredUser;
  } catch {
    return null;
  }
}

export function storeSession(token: string, user: StoredUser) {
  localStorage.setItem(TOKEN_KEY, token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
  // Let any mounted components (like the Header) in this same tab know
  // the session changed, since the native "storage" event only fires
  // for other tabs/windows, not the one that made the change.
  window.dispatchEvent(new Event("pixelmate-auth-change"));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
  window.dispatchEvent(new Event("pixelmate-auth-change"));
}

/** Live-updating hook for the currently logged-in user (or null). Re-reads
 * from localStorage on mount and whenever the session changes, so the
 * Header can reactively swap between "Login" and "username + Logout". */
export function useCurrentUser() {
  const [user, setUser] = useState<StoredUser | null>(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const sync = () => setUser(getStoredUser());
    sync();
    setReady(true);
    window.addEventListener("pixelmate-auth-change", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("pixelmate-auth-change", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  return { user, ready };
}

export function useRequireAuth() {
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    setChecked(true);
  }, [router]);

  return { checked };
}

