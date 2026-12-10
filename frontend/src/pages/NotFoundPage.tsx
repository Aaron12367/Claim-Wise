import { Link } from "react-router-dom";

import { EmptyState } from "../components/ui/EmptyState";
import { PageHeader } from "../components/ui/PageHeader";

export function NotFoundPage() {
  return (
    <div className="page page--narrow">
      <PageHeader eyebrow="404" title="Page not found" />
      <EmptyState
        title="That page does not exist"
        description="The link may be outdated. Return to the dashboard to continue."
        action={
          <Link className="button button--primary" to="/">
            Go to dashboard
          </Link>
        }
      />
    </div>
  );
}
