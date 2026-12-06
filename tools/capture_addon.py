import json
import os
import time

from mitmproxy import http

OUT = r"E:\deepseek6\tools\capture.jsonl"
SKIP_EXT = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".css", ".woff", ".woff2", ".ttf", ".ico", ".mp4", ".mp3", ".js.map")


def _short(body: bytes) -> str:
    if body is None:
        return ""
    try:
        text = body.decode("utf-8", "replace")
    except Exception:
        return "<binary %d bytes>" % len(body)
    if len(text) > 20000:
        return text[:20000] + "...<truncated>"
    return text


def _write(kind, flow):
    r = flow.request
    url = r.pretty_url
    if url.lower().endswith(SKIP_EXT):
        return
    entry = {
        "t": time.strftime("%H:%M:%S"),
        "kind": kind,
        "method": r.method,
        "url": url,
        "host": r.host,
        "req_headers": dict(r.headers),
        "req_body": _short(r.content) if r.content else "",
    }
    if flow.response is not None:
        entry["status"] = flow.response.status_code
        ct = flow.response.headers.get("content-type", "")
        entry["resp_headers"] = dict(flow.response.headers)
        if "json" in ct or "text" in ct or "javascript" in ct:
            entry["resp_body"] = _short(flow.response.content) if flow.response.content else ""
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def response(flow):
    _write("resp", flow)


def error(flow):
    pass
