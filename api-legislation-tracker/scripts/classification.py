"""Shared classification prompt and output schema for Claude.

Used by scripts/classify_seed.py (seed review) and n8n/build_discovery.py (the workflow),
so the seed and the workflow classify instruments in the same way.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = json.load(open(os.path.join(HERE, "..", "schema", "api-legislation.schema.json"), encoding="utf-8"))
ISIC = json.load(open(os.path.join(HERE, "..", "schema", "isic-rev5-divisions.json"), encoding="utf-8"))

MODEL = "claude-haiku-5-5"
D = SCHEMA["$defs"]


def _enum(name):
    return list(D[name]["enum"])


ISIC_LINES = "\n".join(f"{d['code']} {d['title']} (section {d['section']})" for d in ISIC["divisions"])

SYSTEM_PROMPT = f"""You classify government instruments for FOSTBeat's API legislation tracker.

In scope: laws, regulations, agency rules, regulator guidance and technical standards, anywhere in the world, that REQUIRE or RECOMMEND any of:
- api: application programming interfaces (system-to-system access, real-time data exchange through APIs)
- machine_readable: data published or submitted in machine-readable or structured formats (XML, XBRL, JSON, standard files)
- interoperability: interoperable data exchange between systems or organisations, including mandated data-sharing infrastructures and standards such as FHIR or Peppol

Out of scope: rules specific to open banking or open finance (third-party access to bank or financial accounts); mark them in_scope false. Other finance rules, such as securities reporting formats, are in scope.

Careful: in legal texts "API" often means "active pharmaceutical ingredient" or the "American Petroleum Institute". Those are not application programming interfaces.

Industries use ISIC Rev. 5 Divisions (two-digit codes). Choose the divisions whose businesses or bodies must comply. If an instrument applies to organisations in every industry (for example all taxpayers, all listed companies, all personal data processing), set cross_sector true and isic_divisions to an empty list. Do not list more than 8 divisions; if more would apply, use cross_sector.

ISIC Rev. 5 Divisions:
{ISIC_LINES}

Use only facts you are confident about. Leave a field as an empty string when unsure, rather than guessing. Dates are YYYY-MM-DD or empty. Write the summary in one or two plain English sentences saying what the instrument requires about APIs, formats or interoperability, and of whom."""

# Structured output for one instrument (seed review). Kept to features structured outputs support:
# types, enums, required, additionalProperties false.
OFFICIAL_IDS = {
    "type": "object", "additionalProperties": False,
    "required": ["celex", "federal_register_doc", "cfr_citation", "bill_number", "other"],
    "properties": {k: {"type": "string"} for k in ["celex", "federal_register_doc", "cfr_citation", "bill_number", "other"]},
}
INSTRUMENT_PROPOSAL = {
    "type": "object", "additionalProperties": False,
    "required": ["in_scope", "out_of_scope_reason", "instrument_type", "status", "obligation_types",
                 "obligation_strength", "isic_divisions", "cross_sector", "country_codes", "official_ids",
                 "who_must_comply", "standards_referenced", "adopted_date", "in_force_date",
                 "applies_from_date", "summary", "confidence", "reviewer_note"],
    "properties": {
        "in_scope": {"type": "boolean"},
        "out_of_scope_reason": {"type": "string"},
        "instrument_type": {"type": "string", "enum": _enum("instrument_type")},
        "status": {"type": "string", "enum": _enum("status")},
        "obligation_types": {"type": "array", "items": {"type": "string", "enum": _enum("obligation_type")}},
        "obligation_strength": {"type": "string", "enum": _enum("obligation_strength")},
        "isic_divisions": {"type": "array", "items": {"type": "string", "enum": _enum("isic_division")}},
        "cross_sector": {"type": "boolean"},
        "country_codes": {"type": "array", "items": {"type": "string"}},
        "official_ids": OFFICIAL_IDS,
        "who_must_comply": {"type": "string"},
        "standards_referenced": {"type": "array", "items": {"type": "string"}},
        "adopted_date": {"type": "string"},
        "in_force_date": {"type": "string"},
        "applies_from_date": {"type": "string"},
        "summary": {"type": "string"},
        "confidence": {"type": "number"},
        "reviewer_note": {"type": "string"},
    },
}


def request_body(user_text, output_schema, max_tokens=4096):
    """Messages API request body (the same shape the n8n HTTP node sends)."""
    return {
        "model": MODEL,
        "max_tokens": max_tokens,
        "cache_control": {"type": "ephemeral"},   # the long system prompt (ISIC list) is identical on every call
        "system": SYSTEM_PROMPT,
        "messages": [{"role": "user", "content": user_text}],
        "output_config": {"effort": "low", "format": {"type": "json_schema", "schema": output_schema}},
    }


# List prices per million tokens for claude-haiku-5-5, prompts up to 100K tokens.
PRICE_IN, PRICE_OUT = 0.10, 0.50
PRICE_CACHE_READ = PRICE_IN * 0.1     # cache reads bill at 0.1x input
PRICE_CACHE_WRITE = PRICE_IN * 1.25   # 5-minute cache writes bill at 1.25x input


def cost(usage):
    """Estimated dollars for one response's usage dict."""
    return ((usage.get("input_tokens", 0) * PRICE_IN + usage.get("output_tokens", 0) * PRICE_OUT
             + usage.get("cache_read_input_tokens", 0) * PRICE_CACHE_READ
             + usage.get("cache_creation_input_tokens", 0) * PRICE_CACHE_WRITE) / 1_000_000)


