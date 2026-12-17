import { Link } from "react-router-dom";

import type { RejectionReason, Verdict } from "../../lib/types";
import { Card, CardHeader } from "../ui/Card";

interface NextStepsPanelProps {
  verdict: Verdict;
  rejectionReason?: RejectionReason | null;
}

const REASON_STEP: Partial<Record<RejectionReason, string>> = {
  NON_DISCLOSURE:
    "State your continuous coverage in months, including portability and open-enrolment credits, and ask the insurer to identify any established-fraud finding it is relying on.",
  MISSING_DOCUMENTS:
    "Ask the insurer/TPA in writing to collect the required documents directly from the hospital — the circular says the policyholder is not required to submit them.",
  NON_NETWORK:
    "File a reimbursement claim with the insurer with the hospital bills and papers. A non-network hospital means the reimbursement route, not cashless settlement.",
  NO_POLICY_REFERENCE:
    "Ask the insurer to convey the full repudiation details with reference to the specific terms and conditions of the policy document that it relied on.",
};

export function NextStepsPanel({ verdict, rejectionReason }: NextStepsPanelProps) {
  if (verdict === "ESCALATE_FOR_APPEAL") {
    const reasonStep = rejectionReason ? REASON_STEP[rejectionReason] : undefined;
    return (
      <Card className="next-steps">
        <CardHeader
          title="What to do next"
          description="This assessment found an appeal ground on the facts you supplied. It is not a payment guarantee — use these steps with the insurer."
        />
        <ol className="next-steps__list">
          <li>
            <strong>Ask the insurer/TPA in writing to reconsider.</strong> Quote the
            IRDAI clause in the citations below and attach the rejection letter,
            policy copy, and claim papers. Keep the acknowledgement or reference
            number. No claim is to be repudiated without the insurer’s internal
            review, and a repudiation must cite the specific policy terms relied on.
            {reasonStep ? <span> {reasonStep}</span> : null}
          </li>
          <li>
            <strong>Raise a grievance with the insurer if unresolved.</strong>{" "}
            Lodge a written complaint with the insurer’s Grievance Redressal Officer
            and take a dated acknowledgement. The insurer’s reply must include the
            contact details of the Insurance Ombudsman for further escalation.
          </li>
          <li>
            <strong>Escalate to the Insurance Ombudsman if needed.</strong> You can
            approach the Ombudsman after the insurer rejects your representation,
            does not reply within one month, or replies unsatisfactorily — within
            one year of the rejection or of that one-month expiry. Keep ready: copy
            of your representation, the rejection letter, policy copy, KYC, and all
            insurer correspondence. File via the{" "}
            <a href="https://cioins.co.in/" target="_blank" rel="noreferrer">
              Council for Insurance Ombudsmen
            </a>{" "}
            or the jurisdiction’s Ombudsman office.
          </li>
          <li>
            <strong>Alternatively, approach IRDAI.</strong> If the insurer does not
            resolve your complaint within two weeks, or you are unsatisfied, you can
            register it on IRDAI’s Bima Bharosa portal ({" "}
            <a href="https://bimabharosa.irdai.gov.in/" target="_blank" rel="noreferrer">
              bimabharosa.irdai.gov.in
            </a>
            ), email complaints@irdai.gov.in, or call 155255 / 1800 4254 732.
          </li>
          <li>
            <strong>Preserve everything.</strong> Keep copies of every letter,
            email, and acknowledgement with dates. Verbal assurances are not a
            substitute for a written record.
          </li>
        </ol>
      </Card>
    );
  }

  if (verdict === "INSUFFICIENT_INFO") {
    return (
      <Card className="next-steps">
        <CardHeader
          title="What to do next"
          description="We could not support an appeal conclusion yet on the information supplied."
        />
        <ol className="next-steps__list">
          <li>
            <strong>Add the rejection details and submit again:</strong> the
            insurer’s stated reason, the rejection date, and the relevant policy
            wording.
            {rejectionReason === "NON_DISCLOSURE"
              ? " For a non-disclosure rejection, include continuous coverage in months and whether fraud has been established."
              : null}
            {rejectionReason === "NO_POLICY_REFERENCE"
              ? " Confirm whether the rejection letter cites the specific policy terms."
              : null}
          </li>
          <li>
            <strong>You can still ask the insurer in writing</strong> for the full
            repudiation details with reference to the specific policy terms relied
            on, and keep a dated acknowledgement of your complaint.
          </li>
          <li>
            <strong>Submit a claim with the missing details</strong> so the case can
            be assessed against the IRDAI circular.{" "}
            <Link className="text-link" to="/claims/new">
              Submit claim with details
            </Link>
          </li>
        </ol>
      </Card>
    );
  }

  return null;
}
