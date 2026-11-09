import type { Finding } from "@/lib/api";

const STATUS_LABELS: Record<Finding["status"], string> = {
  pending: "Waiting for review",
  approved: "Approved",
  edited: "Edited and approved",
  rejected: "Rejected",
};

// Status is written out in words, so it never depends on colour alone.
export default function FindingDetails({ finding }: { finding: Finding }) {
  return (
    <dl className="finding-details">
      <dt>Status</dt>
      <dd>
        {STATUS_LABELS[finding.status]}
        {finding.reviewer ? ` by ${finding.reviewer}` : ""}
      </dd>
      <dt>Passage in the document</dt>
      <dd>
        <blockquote>{finding.quoted_passage}</blockquote>
      </dd>
      <dt>{finding.status === "pending" ? "Suggested change" : "Change"}</dt>
      <dd>{finding.proposed_change}</dd>
      <dt>Criterion</dt>
      <dd>
        {finding.criterion_id} (placeholder)
        {finding.criterion_source ? `: ${finding.criterion_source}` : ""}
      </dd>
      <dt>Critic agent&apos;s verdict</dt>
      <dd>{finding.critic_verdict}</dd>
    </dl>
  );
}
