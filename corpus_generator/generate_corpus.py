"""Render the synthetic development corpus as government-style PDFs.

python -m corpus_generator.generate_corpus   ->  data/raw/*.pdf  and  data/new_upload/*.pdf

Deliberate real-world messiness (the engine must cope with it):
  * Indian digit grouping (12,34,567), lakh / crore units, fiscal years (2015-16)
  * tables that span pages with repeated headers and no caption on later pages
  * wide (years as columns), long (Indicator | Value | Unit | Year) and point-location tables
  * duplicated observations across documents (Population 2011 repeated)
  * contradictions (a block's beds in narrative text, a typo in a population figure,
    an education "District Total" row that does not equal the sum of blocks)
  * missing cells ("NA", "-") and a scanned (image-only) annexure page that needs OCR
"""
from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (Image as RLImage, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from corpus_generator.world import DISTRICT, TEHSILS, build_world

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
NEW = ROOT / "data" / "new_upload"
DISCLAIMER = "SYNTHETIC DEVELOPMENT CORPUS - generated test data, not real statistics"

styles = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=6)
H2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("b", parent=styles["BodyText"], fontSize=9.5, leading=13)
CAP = ParagraphStyle("cap", parent=styles["BodyText"], fontSize=9, leading=11, fontName="Helvetica-Bold", spaceBefore=6, spaceAfter=3)
SMALL = ParagraphStyle("s", parent=styles["BodyText"], fontSize=7.5, textColor=colors.grey)


def ind(n) -> str:
    """Indian digit grouping: 1234567 -> 12,34,567."""
    if n is None or (isinstance(n, float) and np.isnan(n)):
        return "NA"
    neg = n < 0
    n = int(round(abs(n)))
    s = str(n)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts + [tail])
    return ("-" if neg else "") + s


def lakh(n) -> str:
    return f"{n / 1e5:.2f}"


def fy(y: int) -> str:
    return f"{y}-{str(y + 1)[-2:]}"


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.grey)
    canvas.drawString(15 * mm, 10 * mm, DISCLAIMER)
    canvas.drawRightString(195 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def table(data, col_widths=None, font=7.5):
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.black),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dde4ee")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), font),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 1.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
    ]))
    return t


def build(path: Path, title: str, dept: str, story_items: list):
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            topMargin=15 * mm, bottomMargin=18 * mm, title=title, author=dept)
    story = [Paragraph(f"Government of {DISTRICT} District (Synthetic)", SMALL),
             Paragraph(title, H1), Paragraph(dept, BODY), Paragraph(f"<i>{DISCLAIMER}</i>", SMALL), Spacer(1, 6)]
    story.extend(story_items)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)


