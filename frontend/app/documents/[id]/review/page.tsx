import type { Metadata } from "next";
import { Suspense } from "react";

import ReviewDashboard from "@/app/components/ReviewDashboard";

export const metadata: Metadata = { title: "Review | CultureSafeOps AI" };

export default function ReviewPage() {
  return (
    <main id="main">
      <h1>Review findings</h1>
      <Suspense fallback={<p>Loading findings…</p>}>
        <ReviewDashboard />
      </Suspense>
    </main>
  );
}
