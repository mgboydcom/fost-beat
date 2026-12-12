"""Ask Claude Haiku 5.5 to propose classifications for the seed instruments.

Proposals are written for a person to review (seed/proposals.csv); nothing in the seed is changed.

Usage:
  python3 api-legislation-tracker/scripts/classify_seed.py --dry-run            # build and check requests, no API calls
  python3 api-legislation-tracker/scripts/classify_seed.py --self-test          # parse a sample reply, no API calls
  python3 api-legislation-tracker/scripts/classify_seed.py [--limit N]          # real run (costs money)

Credentials for the real run: `ant auth login` (Claude Console sign-in), or set ANTHROPIC_API_KEY.
Needs: pip install anthropic jsonschema
"""
import argparse
import copy
import csv
import json
import os
import sys

from jsonschema import Draft202012Validator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from classification import INSTRUMENT_PROPOSAL, SCHEMA, cost, request_body  # noqa: E402
from sheet_rows import row_to_object  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SEED_DIR = os.path.join(HERE, "..", "seed")
VALIDATOR = Draft202012Validator(SCHEMA)
PROPOSAL_COLUMNS = ["instrument_id", "title", "accept", "changed_fields", "in_scope", "out_of_scope_reason",
                    "instrument_type", "status", "obligation_types", "obligation_strength", "isic_divisions",
                    "cross_sector", "country_codes", "official_ids", "who_must_comply", "standards_referenced",
                    "adopted_date", "in_force_date", "applies_from_date", "summary", "confidence",
                    "reviewer_note", "schema_errors"]


def user_text(inst, seed_note):
    return (
        "Classify this instrument. The current values are a rough first draft from a seed list and may be wrong.\n\n"
        f"Title: {inst['title']}\n"
        f"Jurisdiction: {inst['jurisdiction']}\n"
        f"Draft obligation types: {', '.join(inst['obligation_types'])}\n"
        f"Draft strength: {inst['obligation_strength']}\n"
        f"Draft in scope: {inst['in_scope']}\n"
        f"Links: {inst.get('official_url', '')} {' '.join(inst.get('source_urls', []))}\n"
        f"Seed notes: {seed_note}\n"
    )


def merge(inst, p):
    """Apply a proposal to an instrument (for schema validation and for the reviewer)."""
    out = copy.deepcopy(inst)
    for k in ["in_scope", "instrument_type", "status", "obligation_types", "obligation_strength", "isic_divisions",
              "cross_sector", "country_codes", "who_must_comply", "standards_referenced", "summary"]:
        out[k] = p[k]
    out["out_of_scope_reason"] = p["out_of_scope_reason"] if not p["in_scope"] else ""
    if out["out_of_scope_reason"] == "":
        out.pop("out_of_scope_reason")
    ids = {k: v for k, v in p["official_ids"].items() if v}
    if ids:
        out["official_ids"] = ids
    for k in ["adopted_date", "in_force_date", "applies_from_date"]:
        if p[k]:
            out[k] = p[k]
    return out


def proposal_row(inst, p, merged):
    errs = [f"{'/'.join(map(str, e.absolute_path))}: {e.message}"
            for e in VALIDATOR.iter_errors({"instruments": [merged], "events": [], "sources": []})]
    changed = [k for k in ["in_scope", "instrument_type", "status", "obligation_types", "obligation_strength",
                           "isic_divisions", "cross_sector", "country_codes"] if merged.get(k) != inst.get(k)]
    row = {"instrument_id": inst["instrument_id"], "title": inst["title"], "accept": "",
           "changed_fields": "; ".join(changed), "schema_errors": " | ".join(errs)}
    for k in PROPOSAL_COLUMNS:
        if k in p and k not in row:
            v = p[k]
            row[k] = "; ".join(v) if isinstance(v, list) else json.dumps(v) if isinstance(v, dict) else \
                ("yes" if v is True else "no" if v is False else str(v))
    return row, errs


def load():
    insts = [row_to_object(r, "instrument") for r in csv.DictReader(open(os.path.join(SEED_DIR, "instruments.csv"), encoding="utf-8"))]
    notes = {i["instrument_id"]: i.get("notes", "") for i in insts}
    return insts, notes


