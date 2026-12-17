import { NavLink } from "react-router-dom";

interface ClaimSubNavProps {
  claimId: string;
}

export function ClaimSubNav({ claimId }: ClaimSubNavProps) {
  const encodedId = encodeURIComponent(claimId);

  return (
    <nav className="claim-subnav" aria-label="Claim views">
      <NavLink
        to={`/claims/${encodedId}`}
        end
        className={({ isActive }) =>
          `claim-subnav__link ${isActive ? "is-active" : ""}`.trim()
        }
      >
        Decision Report
      </NavLink>
      <NavLink
        to={`/claims/${encodedId}/analysis`}
        className={({ isActive }) =>
          `claim-subnav__link ${isActive ? "is-active" : ""}`.trim()
        }
      >
        AI Analysis
      </NavLink>
      <NavLink
        to={`/claims/${encodedId}/review`}
        className={({ isActive }) =>
          `claim-subnav__link ${isActive ? "is-active" : ""}`.trim()
        }
      >
        Human Review
      </NavLink>
    </nav>
  );
}
