# 開発規約(aikuwahara の全リポジトリ共通)

この文書が規約の正本です。各リポジトリの CLAUDE.md はここを参照します。
規約はできるだけCIで検査します。「検査」の列が「CI」のものは、守られていないとPRのチェックが失敗します。
新しいリポジトリに入れる手順と雛形は [templates/](templates/README.md) にあります。

## 1. コミットとPRのタイトル

| 項目 | 規約 | 検査 |
|---|---|---|
| 形式 | `<型>: <件名>`。範囲を書くときは `<型>(<範囲>): <件名>`。互換性を壊す変更は `:` の直前に `!` を付ける(`feat!: …`。範囲があれば `feat(api)!: …`) | CI(PRタイトル) |
| 型 | `feat`(機能)/ `fix`(修正)/ `docs`(文書)/ `refactor`(挙動を変えない整理)/ `test`(テスト)/ `chore`(雑務・依存・設定)/ `ci`(CI) | CI |
| 範囲 | 半角英小文字・数字・ハイフン | CI |
| 件名 | 日本語を含める。60字以内。末尾に句点(`。` `．` `.`)を付けない | CI |
| 例 | `feat: 検索に期間の絞り込みを追加` / `fix(api): 401のときログイン画面に戻す` | − |

既定ブランチ(2段構成では develop)へはスクワッシュで取り込み、そのコミットの件名にはPRのタイトルを使います(リポジトリ設定 `squash_merge_commit_title=PR_TITLE`)。そのため、作業ブランチの中のコミットの書式は検査しません。2段構成の main へは、リリースPRをマージコミットで取り込みます(§8)。

## 2. ブランチ

| 項目 | 規約 | 検査 |
|---|---|---|
| 形式 | `<型>/<短い説明>`。issue があれば `<型>/<番号>-<短い説明>` | CI(形式だけ。issue があるかどうかは見ない) |
| 説明 | 半角英小文字・数字・ハイフンで、英字を1文字以上含める。区切りは `/` だけ | CI |
| 例 | `feat/search-filter`、`fix/123-login-redirect` | − |
| 例外 | `develop`(main へのリリースPR)、Dependabot の `dependabot/…` | − |
| AIツールの自動ブランチ | `claude/…` や `codex/…` は、push する前に `git branch -m` で規約の名前に変える | CI(PRを作った時点で検査) |
| 取り消し | GitHub の「Revert」ボタンは規約外のタイトルとブランチ名を作るので使わない。`fix/revert-<内容>` のブランチで `fix: 〜を取り消す` のPRを出す | CI |

## 3. PR

