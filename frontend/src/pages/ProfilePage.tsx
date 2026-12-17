import { useMemo, useState } from "react";
import { Link } from "react-router-dom";

import { Card, CardHeader } from "../components/ui/Card";
import { Field } from "../components/ui/Field";
import { PageHeader } from "../components/ui/PageHeader";
import { StatCard } from "../components/ui/StatCard";
import { useClaimHistory } from "../context/ClaimHistoryContext";
import { ShieldIcon, GavelIcon, ScaleIcon, ClauseIcon } from "../components/layout/icons";

const KEY = "acf_profile";

type Profile = { name: string; role: string; email: string; organization: string };

function loadProfile(): Profile {
  try {
    const raw = localStorage.getItem(KEY);
    if (!raw) return { name: "", role: "Claims reviewer", email: "", organization: "" };
    const parsed = JSON.parse(raw) as Partial<Profile>;
    return {
      name: typeof parsed.name === "string" ? parsed.name : "",
      role: typeof parsed.role === "string" ? parsed.role : "Claims reviewer",
      email: typeof parsed.email === "string" ? parsed.email : "",
      organization: typeof parsed.organization === "string" ? parsed.organization : "",
    };
  } catch {
    return { name: "", role: "Claims reviewer", email: "", organization: "" };
  }
}

export function ProfilePage() {
  const { claims } = useClaimHistory();
  const [profile, setProfile] = useState<Profile>(loadProfile);
  const [saved, setSaved] = useState(false);

  const counts = useMemo(() => {
    return claims.reduce(
      (acc, claim) => {
        acc.total += 1;
        if (claim.decision?.verdict === "APPROVE") acc.approved += 1;
        else if (claim.decision?.verdict === "REJECT") acc.rejected += 1;
        else if (claim.decision?.verdict === "ESCALATE_FOR_APPEAL") acc.escalated += 1;
        else acc.awaiting += 1;
        return acc;
      },
      { total: 0, approved: 0, rejected: 0, escalated: 0, awaiting: 0 },
    );
  }, [claims]);

  function update(field: keyof Profile, value: string) {
    setSaved(false);
    setProfile((prev) => ({ ...prev, [field]: value }));
  }

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(profile)); } catch { /* ignore */ }
    setSaved(true);
  }

  return (
    <div className="page">
      <PageHeader title="Profile" description="Local profile details for this workspace." />

      <div className="dash-grid dash-grid--split">
        <Card padded={false} className="dash-panel">
          <CardHeader title="Profile details" description="Saved in this browser only." />
          <div className="form" style={{ display: "grid", gap: 14 }}>
            <Field label="Name" htmlFor="profile-name">
              <input id="profile-name" className="field__input" value={profile.name} onChange={(e) => update("name", e.target.value)} placeholder="Your name" />
            </Field>
            <Field label="Role" htmlFor="profile-role">
              <select id="profile-role" value={profile.role} onChange={(e) => update("role", e.target.value)}>
                <option value="Claims reviewer">Claims reviewer</option>
                <option value="Claims operator">Claims operator</option>
                <option value="Policy analyst">Policy analyst</option>
                <option value="Administrator">Administrator</option>
              </select>
            </Field>
            <Field label="Organization" htmlFor="profile-org">
              <input id="profile-org" className="field__input" value={profile.organization} onChange={(e) => update("organization", e.target.value)} placeholder="Organization / team" />
            </Field>
            <Field label="Email" htmlFor="profile-email">
              <input id="profile-email" className="field__input" value={profile.email} onChange={(e) => update("email", e.target.value)} placeholder="name@example.com" />
            </Field>
            <div className="button-row">
              <button type="button" className="button button--primary" onClick={save}>Save</button>
              {saved ? <span className="muted">Saved.</span> : null}
            </div>
          </div>
        </Card>

        <Card padded={false} className="dash-panel">
          <CardHeader title="Quick links" />
          <div className="action-list">
            <Link className="action-item" to="/">
              <span className="action-item__body">
                <span className="action-item__title">Dashboard</span>
                <span className="action-item__hint">Overview of claims</span>
              </span>
            </Link>
            <Link className="action-item" to="/history">
              <span className="action-item__body">
                <span className="action-item__title">Claim history</span>
                <span className="action-item__hint">All saved claims</span>
              </span>
            </Link>
            <Link className="action-item" to="/review">
              <span className="action-item__body">
                <span className="action-item__title">Human review</span>
                <span className="action-item__hint">Review escalated claims</span>
              </span>
            </Link>
          </div>
        </Card>
      </div>

      <section className="kpi-grid" aria-label="Profile dashboard summary">
        <StatCard label="Total claims" value={counts.total} icon={<ShieldIcon />} tone="neutral" />
        <StatCard label="Approved" value={counts.approved} icon={<GavelIcon />} tone="approve" />
        <StatCard label="Rejected" value={counts.rejected} icon={<GavelIcon />} tone="reject" />
        <StatCard label="Escalated" value={counts.escalated} icon={<ScaleIcon />} tone="escalate" />
        <StatCard label="Awaiting" value={counts.awaiting} icon={<ClauseIcon />} tone="info" />
      </section>
    </div>
  );
}