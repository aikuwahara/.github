# CLAUDE.md

AIエージェント(Claude Code / Codex など)がこのリポジトリで作業するときの指示書です。AGENTS.md はこのファイルへのリンクです。
規約の正本は [CONVENTIONS.md](CONVENTIONS.md) です。作業の前に読んでください。ここには、このリポジトリ固有のことと要点だけを書きます。

## 概要

aikuwahara の全リポジトリで共通に使う、規約・PRテンプレート・再利用ワークフローを置くリポジトリ。ここを変えると、ほかの全リポジトリのCIに影響する。

## 検証コマンド(完了条件)

変更したら以下をすべて実行し、すべて成功してから「完了」と報告すること。CI(`.github/workflows/self.yml`)も同じものを実行する。

| 目的 | コマンド |
|---|---|
| PR規約チェックのテスト(判定のケースと、ワークフローの書き方の静的検査) | `python3 -I tests/test_pr_conventions.py` |
| ラベル・保護ルール・スクリプトの整合(スクリプトは dry-run で動かす) | `python3 -I tests/test_repo_consistency.py` |
| シェルの構文 | `bash -n scripts/sync_labels.sh && bash -n scripts/apply_repo_settings.sh` |
| 共通CIの自己テスト(Node.js) | 一時ディレクトリに `tests/fixtures/node` を写し、そこで `npm ci && npm run lint && npm test`(リポジトリの中に node_modules を作らない) |
| 共通CIの自己テスト(Python) | 一時ディレクトリに `tests/fixtures/python` を写し、そこで `UV_LOCKED=1 uv sync --locked && uv run python -m compileall -q src && uv run python -m unittest discover -s tests` |

## 構成

```
CONVENTIONS.md                        … 規約の正本(全リポジトリ共通)
TOOLS.md                              … 用途ごとに使う道具の台帳
pull_request_template.md              … 既定のPRテンプレート。見出しと項目数は pr-conventions.yml と揃える(テストで検査)
.github/workflows/pr-conventions.yml  … PRのタイトル・ブランチ名・本文・サイズを検査する再利用ワークフロー
.github/workflows/node-ci.yml         … Node.js の lint・テスト・ビルドの再利用ワークフロー
.github/workflows/python-ci.yml       … Python(uv)の lint・テストの再利用ワークフロー(uv.lock が古ければ失敗する)
.github/workflows/self.yml            … このリポジトリ自身のPRの検査とテスト(共通CIの自己テストを含む)
.github/dependabot.yml                … 外部アクションの更新(公開から7日待つ)
.github/release.yml                   … リリースノートの分類(PRのラベルごと)
labels.json                           … 共通ラベル。pr-conventions.yml が付けるラベル名と揃える
rulesets/default-branch.json          … 既定ブランチの保護ルール(必須チェックは GitHub Actions が報告したものだけ)。2段構成では、scripts/apply_repo_settings.sh --two-stage がこのファイルをもとに main 用(protect-main)と develop 用(protect-develop)の2つを作る
rulesets/version-tags.json            … v* タグの削除・付け替えを禁止する ruleset(このリポジトリだけに入れる)
scripts/sync_labels.sh                … labels.json を各リポジトリへ反映する(既定は dry-run)
scripts/apply_repo_settings.sh        … ruleset・マージ方法・Actions の権限・セキュリティ更新を揃える(既定は dry-run。必須チェック名は REQUIRED_CHECKS で置き換える)
tests/test_pr_conventions.py          … pr-conventions.yml に埋め込んだスクリプトを取り出して実行するテスト
tests/test_repo_consistency.py        … ラベル・ruleset・release.yml・スクリプト・PRテンプレート・規約の文書の食い違いを調べるテスト
tests/fixtures/{node,python}/         … 共通CIの動作確認用の、依存のない小さなプロジェクト
templates/README.md                   … 新しいリポジトリへの導入手順
templates/repo/                       … 各リポジトリに置く雛形(CLAUDE.md・README・呼び出し側のワークフロー・dependabot・release.yml)
```

