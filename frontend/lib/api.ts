// Every call the browser makes to the backend. Blocked findings are never returned
// by these endpoints, so nothing here can show one as advice.
const backendUrl =
  process.env.NEXT_PUBLIC_BACKEND_URL ?? "http://localhost:8000";

export type DocumentDetails = {
  document_id: string;
  filename: string | null;
  page_count: number;
  pages_without_text: number[];
  chunk_count: number;
};

export type Finding = {
  id: string;
  criterion_id: string | null;
  quoted_passage: string | null;
  proposed_change: string | null;
  critic_verdict: string | null;
  status: "pending" | "approved" | "edited" | "rejected";
  reviewer: string | null;
  timestamp: string;
  criterion_source: string | null;
};

export type Decision = {
  action: "approve" | "edit" | "reject";
  reviewer: string;
  proposed_change?: string;
};

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${backendUrl}${path}`, options);
  } catch {
    throw new Error("The backend could not be reached. Check that it is running.");
  }
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    // FastAPI's own validation errors are a list, not a sentence.
    const detail = typeof body?.detail === "string" ? body.detail : null;
    throw new Error(detail ?? "Something went wrong. Please try again.");
  }
  return body as T;
}

export function uploadDocument(file: File): Promise<DocumentDetails> {
  const form = new FormData();
  form.append("file", file);
  return request("/api/documents", { method: "POST", body: form });
}

export function runReview(documentId: string): Promise<{ findings: Finding[] }> {
  return request(`/api/documents/${documentId}/review`, { method: "POST" });
}

export function getDocument(documentId: string): Promise<DocumentDetails> {
  return request(`/api/documents/${documentId}`);
}

export function getFindings(documentId: string): Promise<{ findings: Finding[] }> {
  return request(`/api/documents/${documentId}/findings`);
}

export function submitDecision(findingId: string, decision: Decision): Promise<Finding> {
  return request(`/api/findings/${findingId}/decision`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(decision),
  });
}

export type ReviewProgress = { chunk_count: number; chunks_checked: number };

export function getProgress(documentId: string): Promise<ReviewProgress> {
  return request(`/api/documents/${documentId}/progress`);
}

export type AuditEntry = {
  finding_id: string;
  document_id: string;
  criterion_id: string | null;
  criterion_source: string | null;
  quoted_passage: string | null;
  proposed_change: string | null;
  critic_verdict: string | null;
  status: "blocked" | "pending" | "approved" | "edited" | "rejected";
  reviewer: string | null;
  block_reason: string | null;
  timestamp: string;
};

export function getAudit(documentId?: string): Promise<{ entries: AuditEntry[] }> {
  const query = documentId ? `?document_id=${encodeURIComponent(documentId)}` : "";
  return request(`/api/audit${query}`);
}
