"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Save } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { Avatar, api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";

// Same VIBGYOR swatches offered on the Create page, kept in sync so a
// companion's outfit color always reads the same regardless of which
// page it was set from.
const OUTFIT_COLORS: { name: string; hex: string }[] = [
  { name: "Violet", hex: "#7c3aed" },
  { name: "Indigo", hex: "#4338ca" },
  { name: "Blue",   hex: "#2563eb" },
  { name: "Green",  hex: "#16a34a" },
  { name: "Yellow", hex: "#eab308" },
  { name: "Orange", hex: "#ea580c" },
  { name: "Red",    hex: "#dc2626" },
];

export function EditClient({ id }: { id: string }) {
  const { checked } = useRequireAuth();
  const router = useRouter();

  const [avatar, setAvatar] = useState<Avatar | null>(null);
  const [name, setName] = useState("");
  const [glasses, setGlasses] = useState(false);
  const [outfitColor, setOutfitColor] = useState("#16a34a");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!checked) return;
    api<{ avatar: Avatar }>(`/avatars/${id}`)
      .then((data) => {
        setAvatar(data.avatar);
        setName(data.avatar.name);
        setGlasses(Boolean(data.avatar.preview?.hasGlasses));
        setOutfitColor(data.avatar.preview?.palette?.[2] || "#16a34a");
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load companion."));
  }, [id, checked]);

  if (!checked) return null;

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const palette = ["#12151f", "#f8c14a", outfitColor, "#f6f7ef"];
      await api(`/avatars/${id}`, {
        method: "PUT",
        body: JSON.stringify({ name, glasses, palette }),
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
          <div className="mt-5">
            <p className="mb-2 text-sm font-black uppercase text-[#475569]">Outfit Color</p>
            <div className="flex flex-wrap gap-2">
              {OUTFIT_COLORS.map((c) => (
                <button
                  key={c.hex}
                  type="button"
                  title={c.name}
                  aria-label={c.name}
                  onClick={() => setOutfitColor(c.hex)}
                  className={`press-crisp-sm h-10 w-10 border-2 border-ink ${outfitColor === c.hex ? "shadow-[3px_3px_0_#12151f] ring-2 ring-offset-2 ring-ink" : ""}`}
                  style={{ background: c.hex }}
                />
              ))}
            </div>
          </div>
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
          <PixelAvatar preview={avatar?.preview ? { ...avatar.preview, hasGlasses: glasses, palette: ["#12151f", "#f8c14a", outfitColor, "#f6f7ef"] } : undefined} />
          <p className="mt-4 text-xl font-black">{name || "PixelMate"}</p>
        </aside>
      </section>
    </main>
  );
}
