"""Render real chart scripts and export their pixels in Chromium."""

import base64
import struct

import numpy as np
import pytest

from analyze_loudness.compare import build_compare, build_result, truncated_stats
from tests.test_frontend import _HAS_PLAYWRIGHT, _app_server


def track(level, title):
    times = np.arange(1, 6002) * 0.1
    short = np.full(len(times), level, dtype=float)
    short[:29] = -120.7
    short[3000:6000] = -120.7
    momentary = short.copy()
    summary = {"integrated": level if level > -60 else None, "true_peak": -1, "lra": 4}
    return build_result(times, momentary, short, summary, title, "https://example.com/" + title)


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
def test_resizing_the_window_redraws_a_rendered_result(monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("data => { render(data); }", track(-20, "First"))
                page.evaluate("""() => {
                    window.__redraws = 0;
                    window.rerender = () => { window.__redraws += 1; };
                    window.dispatchEvent(new Event("resize"));
                }""")
                page.wait_for_function("window.__redraws === 1")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("cause", ["resize", "theme", "language"])
def test_redraws_keep_the_scroll_position(cause, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("data => { render(data); }", track(-20, "First"))
                page.evaluate("window.scrollTo(0, 150)")
                assert page.evaluate("window.scrollY") == 150
                page.evaluate("document.querySelector('#results [data-chart-block]').dataset.before = '1'")
                if cause == "resize":
                    # Both widths have the h1 beside the toolbar: below it, the header is taller and the page scrolls by as much.
                    page.set_viewport_size({"width": 1200, "height": 800})
                elif cause == "theme":
                    page.evaluate("_setThemeMode('dark')")
                else:
                    page.evaluate("window.i18n.setLang('ja')")
                page.wait_for_function("!document.querySelector('#results [data-chart-block][data-before]')")
                assert page.evaluate("window.scrollY") == 150
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("focus, settled", [("the field", 150), ("nothing", 0)])
def test_a_resize_goes_back_to_the_position_at_its_start_with_the_field_focused(focus, settled, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("data => { render(data); }", track(-20, "First"))
                page.evaluate("window.scrollTo(0, 150)")
                page.evaluate("document.getElementById('url-input').focus({preventScroll: true})" if focus == "the field" else "document.activeElement.blur()")
                # This listener moves the page to the top after the page's own resize listener, before the redraw.
                page.evaluate("addEventListener('resize', () => window.scrollTo(0, 0))")
                page.evaluate("document.querySelector('#results [data-chart-block]').dataset.before = '1'")
                page.evaluate("() => { addEventListener('scroll', () => { window.atScroll = window.scrollY; }, {once: true}); dispatchEvent(new Event('resize')); dispatchEvent(new Event('resize')); }")
                page.wait_for_function("window.atScroll !== undefined")
                assert page.evaluate("window.atScroll") == settled
                page.wait_for_function("!document.querySelector('#results [data-chart-block][data-before]')")
                assert page.evaluate("window.scrollY") == settled
                page.evaluate("window.scrollTo(0, 300)")
                page.evaluate("document.querySelector('#results [data-chart-block]').dataset.before = '1'")
                page.evaluate("_setThemeMode('dark')")
                page.wait_for_function("!document.querySelector('#results [data-chart-block][data-before]')")
                assert page.evaluate("window.scrollY") == 300
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
def test_a_redraw_after_a_resize_goes_back_to_the_kept_position_without_a_scroll_event(monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("data => { render(data); }", track(-20, "First"))
                page.evaluate("window.scrollTo(0, 150)")
                page.evaluate("document.getElementById('url-input').focus({preventScroll: true})")
                # The page moves to the top in the same task as the redraw, before any scroll event.
                page.evaluate("() => { const original = _redrawKeepingFocus; _redrawKeepingFocus = function (container, redraw) { window.scrollTo(0, 0); return original(container, redraw); }; }")
                page.evaluate("document.querySelector('#results [data-chart-block]').dataset.before = '1'")
                page.evaluate("dispatchEvent(new Event('resize'))")
                page.wait_for_function("!document.querySelector('#results [data-chart-block][data-before]')")
                assert page.evaluate("window.scrollY") == 150
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind, theme", [("single", "light"), ("silent", "dark"), ("compare", "light"), ("compare", "dark")])
def test_real_charts_and_png_export(kind, theme, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-120.7 if kind == "silent" else -20, "A" * 200)
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, device_scale_factor=2, locale="en-US")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("mode => { window.i18n.setLang('en'); _setThemeMode(mode); }", theme)
                page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); else render(data); }",
                              {"data": data, "stats": stats})
                page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                charts = page.evaluate("""() => chartCanvasRefs.map(ref => {
                    const canvas = ref.canvas;
                    const pixels = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
                    let ink = 0;
                    for (let i = 3; i < pixels.length; i += 4) if (pixels[i]) ink++;
                    return {width: canvas.width, height: canvas.height, ink};
                })""")
                assert len(charts) == (5 if kind == "compare" else 4)
                assert all(chart["width"] > 0 and chart["height"] > 0 and chart["ink"] > 0 for chart in charts)
                if kind != "silent":
                    assert page.evaluate(r"""() => {
                        const canvas = document.querySelector('.segments-canvas');
                        const ctx = canvas.getContext('2d');
                        const color = lastRenderedData.compare ? getTheme().trackColors[0] : getTheme().barFill;
                        const sample = document.createElement('canvas').getContext('2d');
                        sample.fillStyle = color;
                        sample.globalAlpha = lastRenderedData.compare ? 0.75 : 1;
                        sample.fillRect(0, 0, 1, 1);
                        const rgb = sample.getImageData(0, 0, 1, 1).data;
                        const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
                        let bars = 0;
                        for (let i = 0; i < pixels.length; i += 4)
                            if (pixels[i] === rgb[0] && pixels[i+1] === rgb[1] && pixels[i+2] === rgb[2] && pixels[i+3]) bars++;
                        return bars;
                    }""") > 0
                exported = page.evaluate("""async data => {
                    const url = captureImage(data);
                    const image = new Image();
                    image.src = url;
                    await image.decode();
                    const canvas = document.createElement('canvas');
                    canvas.width = image.width; canvas.height = image.height;
                    const ctx = canvas.getContext('2d');
                    ctx.drawImage(image, 0, 0);
                    const colors = [getTheme().gateSilent, data.compare ? getTheme().trackColors[0] : getTheme().accent]
                        .map(color => color.slice(1).match(/../g).map(value => parseInt(value, 16)));
                    const pixels = ctx.getImageData(0, 480, canvas.width, canvas.height - 480).data;
                    let chartPixels = 0;
                    for (let i = 0; i < pixels.length; i += 4)
                        if (colors.some(color => color.every((value, channel) => pixels[i+channel] === value))) chartPixels++;
                    return {url, chartPixels};
                }""", data)
                assert exported["chartPixels"] > 0
                png = base64.b64decode(exported["url"].split(",", 1)[1])
                assert png[:8] == b"\x89PNG\r\n\x1a\n"
                width, height = struct.unpack(">II", png[16:24])
                assert width == 2200
                assert height > 1500
                assert errors == []
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind", ["single", "silent", "compare"])
def test_chart_text_is_drawn_in_the_font_of_the_page(kind, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-120.7 if kind == "silent" else -20, "First")
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.add_init_script("""
                    window.__chartFonts = new Set();
                    const fillText = CanvasRenderingContext2D.prototype.fillText;
                    CanvasRenderingContext2D.prototype.fillText = function (...args) {
                        window.__chartFonts.add(this.font);
                        return fillText.apply(this, args);
                    };
                """)
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("window.i18n.setLang('en')")
                page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); else render(data); }",
                              {"data": data, "stats": stats})
                page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                page.evaluate("data => { captureImage(data); }", data)
                fonts = page.evaluate("Array.from(window.__chartFonts)")
                page_families = page.evaluate("getComputedStyle(document.body).fontFamily").split(", ")
                assert fonts
                assert all(font.split("px ", 1)[1].split(", ") == page_families for font in fonts), fonts
                legend = page.evaluate("getComputedStyle(document.querySelector('.u-legend .u-label')).fontFamily")
                assert legend.split(", ") == page_families
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind", ["single", "silent", "compare"])
def test_png_export_is_the_same_size_at_every_display_scale(kind, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-120.7 if kind == "silent" else -20, "First")
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                sizes = {}
                for scale in (1, 1.25, 1.5, 1.75, 2):
                    page = browser.new_page(viewport={"width": 1100, "height": 800}, device_scale_factor=scale, locale="en-US")
                    page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                    page.evaluate("window.analyzeUpdate.ready")
                    page.evaluate("window.i18n.setLang('en')")
                    page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); else render(data); }",
                                  {"data": data, "stats": stats})
                    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                    charts = page.evaluate("""() => chartCanvasRefs.map(ref => ({
                        box: _exportSize(ref.canvas), bitmap: {w: ref.canvas.width, h: ref.canvas.height}}))""")
                    assert len(charts) == (5 if kind == "compare" else 4)
                    if scale in (1, 2):
                        # A whole scale cuts no pixel, so the box is the bitmap; a border other than the one in common.css,
                        # or a chart that draws without sizing its bitmap, breaks this.
                        assert all(chart["bitmap"] == {"w": chart["box"]["w"] * scale, "h": chart["box"]["h"] * scale}
                                   for chart in charts), (scale, charts)
                    png = base64.b64decode(page.evaluate("data => captureImage(data)", data).split(",", 1)[1])
                    sizes[scale] = struct.unpack(">II", png[16:24])
                    page.close()
                assert set(sizes.values()) == {sizes[1]}, sizes
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind", ["single", "compare"])
def test_png_export_is_as_high_as_what_it_draws(kind, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-20, "First")
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                shrunk, gap = {}, {}
                for width in (1000, 1400):
                    page = browser.new_page(viewport={"width": width, "height": 800}, locale="en-US")
                    page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                    page.evaluate("window.analyzeUpdate.ready")
                    page.evaluate("window.i18n.setLang('en')")
                    page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); else render(data); }",
                                  {"data": data, "stats": stats})
                    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                    drawn = page.evaluate("""data => {
                        const calls = [];
                        const drawImage = CanvasRenderingContext2D.prototype.drawImage;
                        CanvasRenderingContext2D.prototype.drawImage = function (source, x, y, w, h) {
                            calls.push({y, w, h});
                            return drawImage.apply(this, arguments);
                        };
                        try {
                            return {url: captureImage(data), calls, boxes: chartCanvasRefs.map(ref => _exportSize(ref.canvas))};
                        } finally {
                            CanvasRenderingContext2D.prototype.drawImage = drawImage;
                        }
                    }""", data)
                    assert len(drawn["calls"]) == len(drawn["boxes"]) == (5 if kind == "compare" else 4)
                    shrunk[width] = [call["w"] < box["w"] for call, box in zip(drawn["calls"], drawn["boxes"])]
                    png = base64.b64decode(drawn["url"].split(",", 1)[1])
                    gap[width] = struct.unpack(">II", png[16:24])[1] / 2 - (drawn["calls"][-1]["y"] + drawn["calls"][-1]["h"])
                    page.close()
                # The wide page has a chart wider than the PNG's content, which is drawn smaller; the narrow one has none.
                assert any(shrunk[1400]) and not any(shrunk[1000]), shrunk
                # The PNG ends 16 + 24 CSS px under its last chart, its height rounded up to a whole CSS px.
                assert all(40 <= value < 41 for value in gap.values()), gap
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
def test_shortened_titles_keep_whole_characters(monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            try:
                page = browser.new_page(locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.evaluate("window.i18n.setLang('en')")
                # An emoji is two UTF-16 code units: the letters before it move it over every place a title is cut at.
                titles = ["x" * n + "\U0001F3B5" * 90 for n in range(4)]
                single = track(-20, "First")
                compare = build_compare([single, track(-30, "Second")])
                stats = [truncated_stats(item) for item in compare["compare"]["tracks"]]
                results = page.evaluate("""({titles, single, compare, stats}) => {
                    const context = CanvasRenderingContext2D.prototype, fillText = context.fillText;
                    const rows = {single: [], compare: [], file: titles.map(safeName)};
                    let drawn = [];
                    context.fillText = function (text) { drawn.push(text); return fillText.apply(this, arguments); };
                    try {
                        for (const title of titles) {
                            clearResults(); render({...single, title}); drawn = [];
                            captureImage({...single, title});
                            rows.single.push(drawn[0]);
                            const doc = structuredClone(compare);
                            doc.compare.tracks[0].title = title;
                            clearResults(); renderCompare(doc, stats); drawn = [];
                            captureImage(doc);
                            rows.compare.push(drawn.find(text => text.startsWith('1: ')));
                        }
                    } finally {
                        context.fillText = fillText;
                    }
                    return rows;
                }""", {"titles": titles, "single": single, "compare": compare, "stats": stats})
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()

    for title, image, line, name in zip(titles, results["single"], results["compare"], results["file"]):
        assert image.endswith("\u2026") and title.startswith(image[:-1]) and len(image) > 20, ascii(image)
        assert line.endswith("\u2026") and title.startswith(line[3:-1]) and len(line) > 20, ascii(line)
        assert title.startswith(name) and len(name) >= 40, ascii(name)


COLUMN_JS = """() => {
    const results = document.getElementById('results');
    const uplotCanvases = activeUPlots.map(u => u.ctx.canvas);
    return {
        scrolls: document.documentElement.scrollHeight > innerHeight,
        scrollbar: innerWidth - document.documentElement.clientWidth,
        column: results.getBoundingClientRect().right,
        charts: chartCanvasRefs.map(ref => ref.canvas.getBoundingClientRect().right),
        uplots: activeUPlots.map(u => [u.width, u.root.parentElement.clientWidth]),
        canvases: chartCanvasRefs.filter(ref => !uplotCanvases.includes(ref.canvas))
            .map(ref => [ref.canvas.width / devicePixelRatio, ref.canvas.clientWidth]),
    };
}"""

FRAMES_JS = "n => new Promise(resolve => { const next = k => k ? requestAnimationFrame(() => next(k - 1)) : resolve(); next(n); })"


def _assert_charts_fit_the_column(layout):
    # Each uPlot chart is as wide as its wrapper, each canvas chart's bitmap as wide as its canvas, and no chart ends
    # right of the result column.
    assert layout["uplots"] and all(width == column for width, column in layout["uplots"]), layout
    assert layout["canvases"] and all(bitmap == box for bitmap, box in layout["canvases"]), layout
    assert max(layout["charts"]) <= layout["column"], layout


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind", ["single", "compare"])
def test_charts_stay_inside_the_column_when_the_result_makes_the_page_scroll(kind, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-20, "First")
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, ignore_default_args=["--hide-scrollbars"])
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                # Without Playwright's --hide-scrollbars and with the scrollbar styled 12 px wide, the result's scrollbar
                # takes 12 px of the page (checked below), a width other than the engine's default.
                page.add_style_tag(content="::-webkit-scrollbar { width: 12px; }")
                # Read in the task that draws the result, before the page is painted with it, and again two frames on.
                drawn = page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); "
                                      "else render(data); return (" + COLUMN_JS + ")(); }",
                                      {"data": data, "stats": stats})
                page.evaluate(FRAMES_JS, 2)
                for layout in (drawn, page.evaluate(COLUMN_JS)):
                    assert layout["scrolls"] and layout["scrollbar"] == 12, layout
                    _assert_charts_fit_the_column(layout)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
