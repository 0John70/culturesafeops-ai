"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { runReview, uploadDocument } from "@/lib/api";

export default function UploadForm() {
  const router = useRouter();
  const [file, setFile] = useState<File | null>(null);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!file) {
      setError("Choose a PDF file first.");
      return;
    }
    setError("");
    try {
      setProgress("Uploading the document…");
      const document = await uploadDocument(file);
      setProgress("Checking the document. This can take a while…");
      await runReview(document.document_id);
      router.push(`/documents/${document.document_id}`);
    } catch (problem) {
      setProgress("");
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
      {/* Always in the page, so screen readers announce changes. */}
      <p role="status" className="status">
        {progress}
      </p>
      <div role="alert">{error && <p className="error">{error}</p>}</div>
    </form>
  );
}
