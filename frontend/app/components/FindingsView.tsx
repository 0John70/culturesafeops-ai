"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";

import FindingDetails from "@/app/components/FindingDetails";
import {
  getDocument,
  getFindings,
  type DocumentDetails,
  type Finding,
} from "@/lib/api";

export default function FindingsView() {
  const { id } = useParams<{ id: string }>();
  const [document, setDocument] = useState<DocumentDetails | null>(null);
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([getDocument(id), getFindings(id)])
      .then(([details, result]) => {
        setDocument(details);
        setFindings(result.findings);
      })
      .catch((problem: Error) => setError(problem.message));
  }, [id]);

  if (error) {
    return <p role="alert" className="error">{error}</p>;
  }
  if (!document || !findings) {
    return <p role="status">Loading findings…</p>;
  }

  const pendingCount = findings.filter((f) => f.status === "pending").length;

  return (
    <>
      <p>
        Document: <strong>{document.filename}</strong> ({document.page_count}{" "}
        {document.page_count === 1 ? "page" : "pages"})
      </p>
      {document.pages_without_text.length > 0 && (
        <p className="warning">
          <strong>Not checked:</strong> no text could be read on{" "}
          {document.pages_without_text.length === 1 ? "page" : "pages"}{" "}
          {document.pages_without_text.join(", ")}.
        </p>
      )}
      <p>
        <Link href={`/audit?document=${id}`}>Audit log for this document</Link>
      </p>
      <p>
        These are suggestions, not advice. A person decides every one, and the
        document itself is never changed.
      </p>
      {findings.length === 0 ? (
        <p>There are no findings to review for this document.</p>
      ) : (
        <>
          <p>
            <Link href={`/documents/${id}/review`}>
              Review findings ({pendingCount} waiting)
            </Link>
          </p>
          <ol className="finding-list">
            {findings.map((finding, index) => (
              <li key={finding.id} className="card">
                <h2>Finding {index + 1}</h2>
                <FindingDetails finding={finding} />
              </li>
            ))}
          </ol>
        </>
      )}
    </>
  );
}
