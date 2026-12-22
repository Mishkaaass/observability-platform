"""Fixed, bounded Tempo lookup: only known operations, no generic proxy."""

import base64
import html
import http.client
import json
import re

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

router = APIRouter()
NAMES = {
    "orders.request": "orders",
    "inventory.request": "orders",
    "inventory.reserve": "inventory",
    "inventory.check": "inventory",
}
TRACE_ID = re.compile(r"[a-f0-9]{32}")
MAX_BYTES = 2_000_000


def identifier(value, size):
    if not isinstance(value, str):
        raise ValueError("invalid ID")
    if re.fullmatch(rf"[a-fA-F0-9]{{{size * 2}}}", value):
        return value.lower()
    raw = base64.b64decode(value, validate=True)
    if len(raw) != size:
        raise ValueError("invalid ID size")
    return raw.hex()


def attributes(values):
    return {item["key"]: item["value"] for item in values}


def normalize(payload, trace_id):
    body = payload.get("trace", payload)
    spans = []
    for group in body.get("resourceSpans", body.get("batches", [])):
        service = attributes(group["resource"]["attributes"])["service.name"][
            "stringValue"
        ]
        for scope in group.get(
            "scopeSpans", group.get("instrumentationLibrarySpans", [])
        ):
            for raw in scope["spans"]:
                name = raw["name"]
                if NAMES.get(name) != service:
                    raise ValueError("unknown operation")
                if identifier(raw["traceId"], 16) != trace_id:
                    raise ValueError("trace mismatch")
                parent = raw.get("parentSpanId")
                parent_id = identifier(parent, 8) if parent else None
                if parent_id == "0" * 16:
                    parent_id = None
                start = int(raw["startTimeUnixNano"])
                duration = int(raw["endTimeUnixNano"]) - start
                code = int(
                    attributes(raw["attributes"])["http.response.status_code"][
                        "intValue"
                    ]
                )
                if not 0 <= start <= 2**63 - 1:
                    raise ValueError("invalid span timestamp")
                if code not in (200, 503) or not 0 <= duration <= 3_600_000_000_000:
                    raise ValueError("invalid span")
                spans.append(
                    {
                        "name": name,
                        "service": service,
                        "id": identifier(raw["spanId"], 8),
                        "parent_id": parent_id,
                        "start_ns": start,
                        "duration_ms": duration / 1_000_000,
                        "http_status": code,
                        "error": raw.get("status", {}).get("code")
                        in (2, "STATUS_CODE_ERROR"),
                    }
                )
                if len(spans) > 4:
                    raise ValueError("unexpected span count")
    if len({span["id"] for span in spans}) != len(spans):
        raise ValueError("duplicate ID")
    if len({span["name"] for span in spans}) != len(spans):
        raise ValueError("duplicate operation")
    spans.sort(key=lambda span: span["start_ns"])
    return {"trace_id": trace_id, "spans": spans}


def query(trace_id):
    if not TRACE_ID.fullmatch(trace_id) or trace_id == "0" * 32:
        raise HTTPException(status_code=400, detail="invalid trace ID")
    connection = http.client.HTTPConnection("tempo", 3200, timeout=4)
    try:
        connection.request(
            "GET", "/api/traces/" + trace_id, headers={"Accept": "application/json"}
        )
        response = connection.getresponse()
        body = response.read(MAX_BYTES + 1)
        if response.status == 404:
            raise HTTPException(status_code=404, detail="trace not found")
        if response.status != 200 or len(body) > MAX_BYTES:
            raise ValueError("trace store unavailable")
        return normalize(json.loads(body), trace_id)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        http.client.HTTPException,
    ) as exc:
        raise HTTPException(status_code=503, detail="trace store unavailable") from exc
    finally:
        connection.close()


@router.get("/api/traces/{trace_id}")
def trace_data(trace_id: str):
    return query(trace_id)


@router.get("/trace/{trace_id}", response_class=HTMLResponse)
def trace_page(trace_id: str):
    data = query(trace_id)
    rows = []
    for span in data["spans"]:
        cells = [
            html.escape(span["service"]),
            html.escape(span["name"]),
            f"{span['duration_ms']:.2f}",
            str(span["http_status"]),
            html.escape(span["id"]),
            html.escape(span["parent_id"] or "root"),
        ]
        rows.append("<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>")
    count = len(data["spans"])
    return HTMLResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Trace details</title><link rel="stylesheet" href="/style.css">'
        '<main><nav><a href="/hub">Control Center</a>'
        '<a href="/hub?tab=logs">Back to logs</a>'
        "</nav><h1>Distributed trace</h1>"
        f"<p>Trace ID: {html.escape(trace_id)}</p>"
        f"<p>{count} of four expected spans received.</p>"
        "<section><table><thead><tr><th>Service</th><th>Operation</th>"
        "<th>Duration (ms)</th><th>HTTP</th><th>Span ID</th><th>Parent ID</th>"
        "</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></section>"
          "<footer><small>Developed by Moshe Bogo</small></footer></main></html>"
    )
