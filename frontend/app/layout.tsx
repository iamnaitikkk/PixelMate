import type { Metadata } from "next";
import { Press_Start_2P } from "next/font/google";
import "./globals.css";

const pixelFont = Press_Start_2P({
  weight: "400",
  subsets: ["latin"],
  variable: "--font-pixel",
  display: "swap",
});

export const metadata: Metadata = {
  title: "PixelMate — Build a pixel buddy for your desktop",
  description: "Create a personalized pixel-art desktop companion with hats, capes, a pet dog, and dramatic reactions.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{
          __html: `(function(){var t=localStorage.getItem('pm-theme');if(t==='dark')document.documentElement.classList.add('dark');})()`
        }} />
      </head>
      <body className={pixelFont.variable}>{children}</body>
    </html>
  );
}
