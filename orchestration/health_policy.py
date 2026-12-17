"""Evidence-first Indian health rejection review.

This is a bounded rule-based decision agent, not an LLM or legal adjudicator.
Only source-backed appeal grounds are automated. Unsupported factual/legal
questions abstain; a fraud model cannot establish lawfulness.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from orchestration.policy import FinalDecision, RoutingDecision
from orchestration.routing_feedback import RetrievalBandit

def _infer_reason_from_text(text: str) -> str | None:
    """Infer a rejection reason from letter/document wording (best effort).

    Used only when the typed reason is missing or OTHER. Inference never
    bypasses the date/fact/evidence checks in ``decide``.
    """
    lowered = " ".join(text.lower().split())
    if not lowered:
        return None
    if any(
        phrase in lowered
        for phrase in ("non-disclosure", "non disclosure", "nondisclosure", "misrepresentation")
    ):
        return "NON_DISCLOSURE"
    if any(
        phrase in lowered
        for phrase in (
            "non-network", "non network", "out-of-network", "out of network",
            "other than network", "not a network hospital",
        )
    ):
        return "NON_NETWORK"
    if any(
        phrase in lowered
        for phrase in (
            "documents not submitted", "documents not received", "missing documents",
            "documents are missing", "failure to submit documents",
            "did not submit the documents", "documents not enclosed",
        )
    ):
        return "MISSING_DOCUMENTS"
    if any(word in lowered for word in ("repudiated", "repudiation", "disallowed", "rejected")):
        import re

        if not re.search(r"(clause|section|condition)\s*no\.?\s*\d", lowered):
            return "NO_POLICY_REFERENCE"
    return None


def _effective_reason(context: Mapping[str, Any]) -> str:
    reason = str(context.get("rejection_reason") or "")
    if reason and reason != "OTHER":
        return reason
    text = " ".join(
        str(context.get(field) or "") for field in ("document_text", "claim_text")
    )
    return _infer_reason_from_text(text) or reason or "OTHER"


QUERIES = {
    "NON_DISCLOSURE": "Policy claim cannot be contested non disclosure misrepresentation established fraud moratorium 60 months continuous coverage",
    "MISSING_DOCUMENTS": "Settlement of Claims insurers TPAs collect required documents Hospitals policyholder shall not required submit documents",
    "NON_NETWORK": "hospitals other than network reimbursement claim filed with insurer",
    "NO_POLICY_REFERENCE": "claim repudiated disallowed partially full details reference specific terms conditions policy document",
}


class HealthEvidencePolicy:
    """Default runtime policy. No learned score can bypass evidence checks."""

    def __init__(self) -> None:
        self.feedback = RetrievalBandit()

    def _skip_threshold(self) -> float:
        """ML-confidence needed to skip RAG for a fresh claim.

        Reviewer rewards feed routing: sustained confirmations lower the
        bar slightly (0.85), overturns raise it (0.97); default is 0.90.
        """
        try:
            snapshot = self.feedback.snapshot()
        except Exception:  # noqa: BLE001 - routing must never fail on feedback
            return 0.90
        if not snapshot:
            return 0.90
        mean_reward = sum(float(row.get("mean_reward", 0.0)) for row in snapshot) / len(snapshot)
        return min(0.97, max(0.85, 0.90 - 0.07 * mean_reward))

    @staticmethod
    def _confidently_low_risk(naive_bayes: Any, structured: Any, threshold: float) -> bool:
        if not isinstance(naive_bayes, Mapping) or not isinstance(structured, Mapping):
            return False
        try:
            confidence = float(naive_bayes.get("confidence"))
            risk = float(structured.get("risk_score"))
            fraud = float(structured.get("fraud_score"))
        except (TypeError, ValueError):
            return False
        return (
            str(naive_bayes.get("classification")) == "LOW_RISK"
            and confidence >= threshold
            and risk <= 0.30
            and fraud <= 0.30
        )

    def evaluate_routing(self, **kwargs: Any) -> RoutingDecision:
        valid = kwargs.get("validation_status") == "valid"
        if not valid:
            return RoutingDecision(False, "Invalid claim input.")
        claim_input = kwargs.get("claim_input") or {}
        # Diagram Step 5: skip RAG only for a fresh claim (no typed or
        # document-inferred rejection reason) that the ML signals confidently
        # rate low-risk. Rejected-claim reviews always go through RAG.
        fresh = _effective_reason(claim_input) == "OTHER"
        if fresh and self._confidently_low_risk(
            kwargs.get("naive_bayes_result"),
            kwargs.get("structured_model_result"),
            self._skip_threshold(),
        ):
            return RoutingDecision(
                False,
                "Confidently low-risk fresh claim: regulatory retrieval not required.",
            )
        return RoutingDecision(
            True, "Flagged, uncertain, or rejection review: retrieve IRDAI passages."
        )

    def retrieval_request(self, context: Mapping[str, Any]) -> tuple[str, str, str]:
        reason = _effective_reason(context)
        strategy = self.feedback.choose(reason)
        document_text = str(
            context.get("document_text") or context.get("claim_text") or ""
        ).strip()
        focused = QUERIES.get(reason, document_text)
        # A generic health query is not evidence that a vague claim is supported.
        # The uploaded document's own words are always part of the RAG query:
        # focused rule terms (weighted x3) locate the governing clause, the
        # excerpt anchors retrieval to this claim's letter. Expanded strategy
        # adds more of the document text. For OTHER the document is the query.
        if reason in QUERIES and focused:
            query = (focused + " ") * 3
            excerpt = document_text[:800]
            if excerpt:
                query += excerpt
        else:
            query = focused or "unspecified rejection reason"
        if strategy == "expanded" and len(document_text) > 800:
            query += " " + document_text[800:2300]
        return query, strategy, reason

    def decide(self, state: Mapping[str, Any]) -> FinalDecision:
        def insufficient(message: str) -> FinalDecision:
            return FinalDecision("INSUFFICIENT_INFO", message)

        if state.get("validation_status") != "valid":
            return insufficient("The claim details could not be validated. Check the amount, diagnosis and policy ID.")
        # RAG skipped only on the fresh confidently-low-risk routing path.
        if state.get("rag_required") is False and self._confidently_low_risk(
            state.get("naive_bayes_result"),
            state.get("structured_model_result"),
            self._skip_threshold(),
        ):
            return FinalDecision(
                "APPROVE",
                "The claim was approved on the information supplied. This does not "
                "replace the insurer's review of the complete policy wording and "
                "supporting documents.",
            )
        context = state.get("claim_input") or {}
        reason = _effective_reason(context)
        if reason not in QUERIES:
            return insufficient("Provide the insurer's rejection reason and the relevant policy wording. This case is outside the currently supported regulatory checks.")
        try:
            rejection_date = date.fromisoformat(str(context.get("rejection_date") or "")[:10])
        except ValueError:
            return insufficient("Provide the rejection date so the applicable regulatory period can be checked.")
        # The circular permits transition until 30 September 2024 for products.
        if rejection_date < date(2024, 10, 1) or rejection_date > date.today():
            return insufficient("This review supports rejections from 1 October 2024 through today. Other dates need a review of the rules applicable at that time.")

        rag = state.get("rag_result")
        if not isinstance(rag, Mapping) or rag.get("retrieval_status") != "completed":
            return insufficient("No supporting regulatory passage was retrieved. Add the rejection letter and policy terms for review.")
        chunks = [
            c for c in rag.get("retrieved_chunks", [])
            if isinstance(c, Mapping)
            and c.get("doc_id") == "irdai_health_master_circular_2024"
            and isinstance(c.get("page_number"), int)
            and c.get("text")
        ]

        markers = {
            "NON_DISCLOSURE": ("60 months of continuous coverage", "established fraud"),
            "MISSING_DOCUMENTS": ("policyholder shall not be", "required to submit the documents"),
            "NON_NETWORK": ("reimbursement of claim will have to be filed",),
            "NO_POLICY_REFERENCE": ("specific terms and", "conditions of the policy document"),
        }
        evidence = next((c for c in chunks if all(
            phrase in " ".join(str(c["text"]).lower().split()) for phrase in markers[reason]
        )), None)
        if evidence is None:
            return insufficient("The retrieved passages do not contain the rule needed for this rejection reason. No appeal conclusion is supported yet.")
        if reason == "NON_DISCLOSURE":
            months = context.get("continuous_coverage_months")
            if months is None or context.get("established_fraud") is None:
                return insufficient("Provide continuous coverage in months, including portability credits, and whether fraud has been established. A model score is not established fraud.")
            if months < 60 or context.get("established_fraud") is not False:
                return insufficient("The moratorium protection cannot be applied from these facts. Review the policy terms and any fraud findings; this does not establish that the rejection was lawful.")
            finding = "The stated non-disclosure rejection appears inconsistent with the 60-month moratorium protection, assuming continuous coverage and no established fraud."
        elif reason == "NO_POLICY_REFERENCE":
            if context.get("policy_reference_in_denial") is not False:
                return insufficient("Confirm whether the rejection letter identifies the specific policy terms. Their absence cannot be assumed.")
            finding = "The reported absence of specific policy references provides a procedural ground to challenge the rejection."
        elif reason == "MISSING_DOCUMENTS":
            finding = "A rejection solely because the policyholder did not collect hospital documents warrants review: the circular assigns collection of required hospital documents to insurers and TPAs."
        else:
            finding = "A non-network hospital can require reimbursement rather than cashless settlement. Non-network status alone does not establish that reimbursement is excluded."
        return FinalDecision(
            "ESCALATE_FOR_APPEAL",
            f"{finding} Source: Master Circular on Health Insurance Business, 29 May 2024, PDF page {evidence['page_number']} (passage {evidence['chunk_id']}). "
            "This is an appeal ground based on the facts supplied, not a payment guarantee. The complete policy and rejection letter still require review.",
        )
