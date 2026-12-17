import type { ComplianceResult } from "../../lib/types";
import { Badge } from "../ui/Badge";
import { Card, CardHeader } from "../ui/Card";

function retrievalLabel(status: string): string {
  switch (status) {
    case "completed":
      return "Retrieval completed";
    case "no_relevant_information":
      return "No relevant information";
    default:
      return status;
  }
}

function complianceLabel(status: string): string {
  switch (status) {
    case "REQUIRES_REVIEW":
      return "Requires review";
    case "INSUFFICIENT_EVIDENCE":
      return "Insufficient evidence";
    default:
      return status;
  }
}

export function CompliancePanel({ compliance }: { compliance: ComplianceResult | null }) {
  if (!compliance) {
    return (
      <Card>
        <CardHeader
          title="IRDAI Regulatory Citations"
          description="No regulatory retrieval output was returned for this claim."
        />
        <p className="muted">
          The compliance check may have been skipped by routing, or the assessment did
          not complete. No regulatory finding is implied.
        </p>
      </Card>
    );
  }

  const chunks = compliance.retrieved_chunks ?? [];

  return (
    <Card>
      <CardHeader
        title="IRDAI Regulatory Citations"
        description="Retrieved primary-source passages from the IRDAI regulatory corpus."
        actions={
          <div className="badge-row">
            <Badge tone="info">{retrievalLabel(compliance.retrieval_status)}</Badge>
            <Badge
              tone={
                compliance.compliance_assessment?.status === "REQUIRES_REVIEW"
                  ? "escalate"
                  : "neutral"
              }
            >
              {complianceLabel(compliance.compliance_assessment?.status ?? "unknown")}
            </Badge>
          </div>
        }
      />

      {compliance.compliance_assessment?.reasoning ? (
        <div className="compliance__summary">
          <strong className="compliance__summary-label">Compliance assessment</strong>
          <p className="compliance__reasoning">
            {compliance.compliance_assessment.reasoning}
          </p>
        </div>
      ) : null}

      {chunks.length === 0 ? (
        <div className="compliance__empty">
          <strong>No matching IRDAI clause was retrieved.</strong>
          <p className="muted">
            Retrieval status: <code>{compliance.retrieval_status}</code>. This indicates
            insufficient retrieved evidence rather than a regulatory finding.
          </p>
        </div>
      ) : (
        <ol className="citation-list">
          {chunks.map((chunk) => (
            <li key={chunk.chunk_id} className="citation-block">
              <div className="citation-block__header">
                <div className="citation-block__ids">
                  <code className="citation-id">{chunk.chunk_id}</code>
                  {chunk.doc_id ? (
                    <code className="citation-doc-id">{chunk.doc_id}</code>
                  ) : null}
                  <span className="citation-title">
                    {chunk.document_title || chunk.source}
                  </span>
                </div>
                <span className="citation-score">
                  match {Number(chunk.score).toFixed(4)}
                </span>
              </div>

              <div className="citation-block__meta">
                <span>Source: {chunk.source}</span>
                {chunk.section ? <span>Section: {chunk.section}</span> : null}
                {chunk.page_or_section ? (
                  <span>Ref: {chunk.page_or_section}</span>
                ) : null}
                {chunk.page_number !== null && chunk.page_number !== undefined ? (
                  <span>Page {chunk.page_number}</span>
                ) : null}
              </div>

              <blockquote className="citation-quote">{chunk.text}</blockquote>
            </li>
          ))}
        </ol>
      )}

      <p className="caveat">
        Quoted clauses are retrieved regulatory text for legal verification. They do
        not by themselves establish fraud or justify rejection.
      </p>
    </Card>
  );
}
