import { useEffect, useState } from "react";

const KEY = "acf_intro_seen";

export function IntroScreen() {
  const [skip] = useState(() => {
    try { return sessionStorage.getItem(KEY) === "1"; } catch { return false; }
  });
  const [done, setDone] = useState(false);
  const [gone, setGone] = useState(skip);

  useEffect(() => {
    if (skip) return;
    try { sessionStorage.setItem(KEY, "1"); } catch { /* ignore */ }
    const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
    const t1 = window.setTimeout(() => setDone(true), reduced ? 0 : 8000);
    const t2 = window.setTimeout(() => setGone(true), reduced ? 0 : 8800);
    return () => {
      window.clearTimeout(t1);
      window.clearTimeout(t2);
    };
  }, [skip]);

  if (gone) return null;

  return (
    <div className={`intro-curtain ${done ? "is-resolved" : ""}`} aria-hidden="true">
      <div className="intro-top-meta">
        <span className="intro-meta-left">IRDAI / Claim Review</span>
        <span className="intro-meta-right">Regulatory record</span>
      </div>

      <div className="intro-center-stage">
        <div className="intro-assembly">
          <div className="intro-line intro-line--left" />
          <div className="intro-3d-emblem">
            <div className="emblem-plate front">CW</div>
            <div className="emblem-plate back">CW</div>
            <div className="emblem-plate ring" />
          </div>
          <div className="intro-line intro-line--right" />
        </div>
        <div className="intro-wordmark" aria-label="ClaimWise">
          <span className="intro-wordmark__inner">
            <span className="intro-letter intro-letter--hero intro-letter--c">C</span>
            <span className="intro-letter intro-letter--rest">laim</span>
            <span className="intro-letter intro-letter--hero intro-letter--w">W</span>
            <span className="intro-letter intro-letter--rest">ise</span>
          </span>
        </div>
        <p className="intro-tagline">Insurance claim review, grounded in regulation.</p>
        <div className="intro-progress-bar">
          <div className="intro-progress-fill" />
        </div>
      </div>

      <div className="intro-top-meta intro-bottom-meta">
        <span className="intro-meta-left">Classification</span>
        <span className="intro-meta-center">Compliance</span>
        <span className="intro-meta-right">Verdict</span>
      </div>
    </div>
  );
}
