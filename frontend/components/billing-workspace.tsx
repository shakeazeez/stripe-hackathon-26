"use client";

import { useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "production" ? "/api/v1" : "http://localhost:8000/api/v1");
type BillingStatus = { active: boolean; price_cents: number; currency: string; period_end: string | null; demo: boolean };

async function fetchStatus(): Promise<BillingStatus> {
  const response = await fetch(`${API}/billing/status`, { headers: { "X-Demo-User": "parent" }, cache: "no-store" });
  if (!response.ok) throw new Error("Billing status is unavailable.");
  return await response.json() as BillingStatus;
}

/** Fixed-price demo checkout; the browser never sends an amount or role. */
export function BillingWorkspace() {
  const [status, setStatus] = useState<BillingStatus | null>(null);
  const [message, setMessage] = useState("");

  useEffect(() => {
    const load = async () => {
      try { setStatus(await fetchStatus()); setMessage(""); }
      catch { setMessage("The demo billing service is unavailable."); }
    };
    void load();
  }, []);

  async function startDemo() {
    setMessage("Activating the simulation…");
    try {
      const response = await fetch(`${API}/billing/subscription/checkout`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Demo-User": "parent" },
        body: JSON.stringify({ idempotency_key: "browser-parent-plus-demo" }),
      });
      if (!response.ok) throw new Error("Demo checkout failed");
      const checkout = await response.json() as { period_end: string };
      setStatus({ active: true, price_cents: 500, currency: "SGD", period_end: checkout.period_end, demo: true });
      setMessage("Plus activated in demo mode. No card was requested or charged.");
    } catch {
      const authoritative = await fetchStatus().catch(() => null);
      if (authoritative?.active) {
        setStatus(authoritative);
        setMessage("Plus is active in demo mode. No card was requested or charged.");
      } else {
        setMessage("The simulation could not be completed.");
      }
    }
  }

  return (
    <section className="shell billing-stage" aria-label="TutorMatch Plus demo">
      <div className="billing-card">
        <div><span className="demo-ribbon">SIMULATION</span><p className="eyebrow">TutorMatch Plus</p><div className="billing-price"><strong>S$5</strong><span>/ month</span></div><p className="billing-small">No card form. No real charge. Access is controlled by server-verified subscription state.</p></div>
        <ul className="billing-benefits"><li>Reviewed paper and worksheet downloads</li><li>Same entitlement for parent and tutor accounts</li><li>Disclosed +5 tutor priority only after eligibility</li><li>Access remains until the recorded period end</li></ul>
        <div className="billing-action">
          {status === null ? <p className="billing-message" role="status">Checking demo status…</p> : status.active ? <div className="active-ticket"><span aria-hidden="true">✓</span><div><strong>Plus is active</strong><p>Demo access until {status.period_end ? new Date(status.period_end).toLocaleDateString("en-SG") : "the recorded expiry"}.</p><button className="button button-secondary replay-button" type="button" onClick={() => void startDemo()}>Replay S$5 demo activation</button></div></div> : <button className="button button-primary" type="button" onClick={() => void startDemo()}>Activate S$5 demo</button>}
          {message ? <p className="billing-message" role="status">{message}</p> : null}
        </div>
      </div>
      <p className="billing-caveat"><strong>Prototype boundary:</strong> this S$5 subscription is a no-charge simulation. Completed lessons use Stripe Connect test checkout when the backend is configured with test credentials; live charges and payouts stay disabled.</p>
    </section>
  );
}
