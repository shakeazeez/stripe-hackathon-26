import Link from "next/link";

/** Helpful unknown-route state. */
export default function NotFound() { return <main id="main-content" className="section"><div className="shell"><p className="eyebrow">404</p><h1 className="section-heading">That page is not in this notebook.</h1><Link className="button button-primary" href="/">Return home</Link></div></main>; }
