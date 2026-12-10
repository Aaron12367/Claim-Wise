import { describe, expect, it, vi } from "vitest";

import {
  ApiError,
  API_BASE_URL,
  assessClaim,
  describeApiError,
  listHumanReviews,
  submitClaim,
  submitHumanReview,
} from "../lib/api";
import { SAMPLE_FEATURES } from "./testUtils";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function success<T>(data: T): Response {
  return jsonResponse({ status: "success", data, error: null });
}

describe("API client", () => {
  it("submits multipart intake data to the implemented endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      success({
        claim_id: "claim-1",
        processing_status: "RECEIVED",
        claim_amount: 25000,
        diagnosis_code: "A01.1",
        policy_id: "POLICY-1",
        supporting_documents: [],
        submitted_at: "2026-01-01T00:00:00Z",
        verdict: null,
        reasoning: null,
        assessment: null,
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const file = new File(["%PDF-1.4"], "doc.pdf", { type: "application/pdf" });
    const result = await submitClaim({
      amount: "25000.00",
      diagnosisCode: " A01.1 ",
      policyId: " POLICY-1 ",
      documents: [file],
    });

    expect(result.claim_id).toBe("claim-1");
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`${API_BASE_URL}/api/v1/claims`);
    expect(init.method).toBe("POST");
    const body = init.body as FormData;
    expect(body.get("claim_amount")).toBe("25000.00");
    expect(body.get("diagnosis_code")).toBe("A01.1");
    expect(body.get("policy_id")).toBe("POLICY-1");
    expect(body.getAll("supporting_documents")).toHaveLength(1);
  });

  it("sends structured features to the assessment endpoint", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      success({
        claim_id: "claim-1",
        verdict: "ESCALATE_FOR_APPEAL",
        reasoning: "Escalated.",
        assessment: {
          initial_classification: null,
          risk_score: null,
          fraud_score: null,
          compliance: null,
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    await assessClaim("claim-1", SAMPLE_FEATURES);

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`${API_BASE_URL}/api/v1/claims/claim-1/assessment`);
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(init.body as string)).toEqual({
      network_status: "in_network",
      claim_history: 0,
      policy_tenure: 60,
      claim_text: "routine follow up stable condition",
    });
  });

  it("submits a human review and lists reviews", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        success({
          claim_id: "claim-1",
          system_verdict: "APPROVE",
          reviewer_action: "OVERRIDE",
          reviewer_verdict: "REJECT",
          overturned: true,
          recorded_at: "2026-01-01T00:00:00Z",
          review_notes: null,
          reward_signal: null,
          system_reasoning: null,
          system_assessment: null,
        }),
      )
      .mockResolvedValueOnce(success([]));
    vi.stubGlobal("fetch", fetchMock);

    const review = await submitHumanReview("claim-1", {
      reviewer_action: "OVERRIDE",
      reviewer_verdict: "REJECT",
      review_notes: null,
    });
    expect(review.overturned).toBe(true);

    const records = await listHumanReviews("claim-1");
    expect(records).toEqual([]);
    expect(fetchMock.mock.calls[1][0]).toBe(
      `${API_BASE_URL}/api/v1/claims/claim-1/reviews`,
    );
  });

  it("turns a backend error envelope into an ApiError with field details", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          {
            status: "error",
            data: null,
            error: {
              code: "VALIDATION_ERROR",
              message: "Claim request validation failed.",
              details: { claim_amount: "This field is required" },
            },
          },
          422,
        ),
      ),
    );

    const error = await submitClaim({
      amount: "",
      diagnosisCode: "A01.1",
      policyId: "POLICY-1",
      documents: [],
    }).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    const apiError = error as ApiError;
    expect(apiError.status).toBe(422);
    expect(apiError.code).toBe("VALIDATION_ERROR");
    expect(apiError.fieldErrors()).toEqual({
      claim_amount: "This field is required",
    });
  });

  it("reports unreachable backends as a network error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const error = await assessClaim("claim-1", SAMPLE_FEATURES).catch(
      (caught: unknown) => caught,
    );

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).code).toBe("NETWORK_ERROR");
    expect(describeApiError(error).message).toMatch(/Cannot reach the backend/);
  });

  it("adds guidance to 503 responses", () => {
    const described = describeApiError(
      new ApiError(
        503,
        "SERVICE_UNAVAILABLE",
        "The claim assessment workflow is not available.",
      ),
    );
    expect(described.message).toMatch(/may not be configured/);
  });

  it("rejects unexpected success payloads", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("oops", { status: 200 })));

    const error = await listHumanReviews("claim-1").catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe("INVALID_RESPONSE");
  });
});
