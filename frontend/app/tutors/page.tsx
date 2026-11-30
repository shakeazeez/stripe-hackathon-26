import type { Metadata } from "next";

import { MatchingWorkspace } from "@/components/matching-workspace";

export const metadata: Metadata = {
  title: "Find a tutor",
  description: "Find eligible tutors by level, subject, budget, mode and availability.",
};

/** Explainable tutor matching and demo placement flow. */
export default function TutorsPage() {
  return (
    <main id="main-content">
      <section className="match-hero">
        <div className="shell match-hero-grid">
          <div><p className="eyebrow">Eligible first · ranked second</p><h1 className="match-page-title">A shortlist you can question.</h1></div>
          <p>Budget, level, subject and requested schedule filter first. Scores and reasons stay visible. A diagnostic is optional and skipped in this demo.</p>
        </div>
      </section>
      <MatchingWorkspace />
    </main>
  );
}
