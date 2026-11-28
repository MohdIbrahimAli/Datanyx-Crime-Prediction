"""Build data/reference/gazetteer.csv: Telangana place names -> coordinates, parent district, police unit.

Coordinates come from OpenStreetMap Nominatim (max 1 request/second, every response cached in
data/reference/geocode_cache.json, so reruns are offline). A result is accepted only if it is inside
the Telangana bounding box AND inside the union of the district polygons in
data/official/raw_github/telangana_districts.geojson (and, for Hyderabad suburbs, within 45 km of the
city centre). Otherwise the row falls back to the centroid of its parent district
(coord_source=district_centroid) and the reason is written to `notes`.

parent_district_pre2016 is assigned by point-in-polygon (factual). The police unit is only marked
"known" for a whole-district police force or a point clearly inside the old Hyderabad district; the
Cyberabad / Rachakonda split is a west vs east heuristic and is marked "inferred". Anything else is
left empty with "unknown". Commissionerate boundaries are not in our data.

Run: .venv\\Scripts\\python scripts/build_gazetteer.py
"""
from __future__ import annotations

import csv
import json
import logging
import math
import sys
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from shapely.geometry import Point, shape  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from backend.constants import PARENT_DISTRICTS  # noqa: E402
from backend.ingestion.common import TELANGANA_PLACES  # noqa: E402

log = logging.getLogger("build_gazetteer")

GEOJSON = ROOT / "data/official/raw_github/telangana_districts.geojson"
CACHE_PATH = ROOT / "data/reference/geocode_cache.json"
OUT_PATH = ROOT / "data/reference/gazetteer.csv"
NOMINATIM = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "Datanyx-research-geocoder/0.1"
MIN_INTERVAL = 1.1  # seconds between live requests (policy: max 1/s)
BBOX = (15.8, 19.95, 77.2, 81.35)  # lat_min, lat_max, lon_min, lon_max
HYD_CENTRE = (17.385, 78.4867)
HYD_MAX_KM = 45.0
PLACE_CATEGORIES = {"place", "boundary"}  # Nominatim categories that are settlements / areas
LANDMARK_CATEGORIES = {"tourism", "historic", "railway"}  # named landmarks accepted only if no place result passes

COLUMNS = ["place", "aliases", "lat", "lon", "coord_source", "place_type", "district_current",
           "parent_district_pre2016", "police_unit_ncrb", "police_unit_source", "notes"]

# Unit names exactly as used in scripts/build_official_dataset.py (PARENT_DISTRICT keys).
HYD = "Hyderabad Commissionerate"
CYB = "Cyberabad Commissionerate"
RACH = "Rachakonda Commissionerate"

