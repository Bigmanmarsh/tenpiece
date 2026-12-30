#!/bin/sh
# Runs inside the Sprite: sh setup.sh SITE NAME [with|without HOME_SITE]
# Unpacks a new version beside the old one, installs what it needs, then swaps them over.
# People's plans live in ~/tenpiece-data and are never touched here, except on a road: a road is a copy of home,
# so the first thing it does is forget everybody's plans. It keeps only its own diary.
set -eu
cd "$HOME"; PY=${PY:-python3}; SITE=$1; NAME=$2; SIDE=${3:-}; HOME_SITE=${4:-}; APP=$HOME/tenpiece; DATA=$HOME/tenpiece-data; ENV=$HOME/tenpiece-venv
rm -rf "$APP.new"; mkdir -p "$APP.new"; tar -xzf "$HOME/tenpiece.tgz" -C "$APP.new"
[ -z "$SIDE" ] || { rm -rf "$DATA"; DATA=$HOME/tenpiece-diary; }
mkdir -p "$DATA"
find_python() { for p in "$ENV/bin/python" "$ENV/Scripts/python.exe"; do [ -x "$p" ] && echo "$p" && return; done; return 1; }
find_python >/dev/null || "$PY" -m venv "$ENV" || { rm -rf "$ENV"; sudo apt-get update -qq; sudo apt-get install -y -qq python3-venv; "$PY" -m venv "$ENV"; }
P=$(find_python) || { echo "Python could not be set up in $ENV" >&2; exit 1; }
"$P" -m pip install -q --disable-pip-version-check -r "$APP.new/requirements.txt"
# Keep any settings already on this machine (sign-in keys, the roads) and refresh only our own. A road keeps nothing but the key it shares with home
KEEP='.'; [ -z "$SIDE" ] || KEEP='^ROAD_KEY='
[ -f "$APP/.env" ] && grep -vE '^(SITE|DATA|SPRITES|SPRITE_NAME|SIDE|HOME_SITE)=' "$APP/.env" | grep -E "$KEEP" > "$APP.new/.env" || :
touch "$APP.new/.env"; chmod 600 "$APP.new/.env"
# Home makes this key once. The roads are copies of home, so they are born knowing it and it never has to be sent
grep -q '^ROAD_KEY=' "$APP.new/.env" || "$P" -c "import secrets; print('ROAD_KEY=' + secrets.token_hex(32))" | tr -d '\r' >> "$APP.new/.env"
where=$DATA; command -v cygpath >/dev/null 2>&1 && where=$(cygpath -m "$DATA")   # only when trying this out on Windows
printf 'SITE=%s\nDATA=%s\nSPRITES=on\nSPRITE_NAME=%s\n' "$SITE" "$where" "$NAME" >> "$APP.new/.env"
[ -z "$SIDE" ] || printf 'SIDE=%s\nHOME_SITE=%s\n' "$SIDE" "$HOME_SITE" >> "$APP.new/.env"
(cd "$APP.new" && "$P" -c "import sys; sys.path.insert(0, 'engine'); import agent, cloud, lives, picture; print('everything loads')")
rm -rf "$APP.old"; [ -d "$APP" ] && mv "$APP" "$APP.old"; mv "$APP.new" "$APP"; [ -z "$SIDE" ] || rm -rf "$APP.old"; rm -f "$HOME/tenpiece.tgz"
echo "ready: $NAME, $(cat "$APP/VERSION")"
