"""RETEST stand-in for the API: what uvicorn resolved as the client, plus the raw headers."""
import json
async def app(scope, receive, send):
    if scope["type"] != "http":
        return
    body = json.dumps({"client": scope["client"][0] if scope.get("client") else None,
                       "scheme": scope["scheme"],
                       "headers": {k.decode(): v.decode("latin-1") for k, v in scope["headers"]}}).encode()
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/json")]})
    await send({"type": "http.response.body", "body": body})
