"""Build the seed Instruments and Events from seed/seed.csv.

Every value derived here is a first draft: rows start verified = no, and
scripts/classify_seed.py proposes better classifications for a person to review.

Usage: python3 api-legislation-tracker/scripts/build_seed.py [--date YYYY-MM-DD]
Writes: seed/instruments.csv, seed/events.csv, seed/failed.csv (rows failing the schema)
"""
import argparse
import csv
import datetime
import os
import re
import sys

from jsonschema import Draft202012Validator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sheet_rows import SCHEMA, columns, object_to_row  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_DIR = os.path.join(HERE, "..", "seed")
VALIDATOR = Draft202012Validator(SCHEMA)
C_DIVISIONS = [f"{n:02d}" for n in range(10, 34)]  # ISIC section C, Manufacturing

COUNTRY = {
    "EU": "EU", "Czechia": "CZ", "Germany": "DE", "Poland": "PL", "Spain": "ES", "United Kingdom": "GB",
    "United States": "US", "Brazil": "BR", "Mexico": "MX", "Chile": "CL", "India": "IN", "Saudi Arabia": "SA",
    "United Arab Emirates": "AE", "United Arab Emirates (ADGM)": "AE", "Malaysia": "MY", "Singapore": "SG",
    "Philippines": "PH", "Australia": "AU", "New Zealand": "NZ", "Global": "XX", "France": "FR", "Belgium": "BE",
    "Italy": "IT", "Hungary": "HU", "Greece": "GR", "Netherlands": "NL", "Canada": "CA", "South Korea": "KR",
}
JURISDICTION_NAME = {"EU": "European Union", "Global": "Global"}
FOUND_VIA = {"deck": "seed_deck", "landscape": "seed_api_landscape", "both": "seed_deck",
             "gap": "seed_gap", "ECS map": "seed_ecs_map"}
OBLIGATION_TYPE = {"API": "api", "machine-readable": "machine_readable", "interoperability": "interoperability"}

# Sector text in the seed -> (ISIC Rev. 5 divisions, cross_sector). First draft, reviewed later.
SECTOR_RULES = [
    ("tax / logistics", (["49", "52"], False)),
    ("tax", ([], True)),                         # e-invoicing, tax reporting: every taxpayer
    ("health", (["86"], False)),
    ("iot / connected products", (["26", "27"], False)),
    ("trade / supply chain", (["01", "02", "46"], False)),
    ("energy / transport", (["35", "49"], False)),
    ("transport", (["49", "50", "51", "52"], False)),
    ("travel / platforms", (["55", "63"], False)),
    ("energy", (["35"], False)),
    ("manufacturing / cybersecurity", (["26", "27", "28", "62"], False)),
    ("manufacturing / products", (C_DIVISIONS, False)),
    ("manufacturing / iot", (["26", "28"], False)),
    ("manufacturing", (["28", "29", "30"], False)),
    ("automotive", (["29"], False)),
    ("retail", (["47"], False)),
    ("digital platforms", (["63"], False)),
    ("digital identity", ([], True)),
    ("public sector data / geospatial", (["84", "71"], False)),
    ("public sector", (["84"], False)),
    ("government", (["84"], False)),
    ("securities reporting", ([], True)),         # listed companies in every industry
    ("financial regulation", (["64", "65", "66", "84"], False)),
    ("finance / open banking", (["64"], False)),
    ("finance", (["64"], False)),
    ("sustainability reporting", ([], True)),
    ("data sharing", ([], True)),
    ("cross-sector (banking, energy, telecoms)", (["64", "35", "61"], False)),
    ("cross-sector", ([], True)),
]
# Instrument-specific overrides where the sector text is too broad
TITLE_RULES = [
    ("batteries regulation", (["27", "29"], False)),
    ("price transparency", (["86", "65"], False)),
    ("transparency in coverage", (["86", "65"], False)),
    ("cms interoperability", (["86", "65"], False)),
]

