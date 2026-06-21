"use client";

import { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { Save } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { Avatar, api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";


export default function EditPage() {
  const { id } = useParams<{ id: string }>();
  const { checked } = useRequireAuth();
  const router = useRouter();

  const [avatar, setAvatar] = useState<Avatar | null>(null);
  const [name, setName] = useState("");
  const [glasses, setGlasses] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!checked) return;
    api<{ avatar: Avatar }>(`/avatars/${id}`)
      .then((data) => {
        setAvatar(data.avatar);
        setName(data.avatar.name);
        setGlasses(Boolean(data.avatar.preview?.hasGlasses));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load companion."));
  }, [id, checked]);

  if (!checked) return null;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      await api(`/avatars/${id}`, {
        method: "PUT",
        body: JSON.stringify({ name, glasses }),
      });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save companion.");
    }
  }

  return (
    <main className="min-h-screen bg-[#f6f7ef]">
      <Header />
      <section className="mx-auto grid max-w-5xl gap-8 px-6 py-10 md:grid-cols-[1fr_320px]">
        <form onSubmit={submit} className="border-2 border-ink bg-white p-6 shadow-crisp">
          <h1 className="text-4xl font-black">Edit Companion</h1>
          <input className="mt-6 w-full border-2 border-ink px-4 py-3" placeholder="Companion name" value={name} onChange={(e) => setName(e.target.value)} />
          <label className="mt-5 flex items-center gap-3 font-black">
            <input className="h-5 w-5 accent-[#38d996]" type="checkbox" checked={glasses} onChange={(e) => setGlasses(e.target.checked)} />
            Glasses
          </label>
          {error && <p className="mt-4 font-bold text-coral">{error}</p>}
          <button className="press-crisp mt-6 inline-flex items-center gap-2 border-2 border-ink bg-mint px-5 py-3 font-black shadow-crisp">
            <Save className="h-5 w-5" /> Save New Version
          </button>
        </form>
        <aside className="flex min-h-[320px] flex-col items-center justify-center border-2 border-ink bg-sky p-6 shadow-crisp">
          <PixelAvatar preview={avatar?.preview ? { ...avatar.preview, hasGlasses: glasses } : undefined} />
          <p className="mt-4 text-xl font-black">{name || "PixelMate"}</p>
        </aside>
      </section>
    </main>
  );
}