# Structured output for one record found by the discovery workflow.
EVENT_CLASSIFICATION = {
    "type": "object", "additionalProperties": False,
    "required": ["in_scope", "out_of_scope_reason", "event_type", "event_date", "instrument_title", "summary",
                 "instrument_type", "obligation_types", "obligation_strength", "isic_divisions", "cross_sector",
                 "country_codes", "status", "adopted_date", "in_force_date", "applies_from_date",
                 "official_ids", "confidence", "reviewer_note"],
    "properties": {
        "in_scope": {"type": "boolean"},
        "out_of_scope_reason": {"type": "string"},
        "event_type": {"type": "string", "enum": list(D["event"]["properties"]["event_type"]["enum"])},
        "event_date": {"type": "string"},
        "instrument_title": {"type": "string"},
        "summary": {"type": "string"},
        "instrument_type": {"type": "string", "enum": _enum("instrument_type")},
        "obligation_types": {"type": "array", "items": {"type": "string", "enum": _enum("obligation_type")}},
        "obligation_strength": {"type": "string", "enum": _enum("obligation_strength")},
        "isic_divisions": {"type": "array", "items": {"type": "string", "enum": _enum("isic_division")}},
        "cross_sector": {"type": "boolean"},
        "country_codes": {"type": "array", "items": {"type": "string"}},
        "status": {"type": "string", "enum": [""] + _enum("status")},
        "adopted_date": {"type": "string"},
        "in_force_date": {"type": "string"},
        "applies_from_date": {"type": "string"},
        "official_ids": OFFICIAL_IDS,
        "confidence": {"type": "number"},
        "reviewer_note": {"type": "string"},
    },
}

EVENT_INSTRUCTIONS = """This record was found by FOSTBeat's API legislation tracker. Decide whether it is an in-scope instrument, or a step in the life of one (proposed, consultation, adopted, published, entered into force, applies from, compliance deadline, amended, repealed, withdrawn, guidance issued, standard published). News articles count only if they report such a step; set event_type to what the article reports. If the record is about an instrument listed under "Matched instrument", describe the change to that instrument. Set status to the instrument's status after this event, or empty if unclear. event_date is the date of the step itself (YYYY-MM-DD), which may differ from the record's publication date."""
