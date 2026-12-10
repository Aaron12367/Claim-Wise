import { describe, expect, it } from "vitest";

import {
  loadClaims,
  saveClaims,
  sortClaims,
  STORAGE_KEY,
  type StoredClaim,
} from "../lib/storage";
import { makeStoredClaim } from "./testUtils";

describe("browser-local claim storage", () => {
  it("round-trips stored claims", () => {
    const first = makeStoredClaim();
    const second = makeStoredClaim({
      claim: { ...makeStoredClaim().claim, claim_id: "claim-test-002" },
    });

    saveClaims([first, second]);
    const loaded = loadClaims();

    expect(loaded).toHaveLength(2);
    expect(loaded[0].claimId).toBe("claim-test-001");
    expect(loaded[1].claimId).toBe("claim-test-002");
  });

  it("returns an empty list for missing or corrupt storage", () => {
    expect(loadClaims()).toEqual([]);

    localStorage.setItem(STORAGE_KEY, "{not json");
    expect(loadClaims()).toEqual([]);

    localStorage.setItem(STORAGE_KEY, JSON.stringify({ nope: true }));
    expect(loadClaims()).toEqual([]);
  });

  it("sorts claims by most recently updated", () => {
    const older = makeStoredClaim({
      claimId: "older",
      updatedAt: "2026-01-01T10:00:00+00:00",
    }) as StoredClaim;
    const newer = makeStoredClaim({
      claimId: "newer",
      updatedAt: "2026-02-01T10:00:00+00:00",
    }) as StoredClaim;

    expect(sortClaims([older, newer]).map((claim) => claim.claimId)).toEqual([
      "newer",
      "older",
    ]);
  });
});