OFFICIAL_DOMAINS = re.compile(
    r"https?://([^/]*\.)?(gov|gov\.[a-z]{2}|govt\.nz|gob\.[a-z]{2}|mil|europa\.eu|legislation\.gov\.uk|"
    r"gesetze-im-internet\.de|bcb\.gov\.br|adgm\.com|accc\.gov\.au|podatki\.gov\.pl|bsp\.gov\.ph)(/|$)")


def slug(text, limit=6):
    words = re.sub(r"\([^)]*\)", " ", text).lower()
    words = re.sub(r"[^a-z0-9]+", " ", words).split()
    return "-".join(words[:limit]) or "instrument"


def celex(title):
    """CELEX number from an EU act's title, e.g. 'Regulation (EU) 2023/2854' -> 32023R2854."""
    m = re.search(r"(Regulation|Directive)[^()]*\(EU\)\s*(\d{4})/(\d+)", title)
    if m:
        return f"3{m.group(2)}{'R' if m.group(1) == 'Regulation' else 'L'}{int(m.group(3)):04d}"
    m = re.search(r"Directive\s+(\d{4})/(\d+)/EC", title)
    if m:
        return f"3{m.group(1)}L{int(m.group(2)):04d}"
    return None


def instrument_type(title, strength):
    t = title.lower()
    if strength == "standard":
        return "industry_standard"
    # The kind named first in the title wins ("Open Data Directive ... and ... Implementing Regulation" is a directive).
    found = []
    for word, kind in [("implementing regulation", "implementing_act"), ("delegated regulation", "delegated_act"),
                       ("regulation", "regulation"), ("directive", "directive"), ("(?<!way )bill", "bill"),
                       ("decree", "decree"), ("guidance", "guidance"), ("guide", "guidance"), ("booklet", "guidance"),
                       ("memorandum", "guidance"), ("policy", "policy"), ("standards", "technical_standard"),
                       ("rule", "rule"), ("act", "act"), ("law", "act")]:
        m = re.search(r"\b" + word + r"\b", t)
        if m:
            found.append((m.start(), -len(word), kind))
    # "Act"/"law" only when no formal word is present: "Data Act (Regulation (EU) 2023/2854)" is a regulation.
    formal = [f for f in found if f[2] != "act"]
    return min(formal or found)[2] if found else "other"


def status(title, note):
    # Bills are judged by the title only (notes may mention a bill that has since passed); "e-way bill" is not a bill.
    if re.search(r"(?<!way )\bbill\b", title.lower()):
        return "proposed"
    if re.search(r"\b(from|by) (20(2[6-9]|3\d))\b|phased from|expected", note.lower()):
        return "adopted"
    return "in_force"


