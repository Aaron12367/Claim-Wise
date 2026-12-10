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
          title="IRDAI compliance evidence"
          description="The backend did not provide a compliance result for this claim."
        />
        <p className="muted">
          The compliance stage may have been skipped by routing, or the assessment
          failed. No regulatory finding is implied.
        </p>
      </Card>
    );
  }

  const chunks = compliance.retrieved_chunks ?? [];

  return (
    <Card>
      <CardHeader
        title="IRDAI compliance evidence"
        description="Retrieved regulatory context returned by the backend RAG stage."
        actions={
          <div className="badge-row">
            <Badge tone="info">{retrievalLabel(compliance.retrieval_status)}</Badge>
            <Badge tone={compliance.compliance_assessment?.status === "REQUIRES_REVIEW" ? "escalate" : "neutral"}>
              {complianceLabel(compliance.compliance_assessment?.status ?? "unknown")}
            </Badge>
          </div>
        }
      />

      {compliance.compliance_assessment?.reasoning ? (
        <p className="compliance__reasoning">
          {compliance.compliance_assessment.reasoning}
        </p>
      ) : null}

      {chunks.length === 0 ? (
        <div className="compliance__empty">
          <strong>No relevant IRDAI material was retrieved.</strong>
          <p className="muted">
            The backend reported <code>{compliance.retrieval_status}</code>. This is
            an evidence limitation, not a compliance finding.
          </p>
        </div>
      ) : (
        <ol className="compliance__list">
          {chunks.map((chunk) => (
            <li key={chunk.chunk_id} className="compliance__item">
              <div className="compliance__item-head">
                <strong>{chunk.document_title || chunk.source}</strong>
                <span className="compliance__score">
                  similarity {Number(chunk.score).toFixed(4)}
                </span>
              </div>
              <p className="compliance__citation">
                {chunk.source}
                {chunk.page_or_section ? ` · ${chunk.page_or_section}` : ""}
                {chunk.section ? ` · ${chunk.section}` : ""}
                {chunk.doc_id ? ` · ${chunk.doc_id}` : ""}
              </p>
              <blockquote className="compliance__text">{chunk.text}</blockquote>
            </li>
          ))}
        </ol>
      )}

      <p className="caveat">
        Retrieved passages are regulatory context only. They are not proof of fraud
        and are not an automatic basis for rejection.
      </p>
    </Card>
  );
}
