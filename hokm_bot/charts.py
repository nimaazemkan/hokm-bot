"""
ساخت نمودارهای فارسی با matplotlib.
خروجی: فایل PNG در assets/img/charts/
"""
from __future__ import annotations

import os
import urllib.request
from pathlib import Path

# کش matplotlib داخل پروژه (جلوگیری از خطای permission در محیط‌های محدود)
os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parent / ".mplconfig"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")  # بدون نمایشگر

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

from . import texts  # noqa: E402
from .config import CHARTS_DIR, FONT_BOLD, FONT_REGULAR, FONT_URLS  # noqa: E402
from .utils import fa_num, shape_fa  # noqa: E402

# ── فونت فارسی ────────────────────────────────────────────
_FONT_READY = False


def ensure_font() -> bool:
    """دانلود فونت وازیرمتن در صورت نیاز؛ True یعنی فونت فارسی در دسترس است."""
    global _FONT_READY
    if _FONT_READY:
        return True
    try:
        for name, urls in FONT_URLS.items():
            dest = FONT_REGULAR.parent / name
            if dest.exists() and dest.stat().st_size > 10_000:
                continue
            for url in urls:
                try:
                    urllib.request.urlretrieve(url, dest)
                    if dest.stat().st_size > 10_000:
                        break
                except Exception:
                    continue
        if FONT_REGULAR.exists():
            font_manager.fontManager.addfont(str(FONT_REGULAR))
            if FONT_BOLD.exists():
                font_manager.fontManager.addfont(str(FONT_BOLD))
            _FONT_READY = True
    except Exception:
        _FONT_READY = False
    return _FONT_READY


def fa(text) -> str:
    """آماده‌سازی متن فارسی برای رسم (در صورت نبود raqm، shaping + bidi)."""
    return shape_fa(text)


# ── پالت و استایل مشترک ───────────────────────────────────
BG = "#12162e"
CARD = "#1b2140"
GOLD = "#ffc93c"
GREEN = "#2ecc71"
RED = "#e74c3c"
BLUE = "#5dade2"
TEXT = "#f5f6fa"
GRID = "#2c3460"


