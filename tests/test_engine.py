"""Unit tests for the guarantees the assignment requires: parsing, lineage guards, model rejection,
forecast refusal and anti-hallucination. Run: `pytest -q`."""
import datetime as dt

import numpy as np
import pandas as pd
import pytest

from oora import db
from oora.units import parse_number, parse_period, parse_unit, split_header


@pytest.mark.parametrize("raw,val,status", [
    ("1,23,456", 123456.0, "ok"), ("12,345.6", 12345.6, "ok"), ("2.5 lakh", 250000.0, "ok"), ("1.2 crore", 12000000.0, "ok"),
    ("NA", None, "missing"), ("–", None, "missing"), ("n.a.", None, "missing"),
])
def test_parse_number(raw, val, status):
    v, s = parse_number(raw)
    assert s == status or (val is None and s in ("missing", "zero_dash"))
    if val is not None:
        assert v == pytest.approx(val)


def test_units_and_periods():
    u = parse_unit("Rs lakh")
    assert u["unit"] == "INR crore" and u["scale"] == pytest.approx(0.01)
    p = parse_period("2022-23")
    assert p["type"] == "fiscal_year" and p["start"] == dt.datetime(2022, 4, 1)
    assert split_header("Hospital beds 2022 (no.)") == ("Hospital beds", "no.", "2022")


@pytest.fixture()
def mem_db(monkeypatch, tmp_path):
    url = f"sqlite:///{tmp_path / 't.db'}"
    eng = db.init_db(reset=True, url=url)
    from sqlalchemy.orm import Session
    s = Session(eng)
    g = db.Geography(name="A", level="block")
    s.add(g)
    v = db.Variable(key="beds", label="Beds", category="healthcare", unit="no.", unit_kind="count", origin="original")
    p = db.Variable(key="population", label="Population", category="population_demographics", unit="persons", unit_kind="population", origin="original")
    s.add_all([v, p])
    s.flush()
    s.add_all([db.DataPoint(id="DP-O-000001", variable_id=v.id, value=100, geography_id=g.id, period="2022", origin="original", is_canonical=True),
               db.DataPoint(id="DP-O-000002", variable_id=p.id, value=50000, geography_id=g.id, period="2022", origin="original", is_canonical=True),
               db.DataPoint(id="DP-O-000003", variable_id=v.id, value=None, geography_id=g.id, period="2018", origin="original", is_canonical=True)])
    s.flush()
    yield s, g
    s.close()


def _method():
    return dict(objective="t", methodology="t", formula="a/b", calculation="t", rule="per_capita", recompute=dict(op="ratio", scale=1000))


def test_writer_enforces_duplicates_cycles_and_unsupported_inputs(mem_db):
    from oora.store import CycleError, DerivedWriter
    s, g = mem_db
    W = DerivedWriter(s)
    pc = W.variable("beds_per_1000", "Beds per 1000", category="healthcare", unit="per 1000", unit_kind="ratio", rule="per_capita",
                    input_keys=["beds", "population"])
    dp = W.add(pc, geography_id=g.id, period="2022", value=2.0, parents=[("DP-O-000001", "numerator"), ("DP-O-000002", "denominator_population")],
               method=_method())
    assert dp is not None and dp.id.startswith("DP-D-")
    assert W.add(pc, geography_id=g.id, period="2022", value=2.0, parents=[("DP-O-000001", "numerator")], method=_method()) is None
    assert W.stats["rejected_duplicate"] == 1
    assert W.add(pc, geography_id=g.id, period="2018", value=1.0, parents=[("DP-O-000003", "numerator")], method=_method()) is None
    assert W.stats["rejected_unsupported_input"] == 1
    with pytest.raises(CycleError):
        W.variable("beds", "Beds", category="healthcare", unit="no.", unit_kind="count", rule="x", input_keys=["beds_per_1000"])
    s.flush()
    doc = s.query(db.Methodology).filter_by(datapoint_id=dp.id).one().doc
    for k in ("research_objective", "input_variables", "original_data_sources", "mathematical_formula", "model_version", "reproducibility"):
        assert doc.get(k), k
    assert {x["datapoint_id"] for x in doc["original_data_sources"]} == {"DP-O-000001", "DP-O-000002"}


def test_model_selection_rejects_noise():
    from oora.selection.model_selection import select_model
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.normal(size=(36, 4)), columns=["y", "a", "b", "c"]) + 10
    r = select_model(df, "y", ["a", "b", "c"], "noise")
    assert r["status"] == "no_model" or r["selected"]["out_of_sample"]["r2_oos"] > 0
    assert r["rejected"], "unsuitable models must be recorded as rejected"


