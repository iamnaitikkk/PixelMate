"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Header } from "@/components/Header";
import { PixelAvatar, BehaviorConfig } from "@/components/PixelAvatar";
import { Avatar, api } from "@/lib/api";
import { useRequireAuth } from "@/lib/auth";

const PLAYGROUND_BEHAVIOR: BehaviorConfig = {
  clickReaction: true,
  reactionTemplate: "expressive",
  idleSleep: true,
  idlePeek: true,
  idleSpeech: true,
  musicVibe: false,
  vibeDance: false,
  hat: "none",
  scarf: false,
  cape: false,
  badge: false,
};

export default function PlaygroundPage() {
  const { checked } = useRequireAuth();
  const [avatars, setAvatars] = useState<Avatar[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!checked) return;
    api<{ avatars: Avatar[] }>("/avatars")
      .then((data) => {
        setAvatars(data.avatars);
        if (data.avatars.length > 0) setSelectedId(data.avatars[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Could not load companions."));
  }, [checked]);

  if (!checked) return null;

  const selected = avatars.find((a) => a.id === selectedId) || null;

  return (
    <main className="min-h-screen bg-[#f6f7ef]">
      <Header />
      <section className="mx-auto max-w-5xl px-6 py-10">
        <h1 className="text-4xl font-black">Playground</h1>
        <p className="mt-2 font-semibold text-[#475569]">
          A simple space to hang out with your companion — click it, leave it idle, see what it does.
        </p>

        {error && <p className="mt-4 font-bold text-coral">{error}</p>}

        {avatars.length === 0 && !error && (
          <div className="mt-8 border-2 border-ink bg-white p-8 text-center shadow-crisp">
            <p className="font-bold">You haven&apos;t created a companion yet.</p>
            <Link href="/create" className="press-crisp mt-4 inline-block border-2 border-ink bg-mint px-5 py-3 font-black shadow-crisp">
              Create your first companion
            </Link>
          </div>
        )}

        {avatars.length > 0 && (
          <>
            {avatars.length > 1 && (
              <div className="mt-6 flex flex-wrap gap-2">
                {avatars.map((a) => (
                  <button
                    key={a.id}
                    onClick={() => setSelectedId(a.id)}
                    className={`press-crisp-sm border-2 border-ink px-4 py-2 font-black text-sm ${
                      a.id === selectedId ? "bg-mint shadow-[3px_3px_0_#12151f]" : "bg-white"
                    }`}
                  >
                    {a.name}
                  </button>
                ))}
              </div>
            )}

            {/* The stage itself — kept deliberately plain (a soft ground
                line on a flat pastel sky) so the companion stays the
                focus, rather than competing with a busy scene. */}
            <div className="relative mt-6 h-[420px] overflow-hidden border-2 border-ink bg-[#dceefb] shadow-crisp">
              {/* Ground strip */}
              <div className="absolute bottom-0 left-0 right-0 h-16 border-t-2 border-ink bg-[#bfe3c8]" />

              <div className="absolute bottom-12 left-1/2 -translate-x-1/2">
                {selected && <PixelAvatar preview={selected.preview} behavior={PLAYGROUND_BEHAVIOR} size="lg" />}
              </div>
            </div>
            <p className="mt-3 text-center text-sm font-semibold text-[#64748b]">
              Click your companion to see a reaction.
            </p>
          </>
        )}
      </section>
    </main>
  );
}
