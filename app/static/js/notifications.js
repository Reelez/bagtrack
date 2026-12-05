import { apiGet, buildQuery } from "./api.js";
import { detailPath } from "./auth.js";
import { formatDateTime } from "./labels.js";
import { startPage } from "./layout.js";
import { createPager, createStates, h, link } from "./ui.js";

const LIMIT = 50;

const user = startPage(["passenger", "agent", "supervisor"]);
if (user) {
  const states = createStates(document.getElementById("view"), { emptyMessage: "No tienes notificaciones." });
  const pager = createPager(LIMIT, () => load());

  function renderItem(item) {
    const unread = item.read_at === null;
    const links = [];
    if (item.related_bag_id !== null) links.push(link(detailPath(user.role, "bag", item.related_bag_id), "Ver maleta"));
    if (item.related_claim_id !== null) {
      links.push(link(detailPath(user.role, "claim", item.related_claim_id), "Ver reclamo"));
    }
    return h(
      "li",
      { class: unread ? "notification unread" : "notification" },
      h(
        "p",
        { class: "notification-title" },
        unread ? h("span", { class: "unread-mark", text: "No leída" }) : null,
        unread ? " " : null,
        h("strong", { text: item.subject }),
        " ",
        h("span", { class: "muted", text: formatDateTime(item.created_at) }),
      ),
      h("p", { class: "preserve", text: item.body }),
      links.length ? h("p", {}, links.flatMap((anchor, index) => (index ? [" ", anchor] : [anchor]))) : null,
    );
  }

  async function load() {
    states.show("loading");
    try {
      const { data } = await apiGet(`/notifications${buildQuery({ limit: LIMIT, offset: pager.offset })}`);
      if (data.length === 0 && pager.offset === 0) {
        states.show("empty");
        return;
      }
      states.content.replaceChildren(h("ul", { class: "notification-list" }, data.map(renderItem)), pager.node);
      pager.update(data.length);
      states.show("content");
    } catch (err) {
      states.fail(err);
    }
  }

  states.onRetry(load);
  load();
}
