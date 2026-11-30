"use client";

/** Recoverable route error state. */
export default function ErrorPage({ reset }: Readonly<{ error: Error & { digest?: string }; reset: () => void }>) { return <main id="main-content" className="section"><div className="shell"><p className="eyebrow">Page unavailable</p><h1 className="section-heading">This page could not load.</h1><p>Check your connection, then try again.</p><button className="button button-primary" type="button" onClick={reset}>Try again</button></div></main>; }
