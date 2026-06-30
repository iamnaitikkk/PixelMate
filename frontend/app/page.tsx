"use client";

import Link from "next/link";
import { useState, useEffect, useRef } from "react";
import { ArrowRight, Download, SlidersHorizontal, Sparkles, ImageUp, Zap, Crown, Star, Check, Lock } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";

/* ── Click combo easter egg ───────────────────────────────────────────────── */
function useClickCombo(target: number, onCombo: () => void) {
  const count = useRef(0);
  const timer = useRef<ReturnType<typeof setTimeout>>();
  function handleClick() {
    count.current += 1;
    clearTimeout(timer.current);
    if (count.current >= target) { count.current = 0; onCombo(); }
    else { timer.current = setTimeout(() => { count.current = 0; }, 1200); }
  }
  return handleClick;
}

/* ── Pixel sprite for hero (inline SVG pixel art companion) ──────────────── */
function PixelHero({ combo }: { combo: boolean }) {
  return (
    <div className={`relative transition-all duration-300 ${combo ? "scale-110" : ""}`}>
      <PixelAvatar state={combo ? "walk" : "idle"} />
      {combo && (
        <div className="absolute -top-8 left-1/2 -translate-x-1/2 whitespace-nowrap border-2 border-[var(--border)] bg-[var(--amber)] px-2 py-1 font-pixel text-[8px] shadow-theme-sm">
          ★ COMBO! ★
        </div>
      )}
    </div>
  );
}

const FEATURES = [
  { emoji: "👤", title: "Looks like you", body: "Photo-guided traits become structured avatar data." },
  { emoji: "🖥️", title: "Desktop native", body: "Runs locally on Windows with a lightweight runtime." },
  { emoji: "💾", title: "Versioned forever", body: "Regenerate and download any companion version." },
];

const STEPS = [
  { Icon: ImageUp,          num: "01", title: "Have it",      sub: "Chose your style" },
  { Icon: SlidersHorizontal,num: "02", title: "Customize",    sub: "Hair, outfit, vibes." },
  { Icon: Sparkles,          num: "03", title: "Generate",     sub: "We brew the pixels." },
  { Icon: Download,          num: "04", title: "Download & Run", sub: "They live on your desk." },
];

const TIERS = [
  {
    name: "FREE",
    price: "₹0",
    period: "forever",
    color: "var(--mint)",
    icon: Star,
    badge: null,
    features: [
      "Pixel-art companion on desktop",
      "Hair, outfit & color customization",
      "Pet dog companion",
      "Sleep, walk, idle animations",
      "Tray icon & controls",
      "1 companion slot",
    ],
    locked: [],
    cta: "Start Free",
    href: "/signup",
    highlight: false,
  },
  {
    name: "PRO",
    price: "₹99",
    period: "/ month",
    color: "var(--sky)",
    icon: Zap,
    badge: "POPULAR",
    features: [
      "Everything in Free",
      "3D voxel companion model",
      "Animated 3D expressions",
      "5 companion slots",
      "Priority support",
    ],
    locked: ["3D voxel companion model", "Animated 3D expressions"],
    cta: "Coming Soon",
    href: "#",
    highlight: true,
  },
  {
    name: "ULTRA",
    price: "₹199",
    period: "/ month",
    color: "var(--coral)",
    icon: Crown,
    badge: "EXCLUSIVE",
    features: [
      "Everything in Pro",
      "Exclusive emote pack (50+)",
      "Custom sound effects",
      "Seasonal outfit drops",
      "Unlimited companion slots",
      "Early access to new features",
    ],
    locked: ["Exclusive emote pack (50+)", "Custom sound effects", "Seasonal outfit drops"],
    cta: "Coming Soon",
    href: "#",
    highlight: false,
  },
];

