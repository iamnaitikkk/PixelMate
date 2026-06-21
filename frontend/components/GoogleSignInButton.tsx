"use client";

import { useEffect, useRef, useState } from "react";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              type?: "standard" | "icon";
              theme?: "outline" | "filled_blue" | "filled_black";
              size?: "large" | "medium" | "small";
              shape?: "rectangular" | "pill" | "circle" | "square";
              width?: number;
              text?: "signin_with" | "signup_with" | "continue_with";
              logo_alignment?: "left" | "center";
            }
          ) => void;
        };
      };
    };
  }
}

const SCRIPT_SRC = "https://accounts.google.com/gsi/client";

/** Loads the Google Identity Services script once and reuses it across
 * every mount of this component (the login and signup pages both render
 * it), instead of injecting a duplicate <script> tag each time. */
let scriptLoadingPromise: Promise<void> | null = null;
function loadGoogleScript(): Promise<void> {
  if (typeof window === "undefined") return Promise.resolve();
  if (window.google?.accounts?.id) return Promise.resolve();
  if (scriptLoadingPromise) return scriptLoadingPromise;

  scriptLoadingPromise = new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${SCRIPT_SRC}"]`);
    if (existing) {
      existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error("Failed to load Google script")));
      return;
    }
    const script = document.createElement("script");
    script.src = SCRIPT_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error("Failed to load Google script"));
    document.head.appendChild(script);
  });
  return scriptLoadingPromise;
}

type Props = {
  /** "signin_with" for the login page, "signup_with" for the signup page —
   * matches Google's branding guidance to label the button by intent. */
  text?: "signin_with" | "signup_with" | "continue_with";
  onCredential: (credential: string) => void;
  onError?: (message: string) => void;
};

export function GoogleSignInButton({ text = "continue_with", onCredential, onError }: Props) {
  const buttonRef = useRef<HTMLDivElement>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "unconfigured" | "error">("loading");
  const clientId = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;

  useEffect(() => {
    if (!clientId) {
      // Not a real error — just means the developer hasn't set up Google
      // Sign-In yet. We hide the button rather than show a broken one.
      setStatus("unconfigured");
      return;
    }

    let cancelled = false;

    loadGoogleScript()
      .then(() => {
        if (cancelled || !buttonRef.current || !window.google) return;
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: (response) => onCredential(response.credential),
        });
        window.google.accounts.id.renderButton(buttonRef.current, {
          type: "standard",
          theme: "outline",
          size: "large",
          shape: "rectangular",
          width: 360,
          text,
          logo_alignment: "center",
        });
        setStatus("ready");
      })
      .catch(() => {
        if (cancelled) return;
        setStatus("error");
        onError?.("Could not load Google Sign-In. Check your internet connection and try again.");
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clientId, text]);

  if (status === "unconfigured") return null;

  return (
    <div className="mt-4">
      <div ref={buttonRef} className={status === "ready" ? "" : "hidden"} />
      {status === "loading" && (
        <div className="flex h-11 w-full items-center justify-center border-2 border-ink bg-white text-sm font-bold text-[#64748b]">
          Loading Google Sign-In…
        </div>
      )}
      {status === "error" && (
        <div className="flex h-11 w-full items-center justify-center border-2 border-coral bg-white text-sm font-bold text-coral">
          Google Sign-In unavailable
        </div>
      )}
    </div>
  );
}