## 作業ルール

- **PRのマージは、オーナーの明示の指示があるまで行わない。** PRを作るところまでが作業
- main へ直接pushしない。作業ブランチ → PR
- ブランチ名は `<型>/<短い説明>`(型: feat / fix / docs / refactor / test / chore / ci)。`claude/…` や `codex/…` の自動名は、push する前に `git branch -m` で変える
- PRのタイトルは `<型>: <日本語の件名>`(60字以内、末尾に句点なし)。本文は pull_request_template.md を写して埋める(`## 問題` / `## 変更` / `## テスト` / `## セルフチェック` のどれも空にせず、セルフチェックは全項目チェックする)。出すときは `gh pr create --body-file`
- AIが作ったコミットには `Co-Authored-By:` の行を付け、PR本文の末尾に使ったツールを1行で書く
- force push と、push 済みの履歴の書き換えはしない(まだ push していない作業ブランチの整理はよい)
- 公開のPR・issue・コミットに、private リポジトリの名前や中身、ローカルのパス・ユーザー名・マシン名を書かない
- **コードを変えたら、同じPRでこのファイルと README を更新する**

## このリポジトリ固有の決まり

- 外部のアクションはコミットSHAで固定し、末尾のコメントに版を書く(`# v7.0.1`)。テストで検査している
- 本文の読み方(見出し・チェック項目・コードブロック)は GitHub の表示に合わせる。判定を変えたら、合成した本文を GitHub の描画API(`gh api -X POST markdown -f mode=gfm -F text=@<ファイル>`)で描画した結果と比べ、そのケースをテストに足す。描画APIには、リポジトリの中身や実在のPR本文を送らない。続けて呼ぶときは1秒に1回ほどに抑える(並列で呼ぶと二次レート制限にかかる)
- PRのタイトル・本文・ブランチ名は `run:` に式で埋め込まず、環境変数で渡す(スクリプトインジェクション対策)。テストで検査している
- 判定のロジックを変えたら、`tests/test_pr_conventions.py` にケースを足し、CONVENTIONS.md の記述も同じPRで直す
- 再利用ワークフローの入力やジョブ名を変えたら、`templates/repo/` の雛形と README の呼び出し例も同じPRで直す(雛形はテストで検査している)
- 再利用ワークフローは、呼び出し側から `v1` タグで参照される。入力の削除や判定の厳格化など互換性を壊す変更は `v2` を切る。影響を受けるリポジトリは、PR本文には件数だけを書き、名前は書かない
- スクリプトは `APPLY=1` を付けない限り何も変えない。`APPLY=1` での実行と ruleset の作成・変更は、オーナーの明示の指示があるときだけ行う。ruleset の無効化は、指示があってもAIはしない(オーナーが行う)
- このリポジトリの必須チェックは `conventions / check`、`ci`、`node-ci-selftest / test`、`python-ci-selftest / test` で、ほかのリポジトリの `ci / test` とは名前が違う。設定を入れるときは、次のコマンドをそのまま使う。`REQUIRED_CHECKS` は既定への追加ではなく置き換えなので、チェックを増やすときも全部の名前を書く(テストで self.yml のジョブと照合している。付け忘れるとスクリプトが止まる)
  - `REQUIRED_CHECKS="conventions / check,ci,node-ci-selftest / test,python-ci-selftest / test" APPLY=1 scripts/apply_repo_settings.sh aikuwahara/.github --version-tags`
- 必須チェックを増やす・名前を変えるときは、そのジョブを足したPRのCIで実際のチェック名が報告され、成功したのを確かめてから、マージの前にそのPRのブランチでこのコマンドを入れ直す(そのPR自身にも新しいチェックが効く)。そのとき開いているほかのPRは、新しいジョブを持たないので、main を取り込むまでマージできなくなる
- `v1` を新しいリリースへ動かすのは、オーナーがタグの ruleset(protect-version-tags)を一時的に無効にして行い、終わったらすぐ有効に戻す。リリースを作るのは `vX.Y.Z` のタグだけで、`v1` には作らない
