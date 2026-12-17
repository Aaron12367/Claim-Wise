interface VerdictCounts {
  approve: number;
  reject: number;
  escalate: number;
  insufficient?: number;
  awaiting: number;
}

const SEGMENTS = [
  { key: "approve", label: "Approved", tone: "approve" },
  { key: "reject", label: "Rejected", tone: "reject" },
  { key: "escalate", label: "Escalated", tone: "escalate" },
  { key: "insufficient", label: "Insufficient info", tone: "insufficient" },
  { key: "awaiting", label: "Awaiting", tone: "neutral" },
] as const;

const RADIUS = 54;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
const GAP = 5;

export function VerdictDonut({ counts }: { counts: VerdictCounts }) {
  const total =
    counts.approve +
    counts.reject +
    counts.escalate +
    (counts.insufficient ?? 0) +
    counts.awaiting;
  let offset = 0;

  return (
    <div className="donut">
      <div className="donut__chart">
        <svg
          viewBox="0 0 140 140"
          role="img"
          aria-label={`Verdict distribution across ${total} claim${total === 1 ? "" : "s"}`}
        >
          <circle
            cx="70"
            cy="70"
            r={RADIUS}
            fill="none"
            stroke="var(--line-soft)"
            strokeWidth="14"
          />
          {total > 0
            ? SEGMENTS.map((segment) => {
                const count = counts[segment.key] ?? 0;
                if (count === 0) {
                  return null;
                }
                const length = Math.max((count / total) * CIRCUMFERENCE - GAP, 1);
                const dashOffset = -offset;
                offset += (count / total) * CIRCUMFERENCE;
                return (
                  <circle
                    key={segment.key}
                    className={`donut__segment donut__segment--${segment.tone}`}
                    cx="70"
                    cy="70"
                    r={RADIUS}
                    fill="none"
                    strokeWidth="14"
                    strokeLinecap="round"
                    strokeDasharray={`${length} ${CIRCUMFERENCE - length}`}
                    strokeDashoffset={dashOffset}
                    transform="rotate(-90 70 70)"
                  />
                );
              })
            : null}
        </svg>
        <div className="donut__center">
          <span className="donut__total">{total}</span>
          <span className="donut__caption">claims</span>
        </div>
      </div>

      <ul className="donut__legend">
        {SEGMENTS.map((segment) => {
          const count = counts[segment.key] ?? 0;
          const percent = total > 0 ? Math.round((count / total) * 100) : 0;
          return (
            <li key={segment.key}>
              <span
                className={`donut__dot donut__dot--${segment.tone}`}
                aria-hidden="true"
              />
              <span className="donut__legend-label">{segment.label}</span>
              <span className="donut__legend-value">
                {count}
                <span className="donut__legend-percent">{percent}%</span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
