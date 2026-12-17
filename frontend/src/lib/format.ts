/** Display helpers shared by the pages. */

import type { Verdict } from "./types";

export function formatDateTime(value: string | null | undefined): string {
  if (!value) {
    return "—";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function formatAmount(value: number | string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return String(value);
  }
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(number);
}

const TECHNICAL_REASONING =
  /naive bayes|decision_tree|xgboost|risk_score|fraud_score|classification=|confidence=|retrieval_status|compliance_status|routing stage|model outputs|configured (?:rejection|approval) policy|confident-approval labels|first-pass/i;

/**
 * Strip legacy algorithmic/debug sentences from stored decision reasoning so
 * policyholders only see the human conclusion. Model scores remain available
 * on the separate AI Analysis view for reviewers.
 */
export function userFacingReasoning(
  reasoning: string,
  verdict?: Verdict | null,
): string {
  const withoutPrefix = reasoning
    .trim()
    .replace(/^(APPROVE|REJECT|ESCALATE_FOR_APPEAL|INSUFFICIENT_INFO)\s*:\s*/i, "");
  const kept = withoutPrefix
    .split(/(?<=[.!?])\s+/)
    .filter((sentence) => sentence.trim() && !TECHNICAL_REASONING.test(sentence))
    .join(" ")
    .trim();

  if (kept) {
    return kept;
  }
  switch (verdict) {
    case "ESCALATE_FOR_APPEAL":
      return "The claim is escalated for human review. See the citations and next steps below.";
    case "APPROVE":
      return "The claim was approved. See the citations and next steps below.";
    case "REJECT":
      return "The claim was rejected. See the citations and next steps below.";
    case "INSUFFICIENT_INFO":
      return "More information is needed before a conclusion can be supported.";
    default:
      return "The assessment completed. See the citations and next steps below.";
  }
}

/**
 * Split cleaned reasoning into short structured points for list displays.
 * Drops technical sentences, source-list fragments, and bare fragments left
 * over from legacy templates; citations are shown separately by callers.
 */
export function reasoningPoints(
  reasoning: string,
  verdict?: Verdict | null,
): string[] {
  const withoutPrefix = reasoning
    .trim()
    .replace(/^(APPROVE|REJECT|ESCALATE_FOR_APPEAL|INSUFFICIENT_INFO)\s*:\s*/i, "")
    .replace(/\bp\.\s*/gi, "page ");

  const points = withoutPrefix
    .split(/(?<=[.!?])\s+(?=[A-Z0-9"“(])/)
    .map((sentence) => sentence.trim().replace(/\.+$/, ""))
    .filter((sentence) => {
      if (sentence.length < 25) return false;
      if (TECHNICAL_REASONING.test(sentence)) return false;
      if (/^source\s*:/i.test(sentence)) return false;
      if (/sources\s*:/i.test(sentence)) return false;
      if (/^\d+\s*,/.test(sentence)) return false;
      if ((sentence.match(/Master Circular on Health Insurance Business/g) ?? []).length > 1) {
        return false;
      }
      return true;
    })
    .slice(0, 4);

  return points.length > 0 ? points : [userFacingReasoning(reasoning, verdict)];
}

export function formatScore(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return "Not calculated";
  }
  return Number(value).toFixed(4);
}

export function verdictLabel(verdict: Verdict | null | undefined): string {
  switch (verdict) {
    case "APPROVE":
      return "Approved";
    case "REJECT":
      return "Rejected";
    case "ESCALATE_FOR_APPEAL":
      return "Escalate for appeal";
    case "INSUFFICIENT_INFO":
      return "Insufficient information";
    default:
      return "Not assessed";
  }
}

export function verdictTone(
  verdict: Verdict | null | undefined,
): "approve" | "reject" | "escalate" | "insufficient" | "neutral" {
  switch (verdict) {
    case "APPROVE":
      return "approve";
    case "REJECT":
      return "reject";
    case "ESCALATE_FOR_APPEAL":
      return "escalate";
    case "INSUFFICIENT_INFO":
      return "insufficient";
    default:
      return "neutral";
  }
}
