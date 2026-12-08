"""Step 2: work out which locations belong to the same operator, then build both lists.

Matching logic (union-find):
  1. Locations sharing a real website domain are one operator.
  2. Locations sharing a phone number are one operator (catches duplicates and central lines).
  3. A location with no usable website joins an existing domain group when its
     normalized name matches that group's name exactly.
  4. Remaining locations that only share a normalized name form "name-only" groups.
     These are lower confidence (two unrelated "Golden Dragon"s would merge), so they
     go in a separate tab to verify.

Duplicate POIs (Overture merges several sources) are collapsed when two locations in a
group sit within ~120 m of each other.

Version A: 5-10 locations in Ontario.
Version B: 5-10 locations across Canada, with at least one in Ontario.
"""
import math
import re
import unicodedata
from collections import Counter, defaultdict
from urllib.parse import quote_plus

import duckdb
import pandas as pd

MIN_CONFIDENCE = 0.5
MIN_LOC, MAX_LOC = 5, 10
# Open-data counts are typically off by a few locations (spot checks: closed stores still
# listed, new ones missing), so keep near misses too and label them.
NEAR_MIN, NEAR_MAX = 4, 12
DEDUPE_METERS = 120

# Website domains that are platforms, not a restaurant's own site. Grouping on these
# would merge unrelated restaurants.
PLATFORM_DOMAINS = {
    "facebook.com", "fb.com", "fb.me", "instagram.com", "twitter.com", "x.com", "tiktok.com",
    "youtube.com", "youtu.be", "linktr.ee", "linkin.bio", "beacons.ai", "myspace.com",
    "google.com", "goo.gl", "business.site", "g.page", "blogspot.com", "wordpress.com",
    "wixsite.com", "weebly.com", "godaddysites.com", "squarespace.com", "square.site",
    "squareup.com", "toasttab.com", "clover.com", "lightspeedhq.com", "lightspeedapp.com",
    "doordash.com", "ubereats.com", "skipthedishes.com", "grubhub.com", "ritual.co",
    "fantuan.ca", "menufy.com", "chownow.com", "foodbooking.com", "gloriafood.com",
    "order.online", "orderonline.ca", "opentable.com", "opentable.ca", "resy.com",
    "yelp.com", "yelp.ca", "tripadvisor.com", "tripadvisor.ca", "zomato.com",
    "restaurantji.com", "allmenus.com", "menupages.com", "hungerhub.com", "bbot.menu",
    "mobi2go.com", "tabsquare.ai", "owner.com", "popmenu.com", "spoton.com",
    "heartland.us", "eatstreet.com", "slicelife.com", "menulog.com", "canada411.ca",
    "yellowpages.ca", "pages.ca", "wix.com", "carrd.co", "mailchi.mp", "linkedin.com",
    "pinterest.com", "snapchat.com", "whatsapp.com", "wa.me", "bit.ly", "tinyurl.com",
    "ueat.io", "flipdish.com", "orders.co", "menu.app", "hungrypanda.co", "tock.com",
    "exploretock.com", "sevenrooms.com", "eventbrite.com", "eventbrite.ca", "amazonaws.com",
    "cloudfront.net", "github.io", "netlify.app", "vercel.app", "shopify.com", "myshopify.com",
    # found by checking domains shared by many unrelated names (see data/dropped_domains.csv)
    "blogspot.ca", "blogto.com", "canva.com", "canva.site", "ciblelocale.ca", "citysearch.com",
    "com.tw", "company.site", "dine.to", "dinehere.ca", "edan.io", "ezonlinefoodorders.com",
    "food-24h.com", "foodpages.ca", "forms.gle", "g.co", "gastro-america.com", "getreef.com",
    "globalpaymentsinc.ca", "goldbook.ca", "google.ca", "gosnappy.io", "is.gd", "jimdo.com",
    "just-eat.ca", "lepointdevente.com", "libroreserve.com", "localintheknow.com", "mainmenus.com",
    "mb.ca", "mealsy.ca", "meemup.com", "menu.ca", "menumanitoba.com", "moduurn.com", "mrsdigi.com",
    "msha.ke", "mylightspeed.app", "mysask411.com", "order-online.ai", "order.store",
    "orderorbook.com", "pagesjaunes.ca", "pikapoint.io", "placestars.com", "placeweb.site",
    "poi.place", "qmenu.us", "qrco.de", "quebecplus.ca", "resos.com", "restaurantica.com",
    "restaurantsnapshot.com", "restaurantszibo.com", "restaurantwebexpert.com", "restaurantwebx.com",
    "restomenu.ca", "restomenu.com", "restomontreal.ca", "restozone.ca", "share.google",
    "shopinedmonton.com", "shopinwinnipeg.com", "sirved.com", "tableagent.com", "tbdine.com",
    "tikme.co", "tmredirect.com", "toronto.com", "tumblr.com", "urbanspoon.com", "webs.com",
    "wikipedia.org", "worldweb.com", "yolasite.com", "yp.ca", "zomi.menu", "brygid.online",
    "apple.com",
    # venues and hotels: many unrelated outlets share the venue's site, not one operator
    "torontopearson.com", "yvr.ca", "admtl.com", "wem.ca", "ubc.ca", "woodbine.com",
    "aircanada.com", "casinorama.com", "fallsviewcasinoresort.com", "greatcanadian.com",
    "whistlerblackcomb.com", "bluemountain.ca", "banffjaspercollection.com", "hilton.com",
    "marriott.com", "hyatt.com", "ihg.com", "fairmont.com", "fourseasons.com", "deltahotels.com",
    "coasthotels.com", "germainhotels.com", "vintage-hotels.com", "roddvacations.com",
    "grandfallswindsor.com", "otgexp.com", "ttc.ca", "nordstrom.com", "legion.ca",
    # more shared sites found on review of the first output
    "torontolife.com", "kwhomeseller.com", "saultseller.com", "webstarts.com", "olo.com",
    "lightspeedordering.com", "campsite.bio", "menudb.ca", "wnd-biz.com", "insidegta.com",
    "bycalibre.ca", "grubcanada.com", "phenu.com", "belleriverbia.com",
    "givex.com", "shopinottawa.com", "ruralroutes.com", "ontariotowns.on.ca", "jotform.com",
    "shopniagara.ca", "uwaterloo.ca", "inwindsor.ca", "cookin.com", "letseat.at", "flickr.com",
    "lnk.bio", "menupix.com", "homestead.com", "toronto.ca", "ruralbuzz.com", "menuspot.ca",
    "shoporillia.com", "hmshost.com", "securebrygid.com", "localline.ca", "myorganogold.com",
    "cadillacfairview.com", "vpweb.ca", "gc.ca", "restaurantlogin.com", "square.link",
    "clubzone.com", "tripod.com", "parkopedia.ca", "etsy.com", "food-pi.com",
    "medicinehatmenus.com", "bio.site", "skytab.com", "tableup.com", "talech.com",
    "mapforfood.com", "simplesite.com", "yyc.com", "vimeo.com", "ueniweb.com",
    "cloudwaitress.com", "bookmark.com", "cafconnection.ca", "canadianchoiceaward.ca",
    "foodinc.ca", "app8menu.com", "mystrikingly.com", "iorders.online", "canva.link",
    "icaneat.ca", "xdineapp.com", "auroratech.top", "montecarloinns.com", "molsoncoors.com",
}
PLATFORM_PATTERN = re.compile(r"^food\d+\.com$|^blogspot\.[a-z.]+$")
# Platforms worth surfacing to a payments sales team as a signal.
SIGNAL_PLATFORMS = {
    "clover.com": "Clover", "toasttab.com": "Toast", "squareup.com": "Square",
    "square.site": "Square", "lightspeedhq.com": "Lightspeed", "lightspeedapp.com": "Lightspeed",
    "spoton.com": "SpotOn", "ueat.io": "UEAT", "doordash.com": "DoorDash",
    "ubereats.com": "Uber Eats", "skipthedishes.com": "SkipTheDishes", "ritual.co": "Ritual",
    "opentable.com": "OpenTable", "opentable.ca": "OpenTable", "resy.com": "Resy",
    "owner.com": "Owner", "popmenu.com": "Popmenu", "mylightspeed.app": "Lightspeed",
    "globalpaymentsinc.ca": "Global Payments", "moduurn.com": "Moduurn",
    "lightspeedordering.com": "Lightspeed", "olo.com": "Olo", "givex.com": "Givex",
    "square.link": "Square", "skytab.com": "SkyTab (Shift4)", "talech.com": "Talech",
}
TWO_PART_TLDS = {"co.uk", "com.au", "co.nz", "on.ca", "qc.ca", "bc.ca", "ab.ca", "com.mx"}


