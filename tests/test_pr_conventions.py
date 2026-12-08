#!/usr/bin/env python3
"""pr-conventions.yml の規約チェックのテスト。

YAML に埋め込んだ heredoc のスクリプトをそのまま取り出して実行するので、テストするコードと
GitHub 上で動くコードは同じになる。あわせて、ワークフローの書き方の決まり(run: に式を
埋め込まない、など)も静的に確かめる。

実行: python3 -I tests/test_pr_conventions.py(リポジトリの直下で)
"""
import glob
import os
import re
import subprocess
import sys
import tempfile
import time
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WF = os.environ.get("PR_CONVENTIONS_WF") or os.path.join(ROOT, ".github", "workflows", "pr-conventions.yml")
SRC = open(WF, encoding="utf-8").read()


def extract_script(src):
    blocks = re.findall(r"python3 - <<'PY'\n(.*?)\n[ \t]*PY\n", src, re.S)
    if len(blocks) != 1:
        sys.exit(f"pr-conventions.yml の python の heredoc が {len(blocks)} 個あります(1個のはず)")
    return textwrap.dedent(blocks[0])


SCRIPT = extract_script(SRC)
CHECKS = "\n".join(f"- [x] 項目{i}" for i in range(1, 8))
GOOD = f"## 問題\n困っていた\n\n## 変更\n- 変えた\n\n## テスト\n- npm test 成功\n\n## セルフチェック\n{CHECKS}\n"


def run(title="feat: 検索に期間の絞り込みを追加", head="feat/search-filter", body=GOOD, base="main",
        author="aikuwahara", add=10, dele=5, min_checked=None, two_stage=None, warn=None, max_subject=None):
    with tempfile.TemporaryDirectory() as d:
        out_p = os.path.join(d, "out")
        env = {"PATH": os.environ.get("PATH", ""), "PR_TITLE": title, "PR_BODY": body, "HEAD_REF": head,
               "BASE_REF": base, "PR_AUTHOR": author, "ADDITIONS": str(add), "DELETIONS": str(dele),
               "GITHUB_OUTPUT": out_p, "GITHUB_STEP_SUMMARY": os.path.join(d, "summary")}
        for k, v in (("MIN_CHECKED", min_checked), ("TWO_STAGE", two_stage), ("WARN_LINES", warn), ("MAX_SUBJECT", max_subject)):
            if v is not None:
                env[k] = str(v)
        p = subprocess.run([sys.executable, "-I", "-c", SCRIPT], env=env, capture_output=True, text=True, cwd=d)
        outputs = dict(l.split("=", 1) for l in open(out_p, encoding="utf-8").read().splitlines() if "=" in l)
        return p.returncode, p.stdout + p.stderr, outputs


DEP = dict(author="dependabot[bot]", body="", head="dependabot/github_actions/actions-1a2b")
FENCE = "```"
H = "## 問題\n困っていた\n\n## 変更\n- 変えた\n\n"  # テスト欄より前の部分
CHK = f"\n## セルフチェック\n{CHECKS}\n"


def T(test):
    """テスト欄だけを差し替えた本文"""
    return H + "## テスト\n" + test + "\n" + CHK


def C(chk):
    """セルフチェック欄だけを差し替えた本文"""
    return H + "## テスト\n- 成功\n\n## セルフチェック\n" + chk + "\n"


TBL = "| 項目 | 結果 |\n|---|---|\n| test | ok |"


