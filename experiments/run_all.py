"""
Bütün deneyler:   python main.py experiments

Çıktılar: results/*.csv, results/ozet.json ve docs/figures/*.png (yaklaşık 2 dakika sürer).
Gecikme ölçümleri (E6, E9) bilgisayara göre değişir; diğer bütün sayılar her çalıştırmada aynıdır.
"""
from __future__ import annotations

import json
import platform
import time

from . import esci, plots, synthetic
from .common import RESULTS


def main() -> None:
    start = time.perf_counter()

    def step(title: str) -> None:
        print(f"[{time.perf_counter() - start:5.0f} sn] {title}", flush=True)

    step("Katalog indeksleniyor")
    bench = synthetic.load_bench()

    step("E1 ağırlık ayarları, E3 sorgu tipleri, E4 anlamlılık")
    plots.weight_configs(synthetic.e1_weight_configs(bench))
    plots.query_types(synthetic.e3_query_types(bench))
    synthetic.noise_audit(bench)
    plots.significance(synthetic.e4_significance(bench))

    step("E2 ağırlık öğrenme")
    learned = synthetic.e2_learn_weights(bench)
    surface = learned["cosine"].pop("means")
    learned["fractional"].pop("means")
    plots.weight_surface(learned["grid"], surface)

    step("E5 tahmini CTR")
    click = synthetic.e5_click_models(bench)
    plots.clicks(click["rows"], click["curves"])

    step("E6 parametrik filtreler")
    synthetic.e6_filters(bench)

    step("E7 gürültü ve tohum kararlılığı (30 yeni katalog)")
    plots.robustness(synthetic.e7_robustness()["rows"])

    step("E8 ön işleme, E10 kalite skoru")
    synthetic.e8_preprocessing(bench)
    synthetic.e10_quality(bench)

    step("E9 gecikme ve ölçekleme")
    plots.scaling(synthetic.e9_latency(bench)["scaling"])

    step("E11 gerçek veri (Amazon ESCI)")
    real = esci.run()
    plots.esci(real["rows"])

    summary = {
        "python": platform.python_version(), "katalog": bench.engine.index.stats(), "sorgu": len(bench.queries),
        "ağırlık_öğrenme": {k: learned[k] for k in ("cosine", "fractional")},
        "esci": {k: v for k, v in real.items() if k != "rows"},
    }
    (RESULTS / "ozet.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    step("Bitti. Tablolar: results/   Grafikler: docs/figures/")


if __name__ == "__main__":
    main()
