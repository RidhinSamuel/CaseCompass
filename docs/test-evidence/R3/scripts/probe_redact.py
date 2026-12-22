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
leaks = []
for k, v in cases.items():
    out = redact_secrets(v)
    leak = SEC in out
    print(f"{k:20} {'LEAK ' if leak else 'masked'} {out[:90]!r}")
    if leak: leaks.append(k)
print("LEAKS:", leaks)
