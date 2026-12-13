"""A localhost relay that removes the request fields a capped gateway refuses, and changes nothing else.

OpenHands pins a `prompt_cache_key` to every conversation and has no setting to leave it out. A gateway
that holds a spend cap refuses a field it cannot price, so without this relay that tool cannot be
measured against one at all. The relay drops exactly the fields in DROPPED, forwards the body, the
status and the stream as they are, and is published in the protocol because it is part of what was run.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DROPPED = ("prompt_cache_key", "prompt_cache_retention")


def strip(body: bytes) -> bytes:
    """The request body without the dropped fields. A body that is not a JSON object passes unchanged."""
    try:
        data = json.loads(body)
    except ValueError:
        return body
    if not isinstance(data, dict) or not any(k in data for k in DROPPED):
        return body
    return json.dumps({k: v for k, v in data.items() if k not in DROPPED}).encode()


def serve(upstream: str) -> tuple[ThreadingHTTPServer, str]:
    """Start the relay on a free local port. Returns the server (to shut down) and the base URL to use."""
    base = upstream.rstrip("/")

    class Relay(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = strip(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            req = urllib.request.Request(
                base + self.path.removeprefix("/v1") if self.path.startswith("/v1/") else base + self.path,
                data=body,
                method="POST",
                headers={k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")},
            )
            try:
                resp = urllib.request.urlopen(req, timeout=1800)
            except urllib.error.HTTPError as e:
                resp = e
            self.send_response(resp.status if hasattr(resp, "status") else resp.code)
            for k, v in resp.headers.items():
                if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                    self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while chunk := resp.read(4096):
                self.wfile.write(chunk)
                self.wfile.flush()

        def log_message(self, *_args: object) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Relay)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}"
