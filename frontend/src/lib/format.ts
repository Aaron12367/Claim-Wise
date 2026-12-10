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
    default:
      return "Not assessed";
  }
}

export function verdictTone(
  verdict: Verdict | null | undefined,
): "approve" | "reject" | "escalate" | "neutral" {
  switch (verdict) {
    case "APPROVE":
      return "approve";
    case "REJECT":
      return "reject";
    case "ESCALATE_FOR_APPEAL":
      return "escalate";
    default:
      return "neutral";
  }
}
