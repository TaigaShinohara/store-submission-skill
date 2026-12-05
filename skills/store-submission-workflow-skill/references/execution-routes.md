# 実行経路の振り分け

使い方：案件の開始時に、対象ストアの経路をこの表で確定する。自動化の可否は変わるため、案件ごとに公式ドキュメントで再確認する。表は 2026-11-13 時点の実務整理（未再確認）。

## 経路の3分類

- **A 公式API / CLI（利用者の環境で実行）**：下書き作成、素材投入、ビルド紐付けなどを公式 API や fastlane 等で行う。**AI は鍵や認証情報を使わない**ため、AI は値を含まないコマンドや設定の雛形（環境変数名だけ）を手順書で渡し、利用者が自分の環境で実行して、秘密を含まない結果だけを共有する。
- **B ブラウザ操作**：管理画面を、利用者がログイン済みのブラウザセッションで操作する。下書きと入力は進められ、確定操作は止まる。パスワードと認証コードは利用者が入力する。
- **C 手作業のみ**：利用者の環境や端末でしかできない。手順書で渡す。

秘密情報と鍵の扱いは [secrets-and-keys.md](secrets-and-keys.md)。申告の確定、提出の確定、支払い、規約同意はどの経路でも承認ゲートで止まる。

## ストア別

### Apple App Store（App Store Connect）

- 経路：A（App Store Connect API、fastlane 等）と B の併用。
- C に切り分けるもの：Developer Program の登録と本人確認、規約と税・銀行、証明書とプロビジョニングの作成、Xcode での署名ビルドとアップロード、API キーの作成と保管、2要素認証の承認。
- 注意：EU 配信がある場合のトレーダー情報など、アカウント側の義務は公式で確認する。

### Google Play（Play Console）

- 経路：A（Google Play Developer API の Edits、fastlane supply 等）と B の併用。初回のアプリ作成と申告フォームの一部は管理画面が確実。
- C に切り分けるもの：開発者登録と本人確認、サービスアカウントの作成と鍵の生成・保管、署名鍵の生成と Play App Signing の登録、クローズドテストのテスター集めと期間の消化。
- 注意：本番トラックへの公開確定は止まる。テストトラックへの投入と本番公開を分けて扱う。

### Chrome Web Store

- 経路：主に B。Developer Dashboard で ZIP 投入、掲載情報、Privacy practices、配布設定を入力する。公開 API は限定的なので、自動化できると確認できた部分だけ A に寄せる。
- C に切り分けるもの：登録料の支払い、2段階認証の設定、拡張機能のビルドと ZIP 化。
- 注意：権限の正当化（Privacy practices）が審査の中心。`permission-justifications.md` をそのまま使える形にしておく。

### Microsoft Store（Partner Center）

- 経路：主に B。名前予約、パッケージ投入、各申告、掲載を Partner Center で入力する。提出 API は条件付きなので、使えると確認できた場合だけ A。
- C に切り分けるもの：開発者登録と本人確認、MSIX のパッケージングと署名設定、WACK 等のローカル検証。
- 注意：初回提出は Partner Center で行う前提の案内がある。自動化だけで初回を済ませようとしない。

### 未整備のストア（先に store-review-readiness-skill のマトリクスへ行を追加する）

- Firefox Add-ons、Edge Add-ons、Samsung Galaxy Store、Amazon Appstore、Steam、直接配布（自サイト、GitHub Releases 等）。
- 行を作る前に提出を始めない。Chrome 版などの流用可否は、そのストアの行を作ってから項目ごとに判断する。直接配布は、署名と公証（macOS）、署名（Windows）など OS 側の要件を別途判定する。
