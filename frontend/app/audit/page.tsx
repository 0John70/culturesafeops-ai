import type { Metadata } from "next";
import { Suspense } from "react";

import AuditLog from "@/app/components/AuditLog";

export const metadata: Metadata = { title: "Audit log | CultureSafeOps AI" };

export default function AuditPage() {
  return (
    <main id="main">
      <h1>Audit log</h1>
      <Suspense fallback={<p>Loading the audit log…</p>}>
        <AuditLog />
      </Suspense>
    </main>
  );
}
