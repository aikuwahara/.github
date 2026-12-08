# .github

aikuwahara の全リポジトリで共通に使う規約・PRテンプレート・CIを置くリポジトリです。
規約はできるだけ人の注意に頼らず、CIで検査します。規約の本文は [CONVENTIONS.md](CONVENTIONS.md) です。

| ファイル | 役割 |
|---|---|
| [CONVENTIONS.md](CONVENTIONS.md) | 開発規約の正本(コミット・ブランチ・PR・AIの関与・保護・依存更新・リリース・履歴) |
| [TOOLS.md](TOOLS.md) | 用途ごとに使う道具の台帳 |
| [pull_request_template.md](pull_request_template.md) | 既定のPRテンプレート(自前のテンプレートを持たないリポジトリに適用される) |
| [CLAUDE.md](CLAUDE.md) | このリポジトリで作業するAIエージェントへの指示(AGENTS.md はそのリンク) |
| `.github/workflows/pr-conventions.yml` | PRのタイトル・ブランチ名・本文・サイズを検査する再利用ワークフロー |
| `.github/workflows/node-ci.yml` / `python-ci.yml` | lint・テストの再利用ワークフロー(Node.js / Python + uv) |
| `.github/workflows/self.yml` | このリポジトリ自身のPRの検査とテスト(共通CIの自己テストを含む) |
| `tests/test_pr_conventions.py` | 規約チェックのテスト |
| [labels.json](labels.json) + `scripts/sync_labels.sh` | 共通ラベルと、その反映スクリプト |
| `rulesets/` + `scripts/apply_repo_settings.sh` | main とタグの保護ルール、マージ方法などの設定と、その反映スクリプト |
| `.github/release.yml` | リリースノートを、PRのラベル(型)ごとに分類する設定 |
| `tests/test_repo_consistency.py` | ラベル・保護ルール・スクリプト・PRテンプレート・規約の文書が食い違っていないかのテスト |
| `tests/fixtures/` | 共通CIの動作確認用の小さなプロジェクト(依存なし) |
| [templates/](templates/README.md) | 新しいリポジトリへの導入手順と雛形 |

## 各リポジトリからの使い方

新しいリポジトリに入れるときは [templates/README.md](templates/README.md) の手順に従ってください。呼び出し部分だけを抜き出すと次のとおりです。

規約チェック(すべてのリポジトリ):

```yaml
# .github/workflows/pr-conventions.yml
name: pr-conventions
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]
    branches: [main, develop]
permissions:
  contents: read
jobs:
  conventions:
    permissions:
      contents: read
      pull-requests: write
    uses: aikuwahara/.github/.github/workflows/pr-conventions.yml@v1
    # develop→main の2段構成なら:
    # with:
    #   two-stage: true
```

lint・テスト(Node.js):

```yaml
# .github/workflows/ci.yml
name: ci
on:
  pull_request:
    branches: [main, develop]
  push:
    branches: [main, develop]
permissions:
  contents: read
jobs:
  ci:
    uses: aikuwahara/.github/.github/workflows/node-ci.yml@v1
    with:   # 入力: working-directory / node-version / lint-command / test-command / build-command
      lint-command: "npm run lint && npm run format:check"
      test-command: "npm test"
      build-command: "npm run build"
```

lint・テスト(Python + uv。既定のコマンドは ruff と pytest を使うので、開発用の依存に入れておく):

```yaml
# .github/workflows/ci.yml
name: ci
on:
  pull_request:
    branches: [main, develop]
  push:
    branches: [main, develop]
permissions:
  contents: read
jobs:
  ci:
    uses: aikuwahara/.github/.github/workflows/python-ci.yml@v1
    # 入力: working-directory / lint-command / test-command(build-command はない)
```

必須チェックの名前は、呼び出し側のジョブ名と呼び出し先のジョブ名をつないだ `conventions / check` と `ci / test` になります。ジョブ名を変えたときや CI を置かないときは、設定のスクリプトに `REQUIRED_CHECKS` で実際の名前を渡します(下の「スクリプト」)。
再利用ワークフローは `v1` タグで参照します。互換性のない変更をしたら `v2` を切ります。

## スクリプト

どちらも、`APPLY=1` を付けない限り実行内容を表示するだけです。

```bash
scripts/sync_labels.sh <owner/repo>
[REQUIRED_CHECKS="名前1,名前2"] scripts/apply_repo_settings.sh <owner/repo> [--two-stage] [--private] [--version-tags]
```

- 必須チェックは、既定では `conventions / check` と `ci / test` です。名前が違うリポジトリでは `REQUIRED_CHECKS` で渡します。渡した名前は既定に足されるのではなく、既定と置き換わります。CI を置かないリポジトリは `REQUIRED_CHECKS="conventions / check"` にします。このリポジトリ自身に使うコマンドは [CLAUDE.md](CLAUDE.md) にあります(`REQUIRED_CHECKS` を付け忘れると止まります)
- `APPLY=1` のときは、何かを変える前に既定ブランチ・公開範囲・ruleset の一覧を読みます。2段構成かどうかや `--private` が実際と合わないとき、既存の ruleset の必須チェックが `REQUIRED_CHECKS` なしで既定に置き換わるときは、何も変えずに止まります。変えるときは ruleset を先に入れ、マージ方法などの設定はその後にします。途中で失敗したら、ここまでに変えたものを表示します(同じコマンドをもう一度実行すれば揃います)
- 公開範囲を変えたら(private → public など)、合う指定ですぐに実行し直します。public にしたのに `--private` のままだと、保護の ruleset が入りません
- `--two-stage`(develop→main の2段構成)では、main(マージコミットだけ)と develop(スクワッシュとマージコミット)を別々の ruleset で保護します。main に入るのをリリースPR(develop から)に限るのは、呼び出し側の `two-stage: true` による規約チェックです。先に既定ブランチを develop にしておく必要があります

### 1段構成から2段構成への移行

protect-main がすでにあるリポジトリは、次の順で移します。ruleset と既定ブランチの変更はオーナーが行います。コマンドは、対象リポジトリの clone(`gh` は `--repo` で対象を指定)と、このリポジトリの clone(`scripts/`)で実行します。

1. GitHub 上の main から develop を作る(対象リポジトリの clone で `git fetch origin && git push origin origin/main:refs/heads/develop`)
2. 既定ブランチを develop に変える(`gh repo edit <owner/repo> --default-branch develop`)。protect-main は既定ブランチを対象にしているので、ここから手順3が終わるまで main は保護されません。手順2と3の間を空けないでください
   - 変えられないときだけ、オーナーが protect-main を一時的に無効にしてから変える(Settings → Rules → Rulesets → protect-main の Enforcement status を Disabled)。force push を禁止する ruleset があると、既定ブランチを変えられないことがあるため
3. すぐに `APPLY=1 scripts/apply_repo_settings.sh <owner/repo> --two-stage` を実行する。必須チェックを既定から変えているリポジトリは、今の名前を `REQUIRED_CHECKS` で付ける(付け忘れると止まります)。protect-main は main だけを対象にして有効に戻り、protect-develop ができる。途中で止まったら、原因を直して同じコマンドをもう一度実行する
4. develop に向けたPRで、呼び出し側の `.github/workflows/pr-conventions.yml` の `with:` に `two-stage: true` を入れてマージする。これがないと、作業ブランチから main への直接のPRがチェックを通る(main の ruleset が縛るのはマージ方法だけ)
5. 移行の前から main に向けて開いているPRは、`gh pr edit <番号> --repo <owner/repo> --base develop` で develop に向け直す
