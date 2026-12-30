# analyze-loudness

A tool that analyzes the audio loudness of YouTube videos in compliance with BS.1770 / EBU R128.
It comes in two forms: a CLI version and a GUI application version (Windows / macOS).

## Documentation languages

- **Override of the language rule in the global rules' `rules-documents.md`**: this file is written entirely in English, and the documents are maintained in both English and Japanese — English at `README.md` and `docs/architecture.md`, Japanese at `README.ja.md` and `docs/architecture.ja.md`.

## Architecture overview

The GUI consists of pywebview (Windows: WebView2 / macOS: WebKit) + a local HTTP server (`src/analyze_loudness/gui.py`). The diagram and what each module does are in `docs/architecture.md`, sections "Overview" and "Modules".

## Directory layout

Before adding, moving, renaming or deleting a file — a workflow, a source module, a frontend script, a test, a build file — read `docs/architecture.md`, section "Directory layout": the graph of the repository, with what each of them is for and what each test file covers.

## CLI usage

```
python3 -m venv .venv            # Windows: python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
analyze-loudness "https://www.youtube.com/watch?v=XXXXX"
analyze-loudness "https://..." --duration 10 --output-dir ./out
analyze-loudness ./recording.wav                       # local audio file
analyze-loudness "https://..." ./loudness_saved.json   # comparison (2-6 sources, --duration not allowed)
```

## GUI usage

### Launching during development

```
pip install -e ".[gui]"
analyze-loudness-gui
```

### Build and distribution

```bash
# Windows
.venv/Scripts/python build.py              # download assets + PyInstaller bundle
.venv/Scripts/python build.py --installer  # + Inno Setup installer (.exe)

# macOS (requires create-dmg: brew install create-dmg)
.venv/bin/python build.py
.venv/bin/python build.py --installer      # + DMG
```

The flags are in the "Building a consumer" section of `vendor/py-analyze-common/README.md`.

> **Note**: run it with the python of this project's venv: `.venv/bin/python` (macOS) / `.venv/Scripts/python` (Windows).

## Dependencies

What the CLI and the GUI depend on, and how each dependency reaches the bundle, are in `docs/architecture.md`, section "Dependencies". Read it before adding, removing or re-pinning a dependency.

- `yt-dlp-ejs` stays pinned to the version of yt-dlp's `pin` extra
- `py-analyze-common` is the git submodule `vendor/py-analyze-common`, not a dependency in `pyproject.toml`

## Tests

```bash
pytest -q                                          # all tests
pytest -q --cov --cov-report=term-missing          # with line and branch coverage of src/analyze_loudness, without __main__.py ([tool.coverage.run] in pyproject.toml)
pytest -q --js-coverage=coverage-js.lcov           # with the line coverage of frontend/*.js that the Playwright tests run, as LCOV (tests/js_coverage.py)
python -m playwright install --with-deps chromium  # first time only (used by tests/test_frontend.py)
python build.py --ffmpeg-only && EXPECT_FFMPEG_DIR=build_assets/bin pytest -q tests/test_ffmpeg_binary.py  # with the bundled ffmpeg / ffprobe
```

The procedures this app shares with analyze-spectrum (running the tests from a git worktree, test runs for each commit of a pull request, probing the real app on macOS) are in `vendor/py-analyze-common/docs/development.md`.

`codecov/project` is a required check of master; `codecov/patch` is not. Before changing `.github/workflows/ci.yaml`, read its comments: how the coverage reaches Codecov, what a failed upload does, and which runs save the caches are there.

Before changing the frontend tests or `tests/js_coverage.py`, read `docs/architecture.md`: section "Frontend UI tests" (what the harness and each test file check, the stubs and settings isolation they use, and how the browser is installed) and section "JavaScript coverage" (how `--js-coverage` collects and counts).

## GUI endpoints

Before adding or changing an endpoint of `src/analyze_loudness/gui.py`, read `docs/architecture.md`, section "Endpoints": every endpoint with its method and behaviour, the Content-Type and JSON body checks, and which parts come from py-analyze-common's `GuiHandler`.

## Response format (GUI NDJSON)

Before changing what `/analyze` streams or the fields of the result JSON, read `docs/architecture.md`, section "Communication model": the progress, warning, error and result events with their fields.

## Design decisions

These descriptions are in `docs/architecture.md`, in the section named here. Read the section before changing what it describes:

