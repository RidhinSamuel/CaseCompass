"""Tester (B1) stand-in LLM: an OpenAI-compatible chat endpoint whose answer repeats the
question it was asked, so a cached answer served for a different question is visible.
Usage: python echo_llm.py PORT [DELAY_SECONDS]
"""
import json
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DELAY = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_a):  # quiet
        pass

    def do_POST(self) -> None:  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        user = next((m["content"] for m in body.get("messages", []) if m["role"] == "user"), "")
        question = user.rsplit("Question:", 1)[-1].strip()
        passages = user.count("<passage id=")
        time.sleep(DELAY)
        text = f"Answer to the question \"{question}\" (from {passages} passages) [1]."
        data = json.dumps({
            "id": "echo", "object": "chat.completion", "created": 0, "model": "echo",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": text}}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