def domain_of(url):
    if not url:
        return None
    u = url.strip().lower()
    u = re.sub(r"^[a-z]+://", "", u)
    host = re.split(r"[/?#:]", u, maxsplit=1)[0].strip(".")
    if host.startswith("www."):
        host = host[4:]
    parts = [p for p in host.split(".") if p]
    if len(parts) < 2:
        return None
    if ".".join(parts[-2:]) in TWO_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def as_list(x):
    if x is None or (not hasattr(x, "__len__") and pd.isna(x)):
        return []
    try:
        return [v for v in list(x) if isinstance(v, str)]
    except TypeError:
        return []


def missing(v):
    return v is None or (not isinstance(v, str) and pd.isna(v))


def norm_name(name):
    if missing(name) or not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    s = re.split(r"\s[-|:@]\s|\s\(|,", s)[0]          # drop " - Yonge St", " (Downtown)"
    s = s.replace("&", " and ").replace("'", "")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"^the\s+", "", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_phone(p):
    if not p:
        return None
    d = re.sub(r"\D", "", p)
    if len(d) == 11 and d.startswith("1"):
        d = d[1:]
    return d if len(d) == 10 else None


class UF:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def meters(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    x = (lon2 - lon1) * math.cos((lat1 + lat2) / 2)
    return 6371000 * math.hypot(x, lat2 - lat1)


# ---------------------------------------------------------------- load
df = duckdb.connect().execute(
    "SELECT * FROM 'data/ca_food_drink.parquet' WHERE confidence >= ? "
    "AND coalesce(operating_status, 'open') NOT IN ('permanently_closed', 'closed')",
    [MIN_CONFIDENCE],
).df()
df = df.reset_index(drop=True)
print("places after confidence/closed filter:", len(df))

df["nname"] = df["name"].map(norm_name)
own_domains, signals = [], []
for sites in df["websites"]:
    doms = [domain_of(s) for s in as_list(sites)]
    own = [d for d in doms if d and d not in PLATFORM_DOMAINS and not PLATFORM_PATTERN.match(d)]
    own_domains.append(own[0] if own else None)
    signals.append(sorted({SIGNAL_PLATFORMS[d] for d in doms if d in SIGNAL_PLATFORMS}))
df["domain"] = own_domains
df["platforms"] = signals
df["phone"] = [norm_phone(as_list(p)[0]) if as_list(p) else None for p in df["phones"]]

# Domains used by many unrelated names are hosting/aggregator sites we did not list.
# A real chain whose locations carry suffixes ("Burrito Boyz Queen St") also has many
# distinct names, so only drop a domain when its names do not share a common first word.
wd = df.dropna(subset=["domain"])
dom_names = wd.groupby("domain")["nname"].nunique()
first_word = wd["nname"].str.split().str[0]
top_share = first_word.groupby(wd["domain"]).agg(lambda s: s.value_counts(normalize=True).iloc[0] if len(s.dropna()) else 0)
noisy = set(dom_names[(dom_names > 6) & (top_share.reindex(dom_names.index) < 0.6)].index)
# Not dropped: many of these are real multi-brand restaurant groups (good leads). Platforms
# among them were added to PLATFORM_DOMAINS by hand; the rest are flagged in the output.
print("domains with many unrelated names (kept, flagged):", len(noisy))
pd.Series(sorted(noisy)).to_csv("data/mixed_name_domains.csv", index=False)

# ---------------------------------------------------------------- link
uf = UF(len(df))
for key in ["domain", "phone"]:
    first = {}
    for i, v in df[key].items():
        if missing(v):
            continue
        if v in first:
            uf.union(first[v], i)
        else:
            first[v] = i
# Phones shared by too many distinct names are call centres / ordering lines: undo by
# rebuilding without them if they glue unrelated names together.
ph_names = df.dropna(subset=["phone"]).groupby("phone")["nname"].nunique()
bad_phones = set(ph_names[ph_names > 3].index)
if bad_phones:
    uf = UF(len(df))
    for key in ["domain", "phone"]:
        first = {}
        for i, v in df[key].items():
            if missing(v) or (key == "phone" and v in bad_phones):
                continue
            if v in first:
                uf.union(first[v], i)
            else:
                first[v] = i

# Attach no-website locations to a domain group with the same normalized name.
name_to_root = {}
for i in df.index[df["domain"].notna()]:
    if df.at[i, "nname"]:
        name_to_root.setdefault(df.at[i, "nname"], uf.find(i))
for i in df.index[df["domain"].isna()]:
    r = name_to_root.get(df.at[i, "nname"])
    if r is not None:
        uf.union(r, i)

df["gid"] = [uf.find(i) for i in df.index]
has_dom = df.groupby("gid")["domain"].transform("count") > 0

# Name-only groups: no domain anywhere in the component, link by exact normalized name.
nd = df[~has_dom & (df["nname"].str.len() > 0)]
for nn, idx in nd.groupby("nname").groups.items():
    idx = list(idx)
    for j in idx[1:]:
        uf.union(idx[0], j)
df["gid"] = [uf.find(i) for i in df.index]
df["basis"] = (df.groupby("gid")["domain"].transform("count") > 0).map({True: "website", False: "name/phone only"})

# Only groups that could qualify: at least MIN_LOC raw rows and at least one in Ontario.
# (Deduping can only shrink a group, so smaller ones can never reach MIN_LOC.)
size = df.groupby("gid")["id"].transform("size")
has_on = (df["province"] == "ON").groupby(df["gid"]).transform("any")
# Groups with 4x the cap in raw rows are big chains even after removing duplicates.
df = df[(size >= NEAR_MIN) & (size <= NEAR_MAX * 4) & has_on]
print("rows in candidate groups:", len(df), "groups:", df["gid"].nunique())

# ---------------------------------------------------------------- dedupe co-located POIs
keep = []
for gid, g in df.groupby("gid"):
    pts = []
    for i, r in g.sort_values("confidence", ascending=False).iterrows():
        p = (r["lat"], r["lon"])
        if any(meters(p, q) < DEDUPE_METERS for q in pts):
            continue
        pts.append(p)
        keep.append(i)
loc = df.loc[keep].copy()
print("unique locations:", len(loc))

# ---------------------------------------------------------------- summarize groups
def summarize(g):
    names = Counter(g["name"].dropna())
    cities = Counter(g["city"].dropna().str.title())
    cats = Counter(g["category"].dropna())
    plats = sorted({p for ps in g["platforms"] for p in ps})
    gname = names.most_common(1)[0][0] if names else ""
    fw = g["nname"].str.split().str[0].dropna()
    coherence = fw.value_counts(normalize=True).iloc[0] if len(fw) else 1.0
    top_city = cities.most_common(1)[0][0] if cities else ""
    return pd.Series({
        "group_name": gname,
        "website": g["domain"].dropna().mode().iloc[0] if g["domain"].notna().any() else "",
        "locations_ontario": int((g["province"] == "ON").sum()),
        "locations_canada": len(g),
        "provinces": ", ".join(sorted(g["province"].dropna().unique())),
        "main_cities": ", ".join(c for c, _ in cities.most_common(4)),
        "category": cats.most_common(1)[0][0].replace("_", " ") if cats else "",
        "sample_phone": g["phone"].dropna().iloc[0] if g["phone"].notna().any() else "",
        "known_brand": "yes" if g["brand_wikidata"].notna().any() else "",
        "ordering_or_pos_signals": ", ".join(plats),
        "match_basis": g["basis"].iloc[0],
        "avg_confidence": round(g["confidence"].mean(), 2),
        "name_variants": len(names),
        "flag": "multi-brand group or shared site: verify" if coherence < 0.6 else "",
        "google_maps_check": "https://www.google.com/maps/search/?api=1&query="
                             + quote_plus(f"{gname} {top_city} Ontario"),
    })


groups = loc.groupby("gid").apply(summarize, include_groups=False)
groups = groups[groups["locations_ontario"] >= 1]

def band(n):
    return "5-10" if MIN_LOC <= n <= MAX_LOC else "near miss"


a = groups[groups["locations_ontario"].between(NEAR_MIN, NEAR_MAX)].copy()
a.insert(1, "band", a["locations_ontario"].map(band))
b = groups[groups["locations_canada"].between(NEAR_MIN, NEAR_MAX)].copy()
b.insert(1, "band", b["locations_canada"].map(band))


def split(t):
    t = t.assign(_core=t["band"] == "5-10").sort_values(
        ["_core", "locations_ontario", "group_name"], ascending=[False, False, True]).drop(columns="_core")
    return t[t["match_basis"] == "website"], t[t["match_basis"] != "website"]


a_web, a_name = split(a)
b_web, b_name = split(b)
for label, w, n in [("A (Ontario count)", a_web, a_name), ("B (Canada count)", b_web, b_name)]:
    core = (w["band"] == "5-10").sum()
    print(f"Version {label}: {core} in 5-10 + {len(w) - core} near misses (website); {len(n)} name-only")

in_any = set(a.index) | set(b.index)
locs_out = loc[loc["gid"].isin(in_any)].merge(
    groups[["group_name"]], left_on="gid", right_index=True
)[["group_name", "name", "street", "city", "province", "postcode", "phone", "domain",
   "category", "confidence", "lat", "lon", "gid"]]
locs_out = locs_out.sort_values(["group_name", "province", "city"])

for name, t in {"a_web": a_web, "a_name": a_name, "b_web": b_web, "b_name": b_name}.items():
    t.reset_index().to_parquet(f"data/{name}.parquet")
locs_out.to_parquet("data/group_locations.parquet")
print("done")
