"""Synthetic Excel and CSV sample inputs for the spreadsheet extractor (SYNTHETIC data, same Navgarh world).

    python -m corpus_generator.make_tabular_samples      -> data/samples/

15_financial_inclusion_services.xlsx exercises the spreadsheet layouts the extractor handles:
  sheet "Banking"       title row, blank row, standard block table, district total row, numeric footnote
  sheet "Branch trend"  merged two-row header (group "Bank branches (no.)" over 2018 / 2020 / 2022)
  sheet "Sheet3"        default sheet name, no title row: caption falls back to the file name
16_public_amenities.csv is a plain CSV whose period and unit live in the column headers.
"""
from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.styles import Alignment, Font

from corpus_generator.world import SEED, build_world

OUT = Path(__file__).resolve().parents[1] / "data" / "samples"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    w = build_world()
    b = w.blocks
    rng = np.random.default_rng(SEED + 15)
    u, pop = b.urban_share.values, b.pop2021.values
    branches22 = rng.poisson(pop / 26000 * (0.5 + 0.9 * u)) + 1
    branches20 = np.maximum(1, branches22 - rng.binomial(branches22, 0.10))
    branches18 = np.maximum(1, branches20 - rng.binomial(branches20, 0.12))
    atms = np.where(u < 0.12, 0, rng.poisson(branches22 * (0.5 + 1.0 * u)))
    post = rng.poisson(pop / 30000 * (1.25 - 0.45 * u)) + 1
    csc = rng.poisson(pop / 20000 * (1.3 - 0.6 * u))
    toilets = rng.poisson(pop / 9000 * (0.4 + 1.2 * u))
    parks = rng.poisson(pop / 30000 * (0.2 + 1.5 * u))

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Banking"
    ws.append(["Table 15.1: Bank branches, ATMs and post offices by block, 2022"])
    ws["A1"].font = Font(bold=True)
    ws.append([])
    ws.append(["Block", "Tehsil", "Bank branches (no.)", "ATMs (no.)", "Post offices (no.)"])
    for i, r in b.iterrows():
        ws.append([r.block, r.tehsil, int(branches22[i]), int(atms[i]), int(post[i])])
    ws.append(["District total", "", int(branches22.sum()), int(atms.sum()), int(post.sum())])
    ws.append([])
    n_zero = int((atms == 0).sum())
    ws.append([f"Note: {n_zero} of the {len(b)} blocks had no ATM in 2022 and were served by "
               f"{int(n_zero * 3)} banking correspondents."])

    ws2 = wb.create_sheet("Branch trend")
    ws2.append(["Table 15.2: Bank branches by block, 2018-2022"])
    ws2.append([])
    ws2.append(["Block", "Bank branches (no.)", None, None])
    ws2.append([None, 2018, 2020, 2022])
    ws2.merge_cells("A3:A4")
    ws2.merge_cells("B3:D3")
    ws2["B3"].alignment = Alignment(horizontal="center")
    for i, r in b.iterrows():
        ws2.append([r.block, int(branches18[i]), int(branches20[i]), int(branches22[i])])

    ws3 = wb.create_sheet("Sheet3")
    ws3.append(["Block", "Common service centres 2022 (no.)"])
    for i, r in b.iterrows():
        ws3.append([r.block, int(csc[i])])
    wb.save(OUT / "15_financial_inclusion_services.xlsx")

    with (OUT / "16_public_amenities.csv").open("w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["Block", "Public toilets 2022 (no.)", "Parks and playgrounds 2022 (no.)"])
        for i, r in b.iterrows():
            wr.writerow([r.block, int(toilets[i]), int(parks[i])])
    print(f"wrote {OUT / '15_financial_inclusion_services.xlsx'} and {OUT / '16_public_amenities.csv'}")


if __name__ == "__main__":
    main()
