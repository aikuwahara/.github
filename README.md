# .github

aikuwahara の全リポジトリで共通に使う規約・PRテンプレート・CIを置くリポジトリです(準備中)。

| ファイル | 役割 |
|---|---|
| [CLAUDE.md](CLAUDE.md) | このリポジトリで作業するAIエージェントへの指示(AGENTS.md はそのリンク) |
| `.github/workflows/pr-conventions.yml` | PRのタイトル・ブランチ名・本文・サイズを検査する再利用ワークフロー |
| `.github/workflows/self.yml` | このリポジトリ自身のPRの検査とテスト |
| `tests/test_pr_conventions.py` | 規約チェックのテスト |
