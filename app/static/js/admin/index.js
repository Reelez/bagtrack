// Entry point of the admin portal: routes by role. The page holds no data; the
// session lives in sessionStorage and the API enforces the role of every call.
import { getUser, hasSession, homeFor, loginPathFor, portalForRole } from "../auth.js";

const user = hasSession() ? getUser() : null;
if (!user) window.location.replace(loginPathFor("admin"));
else if (portalForRole(user.role) === "admin") window.location.replace(homeFor(user.role));
else window.location.replace("/");
