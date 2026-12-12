"""Convert between Google Sheet rows (all text) and schema objects.

Sheet conventions, read from the schema so the two never drift apart:
- list fields (type "array") are stored as values separated by "; "
- yes/no fields (type "boolean") are stored as "yes" / "no"
- number fields are stored as plain numbers
- object fields (official_ids, proposed_changes) are stored as a JSON string
- empty cells are left out of the object, and missing keys become empty cells

Usage as a module:
    from sheet_rows import SCHEMA, row_to_object, object_to_row, TAB_DEFS
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "..", "schema", "api-legislation.schema.json")
SCHEMA = json.load(open(SCHEMA_PATH, encoding="utf-8"))

# Sheet tab name -> schema definition name
TAB_DEFS = {"Instruments": "instrument", "Events": "event", "Sources": "source"}
LIST_SEP = "; "


def _resolve(prop):
    """Follow a $ref to its definition."""
    while "$ref" in prop:
        prop = SCHEMA["$defs"][prop["$ref"].split("/")[-1]]
    return prop


def field_kinds(def_name):
    """Map each field of a definition to 'list', 'bool', 'number', 'object' or 'text'."""
    kinds = {}
    for name, prop in SCHEMA["$defs"][def_name]["properties"].items():
        t = _resolve(prop).get("type")
        kinds[name] = {"array": "list", "boolean": "bool", "number": "number", "integer": "number",
                       "object": "object"}.get(t, "text")
    return kinds


def columns(def_name):
    """Sheet column order for a tab: schema property order."""
    return list(SCHEMA["$defs"][def_name]["properties"].keys())


def row_to_object(row, def_name):
    """Sheet row (dict of column -> text) to a schema object."""
    kinds = field_kinds(def_name)
    obj = {}
    for name, kind in kinds.items():
        raw = row.get(name, "")
        raw = "" if raw is None else str(raw).strip()
        if raw == "":
            # Blank cells are omitted, except text fields whose schema allows blank (dates, urls, enums with "")
            continue
        if kind == "list":
            obj[name] = [v.strip() for v in raw.split(";") if v.strip()]
        elif kind == "bool":
            if raw.lower() not in ("yes", "no", "true", "false"):
                raise ValueError(f"{name}: expected yes/no, got {raw!r}")
            obj[name] = raw.lower() in ("yes", "true")
        elif kind == "number":
            obj[name] = float(raw) if "." in raw else int(raw)
        elif kind == "object":
            obj[name] = json.loads(raw)
        else:
            obj[name] = raw
    return obj


def object_to_row(obj, def_name):
    """Schema object to a sheet row (dict of column -> text), in column order."""
    kinds = field_kinds(def_name)
    row = {}
    for name in columns(def_name):
        if name not in obj or obj[name] is None:
            row[name] = ""
            continue
        v, kind = obj[name], kinds[name]
        if kind == "list":
            row[name] = LIST_SEP.join(str(x) for x in v)
        elif kind == "bool":
            row[name] = "yes" if v else "no"
        elif kind == "object":
            row[name] = json.dumps(v, ensure_ascii=False, sort_keys=True) if v else ""
        else:
            row[name] = str(v)
    return row


if __name__ == "__main__":
    # Round-trip self-test: object -> row -> object gives the same object.
    examples = {
        "instrument": {
            "instrument_id": "eu-data-act-2023-2854", "title": "Regulation (EU) 2023/2854 (Data Act)",
            "jurisdiction": "European Union", "country_codes": ["EU"], "level": "supranational",
            "instrument_type": "regulation", "official_ids": {"celex": "32023R2854"},
            "obligation_types": ["api", "interoperability"], "obligation_strength": "mandate",
            "isic_divisions": ["26", "27", "63"], "cross_sector": False, "status": "partly_applicable",
            "adopted_date": "2023-12-13", "summary": "Connected-product data must be accessible to users.",
            "in_scope": True, "verified": False, "found_via": "seed_deck",
            "created_date": "2026-12-12", "last_changed_date": "2026-12-12"},
        "event": {
            "event_id": "ev-20261212-a1b2c3", "instrument_id": "eu-data-act-2023-2854",
            "event_type": "compliance_deadline", "event_date": "2026-09-12", "description": "Access by design applies",
            "source_url": "https://eur-lex.europa.eu/eli/reg/2023/2854/oj", "source_kind": "official_site",
            "found_via": "seed_deck", "detected_date": "2026-12-12", "confidence": 0.9,
            "proposed_changes": {"status": "partly_applicable"}, "review_status": "pending"},
        "source": {
            "source_id": "eurlex", "name": "EUR-Lex", "jurisdiction": "European Union", "country_codes": ["EU"],
            "method": "api", "url": "https://publications.europa.eu/webapi/rdf/sparql", "active": True},
    }
    for def_name, obj in examples.items():
        row = object_to_row(obj, def_name)
        back = row_to_object(row, def_name)
        assert back == obj, f"{def_name} round trip changed:\n{obj}\n{back}"
        assert all(isinstance(v, str) for v in row.values()), "sheet cells must all be text"
        print(f"ok - {def_name}: object -> row -> object unchanged ({len(row)} columns)")
