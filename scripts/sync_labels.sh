#!/usr/bin/env bash
# labels.json のラベルを指定リポジトリに作成・更新する(既存のほかのラベルは消さない)
# 使い方: scripts/sync_labels.sh <owner/repo>            … 実行内容を表示するだけ(dry-run)
#         APPLY=1 scripts/sync_labels.sh <owner/repo>    … 実際に反映する
set -euo pipefail
repo="${1:?usage: sync_labels.sh <owner/repo>}"
case "$repo" in */*) ;; *) echo "リポジトリは <owner>/<name> の形で指定してください: $repo" >&2; exit 2 ;; esac
here="$(cd "$(dirname "$0")/.." && pwd)"
python3 -I -c 'import json, sys
for l in json.load(open(sys.argv[1], encoding="utf-8")):
    print("\t".join((l["name"], l["color"], l["description"])))' "$here/labels.json" |
while IFS=$'\t' read -r name color desc; do
  if [ "${APPLY:-0}" = 1 ]; then
    gh label create "$name" --repo "$repo" --color "$color" --description "$desc" --force
  else
    # 説明は %q にしない(macOS 標準の bash 3.2 では日本語が読めない表示になる)
    printf '[dry-run] gh label create %q --repo %q --color %q --description "%s" --force\n' "$name" "$repo" "$color" "$desc"
  fi
done
