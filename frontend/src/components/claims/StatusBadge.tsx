import { Badge, type BadgeTone } from "../ui/Badge";
import type { StoredClaim } from "../../lib/storage";

export function claimOutcome(claim: StoredClaim): {
  label: string;
  tone: BadgeTone;
} {
  if (claim.decision) {
    return { label: "Assessed", tone: "info" };
  }
  if (claim.assessmentError) {
    return { label: "Assessment unavailable", tone: "escalate" };
  }
  return { label: "Submitted", tone: "neutral" };
}

export function StatusBadge({ claim }: { claim: StoredClaim }) {
  const outcome = claimOutcome(claim);
  return <Badge tone={outcome.tone}>{outcome.label}</Badge>;
}
