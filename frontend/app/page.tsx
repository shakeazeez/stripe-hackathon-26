import Link from "next/link";

const matches = [
  { initials: "AR", name: "Aisha R.", meta: "Sec 2 Mathematics · Bishan", score: "94% match", priority: false },
  { initials: "JL", name: "Jun Liang", meta: "Sec 2 Mathematics · Online", score: "91% match", priority: true },
  { initials: "NP", name: "Nadia P.", meta: "Sec 2 Mathematics · Toa Payoh", score: "88% match", priority: false },
] as const;

/** Public product landing page. */
export default function HomePage() {
  return (
    <main id="main-content">
      <section className="hero">
        <div className="shell hero-grid">
          <div>
            <p className="eyebrow">Singapore curriculum · built for fit</p>
            <h1>One place to find the <em>right</em> tutor—and practise.</h1>
            <p className="hero-copy">Match by what actually matters: subject, level, budget, location and schedule. Then turn reviewed questions into a printable practice paper.</p>
            <div className="cta-row">
              <Link className="button button-primary" href="/tutors">Find a tutor <span aria-hidden="true">→</span></Link>
              <Link className="button button-secondary" href="/resources">Browse papers <span aria-hidden="true">↗</span></Link>
            </div>
            <ul className="trust-line" aria-label="Product safeguards">
              <li>No diagnostic required</li>
              <li>Original demo questions</li>
              <li>Priority is always disclosed</li>
            </ul>
          </div>
          <aside className="match-sheet" aria-label="Example tutor matches">
            <span className="sheet-tape" aria-hidden="true" />
            <span className="sheet-kicker">Example match sheet</span>
            <h2 className="sheet-title">Sec 2 Mathematics</h2>
            {matches.map((match) => (
              <div className="match-row" key={match.name}>
                <span className="avatar" aria-hidden="true">{match.initials}</span>
                <div><div className="match-name">{match.name}</div><div className="match-meta">{match.meta}</div></div>
                <div className="score">{match.score}{match.priority ? <span className="priority">Plus</span> : null}</div>
              </div>
            ))}
            <p className="sheet-note">Plus placement adds at most 5 ranking points after eligibility. Compatibility remains separate.</p>
          </aside>
        </div>
      </section>

      <section className="section" id="how-it-works">
        <div className="shell">
          <p className="eyebrow">Two useful paths, one account</p>
          <h2 className="section-heading">From “where do I start?” to something useful today.</h2>
          <div className="feature-grid">
            <article className="feature-card"><span className="feature-icon">1</span><strong>Describe the need</strong><p>Choose a real curriculum level and subject, then add budget, mode, area and timing only when they matter.</p></article>
            <article className="feature-card"><span className="feature-icon">2</span><strong>See eligible matches</strong><p>Hard constraints filter first. Every ranking reason comes from the profile and your request—not a black box.</p></article>
            <article className="feature-card"><span className="feature-icon">PDF</span><strong>Build focused practice</strong><p>Select reviewed topic questions, see coverage before generating, and print answers in a separate section.</p></article>
          </div>
        </div>
      </section>

      <section className="section pricing" id="pricing">
        <div className="shell">
          <p className="eyebrow">Straightforward demo pricing</p>
          <h2 className="section-heading">Matching stays free. The full paper library is S$5 a month.</h2>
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
