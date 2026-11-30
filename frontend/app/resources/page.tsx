import type { Metadata } from "next";

import { ResourceWorkspace } from "@/components/resource-workspace";

export const metadata: Metadata = {
  title: "Practice papers",
  description: "Browse rights-cleared samples and build a focused printable practice paper.",
};

/** Rights-aware academic resource library and worksheet builder. */
export default function ResourcesPage() {
  return (
    <main id="main-content">
      <section className="resource-hero">
        <div className="shell resource-hero-grid">
          <div>
            <p className="eyebrow">Reviewed practice library</p>
            <h1 className="resource-title">Practise the topic—not the pile.</h1>
          </div>
          <p className="resource-intro">Choose a supported level and topic, see the real reviewed pool, then generate a printable paper with a separate answer key. Gaps stay visible.</p>
        </div>
      </section>
      <ResourceWorkspace />
    </main>
  );
}
