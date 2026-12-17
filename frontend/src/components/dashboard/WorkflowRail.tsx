import type { ReactNode } from "react";

import {
  BotIcon,
  BookIcon,
  ClauseIcon,
  GavelIcon,
  ScaleIcon,
} from "../layout/icons";

const STEPS: { label: string; caption: string; icon: ReactNode }[] = [
  {
    label: "Intake",
    caption: "Validate claim details and supporting documents",
    icon: <ClauseIcon />,
  },
  {
    label: "ML assessment",
    caption: "Naive Bayes and structured risk signals",
    icon: <BotIcon />,
  },
  {
    label: "Compliance",
    caption: "IRDAI regulatory clause retrieval",
    icon: <BookIcon />,
  },
  {
    label: "Decision",
    caption: "Approval, rejection, or escalation",
    icon: <GavelIcon />,
  },
  {
    label: "Human review",
    caption: "Confirm or override with audit notes",
    icon: <ScaleIcon />,
  },
];

export function WorkflowRail({ compact = false }: { compact?: boolean }) {
  return (
    <ol className={`workflow-rail ${compact ? "workflow-rail--compact" : ""}`}>
      {STEPS.map((step, index) => (
        <li key={step.label} className="workflow-rail__step">
          <span className="workflow-rail__marker" aria-hidden="true">
            <span className="workflow-rail__number">
              {String(index + 1).padStart(2, "0")}
            </span>
            <span className="workflow-rail__icon">{step.icon}</span>
          </span>
          <span className="workflow-rail__body">
            <span className="workflow-rail__label">{step.label}</span>
            <span className="workflow-rail__caption">{step.caption}</span>
          </span>
        </li>
      ))}
    </ol>
  );
}
