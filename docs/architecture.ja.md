# アーキテクチャ

> For the English version, see [architecture.md](architecture.md).

## 概要

analyze-loudness は YouTube 動画とローカル音声ファイルの音声ラウドネスを ITU-R BS.1770 (国際電気通信連合のラウドネス測定の勧告。以下 BS.1770) と EBU R128 (欧州放送連合のラウドネスの勧告) に準拠して分析するツール。
コマンドラインインターフェース (CLI) のツールとしてローカルで実行でき、Windows / macOS のグラフィカルユーザーインターフェース (GUI) アプリケーション (pywebview) としても提供する。

画面の表示には pywebview を使う。ローカルの Hypertext Transfer Protocol (HTTP) サーバーは、進捗と解析結果を JavaScript Object Notation (JSON) 形式で順次返す。1 行に 1 個の JSON オブジェクトを送るこの形式を newline-delimited JSON (NDJSON) と呼ぶ。
入力がウェブ上のアドレス (Uniform Resource Locator、URL) の場合、アプリは yt-dlp の Python 用アプリケーションプログラミングインターフェース (API) を使って音声をダウンロードする。

```mermaid
graph LR
    A["pywebview<br>(WebView2 / WebKit)"] -->|"HTTP<br>127.0.0.1:random"| B["ローカル HTTP サーバー<br>(src/analyze_loudness/gui.py)"]
    B -->|"POST /analyze<br>NDJSON ストリーム"| C["解析パイプライン"]
    C --> D["yt_dlp.YoutubeDL API<br>(音声のダウンロード)"]
    C --> E["ffmpeg<br>(ebur128 の解析)"]
    E --> F["stderr の解析"]
    F --> G["JSON の結果"]
    G --> A
```

## モジュール

### CLI ツール (`src/analyze_loudness/`)

| モジュール | 役割 |
|--------|---------------|
| `src/analyze_loudness/cli.py` | argparse + 処理の流れ、static-ffmpeg の PATH の設定 |
| `src/analyze_loudness/download.py` | ソースの解決 (`resolve_source`: URL は `download_audio()`、ローカルファイルはそのパス)、ネットワークパスの拒否 (`is_network_path`)、GUI が受け付ける拡張子 (`AUDIO_EXTENSIONS`)、ffprobe での長さの取得 (`probe_duration`)。`vendor/py-analyze-common/src/analyze_common/download.py` の `download_audio()` (`yt_dlp.YoutubeDL` の Python API でのダウンロード + タイトルの取得)、`compute_middle()`、`is_url()`、`sanitize_filename()` を再公開する |
| `src/analyze_loudness/analysis.py` | ffmpeg ebur128 の stderr の解析、numpy での統計 |
| `src/analyze_loudness/plot.py` | matplotlib の 4 段の図の生成 (集計表、タイムライン、ヒストグラム、セグメント)、比較の図 (`plot_compare`) |
| `src/analyze_loudness/compare.py` | 単体結果 JSON の組み立て (`build_result`)・検証 (`validate_single`)、比較 JSON の組み立て (`build_compare`)・検証 (`validate_compare`)、切り詰めた範囲の統計 (`truncated_stats`) |

### GUI アプリケーション (`src/analyze_loudness/gui.py`)

| 部品 | 役割 |
|-----------|---------------|
| `AnalyzeHandler` | py-analyze-common の `GuiHandler` (`vendor/py-analyze-common/src/analyze_common/server.py`) を継承。`GuiHandler` が frontend と `/common/*` の配信、Host と Content-Type の検査、`/browse`・`/save-image`・`/settings`・`/update/*` を受け持ち、このアプリの状態 (`updater()`・`ui_settings()`・`window()`・`dialog_lock()`・`exit_for_update()`) を渡す |
| `do_POST()` | `/analyze`, `/compare`, `/save`, `/load`, `/upload` と `GuiHandler` のエンドポイント (`_shared_handlers()`) のルーティング。Host の検査 (`_check_host`) と Content-Type の検査 (`_check_content_type`) |
| `_handle_upload()` | ドロップされたファイルを一時ディレクトリ `_upload_dir` に保存 |
| `_run_analysis()` | キャッシュがあればその結果の、無ければダウンロード、probe、ebur128 (計時)、統計、結果の NDJSON ストリーム |
| `_handle_save()` | JSON 保存 (ネイティブファイルダイアログ) |
| `_handle_compare()` | 2〜6 本の単体結果を受け取り、比較 JSON と切り詰めた範囲の統計を返す |
| `_handle_load()` | JSON 読み込み + バリデーション (ネイティブファイルダイアログ)。比較 JSON は統計を添えて返し、キャッシュには入れない |
| `_exit_now()` | macOS の更新で bundle を入れ替えた後の終了。atexit の後始末を行ってから `os._exit(0)` |
| `_speed_factor` | 実行時に校正する速度係数。分析時間から次回の推定時間を算出 |
| `main()` | Windows AppUserModelID 設定 (`set_app_user_model_id`、タスクバーアイコン反映) + Windows の mutex の保持 (`hold_instance_mutex`) + `_HTTPServer` (`ThreadingHTTPServer`、127.0.0.1:0) 起動 + pywebview ウインドウ表示 |
| `UPDATE_CONFIG` (`src/analyze_loudness/update.py`) | 自動更新でのこのアプリの情報: 製品名、リポジトリ、公開鍵、一時ディレクトリの接頭辞、mutex 名 |

### フロントエンド (`frontend/`)

