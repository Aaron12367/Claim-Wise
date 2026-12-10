import { useRef, useState, type ChangeEvent, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { PageHeader } from "../components/ui/PageHeader";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { assessClaim, describeApiError, submitClaim } from "../lib/api";
import { createStoredClaim } from "../lib/storage";
import { EMPTY_CLAIM_FORM, type AssessmentFeatures, type ClaimFormValues } from "../lib/types";
import {
  formatFileSize,
  UPLOAD_LIMITS,
  validateClaimForm,
  validateDocuments,
  type FieldErrors,
} from "../lib/validation";

type Phase = "idle" | "submitting" | "assessing";

const FIELD_FROM_BACKEND: Record<string, keyof ClaimFormValues> = {
  claim_amount: "claimAmount",
  diagnosis_code: "diagnosisCode",
  policy_id: "policyId",
  network_status: "networkStatus",
  claim_history: "claimHistory",
  policy_tenure: "policyTenure",
  claim_text: "claimText",
};

export function SubmitClaimPage() {
  const navigate = useNavigate();
  const { addClaim, updateClaim } = useClaimHistory();
  const fileInput = useRef<HTMLInputElement>(null);

  const [form, setForm] = useState<ClaimFormValues>(EMPTY_CLAIM_FORM);
  const [files, setFiles] = useState<File[]>([]);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [documentError, setDocumentError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<{
    message: string;
    code: string | null;
  } | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");

  const busy = phase !== "idle";

  function setField(field: keyof ClaimFormValues, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function handleFileSelection(event: ChangeEvent<HTMLInputElement>) {
    const selected = Array.from(event.target.files ?? []);
    const combined = [...files];
    for (const file of selected) {
      const duplicate = combined.some(
        (existing) =>
          existing.name === file.name &&
          existing.size === file.size &&
          existing.lastModified === file.lastModified,
      );
      if (!duplicate) {
        combined.push(file);
      }
    }
    const problem = validateDocuments(combined);
    if (problem) {
      setDocumentError(problem);
      return;
    }
    setFiles(combined);
    setDocumentError(null);
    if (fileInput.current) {
      fileInput.current.value = "";
    }
  }

  function removeFile(index: number) {
    setFiles((current) => current.filter((_, position) => position !== index));
    setDocumentError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) {
      return;
    }

    const nextErrors = validateClaimForm(form);
    const documentsProblem = validateDocuments(files);
    setErrors(nextErrors);
    setDocumentError(documentsProblem);
    setSubmitError(null);

    if (Object.keys(nextErrors).length > 0 || documentsProblem) {
      return;
    }

    const features: AssessmentFeatures = {
      network_status: form.networkStatus.trim(),
      claim_history: Number(form.claimHistory),
      policy_tenure: Number(form.policyTenure),
      claim_text: form.claimText.trim() ? form.claimText.trim() : null,
    };

    setPhase("submitting");
    let claimId: string;
    try {
      const submission = await submitClaim({
        amount: form.claimAmount.trim(),
        diagnosisCode: form.diagnosisCode,
        policyId: form.policyId,
        documents: files,
      });
      claimId = submission.claim_id;
      addClaim(createStoredClaim(submission, features));
    } catch (caught) {
      const described = describeApiError(caught);
      const mapped: FieldErrors = {};
      let documentMessage: string | null = null;
      for (const [backendField, message] of Object.entries(described.fieldErrors)) {
        if (backendField.startsWith("supporting_documents")) {
          documentMessage = message;
        } else {
          const formField = FIELD_FROM_BACKEND[backendField];
          if (formField) {
            mapped[formField] = message;
          }
        }
      }
      setErrors((current) => ({ ...current, ...mapped }));
      if (documentMessage) {
        setDocumentError(documentMessage);
      }
      setSubmitError({ message: described.message, code: described.code });
      setPhase("idle");
      return;
    }

    setPhase("assessing");
    try {
      const decision = await assessClaim(claimId, features);
      updateClaim(claimId, { decision, assessmentError: null });
    } catch (caught) {
      const described = describeApiError(caught);
      updateClaim(claimId, {
        decision: null,
        assessmentError: {
          code: described.code ?? "ASSESSMENT_FAILED",
          message: described.message,
          status: described.status ?? 0,
        },
      });
    }

    navigate(`/claims/${claimId}`);
  }

  return (
    <div className="page page--narrow">
      <PageHeader
        eyebrow="Claim intake"
        title="Submit a new claim"
        description="The claim is validated and stored by FastAPI, then assessed by the LangGraph workflow. The frontend never computes a verdict."
      />

      {submitError ? (
        <Alert
          tone="error"
          title={
            submitError.code ? `Submission failed (${submitError.code})` : "Submission failed"
          }
        >
          {submitError.message}
        </Alert>
      ) : null}

      <form className="form" onSubmit={handleSubmit} noValidate>
        <Card>
          <CardHeader
            title="Claim details"
            description="Fields from the intake contract (CONTRACTS.md Section 4)."
          />
          <div className="form-grid">
            <Field
              label="Claim amount"
              htmlFor="claim-amount"
              required
              error={errors.claimAmount}
              hint="Positive amount, maximum 2 decimal places."
            >
              <input
                id="claim-amount"
                inputMode="decimal"
                placeholder="25000.00"
                value={form.claimAmount}
                onChange={(event) => setField("claimAmount", event.target.value)}
                aria-invalid={Boolean(errors.claimAmount)}
                aria-describedby={
                  errors.claimAmount ? "claim-amount-error" : "claim-amount-hint"
                }
              />
            </Field>

            <Field
              label="Diagnosis code"
              htmlFor="diagnosis-code"
              required
              error={errors.diagnosisCode}
              hint="For example A01.1. Letters, digits, dots, underscores, hyphens."
            >
              <input
                id="diagnosis-code"
                placeholder="A01.1"
                value={form.diagnosisCode}
                onChange={(event) => setField("diagnosisCode", event.target.value)}
                aria-invalid={Boolean(errors.diagnosisCode)}
              />
            </Field>

            <Field
              label="Policy ID"
              htmlFor="policy-id"
              required
              error={errors.policyId}
              hint="Identifier of the insurance policy."
            >
              <input
                id="policy-id"
                placeholder="POLICY-EXAMPLE-001"
                value={form.policyId}
                onChange={(event) => setField("policyId", event.target.value)}
                aria-invalid={Boolean(errors.policyId)}
              />
            </Field>
          </div>
        </Card>

        <Card>
          <CardHeader
            title="Supporting documents"
            description={`Accepted types: PDF, JPEG, PNG. Maximum ${UPLOAD_LIMITS.maxDocuments} files, 10 MB each.`}
          />
          {documentError ? (
            <Alert tone="error" title="Document problem">
              {documentError}
            </Alert>
          ) : null}
          <div className="field">
            <label className="field__label" htmlFor="supporting-documents">
              Upload documents <span aria-hidden="true">*</span>
            </label>
            <input
              ref={fileInput}
              id="supporting-documents"
              type="file"
              multiple
              accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
              onChange={handleFileSelection}
              aria-invalid={Boolean(documentError)}
            />
          </div>

          {files.length > 0 ? (
            <ul className="selected-files">
              {files.map((file, index) => (
                <li key={`${file.name}-${file.size}-${file.lastModified}`}>
                  <span>{file.name}</span>
                  <span className="muted">{formatFileSize(file.size)}</span>
                  <button
                    type="button"
                    className="text-button"
                    onClick={() => removeFile(index)}
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No documents selected yet.</p>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Assessment inputs"
            description="The assessment endpoint requires structured model features that are not part of the intake payload. They are sent only to the assessment call."
          />
          <div className="form-grid">
            <Field
              label="Network status"
              htmlFor="network-status"
              required
              error={errors.networkStatus}
              hint="Value expected by the deployed structured model."
            >
              <input
                id="network-status"
                list="network-status-options"
                placeholder="in_network"
                value={form.networkStatus}
                onChange={(event) => setField("networkStatus", event.target.value)}
                aria-invalid={Boolean(errors.networkStatus)}
              />
              <datalist id="network-status-options">
                <option value="in_network" />
                <option value="out_of_network" />
              </datalist>
            </Field>

            <Field
              label="Claim history"
              htmlFor="claim-history"
              required
              error={errors.claimHistory}
              hint="Non-negative number of prior claims, as expected by the model."
            >
              <input
                id="claim-history"
                inputMode="decimal"
                placeholder="0"
                value={form.claimHistory}
                onChange={(event) => setField("claimHistory", event.target.value)}
                aria-invalid={Boolean(errors.claimHistory)}
              />
            </Field>

            <Field
              label="Policy tenure"
              htmlFor="policy-tenure"
              required
              error={errors.policyTenure}
              hint="Non-negative tenure value. The backend contract leaves the unit pending."
            >
              <input
                id="policy-tenure"
                inputMode="decimal"
                placeholder="60"
                value={form.policyTenure}
                onChange={(event) => setField("policyTenure", event.target.value)}
                aria-invalid={Boolean(errors.policyTenure)}
              />
            </Field>
          </div>

          <Field
            label="Claim text (optional)"
            htmlFor="claim-text"
            error={errors.claimText}
            hint="Free text used by the Naive Bayes first-pass classifier. Maximum 10,000 characters."
          >
            <textarea
              id="claim-text"
              rows={4}
              maxLength={10000}
              placeholder="Describe the treatment or claim circumstances."
              value={form.claimText}
              onChange={(event) => setField("claimText", event.target.value)}
            />
          </Field>
        </Card>

        <div className="form-actions form-actions--sticky">
          <Button type="submit" loading={busy}>
            {phase === "submitting"
              ? "Submitting claim…"
              : phase === "assessing"
                ? "Running assessment…"
                : "Submit and assess claim"}
          </Button>
          <Link className="button button--ghost" to="/">
            Cancel
          </Link>
          <span className="muted" aria-live="polite">
            {phase === "submitting"
              ? "Sending claim metadata and documents to FastAPI…"
              : phase === "assessing"
                ? "Running ML, routing, RAG, and decision workflow…"
                : "Assessment starts automatically after intake succeeds."}
          </span>
        </div>
      </form>
    </div>
  );
}
