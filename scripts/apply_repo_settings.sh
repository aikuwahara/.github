#!/usr/bin/env bash
# リポジトリの設定(保護ルール・マージ方法・Actions の権限・Dependabot のセキュリティ更新)を規約どおりに揃える
#
# 使い方: [REQUIRED_CHECKS="名前1,名前2"] [APPLY=1] scripts/apply_repo_settings.sh <owner/repo> [--two-stage] [--private] [--version-tags]
#   既定は dry-run(実行内容を表示するだけ)。反映するときは先頭に APPLY=1 を付ける
#   --two-stage      develop→main の2段構成。develop(スクワッシュとマージコミット)と main(マージコミットだけ)を別々の
#                    ruleset で保護し、マージ後のブランチ自動削除を使わない。既定ブランチが develop になっていなければ止まる
#   --private        private リポジトリ。Free プランでは ruleset と fork PR の承認設定を使えないので省く
#   --version-tags   v* タグの付け替えと削除を禁止する ruleset も入れる(aikuwahara/.github 用)
#   REQUIRED_CHECKS  必須チェック名(カンマ区切り)。既定(conventions / check, ci / test)に足すのではなく置き換える。
#                    aikuwahara/.github では必ず付ける(コマンドは CLAUDE.md)
# APPLY=1 のときは、何かを変える前に既定ブランチ・公開範囲・ruleset の一覧を読み、2段構成かどうかや --private が実際と
# 合わないとき、既存の ruleset の必須チェックが REQUIRED_CHECKS なしで既定に置き換わるときは止まる。
# 途中で失敗したら、ここまでに変えたものを表示する(同じコマンドをもう一度実行すれば揃う)。
# 変える順番は ruleset → マージ方法 → Actions → Dependabot → fork PR の承認(ruleset を先にして、保護のない時間を短くする)
# 注意: 必須チェック名は、初回のPRで実際のチェック名を確認してから登録すること
set -euo pipefail

