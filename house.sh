#!/bin/bash
# Several people on one machine: each has a separate house, with a separate folder, port, service, sign-in, key and conversations.
#   bash house.sh new <name> <domain> [settings COMM_…=…]   make a house and start it; domain localhost is for a trial
#   bash house.sh agent <name> "<Agent>" [panels.json] [language]   connect the person's agent: address and token go into a closed file
#   bash house.sh link <name>        a sign-in link for the person: 24 hours, once; a new one puts out the older one
#   bash house.sh check <name>       is everything alive
#   bash house.sh update <name>      the version of this package goes there; it comes back by itself if it does not start
#   bash house.sh rollback <name>    the previous version
#   bash house.sh close <name>       stop the house and close every sign-in; nothing is erased
#   bash house.sh list
# Houses live in ~/houses, or in COMM_HOUSES. The voice stays off until somebody types the key: ~/houses/<name>/kom key
set -euo pipefail
umask 077
OT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; DOMA="${COMM_HOUSES:-$HOME/houses}"; CH="${1:-}"; IM="${2:-}"
# settings of one house must not come to another from your shell: only what is written in the command counts
for v in $(compgen -e | grep -E '^(COMM|KOM)_' || true); do case "$v" in COMM_PYTHON|KOM_PYTHON) ;; *) unset "$v";; esac; done
stop() { echo "STOP $*" >&2; exit 1; }
[ "$CH" = list ] || [ -z "$CH" ] || [[ "$IM" =~ ^[a-z][a-z0-9-]{1,23}$ ]] || stop "the name of a house: 2 to 24 small Latin letters, digits and hyphens"
KU="$DOMA/$IM"; SL="communicator-$IM"
est() { [ -x "$KU/kom" ] && [ -f "$KU/.env" ] || stop "there is no house $IM in $DOMA"; }
ust() { local S; S="$(mktemp -d)"; cp -r "$OT/." "$S/"; rm -f "$S/.env" "$S/.installed"; local r=0; env "$@" bash "$S/install.sh" ${OTK:-} "$KU" || r=$?; rm -r "$S"; return $r; }      # from a clean copy: the settings of one house never reach another
case "$CH" in
new)
  D="${3:-}"; [ -n "$D" ] || stop "bash house.sh new <name> <domain>"; [ ! -e "$KU" ] || stop "the house $IM is already there: $KU"; shift 3
  for x in "$@"; do [[ "$x" =~ ^COMM_[A-Z_]+= ]] || stop "settings look like COMM_OWNER=Anna, not \"$x\""; case "$x" in COMM_DATA=*|COMM_SERVICE=*|COMM_DOMAIN=*) stop "${x%%=*} is chosen by house.sh itself";; esac; done
  [ "$D" = localhost ] || ! grep -lxF "COMM_DOMAIN=$D" "$DOMA"/*/.env 2>/dev/null | grep -q . || stop "another house already lives at $D"
  P="$(python3 - "$DOMA" <<'Q'
import glob, re, socket, sys
z = set()
for f in glob.glob(sys.argv[1] + "/*/.env"):      # a port promised to a house that is stopped now
    z |= {int(x) for x in re.findall(r"(?m)^COMM_PORT=(\d+)", open(f, errors="replace").read())}
for p in range(8800, 8990):
    s = socket.socket()
    try: s.bind(("127.0.0.1", p))
    except OSError: continue
    finally: s.close()
    if p not in z: print(p); break
Q
)"; [ -n "$P" ] || stop "no free port from 8800 to 8989"
  mkdir -p "$DOMA"; ust COMM_PORT="$P" COMM_UPDATE_CHECK=no "$@" COMM_DOMAIN="$D" COMM_SERVICE="$SL" || { [ -e "$KU/server.py" ] || rm -rf "$KU"; exit 1; }
  printf '\nHouse %s: %s, 127.0.0.1:%s, service %s\n' "$IM" "$D" "$P" "$SL"
  [ "$D" = localhost ] || printf 'Caddy:\n%s {\n    reverse_proxy 127.0.0.1:%s\n}\n' "$D" "$P"
  echo "Next: agent, then link";;
agent) est; A="${3:-}"; [ -n "$A" ] || stop "bash house.sh agent $IM \"<Agent>\" [panels.json] [language]"; "$KU/kom" add "$A" --file "$KU/agent-$(date +%Y%m%d-%H%M%S).env" ${4:+--panels "$4"} ${5:+--language "$5"};;
link) est; "$KU/kom" signin --hours 24;;
check) est; "$KU/kom" check;;
update) est; ust COMM_SERVICE="$SL";;
rollback) est; OTK=--rollback ust COMM_SERVICE="$SL";;
close) est; "$KU/kom" revoke; OTK=--remove ust COMM_SERVICE="$SL"; echo "The house $IM is closed, everything stays in $KU";;
list) for f in "$DOMA"/*/.env; do [ -f "$f" ] || continue; k="$(dirname "$f")"; echo "$(basename "$k")  $(sed -n 's/^COMM_DOMAIN=//p' "$f")  127.0.0.1:$(sed -n 's/^COMM_PORT=//p' "$f")  $(cat "$k/VERSION" 2>/dev/null)"; done;;
*) sed -n 2,12p "$0"; exit 2;;
esac
