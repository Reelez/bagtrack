// Landing page of the public portal: a valid session goes straight to its home.
import { getUser, hasSession, homeFor } from "./auth.js";

if (hasSession()) window.location.replace(homeFor(getUser().role));
