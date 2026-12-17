import type { ReactNode } from "react";

type StatTone =
  | "neutral"
  | "approve"
  | "reject"
  | "escalate"
  | "insufficient"
  | "info";

interface StatCardProps {
  label: string;
  value: number | string;
  hint?: string;
  icon?: ReactNode;
  tone?: StatTone;
  compact?: boolean;
}

export function StatCard({
  label,
  value,
  hint,
  icon,
  tone = "neutral",
  compact = false,
}: StatCardProps) {
  return (
    <div
      className={[
        "card",
        "kpi",
        `kpi--${tone}`,
        compact ? "kpi--compact" : "",
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className="kpi__top">
        <p className="kpi__label">{label}</p>
        {icon ? (
          <span className={`kpi__icon kpi__icon--${tone}`} aria-hidden="true">
            {icon}
          </span>
        ) : null}
      </div>
      <p className="kpi__value">{value}</p>
      {hint ? <p className="kpi__help">{hint}</p> : null}
    </div>
  );
}
