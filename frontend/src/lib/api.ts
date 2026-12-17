/**
 * Typed fetch client for the existing FastAPI endpoints.
 *
 * The base URL comes from `VITE_API_BASE_URL` (backend origin, no /api/v1
 * suffix). Error envelopes follow CONTRACTS.md Section 3.3.
 */

import type {
  AssessmentFeatures,
  ClaimDecision,
  ClaimSubmission,
  HealthData,
  HumanReview,
  HumanReviewInput,
  SuccessEnvelope,
} from "./types";
import type { StoredClaim } from "./storage";

const RAW_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export const API_BASE_URL = RAW_BASE_URL.replace(/\/+$/, "");
export const API_PREFIX = "/api/v1";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: Record<string, unknown> | null;

  constructor(
    status: number,
    code: string,
    message: string,
    details: Record<string, unknown> | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Field-level messages from the backend validation envelope. */
  fieldErrors(): Record<string, string> {
    const result: Record<string, string> = {};
    if (!this.details) {
      return result;
    }
    for (const [key, value] of Object.entries(this.details)) {
      if (typeof value === "string") {
        result[key] = value;
      }
    }
    return result;
  }
}

export interface DescribedError {
  message: string;
  code: string | null;
  status: number | null;
  fieldErrors: Record<string, string>;
}

/** Convert any thrown value into display-friendly text and field errors. */
export function describeApiError(error: unknown): DescribedError {
  if (error instanceof ApiError) {
    let message = error.message;
    if (error.status === 503) {
      message = `${message} The assessment service is not available right now.`;
    } else if (error.status === 404) {
      message =
        "This claim is no longer on the server — it may have been submitted in an earlier session. Please submit it again.";
    } else if (error.status === 0) {
      message = error.message;
    }
    return {
      message,
      code: error.code,
      status: error.status,
      fieldErrors: error.fieldErrors(),
    };
  }
  if (error instanceof Error) {
    return {
      message: error.message,
      code: null,
      status: null,
      fieldErrors: {},
    };
  }
  return {
    message: "An unexpected error occurred.",
    code: null,
    status: null,
    fieldErrors: {},
  };
}

type RequestOptions = {
  method?: string;
  body?: BodyInit;
  headers?: Record<string, string>;
  signal?: AbortSignal;
};

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const url = `${API_BASE_URL}${path}`;

  let response: Response;
  try {
    response = await fetch(url, {
      credentials: "include",
      method: options.method ?? "GET",
      body: options.body,
      headers: options.headers,
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      "The service is temporarily unavailable. Please try again in a moment.",
    );
  }

  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const envelope = payload as
      | { error?: { code?: string; message?: string; details?: Record<string, unknown> } }
      | null;
    const error = envelope?.error;
    throw new ApiError(
      response.status,
      error?.code ?? `HTTP_${response.status}`,
      error?.message ?? `The service returned an error (HTTP ${response.status}).`,
      error?.details ?? null,
    );
  }

  const envelope = payload as Partial<SuccessEnvelope<T>> | null;
  if (!envelope || envelope.status !== "success" || !("data" in envelope)) {
    throw new ApiError(
      response.status,
      "INVALID_RESPONSE",
      "The service returned an unexpected response.",
    );
  }
  return envelope.data as T;
}

export async function submitClaim(input: {
  amount: string;
  diagnosisCode: string;
  policyId: string;
  documents: File[];
  signal?: AbortSignal;
}): Promise<ClaimSubmission> {
  const form = new FormData();
  form.append("claim_amount", input.amount);
  form.append("diagnosis_code", input.diagnosisCode.trim());
  form.append("policy_id", input.policyId.trim());
  for (const document of input.documents) {
    form.append("supporting_documents", document, document.name);
  }

  return request<ClaimSubmission>(`${API_PREFIX}/claims`, {
    method: "POST",
    body: form,
    signal: input.signal,
  });
}

export async function assessClaim(
  claimId: string,
  features: AssessmentFeatures,
  signal?: AbortSignal,
): Promise<ClaimDecision> {
  return request<ClaimDecision>(
    `${API_PREFIX}/claims/${encodeURIComponent(claimId)}/assessment`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        network_status: features.network_status?.trim()
          ? features.network_status.trim()
          : null,
        claim_history: features.claim_history ?? null,
        policy_tenure: features.policy_tenure ?? null,
        claim_text: features.claim_text?.trim() ? features.claim_text.trim() : null,
        rejection_reason: features.rejection_reason ?? null,
        rejection_date: features.rejection_date ?? null,
        continuous_coverage_months: features.continuous_coverage_months ?? null,
        established_fraud: features.established_fraud ?? null,
        policy_reference_in_denial: features.policy_reference_in_denial ?? null,
      }),
      signal,
    },
  );
}

export async function submitHumanReview(
  claimId: string,
  review: HumanReviewInput,
  signal?: AbortSignal,
): Promise<HumanReview> {
  return request<HumanReview>(
    `${API_PREFIX}/claims/${encodeURIComponent(claimId)}/reviews`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(review),
      signal,
    },
  );
}

export async function listHumanReviews(
  claimId: string,
  signal?: AbortSignal,
): Promise<HumanReview[]> {
  return request<HumanReview[]>(
    `${API_PREFIX}/claims/${encodeURIComponent(claimId)}/reviews`,
    { signal },
  );
}

export async function checkHealth(signal?: AbortSignal): Promise<HealthData> {
  return request<HealthData>("/health", { signal });
}

export interface AuthUser {
  user_id: string;
  name: string;
  email: string;
  profile_picture_url: string | null;
  created_at: string;
}

export const getAuthConfig = () =>
  request<{ google_client_id: string }>(`${API_PREFIX}/auth/config`);
export const getCurrentUser = () => request<AuthUser | null>(`${API_PREFIX}/auth/me`);
export const getLoginNonce = () =>
  request<{ nonce: string }>(`${API_PREFIX}/auth/nonce`, { method: "POST" });
export const loginWithGoogle = (credential: string) =>
  request<AuthUser>(`${API_PREFIX}/auth/google`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ credential }),
  });
export const logoutUser = () =>
  request<{ logged_out: boolean }>(`${API_PREFIX}/auth/logout`, { method: "POST" });
export const listMyClaims = (signal?: AbortSignal) =>
  request<StoredClaim[]>(`${API_PREFIX}/claims/mine`, { signal });
