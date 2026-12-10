import type { SupportingDocument } from "../../lib/types";
import { formatFileSize } from "../../lib/validation";

export function DocumentList({ documents }: { documents: SupportingDocument[] }) {
  if (documents.length === 0) {
    return <p className="muted">No supporting documents recorded.</p>;
  }

  return (
    <ul className="document-list">
      {documents.map((document) => (
        <li key={`${document.filename}-${document.size_bytes}`}>
          <span className="document-list__icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="18" height="18" fill="none">
              <path
                d="M7 3h7l4 4v14H7V3Z M14 3v4h4"
                stroke="currentColor"
                strokeWidth="1.5"
                strokeLinejoin="round"
              />
            </svg>
          </span>
          <span className="document-list__name">{document.filename}</span>
          <span className="document-list__meta">
            {document.content_type || "unknown type"} ·{" "}
            {formatFileSize(document.size_bytes)}
          </span>
        </li>
      ))}
    </ul>
  );
}
