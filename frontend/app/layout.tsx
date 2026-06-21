import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PixelMate",
  description: "Create a personalized pixel-art desktop companion.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
