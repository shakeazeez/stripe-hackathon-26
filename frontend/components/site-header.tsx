import Link from "next/link";

/** Desktop site navigation and demo status. */
export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="shell header-inner">
        <Link className="brand" href="/" aria-label="TutorMatch AI home"><span className="brand-mark" aria-hidden="true">T</span><span>TutorMatch AI</span></Link>
        <nav className="desktop-nav" aria-label="Primary navigation">
          <Link className="nav-link" href="/tutors">Find a tutor</Link>
          <Link className="nav-link" href="/resources">Papers</Link>
          <Link className="nav-link" href="/billing">Pricing</Link>
          <span className="demo-pill">Demo · no real charges</span>
        </nav>
      </div>
    </header>
  );
}
