/**
 * API types mirroring CONTRACTS.md and the implemented FastAPI schemas.
 * These are read-only views of backend responses; the frontend never
 * computes or fabricates scores or verdicts.
 */

export type Verdict =
  | "APPROVE"
  | "REJECT"
  | "ESCALATE_FOR_APPEAL"
  | "INSUFFICIENT_INFO";

export type RejectionReason =
  | "NON_DISCLOSURE"
  | "MISSING_DOCUMENTS"
  | "NON_NETWORK"
  | "NO_POLICY_REFERENCE"
  | "OTHER";
export type ReviewerAction = "CONFIRM" | "OVERRIDE";

export interface ErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

export interface SuccessEnvelope<T> {
  status: "success";
  data: T;
  error: null;
}

export interface ErrorEnvelope {
  status: "error";
  data: null;
  error: ErrorDetail;
}

export interface SupportingDocument {
  filename: string;
  content_type: string;
  size_bytes: number;
}

/** Intake response (`POST /api/v1/claims`). */
export interface ClaimSubmission {
  claim_id: string;
  processing_status: "RECEIVED" | string;
  claim_amount: number;
  diagnosis_code: string;
  policy_id: string;
  supporting_documents: SupportingDocument[];
  submitted_at: string;
  verdict: Verdict | null;
  reasoning: string | null;
  assessment: ClaimAssessment | null;
}

/** Payload accepted by the assessment endpoint. Legacy model features are
 * optional for backward compatibility with previously stored browser claims;
 * new submissions use the health rejection-review fields. */
export interface AssessmentFeatures {
  network_status?: string | null;
  claim_history?: number | null;
  policy_tenure?: number | null;
  claim_text: string | null;
  rejection_reason?: RejectionReason | null;
  rejection_date?: string | null;
  continuous_coverage_months?: number | null;
  established_fraud?: boolean | null;
  policy_reference_in_denial?: boolean | null;
}

export interface RetrievedChunk {
  text: string;
  source: string;
  page_or_section: string | null;
  document_title: string;
  doc_id: string;
  page_number: number | null;
  section: string | null;
  score: number;
  chunk_id: string;
}

export type RetrievalStatus = "completed" | "no_relevant_information" | string;
export type ComplianceStatus =
  | "REQUIRES_REVIEW"
  | "INSUFFICIENT_EVIDENCE"
  | string;

export interface ComplianceResult {
  retrieval_status: RetrievalStatus;
  retrieved_chunks: RetrievedChunk[];
  compliance_assessment: {
    status: ComplianceStatus;
    reasoning: string;
  };
  routing_feedback?: {
    strategy: string;
    context: string;
  } | null;
}

export interface ClaimAssessment {
  initial_classification: string | null;
  risk_score: number | null;
  fraud_score: number | null;
  compliance: ComplianceResult | null;
}

/** Final decision response (`POST .../assessment`). */
export interface ClaimDecision {
  claim_id: string;
  verdict: Verdict;
  reasoning: string;
  assessment: ClaimAssessment;
}

export interface HumanReviewInput {
  reviewer_action: ReviewerAction;
  reviewer_verdict: Verdict;
  review_notes: string | null;
}

export interface HumanReview {
  claim_id: string;
  system_verdict: Verdict;
  reviewer_action: ReviewerAction;
  reviewer_verdict: Verdict;
  overturned: boolean;
  recorded_at: string;
  review_notes: string | null;
  reward_signal: number | null;
  system_reasoning: string | null;
  system_assessment: Record<string, unknown> | null;
}

export interface HealthData {
  service: string;
  version: string;
  environment: string;
  timestamp: string;
}

export interface ClaimFormValues {
  claimAmount: string;
  diagnosisCode: string;
  policyId: string;
  rejectionReason: RejectionReason | "";
  rejectionDate: string;
  continuousCoverageMonths: string;
  establishedFraud: "" | "true" | "false";
  policyReferenceInDenial: "" | "true" | "false";
  claimText: string;
}

export const EMPTY_CLAIM_FORM: ClaimFormValues = {
  claimAmount: "",
  diagnosisCode: "",
  policyId: "",
  rejectionReason: "",
  rejectionDate: "",
  continuousCoverageMonths: "",
  establishedFraud: "",
  policyReferenceInDenial: "",
  claimText: "",
};

export const VERDICT_LABELS: Record<Verdict, string> = {
  APPROVE: "Approved",
  REJECT: "Rejected",
  ESCALATE_FOR_APPEAL: "Escalate for appeal",
  INSUFFICIENT_INFO: "Insufficient information",
};

export const VERDICT_OPTIONS: { value: Verdict; label: string }[] = [
  { value: "APPROVE", label: "APPROVE — claim approved" },
  { value: "REJECT", label: "REJECT — claim rejected" },
  {
    value: "ESCALATE_FOR_APPEAL",
    label: "ESCALATE_FOR_APPEAL — further review",
  },
  {
    value: "INSUFFICIENT_INFO",
    label: "INSUFFICIENT_INFO — more information needed",
  },
];
