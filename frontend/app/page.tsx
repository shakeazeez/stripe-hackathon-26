import Link from "next/link";

/** Public product landing page. */
export default function HomePage() {
  return (
    <main id="main-content">
      <section className="hero">
        <div className="shell hero-grid">
          <div>
            <p className="eyebrow">Singapore tutors · transparent by design</p>
            <h1>Find the <em>right</em> tutor. See where every dollar goes.</h1>
            <p className="hero-copy">Match by subject, level, budget, location and schedule. After a completed lesson, Stripe Connect routes the tutor’s share and TutorMatch’s disclosed first-month commission.</p>
            <div className="cta-row">
              <Link className="button button-primary" href="/tutors">Start matching <span aria-hidden="true">→</span></Link>
              <Link className="button button-secondary" href="/resources">Browse papers <span aria-hidden="true">↗</span></Link>
            </div>
            <ul className="trust-line" aria-label="Product safeguards">
              <li>Explainable matching</li>
              <li>75% routed to the tutor</li>
              <li>Stripe test/demo mode</li>
            </ul>
          </div>
          <aside className="match-sheet hero-receipt" aria-label="Example lesson payment distribution">
            <span className="sheet-tape" aria-hidden="true" />
            <span className="sheet-kicker">Completed lesson · payment distribution</span>
            <h2 className="sheet-title">Aisha R. · P5 Mathematics</h2>
            <div className="hero-receipt-total"><span>Parent pays once</span><strong>S$45.00</strong></div>
            <div className="hero-split-track" aria-hidden="true"><span /><i /></div>
            <div className="hero-receipt-row"><div><strong>Aisha R.</strong><small>Connected tutor account · 75%</small></div><b>S$33.75</b></div>
            <div className="hero-receipt-row"><div><strong>TutorMatch</strong><small>First-month commission · 25%</small></div><b>S$11.25</b></div>
            <p className="sheet-note connect-note"><span aria-hidden="true">↗</span> Built on Stripe Connect</p>
          </aside>
        </div>
      </section>

      <section className="section" id="how-it-works">
        <div className="shell">
          <p className="eyebrow">One clear journey</p>
          <h2 className="section-heading">From “who fits?” to “everyone is paid.”</h2>
          <div className="feature-grid">
            <article className="feature-card"><span className="feature-icon">1</span><strong>Describe what fits</strong><p>Choose level, subject, budget and mode. Hard constraints filter before anyone is ranked.</p></article>
            <article className="feature-card"><span className="feature-icon">2</span><strong>Choose with reasons</strong><p>See compatibility, availability and disclosed Plus priority instead of accepting a black-box recommendation.</p></article>
            <article className="feature-card"><span className="feature-icon">S$</span><strong>Complete and split</strong><p>After both sides confirm the lesson, one checkout routes the tutor share and TutorMatch commission.</p></article>
          </div>
        </div>
      </section>

      <section className="section pricing" id="pricing">
        <div className="shell">
          <p className="eyebrow">The retention layer</p>
          <h2 className="section-heading">Matching stays free. Reviewed practice keeps progress moving.</h2>
          <div className="price-card">
            <div className="price">S$5 <small>/ month</small></div>
            <ul className="price-list">
              <li>Parent Plus or Tutor Plus</li><li>Full reviewed library</li><li>Custom printable papers</li><li>Cancel at period end</li><li>Tutor Plus priority disclosed</li><li>No change to commission</li>
            </ul>
          </div>
          <p className="legal-note">Hackathon prototype. Demo checkout does not collect card details or charge money. Privacy and terms pages are placeholders, not production legal documents.</p>
        </div>
      </section>
    </main>
  );
}
