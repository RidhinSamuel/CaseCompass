"""Fake OpenAI-compatible chat endpoint used only by CI (no real LLM, no API key).

The backend talks to its LLM with the OpenAI SDK, with `GEMINI_BASE_URL` pointing here, so
search can be exercised end to end without a provider key. It answers every request with a
fixed sentence with a `[1]` citation marker (the answer post-check keeps an answer only if it cites a passage, and it contains no other numbers).
"""
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        user = next((m["content"] for m in body.get("messages", []) if m["role"] == "user"), "")
        payload = {
            "id": "fake-1",
            "object": "chat.completion",
            "created": 0,
            "model": body.get("model", "fake"),
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": f"FAKE-LLM-ANSWER [1]",
                    },
                }
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802  (health probe)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"ok")


if __name__ == "__main__":
    # FAKE_LLM_HOST / FAKE_LLM_PORT let scripts/e2e.sh run it on a free local port (default 0.0.0.0:8080).
    HTTPServer(
        (os.environ.get("FAKE_LLM_HOST", "0.0.0.0"), int(os.environ.get("FAKE_LLM_PORT", "8080"))),
        Handler,
    ).serve_forever()
