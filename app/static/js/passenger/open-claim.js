import { apiGet } from "../api.js";
import { OPEN_CLAIM_STATUSES } from "../rules.js";

/**
 * Finds the open claim of a bag. GET /claims has no bag_id filter (gap B1), so
 * the passenger's claims are filtered on the client. Returns null when none or
 * when the lookup fails (the server still enforces BR-06).
 */
export async function findOpenClaim(bagId) {
  try {
    const { data } = await apiGet("/claims?limit=200");
    return (
      data.find((claim) => claim.bag_id === bagId && OPEN_CLAIM_STATUSES.includes(claim.status)) || null
    );
  } catch {
    return null;
  }
}
