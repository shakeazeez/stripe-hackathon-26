"use client";

import { useEffect } from "react";

/** Registers the public-shell-only service worker in supporting browsers. */
export function ServiceWorkerRegistration() {
  useEffect(() => {
    if ("serviceWorker" in navigator) {
      void navigator.serviceWorker.register("/sw.js", { scope: "/" });
    }
  }, []);
  return null;
}
