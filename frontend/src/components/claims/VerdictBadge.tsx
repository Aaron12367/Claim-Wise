import type { Verdict } from "../../lib/types";
import { verdictLabel, verdictTone } from "../../lib/format";
import { Badge } from "../ui/Badge";

export function VerdictBadge({
  verdict,
  size = "medium",
}: {
  verdict: Verdict | null | undefined;
  size?: "medium" | "large";
}) {
  return (
    <span className={size === "large" ? "verdict-badge verdict-badge--large" : ""}>
      <Badge tone={verdictTone(verdict)}>{verdictLabel(verdict)}</Badge>
    </span>
  );
}