| Before changing | Section of `docs/architecture.md` |
|---|---|
| the ffmpeg analysis: its command, how its output is parsed, how much audio is held in memory | "ebur128 stderr parsing (no raw audio decode)" |
| the frames the statistics and the silence ratio count | "Silence thresholds" |
| `--duration` | "Middle extraction" |
| how ffmpeg, ffprobe or deno is found and started | "Starting ffmpeg / ffprobe by absolute path", "Conditional static-ffmpeg (CLI only)", "Windows subprocess console hiding" |
| how yt-dlp is called or bundled, or the format it extracts | "yt-dlp Python API (not a bundled binary)" |
| what counts as a URL or a local path, or how a local file is resolved, cached or dropped | "Local files" |
| the queue, the comparison screen or `src/analyze_loudness/compare.py` | "Comparison mode" |
| the GATE band or `frontend/gate.js` | "GATE lane" |
| a chart's title, its `role="img"` or its width | "Chart titles", "Placement of the charts' `role="img"`", "Chart width" |
| colors, the theme switch, or which CSS lives in py-analyze-common's `common.css` and which in `frontend/style.css` | "Theme" |
| the UI strings or the language switch | "i18n (languages)" |
| what the eye button hides | "Hidden titles" |
| the Cancel button or what is disabled during an analysis | "Cancel" |
| the local server or the window | "Local HTTP server + pywebview", "Theme" (the window's background color until the page is drawn) |
| the estimate of the remaining time | "Runtime-calibrated time estimation", "Typical timings (10 minutes of audio)" |

Rules from those sections:

- No raw audio is decoded to WAV: only the text that ffmpeg's ebur128 filter writes to stderr is processed
- The regex in `src/analyze_loudness/analysis.py` that reads the relative gate anchors on the `I:` line: ffmpeg's Summary has a second `Threshold:` line, LRA's
- ebur128's warm-up frames are not counted, neither as silence nor in a denominator: `first_full_window()` / `compute_silence_pct()` of `src/analyze_loudness/analysis.py` decide this for the silence ratio, `_firstGatedIndex()` of `frontend/gate.js` for the GATE band
- The relative gate comes from `summary.gate_threshold`; only when it is missing does `computeGate()` of `frontend/gate.js` recompute it from `series.M`. A comparison always recomputes it over the truncated range, for the Integrated and for the GATE band
- The statistics of a comparison's truncated range are computed only by `truncated_stats()` in `src/analyze_loudness/compare.py`; the frontend shows the `stats` returned by `/compare` and `/load`
- The GUI has no input for the minutes to extract: it takes only a URL or a local file path and always analyzes the full length. Only the CLI's `--duration` extracts the middle, in a single analysis
- `run_ebur128()` starts ffmpeg by the absolute path that py-analyze-common's `find_executable()` returns
- No yt-dlp binary is bundled; `yt_dlp.YoutubeDL` is called directly as a Python library, on every OS
- A source to analyze that is a UNC path, a device path or an NT namespace path is refused before it is resolved or its existence is checked (`is_network_path()` in `src/analyze_loudness/download.py`)
- CSS variables and rules that are the same in this app and analyze-spectrum live in py-analyze-common's `common.css`; `frontend/style.css` holds the rest. The `h1` rules in the narrow-screen `@media` queries stay in `style.css`: they have to come after its `h1`
- Chart colors come only from `getTheme()` of `frontend/theme.js`. The GATE band's colors are defined in two places, there (the canvas) and in the CSS variables of `frontend/style.css` (the legend chips). Changing only one makes the band and its legend drift apart
- A chart's title is drawn only as the HTML `<h3 class="chart-title">`, outside the node that has `role="img"`. Drawing it inside the canvas (`ctx.fillText`, uPlot's `title:`) is forbidden
- The display items of tables and charts (`table.*`, `chart.*`, `summary.frames` / `summary.min` etc.) are English-only, in the ja dictionary too; the UI chrome (buttons, status, error messages) keeps its Japanese translation
- Elements whose text `main.js` writes according to the state (the theme button's `aria-label`, the submit button's text and `aria-label`) do not get `data-i18n*`
- A new place that shows a title, a URL or a file path of a source takes it from `_shownTitle()` / `_shownTrack()` (page and saved image), writes it with `_setNamedStatus()` (status line; the server sends it as `name`, apart from `message`) or puts it in the field with `_fillUrlInput()`, so the eye button hides it

These are mirrors of each other; always update them together:

| What | Places |
|---|---|
| the check of a source: http(s) URL, local path, refused path | `/analyze` in `src/analyze_loudness/gui.py` and `is_network_path()` in `src/analyze_loudness/download.py`; `_sourceKind()` in `frontend/main.js` |
| `MAX_TRACKS`, which comes from py-analyze-common | its `analyze_common/server.py`; its `analyze_common/web/ui.js` |
| `MIN_TRACKS` | `src/analyze_loudness/compare.py`; `frontend/main.js` |
| `GATE_ABSOLUTE` / `GATE_RELATIVE_OFFSET` / `GATE_BLOCK_SEC` | `src/analyze_loudness/compare.py`; `frontend/gate.js` |
| the track colors (light) | `trackColors` in `frontend/theme.js`; `TRACK_COLORS` in `src/analyze_loudness/plot.py` |

### Accessibility and engine behavior

- Before a change made for accessibility reasons is proposed or made, measure whether it changes the appearance or an output file (a saved PNG and the like), and give the result with the proposal.
- The behavior of an engine is measured in that engine before it is written down, never inferred from a specification such as ARIA. What cannot be measured is written as not measured, with what would settle it.

