import { useCallback, useEffect, useMemo, useState } from "react";

const DECISION_LABELS = {
  book_induction: "Book an induction",
  ask_for_more_information: "Ask for more information",
  decline: "Decline",
};

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...options.headers },
    ...options,
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      message = `${message}: ${response.statusText}`;
    }
    throw new Error(message);
  }
  return response.json();
}

function Field({ label, children }) {
  if (children === undefined || children === null || children === "") return null;
  return (
    <div className="field">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function App() {
  const [filters, setFilters] = useState({
    search: "",
    area_id: "",
    needs_review: "",
    decision: "",
  });
  const [applications, setApplications] = useState([]);
  const [submissionStatus, setSubmissionStatus] = useState({
    rejected: [],
    superseded: [],
  });
  const [queueView, setQueueView] = useState("current");
  const [selectedArchive, setSelectedArchive] = useState(null);
  const [selectedId, setSelectedId] = useState("");
  const [detail, setDetail] = useState(null);
  const [decision, setDecision] = useState("book_induction");
  const [reason, setReason] = useState("");
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [savingDecision, setSavingDecision] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const areaIds = useMemo(
    () => [...new Set(applications.flatMap((item) => item.requested_areas))].sort(),
    [applications],
  );

  const loadApplications = useCallback(async (signal) => {
    setLoadingList(true);
    setError("");
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(filters)) {
      if (value !== "") params.set(key, value);
    }
    try {
      const rows = await request(`/api/applications?${params}`, { signal });
      setApplications(rows);
      setSelectedId((current) =>
        rows.some((row) => row.application_id === current)
          ? current
          : rows[0]?.application_id || "",
      );
    } catch (loadError) {
      if (loadError.name !== "AbortError") setError(loadError.message);
    } finally {
      if (!signal?.aborted) setLoadingList(false);
    }
  }, [filters]);

  useEffect(() => {
    const controller = new AbortController();
    loadApplications(controller.signal);
    return () => controller.abort();
  }, [loadApplications]);

  useEffect(() => {
    const controller = new AbortController();
    request("/api/submissions/status", { signal: controller.signal })
      .then(setSubmissionStatus)
      .catch((loadError) => {
        if (loadError.name !== "AbortError") setError(loadError.message);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      return undefined;
    }
    const controller = new AbortController();
    setLoadingDetail(true);
    setError("");
    request(`/api/applications/${encodeURIComponent(selectedId)}`, {
      signal: controller.signal,
    })
      .then((record) => {
        setDetail(record);
        setDecision(record.current_decision?.decision || "book_induction");
        setReason(record.current_decision?.reason || "");
      })
      .catch((loadError) => {
        if (loadError.name !== "AbortError") setError(loadError.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingDetail(false);
      });
    return () => controller.abort();
  }, [selectedId]);

  async function submitDecision(event) {
    event.preventDefault();
    if (!detail) return;
    setSavingDecision(true);
    setError("");
    setNotice("");
    try {
      await request(
        `/api/applications/${encodeURIComponent(detail.application_id)}/decision`,
        {
          method: "PUT",
          body: JSON.stringify({ decision, reason }),
        },
      );
      setNotice("Your decision was saved to the review history.");
      await loadApplications();
      const updated = await request(
        `/api/applications/${encodeURIComponent(detail.application_id)}`,
      );
      setDetail(updated);
    } catch (saveError) {
      setError(saveError.message);
    } finally {
      setSavingDecision(false);
    }
  }

  const application = detail?.application;
  const applicant = application?.applicant || {};
  const archiveRows = submissionStatus[queueView] || [];

  function selectQueueView(view) {
    setQueueView(view);
    setSelectedArchive(null);
    setNotice("");
  }

  return (
    <main className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">B</span>
          <div>
            <p className="eyebrow">BRASSWORK MAKERSPACE</p>
            <h1>Application review</h1>
          </div>
        </div>
        <a className="export-button" href="/api/decisions.csv">
          Export decisions.csv
        </a>
      </header>

      <div className="notice-bar">
        <span className="notice-dot" />
        Human review required. AI drafts are suggestions only.
      </div>

      {error && <div className="banner error" role="alert">{error}</div>}
      {notice && <div className="banner success" role="status">{notice}</div>}

      <section className="workspace">
        <aside className="queue-panel" aria-label="Application queue">
          <div className="queue-heading">
            <div>
              <p className="eyebrow">REVIEW QUEUE</p>
              <h2>Applications <span>{applications.length}</span></h2>
            </div>
          </div>
          <div className="queue-tabs" role="tablist" aria-label="Submission status">
            <button
              aria-selected={queueView === "current"}
              className={queueView === "current" ? "active" : ""}
              onClick={() => selectQueueView("current")}
              role="tab"
              type="button"
            >
              Current <span>{applications.length}</span>
            </button>
            <button
              aria-selected={queueView === "superseded"}
              className={queueView === "superseded" ? "active" : ""}
              onClick={() => selectQueueView("superseded")}
              role="tab"
              type="button"
            >
              Superseded <span>{submissionStatus.superseded.length}</span>
            </button>
            <button
              aria-selected={queueView === "rejected"}
              className={queueView === "rejected" ? "active" : ""}
              onClick={() => selectQueueView("rejected")}
              role="tab"
              type="button"
            >
              Rejected <span>{submissionStatus.rejected.length}</span>
            </button>
          </div>
          {queueView === "current" && <div className="filters">
            <label>
              Search
              <input
                type="search"
                placeholder="Name, email, or project"
                value={filters.search}
                onChange={(event) =>
                  setFilters({ ...filters, search: event.target.value })
                }
              />
            </label>
            <div className="filter-row">
              <label>
                Area
                <select
                  value={filters.area_id}
                  onChange={(event) =>
                    setFilters({ ...filters, area_id: event.target.value })
                  }
                >
                  <option value="">All areas</option>
                  {areaIds.map((id) => <option key={id} value={id}>{id}</option>)}
                </select>
              </label>
              <label>
                Review flag
                <select
                  value={filters.needs_review}
                  onChange={(event) =>
                    setFilters({ ...filters, needs_review: event.target.value })
                  }
                >
                  <option value="">All</option>
                  <option value="true">Needs review</option>
                  <option value="false">No flag</option>
                </select>
              </label>
            </div>
            <label>
              Staff decision
              <select
                value={filters.decision}
                onChange={(event) =>
                  setFilters({ ...filters, decision: event.target.value })
                }
              >
                <option value="">All decisions</option>
                <option value="undecided">Not decided</option>
                {Object.entries(DECISION_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
          </div>}
          <div className="application-list">
            {queueView === "current" && loadingList && <p className="empty-state">Loading applications…</p>}
            {queueView === "current" && !loadingList && applications.length === 0 && (
              <p className="empty-state">No applications match these filters.</p>
            )}
            {queueView === "current" && applications.map((item) => (
              <button
                className={`application-card ${selectedId === item.application_id ? "selected" : ""}`}
                key={item.application_id}
                onClick={() => {
                  setNotice("");
                  setSelectedArchive(null);
                  setSelectedId(item.application_id);
                }}
                type="button"
              >
                <span className="card-topline">
                  <span className="application-id">{item.application_id}</span>
                  {item.needs_review && <span className="mini-flag">Review</span>}
                </span>
                <strong>{item.applicant_name || "Unnamed applicant"}</strong>
                <span className="card-subline">
                  {item.requested_areas.join(" · ")}
                  {item.current_decision && (
                    <> · {DECISION_LABELS[item.current_decision.decision]}</>
                  )}
                </span>
              </button>
            ))}
            {queueView !== "current" && archiveRows.length === 0 && (
              <p className="empty-state">
                {queueView === "rejected"
                  ? "No rejected submissions."
                  : "No superseded submissions."}
              </p>
            )}
            {queueView === "superseded" && submissionStatus.superseded.map((item) => (
              <button
                className={`application-card ${selectedArchive?.application_id === item.application_id ? "selected" : ""}`}
                key={item.application_id}
                onClick={() => {
                  setSelectedId("");
                  setSelectedArchive(item);
                }}
                type="button"
              >
                <span className="card-topline">
                  <span className="application-id">{item.application_id}</span>
                  <span className="mini-flag archived">Superseded</span>
                </span>
                <strong>{item.applicant_name || "Unnamed applicant"}</strong>
                <span className="card-subline">Replaced by {item.replaced_by}</span>
              </button>
            ))}
            {queueView === "rejected" && submissionStatus.rejected.map((item) => (
              <button
                className={`application-card ${selectedArchive?.line_number === item.line_number ? "selected" : ""}`}
                key={`${item.line_number}-${item.application_id}`}
                onClick={() => {
                  setSelectedId("");
                  setSelectedArchive(item);
                }}
                type="button"
              >
                <span className="card-topline">
                  <span className="application-id">
                    {item.application_id || `Line ${item.line_number}`}
                  </span>
                  <span className="mini-flag rejected">Rejected</span>
                </span>
                <strong>{item.application_id || "Unidentified submission"}</strong>
                <span className="card-subline">{item.reason}</span>
              </button>
            ))}
          </div>
        </aside>

        <section className="detail-panel" aria-label="Application details">
          {queueView === "current" && loadingDetail && <p className="empty-state detail-empty">Loading review…</p>}
          {queueView === "current" && !loadingDetail && !detail && (
            <p className="empty-state detail-empty">Select an application to review.</p>
          )}
          {queueView !== "current" && !selectedArchive && (
            <p className="empty-state detail-empty">
              Select a {queueView} submission to see its status.
            </p>
          )}
          {queueView === "superseded" && selectedArchive && (
            <>
              <div className="detail-heading">
                <div>
                  <p className="eyebrow">SUPERSEDED SUBMISSION · {selectedArchive.application_id}</p>
                  <h2>{selectedArchive.applicant_name || "Unnamed applicant"}</h2>
                  <p className="detail-subtitle">Submitted {selectedArchive.submitted_at || "date unavailable"}</p>
                </div>
                <span className="status-pill archived-status">Superseded</span>
              </div>
              <section className="content-card">
                <h3>Submission status</h3>
                <p>
                  This submission was replaced by the applicant’s later submission{" "}
                  <strong>{selectedArchive.replaced_by}</strong>. Review the later
                  application in the Current queue.
                </p>
                <dl className="field-grid">
                  <Field label="Superseded application">{selectedArchive.application_id}</Field>
                  <Field label="Replaced by">{selectedArchive.replaced_by}</Field>
                  <Field label="Requested areas">{selectedArchive.requested_areas.join(", ")}</Field>
                </dl>
              </section>
            </>
          )}
          {queueView === "rejected" && selectedArchive && (
            <>
              <div className="detail-heading">
                <div>
                  <p className="eyebrow">REJECTED SUBMISSION · LINE {selectedArchive.line_number}</p>
                  <h2>{selectedArchive.application_id || "Unidentified submission"}</h2>
                  <p className="detail-subtitle">Not included in the review queue</p>
                </div>
                <span className="status-pill rejected-status">Rejected during validation</span>
              </div>
              <section className="content-card">
                <h3>Validation issue</h3>
                <p>{selectedArchive.reason}</p>
                <p className="muted">
                  This submission could not be processed as a valid application.
                  Correct the source record and rerun the pipeline if it should be
                  reviewed.
                </p>
                <dl className="field-grid">
                  <Field label="Input line">{selectedArchive.line_number}</Field>
                  <Field label="Application ID">{selectedArchive.application_id}</Field>
                </dl>
              </section>
            </>
          )}
          {queueView === "current" && !loadingDetail && detail && (
            <>
              <div className="detail-heading">
                <div>
                  <p className="eyebrow">{detail.application_id}</p>
                  <h2>{applicant.name || "Unnamed applicant"}</h2>
                  <p className="detail-subtitle">
                    Submitted {application.submitted_at || "date unavailable"}
                  </p>
                </div>
                <span className={`status-pill ${detail.draft.needs_review ? "attention" : ""}`}>
                  {detail.draft.needs_review ? "Staff review flagged" : "Review draft ready"}
                </span>
              </div>

              <section className="content-card">
                <h3>Application</h3>
                <dl className="field-grid">
                  <Field label="Email">{applicant.email}</Field>
                  <Field label="Phone">{applicant.phone}</Field>
                  <Field label="Date of birth">{applicant.date_of_birth}</Field>
                  <Field label="Stated age">{applicant.stated_age}</Field>
                  <Field label="Channel">{application.channel}</Field>
                  <Field label="Requested areas">
                    {(application.requested_areas || []).join(", ")}
                  </Field>
                  <Field label="Guardian">
                    {application.guardian?.name}
                    {application.guardian?.relationship
                      ? ` (${application.guardian.relationship})`
                      : ""}
                  </Field>
                </dl>
                <div className="text-block">
                  <h4>Experience</h4>
                  <p>{application.experience || "Not provided."}</p>
                </div>
                <div className="text-block">
                  <h4>Project idea</h4>
                  <p>{application.project_idea || "Not provided."}</p>
                </div>
                <div className="detail-columns">
                  <div>
                    <h4>Availability</h4>
                    <p className="muted">{application.availability?.timezone || "Timezone not provided"}</p>
                    <ul className="compact-list">
                      {(application.availability?.windows || []).map((window, index) => (
                        <li key={`${window.day}-${window.from}-${index}`}>
                          {window.day}, {window.from}–{window.to}
                        </li>
                      ))}
                    </ul>
                    {application.availability?.notes && (
                      <p className="muted">{application.availability.notes}</p>
                    )}
                  </div>
                  <div>
                    <h4>Completed inductions</h4>
                    {(application.inductions || []).length === 0
                      ? <p className="muted">None recorded.</p>
                      : (
                        <ul className="compact-list">
                          {application.inductions.map((item, index) => (
                            <li key={`${item.induction}-${index}`}>
                              {item.induction} · {item.completed_on}
                            </li>
                          ))}
                        </ul>
                      )}
                  </div>
                </div>
                <div className="detail-columns emergency">
                  <div>
                    <h4>Emergency contact</h4>
                    <p>{application.emergency_contact?.name || "Not provided"}</p>
                    <p className="muted">
                      {[application.emergency_contact?.relationship, application.emergency_contact?.phone]
                        .filter(Boolean).join(" · ")}
                    </p>
                  </div>
                </div>
              </section>

              <section className="content-card">
                <div className="section-title-row">
                  <h3>Rule checks</h3>
                  <span className="muted">Calculated by the pipeline</span>
                </div>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr><th>Area</th><th>Check</th><th>Result</th><th>Detail</th></tr>
                    </thead>
                    <tbody>
                      {detail.rule_checks.map((check, index) => (
                        <tr key={`${check.area_id}-${check.check}-${index}`}>
                          <td>{check.area_id}</td>
                          <td>{check.check.replaceAll("_", " ")}</td>
                          <td><span className={`result ${check.result}`}>{check.result}</span></td>
                          <td>{check.detail}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <section className="content-card draft-card">
                <div className="draft-label">
                  <span className="draft-icon" aria-hidden="true">✦</span>
                  <div>
                    <h3>AI draft — not a decision</h3>
                    <p>
                      Drafted by {detail.draft.drafted_by || "unknown"}
                      {detail.draft.model ? ` · ${detail.draft.model}` : ""}
                    </p>
                  </div>
                </div>
                <p className="draft-summary">{detail.draft.summary}</p>
                <div className="tags">
                  {(detail.draft.tags || []).map((tag) => (
                    <span className="tag" key={tag}>{tag}</span>
                  ))}
                </div>
                {detail.draft.suggested_areas?.length > 0 && (
                  <div className="draft-list">
                    <h4>Requested areas to consider</h4>
                    <ul>
                      {detail.draft.suggested_areas.map((item, index) => (
                        <li key={`${item.area_id}-${index}`}>
                          <strong>{item.area_id}</strong>: {item.reason}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {detail.draft.evidence?.length > 0 && (
                  <div className="draft-list">
                    <h4>Quoted evidence</h4>
                    <ul>
                      {detail.draft.evidence.map((item, index) => (
                        <li key={`${item.field}-${index}`}>
                          <span className="muted">{item.field}:</span> “{item.quote}”
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
                {detail.draft.questions_for_staff?.length > 0 && (
                  <div className="draft-list">
                    <h4>Questions for staff</h4>
                    <ul>
                      {detail.draft.questions_for_staff.map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {detail.draft.review_reasons?.length > 0 && (
                  <div className="review-reasons">
                    <h4>Review reasons</h4>
                    <ul>
                      {detail.draft.review_reasons.map((item, index) => (
                        <li key={index}>{item}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>

              <section className="content-card decision-card">
                <div className="section-title-row">
                  <div>
                    <p className="eyebrow">STAFF ONLY</p>
                    <h3>Your decision</h3>
                  </div>
                  {detail.current_decision && (
                    <span className="status-pill decided">
                      Current: {DECISION_LABELS[detail.current_decision.decision]}
                    </span>
                  )}
                </div>
                <form onSubmit={submitDecision}>
                  <label>
                    Decision
                    <select
                      value={decision}
                      onChange={(event) => setDecision(event.target.value)}
                    >
                      {Object.entries(DECISION_LABELS).map(([value, label]) => (
                        <option key={value} value={value}>{label}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {decision === "decline" ? "Reason for declining (required)" : "Reason or note (optional)"}
                    <textarea
                      value={reason}
                      maxLength={2000}
                      onChange={(event) => setReason(event.target.value)}
                      rows={3}
                      required={decision === "decline"}
                    />
                  </label>
                  <button
                    className="primary-button"
                    disabled={savingDecision || (decision === "decline" && !reason.trim())}
                    type="submit"
                  >
                    {savingDecision ? "Saving…" : "Save staff decision"}
                  </button>
                </form>
                <div className="history">
                  <h4>Decision history</h4>
                  {detail.decision_history.length === 0
                    ? <p className="muted">No staff decisions recorded yet.</p>
                    : (
                      <ol>
                        {detail.decision_history.map((item, index) => (
                          <li key={`${item.changed_at}-${index}`}>
                            <div>
                              <strong>{DECISION_LABELS[item.decision]}</strong>
                              <time>{new Date(item.changed_at).toLocaleString()}</time>
                            </div>
                            {item.reason && <p>{item.reason}</p>}
                          </li>
                        ))}
                      </ol>
                    )}
                </div>
              </section>
            </>
          )}
        </section>
      </section>
      <footer>Brasswork Makerspace · Reviewer decisions are recorded separately from AI drafts.</footer>
    </main>
  );
}

export default App;
