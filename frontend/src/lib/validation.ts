/**
 * Client-side validation mirroring the implemented FastAPI constraints.
 *
 * These checks are a usability layer only; the backend remains authoritative
 * and its validation errors are still displayed.
 */

import type { ClaimFormValues } from "./types";

/** Mirrors backend Settings defaults. Limits are Pending in CONTRACTS.md. */
export const UPLOAD_LIMITS = {
  maxDocuments: 5,
  maxFileSizeBytes: 10 * 1024 * 1024,
  allowedExtensions: [".pdf", ".jpg", ".jpeg", ".png"],
  allowedContentTypes: ["application/pdf", "image/jpeg", "image/png"],
} as const;

const DIAGNOSIS_CODE_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,31}$/;
const POLICY_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._/-]{0,63}$/;
const AMOUNT_PATTERN = /^\d{1,10}(\.\d{1,2})?$/;

export type FieldErrors = Record<string, string>;

export function validateClaimForm(values: ClaimFormValues): FieldErrors {
  const errors: FieldErrors = {};

  const amount = values.claimAmount.trim();
  if (!amount) {
    errors.claimAmount = "Claim amount is required.";
  } else if (!AMOUNT_PATTERN.test(amount) || Number(amount) <= 0) {
    errors.claimAmount =
      "Enter a positive amount with at most 10 whole digits and 2 decimal places.";
  }

  const diagnosis = values.diagnosisCode.trim();
  if (!diagnosis) {
    errors.diagnosisCode = "Diagnosis code is required.";
  } else if (!DIAGNOSIS_CODE_PATTERN.test(diagnosis)) {
    errors.diagnosisCode =
      "Use letters, digits, dots, underscores, or hyphens (max 32 characters).";
  }

  const policy = values.policyId.trim();
  if (!policy) {
    errors.policyId = "Policy ID is required.";
  } else if (!POLICY_ID_PATTERN.test(policy)) {
    errors.policyId =
      "Use letters, digits, dots, underscores, slashes, or hyphens (max 64 characters).";
  }

  const network = values.networkStatus.trim();
  if (!network) {
    errors.networkStatus = "Network status is required for the assessment.";
  } else if (network.length > 64) {
    errors.networkStatus = "Network status must be at most 64 characters.";
  }

  const history = values.claimHistory.trim();
  if (!history) {
    errors.claimHistory = "Claim history is required for the assessment.";
  } else if (!Number.isFinite(Number(history)) || Number(history) < 0) {
    errors.claimHistory = "Enter a non-negative number.";
  }

  const tenure = values.policyTenure.trim();
  if (!tenure) {
    errors.policyTenure = "Policy tenure is required for the assessment.";
  } else if (!Number.isFinite(Number(tenure)) || Number(tenure) < 0) {
    errors.policyTenure = "Enter a non-negative number.";
  }

  if (values.claimText.length > 10000) {
    errors.claimText = "Claim text must be at most 10,000 characters.";
  }

  return errors;
}

export function validateDocuments(files: File[]): string | null {
  if (files.length === 0) {
    return "Attach at least one supporting document (PDF, JPEG, or PNG).";
  }
  if (files.length > UPLOAD_LIMITS.maxDocuments) {
    return `A maximum of ${UPLOAD_LIMITS.maxDocuments} supporting documents is allowed.`;
  }

  for (const file of files) {
    const lowerName = file.name.toLowerCase();
    const extensionAllowed = UPLOAD_LIMITS.allowedExtensions.some((extension) =>
      lowerName.endsWith(extension),
    );
    const typeAllowed =
      !file.type ||
      (UPLOAD_LIMITS.allowedContentTypes as readonly string[]).includes(file.type);

    if (!extensionAllowed || !typeAllowed) {
      return `"${file.name}" is not an accepted type. Use PDF, JPEG, or PNG.`;
    }
    if (file.size > UPLOAD_LIMITS.maxFileSizeBytes) {
      return `"${file.name}" exceeds the 10 MB upload limit.`;
    }
    if (file.size === 0) {
      return `"${file.name}" is empty.`;
    }
  }

  return null;
}

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