### yt-dlp version pin

`pyproject.toml` has an exact pin `yt-dlp==<version>`. Who updates it, why it is pinned and how to look into a reported download failure are in the "yt-dlp version pin" section of `vendor/py-analyze-common/AGENTS.md`.

### macOS is Apple Silicon (arm64) only (v1.3.0+)

The reason is in the "Building a consumer (build)" section of `vendor/py-analyze-common/AGENTS.md`.

### Bundled ffmpeg pin

`build_assets/ffmpeg.json` holds the pin. How each OS bundles it, how it is updated and how the release build checks the distributed copies are in the "Bundled ffmpeg pin (ffmpeg_release)" section of `vendor/py-analyze-common/AGENTS.md`.

`tests/test_ffmpeg_binary.py` here reads a 1 kHz sine wave written with numpy through the ffmpeg / ffprobe on PATH and the app's parsers (`run_ebur128()` / `probe_duration()`), and compares Integrated, the relative gate and True Peak with the BS.1770 calculation, and also reads a copy with a non-ASCII name and a copy with a tag that is not UTF-8.

### JSON schema version

`SCHEMA_VERSION` is in `src/analyze_loudness/__init__.py`. It is raised independently of `__version__` (the app version).

| ver | Added |
|-----|------|
| 1 | Initial version |
| 2 | `summary.gate_threshold` — ffmpeg's relative gate. When missing, the frontend recomputes it from `series.M`. At the same time `summary.silence_pct` started leaving ebur128's warm-up frames out of the denominator (values already saved with schema 1 keep the old computation) |
| 3 | Comparison JSON (`compare.tracks`). The contents of a single result are the same as schema 2 |

`/load` only validates that `meta.schema_version` is an int and does not reject by its value. Single or comparison is branched on the presence of `compare`.
New fields **branch on their presence, not on the version number** — a hand-edited JSON may lack them.

### Auto-update

How an update runs, what the user sees, what is verified, how each OS applies it and the signing key are in `vendor/py-analyze-common/docs/auto-update.md`.

What this app holds:

- `UPDATE_CONFIG` in `src/analyze_loudness/update.py`: the product name, the repository, the public key `PUBLIC_KEY`, the temporary directory prefix and the mutex name
- `src/analyze_loudness/gui.py` gives `GuiHandler` the `Updater` and the way the app exits: on macOS `_exit_now()` runs the atexit cleanup itself and ends with `os._exit(0)`
- `frontend/main.js` stops the input field, analysis, saving results and the settings dialog during the download
- Settings: "Check at launch" is `update_check_at_launch` in the app's settings file (macOS `~/Library/Application Support/analyze-loudness/settings.json`, Windows `%APPDATA%\analyze-loudness\settings.json`)

### Temp folders of a killed run

`src/analyze_loudness/gui.py` holds py-analyze-common's `InstanceLock` while it runs, and the CLI holds one while its work folder exists. When the GUI ends, `_cleanup_orphan_tempdirs()` removes the `loudness_*` temp folders a killed run left behind, unless another instance runs (the "Temp folders a killed process left behind (tempdirs)" section of `vendor/py-analyze-common/AGENTS.md`).

### Window icon

Why `webview.start(icon=...)` gets the icon only on Windows, and what the AppUserModelID does, are in the "Window icon" section of `vendor/py-analyze-common/AGENTS.md`. `main()` sets `com.semnil.loudness-analyzer` with `set_app_user_model_id()`.

### pywebview file_types constraint

Descriptions in pywebview's `file_types` use only letters, digits, underscores and spaces: `parse_file_type()` raises `ValueError` on anything else.

## Release procedure

The steps are in the "Releasing a consumer" section of `vendor/py-analyze-common/AGENTS.md`. In this app `__version__` is in `src/analyze_loudness/__init__.py`, the Windows installer is `LoudnessAnalyzer-X.Y.Z-setup.exe` and the macOS DMG is `Loudness-Analyzer.dmg`.

### Pinned release dependencies

What the release jobs install, the commands that regenerate `requirements/*.txt` and what fails when they are not regenerated are in the section of the same name in `vendor/py-analyze-common/AGENTS.md`.

### Automatic patch release

What `.github/workflows/ffmpeg-watch.yml` does daily, and its prerequisite, are in the section of the same name in `vendor/py-analyze-common/AGENTS.md`.

## Versioning

The only source of the version is `__version__` in `src/analyze_loudness/__init__.py`. Every other file gets it dynamically from there:

| File | How it gets the version |
|----------|----------|
| `pyproject.toml` | `[tool.hatch.version]` `path` (regex extraction, no import) |
| `analyze-loudness.spec` | read with a regex in `_read_version()` |
| `installer.iss` | injected with `/DMyAppVersion=` by `_build_inno()` of py-analyze-common's `analyze_common/build.py` (run by `build.py`) |

A version bump changes only `__version__` in `src/analyze_loudness/__init__.py`.
