import type { MetadataRoute } from "next";

/** Install metadata for the public shell; private responses are never cached. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "TutorMatch AI",
    short_name: "TutorMatch",
    description: "Tutor matching and reviewed practice papers for Singapore families.",
    start_url: "/",
    scope: "/",
    display: "standalone",
    background_color: "#f7f7f2",
    theme_color: "#112a46",
    icons: [
      { src: "/icons/icon-192.svg", sizes: "192x192", type: "image/svg+xml", purpose: "any" },
      { src: "/icons/icon-512.svg", sizes: "512x512", type: "image/svg+xml", purpose: "any" },
      { src: "/icons/icon-512.svg", sizes: "512x512", type: "image/svg+xml", purpose: "maskable" },
    ],
  };
}
