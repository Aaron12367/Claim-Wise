import type { ReactNode } from "react";

export type BadgeTone = "approve" | "reject" | "escalate" | "neutral" | "info";

export function Badge({ tone = "neutral", children }: { tone?: BadgeTone; children: ReactNode }) {
  return <span className={`badge badge--${tone}`}>{children}</span>;
}
