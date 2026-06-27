"use client";

import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";

export type ReactionTemplate = "expressive" | "chill" | "goofy" | "dramatic";

export type BehaviorConfig = {
  // Reactions on click
  clickReaction: boolean;
  reactionTemplate: ReactionTemplate;
  // Idle behaviors
  idleSleep: boolean;
  idlePeek: boolean;
  idleSpeech: boolean;
  // Music vibe
  musicVibe: boolean;
  // Dance vibe (kept separate from “music detector”)
  vibeDance: boolean;
  // Pet companion
  hasPet: boolean;
  // Clothing addons
  hat: "none" | "cap" | "beanie" | "crown";
  scarf: boolean;
  cape: boolean;
  badge: boolean;
};

type OutfitId = "hoodie" | "jacket" | "sweater" | "tee";

type Props = {
  preview?: {
    hair?: string;
    body?: string;
    hasGlasses?: boolean;
    palette?: string[];
  };
  behavior?: BehaviorConfig;
  state?: "idle" | "walk" | "sit" | "sleep" | "music";
  size?: "sm" | "lg";
  // If true, parent controls the state; otherwise component manages its own
  controlled?: boolean;
};

// Reaction emoji sets per template
const REACTION_SETS: Record<ReactionTemplate, string[]> = {
  expressive: ["✨", "💥", "❤️", "🌟", "😍", "🎉"],
  chill: ["👍", "😎", "🤙", "✌️", "💯", "🧊"],
  goofy: ["😜", "🤪", "👀", "💀", "🙃", "🫠"],
  dramatic: ["😱", "🔥", "💔", "😭", "⚡", "🫨"],
};

// Speech bubble texts per template
const SPEECH_SETS: Record<ReactionTemplate, string[]> = {
  expressive: ["wohoo!", "yasss!", "hi there!", "let's go!"],
  chill: ["hey.", "sup.", "...cool.", "k."],
  goofy: ["AAAA", "wut", "bruh", ":3"],
  dramatic: ["NOOOOO", "THE PAIN", "wHY", "IT BURNS"],
};

function getRandomFrom<T>(arr: T[]): T {
  return arr[Math.floor(Math.random() * arr.length)];
}

