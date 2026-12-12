"""Schema tests: one check per data-model scenario.

Usage: python3 api-legislation-tracker/scripts/test_schema.py
Needs: pip install jsonschema
"""
import copy
import csv
import json
import os
import sys

from jsonschema import Draft202012Validator

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = json.load(open(os.path.join(HERE, "..", "schema", "api-legislation.schema.json"), encoding="utf-8"))
ISIC = json.load(open(os.path.join(HERE, "..", "schema", "isic-rev5-divisions.json"), encoding="utf-8"))
Draft202012Validator.check_schema(SCHEMA)
V = Draft202012Validator(SCHEMA)

DATA_ACT = {
    "instrument_id": "eu-data-act-2023-2854",
    "title": "Regulation (EU) 2023/2854 on harmonised rules on fair access to and use of data",
    "short_name": "Data Act", "jurisdiction": "European Union", "country_codes": ["EU"], "level": "supranational",
    "instrument_type": "regulation", "official_ids": {"celex": "32023R2854"},
    "obligation_types": ["api", "interoperability"], "obligation_strength": "mandate",
    "isic_divisions": ["26", "27", "63"], "cross_sector": False, "status": "partly_applicable",
    "summary": "Connected-product data must be accessible to users directly and, where feasible, in real time.",
    "in_scope": True, "verified": False, "found_via": "seed_deck",
    "created_date": "2026-12-12", "last_changed_date": "2026-12-12",
}
PSD2 = {
    "instrument_id": "eu-psd2-2015-2366", "title": "Directive (EU) 2015/2366 on payment services",
    "jurisdiction": "European Union", "country_codes": ["EU"], "level": "supranational", "instrument_type": "directive",
    "obligation_types": ["api"], "obligation_strength": "mandate", "isic_divisions": ["64"], "cross_sector": False,
    "status": "in_force", "summary": "Banks must give licensed third parties API access to payment accounts.",
    "in_scope": False, "out_of_scope_reason": "open banking / open finance", "verified": False,
    "found_via": "seed_api_landscape", "created_date": "2026-12-12", "last_changed_date": "2026-12-12",
}
APPLIED_EVENT = {
    "event_id": "ev-20261212-a1b2c3", "instrument_id": "eu-data-act-2023-2854", "event_type": "compliance_deadline",
    "event_date": "2026-09-12", "description": "Access-by-design obligation applies to new connected products",
    "source_url": "https://eur-lex.europa.eu/eli/reg/2023/2854/oj", "source_kind": "official_site",
    "found_via": "seed_deck", "detected_date": "2026-12-12", "review_status": "applied", "applied_date": "2026-12-12",
}


def errors(instruments=(), events=(), sources=()):
    doc = {"instruments": list(instruments), "events": list(events), "sources": list(sources)}
    return [f"{'/'.join(map(str, e.absolute_path))}: {e.message}" for e in V.iter_errors(doc)]


def seed_sources():
    sys.path.insert(0, HERE)
    import sheet_rows
    with open(os.path.join(HERE, "..", "seed", "sources.csv"), encoding="utf-8") as f:
        return [sheet_rows.row_to_object(r, "source") for r in csv.DictReader(f)]


# Source rows the discovery workflow knows how to search (news_query rows can have any id).
WORKFLOW_SOURCES = {"federal-register", "eurlex-terms", "eurlex-related", "govinfo-bills", "legislation-gov-uk"}


def changed(base, **fields):
    obj = copy.deepcopy(base)
    obj.update(fields)
    return obj


def without(base, key):
    obj = copy.deepcopy(base)
    obj.pop(key)
    return obj


CHECKS = [
    # (description, errors expected?, error list)
    ("ISIC list has 22 sections and 87 divisions, matching the schema enum",
     False, [] if (len(ISIC["sections"]) == 22 and len(ISIC["divisions"]) == 87
                   and SCHEMA["$defs"]["isic_division"]["enum"] == [d["code"] for d in ISIC["divisions"]]) else ["mismatch"]),
    ("Data Act row is valid", False, errors([DATA_ACT])),
    ("Data Act has the stable id and CELEX number", False,
     [] if DATA_ACT["instrument_id"] == "eu-data-act-2023-2854" and DATA_ACT["official_ids"]["celex"] == "32023R2854" else ["id"]),
    ("lowercase country code 'eu' is rejected", True, errors([changed(DATA_ACT, country_codes=["eu"])])),
    ("ISIC division 04 (not in Rev. 5) is rejected", True, errors([changed(DATA_ACT, isic_divisions=["04"])])),
    ("no divisions is rejected when not cross-sector", True, errors([changed(DATA_ACT, isic_divisions=[])])),
    ("no divisions is allowed when cross-sector", False, errors([changed(DATA_ACT, isic_divisions=[], cross_sector=True)])),
    ("unknown obligation type is rejected", True, errors([changed(DATA_ACT, obligation_types=["portal"])])),
    ("PSD2 out of scope with a reason is valid", False, errors([PSD2])),
    ("out of scope without a reason is rejected", True, errors([without(PSD2, "out_of_scope_reason")])),
    ("ESEF-style securities rule can be in scope", False,
     errors([changed(PSD2, instrument_id="eu-esef-2019-815", in_scope=True, isic_divisions=["66"])])),
    ("Catena-X style standard with country XX is valid", False,
     errors([changed(DATA_ACT, instrument_id="catena-x", country_codes=["XX"], level="industry",
                     instrument_type="industry_standard", obligation_strength="standard")])),
    ("verified without verified_by is rejected", True, errors([changed(DATA_ACT, verified=True, verified_by="")])),
    ("applied event with applied_date is valid", False, errors([DATA_ACT], [APPLIED_EVENT])),
    ("applied event without applied_date is rejected", True, errors([DATA_ACT], [without(APPLIED_EVENT, "applied_date")])),
    ("unknown extra column is rejected", True, errors([changed(DATA_ACT, sector="health")])),
    ("seed/sources.csv rows are valid", False, errors(sources=seed_sources())),
    ("every seed source is one the workflow can search", False,
     [s["source_id"] for s in seed_sources() if s["method"] != "news_query" and s["source_id"] not in WORKFLOW_SOURCES]),
    ("a source id with an underscore is rejected", True,
     errors(sources=[changed(seed_sources()[0], source_id="federal_register")])),
]

failed = 0
for description, expect_errors, errs in CHECKS:
    ok = bool(errs) == expect_errors
    failed += not ok
    print(("ok   - " if ok else "FAIL - ") + description + ("" if ok else f"\n       got: {errs or 'no errors'}"))
print(f"{len(CHECKS) - failed} of {len(CHECKS)} checks passed")
sys.exit(1 if failed else 0)
