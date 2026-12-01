"use client";

import { useCallback, useEffect, useMemo, useState } from "react";

type Level = { readonly id: string; readonly label: string; readonly band: string };
type Subject = { readonly id: string; readonly code: string; readonly name: string };
type Coverage = { readonly curriculum_level_id: string; readonly subject_id: string; readonly question_count: number };
type Topic = { readonly id: string; readonly code: string; readonly name: string; readonly question_count: number };
type Paper = { readonly id: string; readonly year: number; readonly school_label: string; readonly exam_type: string; readonly attribution: string; readonly is_sample: boolean };
type Catalogue = { readonly levels: ReadonlyArray<Level>; readonly subjects: ReadonlyArray<Subject>; readonly coverage: ReadonlyArray<Coverage>; readonly coverage_note: string };
type Status = { readonly tag: "idle" } | { readonly tag: "loading" } | { readonly tag: "error"; readonly message: string } | { readonly tag: "ready"; readonly worksheetId: string; readonly downloadUrl: string };
type PaperIndexStatus = { readonly tag: "loading" } | { readonly tag: "ready" } | { readonly tag: "error" };

const apiBase = process.env.NEXT_PUBLIC_API_URL ?? (process.env.NODE_ENV === "production" ? "/api/v1" : "http://localhost:8000/api/v1");
const demoHeaders = { "Content-Type": "application/json", "X-Demo-User": "parent-b" } as const;

function safeMessage(input: unknown): string {
  if (typeof input === "object" && input !== null && "message" in input && typeof input.message === "string") return input.message;
  return "The resource service could not complete that request. Check that the backend is running.";
}

