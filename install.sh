#!/bin/bash
# bash install.sh [folder]             install or update (~/communicator, or where it was installed last time). Settings and data are not touched
# bash install.sh --rollback [folder]  bring back the previous version of the program; run again to return
# bash install.sh --remove [folder]    stop and remove the service; the program and the data stay
# No questions are asked. Settings come from .env: the one in the folder, or .env next to this file, or .env.example. What you put in front goes there, the first time and later:
#   COMM_DOMAIN=talk.example.com COMM_OWNER=Anna bash install.sh
# COMM_PYTHON=/path/python takes a ready python that has cryptography. No root, no system files.
set -euo pipefail
umask 077
OT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; CHTO=stavit
case "${1:-}" in --rollback) CHTO=otkat; shift;; --remove) CHTO=ubrat; shift;; -*) sed -n 2,8p "$0"; exit 2;; esac
stop() { echo "STOP $*" >&2; exit 1; }
ok() { echo "ok   $*"; }
[ "$(id -u)" != 0 ] || stop "it runs as an ordinary user, not root. On a new server make one and go on as that user:
  apt install -y python3-venv systemd dbus-user-session libpam-systemd
  adduser --disabled-password --gecos '' comm && loginctl enable-linger comm
  cp -r '$OT' /home/comm/mila-communicator && chown -R comm: /home/comm/mila-communicator
  su - comm -c 'cd mila-communicator && bash install.sh'"
KU="${1:-$(cat "$OT/.installed" 2>/dev/null || true)}"; KU="${KU:-$HOME/communicator}"
case "$KU" in *[!A-Za-z0-9/._-]*) stop "a space or an unusual character in the path $KU: choose a folder with a simple name";; esac
[ "$CHTO" = stavit ] || [ -d "$KU" ] || stop "there is no folder $KU"
mkdir -p "$KU"; KU="$(cd "$KU" && pwd)"
FAJLY="server.py vhod.py hran.py agenty.py nastrojki.py say.py wait.py zhdat.py kom.py rol.txt .env.example VERSION static skills"
PREZH="fajly.py dnevnik.py vstrecha.py TABLETKA.md"      # were in 1.3
METKA="Коммуникатор: настройки"
nasha() { { [ -f "$1/nastrojki.py" ] && grep -q "^\"\"\"$METKA" "$1/nastrojki.py"; } || { [ -f "$1/prezhnee/nastrojki.py" ] && grep -q "^\"\"\"$METKA" "$1/prezhnee/nastrojki.py"; }; }
if ! nasha "$KU"; then
  [ "$CHTO" = stavit ] || stop "$KU holds something else, not the Communicator"
  [ -z "$(ls -A "$KU" | grep -vxE 'venv|\.env' || true)" ] || stop "the folder $KU is not empty and holds something else. Nothing is touched. Choose another one: bash install.sh $HOME/communicator-voice"
fi
nastr() { { sed -n "s/^[[:space:]]*$1[[:space:]]*=[[:space:]]*//p" "$2" 2>/dev/null || true; } | tail -n 1 | sed "s/[[:space:]]*$//; s/^[\"']//; s/[\"']$//"; }

IST="$KU/.env"; [ -f "$IST" ] || IST="$OT/.env"
BYLA="$(nastr COMM_SERVICE "$IST")"; BYLA="${BYLA:-$(nastr KOM_SLUZHBA "$IST")}"
SL="${COMM_SERVICE:-${BYLA:-communicator}}"
[[ "$SL" =~ ^[a-z][a-z0-9-]{0,40}$ ]] || stop "the service name \"$SL\": small Latin letters, digits and hyphens"
[ ! -f "$KU/.env" ] || [ -z "$BYLA" ] || [ "$SL" = "$BYLA" ] || stop "the service $BYLA already runs from here. For another name: bash install.sh --remove $KU, then change COMM_SERVICE in $KU/.env"
YUN="$HOME/.config/systemd/user/$SL.service"
[ -n "${XDG_RUNTIME_DIR:-}" ] || [ ! -d "/run/user/$(id -u)" ] || export XDG_RUNTIME_DIR="/run/user/$(id -u)"
sluzhba() { command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1; }
yunit_nash() { grep -qxF "WorkingDirectory=$KU" "$YUN" 2>/dev/null; }
if [ -e "$YUN" ] || [ -L "$YUN" ]; then
  yunit_nash || stop "the service $SL already exists and is not from here ($YUN). Nothing is touched. Take another name: COMM_SERVICE=communicator-2 bash install.sh"
