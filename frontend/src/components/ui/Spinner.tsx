interface SpinnerProps {
  size?: "small" | "medium" | "large";
  label?: string;
}

export function Spinner({ size = "medium", label = "Loading" }: SpinnerProps) {
  return (
    <span className={`spinner spinner--${size}`} role="status" aria-label={label}>
      <span className="sr-only">{label}</span>
    </span>
  );
}

export function LoadingBlock({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="loading-block" role="status">
      <Spinner size="large" label={label} />
      <p>{label}</p>
    </div>
  );
}