- 小さく分ける。目安は変更400行以下(超えるとCIが警告する。統合PRは例外)。超えるときは、分けない理由を本文に書く
- 本文は `## 問題` / `## 変更` / `## テスト` / `## セルフチェック` の4つの見出し。どれも空にしない(CI)
- CIは本文を GitHub での表示に合わせて読む。コードブロック・HTMLブロック・HTMLコメントの中の見出しとチェック項目は数えない(コードブロックとHTMLブロックは、表示される中身があれば節の中身として数える)。段落の続きでない行を4字以上字下げすると、コードブロックになる(リストの中では、項目の本文の位置から数える)。引用(`>`)の中の見出しとチェック項目も数えない
- セルフチェックは全項目をチェックする。当てはまらない項目は「該当なし」と書いてチェックする。項目を消すとCIが落ちる(既定のテンプレートは7項目: https://github.com/aikuwahara/.github/blob/main/pull_request_template.md)。チェック項目は `- [x] 文` の形にする(`[x]` の後ろに空白と文字がないと、GitHub ではチェック項目にならない)
- 本文はテンプレートを写して埋める。`gh pr create --body` や `--body-file` で本文を渡すとテンプレートは自動では入らず、各リポジトリの clone にも含まれない。取得するには `gh api repos/aikuwahara/.github/contents/pull_request_template.md -H 'Accept: application/vnd.github.raw+json'`
- オーナーの判断を待つPRには `needs-decision` ラベルを付ける
- **マージはオーナーが行う。** AIエージェントはPRを作るところまで。AIがマージするのは、オーナーが内容を確かめたうえで、PRを指定して明示的に指示したときだけ(方法は下の表のとおり)
  - 注意: AIはオーナーのアカウントの資格情報で動くので、この決まりは技術的には強制されていない(CLAUDE.md の指示で守らせている)。強制するには、AI専用のアカウントを用意して、承認1件を必須にする必要がある(未導入)
- AIが作ったPRは、オーナーが差分を読んでからマージする。オーナーが自分で書いたPRは、AIにレビューさせ、指摘への対応をPRに残す
- ワークフロー・テスト・スクリプトを変えるPRでは、そのPRの中の検査が自分自身を書き換えられる。チェックが緑でも、差分で確かめる
- マージの方法

| PR | 方法 |
|---|---|
| 通常のPR | スクワッシュ |
| 履歴ごとの統合PR(`integration` ラベル) | マージコミット |
| 2段構成のリリースPR(develop → main) | マージコミット |

## 4. AIの関与の記録

- AIエージェントが作ったコミットには、メッセージの末尾に `Co-Authored-By: <AIの名前> <アドレス>` の行を付ける
- AIが書いたPRの本文の末尾には、使ったツールを1行で書く(例: `🤖 Generated with [Claude Code](https://claude.com/claude-code)`)
- 今の設定(スクワッシュの本文を空にする)では、これらは main のコミットには残らず、PRとPRの中のコミットに残る

## 5. 公開範囲と保護

| ルール | public リポジトリ | private リポジトリ(Free プラン) |
|---|---|---|
| 直接pushの禁止(PR経由のみ) | ruleset で強制 | 強制できない(運用で守る) |
| force push・削除の禁止 | ruleset で強制 | 強制できない |
| 必須チェック | `conventions / check` と `ci / test`(名前が違うリポジトリや CI のないリポジトリは、スクリプトの `REQUIRED_CHECKS` で置き換える)。GitHub Actions が報告したものだけを有効とする | CIは動くが、失敗してもマージは止まらない。オーナーがマージ前に結果を確かめる |
| 未解決のレビューコメント | 残っているとマージできない | − |
| 例外(bypass) | なし | − |
| 外部(fork)からのPR | ワークフローを動かす前に、毎回オーナーの承認を必要にする | − |

- どのリポジトリでも、ワークフローの GITHUB_TOKEN は既定で読み取りだけにし、Actions にPRを承認させない
- 設定は `scripts/apply_repo_settings.sh` で揃える(private は `--private`、2段構成は `--two-stage`)
- 公開範囲を変えたら(private → public など)、合う指定ですぐに設定を入れ直す(public なのに `--private` のままだと、保護の ruleset が入らない)

## 6. 依存の更新

- **Dependabot に固定**する(GitHub に組み込み済みで、追加のアプリが要らない)
- 公開から待つ日数(cooldown): パッチ3日・マイナー7日・メジャー14日。GitHub Actions は7日
- `dependabot.yml` では必ず `commit-message.prefix` を付ける(通常は `chore(deps)`、GitHub Actions は `ci(deps)`)。付けないと、PRのタイトルが型の規約に合わずCIが落ちる。雛形: [npm](templates/repo/.github/dependabot.npm.yml) / [uv](templates/repo/.github/dependabot.uv.yml)
- Dependabot のPRは、タイトルと本文を Dependabot が自動で作るので、件名の日本語・文字数と本文の検査を免除する(型とブランチ名は検査する)。免除するのは `dependabot[bot]` だけ
- セキュリティ更新は待たない(cooldown は通常の更新にだけ効く)。セキュリティ更新は `scripts/apply_repo_settings.sh` で有効にする
- 更新のPRもふつうのPRと同じく、CIが通ってからオーナーがマージする(自動マージはしない)

## 7. タグとリリース

- 版は `vMAJOR.MINOR.PATCH`。アプリやツールは、最初の公開を `v0.1.0` とする
- 再利用ワークフローを提供する aikuwahara/.github だけは `v1.0.0` から始め、呼び出し側が参照するメジャータグ `v1` を、互換性のある最新のリリースに合わせる
- 節目(機能のまとまり・公開・大きな変更)で `gh release create vX.Y.Z --generate-notes` を実行し、タグとリリースノートを一度に作る。分類は各リポジトリの `.github/release.yml` で、PRのラベル(型)ごとに分ける([雛形](templates/repo/.github/release.yml))
- `vX.Y.Z` のタグは `gh release create` に作らせ、先に `git tag` で打たない(GitHub にすでにあるタグはそのまま使われ、`--target` は無視される。push していないタグが手元にあると、gh は止まるか、`--target` を付けた場合は別のタグを作る)
- aikuwahara/.github の `v*` タグは ruleset(protect-version-tags)で削除と付け替えを禁止している(新しく作ることは止めない)。メジャータグ `v1` にはリリースを作らない
  - 作る: `v1.0.0` のリリースを作った後に `git fetch origin --tags && git tag v1 'v1.0.0^{commit}' && git push origin refs/tags/v1`
  - 動かす(オーナーが行う): protect-version-tags を一時的に無効にしてから `git tag -f v1 'vX.Y.Z^{commit}' && git push -f origin refs/tags/v1` を実行し、すぐに有効に戻す

## 8. develop と main

- デプロイ先があるリポジトリだけ、`develop`(検証)→ `main`(本番)の2段にする。それ以外は `main` の1本
- 2段のリポジトリでは、既定ブランチを `develop` にする。作業ブランチ → `develop` へPR。リリースのときに `develop` → `main` へPRを出し(タイトル例: `chore: v0.2.0 をリリース`)、マージコミットで取り込む
- 作業ブランチから main への直接のPRは、CIが落とす(呼び出し側で `two-stage: true` を指定する)
- main はリリースPRのマージコミットだけを受け付ける。develop はスクワッシュとマージコミット(マージの方法は `--two-stage` の ruleset で、main へのPRの元を develop に限るのは呼び出し側の `two-stage: true` の規約チェックで強制)
  - ruleset で強制できるのは public のリポジトリだけ。private(Free プラン)では強制できないので、リリースPRは必ず「Create a merge commit」でマージする(スクワッシュすると develop と main の履歴が分かれ、次のリリースPRが衝突する)
- 始めるときは、main から develop を作って既定ブランチを develop にし、そのあとで `scripts/apply_repo_settings.sh --two-stage` を実行する(既定ブランチが develop でなければ、スクリプトは何も変えずに止まる)
- すでに protect-main がある1段構成のリポジトリを移すときは、[README の「1段構成から2段構成への移行」](README.md#1段構成から2段構成への移行)の手順で行う。develop を作って既定ブランチを変え、すぐに `--two-stage` を実行する(その間 main は保護されない)。そのあと呼び出し側に `two-stage: true` を入れ、main に向いている開いたPRを develop に向け直す
- Dependabot のセキュリティ更新とPRの既定の向き先は既定ブランチ(develop)になる。`dependabot.yml` に `target-branch` は書かない(書くと、セキュリティ更新に `commit-message.prefix` が効かなくなる)
- リリースのタグは main に打つ: `gh release create vX.Y.Z --target main --generate-notes`(タグがまだないとき、`--target` がないと既定ブランチの develop の先頭に作られる。タグがすでにあると `--target` は使われない)
- 2段のリポジトリでは、マージ後のブランチの自動削除を使わない(develop を消さないため)

## 9. 作者名とメールアドレス

- 作者名は `aikuwahara`、メールはオーナーの git の設定(`git config --global user.email`)のアドレスを使う
- GitHub 上で作られるコミット(スクワッシュマージ)の作者も同じアドレスにする。CLI でマージするときは `gh pr merge --squash --author-email <そのアドレス>` を使い、Web でマージするときは、マージ画面に表示される作者のアドレスを確かめてからマージする
- git の設定がないときにマシン名から自動で作られるアドレスでコミットしない(コミットの前に `git config user.email` を確かめる)

## 10. CLAUDE.md

- 各リポジトリの直下に置く([雛形](templates/repo/CLAUDE.md))。AGENTS.md は CLAUDE.md へのシンボリックリンクにする(どのAIツールでも同じものを読む)
- 書くこと: 概要、検証コマンド(完了条件)、構成、この規約への参照とそのリポジトリ固有の決まり、作業ルール(少なくとも「PRのマージはオーナーの明示の指示があるまでしない」)
- 200行以内を目安にし、詳しい設計は `docs/` に分ける
- コードの変更と同じPRで更新する(CIでは確かめられないので、セルフチェックの項目で確認する)

## 11. 道具

- 使う道具は [TOOLS.md](TOOLS.md) に記録する。乗り換えるときは、理由と比較を TOOLS.md に書くPRを先に出す
- 頻繁に替えない(目安: 同じ用途の道具の変更は半年に1回まで)

## 12. 履歴と公開範囲

- push 済みの履歴は書き換えない(force push はしない)。まだ push していない作業ブランチの整理(rebase・amend)はしてよい
- 例外は、`v1` などのメジャータグの付け替え(§7 の手順で行う)と、下の流出への対応で要る書き換えだけ。どちらもオーナーが行う(AIエージェントはしない)
- 公開リポジトリのPR・issue・コミットには、private リポジトリの名前や中身、ローカルのパス・ユーザー名・マシン名を書かない
- 公開してはいけないものを公開してしまった場合(オーナーが行う): ①キー・トークン・パスワードは、まず無効化して再発行する。多くはこれで足り、履歴の書き換えは要らない ②再発行できないもの(個人情報、private リポジトリの名前や中身、ローカルのパス、第三者の機密情報など)は、PR・issue・コメントの本文なら、直してから編集履歴のその版を消す(Delete revision from history)。コミットに入ったなら、ruleset(protect-main。2段構成では protect-develop も、aikuwahara/.github では protect-version-tags も)を一時的に無効にして履歴を書き換え、すぐ有効に戻す。書き換える前に、開いているPRをマージかクローズする。PR・issue のタイトルは、直しても変更の記録に元の値が残る。PRのブランチ名は、ブランチを消してもPRに残る。どちらも利用者には消せないので、issue は削除し(個人アカウントのリポジトリではオーナーだけができる)、PR は GitHub Support に削除を頼む。PRのタイトルは、マージで作られるコミットの件名と作成済みのリリースノートにも入るので、コミットは上の手順で書き換え、リリースノートは `gh release edit` で直す。編集履歴は、漏れた内容が見える版をすべて消す。フォークに入ったものは自分では消せない ③履歴を書き換えたら、PRの参照やキャッシュに古いコミットが残るので、GitHub Support に削除を依頼する(対応してもらえるのは、再発行では危険を解消できない機密データだけ)