# --- place table -------------------------------------------------------------------------------
# (canonical, aliases, place_type, fallback parent (used only if no accepted Nominatim point),
#  district_current, police_unit, police_unit_source)
# district_current / police_unit here are author knowledge for non-locality rows; "" = unknown.
_D = "district"
_T = "town"
NON_LOCALITY = [
    ("Hyderabad", "", _D, "Hyderabad", "Hyderabad", HYD, "known"),
    ("Cyberabad", "Cyberabad Commissionerate", "commissionerate", "Ranga Reddy", "", CYB, "known"),
    ("Rachakonda", "Rachakonda Commissionerate", "commissionerate", "Ranga Reddy", "", RACH, "known"),
    ("Ramagundam", "Ramagundam Commissionerate", _T, "Karimnagar", "Peddapalli", "Ramagundam Commissionerate", "inferred"),
    ("Secunderabad", "", _T, "Hyderabad", "Hyderabad", HYD, "known"),
    ("Adilabad", "", _D, "Adilabad", "Adilabad", "Adilabad", "known"),
    ("Bhadradri Kothagudem", "", _D, "Khammam", "Bhadradri Kothagudem", "Bhadradri Kothagudem", "known"),
    ("Kothagudem", "", _T, "Khammam", "Bhadradri Kothagudem", "Bhadradri Kothagudem", "inferred"),
    ("Jagitial", "Jagtial", _D, "Karimnagar", "Jagtial", "Jagitial", "known"),
    ("Jayashankar Bhupalpally", "Jayashankar Bhupalapally|Jayashankar Bhupalpalli", _D, "Warangal",
     "Jayashankar Bhupalpally", "Jayashankar Bhupalapally", "known"),
    ("Bhupalpally", "Bhupalapally|Bhoopalpally", _T, "Warangal", "Jayashankar Bhupalpally",
     "Jayashankar Bhupalapally", "inferred"),
    ("Jogulamba Gadwal", "", _D, "Mahabubnagar", "Jogulamba Gadwal", "Jogulamba Gadwal", "known"),
    ("Gadwal", "", _T, "Mahabubnagar", "Jogulamba Gadwal", "Jogulamba Gadwal", "inferred"),
    ("Kamareddy", "", _D, "Nizamabad", "Kamareddy", "Kamareddy", "known"),
    ("Karimnagar", "", _D, "Karimnagar", "Karimnagar", "Karimnagar Commissionerate", "inferred"),
    ("Khammam", "", _D, "Khammam", "Khammam", "Khammam Commissionerate", "inferred"),
    ("Kumuram Bheem Asifabad", "Komaram Bheem Asifabad|Kumaram Bheem Asifabad|Kumram Bheem|Komaram Bheem", _D, "Adilabad",
     "Kumuram Bheem Asifabad", "Kumuram Bheem Asifabad", "known"),
    ("Asifabad", "", _T, "Adilabad", "Kumuram Bheem Asifabad", "Kumuram Bheem Asifabad", "inferred"),
    ("Mahabubabad", "", _D, "Warangal", "Mahabubabad", "Mahabubabad", "known"),
    ("Mahabubnagar", "Mahbubnagar|Mahaboobnagar", _D, "Mahabubnagar", "Mahabubnagar", "Mahabubnagar", "known"),
    ("Mancherial", "", _D, "Adilabad", "Mancherial", "", "unknown"),
    ("Medak", "", _D, "Medak", "Medak", "Medak", "known"),
    ("Medchal", "Medchal-Malkajgiri|Medchal Malkajgiri", _D, "Ranga Reddy", "Medchal-Malkajgiri", "", "unknown"),
    ("Mulugu", "", _D, "Warangal", "Mulugu", "Mulugu", "known"),
    ("Nagarkurnool", "Nagar Kurnool", _D, "Mahabubnagar", "Nagarkurnool", "Nagarkurnool", "known"),
    ("Nalgonda", "", _D, "Nalgonda", "Nalgonda", "Nalgonda", "known"),
    ("Narayanpet", "", _D, "Mahabubnagar", "Narayanpet", "Narayanpet", "known"),
    ("Nirmal", "", _D, "Adilabad", "Nirmal", "Nirmal", "known"),
    ("Nizamabad", "", _D, "Nizamabad", "Nizamabad", "Nizamabad Commissionerate", "inferred"),
    ("Peddapalli", "", _D, "Karimnagar", "Peddapalli", "", "unknown"),
    ("Rajanna Sircilla", "Rajanna Siricilla", _D, "Karimnagar", "Rajanna Sircilla", "Rajanna Sircilla", "known"),
    ("Sircilla", "Siricilla", _T, "Karimnagar", "Rajanna Sircilla", "Rajanna Sircilla", "inferred"),
    ("Ranga Reddy", "Rangareddy|Ranga Reddy district", _D, "Ranga Reddy", "Rangareddy", "Ranga Reddy", "known"),
    ("Sangareddy", "", _D, "Medak", "Sangareddy", "Sangareddy", "known"),
    ("Siddipet", "", _D, "Medak", "Siddipet", "Siddipet Commissionerate", "inferred"),
    ("Suryapet", "", _D, "Nalgonda", "Suryapet", "Suryapet", "known"),
    ("Vikarabad", "", _D, "Ranga Reddy", "Vikarabad", "Vikarabad", "known"),
    ("Wanaparthy", "", _D, "Mahabubnagar", "Wanaparthy", "Wanaparthy", "known"),
    ("Warangal", "", _D, "Warangal", "Warangal", "Warangal Commissionerate", "inferred"),
    ("Hanamkonda", "Hanumakonda", _T, "Warangal", "Hanumakonda", "Warangal Commissionerate", "inferred"),
    ("Kazipet", "", _T, "Warangal", "Hanumakonda", "Warangal Commissionerate", "inferred"),
    ("Yadadri Bhuvanagiri", "Yadadri|Yadadri-Bhuvanagiri", _D, "Nalgonda", "Yadadri Bhuvanagiri", RACH, "inferred"),
    ("Bhongir", "Bhuvanagiri|Bhonagiri", _T, "Nalgonda", "Yadadri Bhuvanagiri", RACH, "inferred"),
    ("Miryalaguda", "", _T, "Nalgonda", "Nalgonda", "Nalgonda", "inferred"),
    ("Kodad", "", _T, "Nalgonda", "Suryapet", "Suryapet", "inferred"),
    ("Bodhan", "", _T, "Nizamabad", "Nizamabad", "", "unknown"),
    ("Bellampalli", "", _T, "Adilabad", "Mancherial", "", "unknown"),
    ("Zaheerabad", "", _T, "Medak", "Sangareddy", "Sangareddy", "inferred"),
    ("Patancheru", "", _T, "Medak", "Sangareddy", "", "unknown"),
    ("Shadnagar", "", _T, "Mahabubnagar", "Rangareddy", CYB, "inferred"),
    ("Jadcherla", "", _T, "Mahabubnagar", "Mahabubnagar", "Mahabubnagar", "inferred"),
    ("Manuguru", "", _T, "Khammam", "Bhadradri Kothagudem", "Bhadradri Kothagudem", "inferred"),
]
NON_LOCALITY_NAMES = {r[0] for r in NON_LOCALITY}
# Names in TELANGANA_PLACES that are covered by an alias of a row above (not separate places).
SKIP_PLACES = {"Telangana"}  # the whole state has no point; resolver returns precision "none"