# (説明, 引数, 期待する終了コード, 出力に含まれるべき文字列)
CASES = [
    # タイトル
    ("正常", {}, 0, None),
    ("範囲つき", dict(title="fix(api): 401のときログイン画面に戻す", head="fix/123-login-redirect"), 0, None),
    ("破壊的変更の !", dict(title="feat!: 設定ファイルの形式を変更"), 0, None),
    ("範囲つきの !", dict(title="feat(api)!: 設定ファイルの形式を変更"), 0, None),
    ("! が範囲の前", dict(title="feat!(api): 設定ファイルの形式を変更"), 1, "範囲の後ろ"),
    ("型なし", dict(title="検索を追加"), 1, "タイトルは"),
    ("許可外の型 add", dict(title="add: 地図を追加"), 1, "型「add」"),
    ("許可外の型 release", dict(title="release: v1.0"), 1, "型「release」"),
    ("コロンの後に空白がない", dict(title="feat:地図を追加"), 1, "タイトルは"),
    ("全角のコロン", dict(title="feat：地図を追加"), 1, "半角"),
    ("範囲に大文字", dict(title="fix(API): 直す"), 1, "範囲"),
    ("範囲に下線", dict(title="fix(my_api): 直す"), 1, "範囲"),
    ("英語の件名", dict(title="feat: add search filter"), 1, "日本語"),
    ("60字ちょうど", dict(title="feat: " + "あ" * 60), 0, None),
    ("61字", dict(title="feat: " + "あ" * 61), 1, "長すぎ"),
    ("句点", dict(title="docs: READMEを更新。"), 1, "句点"),
    ("全角ピリオド", dict(title="docs: READMEを更新．"), 1, "句点"),
    ("半角ピリオド", dict(title="docs: v1.0 の説明を更新."), 1, "句点"),
    ("三点リーダは可", dict(title="docs: 続きを書く..."), 0, None),
    # ブランチ名
    ("区切りがハイフン", dict(head="feat-search"), 1, "ブランチ名"),
    ("AIツールの自動ブランチ", dict(head="claude/vibrant-hamilton"), 1, "ブランチ名"),
    ("大文字", dict(head="feat/Search"), 1, "ブランチ名"),
    ("番号だけ", dict(head="feat/123"), 1, "ブランチ名"),
    ("番号+説明", dict(head="feat/123-search"), 0, None),
    ("番号の後が空", dict(head="feat/123-"), 1, "ブランチ名"),
    ("スラッシュが2つ", dict(head="feat//x"), 1, "ブランチ名"),
    ("下線", dict(head="fix/abc_def"), 1, "ブランチ名"),
    ("型が規約外", dict(head="hotfix/login"), 1, "ブランチ名"),
    ("リリースPR develop→main", dict(title="chore: v0.2.0 をリリース", head="develop", base="main"), 0, None),
    ("develop→develop は不可", dict(head="develop", base="develop"), 1, "ブランチ名"),
    ("2段構成: 作業ブランチ→main は不可", dict(two_stage="true"), 1, "develop に向けて"),
    ("2段構成: 作業ブランチ→develop は可", dict(two_stage="true", base="develop"), 0, None),
    ("2段構成: develop→main は可", dict(two_stage="true", title="chore: v0.2.0 をリリース", head="develop"), 0, None),
    # ボット
    ("Dependabot(複数件)", dict(DEP, title="ci(deps): bump the actions group with 2 updates"), 0, None),
    ("Dependabot(グループ内1件で長い件名)",
     dict(DEP, title="ci(deps): bump astral-sh/setup-uv from 10.3.3 to 10.4.0 in the actions group"), 0, None),
    ("Dependabot でも型は検査する", dict(DEP, title="Bump actions/checkout from 7.0.1 to 7.1.0"), 1, "タイトルは"),
    ("Dependabot でもブランチ名の例外は dependabot/ だけ", dict(DEP, title="ci(deps): bump x", head="update/x"), 1, "ブランチ名"),
    ("ほかの [bot] は免除しない", dict(author="github-actions[bot]", title="chore: add generated file"), 1, "日本語"),
    ("ほかの [bot] は本文も検査する", dict(author="renovate[bot]", body=""), 1, "## 問題"),
    # 本文
    ("見出しが足りない", dict(body="## 問題\nx\n## 変更\nx\n"), 1, "## テスト"),
    ("CRLF の本文", dict(body=GOOD.replace("\n", "\r\n")), 0, None),
    ("見出しの末尾の空白は可", dict(body=GOOD.replace("## 問題\n", "## 問題  \n")), 0, None),
    ("「##問題」は見出しでない", dict(body=GOOD.replace("## 問題", "##問題")), 1, "## 問題"),
    ("全角スペースの見出しは不可", dict(body=GOOD.replace("## 問題", "##　問題")), 1, "## 問題"),
    ("### は見出しと数えない", dict(body=GOOD.replace("## 問題", "### 問題")), 1, "## 問題"),
    ("中身が空", dict(body=GOOD.replace("- npm test 成功", "")), 1, "中身が空"),
    ("中身が「-」だけ", dict(body=GOOD.replace("- npm test 成功", "-")), 1, "中身が空"),
    ("中身がコメントだけ", dict(body=GOOD.replace("- npm test 成功", "<!-- 書く -->")), 1, "中身が空"),
    ("見出しが2つ", dict(body=GOOD + "\n## セルフチェック\n- [x] 追加\n"), 1, "2つ"),
    ("コードブロックの中の見出しは数えない",
     dict(body=GOOD.replace("## 問題\n困っていた", f"{FENCE}\n## 問題\n{FENCE}\n困っていた")), 1, "## 問題"),
    # コードブロック(範囲は GitHub の表示に合わせ、中身があれば節の中身として数える)
    ("中身がコードブロックだけでもよい", dict(body=GOOD.replace("- npm test 成功", f"{FENCE}\n$ npm test\nok 1\n{FENCE}")), 0, None),
    ("~~~ のコードブロックだけでもよい", dict(body=GOOD.replace("- npm test 成功", "~~~\n$ npm test\n~~~")), 0, None),
    ("テンプレートの「-」の下にコードブロック", dict(body=GOOD.replace("- npm test 成功", f"-\n\n{FENCE}bash\n$ npm test\n{FENCE}")), 0, None),
    ("空のコードブロックだけなら空", dict(body=GOOD.replace("- npm test 成功", f"{FENCE}\n\n{FENCE}")), 1, "中身が空"),
    ("コードブロックの中の [x] は数えない", dict(body=GOOD.replace("- [x] 項目7\n", f"{FENCE}\n- [x] 項目7\n{FENCE}\n")), 1, "7個以上"),
    ("```` は ``` では閉じない", dict(body=H + f"## テスト\n- 成功\n````\nlog\n{FENCE}\n" + CHK), 1, "## セルフチェック"),
    ("~~~ は ``` では閉じない", dict(body=H + f"## テスト\n- 成功\n~~~\nlog\n{FENCE}\n" + CHK), 1, "## セルフチェック"),
    ("``` は ```` でも閉じる", dict(body=H + f"## テスト\n- 成功\n{FENCE}\nlog\n````\n" + CHK + f"\n{FENCE}\nx\n{FENCE}\n"), 0, None),
    ("閉じていないフェンスは本文の最後までコード", dict(body=H + f"## テスト\n- 成功\n{FENCE}\nlog\n" + CHK), 1, "## セルフチェック"),
    ("行頭の ```…``` はインラインコード", dict(body=H + f"## テスト\n{FENCE}npm test{FENCE} で確認\n" + CHK + f"\n{FENCE}\nlog\n{FENCE}\n"), 0, None),
    ("字下げしたフェンスの中身は字下げがなくてもよい", dict(body=H + f"## テスト\n  {FENCE}\n$ npm test\n  {FENCE}\n" + CHK), 0, None),
    ("リストの中のコードブロックの未チェックは数えない", dict(body=GOOD + f"- 補足\n  - 例\n    {FENCE}\n    - [ ] 例\n    {FENCE}\n"), 0, None),
    ("リストの中の閉じていないフェンスはリスト項目の終わりまで", dict(body=H + f"## テスト\n- 結果\n  {FENCE}\n  ok\n" + CHK), 0, None),
    ("リストの中のフェンスを行頭の ``` で閉じると新しいフェンスになる",
     dict(body=H + f"## テスト\n- 結果\n  {FENCE}\n  ok\n{FENCE}\n" + CHK), 1, "## セルフチェック"),
    # GitHub の表示に合わせた読み方(期待値は、合成した本文を GitHub の描画APIで描画した結果。2026-11-25 に確認)
    ("docstring の中の字下げした ``` では閉じない",
     dict(body=T(f"{FENCE}python\ndef f():\n    \"\"\"\n    {FENCE}\n    example\n    {FENCE}\n    \"\"\"\n{FENCE}")), 0, None),
    ("6字下げした ``` では閉じない", dict(body=H + f"## テスト\n{FENCE}bash\nnpm test\n      {FENCE}\n" + CHK), 1, "見出しとして表示されません"),
    ("字下げのコードブロックの中の ``` はフェンスでない", dict(body=T(f"結果:\n\n    {FENCE}\n    ok\n")), 0, None),
    ("リストのフェンスは項目の本文の桁で終わる(フェンス4字・中身2字)", dict(body=T(f"- 結果\n    {FENCE}\n  ok\n    {FENCE}")), 0, None),
    ("番号つきリストのフェンス(フェンス4字・中身3字)", dict(body=T(f"1. テストを実行\n    {FENCE}\n   $ npm test\n    {FENCE}")), 0, None),
    ("</details> の直後の見出しは見出しにならない",
     dict(body=H + f"## テスト\n<details>\n<summary>ログ</summary>\n\n{FENCE}\nlog\n{FENCE}\n</details>\n## セルフチェック\n{CHECKS}\n"), 1,
     "見出しとして表示されません"),
    ("<img> の行の直後の見出しは見出しにならない",
     dict(body=H + "## テスト\n- 画面を確認した\n\n<img alt=\"x\" src=\"https://example.com/a.png\" />\n## セルフチェック\n" + CHECKS + "\n"), 1,
     "見出しとして表示されません"),
    ("<summary> の直後のチェック項目は数えない",
     dict(body=H + "## テスト\n- 成功\n\n## セルフチェック\n<details>\n<summary>開く</summary>\n" + CHECKS + "\n</details>\n"), 1, "チェック済み項目が0個"),
    ("リストの直後の <img> の行から先はHTML(チェック項目を数えない)",
     dict(body=H + "## テスト\n- 成功\n\n## セルフチェック\n- 画面を確認した\n<img src=\"https://example.com/a.png\">\n" + CHECKS + "\n"), 1,
     "チェック済み項目が0個"),
    ("[x] の後ろに空白がない項目は数えない",
     dict(body=GOOD.replace("- [x] 項目1", "- [x]項目1").replace("- [x] 項目2", "- [x]")), 1, "GitHub ではチェック項目になりません"),
    ("閉じていないコメントから後ろは見えない", dict(body=H + "## テスト\n- ok\n\n<!-- メモ\n" + CHK), 1, "見出しとして表示されません"),
    ("インラインコードの <!-- はコメントにならない",
     dict(body=H.replace("- 変えた", "- `<!--` で始まるコメントを短くした") + "## テスト\n\n<!-- 実行したコマンドと結果 -->\n\n- 成功\n" + CHK), 0, None),
    ("コードブロックの中の閉じていない <!-- はコメントにならない",
     dict(body=H + f"## テスト\n{FENCE}diff\n+<!-- 何が困っていたか\n{FENCE}\n\n## セルフチェック\n\n<!-- 該当なしと書く -->\n\n{CHECKS}\n"), 0, None),
    ("文のすぐ下の「-」は、その文を見出しに変える",
     dict(body=H.replace("- 変えた", "<!-- 何をどう変えたか -->\n\n変えた\n-") + "## テスト\n- 成功\n" + CHK), 1, "見出しに変えます"),
    ("リストの直後の 2. は段落の続きにならない", dict(body=T("- 項目\n2. 番号つき")), 0, None),
    ("見出しの中のコメントは消す", dict(body=GOOD.replace("## 問題", "## 問題 <!-- メモ -->")), 0, None),
    ("3字下げまでの見出し", dict(body=GOOD.replace("## 問題", "   ## 問題")), 0, None),
    ("4字下げの見出しは見出しでない", dict(body=GOOD.replace("## 問題", "    ## 問題")), 1, "## 問題"),
    # 2026-11-26 に描画APIで確認
    ("リスト項目の段落の続き(字下げなし)の下の === は見出しにならない",
     dict(body=GOOD.replace("- [x] 項目1", "- [x] 項目1\n補足の行\n===")), 0, None),
    ("文の直後のタグだけの行は段落の続き(後ろの見出しを飲み込まない)",
     dict(body=H + "## テスト\nnpm test 成功\n<span>\n## セルフチェック\n" + CHECKS + "\n"), 0, None),
    ("文の直後の「2.」は番号つきリストにならない(チェック項目と数えない)",
     dict(body=H + "## テスト\n- 成功\n\n## セルフチェック\n次のとおり確かめた\n2. [ ] まだの項目\n" + CHECKS + "\n"), 0, None),
    ("見出しの後ろの # の並びは見出しの文字に含めない", dict(body=GOOD.replace("## テスト\n", "## テスト ##\n")), 0, None),
    ("画像だけのHTMLの節は空ではない",
     dict(body=H + "## テスト\n\n<img src=\"https://example.com/a.png\" alt=\"画面\">\n" + CHK), 0, None),
    ("表のすぐ下の「-」は見出しの下線にならない", dict(body=T(TBL + "\n-")), 0, None),
    ("引用のすぐ下の「---」は区切り線", dict(body=T("> 引用\n---")), 0, None),
    ("引用のすぐ下の「===」は引用の続き", dict(body=T("> 引用\n===")), 0, None),
    ("引用の直後の「2. [x]」はチェック項目", dict(body=C(CHECKS.replace("- [x] 項目7", "> 引用\n2. [x] 項目7"))), 0, None),
    ("表の直後のタグだけの行はHTMLブロック(後ろの見出しを飲み込む)",
     dict(body=H + "## テスト\n" + TBL + "\n<img src=\"https://example.com/a.png\">\n## セルフチェック\n" + CHECKS + "\n"), 1,
     "見出しとして表示されません"),
    ("見出し行に「|」がない表も表", dict(body=T("a\n|---|\n-")), 0, None),
    ("閉じていない <!DOCTYPE は後ろを隠す",
     dict(body=H + "## テスト\n結果\n<!DOCTYPE メモ\n## セルフチェック\n" + CHECKS + "\n"), 1, "見出しとして表示されません"),
    ("小文字の <!doctype は段落の続き", dict(body=H + "## テスト\n結果\n<!doctype メモ\n## セルフチェック\n" + CHECKS + "\n"), 0, None),
    ("<source> はHTMLブロック(後ろの見出しを飲み込む)",
     dict(body=H + "## テスト\n結果\n<source src=\"a\">\n## セルフチェック\n" + CHECKS + "\n"), 1, "見出しとして表示されません"),
    ("<search> は段落の続き", dict(body=H + "## テスト\n結果\n<search>\n## セルフチェック\n" + CHECKS + "\n"), 0, None),
    ("処理命令だけの節は空", dict(body=T("<?php echo 1; ?>")), 1, "「## テスト」の中身が空です"),
    ("「<!-->」は閉じたコメント", dict(body=T("- 成功\n\n<!-->")), 0, None),
    ("&nbsp; だけの節は空", dict(body=T("&nbsp;")), 1, "「## テスト」の中身が空です"),
    ("文字のないリンクだけの節は空", dict(body=T("[](https://example.com)")), 1, "「## テスト」の中身が空です"),
    ("参照の定義だけの節は空", dict(body=T("[log]: https://example.com/log")), 1, "「## テスト」の中身が空です"),
    ("参照の定義の形でない「[注意]: …」は文", dict(body=T("[注意]: これは 説明です")), 0, None),
    ("参照の定義だけの段落の下の「---」は文", dict(body=H + "## テスト\n[a]: https://example.com\n---\n\n## セルフチェック\n" + CHECKS + "\n"), 0, None),
    ("先頭の BOM は読み飛ばす", dict(body="\ufeff" + H + "## テスト\n- 成功\n" + CHK), 0, None),
    ("印だけの行のすぐ下が空行なら、その項目は終わる(後ろの字下げはコード)", dict(body=C(CHECKS + "\n-\n\n    - [ ] 未")), 0, None),
    ("印だけの行の次の行の「[ ]」はチェック項目", dict(body=C(CHECKS.replace("- [x] 項目7", "-\n  [ ] 項目7"))), 1, "未チェックの項目が1個"),
    ("リスト項目の中の閉じていないコメントは、後ろを隠す",
     dict(body=C("- [x] 項目1\n- <!-- メモ\n" + "\n".join(f"- [x] 項目{i}" for i in range(2, 9)))), 1, "チェック済み項目が1個"),
    ("隠れた部分は、次の生の「-->」で終わる", dict(body=T("- 結果\n  <!-- 補足\n\n<!-- 実行したコマンド -->\n\n- 続き")), 0, None),
    ("閉じたコメントの後ろの閉じていないコメントは、後ろを隠す", dict(body=T("- 成功\n\n<!-- a --> b <!-- c")), 1, "見出しとして表示されません"),
    ("引用の中の閉じていないコメントは、後ろを隠す", dict(body=T("> <!-- メモ\n> 続き")), 1, "見出しとして表示されません"),
    ("全角空白だけの行は空行でない(HTMLブロックが続く)",
     dict(body=H + "## テスト\n<details>\n<summary>ログ</summary>\n\u3000\n## セルフチェック\n" + CHECKS + "\n"), 1, "見出しとして表示されません"),
    ("全角数字の「１.」は番号つきリストでない", dict(body=C(CHECKS.replace("- [x] 項目7", "１. [x] 項目7"))), 1, "チェック済み項目が6個"),
    ("「[x]」の後ろが全角空白だけでもチェック項目", dict(body=C(CHECKS.replace("- [x] 項目7", "- [x]\u3000"))), 0, None),
    ("見出しの文字全体の装飾(太字・コード・リンク)は外して読む",
     dict(body=H.replace("## 問題", "## **問題**").replace("## 変更", "## [変更](#x)") + "## `テスト`\n- 成功\n" + CHK), 0, None),
    ("HTMLの <h2> も見出し(複数行でも)",
     dict(body="<h2>\n問題\n</h2>\n\n困っていた\n\n## 変更\n- 変えた\n\n## テスト\n- 成功\n" + CHK), 0, None),
    ("「##」の後ろが全角空白の行は見出しでない(ヒントを出す)", dict(body=GOOD.replace("## 問題", "##\u3000問題")), 1, "半角の空白"),
    ("全角の「ｘ」はチェックにならない(ヒントを出す)", dict(body=GOOD.replace("- [x] 項目7", "- [ｘ] 項目7")), 1, "半角の角かっこと半角の x"),
    ("ブランチ名の番号は半角だけ", dict(head="feat/１２３-search"), 1, "ブランチ名"),
    ("複数行のコメントは「-->」の行で終わり、後ろは表示される", dict(body=T("<!--\nメモ\n-->\n- 成功")), 0, None),
    ("「[x]」の直後に文字が続く項目はチェックにならない", dict(body=GOOD.replace("- [x] 項目7", "- [x]項目7")), 1, "チェック済み項目が6個"),
    ("中身のない [x] は、次の行で入れ子のリストが始まるとチェック項目になる",
     dict(body=GOOD.replace("- [x] 項目7", "- [x]\n  - 補足")), 0, None),
    ("中身のない [x] の次の行が文なら、チェック項目にならない",
     dict(body=GOOD.replace("- [x] 項目7", "- [x]\n  補足")), 1, "チェック済み項目が6個"),
    ("「- [x] 文」のすぐ下の === は、項目を見出しに変える",
     dict(body=GOOD.replace("- [x] 項目7", "- [x] 項目7\n  ===")), 1, "チェック済み項目が6個"),
    ("HTMLコメントの中の未チェックは数えない", dict(body=GOOD + "<!-- - [ ] メモ -->\n"), 0, None),
    ("[X] でもよい", dict(body=GOOD.replace("[x]", "[X]")), 0, None),
    ("未チェック(-)", dict(body=GOOD + "- [ ] 差分を読み直した\n"), 1, "未チェック"),
    ("未チェック(+)", dict(body=GOOD + "+ [ ] 差分を読み直した\n"), 1, "未チェック"),
    ("未チェック(番号つき)", dict(body=GOOD + "1. [ ] 差分を読み直した\n"), 1, "未チェック"),
    ("未チェック(空白2つ)", dict(body=GOOD + "-  [ ] 差分を読み直した\n"), 1, "未チェック"),
    ("未チェック(字下げ)", dict(body=GOOD + "  - [ ] 差分を読み直した\n"), 1, "未チェック"),
    ("項目を消すと足りない", dict(body=GOOD.replace("- [x] 項目7\n", "")), 1, "7個以上"),
    ("min-checked-items を下げれば通る", dict(body=GOOD.replace("- [x] 項目7\n", ""), min_checked=6), 0, None),
]

