// /track/claims: claims of the purchase (ux-flows 5.5).
import { apiGet } from "../api.js";
import { CLAIM_STATUS, CLAIM_TYPE, badge, formatDate, labelOf, tagLink } from "../labels.js";
import { createStates, link, renderTable } from "../ui.js";
import { startTrackPage } from "./page.js";

if (startTrackPage()) {
  const states = createStates(document.getElementById("view"), {
    emptyImage: "claims",
    emptyMessage: "No has presentado reclamos para esta compra.",
  });

  async function load() {
    states.show("loading");
    try {
      const { data } = await apiGet("/tracking/claims");
      if (data.length === 0) {
        states.show("empty");
        return;
      }
      states.content.replaceChildren(
        renderTable(
          "Reclamos de tu compra",
          [
            { header: "N°", cell: (claim) => link(`/track/claims/view?id=${encodeURIComponent(claim.id)}`, String(claim.id)) },
            { header: "Maleta", cell: (claim) => tagLink(`/track/bag?id=${encodeURIComponent(claim.bag_id)}`, claim.bag_tag_code) },
            { header: "Tipo", cell: (claim) => labelOf(CLAIM_TYPE, claim.type) },
            { header: "Estado", cell: (claim) => badge(CLAIM_STATUS, claim.status) },
            { header: "Presentado", cell: (claim) => formatDate(claim.created_at) },
          ],
          data,
        ),
      );
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
