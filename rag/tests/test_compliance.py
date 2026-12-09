"""Compliance response tests: grounding, citations, and no-evidence states."""

from __future__ import annotations

import pytest

from rag.compliance import build_compliance_query


def test_assessment_returns_contract_shape_and_citations(pipeline):
    response = pipeline.assess(
        {
            "claim_id": "claim-test-1",
            "claim_context": {"diagnosis_code": "A01.1"},
            "compliance_query": "alpha zeta",
        }
    )

    payload = response.to_contract_dict()
    assert set(payload) == {
        "retrieval_status",
        "retrieved_chunks",
        "compliance_assessment",
    }
    assert payload["retrieval_status"] == "completed"
    assert payload["retrieved_chunks"]
    assert payload["compliance_assessment"]["status"] == "REQUIRES_REVIEW"

    reasoning = payload["compliance_assessment"]["reasoning"]
    assert "does not establish fraud" in reasoning
    assert "does not by itself justify rejection" in reasoning

    for chunk in payload["retrieved_chunks"]:
        assert chunk["text"]
        assert chunk["source"]
        assert chunk["page_or_section"]


def test_no_evidence_is_reported_explicitly(pipeline):
    response = pipeline.assess(
        {
            "claim_id": "claim-test-2",
            "compliance_query": "volcano submarine glacier",
        }
    )

    payload = response.to_contract_dict()
    assert payload["retrieval_status"] == "no_relevant_information"
    assert payload["retrieved_chunks"] == []
    assert (
        payload["compliance_assessment"]["status"] == "INSUFFICIENT_EVIDENCE"
    )
    assert "No sufficiently relevant IRDAI material" in (
        payload["compliance_assessment"]["reasoning"]
    )
    assert "not be treated as compliant or non-compliant" in (
        payload["compliance_assessment"]["reasoning"]
    )


def test_context_only_request_builds_a_query(pipeline):
    response = pipeline.assess(
        {
            "claim_context": {
                "diagnosis_code": "A01.1",
                "network_status": "out_of_network",
                "claim_amount": 25000,
            }
        }
    )

    query = response.request.compliance_query
    assert query is None
    resolved = build_compliance_query(response.request)
    assert "A01.1" in resolved
    assert "out_of_network" in resolved
    assert "25000" in resolved


def test_empty_request_is_rejected(pipeline):
    with pytest.raises(ValueError, match="compliance_query or claim_context"):
        pipeline.assess({"claim_id": "claim-test-3"})


def test_invalid_request_types_are_rejected(pipeline):
    with pytest.raises(ValueError, match="claim_context"):
        pipeline.assess({"claim_context": "not a mapping"})

    with pytest.raises(ValueError, match="compliance_query"):
        pipeline.assess({"compliance_query": 42})


def test_workflow_state_mapping_uses_rag_result(pipeline):
    response = pipeline.assess({"compliance_query": "alpha zeta"})

    fields = response.to_workflow_state_fields()

    assert set(fields) == {"rag_result"}
    assert fields["rag_result"] == response.to_contract_dict()
