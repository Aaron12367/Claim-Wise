import {
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
  type FormEvent,
} from "react";
import { Link, useNavigate } from "react-router-dom";

import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { PageHeader } from "../components/ui/PageHeader";
import { StepRail } from "../components/ui/StepRail";
import {
  CheckCircleIcon,
  FileIcon,
  UploadIcon,
} from "../components/layout/icons";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { assessClaim, describeApiError, submitClaim } from "../lib/api";
import { createStoredClaim } from "../lib/storage";
import {
  EMPTY_CLAIM_FORM,
  type AssessmentFeatures,
  type ClaimFormValues,
} from "../lib/types";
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
  rejection_reason: "rejectionReason",
  rejection_date: "rejectionDate",
  continuous_coverage_months: "continuousCoverageMonths",
  established_fraud: "establishedFraud",
  policy_reference_in_denial: "policyReferenceInDenial",
  claim_text: "claimText",
};

const STEPS = [
  { label: "Claim details", caption: "Amount, diagnosis, policy" },
  { label: "Documents", caption: "PDF, JPEG, or PNG evidence" },
  { label: "Rejection review", caption: "Reason, date and supporting facts" },
];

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
  const [dragActive, setDragActive] = useState(false);

  const busy = phase !== "idle";

  const claimFieldsReady =
    form.claimAmount.trim().length > 0 &&
    form.diagnosisCode.trim().length > 0 &&
    form.policyId.trim().length > 0;
  const documentsReady = files.length > 0 && !documentError;
  const assessmentReady =
    Boolean(form.rejectionReason) &&
    Boolean(form.rejectionDate) &&
    (form.rejectionReason !== "NON_DISCLOSURE" ||
      (form.continuousCoverageMonths.trim().length > 0 &&
        Boolean(form.establishedFraud))) &&
    (form.rejectionReason !== "NO_POLICY_REFERENCE" ||
      Boolean(form.policyReferenceInDenial));

  const activeStep = !claimFieldsReady ? 0 : !documentsReady ? 1 : 2;

  function setField(field: keyof ClaimFormValues, value: string) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function addFiles(incoming: File[]) {
    if (incoming.length === 0) {
      return;
    }

    const combined = [...files];
    for (const file of incoming) {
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

  function handleFileSelection(event: ChangeEvent<HTMLInputElement>) {
    addFiles(Array.from(event.target.files ?? []));
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragActive(false);
    addFiles(Array.from(event.dataTransfer.files ?? []));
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
      network_status: null,
      claim_history: null,
      policy_tenure: null,
      claim_text: form.claimText.trim() ? form.claimText.trim() : null,
      rejection_reason: form.rejectionReason || null,
      rejection_date: form.rejectionDate || null,
      continuous_coverage_months: form.continuousCoverageMonths.trim()
        ? Number(form.continuousCoverageMonths)
        : null,
      established_fraud: form.establishedFraud
        ? form.establishedFraud === "true"
        : null,
      policy_reference_in_denial: form.policyReferenceInDenial
        ? form.policyReferenceInDenial === "true"
        : null,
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
    <div className="page submit-page">
      <PageHeader
        title="Submit a claim"
        description="Enter claim details and upload supporting documents."
      />

      <StepRail steps={STEPS} active={activeStep} />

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

      <form className="submit-layout" onSubmit={handleSubmit} noValidate>
        <div className="submit-main">
          <Card className="form-card">
            <CardHeader
              title="Claim details"
              description="Required claim information."
            />
            <div className="form-grid">
              <Field
                label="Claim amount"
                htmlFor="claim-amount"
                required
                error={errors.claimAmount}
                hint="Positive amount, max 2 decimals."
              >
                <div className="input-affix">
                  <span className="input-affix__prefix">â‚¹</span>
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
                </div>
              </Field>

              <Field
                label="Diagnosis code"
                htmlFor="diagnosis-code"
                required
                error={errors.diagnosisCode}
                hint="Example: A01.1"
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
                hint="Policy identifier."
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

          <Card className="form-card">
            <CardHeader
              title="Supporting documents"
              description={`PDF, JPEG, or PNG. Up to ${UPLOAD_LIMITS.maxDocuments} files, 10 MB each.`}
            />
            {documentError ? (
              <Alert tone="error" title="Document problem">
                {documentError}
              </Alert>
            ) : null}

            <div
              className={`upload-zone ${dragActive ? "is-dragging" : ""}`.trim()}
              onDragOver={(event) => {
                event.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={handleDrop}
            >
              <div className="upload-zone__icon" aria-hidden="true">
                <UploadIcon />
              </div>
              <div className="upload-zone__body">
                <label className="upload-zone__label" htmlFor="supporting-documents">
                  Upload documents <span aria-hidden="true">*</span>
                </label>
                <p className="upload-zone__hint">
                  Drag and drop files here, or choose files.
                </p>
                <input
                  ref={fileInput}
                  id="supporting-documents"
                  type="file"
                  multiple
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  onChange={handleFileSelection}
                  aria-invalid={Boolean(documentError)}
                  className="upload-zone__input"
                />
              </div>
              <span className="upload-zone__badge">{files.length}/5</span>
            </div>

            {files.length > 0 ? (
              <ul className="selected-files">
                {files.map((file, index) => (
                  <li key={`${file.name}-${file.size}-${file.lastModified}`}>
                    <span className="selected-files__icon" aria-hidden="true">
                      <FileIcon />
                    </span>
                    <span className="selected-files__name">{file.name}</span>
                    <span className="selected-files__size">
                      {formatFileSize(file.size)}
                    </span>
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
              <p className="muted upload-empty">No documents selected yet.</p>
            )}
          </Card>

          <Card className="form-card">
            <CardHeader
              title="Rejection review"
              description="Tell us why the claim was rejected so it can be checked against the IRDAI health circular."
            />
            <div className="form-grid">
              <Field
                label="Rejection reason"
                htmlFor="rejection-reason"
                required
                error={errors.rejectionReason}
                hint="Reason stated in the insurer's rejection letter."
              >
                <select
                  id="rejection-reason"
                  value={form.rejectionReason}
                  onChange={(event) =>
                    setField(
                      "rejectionReason",
                      event.target.value as ClaimFormValues["rejectionReason"],
                    )
                  }
                  aria-invalid={Boolean(errors.rejectionReason)}
                >
                  <option value="">Select a reason</option>
                  <option value="NON_DISCLOSURE">
                    Non-disclosure / misrepresentation
                  </option>
                  <option value="MISSING_DOCUMENTS">
                    Missing documents
                  </option>
                  <option value="NON_NETWORK">Non-network hospital</option>
                  <option value="NO_POLICY_REFERENCE">
                    Rejection letter does not cite policy terms
                  </option>
                  <option value="OTHER">Other / not listed</option>
                </select>
              </Field>

              <Field
                label="Rejection date"
                htmlFor="rejection-date"
                required
                error={errors.rejectionDate}
                hint="Date on the rejection letter."
              >
                <input
                  id="rejection-date"
                  type="date"
                  value={form.rejectionDate}
                  onChange={(event) => setField("rejectionDate", event.target.value)}
                  aria-invalid={Boolean(errors.rejectionDate)}
                />
              </Field>

              {form.rejectionReason === "NON_DISCLOSURE" ? (
                <>
                  <Field
                    label="Continuous coverage (months)"
                    htmlFor="continuous-coverage-months"
                    required
                    error={errors.continuousCoverageMonths}
                    hint="Include portability and open-enrolment credits."
                  >
                    <input
                      id="continuous-coverage-months"
                      inputMode="numeric"
                      placeholder="72"
                      value={form.continuousCoverageMonths}
                      onChange={(event) =>
                        setField("continuousCoverageMonths", event.target.value)
                      }
                      aria-invalid={Boolean(errors.continuousCoverageMonths)}
                    />
                  </Field>

                  <Field
                    label="Fraud established"
                    htmlFor="established-fraud"
                    required
                    error={errors.establishedFraud}
                    hint="Only choose Yes if fraud has actually been established."
                  >
                    <select
                      id="established-fraud"
                      value={form.establishedFraud}
                      onChange={(event) =>
                        setField(
                          "establishedFraud",
                          event.target.value as ClaimFormValues["establishedFraud"],
                        )
                      }
                      aria-invalid={Boolean(errors.establishedFraud)}
                    >
                      <option value="">Select an answer</option>
                      <option value="false">
                        No — fraud has not been established
                      </option>
                      <option value="true">
                        Yes — fraud has been established
                      </option>
                    </select>
                  </Field>
                </>
              ) : null}

              {form.rejectionReason === "NO_POLICY_REFERENCE" ? (
                <Field
                  label="Policy terms cited in letter"
                  htmlFor="policy-reference-in-denial"
                  required
                  error={errors.policyReferenceInDenial}
                  hint="Does the letter cite the specific policy terms relied on?"
                >
                  <select
                    id="policy-reference-in-denial"
                    value={form.policyReferenceInDenial}
                    onChange={(event) =>
                      setField(
                        "policyReferenceInDenial",
                        event.target.value as ClaimFormValues["policyReferenceInDenial"],
                      )
                    }
                    aria-invalid={Boolean(errors.policyReferenceInDenial)}
                  >
                    <option value="">Select an answer</option>
                    <option value="false">
                      No — specific policy terms are not cited
                    </option>
                    <option value="true">
                      Yes — specific policy terms are cited
                    </option>
                  </select>
                </Field>
              ) : null}
            </div>

            <Field
              label="Claim and rejection details (optional)"
              htmlFor="claim-text"
              error={errors.claimText}
              hint="Optional. Paste the relevant wording from the rejection letter. Max 10,000 characters."
            >
              <textarea
                id="claim-text"
                rows={8}
                maxLength={10000}
                placeholder="What did the rejection letter say? (optional)"
                value={form.claimText}
                onChange={(event) => setField("claimText", event.target.value)}
                style={{ minHeight: "160px", resize: "vertical" }}
              />
            </Field>
          </Card>
        </div>

        <aside className="submit-rail" aria-label="Submission guidance">
          <Card className="rail-card">
            <CardHeader title="Checklist" />
            <ul className="checklist">
              <li className={claimFieldsReady ? "is-ready" : ""}>
                <span className="checklist__marker" aria-hidden="true">
                  {claimFieldsReady ? <CheckCircleIcon /> : <span />}
                </span>
                <span><strong>Claim details</strong></span>
              </li>
              <li className={documentsReady ? "is-ready" : ""}>
                <span className="checklist__marker" aria-hidden="true">
                  {documentsReady ? <CheckCircleIcon /> : <span />}
                </span>
                <span><strong>Supporting document</strong></span>
              </li>
              <li className={assessmentReady ? "is-ready" : ""}>
                <span className="checklist__marker" aria-hidden="true">
                  {assessmentReady ? <CheckCircleIcon /> : <span />}
                </span>
                <span><strong>Rejection details</strong></span>
              </li>
            </ul>
          </Card>
        </aside>

        <div className="form-actions form-actions--sticky submit-actions">
          <Button type="submit" loading={busy} className="button--lg">
            {phase === "submitting"
              ? "Submitting claimâ€¦"
              : phase === "assessing"
                ? "Running assessmentâ€¦"
                : "Submit claim"}
          </Button>
          <Link className="button button--ghost" to="/">
            Cancel
          </Link>
          <span className="muted form-status" aria-live="polite">
            {phase === "submitting"
              ? "Submitting claim details and documentsâ€¦"
              : phase === "assessing"
                ? "Running assessment and compliance checksâ€¦"
                : "Assessment starts automatically after submission."}
          </span>
        </div>
      </form>
    </div>
  );
}



