// Per-bag claim action shared by /track and /track/bag: an enabled link when the bag can
// be claimed, the open claim when there is one, and a disabled button with its reason otherwise.
import { claimEligibility } from "../rules.js";
import { h } from "../ui.js";

let counter = 0;

/** Returns the node with the claim action of one bag. */
export function renderClaimAction(bag) {
  const offer = claimEligibility(bag.status, bag.open_claim_id);
  const wrap = h("div", { class: "claim-action" });
  if (offer.state === "open") {
    wrap.append(
      h("a", {
        class: "button button-secondary",
        href: `/track/claims/view?id=${encodeURIComponent(offer.claimId)}`,
        text: `Ver reclamo N° ${offer.claimId}`,
      }),
      h("p", { class: "hint", text: "Ya tienes un reclamo abierto para esta maleta." }),
    );
  } else if (offer.state === "available") {
    wrap.append(
      h("a", {
        class: "button",
        href: `/track/claims/new?bag_id=${encodeURIComponent(bag.id)}`,
        text: offer.label,
      }),
    );
  } else {
    counter += 1;
    const reasonId = `claim-reason-${counter}`;
    // aria-disabled keeps the button focusable so keyboard and screen reader users reach the reason.
    const button = h("button", {
      type: "button",
      class: "button button-secondary",
      "aria-disabled": "true",
      "aria-describedby": reasonId,
      text: "Presentar reclamo",
    });
    button.addEventListener("click", (event) => event.preventDefault());
    wrap.append(button, h("p", { class: "hint claim-reason", id: reasonId, text: offer.reason }));
  }
  return wrap;
}
