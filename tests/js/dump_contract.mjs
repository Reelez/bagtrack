// Prints the frontend copies of API enumerations and transitions as JSON.
import path from "node:path";
import { pathToFileURL } from "node:url";

const jsDir = path.resolve(import.meta.dirname, "../../app/static/js");
const load = (name) => import(pathToFileURL(path.join(jsDir, name)).href);
const labels = await load("labels.js");
const rules = await load("rules.js");

console.log(
  JSON.stringify({
    bagStatus: Object.keys(labels.BAG_STATUS),
    claimStatus: Object.keys(labels.CLAIM_STATUS),
    claimType: Object.keys(labels.CLAIM_TYPE),
    bagTransitions: rules.BAG_TRANSITIONS,
    claimTransitions: rules.CLAIM_TRANSITIONS,
  }),
);