elif [ "$CHTO" = stavit ] && sluzhba && systemctl --user cat "$SL.service" >/dev/null 2>&1; then
  stop "the service $SL already exists in the system. Nothing is touched. Take another name: COMM_SERVICE=communicator-2 bash install.sh"
fi
zhiva() {      # does it answer
  local p i; p="$(nastr COMM_PORT "$KU/.env")"; p="${p:-$(nastr KOM_PORT "$KU/.env")}"; p="${p:-8787}"
  for i in $(seq 40); do "$PY" -c 'import sys,urllib.request as u; sys.exit(b"zhiva" not in u.build_opener(u.ProxyHandler({})).open("http://127.0.0.1:%s/health" % sys.argv[1], timeout=2).read())' "$p" 2>/dev/null && return 0; sleep .25; done; return 1
}
vernut() {      # the previous program is in prezhnee/, the present one goes there
  rm -rf "$KU/novoe"; mkdir -p "$KU/novoe"
  for f in $FAJLY $PREZH; do [ ! -e "$KU/$f" ] || mv "$KU/$f" "$KU/novoe/$f"; [ ! -e "$KU/prezhnee/$f" ] || mv "$KU/prezhnee/$f" "$KU/$f"; done
  rm -rf "$KU/prezhnee"; mv "$KU/novoe" "$KU/prezhnee"
}

if [ "$CHTO" = ubrat ]; then
  if [ -f "$YUN" ]; then
    if sluzhba; then systemctl --user disable --now "$SL" 2>/dev/null || true; fi
    rm -f "$YUN"; if sluzhba; then systemctl --user daemon-reload; fi
  fi
  ok "the service $SL is removed. The program and the data stay in $KU"; exit 0
