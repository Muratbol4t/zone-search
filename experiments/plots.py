"""Rapor grafikleri. Renk her grafikte aynı ağırlık ayarını gösterir."""
from __future__ import annotations

from typing import Dict, List, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import FixedFormatter, FixedLocator, ScalarFormatter  # noqa: E402

from .common import CONFIGS, FIGURES, PROJECT  # noqa: E402

INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
PALETTE = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17")   # renk körlüğüne uygun sıra
COLORS = dict(zip(CONFIGS, PALETTE))
BLUES = LinearSegmentedColormap.from_list(
    "blues", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])

plt.rcParams.update({
    "figure.dpi": 100, "savefig.dpi": 170, "font.size": 9, "text.color": INK, "axes.labelcolor": MUTED,
    "axes.edgecolor": GRID, "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left", "legend.frameon": False,
    "lines.linewidth": 2, "lines.solid_capstyle": "round",
})


def _save(fig, name: str) -> None:
    """Sayısal eksenlere Türkçe ondalık virgül koyar ve grafiği yazar."""
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.canvas.draw()
    for axis in (a for ax in fig.axes for a in (ax.xaxis, ax.yaxis)):
        if isinstance(axis.get_major_formatter(), ScalarFormatter):
            labels = [t.get_text().replace(".", ",") for t in axis.get_ticklabels()]
            axis.set_major_locator(FixedLocator(axis.get_ticklocs()))
            axis.set_major_formatter(FixedFormatter(labels))
    fig.savefig(FIGURES / f"{name}.png", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def _tr(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def _forest(ax, rows: Sequence[dict], label: str, digits: int = 3) -> None:
    """Fark ve %95 güven aralığı; sıfır çizgisi Proje ağırlıklarıdır."""
    ys = range(len(rows))[::-1]
    for y, r in zip(ys, rows):
        clear = r["GA alt"] > 0 or r["GA üst"] < 0
        ax.plot([r["GA alt"], r["GA üst"]], [y, y], color=PALETTE[0] if clear else "#9c9c9c", zorder=2)
        ax.scatter([r["fark"]], [y], s=46, color=PALETTE[0] if clear else "#9c9c9c", edgecolor="white",
                   linewidth=1.5, zorder=3)
        ax.annotate(f"{r['fark']:+.{digits}f}".replace(".", ","), (r["fark"], y), xytext=(0, 7),
                    textcoords="offset points", ha="center", fontsize=8, color=INK)
    ax.axvline(0, color=MUTED, linewidth=1.5, linestyle=(0, (4, 3)), zorder=1)
    ax.set_yticks(list(ys), [r[label] for r in rows], color=INK)
    ax.set_ylim(-0.6, len(rows) - 0.3)
    ax.grid(axis="y", visible=False)


def _heatmap(ax, matrix: np.ndarray, rows: Sequence[str], cols: Sequence[str], digits: int = 2) -> None:
    ax.imshow(matrix, cmap=BLUES, aspect="auto", vmin=np.nanmin(matrix), vmax=1)
    middle = (np.nanmin(matrix) + 1) / 2
    for (i, j), v in np.ndenumerate(matrix):
        ax.text(j, i, _tr(v, digits), ha="center", va="center", fontsize=8.5, color="white" if v > middle else INK)
    ax.set_xticks(range(len(cols)), cols)
    ax.set_yticks(range(len(rows)), rows, color=INK)
    ax.set_xticks(np.arange(len(cols) + 1) - 0.5, minor=True)
    ax.set_yticks(np.arange(len(rows) + 1) - 0.5, minor=True)
    ax.grid(which="major", visible=False)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(which="both", length=0)
    ax.spines[:].set_visible(False)


def weight_configs(rows: List[dict]) -> None:
    """E1: ağırlık ayarı × yöntem."""
    methods = ("Kosinüs WZS", "Kısmi WZS", "Boole WZS", "BM25F")
    matrix = np.array([[next(r["NDCG@10"] for r in rows if r["ayar"] == c and r["yöntem"] == m) for m in methods]
                       for c in CONFIGS])
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    _heatmap(ax, matrix, list(CONFIGS), methods, 3)
    ax.set_title("NDCG@10: ağırlık ayarı ve skorlama yöntemi")
    flat = {r["yöntem"]: r["NDCG@10"] for r in rows if r["ayar"] == "zone yok"}
    ax.set_xlabel("Zone ayrımı yapmayan referanslar:  " + ",  ".join(f"{k} {_tr(v, 3)}" for k, v in flat.items()))
    _save(fig, "e1_agirlik_ayarlari")


def weight_surface(grid, means: np.ndarray) -> None:
    """E2: yorum ağırlığı 0,1 iken başlık-marka düzlemi."""
    lookup = {g.as_tuple(): m for g, m in zip(grid, means)}
    steps = [round(i / 10, 1) for i in range(10)]
    surface = np.full((10, 10), np.nan)
    for i, brand in enumerate(steps):
        for j, title in enumerate(steps):
            rest = round(0.9 - title - brand, 1)
            if rest >= 0:
                surface[i, j] = lookup[(title, brand, rest, 0.1)]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    image = ax.imshow(surface, origin="lower", cmap=BLUES, aspect="auto")
    middle = np.nanmin(surface) + 0.55 * (np.nanmax(surface) - np.nanmin(surface))
    for (i, j), v in np.ndenumerate(surface):
        if not np.isnan(v):
            project = (steps[j], steps[i]) == (0.4, 0.3)
            ax.text(j, i, _tr(v), ha="center", va="center", fontsize=7.5, color="white" if v > middle else INK,
                    fontweight="bold" if project else "normal")
            if project:
                ax.add_patch(plt.Rectangle((j - 0.5, i - 0.5), 1, 1, fill=False, edgecolor=PALETTE[1], linewidth=2.5))
    labels = [_tr(s, 1) for s in steps]
    ax.set_xticks(range(10), labels)
    ax.set_yticks(range(10), labels)
    ax.set_xlabel("başlık ağırlığı")
    ax.set_ylabel("marka ağırlığı")
    ax.grid(False)
    ax.annotate("turuncu çerçeve:\nproje ağırlıkları", (0.97, 0.95), xycoords="axes fraction", ha="right", va="top",
                fontsize=8.5, color=INK)
    fig.colorbar(image, ax=ax, label="NDCG@10").outline.set_visible(False)
    ax.set_title("Kosinüs WZS, yorum = 0,1 sabit; kalan ağırlık açıklamada")
    _save(fig, "e2_agirlik_yuzeyi")


def query_types(rows: List[dict]) -> None:
    types = [k for k in rows[0] if k != "ayar"]
    fig, ax = plt.subplots(figsize=(7.6, 3.1))
    _heatmap(ax, np.array([[r[t] for t in types] for r in rows]), [r["ayar"] for r in rows],
             [t.replace(" + ", " +\n") for t in types])
    ax.set_title("NDCG@10: ağırlık ayarı ve sorgu tipi (Kosinüs WZS)")
    _save(fig, "e3_sorgu_tipi")


def significance(rows: List[dict]) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    _forest(ax, rows, "karşılaştırma")
    ax.set_xlabel("NDCG@10 farkı (sistem − proje ağırlıkları), %95 bootstrap güven aralığı")
    ax.set_title("Kosinüs WZS + proje ağırlıklarına göre fark, 114 sorgu")
    _save(fig, "e4_anlamlilik")


def clicks(rows: List[dict], curves: Dict[str, np.ndarray]) -> None:
    fig, (left, right) = plt.subplots(1, 2, figsize=(10.2, 3.5), width_ratios=(1, 1.05))
    positions = np.arange(1, 6)
    for name, curve in curves.items():
        left.plot(positions, curve[:5], color=COLORS[name], marker="o", ms=6, mec="white", mew=1.2, label=name)
    left.set_xticks(positions)
    left.set_ylim(0, None)
    left.set_xlabel("sonuç sırası")
    left.set_ylabel("beklenen tıklama olasılığı")
    left.set_title("Sıraya göre tıklama (PBM, ilk 5 sıra)")
    left.legend(fontsize=8)
    _forest(right, [r for r in rows if r["ayar"] != PROJECT], "ayar")
    right.set_xlabel("CTR@10 farkı (ayar − proje), %95 güven aralığı")
    right.set_title("Tahmini CTR farkı")
    fig.tight_layout(w_pad=2.5)
    _save(fig, "e5_ctr")


def robustness(rows: List[dict]) -> None:
    titles = {"rival_review": "Rakip marka anan yorum oranı", "brandless_title": "Markasız başlık oranı"}
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 3.5), sharey=True)
    for ax, (parameter, title) in zip(axes, titles.items()):
        for name in CONFIGS:
            series = [r for r in rows if r["parametre"] == parameter and r["ayar"] == name]
            ax.plot([r["oran"] for r in series], [r["NDCG@10"] for r in series], color=COLORS[name], marker="o",
                    ms=6, mec="white", mew=1.2, label=name)
        ax.set_title(title)
        ax.set_xlabel("üreticideki olasılık")
        ax.set_ylim(0.55, 1)
    axes[0].set_ylabel("NDCG@10 (5 katalog ortalaması)")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=6, fontsize=8.5,
               bbox_to_anchor=(0.5, -0.13))
    _save(fig, "e7_gurultu_taramasi")


