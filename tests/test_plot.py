"""Tests for analyze_loudness.plot."""

import matplotlib
import numpy as np
import pytest

from analyze_loudness.compare import build_compare, truncated_stats
from analyze_loudness.plot import plot_analysis, plot_compare

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def _series(n_frames, level):
    t = np.round(np.arange(1, n_frames + 1) * 0.1, 2)
    return t, np.full(n_frames, level, dtype=float)


def _burst(n_frames=6000):
    # Quiet floor with a short loud burst: the segment mean sits above P90.
    t, S = _series(n_frames, -57.1)
    S[200:210] = -10.0
    return t, S


def _doc(t, S, title):
    return {
        "meta": {"schema_version": 3}, "title": title,
        "summary": {"integrated": -20.0, "true_peak": -1.0, "lra": 1.0},
        "series": {"t": t.tolist(), "S": S.tolist(), "M": S.tolist()},
    }


def test_burst_mean_lies_outside_p10_p90():
    t, S = _burst()
    seg = S[:3000]
    assert np.mean(seg) > np.percentile(seg, 90)


@pytest.mark.parametrize("make", [_burst, lambda: _series(6000, -21.06)], ids=["burst", "constant"])
def test_single_figure_draws(tmp_path, make):
    t, S = make()
    out = tmp_path / "single.png"
    plot_analysis(t, S, S, {"integrated": -21.0, "true_peak": -1.0, "lra": 0.0}, "x", str(out))
    assert out.stat().st_size > 0


@pytest.mark.parametrize("make", [_burst, lambda: _series(6000, -21.06)], ids=["burst", "constant"])
def test_comparison_figure_draws(tmp_path, make):
    t, S = make()
    t2, S2 = _series(6000, -20.0)
    doc = build_compare([_doc(t, S, "a"), _doc(t2, S2, "b")])
    out = tmp_path / "compare.png"
    plot_compare(doc, [truncated_stats(tr) for tr in doc["compare"]["tracks"]], str(out))
    assert out.stat().st_size > 0


def test_p10_p90_drawn_at_their_own_positions():
    from analyze_loudness.plot import _draw_p10_p90
    fig, ax = plt.subplots()
    p10s = np.array([-57.1, -30.0, np.nan])
    p90s = np.array([-57.1, -20.0, np.nan])
    _draw_p10_p90(ax, np.arange(3), p10s, p90s)
    spans = ax.collections[0].get_segments()
    assert [tuple(s[:, 1]) for s in spans[:2]] == [(-57.1, -57.1), (-30.0, -20.0)]
    plt.close(fig)


@pytest.fixture
def distributions(monkeypatch):
    axes = []

    def capture(*args, **kwargs):
        axes.extend(ax for ax in plt.gcf().axes if ax.get_title().endswith(" Distribution"))

    monkeypatch.setattr(plt, "savefig", capture)
    return axes


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("level", [-70.0, -57.8, -5.4])
def test_single_empty_histograms_keep_only_existing_labels(distributions, level):
    t, values = _series(100, level)
    plot_analysis(t, values, values, {}, "x", "single.png")
    short, momentary = distributions
    for ax in (short, momentary):
        assert not ax.patches
        if level == -70.0:
            assert ax.get_legend() is None
        else:
            assert [label.get_text() for label in ax.get_legend().get_texts()] == [f"Median: {level:.1f}"]


@pytest.mark.filterwarnings("error")
def test_short_recording_keeps_the_momentary_histogram(distributions):
    t, momentary = _series(10, -21.0)
    short = np.full_like(momentary, -120.7)
    plot_analysis(t, momentary, short, {"integrated": -21.0}, "x", "single.png")
    short_ax, momentary_ax = distributions
    assert not short_ax.patches
    assert [text.get_text() for text in short_ax.get_legend().get_texts()] == ["I: -21.0"]
    area = sum(bar.get_height() * bar.get_width() for bar in momentary_ax.patches)
    assert area == pytest.approx(1.0)
    assert [text.get_text() for text in momentary_ax.get_legend().get_texts()] == ["Median: -21.0"]


@pytest.mark.filterwarnings("error")
@pytest.mark.parametrize("levels, labels", [
    ([-70.0, -70.0], []),
    ([-57.8, -5.4], []),
    ([-57.8, -21.0], ["2"]),
    ([-55.0, -5.5], ["1", "2"]),
])
def test_comparison_legend_lists_only_tracks_in_the_bins(distributions, levels, labels):
    doc = build_compare([_doc(*_series(100, level), str(i)) for i, level in enumerate(levels)])
    plot_compare(doc, [truncated_stats(tr) for tr in doc["compare"]["tracks"]], "compare.png")
    short, momentary = distributions
    for ax in (short, momentary):
        assert len(ax.patches) == len(labels)
        legend = ax.get_legend()
        if labels:
            assert [label.get_text() for label in legend.get_texts()] == labels
        else:
            assert legend is None


@pytest.mark.filterwarnings("error")
def test_silent_recording_draws_with_missing_values(tmp_path):
    # Every frame is below the silence threshold: the statistics are None ("N/A"),
    # the histograms hold nothing and every 5-minute segment is empty.
    t, S = _series(6000, -70.0)
    out = tmp_path / "silent.png"
    plot_analysis(t, S, S, {}, "silent", str(out))
    assert out.stat().st_size > 0


def test_segment_stats_of_a_silent_segment_are_nan():
    from analyze_loudness.plot import _segment_stats
    t, S = _series(6000, -20.0)
    S[2999:] = -70.0
    starts, means, p10s, p90s = _segment_stats(t, S)
    assert len(starts) == 2
    assert means[0] == pytest.approx(-20.0) and p10s[0] == pytest.approx(-20.0)
    assert np.isnan(means[1]) and np.isnan(p10s[1]) and np.isnan(p90s[1])


def test_comparison_figure_skips_a_silent_track_in_the_histograms(tmp_path):
    t, S = _series(6000, -21.0)
    t2, S2 = _series(6000, -70.0)
    doc = build_compare([_doc(t, S, "loud"), _doc(t2, S2, "silent")])
    out = tmp_path / "compare.png"
    plot_compare(doc, [truncated_stats(tr) for tr in doc["compare"]["tracks"]], str(out))
    assert out.stat().st_size > 0


def test_font_family_stays_default_without_a_cjk_font():
    import importlib.util
    from unittest.mock import patch
    from matplotlib import font_manager
    from analyze_loudness import plot
    before = matplotlib.rcParams["font.family"]
    spec = importlib.util.spec_from_file_location("plot_without_cjk_font", plot.__file__)
    module = importlib.util.module_from_spec(spec)
    with patch.object(font_manager.fontManager, "ttflist", []):
        spec.loader.exec_module(module)
    assert matplotlib.rcParams["font.family"] == before