# Locality aliases (extra spellings). Everything not listed gets no alias.
LOCALITY_ALIASES = {
    "LB Nagar": "L.B. Nagar|L B Nagar|LB. Nagar",
    "HITEC City": "Hitech City|HITECH City|Hi-Tech City|Hi Tech City",
    "KPHB": "KPHB Colony|K.P.H.B.",
    "Langar Houz": "Langar Hauz",
    "Basheerbagh": "Basheer Bagh",
    "Humayun Nagar": "Humayunnagar",
    "Pahadishareef": "Pahadi Shareef",
    "Begum Bazaar": "Begum Bazar",
    "Dhoolpet": "Dhulpet",
    "Bachupally": "Bachupalli",
    "Old City": "Old City Hyderabad|Old Hyderabad",
    "Quthbullapur": "Qutbullapur",
    "Kukatpally": "Kukatpalli",
    "Jeedimetla": "Jeedimetla Industrial Area",
}
LOCALITY_ALIASES_SKIP = {"L.B. Nagar", "Bachupalli"}  # merged into the rows above

EXTRA_PLACES = ["Dhoolpet", "Bandlaguda", "Kothapet", "Jadcherla", "Manuguru", "Begum Bazaar", "Future City", "Malkajgiri"]

# Hyderabad suburbs whose fallback parent is old Hyderabad district (everything else defaults to Ranga Reddy).
HYD_CORE = {
    "Secunderabad", "Banjara Hills", "Jubilee Hills", "Ameerpet", "Begumpet", "Punjagutta", "Somajiguda",
    "Charminar", "Old City", "Falaknuma", "Chandrayangutta", "Santoshnagar", "Malakpet", "Tarnaka", "Habsiguda",
    "Musheerabad", "Abids", "Koti", "Nampally", "Mehdipatnam", "Tolichowki", "Golconda", "Langar Houz",
    "Amberpet", "Chikkadpally", "Narayanguda", "Himayatnagar", "Basheerbagh", "Lakdikapul", "Khairatabad",
    "Saifabad", "Marredpally", "Lalaguda", "Chilkalguda", "Gopalapuram", "Kachiguda", "Bahadurpura",
    "Kalapathar", "Dabeerpura", "Mirchowk", "Hussaini Alam", "Shalibanda", "Kamatipura", "Chatrinaka",
    "Reinbazar", "Asifnagar", "Humayun Nagar", "Masab Tank", "Film Nagar", "Erragadda", "Borabanda",
    "Sanathnagar", "Bowenpally", "Dhoolpet", "Begum Bazaar", "Bandlaguda",
}
# Fallback-parent exceptions for non-Hyderabad-core suburbs.
LOCALITY_PARENT_FALLBACK = {"Patancheru": "Medak"}

