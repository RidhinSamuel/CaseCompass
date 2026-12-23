from app.core.logging import redact_secrets
SEC = "S3cr3tVALUE9"
cases = {
 "kv": f"password={SEC}", "dq": f'password="{SEC}"', "sq": f"password='{SEC}'", "dq_space": f'password="{SEC} two words"',
 "dict": f"{{'password': '{SEC}'}}", "dict_dq": f'{{"password": "{SEC}"}}', "json_nospace": f'{{"api_key":"{SEC}"}}',
 "redis_empty_user": f"redis://:{SEC}@host:6379/0", "url_user": f"postgresql://u:{SEC}@h/db", "amqp": f"amqp://guest:{SEC}@h:5672/",
 "auth_token": f"Authorization: Token {SEC}", "auth_bearer": f"Authorization: Bearer {SEC}", "auth_basic": f"authorization: Basic {SEC}==",
 "auth_digest": f'Authorization: Digest username="bob", response="{SEC}"', "auth_raw": f"Authorization: {SEC}",
 "key_query": f"GET /v1/models?key={SEC}&alt=json", "key_amp": f"https://x/y?a=1&key={SEC}", "x-goog": f"x-goog-api-key: {SEC}",
 "cookie": f"Cookie: session={SEC}; other=1", "set-cookie": f"Set-Cookie: refresh_token={SEC}; HttpOnly",
 "env": f"GEMINI_API_KEY={SEC}", "env_colon": f"JWT_SECRET_KEY: {SEC}", "clientsecret": f"client_secret={SEC}",
 "quote_inside": f'password="ab\\"{SEC}"', "pydantic": f"input_value='{SEC}', input_type=str  (password)",
 "bearer_lower": f"bearer {SEC}", "tuple": f"('password', '{SEC}')", "dict_token_nested": f"{{'auth': {{'token': '{SEC}'}}}}",
 "json_key_secret_key": f'{{"secret_key": "{SEC}"}}', "hf": f"HF_TOKEN={SEC}", "x-api-key": f"X-Api-Key: {SEC}", "apikeyhdr": f"apikey: {SEC}",
 "newline_val": f"password=\n{SEC}", "unicode": f"pass\u0077ord=\u201c{SEC}\u201d", "privatekey": f"private_key={SEC}",
 "bearer_in_json": f'{{"Authorization": "Bearer {SEC}"}}',
}
JWT = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJib2IifQ.S3cr3tVALUE9sig"
cases.update({
 "cookie_both": f"Cookie: cc_access={JWT}; cc_refresh={SEC}",
 "cookie_refresh_last": f"Cookie: theme=dark; cc_refresh={SEC}",
 "setcookie_refresh": f"Set-Cookie: cc_refresh={SEC}; Path=/api/auth; HttpOnly; Secure; SameSite=Lax",
 "setcookie_access": f"Set-Cookie: cc_access={SEC}; Max-Age=900; Path=/",
 "dict_cc": f"{{'cc_access': '{SEC}', 'cc_refresh': '{SEC}'}}",
 "cookiejar": f"<Cookie cc_refresh={SEC} for localhost.local/>",
 "digest_multi": f'Authorization: Digest username="bob",\n realm="x", response="{SEC}"',
 "digest_lower": f'authorization:digest username="bob", response="{SEC}"',
 "private_key_pem": f"private_key: {SEC}", "PrivateKey": f"PRIVATE-KEY={SEC}",
 "tuple_dq": f'("password", "{SEC}")', "tuple_token": f"('refresh_token', '{SEC}')", "tuple_cc": f"('cc_refresh', '{SEC}')",
 "tuple_list": f"[('user','bob'), ('api_key', '{SEC}')]",
 "env_cc": f"CC_REFRESH={SEC}", "urlenc_cookie": f"cc_refresh%3D{SEC}",
})
leaks = []
for k, v in cases.items():
    out = redact_secrets(v)
    leak = SEC in out
    print(f"{k:20} {'LEAK ' if leak else 'masked'} {out[:90]!r}")
    if leak: leaks.append(k)
print("LEAKS:", leaks)
