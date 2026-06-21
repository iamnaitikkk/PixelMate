"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Download, Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { Avatar, api, downloadUrl, getToken } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";


export default function DashboardPage() {
  const [avatars, setAvatars] = useState<Avatar[]>([]);
  const [error, setError] = useState("");
  const { checked } = useRequireAuth();

  async function load() {
    try {
      const data = await api<{ avatars: Avatar[] }>("/avatars");
      setAvatars(data.avatars);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load companions.");
    }
  }

  useEffect(() => {
    if (checked) {
      load();
    }
  }, [checked]);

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
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `pixelmate-${avatar.name}-v${version}.zip`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="min-h-screen bg-[#f6f7ef]">
      <Header />
      <section className="mx-auto max-w-6xl px-6 py-10">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-4xl font-black">My Companions</h1>
            <p className="mt-2 font-semibold text-[#475569]">Create, regenerate, version, and download your desktop companions.</p>
          </div>
          <Link href="/create" className="press-crisp inline-flex items-center gap-2 border-2 border-ink bg-mint px-5 py-3 font-black shadow-crisp">
            <Plus className="h-5 w-5" /> New
          </Link>
        </div>

        {error && <p className="mt-6 font-bold text-coral">{error}</p>}
        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {avatars.map((avatar) => (
            <article key={avatar.id} className="grid gap-5 border-2 border-ink bg-white p-5 shadow-crisp sm:grid-cols-[120px_1fr]">
              <div className="flex items-center justify-center bg-sky">
                <PixelAvatar preview={avatar.preview} size="sm" />
              </div>
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h2 className="text-2xl font-black">{avatar.name}</h2>
                    <p className="mt-1 text-sm font-bold text-[#64748b]">
                      Created {new Date(avatar.createdAt).toLocaleDateString()} · v{avatar.currentVersion}
                    </p>
                  </div>
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  <Link title="Edit" className="press-crisp-sm border-2 border-ink bg-white p-2" href={`/edit/${avatar.id}`}>
                    <Pencil className="h-5 w-5" />
                  </Link>
                  <button title="Regenerate" className="press-crisp-sm border-2 border-ink bg-amber p-2" onClick={() => regenerate(avatar.id)}>
                    <RefreshCw className="h-5 w-5" />
                  </button>
                  <button title="Download" className="press-crisp-sm border-2 border-ink bg-mint p-2" onClick={() => download(avatar)}>
                    <Download className="h-5 w-5" />
                  </button>
                  <button title="Delete" className="press-crisp-sm border-2 border-ink bg-coral p-2" onClick={() => remove(avatar.id)}>
                    <Trash2 className="h-5 w-5" />
                  </button>
                </div>
                <div className="mt-4 flex flex-wrap gap-2">
                  {avatar.versions.map((version) => (
                    <button key={version.versionNumber} className="press-crisp-sm border-2 border-ink px-3 py-1 text-sm font-black" onClick={() => download(avatar, version.versionNumber)}>
                      v{version.versionNumber}
                    </button>
                  ))}
                </div>
              </div>
            </article>
          ))}
        </div>
      </section>
    </main>
  );
}