failed = 0
for name, kw, want_code, want_text in CASES:
    code, out, outputs = run(**kw)
    ok = code == want_code and (want_text is None or want_text in out)
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}  (exit={code}, type={outputs.get('type')!r}, size={outputs.get('size')!r})")
    if not ok:
        print("      " + out.replace("\n", "\n      "))

# 下線の見出しのヒントは、その下線で中身を失った節にだけ付ける(書き忘れなど、ほかの理由で空の節には付けない)
code, out, _ = run(body=H.replace("- 変えた", "") + "## テスト\n- npm test 成功\n\n結果\n===\n\n- 補足" + CHK)
ok = code == 1 and "「## 変更」の中身が空です" in out and "見出しに変えます" not in out
failed += not ok
print(f"{'PASS' if ok else 'FAIL'}  下線の見出しのヒントを、関係ない空の節に付けない")
if not ok:
    print("      " + out.replace("\n", "\n      "))

# 1行に印が並ぶ長い本文でも時間がかからない(入れ子は100段までで打ち切る。GitHub も深い入れ子は表示しない)
t0 = time.time()
code, out, _ = run(body=GOOD + "- " * 32000 + "a\n")
took = time.time() - t0
ok = took < 5
failed += not ok
print(f"{'PASS' if ok else 'FAIL'}  1行に「- 」が32000個並ぶ本文の判定が {took:.2f} 秒(5秒未満)")

