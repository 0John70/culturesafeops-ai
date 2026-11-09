import type { Metadata } from "next";
import { Suspense } from "react";

import FindingsView from "@/app/components/FindingsView";

export const metadata: Metadata = { title: "Findings | CultureSafeOps AI" };

export default function FindingsPage() {
  return (
    <main id="main">
      <h1>Findings</h1>
      <Suspense fallback={<p>Loading findings…</p>}>
        <FindingsView />
      </Suspense>
    </main>
  );
}
