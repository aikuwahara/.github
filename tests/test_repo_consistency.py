#!/usr/bin/env python3
"""ラベル・保護ルール・リリースノートの設定・スクリプトが、規約チェックと食い違っていないかのテスト。

実行: python3 -I tests/test_repo_consistency.py(リポジトリの直下で)
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GITHUB_ACTIONS_APP_ID = 15368
failures = []


def read(path):
    return open(os.path.join(ROOT, path), encoding="utf-8").read()


def check(ok, message):
    print(f"{'PASS' if ok else 'FAIL'}  {message}")
    if not ok:
        failures.append(message)


def script_dry_run(*args, env=None):
    p = subprocess.run(["bash", os.path.join(ROOT, args[0]), *args[1:]], capture_output=True, text=True,
                       env={"PATH": os.environ.get("PATH", ""), **(env or {})})
    return p.returncode, p.stdout + p.stderr


# 本物の gh の代わりに、呼び出しを記録して決まった答えだけを返す偽物(GitHub には何も送らない)。
# 読む呼び出しは、スクリプトが使う --jq の式と完全に一致するときだけ答え、知らない式なら失敗する
FAKE_GH = r"""
import os, sys
args = sys.argv[1:]
line = " ".join(args)
with open(os.environ["FAKE_GH_LOG"], "a", encoding="utf-8") as f:
    f.write(line + "\n")
if os.environ.get("FAKE_FAIL_ON") and os.environ["FAKE_FAIL_ON"] in line:
    sys.exit(1)  # 失敗する呼び出し
if "--jq" in args:
    q = args[args.index("--jq") + 1]
    target = args[1]
    existing = dict(p.split("=") for p in filter(None, os.environ.get("FAKE_EXISTING", "").split(",")))
    checks = dict(p.split("=", 1) for p in filter(None, os.environ.get("FAKE_CHECKS", "").split(";")))
    if q == '"\\(.default_branch)\\t\\(.private)"':
        print(os.environ["FAKE_DEFAULT_BRANCH"] + "\t" + os.environ.get("FAKE_PRIVATE", "false"))
    elif q == '.[] | "\\(.name)\\t\\(.id)"' and target.endswith("/rulesets"):
        for name, rid in existing.items():
            print(name + "\t" + rid)
    elif q == '[.rules[] | select(.type == "required_status_checks") | .parameters.required_status_checks[].context] | join(",")':
        print(checks.get(target.rsplit("/", 1)[1], "conventions / check,ci / test"))
    else:
        print("fake gh: unknown --jq " + q, file=sys.stderr)
        sys.exit(1)
