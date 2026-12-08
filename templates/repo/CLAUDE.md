# CLAUDE.md

AIエージェント(Claude Code / Codex など)がこのリポジトリで作業するときの指示書です。AGENTS.md はこのファイルへのリンクです。
共通の規約は https://github.com/aikuwahara/.github/blob/main/CONVENTIONS.md が正本です。作業の前に読んでください。ここには、このリポジトリ固有のことだけを書きます。

## 概要

{{1〜2文: 何をするものか。README の「何か」と同じ内容}}

## 検証コマンド(完了条件)

変更したら以下をすべて実行し、すべて成功してから「完了」と報告すること。CI(`.github/workflows/ci.yml`)も同じものを実行する(雛形の ci.yml は、lint とフォーマットの確認を lint-command にまとめている)。

| 目的 | コマンド |
|---|---|
| 依存のインストール | `{{npm ci / uv sync --locked}}` |
| lint | `{{npm run lint / uv run ruff check .}}` |
| フォーマット | `{{npm run format:check / uv run ruff format --check .}}` |
| テスト | `{{npm test / uv run pytest -q}}` |
| ビルド | `{{npm run build / なし}}` |

動作確認(`{{npm run dev → http://localhost:5173 など}}`)は完了条件に入れない。終わらないコマンドなので CI でも実行しない。起動して確かめたら、止めてから報告する。

## 構成

{{主要なディレクトリと役割を5〜15行。詳しくは docs/ へ}}

```
{{tree}}
```

## 作業ルール

- **PRのマージは、オーナーの明示の指示があるまで行わない。** PRを作るところまでが作業
- マージを指示されたときの方法: 通常のPRはスクワッシュ、統合PRと2段構成のリリースPR(develop → main)はマージコミット(規約 §3)
- main(と develop)へ直接pushしない。作業ブランチ → PR
- ブランチ名は `<型>/<短い説明>`(例: `feat/search-filter`)。`claude/…` や `codex/…` の自動名は、push する前に `git branch -m` で変える
- PRのタイトルは `<型>: <日本語の件名>`(60字以内、末尾に句点なし)。本文は `## 問題` / `## 変更` / `## テスト` / `## セルフチェック` で、どれも空にせず、セルフチェックは全項目チェックする(CIで検査)
- 本文は既定のテンプレート https://github.com/aikuwahara/.github/blob/main/pull_request_template.md を写して埋める。`gh pr create --body` / `--body-file` ではテンプレートは自動で入らず、clone にも含まれない。取得: `gh api repos/aikuwahara/.github/contents/pull_request_template.md -H 'Accept: application/vnd.github.raw+json' > <一時ファイル>`。埋めてから `gh pr create --body-file <一時ファイル>` で出す
- PRは小さく分ける(目安: 変更400行以下)
- AIが作ったコミットには `Co-Authored-By:` の行を付け、PR本文の末尾に使ったツールを1行で書く
- force push と、push 済みの履歴の書き換えはしない
- APIキー・トークン・パスワード・個人情報を、コード・ログ・PR・issue・コミットに書かない。見つけたら作業を止めて報告する
- 公開のPR・issue・コミットに、private リポジトリの名前や中身、ローカルのパス・ユーザー名・マシン名を書かない
- 依存を追加するときは、理由をPR本文の「変更」に書く
- **コードを変えたら、同じPRでこのファイルと README を更新する**

## このリポジトリ固有の決まり

{{例: 公開してはいけないディレクトリ(.gitignore 済み)、外部サービスへのアクセスの方針、データの扱い、2段構成かどうか}}
