"""Reusable n8n node builders.

Nothing here names a particular tracker, so the roadmap change that moves the moratorium
tracker to Claude can lift this file into a shared folder unchanged.
"""
import json
import uuid

CLAUDE_URL = "https://api.anthropic.com/v1/messages"
CLAUDE_VERSION = "2026-10-21"   # anthropic-version header for raw HTTP (no sampling parameters on this version)


def nid():
    return str(uuid.uuid4())


def doc(url):
    """Google Sheets document reference by URL."""
    return {"__rl": True, "mode": "url", "value": url}


def tab(name):
    return {"__rl": True, "mode": "name", "value": name}


def code(name, js, pos, **extra):
    """Code node (JavaScript, run once for all items)."""
    return {"parameters": {"jsCode": js}, "id": nid(), "name": name, "type": "n8n-nodes-base.code",
            "typeVersion": 2, "position": pos, **extra}


RETRY = {"retryOnFail": True, "maxTries": 3, "waitBetweenTries": 5000}


def sheet_read(name, sheet_url, tab_name, pos):
    """Read every row of a tab once (rows carry n8n's row_number)."""
    return {"parameters": {"documentId": doc(sheet_url), "sheetName": tab(tab_name), "options": {}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.5,
            "position": pos, "executeOnce": True, "alwaysOutputData": True, **RETRY}


def _match_schema(columns, match_on):
    field = lambda c, m: {"id": c, "displayName": c, "required": False, "defaultMatch": False, "display": True,
                          "type": "string", "canBeUsedToMatch": m, "readOnly": c == "row_number", "removed": False}
    return [field(match_on, True)] + [field(c, False) for c in columns if c != match_on]


def sheet_append(name, sheet_url, tab_name, pos):
    """Append rows, mapping item fields to columns of the same name."""
    return {"parameters": {"operation": "append", "documentId": doc(sheet_url), "sheetName": tab(tab_name),
                           "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []},
                           "options": {}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.5, "position": pos, **RETRY}


def sheet_update(name, sheet_url, tab_name, columns, pos, match_on="row_number"):
    """Update rows matched on row_number, writing only the fields each item carries."""
    return {"parameters": {"operation": "update", "documentId": doc(sheet_url), "sheetName": tab(tab_name),
                           "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [match_on],
                                       "schema": _match_schema(columns, match_on)}, "options": {}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.5, "position": pos, **RETRY}


def http_text(name, pos, params, **extra):
    """HTTP request whose response is kept as text (data field), never failing the run.

    Text responses keep one output item per request, so responses pair with their requests by position.
    """
    options = params.setdefault("options", {})
    options.setdefault("response", {"response": {"neverError": True, "responseFormat": "text"}})
    options.setdefault("timeout", 60000)
    return {"parameters": params, "id": nid(), "name": name, "type": "n8n-nodes-base.httpRequest",
            "typeVersion": 4.2, "position": pos, "onError": "continueRegularOutput", "alwaysOutputData": True, **extra}


def claude_messages(name, pos, body_expr, interval_ms=1500):
    """POST to the Claude Messages API with a Header Auth credential (Name: x-api-key).

    body_expr is an n8n expression returning the JSON request body as a string. Items with _none
    (nothing to classify) go to the models list instead, which costs nothing. The API's own error
    body is kept (neverError), so retries are a separate step: see RETRY_5XX_JS.
    """
    url = "={{ $json._none ? 'https://api.anthropic.com/v1/models' : '" + CLAUDE_URL + "' }}"
    return {"parameters": {
                "method": "={{ $json._none ? 'GET' : 'POST' }}", "url": url,
                "authentication": "genericCredentialType", "genericAuthType": "httpHeaderAuth",
                "sendHeaders": True, "headerParameters": {"parameters": [
                    {"name": "anthropic-version", "value": CLAUDE_VERSION},
                    {"name": "content-type", "value": "application/json"}]},
                "sendBody": True, "specifyBody": "json", "jsonBody": body_expr,
                "options": {"batching": {"batch": {"batchSize": 1, "batchInterval": interval_ms}}, "timeout": 120000,
                            "response": {"response": {"neverError": True, "responseFormat": "json"}}}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.2, "position": pos,
            "onError": "continueRegularOutput", "alwaysOutputData": True,
            "retryOnFail": True, "maxTries": 2, "waitBetweenTries": 5000}


def retry_5xx_js(candidates_node, answers_node):
    """Code: pick the calls that failed with a server error (5xx, 529 overloaded) for one more try."""
    return f"""// The API's own error bodies are kept, so n8n's built-in retry never fires. Calls that failed with a
// server error (5xx, including 529 "overloaded") are sent once more, after a pause.
const cands = $('{candidates_node}').all().map(i => i.json);
const out = [];
$('{answers_node}').all().forEach((a, idx) => {{
  const j = a.json || {{}};
  // Claude API errors arrive as {{ type: 'error', error: {{ type: 'overloaded_error' | 'api_error' | ... }} }};
  // n8n's own network errors carry a numeric code.
  const apiType = j.type === 'error' && j.error ? j.error.type : '';
  const httpCode = Number((j.error && (j.error.httpCode || j.error.code)) || 0);
  const serverError = ['overloaded_error', 'api_error'].includes(apiType) || httpCode >= 500;
  if (cands[idx] && !cands[idx]._none && serverError) out.push({{ json: {{ idx, requestBody: cands[idx].requestBody }} }});
}});
return out.length ? out : [{{ json: {{ _none: true }} }}];"""


def gmail(name, pos, to_expr):
    return {"parameters": {"sendTo": to_expr, "subject": "={{ $json.subject }}", "emailType": "html",
                           "message": "={{ $json.html }}", "options": {"appendAttribution": False}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.gmail", "typeVersion": 2.1, "position": pos}


def schedule(name, pos, every_days, hour):
    return {"parameters": {"rule": {"interval": [{"field": "days", "daysInterval": every_days,
                                                  "triggerAtHour": hour, "triggerAtMinute": 0}]}},
            "id": nid(), "name": name, "type": "n8n-nodes-base.scheduleTrigger", "typeVersion": 1.2, "position": pos}


def sticky(name, text, pos, width=640, height=560):
    return {"parameters": {"content": text, "height": height, "width": width, "color": 6},
            "id": nid(), "name": name, "type": "n8n-nodes-base.stickyNote", "typeVersion": 1, "position": pos}


def link(*targets):
    return {"main": [[{"node": t, "type": "main", "index": 0} for t in targets]]}


def workflow(name, nodes, chain, branches, timezone="Europe/Madrid"):
    """Assemble nodes and connections; branches maps a node to the nodes it feeds, run top to bottom."""
    connections = {a: link(b) for a, b in zip(chain, chain[1:])}
    connections.update({a: link(*bs) for a, bs in branches.items()})
    names = {n["name"] for n in nodes}
    for a, c in connections.items():
        for t in c["main"][0]:
            assert a in names and t["node"] in names, f"connection {a} -> {t['node']} names a missing node"
    return {"name": name, "nodes": nodes, "connections": connections, "active": False,
            "settings": {"executionOrder": "v1", "timezone": timezone}, "pinData": {}, "meta": {}}


if __name__ == "__main__":
    # Unit check: every builder produces a well-formed node.
    built = [code("C", "return [];", [0, 0]), sheet_read("R", "https://docs.google.com/x", "T", [0, 0]),
             sheet_append("A", "https://docs.google.com/x", "T", [0, 0]),
             sheet_update("U", "https://docs.google.com/x", "T", ["a", "b"], [0, 0]),
             http_text("H", [0, 0], {"url": "={{ $json.url }}"}), claude_messages("M", [0, 0], "={{ $json.requestBody }}"),
             gmail("G", [0, 0], "=x"), schedule("S", [0, 0], 2, 8), sticky("N", "hi", [0, 0])]
    for n in built:
        assert {"id", "name", "type", "typeVersion", "position", "parameters"} <= set(n), n["name"]
    u = built[3]["parameters"]["columns"]
    assert u["matchingColumns"] == ["row_number"] and u["schema"][0]["id"] == "row_number"
    m = built[5]["parameters"]["headerParameters"]["parameters"]
    assert {"name": "anthropic-version", "value": CLAUDE_VERSION} in m
    js = retry_5xx_js("Cands", "Answers")
    compile_check = js.count("{") == js.count("}")
    assert compile_check
    wf = workflow("t", built, ["S", "C"], {"C": ["R", "A"]})
    json.dumps(wf)
    print(f"ok - {len(built)} node builders produce well-formed nodes; workflow assembles; retry code built")
