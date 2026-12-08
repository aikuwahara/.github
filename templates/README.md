# 新しいリポジトリへの導入手順

このディレクトリの雛形を使って、リポジトリに共通の規約とCIを入れる手順です。規約の本文は [CONVENTIONS.md](../CONVENTIONS.md) です。

## 雛形

| 雛形 | 置く場所 | 中身 |
|---|---|---|
| [repo/CLAUDE.md](repo/CLAUDE.md) | `CLAUDE.md` | AIエージェントへの指示。`{{ }}` を埋める。AGENTS.md は `ln -s CLAUDE.md AGENTS.md` で作る |
| [repo/README.md](repo/README.md) | `README.md` | 何か/なぜ作ったか/できること/使い方/構成/今後 |
| [repo/.github/workflows/pr-conventions.yml](repo/.github/workflows/pr-conventions.yml) | `.github/workflows/pr-conventions.yml` | PRの規約チェック(そのまま置く。2段構成なら `two-stage: true`) |
| [repo/.github/workflows/ci.node.yml](repo/.github/workflows/ci.node.yml) / [ci.python.yml](repo/.github/workflows/ci.python.yml) | `.github/workflows/ci.yml` | lint・テスト。どちらか一方を改名して置き、コマンドを合わせる |
| [repo/.github/dependabot.npm.yml](repo/.github/dependabot.npm.yml) / [dependabot.uv.yml](repo/.github/dependabot.uv.yml) | `.github/dependabot.yml` | 依存の更新(cooldown と `commit-message.prefix` 入り)。2段構成でも `target-branch` は書かない |
| [repo/.github/release.yml](repo/.github/release.yml) | `.github/release.yml` | リリースノートを型のラベルで分類する |

## 前提

- GitHub 上の main に、最初のコミットがあること。空のリポジトリには、PRの向き先がない。新しく作るなら `gh repo create <owner/name> --public --add-readme --clone`(private なら `--private`)で README だけのコミットを入れておく。手元で作った README だけのコミットを main に push するのは、ruleset を入れる前の初回だけの例外とする
- 雛形は、手順1から作業ブランチで作る。main にはコミットしない
- 手順のスクリプト(`scripts/…`)は、aikuwahara/.github を clone した作業コピーの直下で実行する。それ以外の `git` のコマンドは対象リポジトリの clone で実行し、`gh` は `--repo <owner/repo>` で対象を指定する(.github の clone のまま実行すると、.github にブランチやタグができてしまう)
- ラベル・設定(`APPLY=1`)・既定ブランチの変更とマージは、オーナーが行う。AIは、オーナーの明示の指示があるときだけ行う
- aikuwahara/.github に `v1` タグがあること(雛形のワークフローは `@v1` で呼ぶ)

## 手順

1. 作業ブランチ(例: `chore/adopt-conventions`)で雛形を置き、`{{ }}` を埋める。CLAUDE.md の検証コマンドが手元ですべて通ることを確かめる
   - 2段構成なら、`.github/workflows/pr-conventions.yml` の `with:` と `two-stage: true` のコメントを外す(作業ブランチから main への直接のPRを止める)
   - まだコードがない、または文書だけのリポジトリは ci.yml を置かず、dependabot は github-actions の項目だけを残す(CI の雛形は、package.json と lock、または pyproject.toml と uv.lock がないと落ちる)。手順4は `REQUIRED_CHECKS="conventions / check"` で入れる。あとで CI を足すPRでは、そのPRのCIが通ってから、マージの前に `REQUIRED_CHECKS="conventions / check,ci / test"` で入れ直す
2. ラベルを作る: `scripts/sync_labels.sh <owner/repo>` で内容を確かめてから、`APPLY=1` を付けて実行する(PRに型とサイズのラベルが付くようになる)
   - 2段構成なら、ここで GitHub 上の main から develop を作り(対象リポジトリの clone で `git fetch origin && git push origin origin/main:refs/heads/develop`)、既定ブランチにする(`gh repo edit <owner/repo> --default-branch develop`)。手順3のPRを含め、以降のPRは develop に向ける
3. 雛形一式を1つのPRで出す。PRのチェックで、実際のチェック名を確かめる(雛形どおりなら `conventions / check` と `ci / test`)
4. マージの前に、設定を揃える: `scripts/apply_repo_settings.sh <owner/repo> [--two-stage] [--private]` で内容を確かめてから、`APPLY=1` を付けて実行する。最初のコミットから規約どおりのマージ方法(件名はPRのタイトル、本文は空)にするため、マージより先に入れる。必須チェックは開いているPRの結果で満たされるので、この順でもマージできる
   - 手順3で確かめた名前が既定と違えば、`REQUIRED_CHECKS="名前1,名前2"` を付けて渡す(既定に足すのではなく置き換える)。CI を置かないリポジトリは `REQUIRED_CHECKS="conventions / check"`
   - 2段構成では `--two-stage` を付ける。既定ブランチが develop になっていないと、何も変えずに止まる
   - public のリポジトリでは、既定ブランチの保護(ruleset)と、外部からのPRの承認設定も入る。`--private` が実際の公開範囲と合わないと、何も変えずに止まる。公開範囲を変えたら、合う指定ですぐに入れ直す
   - private のリポジトリ(Free プラン)では ruleset を使えないので、マージ前にオーナーがチェックの結果を確かめる。2段構成のリリースPR(develop → main)も強制されないので、必ず「Create a merge commit」でマージする(スクワッシュすると develop と main の履歴が分かれ、次のリリースPRが衝突する)
5. そのPRをオーナーがマージする(作者のアドレスが規約 §9 のとおりであることを確かめる)
6. 最初の公開のときに、`gh release create v0.1.0 --repo <owner/repo> --generate-notes` でタグとリリースを一度に作る。タグは gh に作らせ、先に `git tag` で打たない(GitHub にすでにあるタグはそのまま使われ、push していないタグが手元にあると gh は止まる)
   - 2段構成では、develop → main のリリースPRをマージしてから `gh release create v0.1.0 --repo <owner/repo> --target main --generate-notes` とする(タグがまだないとき、`--target` がないとタグが develop に作られる。タグがすでにあると `--target` は使われない)

手順2・4のスクリプトは、どれも `APPLY=1` を付けない限り何も変えません。
1段構成で運用中のリポジトリを2段構成に移すときは、[README の「1段構成から2段構成への移行」](../README.md#1段構成から2段構成への移行)の手順で行います。