fi
if [ "$CHTO" = otkat ]; then
  [ -f "$KU/prezhnee/server.py" ] || stop "there is no previous version"
  PY="$(sed -n 's/^exec "\([^"]*\)".*/\1/p' "$KU/kom")"; vernut
  if sluzhba && [ -f "$YUN" ]; then systemctl --user restart "$SL"; zhiva || stop "the previous version is in place but does not answer: journalctl --user -u $SL"; fi
  ok "the previous version is in place: $(cat "$KU/VERSION" 2>/dev/null || echo 1.3). Run it again to return"; exit 0
fi

[ "$OT" != "$KU" ] || stop "unpack the program into another folder, not into $KU"
command -v python3 >/dev/null || stop "python3 is missing: install Python 3.9 or newer"
python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' || stop "Python 3.9 or newer is needed, here is $(python3 -V)"
ok "$(python3 -V)"
for f in $FAJLY; do [ -e "$OT/$f" ] || stop "$f is missing in the package"; done
if [ -f "$KU/dnevnik.py" ] && [ "${COMM_FROM_13:-}" != yes ]; then
  stop "version 1.3 lives in $KU. This version has several agents and a new menu, but no video diary, no meetings and no files from the agent. Your sign-in and the voice key stay. To go on: COMM_FROM_13=yes bash install.sh $KU. Back: bash install.sh --rollback $KU"
fi

# the library cryptography: the given python, the system one, or our own venv
est() { "$1" -c 'from cryptography.hazmat.primitives.asymmetric import ec' >/dev/null 2>&1; }      # it must work, not only be there
VP="$KU/venv/bin/python"
if [ -n "${COMM_PYTHON:-${KOM_PYTHON:-}}" ]; then PY="${COMM_PYTHON:-$KOM_PYTHON}"; est "$PY" || stop "there is no cryptography in $PY"
elif est "$VP"; then PY="$VP"
elif [ -f "$KU/kom" ] && STAR="$(sed -n 's/^exec "\([^"]*\)".*/\1/p' "$KU/kom")" && [ -n "$STAR" ] && est "$STAR"; then PY="$STAR"
elif est python3; then PY=python3
else
  echo "...  installing the library cryptography into $KU/venv"
  B='cryptography>=42'; ZH="$KU/venv/install.log"
  python3 -m venv --clear "$KU/venv" >/dev/null 2>&1 || python3 -m venv --clear --without-pip "$KU/venv" >/dev/null 2>&1 || true
  if [ -x "$VP" ]; then
    { "$VP" -m pip install --disable-pip-version-check "$B" || python3 -m pip --python "$VP" install --disable-pip-version-check "$B" || { command -v uv && uv pip install --python "$VP" "$B"; }; } >"$ZH" 2>&1 || true
  fi
  est "$VP" || stop "cryptography did not install$([ ! -f "$ZH" ] || echo " (details: $ZH)"). Install uv or pip for your user and run again; or take a python that already has it: COMM_PYTHON=/path/bin/python bash install.sh; or ask for the system package python3-cryptography"
  PY="$VP"
fi
PY="$(command -v "$PY")"; case "$PY" in /*) ;; *) PY="$PWD/$PY";; esac
case "$PY" in *[!A-Za-z0-9/._+-]*) stop "a space or an unusual character in the path to python: $PY";; esac
ok "cryptography: $PY"

# settings are checked before anything is replaced
NE="$KU/.env"
if [ ! -f "$NE" ]; then
  SHABLON="$OT/.env.example"; [ ! -f "$OT/.env" ] || SHABLON="$OT/.env"
  "$PY" - "$SHABLON" "$NE" "$SL" <<'P'
import os, re, sys
t = open(sys.argv[1], encoding="utf-8").read(); d = {k: v for k, v in os.environ.items() if k.startswith("COMM_") and k not in ("COMM_PYTHON", "COMM_FROM_13")}; d["COMM_SERVICE"] = sys.argv[3]
for k, v in d.items():
    if "\n" in v: sys.exit(f"STOP {k}: one line only")
    t, n = re.subn(rf"(?m)^{re.escape(k)}=.*$", lambda _: f"{k}={v}", t)
    if not n: t = t.rstrip("\n") + f"\n{k}={v}\n"
open(sys.argv[2], "w", encoding="utf-8").write(t)
P
  NOVYJ=1
else      # it is here already: what you put in front changes these lines, the rest stays
  IZM="$("$PY" - "$NE" "$OT" <<'P'
import os, re, sys
sys.path.insert(0, sys.argv[2])
import nastrojki as N
p = sys.argv[1]; s = open(p, encoding="utf-8").read(); star = {v: k for k, v in N.PO_ANGL.items()}; L = s.splitlines(); r = []
for k, v in sorted(os.environ.items()):
    if not k.startswith("COMM_") or k in ("COMM_PYTHON", "COMM_FROM_13", "COMM_HOUSES", "COMM_SERVICE"): continue
    if "\n" in v: sys.exit(f"STOP {k}: one line only")
    gde = [i for i, x in enumerate(L) if re.match(rf"\s*({k}|{star.get(k, k)})\s*=", x)]
    if gde and L[gde[-1]].split("=", 1)[1].strip().strip("\"'") == v or not gde and not v: continue
    if k == "COMM_DATA": sys.exit("STOP COMM_DATA: conversations and the sign-in already live in another place. Stop the service, move that folder, then change the line COMM_DATA in " + p)
    if gde: L[gde[-1]] = f"{k}={v}"; L = [x for i, x in enumerate(L) if i not in gde[:-1]]      # in its own place, next to its explanation
    else: L.append(f"{k}={v}")
    r.append(k)
t = "\n".join(L) + "\n"
if r:
    f = os.open(p + ".prezhnij", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600); os.write(f, s.encode()); os.close(f); open(p, "w", encoding="utf-8").write(t)
print(" ".join(r))
P
)" || exit 1
fi
env_nazad() { [ -z "${IZM:-}" ] || [ ! -f "$NE.prezhnij" ] || mv "$NE.prezhnij" "$NE"; }
chmod 600 "$NE"
if ! O="$(env -u COMM_DOMAIN -u COMM_PORT -u COMM_DATA KOM_ENV="$NE" "$PY" -B - "$OT" <<'P'
import sys
sys.path.insert(0, sys.argv[1])
import nastrojki as N
b = N.beda()
print("; ".join(b)); sys.exit(bool(b))
P
)"; then
  [ -z "${NOVYJ:-}" ] || rm -f "$NE"
  env_nazad
  stop "settings: $O. Nothing is replaced"
fi
ok "settings: $NE${IZM:+ (changed: $IZM)}"

OBN=; if [ -f "$KU/server.py" ]; then OBN=1; rm -rf "$KU/prezhnee"; mkdir "$KU/prezhnee"; for f in $FAJLY $PREZH; do [ ! -e "$KU/$f" ] || mv "$KU/$f" "$KU/prezhnee/$f"; done; fi
for f in $FAJLY; do cp -r "$OT/$f" "$KU/$f"; done; find "$KU/static" "$KU/skills" -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$KU/dannye"; chmod 700 "$KU" "$KU/dannye"
printf '#!/bin/bash\nexec "%s" -B "%s/kom.py" "$@"\n' "$PY" "$KU" > "$KU/kom"; chmod 700 "$KU/kom"
printf '%s\n' "$KU" > "$OT/.installed" 2>/dev/null || true
ok "program $(cat "$KU/VERSION") is in $KU"

if sluzhba; then
  mkdir -p "$(dirname "$YUN")"
  # no PrivateTmp: in user services it needs namespaces that a system may forbid, and the program does not write to /tmp
  cat > "$YUN" <<U
[Unit]
Description=Mila Communicator ($KU)

[Service]
WorkingDirectory=$KU
ExecStart=$PY -B $KU/server.py
Restart=on-failure
RestartSec=5
NoNewPrivileges=yes
MemoryMax=512M
TasksMax=256

[Install]
WantedBy=default.target
U
  systemctl --user daemon-reload; systemctl --user enable --quiet "$SL"; systemctl --user restart "$SL"
  if zhiva; then ok "the service $SL answers"
  elif [ -n "$OBN" ]; then vernut; rm -rf "$KU/prezhnee"; env_nazad; systemctl --user restart "$SL" || true; zhiva && stop "the new version did not answer. The previous one is back with its settings and works. Details: journalctl --user -u $SL" || stop "the new version did not answer, the previous one is back but does not answer either: journalctl --user -u $SL"
  else stop "the service $SL does not answer: journalctl --user -u $SL -n 20. A taken port is the usual reason: change COMM_PORT in $NE and run again"; fi
  [ "$(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null)" = yes ] && ok "it stays alive when you log out" || echo "FIX  the service stops when you log out. To keep it: loginctl enable-linger $(id -un)"
else
  echo "FIX  there is no systemd for your user here. Start it by hand: cd $KU && $PY server.py"
fi
rm -f "$NE.prezhnij"
case " ${IZM:-} " in *" COMM_DOMAIN "*|*" COMM_PORT "*) echo "note the address is different now. A passkey belongs to its address, so make a new sign-in: $KU/kom signin";; esac
echo
[ -n "$OBN" ] || printf 'Next, in %s:\n  ./kom key      the voice key (without it writing works)\n  ./kom signin   your sign-in link\n  ./kom check    is everything alive\n' "$KU"
