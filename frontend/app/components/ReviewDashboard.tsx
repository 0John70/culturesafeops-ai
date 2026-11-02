"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import FindingDetails from "@/app/components/FindingDetails";
import { getFindings, submitDecision, type Decision, type Finding } from "@/lib/api";

function DecisionControls({
  finding,
  position,
  decide,
}: {
  finding: Finding;
  position: number;
  decide: (decision: Omit<Decision, "reviewer">) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [wording, setWording] = useState(finding.proposed_change ?? "");
  const [busy, setBusy] = useState(false);
  const wordingId = `wording-${finding.id}`;

  async function run(decision: Omit<Decision, "reviewer">) {
    setBusy(true);
    await decide(decision);
    setBusy(false);
  }

  if (editing) {
    return (
      <div className="field">
        <label htmlFor={wordingId}>New wording for finding {position}</label>
        <textarea
          id={wordingId}
          rows={3}
          autoFocus
          value={wording}
          onChange={(event) => setWording(event.target.value)}
        />
        <div className="buttons">
          <button
            type="button"
            disabled={busy}
            onClick={() => run({ action: "edit", proposed_change: wording })}
          >
            Save edit<span className="visually-hidden"> to finding {position}</span>
          </button>
          <button
            type="button"
            className="secondary"
            disabled={busy}
            onClick={() => setEditing(false)}
          >
            Cancel<span className="visually-hidden"> edit to finding {position}</span>
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="buttons">
      <button type="button" disabled={busy} onClick={() => run({ action: "approve" })}>
        Approve<span className="visually-hidden"> finding {position}</span>
      </button>
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={() => setEditing(true)}
      >
        Edit<span className="visually-hidden"> finding {position}</span>
      </button>
      <button
        type="button"
        className="secondary"
        disabled={busy}
        onClick={() => run({ action: "reject" })}
      >
        Reject<span className="visually-hidden"> finding {position}</span>
      </button>
    </div>
  );
}

export default function ReviewDashboard() {
  const { id } = useParams<{ id: string }>();
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const [reviewer, setReviewer] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  // The decided finding's buttons disappear, so focus moves here instead of being lost.
  const messageRef = useRef<HTMLParagraphElement>(null);
  const reviewerRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    getFindings(id)
      .then((result) => setFindings(result.findings))
      .catch((problem: Error) => setError(problem.message));
  }, [id]);

  async function decide(finding: Finding, position: number, decision: Omit<Decision, "reviewer">) {
    setMessage("");
    if (!reviewer.trim()) {
      setError("Enter the reviewer's name before making a decision.");
      reviewerRef.current?.focus();
      return;
    }
    if (decision.action === "edit" && !decision.proposed_change?.trim()) {
      setError(`Enter the new wording for finding ${position}.`);
      return;
    }
    try {
      const updated = await submitDecision(finding.id, {
        ...decision,
        reviewer: reviewer.trim(),
      });
      setFindings((current) =>
        current?.map((item) => (item.id === updated.id ? updated : item)) ?? null,
      );
      setError("");
      setMessage(`Finding ${position}: decision saved.`);
      messageRef.current?.focus();
    } catch (problem) {
      setError((problem as Error).message);
    }
  }

  if (!findings) {
    return error ? (
      <p role="alert" className="error">{error}</p>
    ) : (
      <p role="status">Loading findings…</p>
    );
  }

  const pending = findings.filter((f) => f.status === "pending");
  const decided = findings.filter((f) => f.status !== "pending");
  const positionOf = (finding: Finding) => findings.indexOf(finding) + 1;

  return (
    <>
      <p>
        <Link href={`/documents/${id}`}>Back to all findings</Link>
      </p>
      <div className="field">
        <label htmlFor="reviewer-name">Reviewer name (use a fictional name)</label>
        <input
          id="reviewer-name"
          ref={reviewerRef}
          type="text"
          autoComplete="off"
          value={reviewer}
          onChange={(event) => setReviewer(event.target.value)}
        />
      </div>
      <p ref={messageRef} tabIndex={-1} role="status" className="status">
        {message}
      </p>
      <div role="alert">{error && <p className="error">{error}</p>}</div>

      <h2>Waiting for a decision ({pending.length})</h2>
      {pending.length === 0 ? (
        <p>All findings have been decided.</p>
      ) : (
        <ol className="finding-list">
          {pending.map((finding) => (
            <li key={finding.id} className="card">
              <h3>Finding {positionOf(finding)}</h3>
              <FindingDetails finding={finding} />
              <DecisionControls
                finding={finding}
                position={positionOf(finding)}
                decide={(decision) => decide(finding, positionOf(finding), decision)}
              />
            </li>
          ))}
        </ol>
      )}

      <h2>Decided ({decided.length})</h2>
      {decided.length === 0 ? (
        <p>No decisions yet.</p>
      ) : (
        <ol className="finding-list">
          {decided.map((finding) => (
            <li key={finding.id} className="card">
              <h3>Finding {positionOf(finding)}</h3>
              <FindingDetails finding={finding} />
            </li>
          ))}
        </ol>
      )}
    </>
  );
}
