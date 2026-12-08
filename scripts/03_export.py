"""Step 3: write the shareable Excel workbook."""
from datetime import date

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

OUT = "output/Ontario Restaurant Groups 5-10 Locations.xlsx"
FONT = "Arial"
HEAD_FILL = PatternFill("solid", fgColor="1F3864")

a_web = pd.read_parquet("data/a_web.parquet")
b_web = pd.read_parquet("data/b_web.parquet")
a_name = pd.read_parquet("data/a_name.parquet")
b_name = pd.read_parquet("data/b_name.parquet")
locs = pd.read_parquet("data/group_locations.parquet")

COLS = {
    "group_name": "Group name",
    "band": "Band",
    "website": "Website",
    "locations_ontario": "Locations in Ontario",
    "locations_canada": "Locations in Canada",
    "provinces": "Provinces",
    "main_cities": "Main cities",
    "category": "Category",
    "sample_phone": "Sample phone",
    "known_brand": "Known national brand",
    "ordering_or_pos_signals": "Ordering / POS platforms seen",
    "flag": "Check",
    "avg_confidence": "Data confidence (0-1)",
    "google_maps_check": "Google Maps check",
}
LOC_COLS = {
    "group_name": "Group name", "name": "Location name", "street": "Street", "city": "City",
    "province": "Province", "postcode": "Postal code", "phone": "Phone", "domain": "Website",
    "category": "Category", "confidence": "Data confidence (0-1)",
}


def write_table(ws, df, cols, widths=None, link_col=None):
    df = df[list(cols)].rename(columns=cols)
    for j, h in enumerate(df.columns, 1):
        c = ws.cell(row=1, column=j, value=h)
        c.font = Font(name=FONT, bold=True, color="FFFFFF")
        c.fill = HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, row in enumerate(df.itertuples(index=False), 2):
        for j, v in enumerate(row, 1):
            if isinstance(v, float) and pd.isna(v):
                v = None
            c = ws.cell(row=i, column=j, value=v)
            c.font = Font(name=FONT)
            if link_col and df.columns[j - 1] == link_col and v:
                c.value = "Open map"
                c.hyperlink = v
                c.font = Font(name=FONT, color="0563C1", underline="single")
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 32
    for j, h in enumerate(df.columns, 1):
        w = (widths or {}).get(h)
        if w is None:
            sample = [len(str(h))] + [len(str(x)) for x in df.iloc[:200, j - 1].tolist()]
            w = min(max(sample) + 2, 45)
        ws.column_dimensions[get_column_letter(j)].width = w


def core(t):
    return int((t["band"] == "5-10").sum())


wb = Workbook()
ws = wb.active
ws.title = "Read me"
lines = [
    ("Ontario restaurant groups with 5 to 10 locations", True),
    (f"Built {date.today():%B %d, %Y} from Overture Maps open places data (release 2026-11-18).", False),
    ("", False),
    ("Tabs", True),
    (f"A - 5-10 in Ontario: {core(a_web)} groups with 5 to 10 locations inside Ontario, plus {len(a_web) - core(a_web)} near misses (4, or 11-12).", False),
    (f"B - 5-10 in Canada: {core(b_web)} groups with 5 to 10 locations across Canada and at least one in Ontario, plus {len(b_web) - core(b_web)} near misses.", False),
    ("Near misses are included on purpose: spot checks showed open-data counts can be off by 2 to 4 locations either way.", False),
    ("Locations: every location behind the groups in A and B, with address and phone.", False),
    (f"Verify - name only: {len(pd.concat([a_name, b_name]).drop_duplicates('gid'))} groups matched on name or phone only, no website. Lower confidence.", False),
    ("", False),
    ("How groups were built", True),
    ("1. Took every food and drink place in Canada from Overture Maps (about 156,000), dropping closed places and low-confidence records.", False),
    ("2. Treated locations that share a website domain or phone number as one operator. Delivery apps, social media, booking sites and site builders were excluded so they could not merge unrelated restaurants.", False),
    ("3. Added locations with no website when their name exactly matches a group's name.", False),
    ("4. Merged duplicate records for the same spot (within about 120 m).", False),
    ("", False),
    ("Read this before using it", True),
    ("Location counts are approximate. Open data misses some new locations and still lists some closed ones. In spot checks, Pickle Barrel showed 10 (about 6 today), Il Fornello 10 (about 7) and Mad Radish 8 (about 11). Treat the count as a starting point and check before reps call.", False),
    ("Some groups belong to larger companies (Pickle Barrel is owned by Recipe Unlimited). The list finds the brand, not always the parent.", False),
    ("'Known national brand' marks brands tagged in Wikidata. Groups like Applebee's or Red Lobster sit in the list because they have 5 to 10 Ontario stores; filter them out if you want independents only.", False),
    ("'Check' marks a website shared by differently named restaurants. Often a multi-brand restaurant group (a good lead), sometimes a shared site. Worth a look.", False),
    ("'Ordering / POS platforms seen' lists platforms found in the group's listed links (for example Toast, Square, Clover, Uber Eats). It only shows what was listed, so blank does not mean none.", False),
    ("All data is public. Overture Maps data: overturemaps.org.", False),
]
for i, (t, bold) in enumerate(lines, 1):
    c = ws.cell(row=i, column=1, value=t)
    c.font = Font(name=FONT, bold=bold, size=14 if i == 1 else 11)
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 120

w = {"Group name": 34, "Website": 28, "Main cities": 40, "Google Maps check": 14, "Check": 26,
     "Ordering / POS platforms seen": 22}
write_table(wb.create_sheet("A - 5-10 in Ontario"), a_web, COLS, w, "Google Maps check")
write_table(wb.create_sheet("B - 5-10 in Canada"), b_web, COLS, w, "Google Maps check")
write_table(wb.create_sheet("Locations"), locs, LOC_COLS, {"Group name": 34, "Location name": 34, "Street": 34})
verify = pd.concat([a_name, b_name]).drop_duplicates("gid")
write_table(wb.create_sheet("Verify - name only"), verify, COLS, w, "Google Maps check")

wb.save(OUT)
print("wrote", OUT, "| A:", len(a_web), "B:", len(b_web), "locations:", len(locs), "verify:", len(verify))
