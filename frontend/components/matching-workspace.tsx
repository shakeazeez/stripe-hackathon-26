"use client";

import { useEffect, useState } from "react";

type Catalogue = { readonly levels: ReadonlyArray<{ id: string; label: string }>; readonly subjects: ReadonlyArray<{ id: string; code: string; name: string }> };
type Match = { readonly tutor_id: string; readonly public_alias: string; readonly rate_cents: number; readonly compatibility_score: number; readonly priority_boost: number; readonly priority_disclosed: boolean; readonly reasons: ReadonlyArray<string> };
type Flow = { readonly tag: "idle" } | { readonly tag: "loading" } | { readonly tag: "matched" } | { readonly tag: "requested"; readonly placementId: string; readonly tutorAlias: string; readonly rateCents: number } | { readonly tag: "accepted"; readonly placementId: string; readonly tutorAlias: string; readonly rateCents: number } | { readonly tag: "active"; readonly lessonId: string; readonly paid: boolean; readonly tutorAlias: string; readonly rateCents: number; readonly paymentMessage?: string } | { readonly tag: "error"; readonly message: string };

const apiBase = process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "production" ? "/api/v1" : "http://localhost:8000/api/v1");
const jsonHeaders = (persona: string) => ({ "Content-Type": "application/json", "X-Demo-User": persona });
const tutorPersona = (alias: string) => alias === "Jun Liang" ? "tutor-jun" : alias === "Nadia P." ? "tutor-nadia" : "tutor";
const formatSgd = (cents: number) => `S$${(cents / 100).toFixed(2)}`;

function demoLessonWindow(placementId: string): { readonly start: string; readonly end: string } {
  let hash = 2166136261;
  for (const character of placementId) {
    hash ^= character.charCodeAt(0);
    hash = Math.imul(hash, 16777619);
  }
  const millisecondsPerHour = 60 * 60 * 1000;
  const hoursAcrossOneYear = 365 * 24;
  const hourOffset = (hash >>> 0) % hoursAcrossOneYear;
  const nextWholeHour = Math.ceil(Date.now() / millisecondsPerHour) * millisecondsPerHour;
  const start = new Date(nextWholeHour + (hourOffset + 1) * millisecondsPerHour);
  return { start: start.toISOString(), end: new Date(start.getTime() + 60 * 60 * 1000).toISOString() };
}