def test_model_selection_picks_logistic_for_binary():
    from oora.selection.model_selection import select_model
    rng = np.random.default_rng(1)
    x = rng.normal(size=60)
    y = (x + rng.normal(scale=0.5, size=60) > 0).astype(int)
    r = select_model(pd.DataFrame(dict(y=y, x=x)), "y", ["x"], "binary")
    assert r["status"] == "selected" and r["selected"]["family"] == "Logistic regression"
    assert any("linear probability" in j["model"] for j in r["rejected"])


def test_forecast_refuses_long_horizons_and_reports_intervals():
    from oora.stats.timeseries import forecast_series
    t = pd.date_range("2010", periods=12, freq="YS")
    y = pd.Series(1000 * 1.05 ** np.arange(12) * np.exp(np.random.default_rng(2).normal(0, 0.01, 12)), index=t)
    r = forecast_series(y, monthly=False, horizons=(5, 10, 15), name="test")
    assert r["forecasts"]["15"]["status"] == "rejected"
    f5 = r["forecasts"]["5"]
    assert f5["status"] == "ok" and f5["pi95"][0] < f5["point"] < f5["pi95"][1]


def test_narrative_labeller_cannot_invent_numbers(monkeypatch):
    from oora.llm import classifier
    monkeypatch.setattr(classifier.client, "chat_json", lambda *a, **k: {"facts": [
        {"token": "999", "variable": "Hospitals", "geography": "A", "unit": "no.", "period": "2022", "is_statistic": True},
        {"token": "42", "variable": "Hospitals", "geography": "A", "unit": "no.", "period": "2022", "is_statistic": True}]})
    monkeypatch.setattr(classifier.client, "available", lambda: True)
    out = classifier.label_narrative("Block A had 42 hospitals in 2022.", ["42"], ["A"])
    assert [f["token"] for f in out] == ["42"]


def test_spreadsheet_extraction(tmp_path):
    """Excel and CSV inputs produce the same structures as PDFs: captions, flattened merged headers,
    district-total rows flagged as aggregates, notes as narrative sentences."""
    openpyxl = pytest.importorskip("openpyxl")
    from oora.extraction.interpret import interpret_table
    from oora.extraction.tabular_extract import extract_tabular
    from oora.ingest import extract_document

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Banking"
    ws.append(["Table 1: Bank branches by block, 2022"])
    ws.append([])
    ws.append(["Block", "Bank branches (no.)", "ATMs (no.)"])
    ws.append(["Alpha", 1200, 3])
    ws.append(["Beta", 4, 0])
    ws.append(["District total", 1204, 3])
    ws.append([])
    ws.append(["Note: 1 of the 2 blocks had no ATM in 2022."])
    ws2 = wb.create_sheet("Trend")
    ws2.append(["Block", "Bank branches (no.)", None])
    ws2.append([None, 2018, 2022])
    ws2.merge_cells("A1:A2")
    ws2.merge_cells("B1:C1")
    ws2.append(["Alpha", 1100, 1200])
    ws2.append(["Beta", 3, 4])
    xl = tmp_path / "banks.xlsx"
    wb.save(xl)

    ex = extract_document(xl)
    assert [p.method for p in ex.pages] == ["sheet", "sheet"]
    t1, t2 = ex.tables
    assert t1.caption.startswith("Table 1") and t1.page_no == 1 and t1.table_ref == "banks!Banking#T1"
    assert t2.header == ["Block", "Bank branches 2018 (no.)", "Bank branches 2022 (no.)"]
    assert [s.text for s in ex.sentences] == ["Note: 1 of the 2 blocks had no ATM in 2022."]
    c, _, _ = interpret_table(t1, ("D", "district"))
    vals = {(x.label, x.geo_name): (x.value, x.period_raw, x.is_aggregate_row) for x in c}
    assert vals[("Bank branches", "Alpha")] == (1200.0, "2022", False)
    assert vals[("Bank branches", "D")] == (1204.0, "2022", True)
    c2, _, _ = interpret_table(t2, ("D", "district"))
    assert sorted({x.period_raw for x in c2}) == ["2018", "2022"]

    csvf = tmp_path / "02_public_amenities.csv"
    csvf.write_text("Block;Public toilets 2022 (no.)\nAlpha;\"1,250\"\nBeta;NA\n")
    ex = extract_tabular(csvf)
    (t,) = ex.tables
    assert t.caption == "Public amenities" and t.header == ["Block", "Public toilets 2022 (no.)"]
    c, _, _ = interpret_table(t, ("D", "district"))
    got = {x.geo_name: (x.value, x.value_status) for x in c}
    assert got["Alpha"] == (1250.0, "ok") and got["Beta"][0] is None

    with pytest.raises(ValueError):
        extract_document(tmp_path / "x.docx")
