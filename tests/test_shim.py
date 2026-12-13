import json
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from bakeoff import shim


def test_the_cache_fields_are_dropped_and_every_other_field_is_kept():
    body = json.dumps({"model": "m", "messages": [], "prompt_cache_key": "k", "prompt_cache_retention": "24h", "n": 1})
    assert json.loads(shim.strip(body.encode())) == {"model": "m", "messages": [], "n": 1}


def test_a_body_without_those_fields_passes_byte_for_byte():
    body = b'{"model":  "m"}'
    assert shim.strip(body) == body


def test_a_body_that_is_not_json_passes_unchanged():
    assert shim.strip(b"not json") == b"not json"


def test_the_relay_forwards_the_stripped_body_the_path_and_the_key_and_returns_the_answer_and_status():
    seen = {}

    class Upstream(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["path"], seen["auth"] = self.path, self.headers.get("Authorization")
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(418)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"answer": 1}')

        def log_message(self, *_a):
            pass

    up = HTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=up.serve_forever, daemon=True).start()
    relay, url = shim.serve(f"http://127.0.0.1:{up.server_address[1]}/v1/gateway")
    try:
        req = urllib.request.Request(
            url + "/v1/chat/completions",
            data=json.dumps({"model": "m", "prompt_cache_key": "k"}).encode(),
            headers={"Authorization": "Bearer sekret", "Content-Type": "application/json"},
        )
        try:
            urllib.request.urlopen(req)
        except urllib.error.HTTPError as e:
            assert e.code == 418 and json.loads(e.read()) == {"answer": 1}
        else:
            raise AssertionError("the upstream's status must reach the caller")
    finally:
        relay.shutdown()
        up.shutdown()
    assert seen == {"path": "/v1/gateway/chat/completions", "auth": "Bearer sekret", "body": {"model": "m"}}