/** Parent match request with visible ranking reasons and a complete fictional placement demo. */
export function MatchingWorkspace() {
  const [catalogue, setCatalogue] = useState<Catalogue | null>(null);
  const [levelId, setLevelId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [budget, setBudget] = useState(5000);
  const [mode, setMode] = useState("");
  const [matches, setMatches] = useState<ReadonlyArray<Match>>([]);
  const [flow, setFlow] = useState<Flow>({ tag: "loading" });

  useEffect(() => {
    const load = async () => {
      try {
        const response = await fetch(`${apiBase}/curriculum`);
        if (!response.ok) throw new Error("Matching catalogue is unavailable.");
        const body = await response.json() as Catalogue;
        setCatalogue(body);
        const level = body.levels.find((item) => item.label === "Primary 5") ?? body.levels[0];
        const subject = body.subjects.find((item) => item.code === "MATH") ?? body.subjects[0];
        if (level && subject) { setLevelId(level.id); setSubjectId(subject.id); }
        setFlow({ tag: "idle" });
      } catch (error) { setFlow({ tag: "error", message: error instanceof Error ? error.message : "Matching could not load." }); }
    };
    void load();
  }, []);

  const findMatches = async () => {
    setFlow({ tag: "loading" });
    try {
      const request = { curriculum_level_id: levelId, subject_id: subjectId, budget_cents: budget, area: "Bishan", slot_start: "2026-12-05T10:30:00Z", slot_end: "2026-12-05T11:30:00Z", ...(mode ? { teaching_mode: mode } : {}) };
      const response = await fetch(`${apiBase}/matches`, { method: "POST", headers: jsonHeaders("parent"), body: JSON.stringify(request) });
      const body = await response.json() as { results?: ReadonlyArray<Match>; message?: string };
      if (!response.ok || !body.results) throw new Error(body.message ?? "Matching failed.");
      setMatches(body.results);
      setFlow({ tag: "matched" });
    } catch (error) { setFlow({ tag: "error", message: error instanceof Error ? error.message : "Matching failed." }); }
  };

  const requestTutor = async (match: Match) => {
    const response = await fetch(`${apiBase}/placements`, { method: "POST", headers: jsonHeaders("parent"), body: JSON.stringify({ tutor_profile_id: match.tutor_id, subject_id: subjectId }) });
    const body = await response.json() as { id?: string; message?: string };
    if (!response.ok || !body.id) { setFlow({ tag: "error", message: body.message ?? "Placement request failed." }); return; }
    setFlow({ tag: "requested", placementId: body.id, tutorAlias: match.public_alias, rateCents: match.rate_cents });
  };

  const acceptDemo = async (placementId: string, alias: string, rateCents: number) => {
    const response = await fetch(`${apiBase}/placements/${placementId}/accept`, { method: "POST", headers: jsonHeaders(tutorPersona(alias)) });
    if (!response.ok) { setFlow({ tag: "error", message: "The tutor could not accept this request." }); return; }
    setFlow({ tag: "accepted", placementId, tutorAlias: alias, rateCents });
  };

  const completeDemoLesson = async (placementId: string, alias: string, rateCents: number) => {
    const lessonWindow = demoLessonWindow(placementId);
    const lessonResponse = await fetch(`${apiBase}/placements/${placementId}/lessons`, { method: "POST", headers: jsonHeaders("parent"), body: JSON.stringify({ scheduled_at: lessonWindow.start, scheduled_end_at: lessonWindow.end }) });
    const lesson = await lessonResponse.json() as { id?: string; message?: string };
    if (!lessonResponse.ok || !lesson.id) { setFlow({ tag: "error", message: lesson.message ?? "Lesson scheduling failed." }); return; }
    await fetch(`${apiBase}/lessons/${lesson.id}/complete`, { method: "POST", headers: jsonHeaders("parent") });
    const completed = await fetch(`${apiBase}/lessons/${lesson.id}/complete`, { method: "POST", headers: jsonHeaders(tutorPersona(alias)) });
    if (!completed.ok) { setFlow({ tag: "error", message: "Both confirmations were not recorded." }); return; }
    setFlow({ tag: "active", lessonId: lesson.id, paid: false, tutorAlias: alias, rateCents });
  };

  const payLesson = async (lessonId: string) => {
    try {
      const response = await fetch(`${apiBase}/lessons/${lessonId}/checkout`, { method: "POST", headers: jsonHeaders("parent"), body: JSON.stringify({ idempotency_key: `hackathon-${lessonId}` }) });
      const result = await response.json() as { checkout_url?: string; message?: string; status?: string };
      if (!response.ok) throw new Error(result.message ?? "Lesson checkout could not be started.");
      if (result.checkout_url) { window.location.assign(result.checkout_url); return; }
      setFlow((current) => current.tag === "active" ? { ...current, paid: true, paymentMessage: result.message ?? "Demo payment recorded; no card charged." } : current);
    } catch (error) {
      setFlow({ tag: "error", message: error instanceof Error ? error.message : "Lesson checkout failed." });
    }
  };

  return (
    <section className="section"><div className="shell matching-layout">
      <div className="match-form-card"><p className="eyebrow">Your non-negotiables</p><h2>Start with fit.</h2>
        {catalogue ? <form onSubmit={(event) => { event.preventDefault(); void findMatches(); }}>
          <label><span>Level</span><select value={levelId} onChange={(event) => setLevelId(event.target.value)}>{catalogue.levels.map((level) => <option key={level.id} value={level.id}>{level.label}</option>)}</select></label>
          <label><span>Subject</span><select value={subjectId} onChange={(event) => setSubjectId(event.target.value)}>{catalogue.subjects.map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}</select></label>
          <label><span>Maximum hourly budget</span><input type="range" min="3000" max="8000" step="500" value={budget} onChange={(event) => setBudget(Number(event.target.value))} /><output>S${budget / 100}/hour</output></label>
          <label><span>Lesson mode</span><select value={mode} onChange={(event) => setMode(event.target.value)}><option value="">Either mode</option><option value="online">Online</option><option value="in_person">In person</option></select></label>
          <div className="assessment-skip"><span aria-hidden="true">✓</span><div><strong>No assessment needed</strong><small>You can add reviewed topic results later. Skipping never lowers a score.</small></div></div>
          <button className="button button-primary builder-submit" disabled={flow.tag === "loading"} type="submit">{flow.tag === "loading" ? "Finding eligible tutors…" : "Show eligible tutors"}</button>
        </form> : <p>Loading supported combinations…</p>}
      </div>
      <div className="match-results" aria-live="polite"><div className="results-heading"><div><p className="eyebrow">Your shortlist</p><h2>{matches.length ? `${matches.length} eligible matches` : "Ready when you are."}</h2></div><span className="algorithm-label">matching-v1</span></div>
        {flow.tag === "error" ? <p className="form-message error-message" role="alert">{flow.message}</p> : null}
        {matches.map((match, index) => <article className="tutor-result" key={match.tutor_id}><div className="rank-number">{String(index + 1).padStart(2, "0")}</div><div className="tutor-result-main"><div className="tutor-result-title"><div><h3>{match.public_alias}</h3><p>S${match.rate_cents / 100}/hour · Fictional demo profile</p></div><div className="compatibility"><strong>{match.compatibility_score}</strong><span>compatibility</span></div></div>{match.priority_disclosed ? <p className="boost-disclosure">Tutor Plus priority: +{match.priority_boost} ranking points. Compatibility is unchanged.</p> : null}<ul>{match.reasons.map((reason) => <li key={reason}>{reason}</li>)}</ul><button className="button button-secondary" type="button" onClick={() => void requestTutor(match)} disabled={flow.tag === "requested" || flow.tag === "accepted" || flow.tag === "active"}>Request {match.public_alias}</button></div></article>)}
        {flow.tag === "requested" ? <div className="placement-step"><span className="state-dot" /><div><strong>Placement requested</strong><p>Switch to the fictional tutor to demonstrate server-authorised acceptance.</p><button className="button button-primary" type="button" onClick={() => void acceptDemo(flow.placementId, flow.tutorAlias, flow.rateCents)}>Tutor accepts demo</button></div></div> : null}
        {flow.tag === "accepted" ? <div className="placement-step"><span className="state-dot" /><div><strong>Tutor accepted</strong><p>The next step schedules one lesson and records both confirmations.</p><button className="button button-primary" type="button" onClick={() => void completeDemoLesson(flow.placementId, flow.tutorAlias, flow.rateCents)}>Complete demo lesson</button></div></div> : null}
        {flow.tag === "active" ? <div className="placement-step active-step" role="status"><span className="state-dot" /><div className="active-step-content"><strong>Placement active · lesson confirmed</strong><p>TutorMatch earns 25% on eligible paid lessons during the placement’s first 28 days. Later lessons have 0% placement commission.</p><div className="payment-receipt"><div className="receipt-heading"><div><span className="receipt-kicker">Stripe Connect</span><h3>One lesson. One transparent split.</h3></div><div className="receipt-total"><span>Lesson total</span><strong>{formatSgd(flow.rateCents)}</strong></div></div><div className="split-track" aria-hidden="true"><span className="tutor-split" /><span className="platform-split" /></div><div className="receipt-row"><div><strong>{flow.tutorAlias}</strong><span>Connected tutor account · 75%</span></div><b>{formatSgd(flow.rateCents - Math.round(flow.rateCents * 0.25))}</b></div><div className="receipt-row"><div><strong>TutorMatch</strong><span>First-month platform commission · 25%</span></div><b>{formatSgd(Math.round(flow.rateCents * 0.25))}</b></div><p className="receipt-note">The server owns the amount and destination. A signed webhook confirms payment; returning from checkout does not.</p></div>{flow.paid ? <p className="payment-confirmed">{flow.paymentMessage}</p> : <><p>Continue with the configured Stripe test checkout or deterministic no-charge demo.</p><button className="button button-primary" type="button" onClick={() => void payLesson(flow.lessonId)}>Pay lesson · test/demo mode</button></>}</div></div> : null}
      </div>
    </div></section>
  );
}
