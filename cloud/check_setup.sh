#!/usr/bin/env bash
set -euo pipefail
tag="v$(cat VERSION)"
[[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]
host=https://clipmini-updates.amberlynnlester058.workers.dev
name="Qingyan-$tag-Setup.exe"
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
cd "$temp"
curl -fsSL --retry 3 "https://github.com/YNZYF/clipmini/releases/download/$tag/$name" -o "$name"
sha256sum "$name"
for path in download "$tag/setup.exe"; do
  curl -fsS --retry 3 -D headers "$host/$path" -o mirror
  grep -i '^content-disposition:' headers | grep -F "$name"
  cmp "$name" mirror
  echo "Verified $path $(stat -c %s mirror) bytes"
done
curl -fsS --retry 3 "$host/latest" -o latest.json
python -c 'import json,sys; d=json.load(open("latest.json")); assert d["tag_name"]==sys.argv[1] and d["assets"][0]["name"]=="clipmini.exe"' "$tag"