"""


def script_with_fake_gh(*args, default_branch="main", existing="", fail_on="", private="false", checks="", env=None):
    """APPLY=1 で、偽の gh を使って実行する。戻り値は (終了コード, 出力, gh の呼び出しの一覧)"""
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, "calls")
        with open(os.path.join(d, "fake_gh.py"), "w", encoding="utf-8") as f:
            f.write(FAKE_GH)
        with open(os.path.join(d, "gh"), "w", encoding="utf-8") as f:
            f.write('#!/usr/bin/env bash\nexec python3 -I "$(dirname "$0")/fake_gh.py" "$@"\n')
        os.chmod(os.path.join(d, "gh"), 0o755)
        full = {"PATH": d + os.pathsep + os.environ.get("PATH", ""), "APPLY": "1", "FAKE_GH_LOG": log,
                "FAKE_DEFAULT_BRANCH": default_branch, "FAKE_EXISTING": existing, "FAKE_FAIL_ON": fail_on,
                "FAKE_PRIVATE": private, "FAKE_CHECKS": checks,
                "GH_HOST": "github.invalid", **(env or {})}  # GH_HOST: 万一本物が動いてもつながらない
        p = subprocess.run(["bash", os.path.join(ROOT, args[0]), *args[1:]], capture_output=True, text=True, env=full)
        calls = open(log, encoding="utf-8").read().splitlines() if os.path.exists(log) else []
        return p.returncode, p.stdout + p.stderr, calls


def writes(calls):
    """gh の呼び出しのうち、何かを変えうるもの(GET 以外。gh api は -f/-F/--input があると POST になる)と label create"""
    out = []
    for c in calls:
        a = c.split()
        method = next((a[i + 1] for i, x in enumerate(a[:-1]) if x in ("-X", "--method")), None)
        if c.startswith("label ") or (method or "GET").upper() != "GET" or any(
                x in ("-f", "-F", "--field", "--raw-field", "--input") for x in a):
            out.append(c)
    return out


def workflow_jobs(path):
    """ワークフローの jobs: の下のジョブを {id, name, uses} の並びで返す(このリポジトリの書き方に限った簡易な読み方)"""
    lines = read(path).splitlines()
    jobs = []
    for line in lines[lines.index("jobs:") + 1:]:
        if line and not line.startswith(" "):
            break
        m = re.match(r"  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            jobs.append({"id": m.group(1), "name": None, "uses": None})
            continue
        m = re.match(r"    (name|uses|strategy):\s*(.*?)\s*$", line)
        if m and jobs:
            jobs[-1][m.group(1)] = m.group(2).strip("'\"")
    return jobs


def check_names(path):
    """ワークフローが報告するチェックの名前(再利用ワークフローを呼ぶジョブは「呼ぶ側 / 呼ばれる側」)。
    matrix のジョブは名前に値が付くので、照合で必ず食い違うように印を付ける"""
    def label(j):
        return (j["name"] or j["id"]) + (" (matrix)" if "strategy" in j else "")

    names = []
    for j in workflow_jobs(path):
        if j["uses"]:
            local = re.fullmatch(r"\./(\.github/workflows/[\w.-]+\.ya?ml)", j["uses"])
            names += [f"{label(j)} / {label(c)}" for c in workflow_jobs(local.group(1))]
        else:
            names.append(label(j))
    return names


def dry_run_rulesets(out):
    """dry-run の出力から、ruleset の名前ごとに {対象のブランチ, マージ方法, 必須チェック} を取り出す"""
    found = {}
    for m in re.finditer(r"^\[dry-run\] ruleset「([^」]+)」.*\n", out, re.M):
        r = json.JSONDecoder().raw_decode(out, m.end())[0]
        params = {x["type"]: x.get("parameters", {}) for x in r.get("rules", [])}
        found[m.group(1)] = {
            "include": r.get("conditions", {}).get("ref_name", {}).get("include"),
            "methods": params.get("pull_request", {}).get("allowed_merge_methods"),
            "checks": [c["context"] for c in params.get("required_status_checks", {}).get("required_status_checks", [])],
        }
    return found


wf = read(".github/workflows/pr-conventions.yml")
types = re.findall(r'"([a-z]+)"', re.search(r"TYPES = \((.*?)\)", wf).group(1))
sizes = sorted(set(re.findall(r'"(size/[A-Z]+)"', wf)))

# ラベル
labels = json.loads(read("labels.json"))
names = [l["name"] for l in labels]
check(len(names) == len(set(names)), "labels.json に同じ名前のラベルがない")
check(all(re.fullmatch(r"[0-9a-f]{6}", l["color"]) for l in labels), "labels.json の色はすべて6桁の16進数")
check(all(l["description"] and len(l["description"]) <= 100 for l in labels), "labels.json の説明は1〜100字")
missing = [n for n in types + sizes + ["dependencies", "integration", "needs-decision", "skip-changelog"] if n not in names]
check(not missing, f"検査スクリプトと規約が使うラベルがすべて labels.json にある(不足: {missing})")

# 保護ルール
rs = json.loads(read("rulesets/default-branch.json"))
rules = {r["type"]: r.get("parameters", {}) for r in rs["rules"]}
check(rs["target"] == "branch" and rs["enforcement"] == "active", "既定ブランチの ruleset は branch 対象で有効")
check(rs["bypass_actors"] == [], "既定ブランチの ruleset に例外(bypass)がない")
check({"deletion", "non_fast_forward", "pull_request", "required_status_checks"} <= set(rules), "削除・force push の禁止、PR必須、必須チェックがある")
check(rules["pull_request"].get("allowed_merge_methods") == ["squash", "merge"], "マージ方法はスクワッシュとマージコミットだけ")
contexts = rules["required_status_checks"]["required_status_checks"]
check([c["context"] for c in contexts] == ["conventions / check", "ci / test"], "既定の必須チェックは conventions / check と ci / test")
check(all(c.get("integration_id") == GITHUB_ACTIONS_APP_ID for c in contexts), "必須チェックは GitHub Actions が報告したものに限る")
tags = json.loads(read("rulesets/version-tags.json"))
check(tags["target"] == "tag" and tags["conditions"]["ref_name"]["include"] == ["refs/tags/v*"], "タグの ruleset は v* が対象")
check({r["type"] for r in tags["rules"]} == {"deletion", "non_fast_forward", "update"} and tags["bypass_actors"] == [],
      "タグの ruleset は削除・付け替えを例外なしで禁止")

# リリースノートの分類
release = read(".github/release.yml")
used = set(re.findall(r"[\[,]\s*\"?([A-Za-z*/-]+)\"?", "".join(re.findall(r"labels: \[[^\]]*\]", release))))
check(used and used <= set(names) | {"*"}, f"release.yml が使うラベルはすべて labels.json にある({sorted(used)})")
check(set(types) <= used | {"chore"}, "release.yml がすべての型を分類している(chore は「その他」)")

# スクリプト(dry-run と偽の gh。GitHub には何も送らない)
def before(out, a, b):
    return a in out and b in out and out.index(a) < out.index(b)


code, out = script_dry_run("scripts/sync_labels.sh", "aikuwahara/example")
check(code == 0 and out.count("[dry-run] gh label create") == len(labels), "sync_labels.sh の dry-run が全ラベル分の操作を表示する")
check(all(f'"{l["description"]}"' in out for l in labels), "sync_labels.sh の dry-run はラベルの説明をそのまま読める形で表示する")
code, out = script_dry_run("scripts/sync_labels.sh", "example")
check(code == 2, "sync_labels.sh は <owner>/<name> 以外を拒否する")
code, out, calls = script_with_fake_gh("scripts/sync_labels.sh", "aikuwahara/example")
check(code == 0 and len(writes(calls)) == len(labels) == len(calls)
      and all(c.startswith(f"label create {l['name']} --repo aikuwahara/example ") and c.endswith(" --force") for c, l in zip(calls, labels)),
      f"sync_labels.sh を APPLY=1 で実行すると、全ラベルを順に作成・更新する(gh label create {len(calls)} 回)")
code, out, calls = script_with_fake_gh("scripts/sync_labels.sh", "aikuwahara/example", fail_on=f"label create {labels[2]['name']} --repo")
check(code != 0 and len(calls) == 3, f"sync_labels.sh は途中の失敗で止まる(3つ目で失敗 → 呼び出し {len(calls)} 回)")

code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example")
check(code == 0, "apply_repo_settings.sh の dry-run が成功する")
for needle in ("allow_rebase_merge=false", "squash_merge_commit_title=PR_TITLE", "delete_branch_on_merge=true",
               "actions/permissions/workflow", "default_workflow_permissions=read", "vulnerability-alerts",
               "automated-security-fixes", "fork-pr-contributor-approval", '"protect-main"', '"ci / test"'):
    check(needle in out, f"apply_repo_settings.sh(既定)が {needle} を含む")
check("protect-version-tags" not in out, "apply_repo_settings.sh(既定)はタグの ruleset を入れない")
check("必須チェック(2件): conventions / check, ci / test(既定" in out, "REQUIRED_CHECKS を付けないときは、使う既定の必須チェック名を表示する")
check(before(out, "[dry-run] ruleset", "-X PATCH"), "ruleset を、マージ方法などの設定より先に入れる")
one = dry_run_rulesets(out)
check(one == {"protect-main": {"include": ["~DEFAULT_BRANCH"], "methods": ["squash", "merge"],
                               "checks": ["conventions / check", "ci / test"]}},
      f"apply_repo_settings.sh(既定)は既定ブランチを ruleset 1つで保護する({one})")

code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage", "--version-tags")
check(code == 0 and "refs/heads/develop" in out and "refs/heads/main" in out and "delete_branch_on_merge=false" in out,
      "--two-stage は main と develop を保護し、ブランチの自動削除を切る")
check('"protect-version-tags"' in out, "--version-tags はタグの ruleset も入れる")
two = dry_run_rulesets(out)
check(sorted(two) == ["protect-develop", "protect-main", "protect-version-tags"], f"--two-stage --version-tags の ruleset は3つ({sorted(two)})")
check(two.get("protect-main", {}).get("include") == ["refs/heads/main"] and two["protect-main"]["methods"] == ["merge"],
      "--two-stage では main はマージコミットだけを許す(リリースPR)")
check(two.get("protect-develop", {}).get("include") == ["refs/heads/develop"] and two["protect-develop"]["methods"] == ["squash", "merge"],
      "--two-stage では develop はスクワッシュとマージコミットを許す")
check(before(out, "ruleset「protect-main」", "ruleset「protect-develop」"), "--two-stage では main 用の ruleset を先に入れる")
check("既定ブランチが develop" in out, "--two-stage の dry-run は、既定ブランチを確かめることを表示する")

# APPLY=1(偽の gh)
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage", default_branch="main")
check(code == 2 and not writes(calls) and any(".default_branch" in c for c in calls),
      "--two-stage を APPLY=1 で実行しても、既定ブランチが develop でなければ何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage", default_branch="develop")
w = writes(calls)
posts = [c for c in w if c.startswith("api -X POST repos/aikuwahara/example/rulesets ")]
check(code == 0 and len(posts) == 2 and "/protect-main.json" in posts[0] and "/protect-develop.json" in posts[1],
      f"既定ブランチが develop なら、main 用・develop 用の順に ruleset を作る(gh の呼び出し {len(calls)} 回)")
check(w[:2] == posts and any("-X PATCH" in c and "delete_branch_on_merge=false" in c for c in w),
      "2段構成でも ruleset を最初に入れ、マージ方法などはその後に変える")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage",
                                       default_branch="develop", existing="protect-main=11")
w = writes(calls)
check(code == 0 and w[0].startswith("api -X PUT repos/aikuwahara/example/rulesets/11 ") and w[0].endswith("/protect-main.json")
      and w[1].startswith("api -X POST repos/aikuwahara/example/rulesets ") and w[1].endswith("/protect-develop.json"),
      "1段構成からの移行では、既存の protect-main を更新し(main だけを対象に有効に戻る)、protect-develop を新しく作る")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--version-tags",
                                       existing="protect-main=11,protect-version-tags=13")
w = writes(calls)
check(code == 0 and [c.split()[2:4] for c in w if "/rulesets" in c] == [["PUT", "repos/aikuwahara/example/rulesets/11"],
                                                                        ["PUT", "repos/aikuwahara/example/rulesets/13"]],
      "1段構成+--version-tags で同じ名前の ruleset が2つあれば、どちらも PUT で更新する(POST しない)")
check(any("delete_branch_on_merge=true" in c for c in w) and any("fork-pr-contributor-approval" in c for c in w),
      "1段構成ではブランチの自動削除を使い、fork PR の承認も設定する")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", default_branch="develop")
check(code == 2 and not writes(calls) and "--two-stage を付けて" in out,
      "既定ブランチが develop のリポジトリに --two-stage なしで実行すると、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", existing="protect-develop=12")
check(code == 2 and not writes(calls), "protect-develop があるリポジトリに --two-stage なしで実行すると、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--private", private="true")
w = writes(calls)
check(code == 0 and not any("rulesets" in c or "fork-pr-contributor-approval" in c for c in calls)
      and [c.split()[3] for c in w] == ["repos/aikuwahara/example", "repos/aikuwahara/example/actions/permissions/workflow",
                                        "repos/aikuwahara/example/vulnerability-alerts",
                                        "repos/aikuwahara/example/automated-security-fixes"],
      "--private を APPLY=1 で実行すると、ruleset と fork PR の設定を省き、ほかの4つを変える")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--private", default_branch="develop", private="true")
check(code == 2 and not writes(calls) and "--two-stage を付けて" in out, "--private でも、既定ブランチが develop なのに --two-stage がなければ止まる")

code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example", "--private")
check(code == 0 and "rulesets" not in out and "fork-pr-contributor-approval" not in out and "vulnerability-alerts" in out,
      "--private は ruleset と fork PR の設定を省き、ほかは入れる")

# 公開範囲・既存の必須チェック・途中の失敗(偽の gh)
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--private")
check(code == 2 and not writes(calls) and "--private を外して" in out, "public のリポジトリに --private を付けると、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", private="true")
check(code == 2 and not writes(calls) and "--private を付けて" in out, "private のリポジトリに --private がないと、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", existing="protect-main=11",
                                       checks="11=conventions / check")
check(code == 2 and not writes(calls) and 'REQUIRED_CHECKS="conventions / check"' in out,
      "既存の ruleset の必須チェックが REQUIRED_CHECKS なしで既定に置き換わるときは、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", existing="protect-main=11",
                                       checks="11=conventions / check", env={"REQUIRED_CHECKS": "conventions / check,ci / test"})
check(code == 0 and "必須チェックを変えます" in out and any("rulesets/11 " in c for c in writes(calls)),
      "REQUIRED_CHECKS で渡せば、既存の ruleset の必須チェックを変え、そのことを表示する")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", fail_on="/rulesets --jq")
check(code != 0 and not writes(calls), "ruleset の一覧を読めなければ、何も変えずに止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage",
                                       default_branch="develop", fail_on="protect-develop.json")
w = writes(calls)
check(code != 0 and not any("-X PATCH" in c for c in w) and "ここまでに変えたもの" in out and "protect-main" in out,
      "途中で失敗したら残りは変えず、ここまでに変えたものと、もう一度実行すればよいことを表示する")
code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/.github", env={"REQUIRED_CHECKS": "conventions / check,ci"})
check(code == 2 and "--version-tags" in out, "aikuwahara/.github に --version-tags を付けないと止まる")

migration = read("README.md").split("### 1段構成から2段構成への移行", 1)[-1]
check("two-stage: true" in migration and "--base develop" in migration and "--repo" in migration,
      "README の移行の手順に、two-stage: true を入れるPR、main 向けのPRの付け替え、対象リポジトリの指定がある")

# 必須チェック名(REQUIRED_CHECKS)
code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example",
                           env={"REQUIRED_CHECKS": "conventions / check, ci"})
check(code == 0 and '"context": "ci"' in out and '"ci / test"' not in out and out.count(f'"integration_id": {GITHUB_ACTIONS_APP_ID}') == 2,
      "REQUIRED_CHECKS で必須チェック名を差し替えられ、出どころの指定も付く")
code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example", "--two-stage",
                           env={"REQUIRED_CHECKS": "conventions / check,ci,ci"})
two = dry_run_rulesets(out)
check(code == 0 and [two.get(n, {}).get("checks") for n in ("protect-develop", "protect-main")] == [["conventions / check", "ci"]] * 2,
      "REQUIRED_CHECKS は2段構成の両方の ruleset に入り、重複は1つになる")
for bad in ("", ",", " ", " , ", "　", "\r", " ,　,\r\n", "conventions / check，ci", "ci\u200b", "\ufeffci"):
    code, _ = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example", env={"REQUIRED_CHECKS": bad})
    check(code == 2, f"REQUIRED_CHECKS={bad!r} のように、チェック名がないか形がおかしいときは止まる")
code, out, calls = script_with_fake_gh("scripts/apply_repo_settings.sh", "aikuwahara/example", env={"REQUIRED_CHECKS": "　"})
check(code == 2 and calls == [], "REQUIRED_CHECKS の誤りでは、GitHub に問い合わせる前に止まる")
for repo in ("aikuwahara/.github", "AikuWahara/.GitHub"):
    code, out = script_dry_run("scripts/apply_repo_settings.sh", repo, "--version-tags")
    check(code == 2 and "CLAUDE.md" in out, f"{repo} に REQUIRED_CHECKS なしで実行すると止まる(このリポジトリに ci / test はない)")
self_checks = check_names(".github/workflows/self.yml")
m = re.search(r'`REQUIRED_CHECKS="([^"`]+)" APPLY=1 scripts/apply_repo_settings\.sh aikuwahara/\.github --version-tags`', read("CLAUDE.md"))
check(bool(m) and m.group(1).split(",") == self_checks,
      f"CLAUDE.md の設定コマンドの必須チェックが、self.yml のジョブが報告するチェック名と一致する({self_checks})")
code, out = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/.github", "--version-tags",
                           env={"REQUIRED_CHECKS": m.group(1) if m else ""})
check(code == 0 and dry_run_rulesets(out).get("protect-main", {}).get("checks") == self_checks and '"protect-version-tags"' in out,
      "CLAUDE.md の設定コマンドの dry-run が成功し、self.yml のチェック名を必須にする")

code, _ = script_dry_run("scripts/apply_repo_settings.sh", "aikuwahara/example", "--unknown")
check(code == 2, "apply_repo_settings.sh は不明なオプションを拒否する")
code, _ = script_dry_run("scripts/apply_repo_settings.sh", "example")
check(code == 2, "apply_repo_settings.sh は <owner>/<name> 以外を拒否する")

# PRテンプレートと規約の文書(テンプレートと検査スクリプトの食い違いを防ぐ)
if os.path.exists(os.path.join(ROOT, "pull_request_template.md")):
    import tempfile
    import textwrap

    script = textwrap.dedent(re.search(r"python3 - <<'PY'\n(.*?)\n[ \t]*PY\n", wf, re.S).group(1))
    sections = re.findall(r'"([^"]+)"', re.search(r"SECTIONS = \((.*?)\)", script).group(1))
    min_default = int(re.search(r"min-checked-items:\n(?:.*\n)*?\s+default: (\d+)", wf).group(1))
    template = read("pull_request_template.md")
    visible = re.sub(r"<!--.*?-->", "", template, flags=re.S)
    check(re.findall(r"^## (.+)$", visible, re.M) == sections, f"テンプレートの見出しが検査の必須見出しと同じ順で一致する({sections})")
    items = re.findall(r"^- \[ \] ", visible, re.M)
    check(len(items) == min_default, f"テンプレートのセルフチェックは {len(items)} 項目で、min-checked-items の既定 {min_default} と一致する")

    def judge(body):
        with tempfile.TemporaryDirectory() as d:
            env = {"PATH": os.environ.get("PATH", ""), "PR_TITLE": "feat: テンプレートを試す", "PR_BODY": body,
                   "HEAD_REF": "feat/try", "BASE_REF": "main", "PR_AUTHOR": "aikuwahara", "ADDITIONS": "1",
                   "DELETIONS": "0", "GITHUB_OUTPUT": os.path.join(d, "o"), "GITHUB_STEP_SUMMARY": os.path.join(d, "s")}
            return subprocess.run([sys.executable, "-I", "-c", script], env=env, capture_output=True, text=True, cwd=d).returncode

    filled = template.replace("- [ ]", "- [x]").replace("\n-\n", "\n- 書いた\n").replace(
        "## 問題\n", "## 問題\n困っていた\n", 1)
    check(judge(template) == 1, "何も書いていないテンプレートのままでは検査に落ちる")
    check(judge(filled) == 0, "テンプレートを埋めて全項目をチェックすれば検査に通る")

    conventions = read("CONVENTIONS.md")
    template_url = "https://github.com/aikuwahara/.github/blob/main/pull_request_template.md"
    check(template_url in conventions and template_url in wf and os.path.exists(os.path.join(ROOT, template_url.rsplit("/", 1)[1])),
          "CONVENTIONS.md と検査のエラー文が、実在する既定のテンプレートの場所を示している")
    check(all(f"`{t}`" in conventions for t in types), "CONVENTIONS.md がすべての型を挙げている")
    check(all(f"`## {s}`" in conventions for s in sections), "CONVENTIONS.md がすべての見出しを挙げている")
    check(f"既定のテンプレートは{min_default}項目" in conventions, f"CONVENTIONS.md の項目数の記述が {min_default} と一致する")
    check(all(f"`{n}`" in conventions for n in ("needs-decision", "integration")), "CONVENTIONS.md がラベルの使い方を書いている")
    check("dependabot[bot]" in conventions and "dependabot[bot]" in wf, "Dependabot の免除が文書と検査の両方にある")
    check("private リポジトリの名前や中身" in template, "PRテンプレートのセルフチェックに、private リポジトリの名前や中身を含めない項目がある")
    check("REQUIRED_CHECKS" in conventions, "CONVENTIONS.md が必須チェック名の置き換え(REQUIRED_CHECKS)を書いている")
    migration = "1段構成から2段構成への移行"
    sec12 = conventions.split("## 12.", 1)[-1]
    check("タイトル" in sec12 and "ブランチ名" in sec12 and "フォーク" in sec12,
          "§12 に、タイトル・ブランチ名・フォークに入った場合の扱いがある")
    check("git tag v1 'v1.0.0^{commit}'" in conventions and "git tag -f v1 'vX.Y.Z^{commit}'" in conventions and "protect-version-tags を一時的に無効" in conventions,
          "§7 に、v1 の作り方と動かし方がある")
    check(f"(README.md#{migration})" in conventions and f"\n### {migration}\n" in read("README.md"),
          "CONVENTIONS.md が示す、1段構成から2段構成への移行の手順が README にある")

# 新しいリポジトリ向けの雛形
TEMPLATES = os.path.join(ROOT, "templates", "repo")
if os.path.isdir(TEMPLATES):
    tpl_workflows = sorted(os.listdir(os.path.join(TEMPLATES, ".github", "workflows")))
    for name in tpl_workflows:
        text = read(os.path.join("templates", "repo", ".github", "workflows", name))
        refs = re.findall(r"uses:\s*aikuwahara/\.github/\.github/workflows/([\w.-]+)@(\S+)", text)
        check(bool(refs) and all(os.path.exists(os.path.join(ROOT, ".github", "workflows", f)) and ref == "v1" for f, ref in refs),
              f"雛形 {name} は、このリポジトリに実在する再利用ワークフローを @v1 で呼ぶ")
        job = "conventions" if name == "pr-conventions.yml" else "ci"
        check(re.search(rf"^  {job}:\n", text, re.M) is not None, f"雛形 {name} のジョブ名は {job}(必須チェック名 {job} / … になる)")
    for name in ("dependabot.npm.yml", "dependabot.uv.yml"):
        text = read(os.path.join("templates", "repo", ".github", name))
        entries = re.split(r"^  - package-ecosystem:", text, flags=re.M)[1:]
        prefixes = [re.search(r'prefix: "([^"]+)"', e) for e in entries]
        check(len(entries) == 2 and all("cooldown:" in e and "default-days:" in e for e in entries),
              f"雛形 {name} のすべての更新に cooldown がある")
        check(all(p and re.fullmatch(r"(%s)\(deps\)" % "|".join(types), p.group(1)) for p in prefixes),
              f"雛形 {name} のすべての更新に、規約の型を使った commit-message.prefix がある")
    check(read("templates/repo/.github/release.yml") == read(".github/release.yml"), "雛形の release.yml は、このリポジトリの release.yml と同じ")
    claude_tpl = read("templates/repo/CLAUDE.md")
    check("PRのマージは、オーナーの明示の指示があるまで行わない" in claude_tpl and "CONVENTIONS.md" in claude_tpl,
          "雛形の CLAUDE.md に、マージ禁止の決まりと規約への参照がある")
    check(template_url in claude_tpl and "gh pr create --body-file" in claude_tpl and "application/vnd.github.raw+json" in claude_tpl,
          "雛形の CLAUDE.md に、既定のテンプレートの場所と、写して --body-file で出す手順がある")
    readme_tpl = read("templates/repo/README.md")
    check(all(f"## {s}" in readme_tpl for s in ("何か", "なぜ作ったか", "できること", "使い方", "構成", "今後")),
          "雛形の README に、何か/なぜ作ったか/できること/使い方/構成/今後 の節がある")
    public_rule = "公開のPR・issue・コミットに、private リポジトリの名前や中身、ローカルのパス・ユーザー名・マシン名を書かない"
    check(public_rule in claude_tpl and public_rule in read("CLAUDE.md"), "雛形の CLAUDE.md に、このリポジトリと同じ公開範囲の決まりがある")
    check("60字以内、末尾に句点なし" in claude_tpl, "雛形の CLAUDE.md に、CIが検査するタイトルの制約(60字以内・句点なし)がある")
    check("| 動作確認 |" not in claude_tpl and "format:check" in read("templates/repo/.github/workflows/ci.node.yml"),
          "雛形の完了条件は CI と同じものだけ(Node の CI はフォーマットも確かめ、終わらない動作確認は表に入れない)")
    guide = read("templates/README.md")
    steps = guide.split("\n## 手順\n", 1)[-1]
    check("--default-branch develop" in steps and "--target main" in steps and "two-stage: true" in steps,
          "導入手順の手順に、2段構成の既定ブランチの切り替え、two-stage: true、main へのタグの打ち方がある")
    check("--add-readme" in guide and "origin/main:refs/heads/develop" in guide,
          "導入手順の前提に、main の最初のコミットの作り方があり、develop は GitHub 上の main から作る")
    check(before(steps, "scripts/apply_repo_settings.sh", "そのPRをオーナーがマージする") and "REQUIRED_CHECKS" in steps,
          "導入手順では、設定(必須チェック名の渡し方を含む)を最初のPRのマージより前に入れる")
    hints = guide + "".join(read(os.path.join("templates", "repo", ".github", n)) for n in ("dependabot.npm.yml", "dependabot.uv.yml"))
    check(not re.search(r"target-branch[^\n]*を足す", hints), "雛形と導入手順に、target-branch を足す指示がない(セキュリティ更新に設定が効かなくなるため)")
    tpl_with = re.findall(r"^      ([a-z-]+): (.+?)(?:\s+#.*)?$", read("templates/repo/.github/workflows/ci.node.yml"), re.M)
    readme_node = read("README.md").split("node-ci.yml@v1", 1)[1].split("```", 1)[0]
    check(tpl_with and all(f"{k}: {v}" in readme_node for k, v in tpl_with),
          "README の Node.js の呼び出し例が、雛形の ci.node.yml と同じ with: を使う")
    check("--repo <owner/repo>" in steps and "--clone" in guide and "REQUIRED_CHECKS=\"conventions / check,ci / test\"" in steps,
          "導入手順で gh の対象リポジトリを指定し、コードのないリポジトリの手順がある")
    check("マージを指示されたときの方法" in claude_tpl and "スクワッシュ" in claude_tpl and "マージコミット" in claude_tpl,
          "雛形の CLAUDE.md に、マージを指示されたときの方法がある")
    releases = [l for l in steps.splitlines() if "gh release create" in l]
    check(len(releases) >= 2 and all("--repo <owner/repo>" in l for l in releases), "導入手順の gh release create は、どれも対象リポジトリを指定する")
    linked = re.findall(r"\]\((repo/[^)]+)\)", guide)
    check(all(os.path.exists(os.path.join(ROOT, "templates", p)) for p in linked) and len(linked) >= 6,
          f"導入手順のリンク先がすべて実在する({len(linked)} 件)")

print(f"\n{'OK' if not failures else 'NG'}: 失敗 {len(failures)} 件")
sys.exit(1 if failures else 0)