def scanned_table_image(rows, title) -> RLImage:
    """Render a table as a raster image to emulate a scanned annexure (no text layer)."""
    font_path = "/System/Library/Fonts/Supplemental/Arial.ttf"
    try:
        f = ImageFont.truetype(font_path, 34)
        fb = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 36)
    except OSError:
        f = fb = ImageFont.load_default()
    W, rh = 1700, 64
    H = rh * (len(rows) + 3)
    img = Image.new("L", (W, H), 250)
    dr = ImageDraw.Draw(img)
    dr.text((40, 20), title, font=fb, fill=10)
    colx = [40, 600, 1050, 1660]
    y0 = 100
    for i, row in enumerate(rows):
        y = y0 + i * rh
        dr.line([(colx[0], y), (colx[-1], y)], fill=40, width=2)
        for j, cell in enumerate(row):
            dr.text((colx[j] + 14, y + 12), str(cell), font=fb if i == 0 else f, fill=15)
    yend = y0 + len(rows) * rh
    dr.line([(colx[0], yend), (colx[-1], yend)], fill=40, width=2)
    for x in colx:
        dr.line([(x, y0), (x, yend)], fill=40, width=2)
    rng = np.random.default_rng(7)
    arr = np.array(img).astype(float) + rng.normal(0, 6, (H, W))
    img = Image.fromarray(np.clip(arr, 0, 255).astype("uint8")).rotate(0.4, fillcolor=250)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return RLImage(buf, width=170 * mm, height=170 * mm * H / W)


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    NEW.mkdir(parents=True, exist_ok=True)
    w = build_world()
    b = w.blocks
    P = lambda s: Paragraph(s, BODY)
    C = lambda s: Paragraph(s, CAP)

    P01, P11, P21 = b.pop2001.sum(), b.pop2011.sum(), b.pop2021.sum()
    items = [
        Paragraph("1. Overview", H2),
        P(f"{DISTRICT} district comprises {len(TEHSILS)} tehsils and {len(b)} community development blocks spread over "
          f"{b.area_sqkm.sum():,.1f} sq km. The district population stood at {lakh(P01)} lakh in Census 2001 and rose to "
          f"{lakh(P11)} lakh in Census 2011. The 2021 enumeration recorded {lakh(P21)} lakh persons, implying a decadal "
          f"growth of {100 * (P21 / P11 - 1):.2f} per cent between 2011 and 2021."),
        P(f"The urban population of the district in 2011 was {lakh(b.urban_pop2011.sum())} lakh, concentrated in "
          f"{DISTRICT} tehsil. The literacy rate varied from {b.literacy2011.min()}% to {b.literacy2011.max()}% across blocks."),
        C("Table 1.1: Area and population by block, Census 2001-2021"),
        table([["Block", "Tehsil", "Area (sq km)", "Population 2001", "Population 2011", "Population 2021"]] +
              [[r.block, r.tehsil, f"{r.area_sqkm:.1f}", ind(r.pop2001), ind(r.pop2011), ind(r.pop2021)] for r in b.itertuples()] +
              [["District Total", "", f"{b.area_sqkm.sum():.1f}", ind(P01), ind(P11), ind(P21)]]),
        PageBreak(),
        C("Table 1.2: Households and population characteristics by block, Census 2011"),
        table([["Block", "Households (no.)", "Urban population (persons)", "Literacy rate (%)", "Sex ratio (females per 1000 males)"]] +
              [[r.block, ind(r.households2011), ind(r.urban_pop2011), f"{r.literacy2011:.1f}", str(r.sex_ratio2011)] for r in b.itertuples()]),
        C("Table 1.3: Location of block headquarters"),
        table([["Block", "Latitude", "Longitude"]] + [[r.block, f"{r.lat:.4f}", f"{r.lon:.4f}"] for r in b.itertuples()]),
    ]
    build(RAW / "01_census_demographic_profile.pdf", "District Census Handbook - Demographic Profile",
          "Directorate of Census Operations", items)

    H = w.hospitals
    items = [
        Paragraph("Summary", H2),
        P(f"As of March 2022 the district had {int(b.hospitals2022.sum())} public hospitals with a combined capacity of "
          f"{ind(b.beds2022.sum())} beds and {ind(b.doctors2022.sum())} doctors in position. In addition, "
          f"{int(b.phc2022.sum())} Primary Health Centres serve rural blocks. The population of the district was "
          f"{lakh(P11)} lakh as per Census 2011."),
        P("Bed availability is markedly lower in the southern and western blocks, where patients travel long distances "
          "to reach a facility with inpatient care."),
        C("Table 2.1: Public health infrastructure by block, 2022"),
        table([["Block", "Population 2011", "Hospitals (no.)", "Hospital beds (no.)", "Doctors (no.)", "Primary Health Centres (no.)"]] +
              [[r.block, ind(r.pop2011), str(r.hospitals2022), ind(r.beds2022), str(r.doctors2022), str(r.phc2022)] for r in b.itertuples()]),
        PageBreak(),
        C("Table 2.2: Public hospitals and beds by block, 2018"),
        table([["Block", "Hospitals (no.)", "Hospital beds (no.)"]] +
              [[r.block, str(r.hospitals2018), ind(r.beds2018)] for r in b.itertuples()]),
        PageBreak(),
        C("Table 2.3: List of public hospitals with location and bed strength, 2022"),
        table([["Facility ID", "Facility", "Type", "Block", "Latitude", "Longitude", "Beds (no.)"]] +
              [[h.hid, h.name, h.kind, h.block, f"{h.lat:.4f}", f"{h.lon:.4f}", str(h.beds)] for h in H.itertuples()],
              font=6.5),
    ]
    build(RAW / "02_district_health_infrastructure.pdf", "District Health Infrastructure Report 2022",
          "Office of the Chief Medical and Health Officer", items)

    tot_s = int(b.schools2022.sum()) + w.notes["education_total_offset"]
    items = [
        P(f"The district had {ind(b.schools2022.sum())} government and aided schools in 2022 with "
          f"{lakh(b.enrolment2022.sum())} lakh students enrolled and {ind(b.teachers2022.sum())} teachers."),
        C("Table 3.1: School infrastructure by block, 2022"),
        table([["Block", "Schools (no.)", "Enrolment (students)", "Teachers (no.)"]] +
              [[r.block, str(r.schools2022), ind(r.enrolment2022), ind(r.teachers2022)] for r in b.itertuples()] +
              [["District Total", ind(tot_s), ind(b.enrolment2022.sum()), ind(b.teachers2022.sum())]]),
        PageBreak(),
        C("Table 3.2: School infrastructure by block, 2018"),
        table([["Block", "Schools (no.)", "Enrolment (students)", "Teachers (no.)"]] +
              [[r.block, str(r.schools2018), ind(r.enrolment2018), ind(r.teachers2018)] for r in b.itertuples()]),
    ]
    build(RAW / "03_education_statistics.pdf", "School Education Statistics 2022", "District Education Office", items)

    da = w.district_annual
    items = [
        P(f"The total road network of the district measured {da.road_km.iloc[-1]:,.1f} km in 2023, compared with "
          f"{da.road_km.iloc[0]:,.1f} km in 2000."),
        C("Table 4.1: Road length by block, 2022"),
        table([["Block", "Road length (km)", "Surfaced road length (km)"]] +
              [[r.block, f"{r.road_km2022:.1f}", f"{r.surfaced_road_km2022:.1f}"] for r in b.itertuples()]),
        PageBreak(),
        C("Table 4.2: Road links between block headquarters"),
        table([["Origin", "Destination", "Road distance (km)"]] +
              [[e.origin, e.destination, f"{e.road_km:.1f}"] for e in w.road_edges.itertuples()]),
        PageBreak(),
        C("Table 4.3: Total road length in the district, 2000-2023"),
        table([["Year", "Total road length (km)"]] + [[str(r.year), f"{r.road_km:,.1f}"] for r in da.itertuples()]),
    ]
    build(RAW / "04_road_infrastructure.pdf", "Public Works Department - Road Infrastructure Report",
          "Public Works Department", items)

    items = [
        P(f"Registered motor vehicles grew from {lakh(da.vehicles.iloc[0])} lakh in 2000 to {lakh(da.vehicles.iloc[-1])} lakh in 2023. "
          "Registrations fell sharply in 2020 during the pandemic before rebounding."),
        C("Table 5.1: Registered motor vehicles, 2000-2023"),
        table([["Year", "Registered motor vehicles (no.)"]] + [[str(r.year), ind(r.vehicles)] for r in da.itertuples()]),
        C("Table 5.2: Public bus stops by block, 2022"),
        table([["Block", "Bus stops (no.)"]] + [[r.block, str(r.bus_stops2022)] for r in b.itertuples()]),
    ]
    build(RAW / "05_transport_mobility.pdf", "Transport and Mobility Statistics", "Regional Transport Office", items)

    na_blocks = set(b.block.iloc[[17, 23, 34]])
    rows = []
    for r in b.itertuples():
        sew = "NA" if r.block in na_blocks else (f"{r.sewer_km2022:.1f}" if r.sewer_km2022 > 0 else "-")
        lp = "NA" if r.block == b.block.iloc[29] else f"{r.lpcd2022:.1f}"
        rows.append([r.block, f"{r.tap_cov2022:.1f}", lp, sew])
    items = [
        P("Household tap connection coverage remains below the state target in most rural blocks. Sewerage networks exist "
          "only in urbanised blocks; '-' denotes no network and 'NA' denotes data not reported."),
        C("Table 6.1: Water supply and sewerage by block, 2022"),
        table([["Block", "Households with tap connection (%)", "Water supply (LPCD)", "Sewer network length (km)"]] + rows),
        PageBreak(),
        Paragraph("Annexure 6A (scanned copy)", H2),
        scanned_table_image([["Tehsil", "Treatment plants", "Capacity (MLD)"]] +
                            [[r.tehsil, r.plants, f"{r.capacity_mld:.1f}"] for r in w.wtp.itertuples()],
                            "Water treatment plants by tehsil, 2023"),
    ]
    build(RAW / "06_water_supply_sewerage.pdf", "Water Supply and Sewerage Status Report",
          "Public Health Engineering Department", items)

    em = w.elec_monthly
    items = [
        P(f"Total electricity consumption in the district reached {da.elec_mu.iloc[-1]:,.1f} MU in 2023. Demand peaks in May and June "
          "and shows a secondary winter peak."),
        C(f"Table 7.1: Electricity connections and consumption by block, {fy(2022)}"),
        table([["Block", "Electricity connections (no.)", "Electricity consumption (MU)"]] +
              [[r.block, ind(r.elec_conn2022), f"{r.elec_mu2022:.2f}"] for r in b.itertuples()]),
        PageBreak(),
        C("Table 7.2: Monthly electricity consumption and mean temperature, 2015-2023"),
        table([["Month", "Electricity consumption (MU)", "Mean temperature (°C)"]] +
              [[m.month.strftime("%b-%Y"), f"{m.consumption_mu:.1f}", f"{m.temp_c:.1f}"] for m in em.itertuples()]),
    ]
    build(RAW / "07_electricity_energy.pdf", "Electricity Distribution Statistics", "District Electricity Distribution Company", items)

    hp = w.housing_panel.pivot(index="block", columns="year", values="approvals").loc[b.block]
    items = [
        P(f"A total of {ind(w.housing_panel[w.housing_panel.year == 2023].approvals.sum())} residential dwelling units were approved in 2023."),
        C("Table 8.1: Residential building approvals (dwelling units) by block, 2015-2023"),
        table([["Block"] + [str(y) for y in hp.columns]] + [[blk] + [ind(v) for v in hp.loc[blk]] for blk in hp.index], font=7),
    ]
    build(RAW / "08_real_estate_development.pdf", "Real Estate Development and Building Approvals",
          "Town and Country Planning Office", items)

    lal = w.notes["contradiction_pop_block"]
    rows = []
    for r in b.itertuples():
        p11 = r.pop2011
        if r.block == lal:
            s = str(p11)
            p11 = int(s[:-3] + s[-2] + s[-3] + s[-1]) if s[-2] != s[-3] else p11 + 900
        rows.append([r.block, ind(p11), ind(r.main_workers2011), ind(r.marginal_workers2011)])
    items = [
        C("Table 9.1: Workers by block, Census 2011"),
        table([["Block", "Population 2011", "Main workers (persons)", "Marginal workers (persons)"]] + rows),
        C("Table 9.2: Unemployment rate by block, 2022"),
        table([["Block", "Unemployment rate (%)"]] + [[r.block, f"{r.unemp2022:.1f}"] for r in b.itertuples()]),
        PageBreak(),
        C("Table 9.3: Gross District Domestic Product at constant prices (Rs crore)"),
        table([["Year", "GDDP (Rs crore)"]] + [[fy(int(r.year)), f"{r.gddp_cr:,.1f}"] for r in da.itertuples()]),
    ]
    build(RAW / "09_employment_economy.pdf", "Employment and District Economy", "District Statistics Office", items)

    st = w.stations.copy()
    items = [
        P("Annual mean PM2.5 exceeds the national standard of 40 µg/m³ at most monitoring stations near the district headquarters."),
        C("Table 10.1: Ambient air quality monitoring stations, annual mean 2022"),
        table([["Station", "Latitude", "Longitude", "PM2.5 (µg/m³)", "NO2 (µg/m³)"]] +
              [[s.station, f"{s.lat:.4f}", f"{s.lon:.4f}", ("NA" if i == 9 else f"{s.pm25:.1f}"), f"{s.no2:.1f}"]
               for i, s in enumerate(st.itertuples())]),
        C("Table 10.2: Green cover by block, 2022"),
        table([["Block", "Green cover (% of area)"]] + [[r.block, f"{r.green_cover2022:.1f}"] for r in b.itertuples()]),
        PageBreak(),
        C("Table 10.3: Monthly average Air Quality Index, 2019-2023"),
        table([["Month", "Air Quality Index"]] + [[m.month.strftime("%b-%Y"), str(m.aqi)] for m in w.aqi_monthly.itertuples()]),
    ]
    build(RAW / "10_environmental_indicators.pdf", "State of Environment Report", "District Pollution Control Office", items)

    items = [
        P(f"The Urban Renewal Mission was sanctioned in 2017 for {int(b.urm_treated.sum())} blocks with a combined outlay of "
          f"Rs {b.urm_outlay_cr.sum():,.1f} crore."),
        C("Table 11.1: Built-up area by block, 2015 and 2023"),
        table([["Block", "Built-up area 2015 (%)", "Built-up area 2023 (%)"]] +
              [[r.block, f"{r.builtup2015:.1f}", f"{r.builtup2023:.1f}"] for r in b.itertuples()]),
        PageBreak(),
        C("Table 11.2: Urban Renewal Mission coverage by block, 2017"),
        table([["Block", "Covered under mission", "Mission outlay (Rs crore)"]] +
              [[r.block, "Yes" if r.urm_treated else "No", f"{r.urm_outlay_cr:.1f}" if r.urm_treated else "-"] for r in b.itertuples()]),
    ]
    build(RAW / "11_urban_development.pdf", "Urban Development Status Report", "Urban Administration Department", items)

    cx = w.capex
    items = [
        C("Table 12.1: Capital expenditure on infrastructure by sector (Rs crore), 2010-2023"),
        table([["Year"] + list(cx.columns[1:])] + [[fy(int(r[0]))] + [f"{v:.1f}" for v in r[1:]] for r in cx.itertuples(index=False)], font=6.5),
        C(f"Table 12.2: Block-level capital expenditure, {fy(2022)} (Rs lakh)"),
        table([["Block", "Capital expenditure (Rs lakh)"]] + [[r.block, f"{r.capex2022_lakh:,.1f}"] for r in b.itertuples()]),
    ]
    build(RAW / "12_infrastructure_expenditure.pdf", "Infrastructure Expenditure Statement", "District Planning Office", items)

    sih = w.notes["contradiction_beds_block"]
    sih_beds = int(b.loc[b.block == sih, "beds2022"].iloc[0])
    items = [
        P(f"The District Statistical Abstract consolidates indicators from line departments. Total population in Census 2011 was "
          f"{lakh(P11)} lakh. Sihora block had {ind(int(sih_beds * 1.35))} hospital beds in 2022."),
        C("Table 13.1: Estimated mid-year population of the district, 2000-2023"),
        table([["Year", "Estimated population (persons)"]] + [[str(r.year), ind(r.population)] for r in da.itertuples()]),
        PageBreak(),
        C("Table 13.2: Key district indicators"),
        table([["Indicator", "Value", "Unit", "Year"],
               ["Geographical area", f"{b.area_sqkm.sum():.1f}", "sq km", "2021"],
               ["Population", ind(P21), "persons", "2021"],
               ["Hospital beds", ind(int(b.beds2022.sum() * 1.04)), "no.", "2022"],
               ["Hospitals", str(int(b.hospitals2022.sum())), "no.", "2022"],
               ["Schools", ind(b.schools2022.sum()), "no.", "2022"],
               ["Road length", f"{b.road_km2022.sum():.1f}", "km", "2022"],
               ["Literacy rate", f"{np.average(b.literacy2011, weights=b.pop2011):.1f}", "%", "2011"],
               ["Registered motor vehicles", ind(da.vehicles.iloc[-1]), "no.", "2023"]]),
    ]
    build(RAW / "13_district_statistical_abstract.pdf", "District Statistical Abstract 2023", "District Statistics Office", items)

    sf = w.safety
    items = [
        P("This report introduces public safety and social infrastructure indicators not covered in earlier releases."),
        C("Table 14.1: Public safety and social infrastructure by block, 2019 and 2023 (no.)"),
        table([["Block", "Police stations 2019", "Police stations 2023", "Fire stations 2019",
                "Fire stations 2023", "Anganwadi centres 2019", "Anganwadi centres 2023"]] +
              [[r.block, str(r.police2019), str(r.police2023), str(r.fire2019), str(r.fire2023), str(r.anganwadi2019), str(r.anganwadi2023)]
               for r in sf.itertuples()], col_widths=[26 * mm] + [23 * mm] * 4 + [31 * mm] * 2, font=6),
    ]
    build(NEW / "14_public_safety_social_infrastructure.pdf", "Public Safety and Social Infrastructure Report 2023",
          "District Home and Women & Child Development Departments", items)

    print("Corpus written:")
    for p in sorted(list(RAW.glob("*.pdf")) + list(NEW.glob("*.pdf"))):
        print(f"  {p.relative_to(ROOT)}  ({os.path.getsize(p) // 1024} KB)")


if __name__ == "__main__":
    main()