# サイズのラベルと警告(ラベルの境界は warn-lines に左右されない)
SIZE_CASES = [
    (100, None, "size/S", False), (101, None, "size/M", False), (400, None, "size/M", False),
    (401, None, "size/L", True), (1000, None, "size/L", True), (1001, None, "size/XL", True),
    (300, 200, "size/M", True), (5000, None, "size/XL", True),
]
for n, warn, want_size, want_warn in SIZE_CASES:
    code, out, outputs = run(add=n, dele=0, warn=warn)
    ok = code == 0 and outputs.get("size") == want_size and (("::warning::" in out) == want_warn)
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  サイズ {n}行(warn={warn}) → {outputs.get('size')}, 警告={'::warning::' in out}")

# 型のラベル(違反があるときは空)
for title, want in (("fix: 直す", "fix"), ("docs: 直す", "docs"), ("add: 直す", ""), ("直す", "")):
    _, _, outputs = run(title=title)
    ok = outputs.get("type") == want
    failed += not ok
    print(f"{'PASS' if ok else 'FAIL'}  型のラベル「{title}」→ {outputs.get('type')!r}")


# --- 静的な検査 -------------------------------------------------------------------------------
def run_lines(path):
    """ワークフローの run: に書かれたシェルの行を返す(1行の run、| や > のブロック、run: の次の行から書いた平文)。
    defaults: の下の run:(作業ディレクトリなどの設定)はシェルではないので除く"""
    lines = open(path, encoding="utf-8").read().splitlines()
    found, i = [], 0
    while i < len(lines):
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*(.*)$", lines[i])
        if not m:
            i += 1
            continue
        indent, rest = len(m.group(1)), m.group(2).strip()
        parent = next((l for l in reversed(lines[:i]) if l.strip() and not l.lstrip().startswith("#")
                       and len(l) - len(l.lstrip()) < indent), "")
        if not rest and re.match(r"\s*defaults:\s*(?:#.*)?$", parent):
            i += 1
            continue
        if rest and rest[0] not in "|>":
            found.append((i + 1, rest))
            i += 1
            continue
        j = i + 1
        while j < len(lines) and (not lines[j].strip() or len(lines[j]) - len(lines[j].lstrip()) > indent):
            found.append((j + 1, lines[j]))
            j += 1
        i = j
    return found


