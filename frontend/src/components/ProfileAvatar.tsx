import { useState } from "react";

export function ProfileAvatar({ name, url }: { name: string; url: string | null }) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  return url && failedUrl !== url ? (
    <img className="profile-avatar" src={url} alt="" referrerPolicy="no-referrer"
      onError={() => setFailedUrl(url)} />
  ) : <span className="profile-avatar profile-avatar--fallback" aria-hidden="true">{name.slice(0, 1).toUpperCase() || "U"}</span>;
}
