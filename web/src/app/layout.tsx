import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "atelier — design workspace",
  description: "Self-hosted infinite-canvas design workspace and pattern editor for a bespoke clothing brand.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body>{children}</body>
    </html>
  );
}