static_errors = []
workflows = sorted(glob.glob(os.path.join(ROOT, ".github", "workflows", "*.yml")))
if not workflows:
    static_errors.append(".github/workflows にワークフローがない")
for path in workflows:
    rel = os.path.relpath(path, ROOT)
    for no, line in run_lines(path):
        if "${{" in line:
            static_errors.append(f"{rel}:{no}: run: の中に式がある(環境変数で渡すこと): {line.strip()}")
    for no, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
        m = re.search(r"uses:\s*([^\s#]+)", line)
        if m and not m.group(1).startswith("./") and not re.search(r"@[0-9a-f]{40}\s+#\s*v\d", line):
            if not m.group(1).startswith("aikuwahara/.github/"):
                static_errors.append(f"{rel}:{no}: 外部のアクションはコミットSHAと版のコメントで固定すること: {line.strip()}")

# 検査スクリプトが読む環境変数は、すべてステップの env: で渡されているか
step = re.search(r"- name: 規約チェック\n(.*?)\n\s+run: \|", SRC, re.S)
env_keys = set(re.findall(r"^\s+([A-Z_]+):", step.group(1), re.M)) if step else set()
used = set(re.findall(r"os\.environ\.get\(\"([A-Z_]+)\"", SCRIPT)) - {"PATH", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"}
if not env_keys:
    static_errors.append("規約チェックのステップの env: が見つからない")
for k in sorted(used - env_keys):
    static_errors.append(f"スクリプトが読む {k} が env: で渡されていない")

# ワークフローで参照している inputs.* は、すべて workflow_call の inputs に定義されているか
defined = set(re.findall(r"^      ([a-z-]+):\n        description:", SRC, re.M))
for name in sorted(set(re.findall(r"inputs\.([a-z-]+)", SRC)) - defined):
    static_errors.append(f"inputs.{name} が workflow_call の inputs に定義されていない")

# inputs の既定値は、スクリプトが環境変数のないときに使う既定値と同じか(テストはスクリプト側の既定値で動くため)
passed = re.findall(r"^\s+([A-Z_]+): \$\{\{ inputs\.([a-z-]+) \}\}", step.group(1) if step else "", re.M)
if {inp for _, inp in passed} != defined:
    static_errors.append(f"規約チェックの手順に env で渡していない inputs がある({sorted(defined - {inp for _, inp in passed})})")
for env_name, inp in passed:
    spec = re.search(rf"^      {inp}:\n((?:        .*\n)+)", SRC, re.M)
    want = re.search(r"^        default: (\S+)$", spec.group(1), re.M).group(1) if spec else None
    fallback = re.search(rf'os\.environ\.get\("{env_name}"\) or (\d+|"")', SCRIPT)
    got = fallback and ("false" if fallback.group(1) == '""' else fallback.group(1))
    if want is None or got != want:
        static_errors.append(f"inputs.{inp} の既定値({want})と、スクリプトの {env_name} の既定値({got})が違う")

# ラベル付けの手順で付け替えるラベルの一覧は、検査スクリプトの型とサイズのラベルと同じか
loop = re.search(r"for l in ([^;\n]+); do", SRC)
types = re.findall(r'"([a-z]+)"', re.search(r"TYPES = \((.*?)\)", SCRIPT).group(1))
sizes = list(dict.fromkeys(re.findall(r'"(size/[A-Z]+)"', SCRIPT)))
if not loop or loop.group(1).split() != types + sizes:
    static_errors.append(f"ラベル付けの手順の一覧が、型 {types} とサイズ {sizes} と一致しない")

# run_lines 自体の確認: 1行の run、| のブロック、run: の次の行から書いた平文のシェルを、どれも拾う。defaults.run(設定)は拾わない
with tempfile.TemporaryDirectory() as d:
    sample = os.path.join(d, "sample.yml")
    with open(sample, "w", encoding="utf-8") as f:
        f.write("defaults:\n  run:\n    working-directory: ${{ inputs.dir }}\n"
                "jobs:\n  a:\n    steps:\n      - run: echo one\n      - run: |\n          echo two\n"
                "      - run:\n          echo three\n      - name: x\n        run: echo four\n")
    got = [line.strip() for _, line in run_lines(sample)]
    if got != ["echo one", "echo two", "echo three", "echo four"]:
        static_errors.append(f"run_lines がシェルの行を正しく拾えていない: {got}")

for e in static_errors:
    print(f"FAIL  静的検査: {e}")
print(f"PASS  静的検査({len(workflows)} ファイル)" if not static_errors else "")
failed += len(static_errors)

print(f"\n{'OK' if not failed else 'NG'}: 失敗 {failed} 件(ケース {len(CASES)}、サイズ {len(SIZE_CASES)}、型ラベル 4、ヒント 1、時間 1、静的検査 1 群)")
sys.exit(1 if failed else 0)
