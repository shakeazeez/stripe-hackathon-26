import Link from "next/link";

/** Mobile-first persistent navigation with 44px-plus touch targets. */
export function BottomNavigation() {
  return (
    <nav className="bottom-nav" aria-label="Mobile navigation">
      <Link className="bottom-link" href="/"><span aria-hidden="true">⌂</span><span>Home</span></Link>
      <Link className="bottom-link" href="/tutors"><span aria-hidden="true">◎</span><span>Tutors</span></Link>
      <Link className="bottom-link" href="/resources"><span aria-hidden="true">▤</span><span>Papers</span></Link>
    </nav>
  );
}