export function PixelAvatar({
  preview,
  behavior,
  state: externalState = "idle",
  size = "lg",
  controlled = false,
}: Props) {
  const palette = preview?.palette || ["#12151f", "#f8c14a", "#38d996", "#f6f7ef"];
  const scale = size === "lg" ? "h-60 w-60" : "h-28 w-28";

  // Internal state for auto behavior
  const [internalState, setInternalState] = useState<"idle" | "walk" | "sit" | "sleep" | "music" | "click_react">("idle");
  const [reactionEmoji, setReactionEmoji] = useState("");
  const [speechText, setSpeechText] = useState("");
  const [showSpeech, setShowSpeech] = useState(false);
  const [peekVisible, setPeekVisible] = useState(false);
  const [musicBeat, setMusicBeat] = useState(0);

  const idleTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const peekTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const speechTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const activeState = controlled ? externalState : internalState;
  const cfg = behavior;

  // If we’re in vibe dance mode, we still want overall “music mode” animation wiring to work.
  // (vibeDance UI should trigger circle-only dance animation)
  const effectiveMusicState = (cfg?.vibeDance && (activeState === "music" || externalState === "music"))
    ? "music"
    : activeState;

  // Auto idle->sleep timer
  useEffect(() => {
    if (!cfg?.idleSleep || controlled) return;
    if (idleTimer.current) clearTimeout(idleTimer.current);
    if (internalState !== "sleep" && internalState !== "click_react") {
      idleTimer.current = setTimeout(() => {
        setInternalState("sleep");
      }, 8000); // 8s idle → sleep in preview
    }
    return () => { if (idleTimer.current) clearTimeout(idleTimer.current); };
  }, [internalState, cfg?.idleSleep, controlled]);

  // Random peek behavior
  useEffect(() => {
    if (!cfg?.idlePeek || controlled) return;
    function schedulePeek() {
      peekTimer.current = setTimeout(() => {
        if (internalState === "idle" || internalState === "sleep") {
          setPeekVisible(true);
          setTimeout(() => setPeekVisible(false), 1800);
        }
        schedulePeek();
      }, 4000 + Math.random() * 5000);
    }
    schedulePeek();
    return () => { if (peekTimer.current) clearTimeout(peekTimer.current); };
  }, [cfg?.idlePeek, internalState, controlled]);

  // Music beat pulse
  useEffect(() => {
    if (effectiveMusicState !== "music" ) return;
    const interval = setInterval(() => {
      setMusicBeat((b) => (b + 1) % 4);
    }, 350);
    return () => clearInterval(interval);
  }, [activeState, externalState]);

  function handleClick() {
    if (!cfg?.clickReaction) return;
    const template = cfg.reactionTemplate || "expressive";
    setReactionEmoji(getRandomFrom(REACTION_SETS[template]));
    setSpeechText(getRandomFrom(SPEECH_SETS[template]));
    setShowSpeech(true);
    if (!controlled) setInternalState("click_react");
    if (speechTimer.current) clearTimeout(speechTimer.current);
    speechTimer.current = setTimeout(() => {
      setShowSpeech(false);
      if (!controlled) setInternalState("idle");
    }, 1500);
  }

  // Body animation based on state
  function getBodyAnimation() {
    const s = activeState;
    if (s === "walk") return { x: [0, 8, 0], y: [0, -3, 0] };
    if (s === "music") return { y: [0, -6, 0, -4, 0], rotate: [0, -5, 5, -3, 0] };
    if (s === "click_react") return { scale: [1, 1.18, 0.95, 1.05, 1], y: [0, -8, 2, -3, 0] };
    if (s === "sleep") return { y: [0, -1, 0] };
    return { y: [0, -2, 0] };
  }

  function getBodyTransition() {
    const s = activeState;
    if (s === "walk") return { repeat: Infinity, duration: 1.2, ease: "linear" };
    if (s === "music") return { repeat: Infinity, duration: 0.7, ease: "easeInOut" };
    if (s === "click_react") return { duration: 0.5, ease: "easeOut" };
    if (s === "sleep") return { repeat: Infinity, duration: 3, ease: "easeInOut" };
    return { repeat: Infinity, duration: 2.2, ease: "easeInOut" };
  }

  const isMusic = effectiveMusicState === "music";
  const isVibeDance = Boolean(cfg?.vibeDance) && isMusic;
  const isSleeping = activeState === "sleep" || externalState === "sleep";

  // Clothing addon colors
  const hatColor = palette[1] || "#f8c14a";
  const outfitColor = palette[2] || "#38d996";
  const outfit: OutfitId = (preview?.body as OutfitId) || "tee";

  return (
    <div className={`relative ${scale} flex items-center justify-center`} style={{ cursor: cfg?.clickReaction ? "pointer" : "default" }} onClick={handleClick}>
      {/* Speech bubble */}
      {/* Reduce “circle weirdness”: keep avatar drawing fully visible inside container */}
      <AnimatePresence>
        {showSpeech && (
          <motion.div
            initial={{ opacity: 0, scale: 0.5, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.5, y: 8 }}
            className="absolute -top-10 left-1/2 -translate-x-1/2 whitespace-nowrap rounded border-2 border-[#12151f] bg-white px-3 py-1 text-base font-black shadow-[2px_2px_0px_#12151f] z-10"
            style={{ fontSize: size === "sm" ? "0.65rem" : "0.85rem" }}
          >
            {speechText}
            <span className="absolute -bottom-[10px] left-1/2 -translate-x-1/2 text-[#12151f]">▼</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Floating reaction emoji */}
      <AnimatePresence>
        {showSpeech && reactionEmoji && (
          <motion.div
            key={reactionEmoji + Date.now()}
            initial={{ opacity: 1, y: 0, x: 10, scale: 0.8 }}
            animate={{ opacity: 0, y: -30, x: 20, scale: 1.4 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 1.2 }}
            className="absolute top-0 right-0 text-2xl pointer-events-none z-20"
          >
            {reactionEmoji}
          </motion.div>
        )}
      </AnimatePresence>

      {/* Peek animation — eyeballs shift */}
      <AnimatePresence>
        {peekVisible && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute top-[30%] left-[36%] flex gap-[6px] z-10 pointer-events-none"
          >
            <span style={{ fontSize: size === "sm" ? "6px" : "10px" }}>👀</span>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Main character body */}
      <motion.div
        className={`${scale} pixelated relative`}
        animate={getBodyAnimation()}
        transition={getBodyTransition()}
        aria-label="Pixel companion preview"
      >
        {/* === CLOTHING ADDONS === */}

        {/* HAT: cap */}
        {cfg?.hat === "cap" && (
          <div className="absolute left-[28%] top-[3%] h-[8%] w-[46%] border-b-[3px] border-[#12151f]" style={{ background: hatColor }} />
        )}
        {/* HAT: beanie */}
        {cfg?.hat === "beanie" && (
          <>
            <div className="absolute left-[30%] top-[4%] h-[10%] w-[42%]" style={{ background: hatColor }} />
            <div className="absolute left-[40%] top-[2%] h-[5%] w-[5%] rounded-full" style={{ background: palette[0] }} />
          </>
        )}
        {/* HAT: crown */}
        {cfg?.hat === "crown" && (
          <div className="absolute left-[29%] top-[2%] flex w-[44%] items-end justify-between" style={{ fontSize: size === "sm" ? "10px" : "18px", lineHeight: 1 }}>
            👑
          </div>
        )}

        {/* SCARF */}
        {cfg?.scarf && (
          <div className="absolute left-[30%] top-[42%] h-[6%] w-[42%] rounded border-[2px] border-[#12151f]" style={{ background: palette[1] || "#f8c14a" }} />
        )}

        {/* CAPE */}
        {cfg?.cape && (
          <div className="absolute left-[24%] top-[46%] h-[28%] w-[54%] border-2 border-[#12151f]" style={{ background: palette[0], opacity: 0.85 }} />
        )}

        {/* BADGE */}
        {cfg?.badge && (
          <div className="absolute left-[60%] top-[48%] h-[7%] w-[7%] rounded-full border-2 border-[#12151f] bg-yellow-400" />
        )}

        {/* === BASE CHARACTER === */}
        {/* Hair */}
        <div className="absolute left-[36%] top-[8%] h-[26%] w-[30%]" style={{ background: palette[0] }} />
        {/* Face */}
        <div className="absolute left-[32%] top-[20%] h-[26%] w-[38%] bg-[#f1bf98]" />
        {/* Hair top */}
        <div className="absolute left-[28%] top-[16%] h-[12%] w-[46%]" style={{ background: palette[0] }} />
        {/* Body/outfit — shape and detailing differ per outfit so the
            selection in the create form actually shows up visually,
            not just as a label. */}
        {(() => {
          const fillColor = isMusic ? `hsl(${musicBeat * 90}, 80%, 55%)` : outfitColor;
          const shadeColor = isMusic ? `hsl(${musicBeat * 90}, 70%, 38%)` : palette[0];
          const bodyStyle = { background: fillColor, transition: "background 0.2s" };

          if (outfit === "hoodie") {
            return (
              <>
                {/* Chunkier torso than the baseline tee, suggesting a
                    thicker garment */}
                <div className="absolute left-[32%] top-[44%] h-[30%] w-[40%]" style={bodyStyle} />
                {/* Hood resting on the shoulders/neckline */}
                <div className="absolute left-[35%] top-[42%] h-[6%] w-[34%]" style={{ background: shadeColor }} />
                {/* Center drawstring */}
                <div className="absolute left-[49%] top-[50%] h-[14%] w-[2%]" style={{ background: shadeColor }} />
                {/* Kangaroo pocket line */}
                <div className="absolute left-[36%] top-[64%] h-[1.5%] w-[32%]" style={{ background: shadeColor, opacity: 0.6 }} />
              </>
            );
          }

          if (outfit === "jacket") {
            return (
              <>
                <div className="absolute left-[33%] top-[46%] h-[28%] w-[38%]" style={bodyStyle} />
                {/* Open collar / lapels framing the neckline */}
                <div className="absolute left-[35%] top-[46%] h-[8%] w-[6%]" style={{ background: shadeColor }} />
                <div className="absolute left-[59%] top-[46%] h-[8%] w-[6%]" style={{ background: shadeColor }} />
                {/* Center zipper */}
                <div className="absolute left-[49%] top-[48%] h-[24%] w-[2%]" style={{ background: shadeColor }} />
              </>
            );
          }

          if (outfit === "sweater") {
            return (
              <>
                <div className="absolute left-[34%] top-[46%] h-[28%] w-[36%]" style={bodyStyle} />
                {/* Ribbed texture — a few thin horizontal lines */}
                <div className="absolute left-[34%] top-[52%] h-[1.5%] w-[36%]" style={{ background: shadeColor, opacity: 0.35 }} />
                <div className="absolute left-[34%] top-[59%] h-[1.5%] w-[36%]" style={{ background: shadeColor, opacity: 0.35 }} />
                <div className="absolute left-[34%] top-[66%] h-[1.5%] w-[36%]" style={{ background: shadeColor, opacity: 0.35 }} />
                {/* Crew neckline */}
                <div className="absolute left-[42%] top-[46%] h-[3%] w-[20%]" style={{ background: shadeColor }} />
              </>
            );
          }

          // "tee" — the simple baseline silhouette
          return <div className="absolute left-[34%] top-[46%] h-[28%] w-[36%]" style={bodyStyle} />;
        })()}
        {/* Legs */}
        <div className="absolute left-[38%] top-[74%] h-[18%] w-[12%] bg-[#334155]" />
        <div className="absolute left-[56%] top-[74%] h-[18%] w-[12%] bg-[#334155]" />

        {/* Eyes */}
        {isSleeping ? (
          <>
            {/* Closed eyes / zzz */}
            <div className="absolute left-[40%] top-[34%] h-[2%] w-[8%] bg-[#12151f]" />
            <div className="absolute left-[55%] top-[34%] h-[2%] w-[8%] bg-[#12151f]" />
            <div className="absolute right-[12%] top-[16%] text-2xl font-black text-[#12151f]" style={{ fontSize: size === "sm" ? "10px" : "16px" }}>Z</div>
          </>
        ) : (
          <>
            <div className="absolute left-[40%] top-[34%] h-[5%] w-[5%] bg-[#12151f]" />
            <div className="absolute left-[57%] top-[34%] h-[5%] w-[5%] bg-[#12151f]" />
          </>
        )}

        {/* Glasses */}
        {preview?.hasGlasses && (
          <>
            <div className="absolute left-[37%] top-[32%] h-[10%] w-[13%] border-4 border-[#12151f]" />
            <div className="absolute left-[55%] top-[32%] h-[10%] w-[13%] border-4 border-[#12151f]" />
          </>
        )}

        {/* Vibe dance (instead of “music detector” notes). Keep everything inside the circle. */}
        {isVibeDance && (
          <div className="absolute inset-0 overflow-hidden pointer-events-none">
            <motion.div
              animate={{
                y: [0, -10, -18, -10, 0],
                rotate: [0, -10, 10, -6, 0],
                opacity: [1, 0.9, 0.7, 0.9, 1],
              }}
              transition={{ repeat: Infinity, duration: 0.9, ease: "easeInOut" }}
              className="absolute left-1/2 top-[28%] -translate-x-1/2 text-lg font-black"
            >
              💃
            </motion.div>
            <motion.div
              animate={{ y: [0, -6, -12, -6, 0], x: [0, 6, -4, 4, 0], opacity: [1, 0.8, 0.6, 0.8, 1] }}
              transition={{ repeat: Infinity, duration: 0.7, ease: "easeInOut", delay: 0.15 }}
              className="absolute left-[42%] top-[40%] text-base font-black"
            >
              🕺
            </motion.div>
          </div>
        )}
      </motion.div>
    </div>
  );
}
