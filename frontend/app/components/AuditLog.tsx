"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { getAudit, type AuditEntry } from "@/lib/api";

const STATUS_LABELS: Record<AuditEntry["status"], string> = {
  blocked: "Blocked (never shown to the reviewer)",
  pending: "Proposed, waiting for review",
  approved: "Approved",
  edited: "Edited and approved",
  rejected: "Rejected",
};

const BLOCK_REASONS: Record<string, string> = {
  criterion_not_in_library: "The cited criterion is not in the library",
  quote_not_in_source: "The quote is not in the document",
  empty_quote: "There was no quote",
  invalid_reply: "The model's reply was not in the required format",
  refused: "The model declined to answer",
};

const COLUMNS: [string, (entry: AuditEntry) => string][] = [
  ["Time", (e) => new Date(e.timestamp).toLocaleString()],
  ["Finding", (e) => e.finding_id],
  ["Status", (e) => STATUS_LABELS[e.status]],
  ["Why blocked", (e) => (e.block_reason ? BLOCK_REASONS[e.block_reason] ?? e.block_reason : "")],
  ["Criterion (placeholder)", (e) => [e.criterion_id, e.criterion_source].filter(Boolean).join(": ")],
  ["Passage in the document", (e) => e.quoted_passage ?? ""],
  ["Change", (e) => e.proposed_change ?? ""],
  ["Critic agent's verdict", (e) => e.critic_verdict ?? ""],
  ["Reviewer", (e) => e.reviewer ?? ""],
];

function csvCell(value: string): string {
  // A leading = + - or @ makes spreadsheets run the cell as a formula, so add a '.
  const safe = /^[=+\-@]/.test(value) ? `'${value}` : value;
  return `"${safe.replace(/"/g, '""')}"`;
}

function downloadCsv(entries: AuditEntry[], documentId: string | null) {
  const lines = [
    csvCell("This role is simulated; outputs are not community-approved."),
    COLUMNS.map(([heading]) => csvCell(heading)).join(","),
    ...entries.map((entry) => COLUMNS.map(([, value]) => csvCell(value(entry))).join(",")),
  ];
  const blob = new Blob([lines.join("\r\n")], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = documentId ? `audit-log-${documentId}.csv` : "audit-log.csv";
  link.click();
  URL.revokeObjectURL(link.href);
}

export default function AuditLog() {
  const documentId = useSearchParams().get("document");
  const [entries, setEntries] = useState<AuditEntry[] | null>(null);
  const [error, setError] = useState("");

  // Remember which document the entries belong to, so switching between one document
  // and all documents never shows the old list under the new heading.
  const [loadedFor, setLoadedFor] = useState<string | null | undefined>(undefined);

  useEffect(() => {
    getAudit(documentId ?? undefined)
      .then((result) => {
        setEntries(result.entries);
        setLoadedFor(documentId);
      })
      .catch((problem: Error) => setError(problem.message));
  }, [documentId]);

  if (error) {
    return <p role="alert" className="error">{error}</p>;
  }
  if (!entries || loadedFor !== documentId) {
    return <p role="status">Loading the audit log…</p>;
  }

  const blocked = entries.filter((entry) => entry.status === "blocked").length;
  const caption = documentId ? "Audit log for one document" : "Audit log for all documents";

  return (
    <>
      <p>
        Every status each finding reached, oldest first. Blocked findings are listed
        for the record only; they are not advice.
      </p>
      {documentId && (
        <p>
          <Link href={`/documents/${documentId}`}>Back to this document&apos;s findings</Link>
          {" · "}
          <Link href="/audit">Show all documents</Link>
        </p>
      )}
      {entries.length === 0 ? (
        <p>Nothing has been recorded yet.</p>
      ) : (
        <>
          <p>
            {entries.length} {entries.length === 1 ? "entry" : "entries"}, of which {blocked} blocked.{" "}
            <button type="button" className="secondary" onClick={() => downloadCsv(entries, documentId)}>
              Download as CSV
            </button>
          </p>
          {/* Focusable, so keyboard users can scroll a table wider than the screen. */}
          <div className="table-scroll" tabIndex={0} role="region" aria-label={caption}>
            <table>
              <caption>{caption}</caption>
              <thead>
                <tr>
                  {COLUMNS.map(([heading]) => (
                    <th key={heading} scope="col">
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr
                    key={`${entry.finding_id}:${entry.status}`}
                    className={entry.status === "blocked" ? "blocked-row" : undefined}
                  >
                    {COLUMNS.map(([heading, value]) => (
                      <td key={heading}>{value(entry)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </>
  );
}