export default function Home() {
  const [combo, setCombo] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => { setMounted(true); }, []);

  const handleComboClick = useClickCombo(5, () => {
    setCombo(true);
    setTimeout(() => setCombo(false), 2000);
  });

  return (
    <main className="min-h-screen bg-[var(--bg)]">
      <Header />

      {/* ── HERO ──────────────────────────────────────────────────────────── */}
      <section className="relative mx-auto grid max-w-6xl min-h-[calc(100vh-72px)] items-center gap-10 px-6 pb-10 md:grid-cols-[1fr_400px]">

        {/* Left: text */}
        <div>
          <div className="mb-5 inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--amber)] px-3 py-1.5 shadow-theme-sm">
            <span className="font-pixel text-[9px]">✦ WINDOWS MVP</span>
            <span className="border-l-2 border-[var(--border)] pl-2 font-pixel text-[9px]">PIXEL-ART</span>
          </div>

          <h1 className="font-pixel text-2xl leading-[2.4] text-[var(--text)] md:text-3xl">
            <span className="block">Build a</span>
            <span className="inline bg-[var(--coral)] px-2 py-0.5 text-white leading-none">pixel</span>{" "}
            <span className="inline bg-[var(--coral)] px-2 py-0.5 text-white leading-none">buddy</span>
            <span className="block"> that</span>
            <span className="inline bg-[var(--mint)] px-2 py-0.5 border-2 border-[var(--border)] leading-none">lives on</span>{" "}
            <span className="inline bg-[var(--mint)] px-2 py-0.5 border-2 border-[var(--border)] leading-none">your</span>{" "}
            <span className="inline bg-[var(--mint)] px-2 py-0.5 border-2 border-[var(--border)] leading-none">desktop</span>
          </h1>

          <p className="mt-6 max-w-md font-semibold leading-7 text-[var(--text-mute)]">
            Design a tiny chunky-pixel companion. Give them hats, capes, a pet dog, and dramatic
            reactions — then download a runtime that keeps them company on your screen.
          </p>

          <div className="mt-8 flex flex-wrap gap-4">
            <Link href="/create"
              className="press-crisp inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--mint)] px-5 py-3 font-pixel text-[10px] shadow-theme text-[var(--text)]">
              CREATE MY COMPANION <ArrowRight className="h-4 w-4" />
            </Link>
            <Link href="/dashboard"
              className="press-crisp inline-flex items-center gap-2 border-2 border-[var(--border)] bg-[var(--bg-card)] px-5 py-3 font-pixel text-[10px] shadow-theme text-[var(--text)]">
              VIEW DASHBOARD
            </Link>
          </div>

          <p className="mt-5 font-pixel text-[8px] text-[var(--text-mute)]">
            <span className="inline-block h-3 w-3 border border-[var(--border)] bg-[var(--mint)] mr-1 align-middle" />
            Build With Love
          </p>
        </div>

        {/* Right: companion preview box */}
        <div
          className="relative flex min-h-[420px] cursor-pointer flex-col items-center justify-end overflow-hidden border-2 border-[var(--border)] bg-[#87ceeb] shadow-theme scanlines select-none"
          onClick={handleComboClick}
          title="Click 5 times fast for a surprise!"
        >
          {/* Sun */}
          <div className="absolute right-6 top-6 h-12 w-12 border-2 border-[var(--border)] bg-[var(--amber)] shadow-theme-sm" />

          {/* Ground */}
          <div className="absolute bottom-0 left-0 right-0 h-16 bg-[#475569]" />
          <div className="absolute bottom-16 left-0 right-0 h-4 bg-[#4ade80]" />

          {/* Companion */}
          <div className="relative z-10 mb-8 float-anim">
            <PixelHero combo={combo} />
          </div>

          {/* Click hint */}
          <div className="absolute bottom-2 right-2 font-pixel text-[7px] text-white/60">
            click 5× for surprise
          </div>
        </div>
      </section>

      {/* ── FEATURES ──────────────────────────────────────────────────────── */}
      <section className="border-y-2 border-[var(--border)] bg-[var(--section-alt)] py-14">
        <div className="mx-auto grid max-w-6xl gap-5 px-6 md:grid-cols-3">
          {FEATURES.map(({ emoji, title, body }) => (
            <div key={title} className="border-2 border-[var(--border)] bg-[var(--bg-card)] p-6 shadow-theme">
              <div className="mb-3 inline-flex border-2 border-[var(--border)] bg-[var(--amber)] p-2 shadow-theme-sm text-xl">
                {emoji}
              </div>
              <h2 className="font-pixel text-sm text-[var(--text)]">{title}</h2>
              <p className="mt-3 text-sm font-semibold leading-6 text-[var(--text-mute)]">{body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* ── HOW IT WORKS ──────────────────────────────────────────────────── */}
      <section className="bg-[var(--bg)] py-16 px-6">
        <div className="mx-auto max-w-6xl">
          <h2 className="font-pixel text-xl text-[var(--text)]">How It Works</h2>
          <p className="mt-2 font-semibold text-[var(--text-mute)]">Four chunky steps. No XP grind required.</p>

          <div className="mt-8 grid gap-4 md:grid-cols-4">
            {STEPS.map(({ Icon, num, title, sub }) => (
              <div key={num}
                className="group border-2 border-[var(--border)] bg-[var(--bg-card)] p-5 shadow-theme transition-transform hover:-translate-y-1">
                <div className="mb-3 inline-flex border-2 border-[var(--border)] bg-[var(--mint)] p-2 shadow-theme-sm">
                  <Icon className="h-5 w-5 text-[var(--text)]" />
                </div>
                <p className="font-pixel text-[8px] text-[var(--text-mute)]">STEP {num}</p>
                <h3 className="mt-1 font-pixel text-sm text-[var(--text)]">{title}</h3>
                <p className="mt-1 text-sm text-[var(--text-mute)]">{sub}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── PRICING ───────────────────────────────────────────────────────── */}
      <section className="border-t-2 border-[var(--border)] bg-[var(--bg-dark)] py-20 px-6">
        <div className="mx-auto max-w-6xl">
          <div className="text-center mb-12">
            <div className="inline-flex items-center gap-2 border-2 border-[var(--amber)] bg-transparent px-3 py-1 mb-4">
              <span className="font-pixel text-[9px] text-[var(--amber)]">✦ PRICING</span>
            </div>
            <h2 className="font-pixel text-xl text-white">Choose your tier</h2>
            <p className="mt-3 text-[var(--text-mute)]">Start free. Unlock power when you need it.</p>
          </div>

          <div className="grid gap-6 md:grid-cols-3">
            {TIERS.map(({ name, price, period, color, icon: Icon, badge, features, locked, cta, href, highlight }) => (
              <div key={name}
                className={`relative border-2 bg-[var(--bg-card)] p-6 transition-transform hover:-translate-y-1 ${
                  highlight
                    ? "border-[var(--sky)] shadow-[6px_6px_0_var(--sky)]"
                    : "border-[var(--border)] shadow-theme"
                }`}>

                {/* Badge */}
                {badge && (
                  <div className="absolute -top-3 left-4 border-2 border-[var(--border)] bg-[var(--amber)] px-2 py-0.5 font-pixel text-[8px] text-[var(--text)]">
                    {badge}
                  </div>
                )}

                {/* Header */}
                <div className="flex items-center gap-3 mb-4">
                  <div className="border-2 border-[var(--border)] p-2" style={{ background: color }}>
                    <Icon className="h-5 w-5 text-[var(--text)]" />
                  </div>
                  <div>
                    <p className="font-pixel text-[10px] text-[var(--text-mute)]">{name}</p>
                    <p className="font-pixel text-lg text-white">
                      {price}<span className="text-[10px] text-[var(--text-mute)]">{period}</span>
                    </p>
                  </div>
                </div>

                <div className="mb-6 h-px bg-[var(--border)]" />

                {/* Features */}
                <ul className="space-y-2 mb-6">
                  {features.map((f) => {
                    const isLocked = locked.includes(f);
                    return (
                      <li key={f} className={`flex items-start gap-2 text-sm ${isLocked ? "text-[var(--text-mute)]" : "text-[var(--text)]"}`}>
                        {isLocked
                          ? <Lock className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[var(--text-mute)]" />
                          : <Check className="h-3.5 w-3.5 mt-0.5 shrink-0 text-[var(--mint)]" />}
                        {f}
                      </li>
                    );
                  })}
                </ul>

                {/* CTA */}
                <Link href={href}
                  className={`press-crisp block text-center border-2 border-[var(--border)] px-4 py-3 font-pixel text-[10px] ${
                    href === "#"
                      ? "cursor-not-allowed bg-[var(--section-alt)] text-[var(--text-mute)]"
                      : "shadow-theme text-[var(--text)]"
                  }`}
                  style={href !== "#" ? { background: color } : {}}>
                  {cta}
                </Link>
              </div>
            ))}
          </div>

          <p className="mt-8 text-center font-pixel text-[8px] text-[var(--text-mute)]">
            * Pro & Ultra tiers coming soon. Pricing in INR.
          </p>
        </div>
      </section>

      {/* ── CTA ───────────────────────────────────────────────────────────── */}
      <section className="border-t-2 border-[var(--border)] bg-[var(--bg-dark)] px-6 pb-20">
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-6 md:flex-row md:items-center">
          <div>
            <h2 className="font-pixel text-lg text-white leading-relaxed">
              Ready to spawn your desk<br />buddy?
            </h2>
            <p className="mt-3 text-[var(--text-mute)]">Generate, save, version, and download from one dashboard.</p>
          </div>
          <Link href="/signup"
            className="press-crisp inline-flex items-center gap-2 border-2 border-white bg-[var(--coral)] px-6 py-4 font-pixel text-[10px] text-white shadow-[6px_6px_0_white]">
            ⚙ START PLAYING
          </Link>
        </div>
      </section>
    </main>
  );
}
