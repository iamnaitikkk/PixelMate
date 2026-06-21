"use client";

import Link from "next/link";
import { ArrowRight, Download, ImageUp, PackageCheck, SlidersHorizontal, Sparkles } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Header } from "@/components/Header";
import { PixelAvatar } from "@/components/PixelAvatar";
import { LandingParallax } from "@/components/LandingParallax";
import { SectionReveal } from "@/components/SectionReveal";
import { motion } from "framer-motion";


const features = [
  ["Looks like you", "Photo-guided traits become structured avatar data."],
  ["Desktop native", "Runs locally on Windows with a lightweight PyQt runtime."],
  ["Versioned forever", "Regenerate and download any companion version."],
];

const steps: Array<[LucideIcon, string]> = [
  [ImageUp, "Upload Photo"],
  [SlidersHorizontal, "Customize Companion"],
  [Sparkles, "Generate Package"],
  [Download, "Download And Run"],
];

export default function Home() {
  return (
    <main className="min-h-screen bg-[#f6f7ef] overflow-hidden">
      <Header />

      {/* Ambient background */}
      <div aria-hidden className="pointer-events-none absolute left-1/2 top-0 -translate-x-1/2">
        <LandingParallax>
          <div className="h-[520px] w-[520px] rounded-full border-2 border-ink bg-white/40 blur-2xl" />
        </LandingParallax>
      </div>

      <section className="relative mx-auto grid min-h-[calc(100vh-92px)] max-w-6xl items-center gap-10 px-6 pb-10 md:grid-cols-[1fr_420px]">
        <SectionReveal>
          <div>
            <p className="mb-4 inline-flex border-2 border-ink bg-amber px-3 py-1 text-sm font-black shadow-crisp">
              Windows MVP
            </p>
            <h1 className="max-w-3xl text-5xl font-black leading-[1.02] text-ink md:text-7xl">
              Turn Yourself Into A Living Desktop Companion
            </h1>
            <p className="mt-6 max-w-xl text-xl font-semibold leading-8 text-[#384152]">
              Create a personalized pixel-art companion that lives on your desktop.
            </p>

            <motion.div
              className="mt-8 flex flex-wrap gap-4"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, ease: "easeOut" }}
            >
              <Link
                href="/create"
                className="press-crisp inline-flex items-center gap-2 border-2 border-ink bg-mint px-5 py-3 font-black shadow-crisp hover:translate-y-[-1px] hover:shadow-crisp transition"
              >
                Create My Companion <ArrowRight className="h-5 w-5" />
              </Link>
              <Link
                href="/dashboard"
                className="press-crisp inline-flex items-center gap-2 border-2 border-ink bg-white px-5 py-3 font-black shadow-crisp hover:translate-y-[-1px] hover:shadow-crisp transition"
              >
                View Dashboard
              </Link>
            </motion.div>
          </div>
        </SectionReveal>

        <SectionReveal>
          <motion.div
            className="relative flex min-h-[420px] items-end justify-center border-2 border-ink bg-sky shadow-crisp"
            whileHover={{ scale: 1.01, rotate: 0.15 }}
            transition={{ type: "spring", stiffness: 260, damping: 18 }}
          >
            <div className="absolute inset-x-0 bottom-0 h-24 bg-[#475569]" />
            <div className="absolute bottom-20 h-1 w-full bg-ink" />
            <PixelAvatar state="walk" />
          </motion.div>
        </SectionReveal>
      </section>

      <section className="border-y-2 border-ink bg-white py-14 relative">
        <div className="mx-auto grid max-w-6xl gap-5 px-6 md:grid-cols-3">
          {features.map(([title, body], idx) => (
            <motion.div
              key={title}
              initial={{ opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              transition={{ duration: 0.5, delay: idx * 0.04 }}
              className="border-2 border-ink bg-[#f6f7ef] p-6 shadow-crisp"
            >
              <h2 className="text-2xl font-black">{title}</h2>
              <p className="mt-3 font-semibold leading-7 text-[#475569]">{body}</p>
            </motion.div>
          ))}
        </div>
      </section>


      <section className="mx-auto max-w-6xl px-6 py-16">
        <SectionReveal>
          <h2 className="text-4xl font-black">How It Works</h2>
        </SectionReveal>
        <div className="mt-8 grid gap-4 md:grid-cols-4">
          {steps.map(([Icon, label], index) => (
            <SectionReveal key={label}>
              <motion.div
                className="border-2 border-ink bg-white p-5 shadow-crisp"
                initial={{ opacity: 0, y: 10 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.5, delay: index * 0.05 }}
                whileHover={{ y: -2 }}
              >
                <Icon className="h-8 w-8 text-coral" />
                <p className="mt-4 text-sm font-black text-[#64748b]">Step {index + 1}</p>
                <h3 className="mt-1 text-xl font-black">{label}</h3>
              </motion.div>
            </SectionReveal>
          ))}
        </div>
      </section>

      <section className="bg-ink px-6 py-16 text-white">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-6 md:flex-row">
          <SectionReveal>
            <div>
              <h2 className="text-4xl font-black">Ready to build your desk buddy?</h2>
              <p className="mt-3 text-lg font-semibold text-slate-300">Generate, save, version, and download from one dashboard.</p>
            </div>
          </SectionReveal>

          <SectionReveal>
            <motion.div
              whileHover={{ scale: 1.02 }}
              transition={{ type: "spring", stiffness: 260, damping: 18 }}
            >
              <Link href="/signup" className="inline-flex items-center gap-2 border-2 border-white bg-coral px-5 py-3 font-black text-ink">
                <PackageCheck className="h-5 w-5" /> Start
              </Link>
            </motion.div>
          </SectionReveal>
        </div>
      </section>
    </main>
  );
}