def _apply_font() -> None:
    if ensure_font():
        plt.rcParams["font.family"] = ["Vazirmatn", "DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False


def _style_axes(ax, title: str) -> None:
    ax.figure.set_facecolor(BG)
    ax.set_facecolor(CARD)
    ax.set_title(fa(title), color=GOLD, fontsize=15, fontweight="bold", pad=14)
    ax.tick_params(colors=TEXT, labelsize=11)
    for spine in ax.spines.values():
        spine.set_color(GRID)
    ax.grid(color=GRID, linestyle="--", linewidth=0.6, alpha=0.7)


def _pct_fa(pct: float) -> str:
    """برچسب درصد فارسی برای نمودار دایره‌ای."""
    return fa_num(f"٪{pct:.0f}")


def _save(fig, name: str) -> Path:
    out = CHARTS_DIR / name
    fig.savefig(out, dpi=130, facecolor=fig.get_facecolor(),
                bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return out


# ── نمودارها ──────────────────────────────────────────────
def leaderboard_chart(rows: list[dict], limit: int = 10) -> Path | None:
    """نمودار افقی برد بازیکنان (۱۰ نفر برتر)."""
    data = [r for r in rows if r["games"] > 0][:limit]
    if not data:
        return None
    _apply_font()
    names = [fa(f'{r["user"].first_name} {r["user"].last_name}') for r in data]
    wins = [r["wins"] for r in data]
    rates = [r["rate"] for r in data]

    fig, ax = plt.subplots(figsize=(9.5, 0.66 * len(names) + 2.4))
    fig.patch.set_facecolor(BG)
    colors = [GOLD if i == 0 else BLUE for i in range(len(names))]
    bars = ax.barh(names, wins, color=colors, height=0.62, zorder=3)
    for bar, w, rate in zip(bars, wins, rates):
        ax.text(bar.get_width() + max(wins) * 0.015,
                bar.get_y() + bar.get_height() / 2,
                fa(fa_num(f"{w} برد — ٪{rate}")),
                va="center", ha="left", color=TEXT, fontsize=10.5)
    _style_axes(ax, texts.CHART_LB_TITLE)
    ax.set_xlabel(fa(texts.CHART_AXIS_WINS), color=TEXT, fontsize=11)
    ax.set_xlim(0, max(wins) * 1.42 if max(wins) else 1)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    return _save(fig, "lb.png")


def monthly_chart(series: list[tuple[str, int, int]], name: str) -> Path | None:
    """روند درصد برد ماهانه یک بازیکن (ستون تعداد بازی + خط درصد برد)."""
    if not series:
        return None
    _apply_font()
    months = [fa(fa_num(m)) for m, _, _ in series]
    games = [g for _, g, _ in series]
    rates = [round(100 * w / g) if g else 0 for _, g, w in series]

    fig, ax1 = plt.subplots(figsize=(10, 5.2))
    fig.patch.set_facecolor(BG)
    ax1.bar(months, games, color=BLUE, alpha=0.45, width=0.55, zorder=2)
    ax1.set_ylabel(fa(texts.CHART_AXIS_GAMES), color=TEXT, fontsize=11)
    ax1.set_ylim(0, (max(games) or 1) * 1.25)

    ax2 = ax1.twinx()
    ax2.plot(months, rates, color=GOLD, marker="o", linewidth=2.6,
             markersize=8, zorder=4)
    for x, r in enumerate(rates):
        ax2.annotate(fa(fa_num(f"٪{r}")), (x, r), textcoords="offset points",
                     xytext=(0, 13), ha="center", color=GOLD, fontsize=10)
    ax2.set_ylabel(fa(texts.CHART_AXIS_RATE), color=TEXT, fontsize=11)
    ax2.set_ylim(0, 118)
    ax2.grid(False)
    for a in (ax1, ax2):
        a.tick_params(colors=TEXT, labelsize=10.5)

    _style_axes(ax1, f"{texts.CHART_MONTHLY_TITLE} — {name}")
    ax1.legend(
        handles=[
            Patch(facecolor=BLUE, alpha=0.5, label=fa(texts.CHART_AXIS_GAMES)),
            Line2D([], [], color=GOLD, marker="o", linewidth=2.6,
                   label=fa(texts.CHART_AXIS_RATE)),
        ],
        loc="upper center", ncol=2, frameon=True, facecolor=CARD,
        edgecolor=GRID, labelcolor=TEXT, fontsize=10.5,
    )
    return _save(fig, "monthly.png")


def results_pie(wins: int, losses: int, draws: int) -> Path | None:
    if wins + losses + draws == 0:
        return None
    _apply_font()
    labels, sizes, colors = [], [], []
    if wins:
        labels.append(fa(fa_num(f"{texts.CHART_LEGEND_W} ({wins})")))
        colors.append(GREEN); sizes.append(wins)
    if losses:
        labels.append(fa(fa_num(f"{texts.CHART_LEGEND_L} ({losses})")))
        colors.append(RED); sizes.append(losses)
    if draws:
        labels.append(fa(fa_num(f"{texts.CHART_LEGEND_D} ({draws})")))
        colors.append(GOLD); sizes.append(draws)

    fig, ax = plt.subplots(figsize=(7.5, 7))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    wedges, _, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct=_pct_fa, startangle=90,
        textprops={"color": TEXT, "fontsize": 13},
        wedgeprops={"edgecolor": BG, "linewidth": 2.5})
    for t in autotexts:
        t.set_color("#12162e")
        t.set_fontweight("bold")
        t.set_fontsize(14)
    ax.set_title(fa(texts.CHART_PIE_TITLE), color=GOLD, fontsize=15,
                 fontweight="bold")
    return _save(fig, "pie.png")


def h2h_chart(x_name: str, y_name: str, xw: int, yw: int, draws: int) -> Path | None:
    if xw + yw + draws == 0:
        return None
    _apply_font()
    labels = [fa(fa_num(f"{x_name} ({xw})")), fa(fa_num(f"{y_name} ({yw})"))]
    sizes = [xw, yw]
    colors = [GREEN, RED]
    if draws:
        labels.append(fa(fa_num(f"{texts.CHART_LEGEND_D} ({draws})")))
        sizes.append(draws)
        colors.append(GOLD)

    fig, ax = plt.subplots(figsize=(7.5, 7))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    _, _, autotexts = ax.pie(
        sizes, labels=labels, colors=colors, autopct=_pct_fa, startangle=90,
        textprops={"color": TEXT, "fontsize": 13},
        wedgeprops={"edgecolor": BG, "linewidth": 2.5})
    for t in autotexts:
        t.set_color("#12162e")
        t.set_fontweight("bold")
        t.set_fontsize(14)
    ax.set_title(fa(texts.CHART_H2H_TITLE.format(x=x_name, y=y_name)),
                 color=GOLD, fontsize=14, fontweight="bold")
    return _save(fig, "h2h.png")