/** Interactive library and deterministic worksheet flow for the subscribed demo parent. */
export function ResourceWorkspace() {
  const [catalogue, setCatalogue] = useState<Catalogue | null>(null);
  const [topics, setTopics] = useState<ReadonlyArray<Topic>>([]);
  const [papers, setPapers] = useState<ReadonlyArray<Paper>>([]);
  const [levelId, setLevelId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [topicId, setTopicId] = useState("");
  const [count, setCount] = useState(5);
  const [status, setStatus] = useState<Status>({ tag: "loading" });
  const [paperIndexStatus, setPaperIndexStatus] = useState<PaperIndexStatus>({ tag: "loading" });

  useEffect(() => {
    const load = async () => {
      try {
        const catalogueResponse = await fetch(`${apiBase}/curriculum`);
        if (!catalogueResponse.ok) throw new Error("The resource catalogue is unavailable.");
        const nextCatalogue = (await catalogueResponse.json()) as Catalogue;
        setCatalogue(nextCatalogue);
        const preferredLevel = nextCatalogue.levels.find((level) => level.label === "Primary 5") ?? nextCatalogue.levels[0];
        const preferredSubject = nextCatalogue.subjects.find((subject) => subject.code === "MATH") ?? nextCatalogue.subjects[0];
        if (preferredLevel && preferredSubject) { setLevelId(preferredLevel.id); setSubjectId(preferredSubject.id); }
        setStatus({ tag: "idle" });
      } catch (error) { setStatus({ tag: "error", message: error instanceof Error ? error.message : safeMessage(error) }); }
    };
    void load();
  }, []);

  useEffect(() => {
    const loadPapers = async () => {
      try {
        const response = await fetch(`${apiBase}/papers`);
        if (!response.ok) { setPaperIndexStatus({ tag: "error" }); return; }
        const payload = (await response.json()) as { items: ReadonlyArray<Paper> };
        setPapers(payload.items);
        setPaperIndexStatus({ tag: "ready" });
      } catch { setPaperIndexStatus({ tag: "error" }); }
    };
    void loadPapers();
  }, []);

  useEffect(() => {
    if (!levelId || !subjectId) return;
    const loadTopics = async () => {
      setTopicId("");
      const response = await fetch(`${apiBase}/topics?curriculum_level_id=${encodeURIComponent(levelId)}&subject_id=${encodeURIComponent(subjectId)}`);
      if (!response.ok) { setTopics([]); return; }
      const payload = (await response.json()) as { items: ReadonlyArray<Topic> };
      setTopics(payload.items);
      const first = payload.items.find((item) => item.question_count > 0) ?? payload.items[0];
      if (first) setTopicId(first.id);
    };
    void loadTopics();
  }, [levelId, subjectId]);

  const available = useMemo(() => catalogue?.coverage.find((entry) => entry.curriculum_level_id === levelId && entry.subject_id === subjectId)?.question_count ?? 0, [catalogue, levelId, subjectId]);

  const generate = useCallback(async () => {
    if (!topicId) { setStatus({ tag: "error", message: "Choose a supported topic first." }); return; }
    setStatus({ tag: "loading" });
    try {
      const response = await fetch(`${apiBase}/worksheets`, { method: "POST", headers: demoHeaders, body: JSON.stringify({ curriculum_level_id: levelId, subject_id: subjectId, topic_ids: [topicId], difficulty: 2, question_count: count, include_answers: true, include_solutions: true }) });
      const body = await response.json() as { id?: string; download_url?: string; message?: string };
      if (!response.ok || !body.id) throw new Error(body.message ?? "Worksheet generation failed.");
      let issuedUrl = body.download_url;
      if (!issuedUrl) {
        const linkResponse = await fetch(`${apiBase}/worksheets/${body.id}/download`, { method: "POST", headers: demoHeaders });
        const linkBody = await linkResponse.json() as { download_url?: string; message?: string };
        if (!linkResponse.ok || !linkBody.download_url) throw new Error(linkBody.message ?? "Download preparation failed.");
        issuedUrl = linkBody.download_url;
      }
      const downloadUrl = issuedUrl.startsWith("http") ? issuedUrl : `${apiBase.replace(/\/api\/v1$/, "")}${issuedUrl}`;
      setStatus({ tag: "ready", worksheetId: body.id, downloadUrl });
    } catch (error) { setStatus({ tag: "error", message: error instanceof Error ? error.message : safeMessage(error) }); }
  }, [count, levelId, subjectId, topicId]);

  return (
    <section className="section resource-workspace" aria-label="Practice paper workspace">
      <div className="shell workspace-grid">
        <div className="builder-card">
          <div className="card-heading-row"><div><p className="eyebrow">Build a paper</p><h2>Focus the next 30 minutes.</h2></div><span className="plus-badge">Plus demo</span></div>
          {catalogue ? <form onSubmit={(event) => { event.preventDefault(); void generate(); }}>
            <div className="field-grid">
              <label><span>Level</span><select value={levelId} onChange={(event) => setLevelId(event.target.value)}>{catalogue.levels.map((level) => <option key={level.id} value={level.id}>{level.label}</option>)}</select></label>
              <label><span>Subject</span><select value={subjectId} onChange={(event) => setSubjectId(event.target.value)}>{catalogue.subjects.map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}</select></label>
            </div>
            <label><span>Topic</span><select value={topicId} onChange={(event) => setTopicId(event.target.value)} disabled={topics.length === 0}><option value="">{topics.length ? "Choose a topic" : "No reviewed topics yet"}</option>{topics.map((topic) => <option key={topic.id} value={topic.id}>{topic.name}</option>)}</select></label>
            <label><span>Questions</span><input type="range" min="1" max={Math.max(1, Math.min(10, available))} value={Math.min(count, Math.max(1, available))} onChange={(event) => setCount(Number(event.target.value))} /><output>{Math.min(count, Math.max(1, available))} questions</output></label>
            <div className="coverage-strip"><strong>{available}</strong><span>reviewed questions in this combination</span></div>
            <p className="field-note">Difficulty: developing · Answers and worked solutions included · Deterministic selection</p>
            <button className="button button-primary builder-submit" type="submit" disabled={status.tag === "loading" || available === 0}>{status.tag === "loading" ? "Building paper…" : "Build practice paper"}</button>
            {status.tag === "error" ? <p className="form-message error-message" role="alert">{status.message}</p> : null}
            {status.tag === "ready" ? <div className="form-message success-message" role="status"><strong>Paper ready.</strong><span>Original questions, answer key and worked solutions.</span><a className="button button-secondary" href={status.downloadUrl}>Download PDF</a></div> : null}
          </form> : <p aria-live="polite">Loading the curriculum catalogue…</p>}
        </div>
        <aside className="library-card">
          <p className="eyebrow">Library</p><h2>Rights first, always.</h2><p>Only original or authorised records appear here. Public availability never implies permission to redistribute.</p>
          <div className="paper-list">{paperIndexStatus.tag === "loading" ? <p className="library-loading">Loading the reviewed paper index…</p> : null}{paperIndexStatus.tag === "error" ? <p className="library-loading">The paper index is temporarily unavailable. The worksheet builder still works.</p> : null}{papers.map((paper) => <article className="paper-row" key={paper.id}><div><span className="paper-year">{paper.year}</span><strong>{paper.school_label}</strong><small>{paper.exam_type} · {paper.is_sample ? "Free sample" : "Plus"}</small></div><span className="rights-chip">Original</span></article>)}</div>
          <p className="coverage-note">{catalogue?.coverage_note ?? "Loading coverage…"}</p>
        </aside>
      </div>
    </section>
  );
}
