from app.core.logging import redact_secrets
S="Zx9-LEAKME-7"
cases=[
 f"password={S}", f"password: {S}", f'"password": "{S}"', f"{{'password': '{S}'}}", f'password="{S}"', f"password='{S}'",
 f'password = "{S}"', f"Authorization: Bearer {S}", f"Authorization: Token {S}", f"Authorization: {S}", f"X-API-Key: {S}",
 f"x-goog-api-key: {S}", f"https://h/v1?key={S}", f"https://h/v1?api_key={S}&x=1", f"https://u:{S}@h/db",
 f"redis://:{S}@h:6379/0", f"amqp://guest:{S}@h/", f"Cookie: refresh_token={S}; other=1", f"Set-Cookie: access={S}; HttpOnly",
 f"JWT_SECRET_KEY={S}", f"client_secret={S}", f"credentials={S}", f"private_key={S}", f"pwd={S}", f"session_id={S}",
 f"validation error: input_value={{'email': 'a@b.c', 'password': '{S}'}}", f'{{"password":"{S}"}}', f"PASSWORD={S}",
 f"passphrase={S}", f"apikey={S}", f"api key: {S}", f"bearer={S}", f"token = {S}", f"auth={S}",
]
leaks=[c for c in cases if S in redact_secrets(c)]
print("leaks", len(leaks), "of", len(cases))
for c in leaks: print("  LEAK:", c.replace(S,"<S>"), "->", redact_secrets(c).replace(S,"<S>"))
