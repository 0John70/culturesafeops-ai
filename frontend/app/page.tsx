import { Suspense } from "react";

import UploadForm from "@/app/components/UploadForm";

const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

// Next.js streams this in after the page loads, so it checks on every request.
async function BackendStatus() {
  let reachable = false;
  try {
    const response = await fetch(`${backendUrl}/api/health`);
    reachable = response.ok;
  } catch {
    // Backend is down: show that on the page instead of crashing it.
  }

  return <strong>{reachable ? "connected" : "not reachable"}</strong>;
}

export default function Home() {
  return (
    <main id="main">
      <h1>CultureSafeOps AI</h1>
      <p>
        Screen a patient-facing form or policy document against placeholder
        accessibility and plain-language criteria. A person decides every
        suggestion.
      </p>
      <UploadForm />
      <p className="hint">
        Backend status:{" "}
        <Suspense fallback={<strong>checking…</strong>}>
          <BackendStatus />
        </Suspense>
      </p>
    </main>
  );
}
