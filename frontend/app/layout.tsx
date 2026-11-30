import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";

import { BottomNavigation } from "@/components/bottom-navigation";
import { SiteHeader } from "@/components/site-header";
import { ServiceWorkerRegistration } from "@/components/service-worker-registration";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "TutorMatch AI", template: "%s | TutorMatch AI" },
  description: "Find a suitable Singapore tutor and build reviewed practice papers.",
  manifest: "/manifest.webmanifest",
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#112a46",
};

/** Root application shell with responsive public navigation. */
export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main-content">Skip to content</a>
        <SiteHeader />
        {children}
        <BottomNavigation />
        <ServiceWorkerRegistration />
      </body>
    </html>
  );
}
