import type { Metadata } from "next";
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
        {/* Required on every page, so it lives in the layout. */}
        <p className="disclaimer">
          This role is simulated; outputs are not community-approved.
        </p>
        {children}
      </body>
    </html>
  );
}