SAMPLE_REPLY = {
    "in_scope": True, "out_of_scope_reason": "", "instrument_type": "regulation", "status": "partly_applicable",
    "obligation_types": ["api", "interoperability"], "obligation_strength": "mandate",
    "isic_divisions": ["26", "27", "63"], "cross_sector": False, "country_codes": ["EU"],
    "official_ids": {"celex": "32023R2854", "federal_register_doc": "", "cfr_citation": "", "bill_number": "", "other": ""},
    "who_must_comply": "Manufacturers of connected products, providers of related services and data holders",
    "standards_referenced": [], "adopted_date": "2023-12-13", "in_force_date": "2024-01-11",
    "applies_from_date": "2025-09-12",
    "summary": "Data from connected products must be made available to users directly and, where feasible, continuously and in real time.",
    "confidence": 0.9, "reviewer_note": "",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    insts, notes = load()
    if args.limit:
        insts = insts[:args.limit]

    if args.self_test or args.dry_run:
        Draft202012Validator.check_schema(INSTRUMENT_PROPOSAL)
        body = request_body(user_text(insts[0], notes[insts[0]["instrument_id"]]), INSTRUMENT_PROPOSAL)
        assert body["model"] == "claude-haiku-5-5" and body["output_config"]["effort"] == "low"
        if args.dry_run:
            print(f"dry run: {len(insts)} requests would be sent; first request:")
            print(json.dumps({**body, "system": body["system"][:300] + " ..."}, indent=2)[:2500])
            return 0
        data = next(i for i in insts if i["instrument_id"] == "eu-data-act-2023-2854")
        Draft202012Validator(INSTRUMENT_PROPOSAL).validate(SAMPLE_REPLY)
        merged = merge(data, SAMPLE_REPLY)
        row, errs = proposal_row(data, SAMPLE_REPLY, merged)
        assert not errs, errs
        assert row["isic_divisions"] == "26; 27; 63" and "status" in row["changed_fields"], row
        print("ok - sample reply parses, merges and validates against the tracker schema")
        print("ok - cost of a typical reply:", f"${cost({'input_tokens': 300, 'cache_read_input_tokens': 2500, 'output_tokens': 400}):.5f}")
        return 0

    import anthropic  # only needed for the real run
    client = anthropic.Anthropic()
    rows, total, failures = [], 0.0, []
    for n, inst in enumerate(insts, 1):
        body = request_body(user_text(inst, notes[inst["instrument_id"]]), INSTRUMENT_PROPOSAL)
        try:
            resp = client.messages.create(**body)
        except anthropic.AuthenticationError:
            print("Claude rejected the credentials. Run `ant auth login`, or set ANTHROPIC_API_KEY.")
            return 2
        except anthropic.BadRequestError as e:
            failures.append((inst["instrument_id"], f"bad request: {e.message}"))
            continue
        except anthropic.RateLimitError:
            failures.append((inst["instrument_id"], "rate limited after retries"))
            continue
        except anthropic.APIStatusError as e:
            failures.append((inst["instrument_id"], f"API error {e.status_code}: {e.message}"))
            continue
        except anthropic.APIConnectionError:
            failures.append((inst["instrument_id"], "network error"))
            continue
        usage = resp.usage.to_dict()
        total += cost(usage)
        if resp.stop_reason != "end_turn":
            failures.append((inst["instrument_id"], f"stopped: {resp.stop_reason}"))
            continue
        p = json.loads(next(b.text for b in resp.content if b.type == "text"))
        row, errs = proposal_row(inst, p, merge(inst, p))
        rows.append(row)
        print(f"{n}/{len(insts)} {inst['instrument_id']}: {'schema errors' if errs else 'ok'} "
              f"(running cost ${total:.4f})")
    with open(os.path.join(SEED_DIR, "proposals.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=PROPOSAL_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"\n{len(rows)} proposals written to seed/proposals.csv; {len(failures)} failed; estimated cost ${total:.4f}")
    for iid, why in failures:
        print(f"  FAILED {iid}: {why}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
