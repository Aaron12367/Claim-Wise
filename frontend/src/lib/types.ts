/**
 * API types mirroring CONTRACTS.md and the implemented FastAPI schemas.
 * These are read-only views of backend responses; the frontend never
 * computes or fabricates scores or verdicts.
 */

export type Verdict = "APPROVE" | "REJECT" | "ESCALATE_FOR_APPEAL";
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

/** Structured features accepted by the assessment endpoint. */
export interface AssessmentFeatures {
  network_status: string;
  claim_history: number;
  policy_tenure: number;
  claim_text: string | null;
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
  reward_signal: null;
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
  networkStatus: string;
  claimHistory: string;
  policyTenure: string;
  claimText: string;
}

export const EMPTY_CLAIM_FORM: ClaimFormValues = {
  claimAmount: "",
  diagnosisCode: "",
  policyId: "",
  networkStatus: "",
  claimHistory: "",
  policyTenure: "",
  claimText: "",
};

export const VERDICT_LABELS: Record<Verdict, string> = {
  APPROVE: "Approved",
  REJECT: "Rejected",
  ESCALATE_FOR_APPEAL: "Escalate for appeal",
};

export const VERDICT_OPTIONS: { value: Verdict; label: string }[] = [
  { value: "APPROVE", label: "APPROVE — claim approved" },
  { value: "REJECT", label: "REJECT — claim rejected" },
  {
    value: "ESCALATE_FOR_APPEAL",
    label: "ESCALATE_FOR_APPEAL — further review",
  },
];
