"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Save } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar, BehaviorConfig, ReactionTemplate } from "@/components/PixelAvatar";
import { api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";

const hairStyles = ["black", "brown", "blonde", "curly", "short"];
const outfits = ["hoodie", "jacket", "sweater", "tee"];

// VIBGYOR — the seven rainbow colors, used as quick-pick swatches for the
// outfit color. Picked as readable, saturated representatives of each
// band rather than the literal physics wavelengths, so they look good as
// flat-fill clothing rather than washed out or neon.
const OUTFIT_COLORS: { name: string; hex: string }[] = [
  { name: "Violet", hex: "#7c3aed" },
  { name: "Indigo", hex: "#4338ca" },
  { name: "Blue",   hex: "#2563eb" },
  { name: "Green",  hex: "#16a34a" },
  { name: "Yellow", hex: "#eab308" },
  { name: "Orange", hex: "#ea580c" },
  { name: "Red",    hex: "#dc2626" },
];

const REACTION_TEMPLATES: { id: ReactionTemplate; label: string; desc: string; emoji: string }[] = [
  { id: "expressive", label: "Expressive", desc: "Hearts, stars, hype energy", emoji: "✨" },
  { id: "chill", label: "Chill", desc: "Low effort, max cool", emoji: "😎" },
  { id: "goofy", label: "Goofy", desc: "Chaotic, unhinged, funny", emoji: "🤪" },
  { id: "dramatic", label: "Dramatic", desc: "Overreacts to everything", emoji: "😱" },
];

const DEFAULT_BEHAVIOR: BehaviorConfig = {
  clickReaction: true,
  reactionTemplate: "expressive",
  idleSleep: true,
  idlePeek: true,
  idleSpeech: true,
  musicVibe: false,
  vibeDance: false,
  hasPet: true,
  hat: "none",

  scarf: false,
  cape: false,
  badge: false,
};

export default function CreatePage() {
  const router = useRouter();
  const { checked } = useRequireAuth();
  const [form, setForm] = useState({
    name: "",
    hairStyle: "black",
    outfit: "hoodie",
    outfitColor: "#16a34a",
    glasses: false,
  });
  const [behavior, setBehavior] = useState<BehaviorConfig>(DEFAULT_BEHAVIOR);
  const [previewState, setPreviewState] = useState<"idle" | "music" | "sleep">("idle");
  const [error, setError] = useState("");

  if (!checked) return null;

  function toggleBehavior<K extends keyof BehaviorConfig>(key: K, value: BehaviorConfig[K]) {
    setBehavior((prev) => ({ ...prev, [key]: value }));
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const { outfitColor, ...rest } = form;
      const palette = ["#12151f", "#f8c14a", outfitColor, "#f6f7ef"];
      await api("/avatars", { method: "POST", body: JSON.stringify({ ...rest, palette, behavior }) });
      router.push("/dashboard");
    } catch (err) {
      // On session-expiry, api() already redirects to /login — this just
      // covers the brief moment before that redirect lands.
      setError(err instanceof Error ? err.message : "Could not create companion.");
    }
  }

  return (
    <main className="min-h-screen bg-[#f6f7ef]">
      <Header />
      <section className="mx-auto grid max-w-7xl gap-8 px-6 py-10 lg:grid-cols-[1fr_380px]">
        {/* ── FORM ── */}
        <form onSubmit={submit} className="border-2 border-ink bg-white p-6 shadow-crisp space-y-8">
          <h1 className="text-4xl font-black">Create Companion</h1>

          {/* Basic info */}
          <div className="space-y-4">
            <h2 className="text-xl font-black border-b-2 border-ink pb-2">Basic Info</h2>
            <input className="w-full border-2 border-ink px-4 py-3" placeholder="Companion name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            <div className="grid gap-4 md:grid-cols-2">
              <Select label="Hair Style" value={form.hairStyle} options={hairStyles} onChange={(hairStyle) => setForm({ ...form, hairStyle })} />
              <Select label="Outfit" value={form.outfit} options={outfits} onChange={(outfit) => setForm({ ...form, outfit })} />
            </div>
            <div>
              <p className="mb-2 text-sm font-black uppercase text-[#475569]">Outfit Color</p>
              <div className="flex flex-wrap gap-2">
                {OUTFIT_COLORS.map((c) => (
                  <button
                    key={c.hex}
                    type="button"
                    title={c.name}
                    aria-label={c.name}
                    onClick={() => setForm({ ...form, outfitColor: c.hex })}
                    className={`press-crisp-sm h-10 w-10 border-2 border-ink ${form.outfitColor === c.hex ? "shadow-[3px_3px_0_#12151f] ring-2 ring-offset-2 ring-ink" : ""}`}
                    style={{ background: c.hex }}
                  />
                ))}
              </div>
            </div>
            <label className="flex items-center gap-3 font-black cursor-pointer">
              <input className="h-5 w-5 accent-[#38d996]" type="checkbox" checked={form.glasses} onChange={(e) => setForm({ ...form, glasses: e.target.checked })} />
              Glasses
            </label>
          </div>

          {/* Clothing addons */}
          <div className="space-y-4">
            <h2 className="text-xl font-black border-b-2 border-ink pb-2">👕 Clothing Add-ons</h2>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              {(["none", "cap", "beanie", "crown"] as const).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => toggleBehavior("hat", h)}
                  className={`press-crisp-sm border-2 border-ink px-3 py-2 font-black text-sm transition-all ${behavior.hat === h ? "bg-[#f8c14a] shadow-[2px_2px_0_#12151f]" : "bg-white hover:bg-[#f6f7ef]"}`}
                >
                  {h === "none" ? "No Hat" : h === "cap" ? "🧢 Cap" : h === "beanie" ? "🎿 Beanie" : "👑 Crown"}
                </button>
              ))}
            </div>
            <div className="flex flex-wrap gap-4">
              {(["scarf", "cape", "badge"] as const).map((item) => (
                <label key={item} className="flex items-center gap-2 font-black cursor-pointer">
                  <input
                    className="h-5 w-5 accent-[#38d996]"
                    type="checkbox"
                    checked={behavior[item] as boolean}
                    onChange={(e) => toggleBehavior(item, e.target.checked)}
                  />
                  {item === "scarf" ? "🧣 Scarf" : item === "cape" ? "🦸 Cape" : "📛 Badge"}
                </label>
              ))}
            </div>
          </div>

          {/* Behavior options */}
          <div className="space-y-4">
            <h2 className="text-xl font-black border-b-2 border-ink pb-2">🎮 Behavior Options</h2>
            <div className="grid gap-3 md:grid-cols-2">
              <BehaviorToggle
                checked={behavior.clickReaction}
                onChange={(v) => toggleBehavior("clickReaction", v)}
                label="Click Reactions"
                desc="Character reacts when you click it"
                emoji="👆"
              />
              <BehaviorToggle
                checked={behavior.idleSleep}
                onChange={(v) => toggleBehavior("idleSleep", v)}
                label="Idle Sleep"
                desc="Falls asleep when inactive"
                emoji="😴"
              />
              <BehaviorToggle
                checked={behavior.idlePeek}
                onChange={(v) => toggleBehavior("idlePeek", v)}
                label="Random Peek"
                desc="Occasionally glances around"
                emoji="👀"
              />
              <BehaviorToggle
                checked={behavior.idleSpeech}
                onChange={(v) => toggleBehavior("idleSpeech", v)}
                label="Speech Bubbles"
                desc="Random one-liners while idle"
                emoji="💬"
              />
              <BehaviorToggle
                checked={behavior.hasPet}
                onChange={(v) => toggleBehavior("hasPet", v)}
                label="Pet Dog 🐶"
                desc="Spawns a golden retriever companion"
                emoji="🐕"
              />
              <BehaviorToggle
                checked={behavior.musicVibe}
                onChange={(v) => {
                  toggleBehavior("musicVibe", v);
                  setPreviewState(v ? "music" : "idle");
                }}
                label="Music Vibe"
                desc="Music mode (used to trigger vibe dance)"
                emoji="🎵"
              />
              <BehaviorToggle
                checked={behavior.vibeDance}
                onChange={(v) => {
                  toggleBehavior("vibeDance", v);
                  setPreviewState(v ? "music" : behavior.musicVibe ? "music" : "idle");
                }}
                label="Vibe Dance"
                desc="Only circle animation (no music detector notes)"
                emoji="🕺"
              />
            </div>
          </div>

          {/* Reaction template selector */}
          {behavior.clickReaction && (
            <div className="space-y-4">
              <h2 className="text-xl font-black border-b-2 border-ink pb-2">💬 Reaction Template</h2>
              <p className="text-sm font-semibold text-[#64748b]">Pick how your companion reacts when clicked</p>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                {REACTION_TEMPLATES.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => toggleBehavior("reactionTemplate", t.id)}
                    className={`press-crisp-sm border-2 border-ink p-3 text-left transition-all ${behavior.reactionTemplate === t.id ? "bg-[#38d996] shadow-[3px_3px_0_#12151f]" : "bg-white hover:bg-[#f6f7ef]"}`}
                  >
                    <div className="text-2xl">{t.emoji}</div>
                    <div className="mt-1 font-black text-sm">{t.label}</div>
                    <div className="text-xs text-[#64748b] font-semibold">{t.desc}</div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {error && <p className="font-bold text-coral">{error}</p>}
          <button className="press-crisp inline-flex items-center gap-2 border-2 border-ink bg-mint px-5 py-3 font-black shadow-crisp">
            <Save className="h-5 w-5" /> Save Companion
          </button>
        </form>

        {/* ── PREVIEW ── */}
        <aside className="flex min-h-[420px] flex-col items-center justify-center gap-4 border-2 border-ink bg-sky p-6 shadow-crisp lg:sticky lg:top-6 lg:self-start">
          <PixelAvatar
            preview={{ hair: form.hairStyle, body: form.outfit, hasGlasses: form.glasses, palette: ["#12151f", "#f8c14a", form.outfitColor, "#f6f7ef"] }}
            behavior={behavior}
            state={previewState}
            controlled={previewState !== "idle"}
          />
          <p className="text-xl font-black">{form.name || "Your PixelMate"}</p>
          <p className="text-xs font-bold text-[#64748b]">Click the character to test reactions →</p>

          {/* Quick state preview buttons */}
          <div className="flex flex-wrap gap-2 justify-center">
            <button type="button" onClick={() => setPreviewState("idle")} className={`press-crisp-sm border-2 border-ink px-3 py-1 text-xs font-black ${previewState === "idle" ? "bg-[#f8c14a]" : "bg-white"}`}>Idle</button>
            <button type="button" onClick={() => setPreviewState("sleep")} className={`press-crisp-sm border-2 border-ink px-3 py-1 text-xs font-black ${previewState === "sleep" ? "bg-[#f8c14a]" : "bg-white"}`}>Sleep 😴</button>
            <button type="button" onClick={() => setPreviewState("music")} className={`press-crisp-sm border-2 border-ink px-3 py-1 text-xs font-black ${previewState === "music" ? "bg-[#f8c14a]" : "bg-white"}`}>Music 🎵</button>
          </div>
        </aside>
      </section>
    </main>
  );
}

function BehaviorToggle({ checked, onChange, label, desc, emoji }: { checked: boolean; onChange: (v: boolean) => void; label: string; desc: string; emoji: string }) {
  return (
    <label className={`press-crisp-sm flex cursor-pointer items-start gap-3 border-2 border-ink p-3 transition-all ${checked ? "bg-[#38d996] shadow-[3px_3px_0_#12151f]" : "bg-white hover:bg-[#f6f7ef]"}`}>
      <input className="mt-1 h-5 w-5 accent-[#12151f] flex-shrink-0" type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <div>
        <div className="font-black text-sm">{emoji} {label}</div>
        <div className="text-xs font-semibold text-[#475569]">{desc}</div>
      </div>
    </label>
  );
}

function Select({ label, value, options, onChange }: { label: string; value: string; options: string[]; onChange: (value: string) => void }) {
  return (
    <label className="font-black">
      {label}
      <select className="mt-2 w-full border-2 border-ink bg-white px-4 py-3 font-semibold" value={value} onChange={(e) => onChange(e.target.value)}>
        {options.map((option) => (
          <option key={option} value={option}>{option}</option>
        ))}
      </select>
    </label>
  );
}