# West / north-west -> Cyberabad, east -> Rachakonda. Heuristic only: marked "inferred".
CYBERABAD_LOCALITIES = {
    "Gachibowli", "Madhapur", "Kukatpally", "Miyapur", "Kondapur", "Shamshabad", "Rajendranagar", "Chevella",
    "HITEC City", "Raidurg", "Serilingampally", "Lingampally", "Narsingi", "Manikonda", "Kokapet",
    "Nanakramguda", "Financial District", "Chandanagar", "KPHB", "Bachupally", "Nizampet", "Attapur",
    "Maheshwaram", "Tukkuguda", "Future City",
}
RACHAKONDA_LOCALITIES = {
    "LB Nagar", "Vanasthalipuram", "Uppal", "Malkajgiri", "Hayathnagar", "Ibrahimpatnam", "Nacharam",
    "Kushaiguda", "Saroornagar", "Meerpet", "Dilsukhnagar", "Ghatkesar", "Keesara", "Sainikpuri", "ECIL",
    "Kothapet",
}
# Author knowledge of today's district for suburbs (not verified against a boundary file).
LOCALITY_DISTRICT_CURRENT = {
    **{p: "Rangareddy" for p in (
        "Gachibowli", "Madhapur", "Kondapur", "HITEC City", "Raidurg", "Serilingampally", "Lingampally",
        "Narsingi", "Manikonda", "Kokapet", "Nanakramguda", "Financial District", "Miyapur", "Chandanagar",
        "Shamshabad", "Rajendranagar", "Attapur", "Chevella", "Maheshwaram", "Tukkuguda", "Ibrahimpatnam",
        "Hayathnagar", "Vanasthalipuram", "LB Nagar", "Saroornagar", "Meerpet", "Dilsukhnagar", "Kothapet",
        "Future City")},
    **{p: "Medchal-Malkajgiri" for p in (
        "Kukatpally", "KPHB", "Bachupally", "Nizampet", "Quthbullapur", "Jeedimetla", "Balanagar", "Kompally",
        "Alwal", "Dundigal", "Bollaram", "Shamirpet", "Keesara", "Ghatkesar", "Uppal", "Nacharam",
        "Pet Basheerabad", "Jawaharnagar", "Sainikpuri", "ECIL", "Kushaiguda", "Trimulgherry", "Bolarum",
        "Malkajgiri", "Moosapet")},
}


# --- helpers -----------------------------------------------------------------------------------
def load_polygons() -> tuple[dict, object, dict]:
    """Return ({D_N: polygon}, union of all polygons, {parent name: centroid (lat, lon)})."""
    gj = json.loads(GEOJSON.read_text(encoding="utf-8"))
    polys, centroids = {}, {}
    for f in gj["features"]:
        dn = f["properties"]["D_N"]
        name = parent_name(dn)
        polys[name] = shape(f["geometry"])
        c = polys[name].centroid
        centroids[name] = (round(c.y, 6), round(c.x, 6))
    return polys, unary_union(list(polys.values())), centroids


