"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { getProgress, runReview, uploadDocument, type ReviewProgress } from "@/lib/api";

// How often to ask the backend how far the review has got.
const POLL_MILLISECONDS = 2000;
// Same limit as MAX_UPLOAD_BYTES in backend/app/main.py.
const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;

export default function UploadForm() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState("");
  const [checked, setChecked] = useState<ReviewProgress | null>(null);
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Choose a PDF file first.");
      return;
    }
    // The backend refuses these too; checking here saves uploading a large file first.
    if (file.size > MAX_UPLOAD_BYTES) {
      setError("This file is larger than the 10 MB limit.");
      return;
    }
    setError("");
    try {
      setProgress("Uploading the document…");
      const document = await uploadDocument(file);
      setProgress("Checking the document");
      setChecked({ chunk_count: document.chunk_count, chunks_checked: 0 });
      // The review is one long request, so a timer asks separately how far it has got.
      const timer = setInterval(() => {
        getProgress(document.document_id)
          .then(setChecked)
          .catch(() => {}); // a missed update is fine; the next one will catch up
      }, POLL_MILLISECONDS);
      try {
        await runReview(document.document_id);
      } finally {
        clearInterval(timer);
      }
      router.push(`/documents/${document.document_id}`);
    } catch (problem) {
      setProgress("");
      setChecked(null);
      setError((problem as Error).message);
    }
  }

  const busy = progress !== "";

  return (
    <form onSubmit={handleSubmit} noValidate>
      <div className="field">
        <label htmlFor="document-file">PDF document</label>
        <p id="document-file-hint" className="hint">
          Selectable-text PDF, up to 10 MB. Scanned documents are not supported.
          Use synthetic or public documents only, never real patient information.
        </p>
        <input
          id="document-file"
          type="file"
          accept="application/pdf,.pdf"
          aria-describedby="document-file-hint"
          aria-invalid={error !== ""}
          disabled={busy}
          onChange={(event) => setFile(event.target.files?.[0] ?? null)}
        />
      </div>
      <button type="submit" disabled={busy}>
        Upload and check
      </button>
      {checked && (
        <div className="progress">
          <label htmlFor="review-progress">
            Parts of the document checked: {checked.chunks_checked} of {checked.chunk_count}
          </label>
          <progress id="review-progress" max={checked.chunk_count} value={checked.chunks_checked} />
          <p className="hint">
            Each part can take up to a minute with a local model. You can leave this page
            open; the check carries on if the page is closed.
          </p>
        </div>
      )}
      {/* Always in the page, so screen readers announce changes. Only the stage is
          announced, not every count, so screen reader users are not interrupted every
          few seconds. */}
      <p role="status" className="status">
        {progress}
      </p>
      <div role="alert">{error && <p className="error">{error}</p>}</div>
    </form>
  );
}
