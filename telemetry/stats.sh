#!/bin/sh
# Says how often khorne was installed and opened with which version. Needs to be signed in: npx wrangler login
set -eu
cd "$(dirname "$0")"
ask() { echo; echo "$1"; npx --yes wrangler@4 d1 execute khorne-ping "${WHERE:---remote}" --command "$2"; }
ask "All in all" "SELECT sum(new) AS installs, sum(1 - new) AS updates, sum(new AND day >= date('now', '-7 day')) AS installs_last_7_days FROM pings"
ask "By version" "SELECT version, sum(new) AS installs, sum(1 - new) AS updates FROM pings GROUP BY version ORDER BY max(rowid) DESC"
ask "By day" "SELECT day, sum(new) AS installs, sum(1 - new) AS updates FROM pings GROUP BY day ORDER BY day DESC LIMIT 30"
