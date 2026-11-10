"""Station rain parsing and the day-boundary check."""

from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from rovellons import stations


def test_parse_aemet_prec_reads_trace_and_drops_accumulations():
    rows = pl.DataFrame(
        {
            "fecha": ["2000-01-01", "2000-01-02", "2000-01-03", "2000-01-04"],
            "indicativo": ["X"] * 4,
            "prec": ["12,4", "Ip", "Acum", "0,0"],
        }
    )
    out = stations.parse_aemet_prec(rows)
    assert out["p_mm"].to_list() == [12.4, 0.0, 0.0]
    assert out["date"].to_list() == [date(2000, 1, 1), date(2000, 1, 2), date(2000, 1, 4)]
    assert out["network"].unique().to_list() == ["aemet"]


def test_day_alignment_tells_utc_days_from_0707_days():
    rng = np.random.default_rng(3)
    days = [date(2000, 1, 1) + timedelta(days=i) for i in range(1500)]
    ref = rng.gamma(0.4, 5.0, len(days))
    reference = pl.DataFrame({"point_id": 1, "date": days, "p_ref": ref})
    nxt = np.r_[ref[1:], 0.0]
    shifted = stations.MIX_D * ref + stations.MIX_NEXT * nxt
    series = pl.concat(
        [
            pl.DataFrame({"group": "utc", "id": "a", "point_id": 1, "date": days, "p_mm": ref}),
            pl.DataFrame(
                {"group": "0707", "id": "b", "point_id": 1, "date": days, "p_mm": shifted}
            ),
        ]
    )
    out = stations.day_alignment(series, reference)
    assert out["utc"]["D"] == pytest.approx(1.0) and out["utc"]["share_mix_beats_D"] == 0.0
    assert out["0707"]["share_mix_beats_D"] == 1.0
    assert out["0707"]["D+1"] > out["0707"]["D-1"]


def test_xema_daily_keeps_values_with_a_missing_status(tmp_path, monkeypatch):
    monkeypatch.setenv("ROVELLONS_DATA", str(tmp_path))
    raw = tmp_path / "raw" / "xema"
    raw.mkdir(parents=True)
    pl.DataFrame(
        {
            "codi_estacio": ["A", "A", "A", "A"],
            "data_lectura": [date(2025, 6, 26) + timedelta(days=i) for i in range(4)],
            "valor": [0.0, 1.5, 2.0, None],
            "estat": ["Representatiu", None, "No representatiu", "Representatiu"],
        }
    ).write_parquet(raw / "daily_1300.parquet")
    assert stations.xema_daily()["p_mm"].to_list() == [0.0, 1.5]
