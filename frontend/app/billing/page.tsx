import type { Metadata } from "next";

import { BillingWorkspace } from "@/components/billing-workspace";

export const metadata: Metadata = { title: "TutorMatch Plus" };

/** Honest no-charge subscription demo. */
export default function BillingPage() {
  return (
    <main id="main-content" className="billing-page">
      <section className="shell billing-hero">
        <p className="eyebrow">One plan, two useful tools</p>
        <h1>Plus, without the fine-print fog.</h1>
        <p>Unlock reviewed practice downloads. Tutors also receive a disclosed ranking priority—but eligibility and compatibility always come first.</p>
      </section>
      <BillingWorkspace />
    </main>
  );
}
