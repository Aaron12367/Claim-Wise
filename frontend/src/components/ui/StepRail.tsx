interface Step {
  label: string;
  caption: string;
}

export function StepRail({ steps, active = 0 }: { steps: Step[]; active?: number }) {
  return (
    <ol className="step-rail" aria-label="Claim submission steps">
      {steps.map((step, index) => (
        <li
          key={step.label}
          className={[
            "step-rail__item",
            index === active ? "is-active" : "",
            index < active ? "is-complete" : "",
          ]
            .filter(Boolean)
            .join(" ")}
        >
          <span className="step-rail__marker" aria-hidden="true">
            {index + 1}
          </span>
          <span className="step-rail__body">
            <span className="step-rail__label">{step.label}</span>
            <span className="step-rail__caption">{step.caption}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
