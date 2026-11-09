import type { Metadata } from "next";
import Link from "next/link";

import "./globals.css";

export const metadata: Metadata = {
  title: "CultureSafeOps AI",
  description:
    "Student project: accessibility and cultural-safety document screening with a human reviewer.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body>
        <a href="#main" className="skip-link">
          Skip to main content
        </a>
        <header>
          {/* Required on every page, so it lives in the layout. */}
          <p className="disclaimer">
            This role is simulated; outputs are not community-approved.
          </p>
          <nav aria-label="Main">
            <ul>
              <li>
                <Link href="/">Upload a document</Link>
              </li>
              <li>
                <Link href="/audit">Audit log</Link>
              </li>
            </ul>
          </nav>
        </header>
        {children}
      </body>
    </html>
  );
}