| ファイル | 役割 |
|------|---------------|
| `frontend/index.html` | シングルページアプリケーション (SPA) の入口、ローカルの vendor ファイル |
| `frontend/main.js` | fetch の流れ、NDJSON の進捗の解析、Document Object Model (DOM) の描画、保存・読み込み・画像の取り込み、テーマの切り替え、言語の切り替え、キャンセル (AbortController)、`_addTip` でのツールチップの取り付け、比較の待ち行列 (`compareQueue`) と比較表示 (`renderCompare`) |
| `frontend/theme.js` | `isDark()`, `getTheme()`: テーマの判定 + チャートの色の提供 (比較トラックの 6 色 `trackColors` を含む) |
| `frontend/i18n.js` | en / ja DICT。py-analyze-common の `/common/i18n.js` がこれを `window.i18n.t / setLang / onChange / applyStatic` にする。続く `/common/boot.js` が Cascading Style Sheets (CSS) の描画前にテーマと言語を `<html>` に付け、`/common/ui.js` (アイコン、テーマ切り替えボタンの描画、タイトルのボタン、待ち行列の行、結果のタイトル行、ツールチップ、ボタン幅、ドロップ時のオーバーレイの文字、エラー行) は `frontend/main.js` の前に読む |
| `frontend/gate.js` | `computeGate()`: BS.1770 の絶対 / 相対ゲートを `series.M` から再構成 |
| `frontend/charts/timeline.js` | uPlot の時系列 (60 フレーム移動平均、GATE レーン、テーマ対応)。比較用 `renderCompareTimeline` (トラックごとの線と GATE 帯、線の右端にトラック番号) |
| `frontend/charts/histogram.js` | Canvas の密度ヒストグラム (テーマ対応、タイトルは HyperText Markup Language (HTML) 側)。比較用 `renderHistogramCompare` (トラックごとの輪郭線、最頻ビンにトラック番号) |
| `frontend/charts/segments.js` | Canvas の 5 分セグメント棒グラフ (テーマ対応、タイトルは HTML 側)。比較では `frontend/main.js` がトラック色を渡してトラックごとに 1 枚描く |
| `frontend/style.css` | CSS 変数 + `[data-theme="dark"]` のルール、紫のアクセント (#9C27B0) |
| `frontend/vendor/` | uPlot.iife.min.js, uPlot.min.css (同梱) |

### 共通のユーティリティ (`src/analyze_loudness/__init__.py`)

| 関数 | 役割 |
|----------|---------------|
| (import 時) | `vendor/py-analyze-common/src` を `sys.path` に加える |
| `_ffmpeg_kwargs()` | py-analyze-common の `ffmpeg_kwargs()`。オペレーティングシステム (OS) ごとの subprocess の引数 (Windows frozen mode ではコンソールウインドウを非表示にする) に `LC_ALL=C` と `LANG=C` を加える |
| `_json_safe()` | py-analyze-common の `json_safe()`。NaN / Infinity を再帰的に None にする |
| `_find_executable()` | py-analyze-common の `find_executable()`。PATH のうち絶対パスの項目で見つけたプログラムの絶対パス、無ければ None |

## ディレクトリ構成

```mermaid
graph LR
    root["analyze-loudness/"]
    root --> wf[".github/workflows/"]
    wf --> wf_issue["issue-auto-assign.yml<br>新規 Issue の担当者に semnil を追加し、PR で割り当てテストを実行する"]
    wf --> wf_ci["ci.yaml<br>PR / push<br>Python パッケージと frontend/*.js のカバレッジを付けて pytest を走らせ、両方を Codecov へ上げる<br>apt のパッケージファイルと Playwright のブラウザーをキャッシュし、保存するのは PR 以外の走行だけ"]
    wf --> wf_rel["release.yaml<br>v* タグ / タグに対する workflow_dispatch"]
    wf --> wf_tag["tag-release.yml<br>master への push の CI が成功した後、またはコミットを渡した workflow_dispatch で: それが版上げなら、そのコミットにタグを付けて release.yaml を起動する"]
    wf --> wf_ffw["ffmpeg-watch.yml<br>毎日、semnil/ffmpeg-macos-build の新しいリリース、BtbN/FFmpeg-Builds の Windows 向けの新しい系列、<br>最新のリリースと違う yt-dlp の固定値 (Dependabot が動かす) のどれかを検出し、<br>版上げの PR を (ffmpeg の固定値が変わるときは、その更新の PR に続けて)<br>GitHub App のトークンで作って、レビューなしでマージする<br>detect が接続できないときは、自分自身を dispatch して別のランナーで detect をやり直す (3 回まで)"]
    wf --> wf_fbd["ffmpeg-build-dispatch.yml<br>毎日、GitHub App のトークンで semnil/ffmpeg-macos-build に repository_dispatch のイベント check-upstream を送り、<br>そのリポジトリの、sources.json より新しい FFmpeg・libopus・dav1d のリリースの確認を起動する (そのリポジトリは自分のスケジュールを持たない)"]
    wf --> wf_chk["workflow-checks.yml<br>全ての PR で、uses: の SHA 固定と同一リポジトリ参照の規則を検査する"]
    wf --> wf_chkt["workflow-checks-test.yml<br>その検査のフィクスチャのテスト、dependabot-auto-merge.yml のトリガー・条件・自動マージの判定のテスト、<br>tag-release.yml のタグ付けの手順のテスト、ffmpeg-watch.yml の land の手順と detect のやり直しのテストを走らせる"]
    wf --> wf_dam["dependabot-auto-merge.yml<br>先頭の 1 コミットだけで、Dependabot だけが書き、GitHub (web-flow) がコミットし、署名が検証済みの Dependabot の PR に対して、Python 依存 (uv) またはサブモジュールの更新と、<br>GitHub Action の semver の patch / minor の更新に自動マージを予約する。必須チェック auto-merge"]
    root --> ght[".github/tests/"]
    ght --> ght_issue["issue-auto-assign.test.cjs<br>gh の代用で割り当て・除外 Issue・既存の担当者・API エラーを確認する"]
    ght --> ght_sh["workflow-checks-test.sh<br>偽の gh とフィクスチャの git ツリーで workflow-checks.yml を走らせるテスト"]
    ght --> ght_am["dependabot-auto-merge-test.sh<br>dependabot-auto-merge.yml が全ての PR で走り、その手順だけが Dependabot の PR に限られること、<br>どの更新とコミット (作者、数、最後のコミットが先頭か、誰がコミットしたか、署名が検証済みか) に対して<br>その手順が自動マージを予約するか取り消すかを、偽の gh で確かめるテスト"]
    ght --> ght_tag["tag-release-test.sh<br>偽の gh とフィクスチャのリポジトリで tag-release.yml の検査とタグ付けの手順を走らせるテスト"]
    ght --> ght_land["ffmpeg-watch-land-test.sh<br>呼び出しごとのトークンで答えを変える偽の gh とフィクスチャのリポジトリで ffmpeg-watch.yml の land の手順を、<br>偽の CLI で detect の手順を、そして detect の次の試行の dispatch を走らせるテスト"]
    root --> r_dep[".github/dependabot.yml<br>毎日 00:00 JST に、GitHub Actions、py-analyze-common のサブモジュール<br>(Dependabot の既定の 3 日の cooldown なし)、Python 依存 (uv。<br>yt-dlp と yt-dlp-ejs は 1 つの PR、pyobjc-core と pyobjc-framework-* は別の 1 つの PR) の版を更新する"]
    root --> r_claude["AGENTS.md"]
    root --> r_readme["README.md"]
    root --> r_readme_ja["README.ja.md"]
    root --> r_pyproj["pyproject.toml<br>CLI ツール (pip install -e #quot;.[dev]#quot;)"]
    root --> req["requirements/<br>release.txt, release-build.txt, sign-manifest.txt: リリースのジョブが入れる、ハッシュで固定したパッケージ。<br>uv が pyproject.toml と .in ファイルから生成する (Pinned release dependencies)"]
    root --> src["src/analyze_loudness/"]
    src --> src_init["__init__.py<br>vendor の sys.path 注入、SCHEMA_VERSION"]
    src --> src_main["__main__.py"]
    src --> src_cli["cli.py<br>argparse + 全体の処理の流れ (CLI)"]
    src --> src_gui["gui.py<br>pywebview + ローカル HTTP サーバー (GUI)"]
    src --> src_dl["download.py<br>yt_dlp.YoutubeDL API、ローカルファイルの解決 (resolve_source)、ffprobe での長さの取得"]
    src --> src_ana["analysis.py<br>ebur128 の stderr の解析、compute_stats"]
    src --> src_cmp["compare.py<br>単体 / 比較の JSON の組み立てと検証、切り詰めた範囲の統計"]
    src --> src_upd["update.py<br>自動更新でこのアプリを表す値 (UPDATE_CONFIG: 製品名、リポジトリ、公開鍵、mutex 名)"]
    src --> src_plot["plot.py<br>matplotlib の図の生成 (CLI のみ)"]
    root --> fe["frontend/"]
    fe --> fe_idx["index.html"]
    fe --> fe_main["main.js<br>fetch + NDJSON の進捗 + DOM の描画 + テーマの切り替え"]
    fe --> fe_theme["theme.js<br>getTheme(): チャートの色の提供 (ライト / ダーク)"]
    fe --> fe_gate["gate.js<br>computeGate(): series.M から再構成する BS.1770 のゲート"]
    fe --> fe_i18n["i18n.js<br>en/ja の DICT。py-analyze-common の /common/i18n.js がこれを window.i18n (t / setLang / onChange) にする"]
    fe --> ch["charts/"]
    ch --> ch_tl["timeline.js<br>uPlot のラッパー (テーマ対応、GATE レーンのプラグイン)"]
    ch --> ch_hist["histogram.js<br>Canvas のヒストグラム (テーマ対応、内部にタイトルなし)"]
    ch --> ch_seg["segments.js<br>Canvas のセグメントバー (テーマ対応、内部にタイトルなし)"]
    fe --> fe_css["style.css<br>CSS 変数 + [data-theme=#quot;dark#quot;] のルール"]
    fe --> fe_vendor["vendor/<br>uPlot (同梱)"]
    root --> t["tests/"]
    t --> t_init["__init__.py"]
    t --> t_conf["conftest.py<br>py-analyze-common の analyze_common.testing に、このリポジトリとパッケージを指させることも行う"]
    t --> t_ana["test_analysis.py"]
    t --> t_flow["test_analysis_flow.py<br>GUI の HTTP エンドポイントを通した、分析・ストリーミング・キャッシュの契約"]
    t --> t_cmp["test_compare.py"]
    t --> t_cli["test_cli.py"]
    t --> t_clis["test_cli_single.py<br>実際のローカル音声を使う単一ソースの CLI の分析と、その出力の図"]
    t --> t_dl["test_download.py"]
    t --> t_gui["test_gui.py"]
    t --> t_plot["test_plot.py"]
    t --> t_pkg["test_package.py<br>パッケージが sys.path に 1 度だけ入れる vendor/py-analyze-common の項目"]
    t --> t_upd["test_update.py<br>UPDATE_CONFIG と、それに一致する installer.iss / spec / release.yaml"]
    t --> t_ffb["test_ffmpeg_binary.py<br>PATH の ffmpeg / ffprobe をアプリのパーサーで読む<br>(EXPECT_FFMPEG_DIR が同梱のバイナリーを指す)"]
    t --> t_rwf["test_release_workflow.py<br>release.yaml が配布物の中の ffmpeg / ffprobe に test_ffmpeg_binary.py を走らせる。<br>書き込めるのは create-release だけで、それは Python を走らせない。UPDATE_SIGNING_KEY を持つジョブのトークンは読み取り専用で、<br>ハッシュで固定した yt-dlp だけを入れる。Developer ID の identity は codesign の直前に取り込み、<br>codesign が終わると削除する。リリースのジョブはパッケージを requirements/*.txt からだけ入れ、<br>ビルドの道具を SHA256 を照合してから入れる。requirements/release.txt は pyproject.toml を満たし、<br>どの requirements/*.txt も、自分の固定値を制約にして解決すると、同じ環境マーカーの下で、固定しているパッケージとちょうど同じになる<br>(py-analyze-common の analyze_common.testing.release_workflow を走らせる)"]
    t --> t_font["test_chart_font.py<br>どのスクリプトも独自のフォントを名指ししない (analyze_common.testing.chart_font を走らせる)"]
    t --> t_ejs["test_yt_dlp_ejs.py<br>入っている yt-dlp-ejs の版 (major.minor) とスクリプトのハッシュが、入っている yt-dlp の受け付けるものである<br>(analyze_common.testing.yt_dlp_ejs を走らせる)"]
    t --> t_tpl["test_third_party_licenses.py<br>THIRD_PARTY_LICENSES.txt が書く OS ごとの ffmpeg のライセンスと macOS のビルドのソースの在りか、<br>macOS のビルドがリンクするライブラリーの項目、そこが指すライセンスの全文と、それを同梱する spec / installer.iss<br>(analyze_common.testing.third_party_licenses を走らせる)、spec が build_assets/ffmpeg.json を THIRD_PARTY_LICENSES.txt と同じ階層に同梱すること、<br>macOS では libopus と dav1d の項目が指す ffmpeg-NOTICES.txt も同梱すること"]
    t --> t_fe["test_frontend.py<br>Playwright のヘッドレス Chromium のランナー"]
    t --> t_chart["test_chart_rendering.py<br>実際のチャートのスクリプトを Chromium で描画し、そのピクセルを書き出す<br>スクロールバーが出ても消えても、チャートを列の幅に合わせ、ツールチップをその左に収める"]
    t --> t_static["test_static_server.py<br>数を限った接続の集中の間も、最初のアセットが配信される"]
    t --> t_jsc["js_coverage.py<br>--js-coverage を付けると、Playwright のテストが走らせる frontend/*.js の V8 のカバレッジを LCOV で書く<br>(analyze-spectrum のものと同じファイル)"]
    t --> t_jsct["test_js_coverage.py<br>js_coverage.py: V8 の範囲と行の対応付け、書き出す LCOV<br>(analyze-spectrum のものと同じファイル)"]
    t --> tf["frontend/"]
    tf --> tf_html["test_ui.html<br>テストハーネスのページ (DOM + スタブ)"]
    tf --> tf_js["test_ui.js<br>ブラウザーで走る UI の状態のテスト"]
    root --> docs["docs/"]
    docs --> docs_arch["architecture.md"]
    docs --> docs_arch_ja["architecture.ja.md"]
    docs --> docs_shot["screenshot.png"]
    root --> vend["vendor/py-analyze-common/<br>git submodule (sys.path 注入で使う)"]
    root --> r_build["build.py<br>ビルドスクリプト: py-analyze-common の analyze_common.build にこのアプリの名前を渡したもの<br>(アセットのダウンロード + PyInstaller + Inno Setup / DMG)"]
    root --> r_spec["analyze-loudness.spec<br>PyInstaller の spec"]
    root --> r_iss["installer.iss<br>Inno Setup のスクリプト"]
    root --> r_lic["THIRD_PARTY_LICENSES.txt<br>同梱するライセンスのファイル"]
    root --> r_gpl["licenses/<br>GPL v3、LGPL v2.1、libopus と dav1d のライセンスの全文 (THIRD_PARTY_LICENSES.txt が指す。<br>spec が同じ階層に同梱する)"]
    root --> ba_pin["build_assets/ffmpeg.json<br>OS ごとに同梱する ffmpeg / ffprobe の系列と、macOS のビルドの URL / SHA256<br>(spec が THIRD_PARTY_LICENSES.txt と同じ階層に同梱し、THIRD_PARTY_LICENSES.txt はこれで macOS のビルドのリリースを指す)"]
    root --> ba_sum["build_assets/checksums.json<br>同梱する uPlot のファイルの版と SHA256"]
    root --> ba_icon["build_assets/icon_draft.svg<br>icon.ico / icon.png / icon.iconset の元 (PYTHONPATH=vendor/py-analyze-common/src python -m analyze_common.icons build_assets)"]
    root --> ba["build_assets/bin/<br>ffmpeg, ffprobe, deno と、build_assets/ffmpeg.json が指すときは macOS の ffmpeg-NOTICES.txt (git 管理外)"]
```

## データの流れ

### CLI

単一のソースはコンソール出力と Portable Network Graphics (PNG) の図で終わる。

```mermaid
graph LR
    A["URL かローカルファイル"] --> B["resolve_source()<br>URL は yt_dlp.YoutubeDL (opus の抽出)"]
    B --> C{"--duration<br>指定あり?"}
    C -->|Yes| D["ffprobe で probe_duration()<br>compute_middle()"]
    C -->|No| E["ffmpeg -af ebur128<br>(stderr の解析)"]
    D --> E
    E --> F["compute_stats<br>(numpy)"]
    F --> G["コンソール出力 +<br>matplotlib の PNG"]
```

### GUI

```mermaid
graph TD
    A["POST /analyze<br>{url, duration?}"] --> L{"_cache_get()<br>キャッシュにある?"}
    L -->|Yes| I["NDJSON の result イベント<br>(meta + title + summary + series)"]
    L -->|No| B["resolve_source()<br>URL は yt_dlp.YoutubeDL の download_audio()"]
    B --> C["probe_duration()<br>ffprobe"]
    C --> D{"duration<br>指定あり?"}
    D -->|Yes| E["compute_middle()"]
    D -->|No| F["run_ebur128()<br>ffmpeg -af ebur128"]
    E --> F
    F -->|"time.monotonic()"| G["_speed_factor の更新"]
    G --> H["build_result()<br>numpy の compute_stats()、続けて _cache_put()"]
    H --> I
    I --> J["ブラウザーの描画<br>uPlot + Canvas"]
    J --> K["Save JSON / Save Image / Load JSON"]
```

### ローカルファイル

GUI の入力欄と CLI は、URL かローカルファイルのパスを受け取る。

- **URL かパスか**: GUI では、`://` を含むか `javascript:` で始まる入力は URL で、http(s) でなければならない。それ以外はローカルのパスとして扱う。サーバーでは `src/analyze_loudness/gui.py` の `/analyze` がこの規則を当て、ページでは `frontend/main.js` の `_sourceKind()` がそのミラーである。
- **断るパス**: `\\` か `//` で始まる UNC パスとデバイスパス、`.` / `..` を適用すると `\??\` で始まる NT 名前空間のパス (`\??\UNC\host\share\...`、`\.\??\...`) は、パスを解決する前、ファイルがあるかを調べる前に断る (GUI か CLI が分析する音源は `src/analyze_loudness/download.py` の `is_network_path()`、ページは `_sourceKind()` の `"network"`)。保存した JSON は `meta.source_url` にこの形のパスを持つことがあり、Load JSON はその値を入力欄に戻す。Windows では、ホストを名指すパス (`\\host\share\...`、`\\?\UNC\host\share\...`) を解決するか開くと、そのホストへ接続する。ローカルのドライブを名指すデバイスパス (`\\?\C:\...`、`\\.\C:\...`) も断る。
- **結果の中**: パスは絶対パスにし (`local_path()`)、そのまま `meta.source_url` に入れる。タイトルは拡張子を除いたファイル名。
- **キャッシュ**: ローカルファイルのキャッシュのキーは更新日時を含むので、書き換えたファイルは分析し直す。`/load` が読んだ結果のうち、音源がローカルのものはキャッシュに入れない。
- **ドロップしたファイル**: `/upload` は、終了時に消す一時ディレクトリへファイルを置く。そのため、その結果の `meta.source_url` は一時ディレクトリの中のパスになる。

### 比較モード

2〜6 本の結果を先頭から重ね、一番短いトラックの長さで全トラックを切り詰めて比べる。

- **入力**: 送信ボタンを押すと、入力欄の音源を待ち行列へ移す (`frontend/main.js` の `_queueUrlInput()` が `compareQueue` へ入れる)。待ち行列にある音源は入力欄に残り、`+ Add Track` はそれを `err.duplicate_track` で断る。1 行なら単体の分析で (JSON の行は分析せずに表示する)、行が結果を持つ。2 行以上なら比較で、待ち行列と入力欄を合わせて 2 本以上あるときボタンは Compare になる (`_effectiveTrackCount()`。ラベルは、入力欄の `input` イベントと Browse の後にも書き直す)。
  待ち行列には `+ Add Track` で URL とローカルファイルのパス、ドロップしたファイル (待ち行列が空のときに 1 ファイルだけドロップすると、入力欄に入る)、待ち行列が空でないときの Load JSON で保存済みの単体 JSON も入る (その要求は `{"queue": true}` を送り、サーバーはその結果を URL のキャッシュに入れない。結果は行が持つ)。
  待ち行列と、入力欄にある待ち行列にない音源を合わせて `MAX_TRACKS` まで数える。それを超えるトラックは上限のエラーで断り、ドロップはそのファイルで止まる。
  比較では、結果を持たない行を `/analyze` で順に分析し、全トラックを `/compare` へ送る。
  `+ Add Track`、行の削除、Load JSON、待ち行列に加わるドロップしたファイルは、待ち行列にトラックが残るときに表示中の結果を消す (`_maybeInvalidateResults()`)。Clear All は結果とステータスの行を消す。行を動かすと、表示中の比較の順番も入れ替わる (`_moveTrack()`)。
  単体の結果を表示しているときに入力欄がその `source_url` と同じなら、`+ Add Track` は表示中の結果そのものを
  行に持たせる (`/load` のキャッシュは URL ごとに最後に読んだ結果だけを持つため、URL で引き直すと別の結果に入れ替わりうる)。
  CLI は位置引数を 2〜6 個受け取り、`.json` で終わるローカルパスを保存済みの単体 JSON として読む。
  比較では `--duration` を受け付けない。
- **切り詰め**: `src/analyze_loudness/compare.py` の `common_frames()` が一番短いトラックの最終時刻 (+ 半フレーム) までのフレーム数を
  各トラックで数え、その最小値で全トラックの `series` を切る。全トラックのフレーム数が揃うので、
  タイムラインは 1 本の時間軸を共有する。
- **統計は Python の 1 か所で計算する**。切り詰めた範囲の Integrated・Short-term (S) / Momentary (M) の中央値と 10 / 90 パーセンタイル (P10 / P90)・無音率は
  `src/analyze_loudness/compare.py` の `truncated_stats()` が保存済みの系列から算出し、`/compare` と `/load` の応答に `stats` として添える。ページはこの値を表示する。
  比較 JSON には保存しない。True Peak とラウドネスレンジ (LRA) は系列から算出できない (True Peak) か ffmpeg と同じ値になる保証がない
  (LRA) ため、各トラックの全長の値を「(full)」と明示して表示する。
- **切り詰めた範囲の Integrated は相対ゲートを切り詰めた範囲で計算し直す**。全長の `summary.gate_threshold`
  を使わない。ffmpeg 9.0.2 で、全長の系列 M の先頭 T 秒から再計算した値と、同じ音声を `-t T` で測った
  ffmpeg の Integrated (`ebur128=metadata=1` の `lavfi.r128.I`、小数 3 桁) を照合した結果、
  4 本の音声 (33 秒〜144.5 分) × T = 20 / 37.3 / 60 / 300 / 1800 / 3600 秒のうち音声より短い 17 件で
  差は最大 0.014 ラウドネスユニット (LU)。全長の `gate_threshold` を流用すると最大 2.92 LU ずれる。
  `-t T` で測った t / M / S は全長の先頭フレームと一致する (差 0)。
  フロントエンドの GATE 帯も `computeGate(M, t, null)` で相対ゲートを計算し直す。
- **比較 JSON** (schema 3): `{"meta": {...}, "compare": {"truncate_sec": T, "tracks": [単体結果, ...]}}`。
  各トラックの `summary` は全長の値、`series` は切り詰めた範囲。一番上に `summary` / `series` を置かないので、
  schema 2 以前の版は「missing summary or series」で読み込みを拒む。読み込みの分岐は `compare` の有無で行う。
  待ち行列が空でないときの比較 JSON の読み込みは拒否する。
- **サイズの上限**: `/compare` の要求本文は 64 MiB まで (`_MAX_BODY`)。保存済みの単体 JSON 9 本
  (43,092〜116,299 フレーム) を区切り無しで書き出すと 1 フレーム 18.2〜18.5 バイトで、6 トラック × 各 1010 分
  まで送れる。GUI と CLI は比較 JSON をインデント付きで保存し、3 トラック・12,123 フレームの比較 JSON で
  1 フレーム 56.4 バイト。その大きさで 6 × 1010 分の比較を保存しても開けるよう、`/load` の上限
  (`_MAX_LOAD_BYTES`) を 210 MiB にしている。
- **トラックの区別**: 色は `frontend/theme.js` の `trackColors` (ライト / ダーク各 6 色、チャート背景とのコントラスト比は
  最小 3.05)。色だけに頼らないよう、タイムラインの線の右端・ヒストグラムの最頻ビン・GATE 帯のラベル・
  セグメントの見出しにトラック番号を描く。CLI の図はライトの 6 色 (`src/analyze_loudness/plot.py` の `TRACK_COLORS`) を使う。

## 所要時間の目安 (10 分の音声)

| 段階                      | 時間    |
|---------------------------|---------|
| yt_dlp API での音声のダウンロード | 3〜8 秒 |
| ffmpeg ebur128            | 約 11 秒 |
| stderr の解析 + JSON      | 1 秒未満 |
| **合計**                  | **約 20 秒** |

## GUI

### エンドポイント

| エンドポイント | メソッド | 説明 |
|----------|--------|-------------|
| `/analyze` | POST | URL から音声をダウンロードするか、ローカルファイルをそのまま使い、EBU R128 の分析を行う。応答は NDJSON ストリーム |
| `/save` | POST | 分析結果の JSON をネイティブのファイルダイアログで保存する |
| `/save-image` | POST | チャートを合成した PNG (base64) をネイティブのダイアログで保存する |
| `/compare` | POST | 2〜6 本の単体結果を最短のトラックに切り詰めた比較 JSON と、切り詰めた範囲の統計 (`stats`) を返す |
| `/load` | POST | ネイティブのダイアログで JSON を選び、結果をもう一度表示する。比較 JSON には `stats` を添え、単体結果のキャッシュには入れない。待ち行列にトラックがある間にページが送る `{"queue": true}` 付きで読んだ単体結果も、キャッシュには入れない: データごと待ち行列に加わるか、上限ではページが断る |
| `/browse` | POST | ネイティブのダイアログでローカルの音声ファイルを選び、そのパスを返す |
| `/upload` | POST | ドロップされたファイル (本文はそのまま、名前は `X-Filename`) を一時ディレクトリに置き、そのパスを返す。上限 500 MB。拡張子は `src/analyze_loudness/download.py` の `AUDIO_EXTENSIONS` に従う |
| `/common/settings.js` | GET | py-analyze-common の `settings.js` の前に、設定ファイルに保存されたテーマ・言語・タイトルの表示 (`window.analyzeSettingsStored`) を付けて返す。読み込みのたびに設定ファイルを読む (`Cache-Control: no-store`) |
| `/settings` | POST | `{"theme": ...}`・`{"lang": ...}`・`{"titles": "show" \| "hide"}` のちょうど 1 つをアプリの設定ファイルに保存し、保存後の `{"theme", "lang"}` を返す (`titles` は `hide` の間だけ付く)。それ以外は 400。書き込めないときは 500 |
| `/update/status` | POST | 実行中の版 (`current`)、このビルドが更新を適用できるか (`supported`)、「起動時に確認」の設定 (`launch_check`) を返す |
| `/update/settings` | POST | `{"launch_check": bool}` をアプリの設定ファイルに保存し、保存後の値を返す。bool 以外は 400。書き込めないときは 500 |
| `/update/check` | POST | 最新の Release の `latest.json` を確認する。新しい版があれば `{"available": true, "version"}`、無ければ `{"available": false}`。失敗は 502 |
| `/update/install` | POST | `{"version"}` を取得し、署名を検証して適用し (直前の確認が報告した版だけを受け付ける)、`{"restarting": true}` を返してアプリを終了する。失敗は 500。macOS で入れ替えの後に再起動できないときは、`{"installed": true, "restart_error"}` を返して動き続ける |

POST は Content-Type が `application/json` (`/upload` は `application/octet-stream`) のときだけ受け付け、それ以外は 415。`/analyze`、`/compare`、`/save`、`/save-image`、`/load` は、JSON でない本文に 400 (`Invalid JSON body`) を返す。Host と Content-Type の検査、`/browse`、`/save-image`、`/settings`、`/update/*`、`/common/*` のファイルは py-analyze-common の `GuiHandler` (`analyze_common/server.py`) から来ており、`AnalyzeHandler` がそれを継承してこのアプリの状態 (`updater()`、`ui_settings()`、`window()`、`dialog_lock()`、`exit_for_update()`) を渡す。

### 通信モデル

GUI の `/analyze` エンドポイントは `application/x-ndjson` でストリーミング応答する:

```
{"type":"progress","stage":"download","message":"Downloading audio..."}
{"type":"progress","stage":"download","message":"Downloaded","name":"Video Title"}
{"type":"progress","stage":"analyze","message":"Running EBU R128 analysis...","estimate_sec":12,"duration_sec":600}
{"type":"progress","stage":"stats","message":"Computing statistics..."}
{"type":"result","data":{...}}
```

入力の検証の失敗 (URL/duration の型/範囲不正) は HTTP 400 + JSON で返す。
それ以降のダウンロード・解析フェーズで発生したエラーは **HTTP 200 + NDJSON `{"type":"error","error":"..."}`** として返る。
応答ヘッダー送信後に HTTP ステータスを変更できないための設計上の契約であり、クライアントは HTTP ステータスだけでなく NDJSON の `type` フィールドで成否を判定する。
`Content-Length` / `Transfer-Encoding: chunked` は付与せず、フレーム境界は `Connection: close` で確定させる。

警告イベント (ffmpeg が 0 以外で終了したときに送る。ステータス欄に表示し、stderr から解析できた分で処理を続ける):
```json
{"type":"warning","message":"ffmpeg exited with code 1"}
```

結果イベント:
```json
{
  "type": "result",
  "data": {
    "meta": {
      "schema_version": 3,
      "version": "1.0.0",
      "analyzed_at": "2026-04-03T12:34:56+00:00",
      "source_url": "https://www.youtube.com/watch?v=..."
    },
    "title": "Video Title",
    "summary": {
      "duration_sec": 600, "frames": 5999,
      "integrated": -18.1, "true_peak": 0.8, "lra": 9.3,
      "gate_threshold": -28.5,
      "short_term": { "median": -19.4, "mean": -20.5, "p10": -24.1, "p90": -15.4 },
      "momentary": { "median": -20.8, "mean": -21.3, "p10": -26.9, "p90": -14.4 },
      "silence_pct": 1.0
    },
    "series": { "t": [...], "S": [...], "M": [...] }
  }
}
```

### キャンセル

分析中に Analyze ボタンが Cancel に変化 (赤色)。`AbortController.signal` を `fetch()` と `readNdjsonStream()` に渡し、
`readNdjsonStream()` が `ReadableStream` の reader を取り消して、キャンセル時にストリーム読み取りを中断。
`_setBusy()` が `_isBusy` フラグを立て、Load JSON・Browse・`+ Add Track`・Clear All のボタンを無効化し、二重実行を防止。

### テーマ

CSS 変数 (`--bg`, `--text`, `--accent` 等) + `[data-theme="dark"]` でテーマを切り替え。既定は `auto`。
このアプリと analyze-spectrum で同じ CSS 変数と規則は、py-analyze-common の `common.css` (`vendor/py-analyze-common/src/analyze_common/web/common.css`) にある。サーバーはそれを `/common/common.css` で配信し、PyInstaller の spec は `analyze_common/web` に同梱する。`frontend/index.html` はそれを `frontend/style.css` より先に読み込む。`frontend/style.css` は、残りの変数 (アクセントカラーなど) とこのアプリの規則を持つ。変数の名前は両アプリで同じ (`--text`、`--bg-card`、`--text-secondary`、`--text-muted` 等)。
`frontend/style.css` の狭い画面向けの `@media` は、`h1` をツールバーの下に置き (幅 1080px 以下)、小さくする (幅 480px 以下)。
`frontend/theme.js` の `getTheme()` がチャート描画時のカラーパレットを返す。チャートの色はここだけにある。テーマを切り替えると、チャートを描き直す。
画面の右上に固定したピル型のボタン (太陽 / 三日月 / 半分を塗った円の Scalable Vector Graphics (SVG)。analyze-spectrum も使う py-analyze-common の `analyze_common/web/ui.js` の `_createThemeIcon()` が作る) で light、dark、auto をサイクル。
`auto` は OS の `prefers-color-scheme` に追従し、`matchMedia` の `change` イベントでリアルタイム反映。
選択はアプリの設定ファイル (`settings.json`) の `theme` に `/settings` で保存し、`/common/settings.js` が次の起動のページへ `window.analyzeSettings.theme` として渡す
(webview の localStorage が次の起動に残らない理由は「起動時に確認」の保存先と同じ)。`main()` はウィンドウの背景色も同じ値から決め (`UiSettings.background_color()`)、macOS ではページが描かれるまでその色を見せる (`create_window()` の直後に呼ぶ `show_window_color_until_paint()`。WKWebView が最初の描画まで描く白を消す。その仕組みは `vendor/py-analyze-common/AGENTS.md` の「Theme and language settings」にある)。
保存に失敗したときは、選んだテーマのまま、ステータス欄にエラーを出す。

### i18n (言語)

`frontend/i18n.js` は en / ja の辞書を持つ。先に読み込む py-analyze-common の `analyze_common/web/i18n.js` (`/common/i18n.js`) が、それを `window.i18n` にする。

- 表とチャートの表示項目 (`table.*`、`chart.*`、`gate.*`、`summary.frames`、`summary.min` 等) は、analyze-spectrum と同じく英語だけにする。ja の辞書も、これらのキーには英語の値を持つ。ボタン・ステータス・エラーメッセージなど、ほかの画面の文字列には日本語訳がある。
- 選んだ言語は、テーマと同じ設定ファイルの `lang` に `/settings` で保存し、次の起動のページへ `window.analyzeSettings.lang` として渡す。何も保存されていないときは `navigator.language` に従う (`ja*` は ja、それ以外は en)。
- 静的な要素の文字列は、DOMContentLoaded と言語の切り替えのたびに `data-i18n*` 属性から入る。`frontend/main.js` が状態に応じて文字列を書く要素 (テーマのボタンの `aria-label`、送信ボタンの文字列と `aria-label`) は、そのたびに固定の文字列へ戻ってしまうので、この属性を持たない。`frontend/main.js` が、読み込み時と `window.i18n.onChange` で書く。

### タイトルを伏せる

ツールバーの先頭にある目のボタンは、音源のタイトル・URL・ファイルのパスを伏せる。仕組みは py-analyze-common の `docs/architecture.ja.md` の「Hidden titles」にある。このアプリでは:

- `frontend/main.js` の `_shownTitle()` と `_shownTrack()` が、単体の結果の見出しと、比較のトラックの名前を返す。画面と保存する画像の両方で使う。日時の行には音源を出さない
- `_exportStem()` は、単体の結果を保存するファイルの名前を分析の日時にする。比較のファイルの名前には、どちらの状態でもタイトルが入らない
- エラーの行と保存した JSON は、音源を伏せない

### 自動更新

更新の流れ、検証するもの、OS ごとの適用は [py-analyze-common の自動更新の文書](https://github.com/semnil/py-analyze-common/blob/main/docs/auto-update.ja.md) にある。このリポジトリが持つのは `src/analyze_loudness/update.py` の `UPDATE_CONFIG` と、`src/analyze_loudness/gui.py` の終了処理 (`_exit_now()`) である。

## チャート

### GATE レーン

Integrated は BS.1770 の絶対ゲート (-70 LUFS、loudness units relative to full scale) と相対ゲート (絶対ゲート通過ブロックの平均 -10 LU) を
越えた 400 ms ブロックだけを集計する。
タイムラインでは、グラフと横軸の目盛りのラベルの間に、高さ 12 px の GATE 帯を表示する。
除外ブロックを琥珀色 (相対ゲート以下) / スレート (絶対ゲート以下) で表す。

- **ffmpeg のウォームアップ 3 フレームを除外する**。100 ms ごとに出力されるが Momentary 窓は 400 ms
  のため、t = 0.1 / 0.2 / 0.3 は窓が埋まらず無音フロア -120.7 になる。ゲート対象ブロックではないので
  `_firstGatedIndex()` が `series.t` から先頭を判定し、統計の分母からも外す。
  先頭は `t[0]` から数えるので、`-ss` で切り出した部分でも成り立つ。
  実測で 36 秒クリップの無音 0.91% はすべてこのフレームだった (除外すると 0.00%)。
  Short-term の窓のウォームアップはこれより長い ([無音のしきい値](#無音のしきい値))。
- **相対ゲートは `summary.gate_threshold` (schema 2) を使い、無ければ `series.M` から再計算する**
  (`frontend/gate.js` の `computeGate(M, t, threshold)`)。schema 1 の保存済み JSON はフォールバック経路に乗る。
  再計算した Integrated は保存済み JSON 13 本すべてで保存値と 0.05 LU 以内で一致する。
  最長ファイル (116,299 ブロック) で `computeGate` は 1.03 ms から 0.25 ms になった。
  ffmpeg の値は小数 1 桁に丸められているため 2 経路の結果は完全一致せず、しきい値ちょうどに乗った
  ブロックの判定だけが変わる (実測最大 303 / 95,957 ブロック = 算入率で 0.3 ポイント)。
  13 本中 12 本で、ffmpeg の丸めたしきい値から求めた Integrated は、`series.M` から再計算したしきい値で求めたものと同じか、それより ffmpeg の値に近い。
- **`series.M` と `series.t` の長さが違うときは帯を出さない**。ブロックを時間軸に対応づけられないため。
- **色**は、canvas 用が `frontend/theme.js` の `gateTrack` / `gateOut` / `gateSilent`、凡例のチップ用が `frontend/style.css` の CSS 変数 `--gate-track` / `--gate-out` / `--gate-silent`。
- **プロット領域は不変**。x 軸の `gap` / `size` とチャート高さを同じ 11 px ずつ広げて帯の場所を作るため、
  帯の有無でプロットの外接矩形は 2160x540 device px のまま変わらない (実測)。
- **1 画素列に算入・除外が混在する場合は除外として描く**。
  この丸めのため、長尺では帯の塗り面積が実際の除外率を上回る (61-193 分の実ファイルで
  除外 10-25% に対し帯の塗り 27-80%)。x 軸をドラッグズームすると 1 列あたりのブロック数が減り、
  帯は実際の除外区間に収束する。
- 数値サマリー (算入率 / 除外率 / しきい値) はチャート直下の `.gate-caption` に置き、
  合成した PNG には summary テキストの 1 行として焼き込む。

### チャートのタイトル

各チャート (タイムライン、2 つのヒストグラム、セグメント) のタイトルは、analyze-spectrum と同じく、チャートの上に置く HTML の `<h3 class="chart-title">` である。canvas の中にも描くと (`ctx.fillText`、uPlot の `title:` オプション)、画面でも保存する画像でも二重になる。`captureImage()` が、`chartCanvasRefs` の各項目 (`{canvas, label}`) の `label` を、合成した PNG のチャートの上に書くためである。
タイトルには `_addTip()` でツールチップ (`tip.chart_timeline`、`tip.chart_histogram`、`tip.chart_segments`) が付く。チャートの `role="img"` ノードに対するタイトルの位置は [チャートの `role="img"` の配置](#チャートの-roleimg-の配置) にある。

### チャートの幅

各チャートは、描くときの箱の幅を取る。その後でページの縦のスクロールバーが出たり消えたりすると (結果の残りの部分や後の変更でページが高く・低くなったとき)、結果の列 (`#results`) の幅が `resize` イベント無しに変わる。そのとき `frontend/main.js` の `_fitCharts()` が、uPlot のチャートにはラッパーの幅を与え直し (`setSize`)、canvas の幅が変わった canvas のチャートは描き直す (`chartCanvasRefs` の canvas のチャートの項目は、描く呼び出し `draw()` と、最後に描いたときの幅を持つ)。`_fitCharts()` は、チャートを描き終えるたびに (ページがそれで描かれる前に) 走り、`#results` を見る `ResizeObserver` を通して、列の大きさが変わった次のフレームでも走る。

## テスト

### フロントエンドの UI テスト

`tests/frontend/test_ui.html` + `tests/frontend/test_ui.js` は `tests/test_frontend.py` (Playwright + ヘッドレス Chromium) を通して走る。確かめるのは `fmt`、`_setBusy`、`_addTip`、テーマと言語の切り替え、/analyze + /load の fetch のモックの経路、辞書のキーの網羅など。ハーネスは、更新の確認の JSON の応答が通常のときと遅れるときの両方で走る。インストールを受け入れるケースは、インストールのリクエストを待ってからその中身を調べる。`test_frontend.py` は、パーセントエンコードした非 ASCII のアップロードのファイル名も、アプリケーションのページを通して確かめる。静的なサーバーとアプリケーションのページのサーバーは、リクエストの待ち列の大きさを共有する。`test_static_server.py` は最初に HTML を配信し、その後、数を限った接続の集中の中でスクリプトの応答の本文を確かめ、その集中が接続し終わるまで最初の accept を保留する。`tests/frontend/test_ui.html` は、言語を決めるためと保存を確かめるために、`window.analyzeSettings` のスタブ (言語 en、テーマ light。保存は送らずに記録する) を `frontend/i18n.js` の前に置く。`tests/conftest.py` の `_isolated_settings` は、各テストのアプリの設定ファイルを一時フォルダーに向ける。

ブラウザーのテストを飛ばすのは、Playwright の Python パッケージを import できないときだけである (`tests/test_frontend.py` の `_HAS_PLAYWRIGHT`)。`dev` extra はパッケージだけを入れ、ブラウザーは入れない。`python -m playwright install --with-deps chromium` を走らせるまで、テストの中の `BrowserType.launch` は失敗する。`.github/workflows/ci.yaml` は、このコマンドを専用のステップで走らせる。

### JavaScript のカバレッジ

`--js-coverage=PATH` を付けると、`tests/js_coverage.py` は、テストが開く全ての Chromium のページで、ページが何かを読み込む前に V8 の precise coverage を始める。採取するのは、テストが始めるナビゲーション (`goto`、`reload`、`go_back`、`go_forward`) のそれぞれの前 (ナビゲーションは文書のスクリプトを置き去りにする) と、ページ・そのコンテキスト・そのブラウザーが閉じられるときで、採取のたびに前回からのカウントを足す。数える対象は `frontend/` のうち `frontend/vendor/` の外にあるスクリプトで、プロジェクトのルートから配信されたもの (`/frontend/main.js`、`tests/frontend/test_ui.html`) もアプリのハンドラーが配信したもの (`/main.js`) も含み、その全てを LCOV として PATH に書く。どのテストも読み込まなかったスクリプトはヒット 0 で書く。行のヒット数は、その行のコード全体を含む最も内側の V8 の範囲のカウントを、ページをまたいで合計したもの。空行と、コメントで始まる行は数えない。ページが、ディスク上のファイルと長さの違うスクリプトを走らせたテストは失敗にする。py-analyze-common のスクリプト (`/common/*.js`) は数えない。

## ビルドと配布

### CLI

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
analyze-loudness "https://www.youtube.com/watch?v=XXXXX"
```

### GUI (PyInstaller + Inno Setup)

```bash
python build.py              # アセットのダウンロード + PyInstaller のバンドル
python build.py --installer  # + Inno Setup インストーラー (Windows) / DMG (macOS)
```

ビルドの流れ:
1. `build.py` (py-analyze-common の `analyze_common.build` にこのアプリの名前を渡したもの) は `--skip-download` が無ければ ffmpeg、ffprobe、deno、uPlot をダウンロードし、uPlot を `build_assets/checksums.json` と照合する (yt-dlp は Python 依存)
2. PyInstaller (`analyze-loudness.spec`): Python + 依存 + frontend + バイナリーをまとめる
3. Inno Setup (`installer.iss`): ライセンス表示付きの Windows インストーラー。`vendor/py-analyze-common/installer/auto_update.iss` を include し、`build.py` が `/DMyAppMutex=` を渡す。macOS は `build.py --installer` が create-dmg で DMG を作る
4. `.github/workflows/release.yaml`: インストーラーと DMG の SHA-256 に署名した `latest.json` を Release に載せる ([自動更新](#自動更新))。そのジョブは Python パッケージをハッシュで固定した `requirements/*.txt` からだけ入れ、Inno Setup と create-dmg を SHA-256 を照合してから入れる (`AGENTS.md` の「Pinned release dependencies」)

### 同梱するアセット (`build_assets/bin/`)

ffmpeg のビルドのライセンスは、Windows は GNU General Public License (GPL)、macOS は GNU Lesser General Public License (LGPL)。

| バイナリー | 取得元 | ライセンス |
|--------|--------|---------|
| deno.exe | GitHub Releases (latest) | MIT |
| ffmpeg.exe | BtbN/FFmpeg-Builds (latest の、`build_assets/ffmpeg.json` の Windows の系列の gpl ビルド) | GPL-3.0+ |
| ffprobe.exe | BtbN/FFmpeg-Builds (latest の、`build_assets/ffmpeg.json` の Windows の系列の gpl ビルド) | GPL-3.0+ |
| deno (macOS) | GitHub Releases (latest、aarch64) | MIT |
| ffmpeg / ffprobe (macOS) | semnil/ffmpeg-macos-build (arm64、libopus と dav1d 入り。`build_assets/ffmpeg.json` の URL と SHA-256 で固定) | LGPL-2.1+ (libopus は BSD-3-Clause、dav1d は BSD-2-Clause) |
| ffmpeg-NOTICES.txt (macOS) | `build_assets/ffmpeg.json` が指すときの、同じ semnil/ffmpeg-macos-build のリリースの `NOTICES.txt` (そこの URL と SHA-256 で固定)。ffmpeg / ffprobe に組み込んだ libopus と dav1d のソースファイルの著作権表示。spec が `THIRD_PARTY_LICENSES.txt` と同じ階層に同梱する | BSD-3-Clause (libopus)、BSD-2-Clause (dav1d) |

### 依存

#### CLI の依存

- `yt-dlp` — `pyproject.toml` の依存。Python API で使う
- `ffmpeg` / `ffprobe` — `static-ffmpeg` パッケージ。ffmpeg が PATH に無いときだけ import する ([条件付きの static-ffmpeg](#条件付きの-static-ffmpeg-cli-のみ))
- `numpy` — 統計 (CLI と GUI)。`matplotlib` — 図 (CLI のみ)
- `pytest`、`pytest-cov`、`playwright`、`pyinstaller`、`uv` — 開発用の依存 (`dev` extra)

#### GUI の依存

- `pywebview` — 任意の依存 (`gui` extra)
- `numpy` — 統計
- `yt-dlp` — Python ライブラリーとして同梱する (PyInstaller が自動で含める)
- `yt-dlp-ejs` — yt-dlp が deno で走らせる、YouTube の challenge を解くスクリプト。yt-dlp の `pin` extra の版に固定する。yt-dlp 自身の PyInstaller hook (`yt_dlp/__pyinstaller/hook-yt_dlp.py`) がその `.js` ファイルを同梱する。無いと yt-dlp は `n challenge solving failed: Some formats may be missing` と警告する。`tests/test_yt_dlp_ejs.py` は、版かスクリプトが、入っている yt-dlp の受け付けるものでないときに失敗する。Dependabot は yt-dlp と yt-dlp-ejs を 1 つの PR で動かす (`.github/dependabot.yml` の `yt-dlp` のグループ)
- ffmpeg、ffprobe、deno — `build_assets/bin/` に置いて同梱する ([同梱するアセット](#同梱するアセット-build_assetsbin))。yt-dlp は、YouTube の JavaScript の抽出に deno ランタイムを要する
- `certifi` — 自動更新の HTTPS 接続が使う CA 証明書 (`gui` extra)。certifi が無くても PyInstaller は警告だけでバンドルを作るので、`build.py` が走らせる py-analyze-common の `analyze_common/build.py` の `check_prerequisites()` が、無いときにビルドを止める
- `py-analyze-common` — git submodule (`vendor/py-analyze-common`)。OS の判定、subprocess の引数、ダークモードの判定、ffmpeg / ffprobe のラッパー、yt-dlp のダウンロード、JSON の無害化、自動更新を持つ。`pyproject.toml` には載せず、`sys.path` に足して使う

## アクセシビリティ

### `prefers-reduced-motion`

`@media (prefers-reduced-motion: reduce)` (`vendor/py-analyze-common/src/analyze_common/web/common.css`) で CSS の animation / transition を一括無効化している。

チャート描画 (uPlot, Canvas のヒストグラム, Canvas のセグメント) についてはアニメーション処理を持たず、
全て即時描画のため個別対応は不要。uPlot のカーソル追従はユーザー操作に対するリアルタイム応答であり、
Web Content Accessibility Guidelines (WCAG) 2.3.3 が対象とするアニメーションには該当しない。

カウントダウン表示は `matchMedia("(prefers-reduced-motion: reduce)")` で更新間隔を
1 秒から 5 秒に変える (`frontend/main.js`)。

### チャートの `role="img"` の配置

各チャートには統計値を含む説明文を `aria-label` として持つ `role="img"` ノードを置く。
ヒストグラムは canvas 自体に付ける。タイムラインは uPlot が中に DOM を生成するのでコンテナー div に付け、
セグメントのチャートは canvas を持つ div に付ける。

タイトルの `<h3 class="chart-title">` は必ずこのノードの**外側**に置く。
Accessible Rich Internet Applications (ARIA) は `role="img"` の子孫を presentational と定めている。そのような子孫を外すエンジンでは、
タイトルと `_showTip()` が張る `aria-describedby` (ツールチップ本文) が、
ノードの内側からは支援技術に渡らない。

## 設計判断

### ebur128 の stderr の解析 (音声そのものはデコードしない)

ffmpeg の ebur128 フィルターは stderr にフレーム毎のラウドネス値を出力する。
50 分の音声を Waveform Audio File Format (WAV) へデコードすると 4GB 超のメモリーが必要になるため、
stderr テキストのみを処理し、メモリー消費を数 MB に抑えている。

`src/analyze_loudness/analysis.py` の `run_ebur128()` が、`ffmpeg -af ebur128=peak=true -f null -` の stderr を解析する。

- **フレーム**: 正規表現 `t:\s*([\d.]+)\s+TARGET.*?M:\s*(<number>)\s+S:\s*(<number>)`。`<number>` は `-?(?:inf|nan|[\d.]+)`。
- **Summary**: Integrated・相対ゲート・LRA・True Peak は `output.rfind("Summary")` から後ろで読む。Summary には `Threshold:` の行が 2 つあり、1 つは Integrated、もう 1 つは LRA のもの。相対ゲートの正規表現は `I:` の行を起点にして前者を取る。後者は Integrated のゲートではない。
- **デコード**: どの OS でも stderr を UTF-8 としてデコードし、デコードできないバイトは置き換える。ffmpeg はパスを UTF-8 で、メタデータの値をファイルのバイト列のまま書く。Windows の Python の既定のデコード (システムのコードページ) はそこで失敗し、`stderr` が `None` になる。

### 無音のしきい値

- Short-term と Momentary の統計 (中央値・平均・パーセンタイル) は、それぞれ値が -60 LUFS (`SILENCE_THRESHOLD`) を超えるフレームだけを使う。
- 無音率は、Short-term が -40 LUFS (`SILENCE_PCT_THRESHOLD`) 未満のフレームの割合。ebur128 のウォームアップのフレームは、数にも分母にも入れない。Short-term は 3 秒の窓なので、先頭の 29 フレームは窓が埋まらず、無音フロア -120.7 で出る。入れると、36 秒のクリップで無音率が 8.1% になる (実測。実際は 0.0%)。
- これを決めるのは `src/analyze_loudness/analysis.py` の `first_full_window()` と `compute_silence_pct()` だけで、CLI、GUI の結果、matplotlib の図が使う。

### ffmpeg / ffprobe を絶対パスで起動する

`src/analyze_loudness/analysis.py` の `run_ebur128()` と、py-analyze-common の `probe_info()`・`download_audio()` は、py-analyze-common の `find_executable()` が返す絶対パスで ffmpeg / ffprobe (と yt-dlp の deno) を起動する。`find_executable()` は、PATH のうち絶対パスの項目だけを順に探す。理由は `vendor/py-analyze-common/AGENTS.md` の「Programs start by absolute path (find_executable)」にある。

- 配布するアプリは、同梱した `bin` フォルダーを PATH の先頭に置く (`src/analyze_loudness/gui.py` の `main()`)。
- 起動するプログラムが PATH に無いとき (`run_ebur128()` と `download_audio()` は ffmpeg、`probe_info()` は ffprobe)、プロセスを起動せずに `FileNotFoundError` を出す。
- `tests/test_ffmpeg_binary.py` は、同じ `find_executable()` で `EXPECT_FFMPEG_DIR` を確かめる。

### ローカル HTTP サーバー + pywebview

pywebview は OS のネイティブ WebView (Windows: WebView2 / macOS: WebKit) を使用し、
バンドルサイズを小さく保てる。
`_HTTPServer` (py-analyze-common の `GuiServer`。`ThreadingHTTPServer`) を 127.0.0.1 のランダムポート (port 0) で起動し、
same-origin で frontend を配信する。

### 実行時に校正する時間の推定

`_speed_factor` を分析の実測時間から更新し、次回以降の推定精度を向上。
初期値は 55.0 (実時間の約 55 倍速)。各分析完了後に、標本 `analyze_sec / elapsed` を重み 0.3 の指数移動平均で取り込み、5〜500 の外にある標本は無視する。

### yt-dlp の Python API (バイナリーは同梱しない)

`yt_dlp.YoutubeDL` クラスを Python ライブラリーとして直接呼び出し、`FFmpegExtractAudio` postprocessor で opus (圧縮しない WAV よりずっと小さい) を抽出。`extract_info(download=True)` の戻り値にタイトルが含まれるため、並行実行が不要。

バイナリー同梱 (`yt-dlp_macos` など) を避けることで、macOS 向けの codesign 再署名時に発生する Team ID 不一致問題 (onefile バイナリー内部の Python.framework が再署名できず hardened runtime で拒否される) を根本的に回避している。Windows / Linux でも同方式で統一。

### 中盤の抽出

`--duration` を付けると、長時間動画は中盤のみを分析する。`ffmpeg -ss <start> -t <duration>` で
ebur128 分析時に直接切り出し。開始位置は `(全長 - 分数 * 60) / 2` (`compute_middle()`)。音源が指定した分数より長くないときは全長を使う。

CLI のみが `--duration` オプションでこの機能を公開する (単体の分析のみ)。GUI にはこれに相当する入力 UI を実装しない (常に全尺を分析)。GUI は URL かローカルファイルのパスだけを受け取るシンプルなワークフローを優先し、部分抽出が必要な用途は CLI に委ねる方針。`/analyze` エンドポイントは `duration` フィールドを受け付けて検証するが、ページは送らない。

### 条件付きの static-ffmpeg (CLI のみ)

CLI ではシステムに ffmpeg がインストールされていれば `static-ffmpeg` を使わない。
py-analyze-common の `find_executable("ffmpeg")` (PATH のうち絶対パスの項目だけを探す。ffmpeg を起動するときと同じ探し方) で検出し、不在時のみ `static_ffmpeg.add_paths()` を呼ぶ。

### Windows の subprocess のコンソール非表示

PyInstaller frozen mode では `subprocess.STARTUPINFO` + `STARTF_USESHOWWINDOW` で
アプリが起動する ffmpeg / ffprobe のコンソールウインドウを非表示にする。yt-dlp は Python API として動作し、yt-dlp 自身の `Popen` (`yt_dlp/utils/_utils.py`) が、自分の起動する ffmpeg / ffprobe / deno に Windows で `STARTF_USESHOWWINDOW` を付ける。

## 定数

| 定数 | 値 | 場所 | 説明 |
|----------|-------|----------|-------------|
| `SCHEMA_VERSION` | 3 | `src/analyze_loudness/__init__.py` | 結果 JSON のスキーマ版数 (2 = `summary.gate_threshold` 追加, 3 = 比較 JSON 追加) |
| `MIN_TRACKS` | 2 | `src/analyze_loudness/compare.py`, `frontend/main.js` | 比較のトラックの最小数 |
| `MAX_TRACKS` | 6 | `vendor/py-analyze-common/src/analyze_common/server.py`, `vendor/py-analyze-common/src/analyze_common/web/ui.js` | 比較のトラックの最大数 |
| `SILENCE_THRESHOLD` | -60 LUFS | `src/analyze_loudness/analysis.py` | 統計はこの値以下のフレームを除く |
| `GATE_ABSOLUTE` | -70 LUFS | `frontend/gate.js`, `src/analyze_loudness/compare.py` | BS.1770 絶対ゲート |
| `GATE_BLOCK_SEC` | 0.4 s | `frontend/gate.js`, `src/analyze_loudness/compare.py` | Momentary 窓長。ウォームアップフレームの判定に使う |
| `SHORT_TERM_WINDOW_SEC` | 3.0 s | `src/analyze_loudness/analysis.py` | Short-term 窓長。無音率のウォームアップ判定に使う |
| `SILENCE_PCT_THRESHOLD` | -40 LUFS | `src/analyze_loudness/analysis.py` | 無音率の判定しきい値 |
| `GATE_RELATIVE_OFFSET` | -10 LU | `frontend/gate.js`, `src/analyze_loudness/compare.py` | BS.1770 相対ゲート (通過ブロック平均からのオフセット) |
| `GATE_LANE_H` | 12 px | `frontend/charts/timeline.js` | GATE 帯の高さ |
| `_speed_factor` | 55.0 (初期値) | `src/analyze_loudness/gui.py` | 実行時に校正する分析速度 |
| セグメントの長さ | 5 分 | `src/analyze_loudness/plot.py`, `frontend/charts/segments.js` | 棒グラフのセグメント幅 |
| 移動平均の窓 | 60 サンプル | `src/analyze_loudness/plot.py` (間引いた系列), `frontend/charts/timeline.js` (60 フレーム) | タイムラインの平滑化の窓 |
| 間引きの目標 | 約 3000 点 | `src/analyze_loudness/plot.py` | 図の描画の応答性 |
| テーマの既定値 | "auto" | `frontend/main.js` | OS の prefers-color-scheme に追従 |
| テーマの設定キー | "theme" | `vendor/py-analyze-common/src/analyze_common/ui_settings.py` | settings.json のキー (light/dark/auto) |
| 言語の設定キー | "lang" | `vendor/py-analyze-common/src/analyze_common/ui_settings.py` | settings.json のキー (en/ja) |
| タイトルの表示の設定キー | "titles" | `vendor/py-analyze-common/src/analyze_common/ui_settings.py` | settings.json のキー (show/hide) |
