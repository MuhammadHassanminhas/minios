import type { Metadata } from "next";
import Script from "next/script";
import type { ReactNode } from "react";
import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import { BOOT_SCRIPT } from "@/lib/boot";
import "./globals.css";

export const metadata: Metadata = { title: "MiniOS", icons: { icon: "data:," } };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="light" suppressHydrationWarning className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body>
        <Script id="theme" strategy="beforeInteractive">
          {BOOT_SCRIPT}
        </Script>
        {children}
      </body>
    </html>
  );
}