usage="usage: [REQUIRED_CHECKS=...] [APPLY=1] apply_repo_settings.sh <owner/repo> [--two-stage] [--private] [--version-tags]"
repo="${1:?$usage}"
shift
case "$repo" in */*) ;; *) echo "リポジトリは <owner>/<name> の形で指定してください: $repo" >&2; exit 2 ;; esac
two_stage=0 private=0 version_tags=0
for opt in "$@"; do
  case "$opt" in
    --two-stage) two_stage=1 ;;
    --private) private=1 ;;
    --version-tags) version_tags=1 ;;
    *) echo "不明なオプション: $opt ($usage)" >&2; exit 2 ;;
  esac
done
apply="${APPLY:-0}"
here="$(cd "$(dirname "$0")/.." && pwd)"
run() { if [ "$apply" = 1 ]; then "$@" >/dev/null; echo "変えました: $5"; changed="$changed $5"; else printf '[dry-run]'; printf ' %q' "$@"; echo; fi; }  # $5: 変える先

# 0. 何かを変える前に、REQUIRED_CHECKS を確かめ、ruleset の JSON を作る(ここで止まっても何も変わらない)
#    REQUIRED_CHECKS が空やカンマ・空白だけなら止める。付けなければ既定を使い、その名前を表示する
if [ -n "${REQUIRED_CHECKS+x}" ]; then checks_given=1; else checks_given=0; fi
if [ "$(printf '%s' "$repo" | tr '[:upper:]' '[:lower:]')" = aikuwahara/.github ] && { [ "$checks_given" = 0 ] || [ "$version_tags" = 0 ]; }; then
  echo "aikuwahara/.github には、CLAUDE.md の「このリポジトリ固有の決まり」にあるコマンド(REQUIRED_CHECKS と --version-tags 付き)で実行してください。既定の必須チェック(conventions / check, ci / test)はこのリポジトリにありません" >&2
  exit 2
fi
tmpdir="$(mktemp -d)"
changed=""  # ここまでに変えたもの(途中で失敗したときに表示する)
on_exit() {
  local st=$?
  rm -rf "$tmpdir"
  if [ "$st" -ne 0 ] && [ -n "$changed" ]; then
    echo "途中で止まりました。ここまでに変えたもの:$changed。原因を直して同じコマンドをもう一度実行すれば揃います(ruleset は名前で探して更新するので、重複しません)" >&2
  fi
}
trap on_exit EXIT
python3 -I - "$here/rulesets/default-branch.json" "$here/rulesets/version-tags.json" "$tmpdir" \
  "$two_stage" "$version_tags" "$checks_given" "${REQUIRED_CHECKS:-}" <<'PY'
import copy, json, sys, unicodedata
src, tags, out, two_stage, version_tags, given, checks = sys.argv[1:8]
d = json.load(open(src, encoding="utf-8"))
rule = next(r for r in d["rules"] if r["type"] == "required_status_checks")
if given == "1":
    # 前後の空白(全角の空白や CR も)を除き、重複は1つにする
    names = list(dict.fromkeys(c.strip() for c in checks.split(",") if c.strip()))
    if not names:
        print('REQUIRED_CHECKS にチェック名がありません(例: REQUIRED_CHECKS="conventions / check,ci / test"。aikuwahara/.github は CLAUDE.md のコマンドを使う)', file=sys.stderr)
        sys.exit(2)
    bad = [c for c in names if "，" in c or "、" in c or any(unicodedata.category(ch) in ("Cc", "Cf") for ch in c)]
    if bad:
        print("REQUIRED_CHECKS のチェック名に、制御文字か全角の区切り(「，」「、」)が入っています(区切りは半角のカンマ): " + repr(bad), file=sys.stderr)
        sys.exit(2)
    rule["parameters"]["required_status_checks"] = [{"context": c, "integration_id": 15368} for c in names]
names = [c["context"] for c in rule["parameters"]["required_status_checks"]]
print(f"note: 必須チェック({len(names)}件): " + ", ".join(names) + ("" if given == "1" else "(既定。REQUIRED_CHECKS で置き換えられる)"), file=sys.stderr)
open(f"{out}/checks", "w", encoding="utf-8").write(",".join(names))
rulesets = [d]
if two_stage == "1":
    m = copy.deepcopy(d)
    m["name"], m["conditions"]["ref_name"]["include"] = "protect-main", ["refs/heads/main"]
    for r in m["rules"]:
        if r["type"] == "pull_request":
            r["parameters"]["allowed_merge_methods"] = ["merge"]
    d["name"], d["conditions"]["ref_name"]["include"] = "protect-develop", ["refs/heads/develop"]
    rulesets = [m, d]  # main 用を先に入れる(移行の途中で main が保護されない時間を短くするため)
if version_tags == "1":
    rulesets.append(json.load(open(tags, encoding="utf-8")))
with open(f"{out}/list", "w", encoding="utf-8") as f:
    for r in rulesets:
        path = f"{out}/{r['name']}.json"
        with open(path, "w", encoding="utf-8") as g:
            json.dump(r, g, ensure_ascii=False, indent=2)
        f.write(f"{path}\t{r['name']}\n")
PY

# 1. 既定ブランチと ruleset の一覧を読み、2段構成かどうかが指定と合うかを確かめる(読むだけ)
#    2段構成では、先に既定ブランチを develop にしておく(Dependabot のセキュリティ更新と、PRの既定の向き先が既定ブランチになるため)
existing=""
ruleset_id() { printf '%s\n' "$existing" | awk -F'\t' -v n="$1" '$1 == n { print $2 }'; }
if [ "$apply" = 1 ]; then
  info="$(gh api "repos/$repo" --jq '"\(.default_branch)\t\(.private)"')"
  IFS=$'\t' read -r default_branch is_private <<<"$info"
  if [ "$is_private" = false ] && [ "$private" = 1 ]; then
    echo "public のリポジトリです。--private を外して実行してください(ruleset と fork PR の承認設定が入ります)。何も変えていません" >&2
    exit 2
  fi
  if [ "$is_private" = true ] && [ "$private" = 0 ]; then
    echo "private のリポジトリです。--private を付けて実行してください。何も変えていません" >&2
    exit 2
  fi
  if [ "$private" = 0 ]; then
    existing="$(gh api "repos/$repo/rulesets" --jq '.[] | "\(.name)\t\(.id)"')"
  fi
  if [ "$two_stage" = 1 ] && [ "$default_branch" != develop ]; then
    echo "2段構成では、先に main から develop を作り、既定ブランチを develop にしてから実行してください(今の既定ブランチ: $default_branch)。protect-main がすでにあるリポジトリは、README の「1段構成から2段構成への移行」の手順で移してください。何も変えていません" >&2
    exit 2
  fi
  if [ "$two_stage" = 0 ] && { [ "$default_branch" = develop ] || [ -n "$(ruleset_id protect-develop)" ]; }; then
    echo "2段構成のリポジトリです(既定ブランチ: $default_branch)。--two-stage を付けて実行してください。何も変えていません" >&2
    exit 2
  fi
  # 既存の ruleset の必須チェックが、REQUIRED_CHECKS なしで黙って既定に置き換わらないようにする
  new_checks="$(cat "$tmpdir/checks")"
  for name in protect-main protect-develop; do
    id="$(ruleset_id "$name")"
    [ -n "$id" ] || continue
    cur="$(gh api "repos/$repo/rulesets/$id" --jq '[.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context] | join(",")')"
    [ "$cur" = "$new_checks" ] && continue
    if [ "$checks_given" = 0 ]; then
      echo "ruleset「$name」の今の必須チェック($cur)が、既定($new_checks)に置き換わります。今のままにするなら REQUIRED_CHECKS=\"$cur\" を付けてください。何も変えていません" >&2
      exit 2
    fi
    echo "note: ruleset「$name」の必須チェックを変えます: $cur → $new_checks" >&2
  done
elif [ "$two_stage" = 1 ]; then
  echo "note: 2段構成。APPLY=1 のときは、既定ブランチが develop であることを確かめてから反映します" >&2
else
  echo "note: APPLY=1 のときは、既定ブランチと ruleset の一覧を確かめ、2段構成のリポジトリなら何も変えずに止まります" >&2
fi

# 2. ruleset(public だけ): 既定ブランチを保護する。2段構成では main(リリースPRのマージコミットだけ)と develop(スクワッシュと
#    マージコミット)を別々の ruleset で保護する。同じ名前の ruleset があれば更新する(有効に戻る)
apply_ruleset() {
  local file="$1" name="$2" id
  if [ "$apply" != 1 ]; then
    echo "[dry-run] ruleset「$name」を作成する(同じ名前があれば更新する):"
    cat "$file"
    echo
    return
  fi
  id="$(ruleset_id "$name")"
  if [ -n "$id" ]; then
    gh api -X PUT "repos/$repo/rulesets/$id" --input "$file" >/dev/null
    changed="$changed ruleset「$name」"
    echo "ruleset を更新しました: $name ($id)"
  else
    gh api -X POST "repos/$repo/rulesets" --input "$file" >/dev/null
    changed="$changed ruleset「$name」"
    echo "ruleset を作成しました: $name"
  fi
}
if [ "$private" = 0 ]; then
  while IFS=$'\t' read -r -u 3 file name; do
    apply_ruleset "$file" "$name"
  done 3< "$tmpdir/list"
fi

# 3. マージ方法: 通常はスクワッシュ(件名=PRタイトル、本文は空)。統合PRとリリースPRだけマージコミット。リベースは使わない
delete_branch=true
if [ "$two_stage" = 1 ]; then delete_branch=false; fi  # develop を自動で消さないため
run gh api -X PATCH "repos/$repo" \
  -F allow_squash_merge=true -F allow_merge_commit=true -F allow_rebase_merge=false \
  -f squash_merge_commit_title=PR_TITLE -f squash_merge_commit_message=BLANK \
  -f merge_commit_title=PR_TITLE -f merge_commit_message=BLANK \
  -F delete_branch_on_merge="$delete_branch" -F allow_auto_merge=false

# 4. Actions: GITHUB_TOKEN は既定で読み取りだけにし、Actions にPRを承認させない
run gh api -X PUT "repos/$repo/actions/permissions/workflow" \
  -f default_workflow_permissions=read -F can_approve_pull_request_reviews=false

# 5. Dependabot のアラートとセキュリティ更新を有効にする(セキュリティ更新は cooldown を待たない)
run gh api -X PUT "repos/$repo/vulnerability-alerts"
run gh api -X PUT "repos/$repo/automated-security-fixes"

if [ "$private" = 1 ]; then
  echo "note: private リポジトリ(Free プラン)では ruleset と fork PR の承認設定を使えないため省きました。マージ前に、オーナーがチェックの結果を確かめてください" >&2
  exit 0
fi

# 6. 外部の人(fork)からのPRは、ワークフローを動かす前に毎回オーナーの承認を必要にする
run gh api -X PUT "repos/$repo/actions/permissions/fork-pr-contributor-approval" \
  -f approval_policy=all_external_contributors