@pytest.mark.parametrize("kind", ["single", "compare"])
@pytest.mark.parametrize("change", ["appears", "goes"])
def test_charts_fit_the_column_again_when_the_scrollbar_comes_or_goes_after_the_draw(kind, change, monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright

    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-20, "First")
    stats = None
    if kind == "compare":
        data = build_compare([data, track(-30, "Second")])
        stats = [truncated_stats(item) for item in data["compare"]["tracks"]]
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, ignore_default_args=["--hide-scrollbars"])
            try:
                # The result is taller than 800 px and shorter than 4000 px; while it is drawn the page's overflow holds
                # the scrollbar away (appears) or on (goes), and dropping that rule afterwards changes the column's
                # width with no other change to the page.
                appears = change == "appears"
                page = browser.new_page(viewport={"width": 1100, "height": 800 if appears else 4000}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                page.add_style_tag(content="::-webkit-scrollbar { width: 12px; }")
                hold = page.add_style_tag(content=f"html {{ overflow-y: {'hidden' if appears else 'scroll'}; }}")
                page.evaluate("({data, stats}) => { clearResults(); if (stats) renderCompare(data, stats); else render(data); }",
                              {"data": data, "stats": stats})
                page.evaluate(FRAMES_JS, 2)
                drawn = page.evaluate("document.documentElement.clientWidth")
                hold.evaluate("el => el.remove()")
                page.evaluate(FRAMES_JS, 3)
                layout = page.evaluate(COLUMN_JS)
                assert layout["scrolls"] == appears and layout["scrollbar"] == (12 if appears else 0), layout
                assert drawn == 1100 - (0 if appears else 12), drawn
                _assert_charts_fit_the_column(layout)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


TOOLTIP_JS = """() => {
    const tip = document.querySelector('.tip-popup').getBoundingClientRect();
    return {scrolls: document.documentElement.scrollHeight > innerHeight,
            page: document.documentElement.clientWidth, right: tip.right};
}"""

RIGHTMOST_TIP_JS = """() => {
    const tips = Array.from(document.querySelectorAll('.has-tip'));
    const centre = el => { const b = el.getBoundingClientRect(); return b.left + b.width / 2; };
    return tips.indexOf(tips.reduce((a, b) => centre(b) > centre(a) ? b : a));
}"""


@pytest.mark.skipif(not _HAS_PLAYWRIGHT, reason="playwright not installed")
def test_a_tooltip_at_the_right_edge_ends_left_of_the_scrollbar(monkeypatch):
    from analyze_loudness import gui
    from playwright.sync_api import sync_playwright
    monkeypatch.setattr(gui._updater, "status", lambda: {"supported": False, "launch_check": False})
    data = track(-20, "First")
    server = _app_server("analyze_loudness.gui")
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True, ignore_default_args=["--hide-scrollbars"])
            try:
                page = browser.new_page(viewport={"width": 1100, "height": 800}, locale="en-US")
                page.goto(f"http://127.0.0.1:{server.server_port}/index.html")
                page.evaluate("window.analyzeUpdate.ready")
                # Without Playwright's --hide-scrollbars and with the scrollbar styled 12 px wide, the result's scrollbar
                # takes 12 px of the page (checked below).
                page.add_style_tag(content="::-webkit-scrollbar { width: 12px; }")
                page.evaluate("data => { clearResults(); render(data); }", data)
                page.evaluate(FRAMES_JS, 2)
                anchor = page.locator(".has-tip").nth(page.evaluate(RIGHTMOST_TIP_JS))
                anchor.scroll_into_view_if_needed()
                anchor.hover()
                page.wait_for_selector(".tip-popup")
                edges = page.evaluate(TOOLTIP_JS)
                assert edges["scrolls"] and edges["page"] == 1100 - 12, edges
                assert edges["right"] <= edges["page"], edges
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