def parent_name(dn: str) -> str:
    """Map the geojson D_N value (uppercase) to the PARENT_DISTRICTS spelling."""
    key = dn.replace(" ", "").upper()
    for p in PARENT_DISTRICTS:
        if p.replace(" ", "").upper() == key:
            return p
    raise ValueError(f"unmapped district {dn!r}")


def parent_of(polys: dict, lat: float, lon: float) -> str:
    pt = Point(lon, lat)
    for name, poly in polys.items():
        if poly.covers(pt):
            return name
    return min(polys, key=lambda n: polys[n].distance(pt))


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def load_cache() -> dict:
    if CACHE_PATH.exists():
        return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")


class Nominatim:
    """Cached, rate-limited Nominatim client."""

    def __init__(self, cache: dict) -> None:
        self.cache = cache
        self.last = 0.0
        self.live_calls = 0

    def search(self, query: str) -> list[dict]:
        if query in self.cache:
            return self.cache[query]
        wait = MIN_INTERVAL - (time.monotonic() - self.last)
        if wait > 0:
            time.sleep(wait)
        params = urllib.parse.urlencode({"q": query, "format": "jsonv2", "countrycodes": "in", "limit": 5})
        req = urllib.request.Request(f"{NOMINATIM}?{params}", headers={"User-Agent": USER_AGENT})
        for attempt in range(3):
            try:
                self.last = time.monotonic()
                with urllib.request.urlopen(req, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                break
            except Exception as exc:  # network / HTTP errors: back off, never cache a failure
                log.warning("Nominatim error for %r (attempt %d): %s", query, attempt + 1, exc)
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError(f"Nominatim failed for {query!r}")
        self.live_calls += 1
        slim = [{k: r.get(k) for k in ("lat", "lon", "display_name", "type", "category", "importance")} for r in data]
        self.cache[query] = slim
        save_cache(self.cache)
        return slim


def build_rows() -> list[dict]:
    """Assemble the place list: (name, aliases, type, ...) for every place we geocode."""
    rows: list[dict] = []
    seen: set[str] = set()
    for r in NON_LOCALITY:
        rows.append({"place": r[0], "aliases": r[1], "type": r[2], "fb_parent": r[3], "dc": r[4], "unit": r[5], "usrc": r[6]})
        seen.add(r[0].lower())
        seen.update(a.lower() for a in r[1].split("|") if a)
    # Every spelling of a non-locality row is already covered; remaining TELANGANA_PLACES are localities.
    names = [p for p in TELANGANA_PLACES + EXTRA_PLACES if p not in SKIP_PLACES]
    for p in dict.fromkeys(names):
        if p.lower() in seen or p in LOCALITY_ALIASES_SKIP:
            continue
        seen.add(p.lower())
        fb = "Hyderabad" if p in HYD_CORE else LOCALITY_PARENT_FALLBACK.get(p, "Ranga Reddy")
        rows.append({"place": p, "aliases": LOCALITY_ALIASES.get(p, ""), "type": "locality", "fb_parent": fb,
                     "dc": LOCALITY_DISTRICT_CURRENT.get(p, ""), "unit": "", "usrc": "unknown"})
    # Spellings from TELANGANA_PLACES that were merged into an alias must still be in aliases.
    for r in rows:
        extra = [a for a in ("L.B. Nagar",) if r["place"] == "LB Nagar"]
        if extra:
            r["aliases"] = "|".join(dict.fromkeys([*r["aliases"].split("|"), *extra]))
    return rows


def pick_result(results: list[dict], union, near_hyd: bool) -> tuple[tuple[float, float] | None, str]:
    """First Nominatim result that passes every check, else (None, reason)."""
    if not results:
        return None, "Nominatim returned no result"
    reasons = []
    ranked = [r for r in results if r.get("category") in PLACE_CATEGORIES]
    ranked += [r for r in results if r.get("category") in LANDMARK_CATEGORIES]
    if not ranked:
        reasons.append("only non-place results (shops, offices, wards)")
    for r in ranked:
        lat, lon = float(r["lat"]), float(r["lon"])
        if not (BBOX[0] <= lat <= BBOX[1] and BBOX[2] <= lon <= BBOX[3]):
            reasons.append("outside Telangana bounding box")
        elif not union.covers(Point(lon, lat)):
            reasons.append("outside district polygons")
        elif near_hyd and haversine_km((lat, lon), HYD_CENTRE) > HYD_MAX_KM:
            reasons.append(f"more than {HYD_MAX_KM:.0f} km from Hyderabad")
        else:
            return (round(lat, 6), round(lon, 6)), ""
    return None, "; ".join(dict.fromkeys(reasons)) + " (all results rejected)"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    polys, union, centroids = load_polygons()
    client = Nominatim(load_cache())
    out: list[dict] = []
    for r in build_rows():
        name, ptype = r["place"], r["type"]
        notes: list[str] = []
        point, source = None, "district_centroid"
        if name in ("Hyderabad", "Cyberabad", "Rachakonda"):
            notes.append("centroid of parent district polygon; boundaries of this unit are not in our data, not a point location")
        else:
            near_hyd = ptype == "locality" and r["fb_parent"] in ("Hyderabad", "Ranga Reddy")
            query = f"{name}, Hyderabad, Telangana" if ptype == "locality" and near_hyd else f"{name}, Telangana, India"
            point, why = pick_result(client.search(query), union, near_hyd)
            if not point and ptype == "locality":  # retry with the state-wide query before giving up
                point, why2 = pick_result(client.search(f"{name}, Telangana, India"), union, near_hyd)
                why = f"{why}; retry '{name}, Telangana, India': {why2}" if not point else why
                if point:
                    notes.append("found with the state-wide query after the Hyderabad query failed")
            if point:
                source = "nominatim"
            else:
                notes.append(f"fallback to {r['fb_parent']} centroid: {why}")
        if point:
            lat, lon = point
            parent = parent_of(polys, lat, lon)
        else:
            parent = r["fb_parent"]
            lat, lon = centroids[parent]
        unit, usrc = r["unit"], r["usrc"]
        if ptype == "locality":
            if source == "nominatim" and parent == "Hyderabad":
                unit, usrc = HYD, "known"
            elif name in CYBERABAD_LOCALITIES:
                unit, usrc = CYB, "inferred"
            elif name in RACHAKONDA_LOCALITIES:
                unit, usrc = RACH, "inferred"
            elif parent == "Hyderabad":  # fallback centroid with a Hyderabad-core hint, not a verified point
                unit, usrc = HYD, "inferred"
            if usrc == "inferred":
                notes.append("police unit inferred from west/east position; commissionerate boundaries not in data")
            if r["dc"]:
                notes.append("district_current from author knowledge, not checked against a boundary file")
        elif usrc == "inferred":
            notes.append("police unit inferred (city may sit in a commissionerate or district force)")
        out.append({"place": name, "aliases": r["aliases"], "lat": f"{lat:.6f}", "lon": f"{lon:.6f}",
                    "coord_source": source, "place_type": ptype, "district_current": r["dc"],
                    "parent_district_pre2016": parent, "police_unit_ncrb": unit, "police_unit_source": usrc,
                    "notes": "; ".join(notes)})
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(out)
    src = Counter(o["coord_source"] for o in out)
    usrc = Counter(o["police_unit_source"] for o in out)
    print(f"places: {len(out)} (live Nominatim calls this run: {client.live_calls})")
    print(f"coord_source: {dict(src)}")
    print(f"police_unit_source: {dict(usrc)}")
    print(f"wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
