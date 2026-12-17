"""Evidence-first Indian health rejection policy tests."""

from __future__ import annotations

from rag.contracts import (
    ComplianceAssessment,
    ComplianceRequest,
    ComplianceResponse,
    RetrievalResult,
    RetrievedChunk,
)
from orchestration.wiring import build_workflow_service


class _UnavailableML:
    def assess(self, claim):
        return {"naive_bayes_result": None, "structured_model_result": None}


_TEXTS = {
    "NON_DISCLOSURE": (
        "No policy shall be contestable on grounds of non-disclosure except for "
        "established fraud after completion of 60 months of continuous coverage, "
        "including portability and open enrollment."
    ),
    "MISSING_DOCUMENTS": (
        "Insurers and TPAs shall collect required documents from hospitals; the "
        "policyholder shall not be required to submit the documents."
    ),
    "NON_NETWORK": (
        "For hospitals other than network hospitals, reimbursement of claim will "
        "have to be filed with the insurer."
    ),
    "NO_POLICY_REFERENCE": (
        "In case the claim is repudiated, full details shall be conveyed along "
        "with reference to the specific terms and conditions of the policy document."
    ),
}


class _HealthRAG:
    def assess(self, payload):
        request = ComplianceRequest.from_mapping(payload)
        reason = str(request.claim_context.get("rejection_reason") or "OTHER")
        query = (request.compliance_query or "").lower()
        if reason == "OTHER":
            if "moratorium" in query:
                reason = "NON_DISCLOSURE"
            elif "collect required documents" in query:
                reason = "MISSING_DOCUMENTS"
            elif "specific terms" in query:
                reason = "NO_POLICY_REFERENCE"
            elif "reimbursement" in query:
                reason = "NON_NETWORK"
        text = _TEXTS.get(reason, "Generic health insurance regulatory passage.")
        chunk = RetrievedChunk(
            text=text,
            source="Master Circular on Health Insurance Business (IRDAI/HLT/CIR/PRO/84/5/2024)",
            page_or_section="p. 99",
            document_title="Master Circular on Health Insurance Business",
            doc_id="irdai_health_master_circular_2024",
            page_number=99,
            section="Claims",
            score=0.5,
            chunk_id=f"test:{reason.lower()}",
        )
        retrieval = RetrievalResult(
            query=request.compliance_query or "",
            chunks=(chunk,),
            best_score=0.5,
        )
        return ComplianceResponse(
            request=request,
            retrieval=retrieval,
            assessment=ComplianceAssessment(
                status="REQUIRES_REVIEW",
                reasoning="Retrieved passage requires review.",
            ),
        )


def _service():
    return build_workflow_service(ml=_UnavailableML(), rag=_HealthRAG())


def _claim(**overrides):
    claim = {
        "claim_amount": 25000.0,
        "diagnosis_code": "A01.1",
        "policy_id": "POLICY-HEALTH-001",
        "rejection_reason": "MISSING_DOCUMENTS",
        "rejection_date": "2025-01-15",
        "claim_text": "Hospital asked us to collect discharge papers.",
    }
    claim.update(overrides)
    return claim


def test_missing_documents_escalates_with_real_source_evidence():
    decision = _service().assess("health-missing-docs", _claim())

    assert decision.verdict == "ESCALATE_FOR_APPEAL"
    assert "PDF page 99" in decision.reasoning
    assert decision.assessment["risk_score"] is None
    assert decision.assessment["fraud_score"] is None


def test_non_disclosure_requires_moratorium_facts():
    service = _service()
    base = _claim(rejection_reason="NON_DISCLOSURE")

    missing = service.assess("health-nondisclosure-missing", base)
    assert missing.verdict == "INSUFFICIENT_INFO"
    assert "continuous coverage" in missing.reasoning.lower()

    protected = service.assess(
        "health-nondisclosure-protected",
        {**base, "continuous_coverage_months": 72, "established_fraud": False},
    )
    assert protected.verdict == "ESCALATE_FOR_APPEAL"
    assert "60-month moratorium" in protected.reasoning

    early = service.assess(
        "health-nondisclosure-early",
        {**base, "continuous_coverage_months": 12, "established_fraud": False},
    )
    assert early.verdict == "INSUFFICIENT_INFO"
    assert "does not establish that the rejection was lawful" in early.reasoning


def test_no_policy_reference_requires_explicit_denial_fact():
    service = _service()
    base = _claim(rejection_reason="NO_POLICY_REFERENCE")

    unknown = service.assess("health-no-ref-unknown", base)
    assert unknown.verdict == "INSUFFICIENT_INFO"

    absent = service.assess(
        "health-no-ref-absent", {**base, "policy_reference_in_denial": False}
    )
    assert absent.verdict == "ESCALATE_FOR_APPEAL"


def test_unsupported_reason_and_old_date_abstain():
    service = _service()

    other = service.assess(
        "health-other", _claim(rejection_reason="OTHER", claim_text="vague text")
    )
    assert other.verdict == "INSUFFICIENT_INFO"

    old = service.assess("health-old-date", _claim(rejection_date="2024-06-01"))
    assert old.verdict == "INSUFFICIENT_INFO"
    assert "1 October 2024" in old.reasoning


def test_document_text_infers_reason_when_typed_reason_is_other():
    service = _service()

    inferred = service.assess(
        "health-inferred-nondisclosure",
        _claim(
            rejection_reason="OTHER",
            document_text="Your claim is rejected for non-disclosure of material facts.",
            continuous_coverage_months=72,
            established_fraud=False,
        ),
    )
    assert inferred.verdict == "ESCALATE_FOR_APPEAL"
    assert "60-month moratorium" in inferred.reasoning

    missing_docs = service.assess(
        "health-inferred-missing-docs",
        _claim(
            rejection_reason="OTHER",
            document_text="Supporting documents not received. Claim rejected.",
        ),
    )
    assert missing_docs.verdict == "ESCALATE_FOR_APPEAL"


def test_reviewer_reward_updates_only_retrieval_strategy_once_per_claim():
    service = _service()
    decision = service.assess("health-bandit", _claim())
    assert decision.verdict == "ESCALATE_FOR_APPEAL"

    record = service.record_review(
        "health-bandit", "CONFIRM", "ESCALATE_FOR_APPEAL", "Evidence checked."
    )
    assert record.reward_signal == 1.0

    service.record_review(
        "health-bandit", "OVERRIDE", "APPROVE", "Second reviewer disagrees."
    )

    summary = service.feedback_summary()
    assert summary["routing_feedback"] == [
        {
            "context": "MISSING_DOCUMENTS",
            "strategy": "focused",
            "reviews": 1,
            "mean_reward": 1.0,
        }
    ]
