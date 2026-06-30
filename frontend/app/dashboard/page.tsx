"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Download, Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { Avatar, api, downloadUrl, getToken } from "@/lib/api";
import { useRequireAuth, useCurrentUser } from "@/lib/auth";

export default function DashboardPage() {
  const [avatars, setAvatars] = useState<Avatar[]>([]);
  const [error,   setError]   = useState("");
  const { checked }           = useRequireAuth();
  const { user }              = useCurrentUser();

  async function load() {
    try {
      const data = await api<{ avatars: Avatar[] }>("/avatars");
      setAvatars(data.avatars);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load companions.");
    }
  }

  useEffect(() => { if (checked) load(); }, [checked]);
  if (!checked) return null;

  async function regenerate(id: number) {
    await api(`/avatars/${id}/regenerate`, { method: "POST", body: JSON.stringify({}) });
    load();
  }

  async function remove(id: number) {
    await api(`/avatars/${id}`, { method: "DELETE" });
    load();
  }

  async function download(avatar: Avatar, version = avatar.currentVersion) {
    const response = await fetch(downloadUrl(avatar.id, version), {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    const blob = await response.blob();
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement("a");
    a.href     = url;
    a.download = `pixelmate-${avatar.name}-v${version}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const needsUsername = user && !(user as any).hasUsername;

  return (
    <main className="min-h-screen bg-[var(--bg)]">
      <Header />

      {/* Username banner */}
      {needsUsername && (
        <div className="border-b-2 border-[var(--border)] bg-[var(--amber)] px-6 py-3">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4">
            <p className="font-pixel text-[9px] text-[var(--text)]">
              ✦ Set your @username to get a public profile!
            </p>
            <Link href="/setup-username"
              className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] px-3 py-1.5 font-pixel text-[8px] shadow-theme-sm text-[var(--text)] whitespace-nowrap">
              Set Username →
            </Link>
          </div>
        </div>
      )}

      <section className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-8">
          <div>
            <h1 className="font-pixel text-lg text-[var(--text)]">My Companions</h1>
            <p className="mt-2 text-sm text-[var(--text-mute)]">
              Create, regenerate, version, and download your desktop companions.
            </p>
          </div>
          <Link href="/create"
            className="press-crisp inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--mint)] px-5 py-3 font-pixel text-[10px] shadow-theme text-[var(--text)]">
            <Plus className="h-4 w-4" /> New
          </Link>
        </div>

        {error && <p className="mb-6 font-pixel text-[9px] text-[var(--coral)]">{error}</p>}

        <div className="grid gap-5 md:grid-cols-2">
          {avatars.map((avatar) => (
            <article key={avatar.id}
              className="grid gap-5 border-2 border-[var(--border)] bg-[var(--bg-card)] p-5 shadow-theme sm:grid-cols-[120px_1fr]">
              <div className="flex items-center justify-center border-2 border-[var(--border)] bg-[#87ceeb]">
                <PixelAvatar preview={avatar.preview} size="sm" />
              </div>
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="font-pixel text-sm text-[var(--text)]">{avatar.name}</h2>
                    <p className="mt-1 font-pixel text-[8px] text-[var(--text-mute)]">
                      {new Date(avatar.createdAt).toLocaleDateString()} · v{avatar.currentVersion}
                    </p>
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  <Link title="Edit"
                    className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg-card)] p-2 shadow-theme-sm"
                    href={`/edit/${avatar.id}`}>
                    <Pencil className="h-4 w-4 text-[var(--text)]" />
                  </Link>
                  <button title="Regenerate"
                    className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--amber)] p-2 shadow-theme-sm"
                    onClick={() => regenerate(avatar.id)}>
                    <RefreshCw className="h-4 w-4 text-[var(--text)]" />
                  </button>
                  <button title="Download"
                    className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--mint)] p-2 shadow-theme-sm"
                    onClick={() => download(avatar)}>
                    <Download className="h-4 w-4 text-[var(--text)]" />
                  </button>
                  <button title="Delete"
                    className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--coral)] p-2 shadow-theme-sm"
                    onClick={() => remove(avatar.id)}>
                    <Trash2 className="h-4 w-4 text-white" />
                  </button>
                </div>

                <div className="mt-3 flex flex-wrap gap-2">
                  {avatar.versions.map((v) => (
                    <button key={v.versionNumber}
                      className="press-crisp-sm border-2 border-[var(--border)] bg-[var(--bg)] px-3 py-1 font-pixel text-[8px] text-[var(--text)] shadow-theme-sm"
                      onClick={() => download(avatar, v.versionNumber)}>
                      v{v.versionNumber}
                    </button>
                  ))}
                </div>
              </div>
            </article>
          ))}
        </div>

        {avatars.length === 0 && !error && (
          <div className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-16 text-center shadow-theme">
            <p className="font-pixel text-2xl mb-4">🎮</p>
            <p className="font-pixel text-[9px] text-[var(--text-mute)]">No companions yet</p>
            <Link href="/create"
              className="press-crisp mt-4 inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--mint)] px-4 py-2 font-pixel text-[9px] shadow-theme text-[var(--text)]">
              Create your first companion →
            </Link>
          </div>
        )}
      </section>
    </main>
  );
}
