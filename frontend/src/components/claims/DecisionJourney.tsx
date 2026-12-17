import type { ReactNode } from "react";

import type { StoredClaim } from "../../lib/storage";
import { formatScore, verdictLabel } from "../../lib/format";
import {
  BookIcon,
  BotIcon,
  CheckCircleIcon,
  ClockIcon,
  FileIcon,
  ScaleIcon,
} from "../layout/icons";

type JourneyTone = "complete" | "skipped" | "error" | "pending";

interface JourneyStep {
  label: string;
  detail: string;
  tone: JourneyTone;
  icon: ReactNode;
}

export function DecisionJourney({ claim }: { claim: StoredClaim }) {
  const decision = claim.decision;
  const assessment = decision?.assessment;
  const compliance = assessment?.compliance ?? null;
  const chunks = compliance?.retrieved_chunks?.length ?? 0;

  const steps: JourneyStep[] = [
    {
      label: "Intake",
      detail: `${claim.claim.processing_status} · ${claim.claim.supporting_documents.length} document${
        claim.claim.supporting_documents.length === 1 ? "" : "s"
      }`,
      tone: "complete",
      icon: <FileIcon />,
    },
    {
      label: "ML assessment",
      detail: decision
        ? `${assessment?.initial_classification ?? "classification unavailable"} · risk ${formatScore(
            assessment?.risk_score,
          )} · fraud ${formatScore(assessment?.fraud_score)}`
        : claim.assessmentError
          ? "Assessment did not complete"
          : "Pending assessment",
      tone: decision ? "complete" : claim.assessmentError ? "error" : "pending",
      icon: <BotIcon />,
    },
    {
      label: "IRDAI compliance",
      detail: compliance
        ? `${compliance.retrieval_status} · ${chunks} passage${chunks === 1 ? "" : "s"} retrieved`
        : decision
          ? "Skipped by routing policy"
          : "Not run",
      tone: compliance ? "complete" : decision ? "skipped" : "pending",
      icon: <BookIcon />,
    },
    {
      label: "Decision",
      detail: decision ? verdictLabel(decision.verdict) : "No verdict returned",
      tone: decision ? "complete" : claim.assessmentError ? "error" : "pending",
      icon: decision ? <CheckCircleIcon /> : <ScaleIcon />,
    },
  ];

  return (
    <ol className="journey" aria-label="Decision journey">
      {steps.map((step) => (
        <li key={step.label} className={`journey__step journey__step--${step.tone}`}>
          <span className="journey__marker" aria-hidden="true">
            {step.tone === "pending" ? <ClockIcon /> : step.icon}
          </span>
          <div className="journey__body">
            <p className="journey__label">{step.label}</p>
            <p className="journey__detail">{step.detail}</p>
          </div>
          <span className={`journey__state journey__state--${step.tone}`}>
            {step.tone === "complete"
              ? "Complete"
              : step.tone === "skipped"
                ? "Skipped"
                : step.tone === "error"
                  ? "Unavailable"
                  : "Pending"}
          </span>
        </li>
      ))}
    </ol>
  );
}