DATE = re.compile(r"from (\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* (\d{4})")
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def build(today):
    rows = list(csv.DictReader(open(os.path.join(SEED_DIR, "seed.csv"), encoding="utf-8")))
    instruments, events, failed, used = [], [], [], set()
    for n, r in enumerate(rows, 1):
        title, juris, note = r["instrument"].strip(), r["jurisdiction"].strip(), r["note"].strip()
        code = COUNTRY.get(juris)
        strength = r["obligation"].strip()
        sector = r["sector"].strip().lower()
        divisions, cross = next((v for k, v in TITLE_RULES if k in title.lower()),
                                next((v for k, v in SECTOR_RULES if sector.startswith(k)), ([], True)))
        types = [OBLIGATION_TYPE[t.strip()] for t in r["obligation_type"].split(";") if t.strip() in OBLIGATION_TYPE]
        if not types:                       # industry standards: data exchange by default, refined in review
            types = ["interoperability"]
        base = f"{(code or 'xx').lower()}-{slug(title)}"
        iid, k = base, 2
        while iid in used:
            iid, k = f"{base}-{k}", k + 1
        used.add(iid)
        link = r["link"].strip()
        cx = celex(title)
        official = link if OFFICIAL_DOMAINS.match(link or "") else ""
        if cx and not official:   # EU acts: the official EUR-Lex page from the CELEX number
            official = f"https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:{cx}"
        found = r["found_in"].split(" + ")[0].strip()
        obj = {
            "instrument_id": iid, "title": title,
            "jurisdiction": JURISDICTION_NAME.get(juris, juris),
            "country_codes": [code] if code else [],
            "level": "supranational" if code == "EU" else "industry" if code == "XX" else
                     "regulator" if "ADGM" in juris else "national",
            "instrument_type": instrument_type(title, strength),
            "obligation_types": types, "obligation_strength": strength,
            "isic_divisions": divisions, "cross_sector": cross,
            "status": status(title, note),
            "summary": f"{title}: {strength} concerning {', '.join(t.replace('_', '-') for t in types)} "
                       f"({r['sector'].strip()}). Draft from the seed list; to be reviewed.",
            "official_url": official,
            "source_urls": [link] if link and not official else [],
            "in_scope": r["scope"].strip() == "in",
            "verified": False, "found_via": FOUND_VIA.get(found, "manual"),
            "notes": "; ".join(x for x in [note, f"seed source: {r['found_in'].strip()}"] if x),
            "created_date": today, "last_changed_date": today,
        }
        cfr = re.search(r"(\d+)\s*CFR\s*(?:Part\s*)?(\d+)", title)
        if cx or cfr:
            obj["official_ids"] = {**({"celex": cx} if cx else {}),
                                   **({"cfr_citation": f"{cfr.group(1)} CFR {cfr.group(2)}"} if cfr else {})}
        if not obj["in_scope"]:
            obj["out_of_scope_reason"] = "open banking / open finance"
        # One seed event per full date found in the note (year-only dates are left for review)
        for d, mon, y in DATE.findall(note):
            when = datetime.date(int(y), MONTHS[mon[:3]], int(d)).isoformat()
            events.append({
                "event_id": f"ev-{today.replace('-', '')}-s{len(events):05d}",
                "instrument_id": iid, "event_type": "compliance_deadline", "event_date": when,
                "description": f"From the seed list: {note}", "source_url": official or link,
                "source_kind": "manual", "found_via": obj["found_via"], "detected_date": today,
                "review_status": "applied", "applied_date": today,
            })
            if when >= today:
                obj["next_deadline_date"], obj["next_deadline_label"] = when, note[:80]
        errs = [f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
                for e in VALIDATOR.iter_errors({"instruments": [obj], "events": [], "sources": []})]
        (failed if errs else instruments).append({**obj, "_errors": errs, "_seed_row": n} if errs else obj)
    ev_errs = [e.message for e in VALIDATOR.iter_errors({"instruments": [], "events": events, "sources": []})]
    return instruments, events, failed, ev_errs


def write(path, def_name, objs):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns(def_name))
        w.writeheader()
        for o in objs:
            w.writerow(object_to_row(o, def_name))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    args = ap.parse_args()
    instruments, events, failed, ev_errs = build(args.date)
    write(os.path.join(SEED_DIR, "instruments.csv"), "instrument", instruments)
    write(os.path.join(SEED_DIR, "events.csv"), "event", events)
    with open(os.path.join(SEED_DIR, "failed.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["seed_row", "title", "errors"])
        for o in failed:
            w.writerow([o["_seed_row"], o["title"], " | ".join(o["_errors"])])
    print(f"{len(instruments)} instruments, {len(events)} events written; {len(failed)} rows failed the schema; "
          f"{len(ev_errs)} event errors")
    for o in failed:
        print(f"  FAILED row {o['_seed_row']}: {o['title'][:60]} -> {o['_errors'][:2]}")
    for e in ev_errs:
        print("  EVENT ERROR:", e)
    sys.exit(1 if failed or ev_errs else 0)