def scaling(rows: List[dict]) -> None:
    fig, (left, right) = plt.subplots(1, 2, figsize=(9.2, 3.1))
    n = [r["ürün"] / 1000 for r in rows]
    left.plot(n, [r["indeksleme sn"] for r in rows], color=PALETTE[0], marker="o", ms=7, mec="white")
    left.set_title("İndeks kurma süresi (sn)")
    right.plot(n, [r["ort. sorgu ms"] for r in rows], color=PALETTE[0], marker="o", ms=7, mec="white", label="ortalama")
    right.plot(n, [r["p95 sorgu ms"] for r in rows], color=PALETTE[1], marker="o", ms=7, mec="white", label="p95")
    right.set_title("Sorgu süresi (ms)")
    right.legend()
    for ax in (left, right):
        ax.set_xlabel("ürün sayısı (bin)")
        ax.set_ylim(0, None)
    _save(fig, "e9_olcekleme")


def esci(rows: List[dict]) -> None:
    fig, ax = plt.subplots(figsize=(7.4, 4.2))
    _forest(ax, [r for r in rows if r["fark"] and r["sistem"] != "Rastgele"], "sistem")
    ax.set_xlabel("NDCG farkı (sistem − Kosinüs WZS · Proje), %95 bootstrap güven aralığı")
    ax.set_title("Gerçek Amazon verisi (ESCI), 500 test sorgusu")
    _save(fig, "e11_esci")
