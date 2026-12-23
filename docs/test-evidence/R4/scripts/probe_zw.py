"""R4: T-R3-3 retest via the API. BASE=http://127.0.0.1:18801 python probe_zw.py"""
import os, sys, httpx, uuid
B = os.environ.get("BASE", "http://127.0.0.1:18801")
c = httpx.Client(base_url=B, headers={"Origin": "http://localhost:5173"})
em = f"r4zw{uuid.uuid4().hex[:8]}@example.com"
r = c.post("/api/auth/register", json={"full_name": "R4", "email": em, "password": "Sup3r-secret-pass!"}); print("register", r.status_code)
r = c.post("/api/auth/login", data={"username": em, "password": "Sup3r-secret-pass!"}); print("login", r.status_code)
cases = {
 "zwsp": "\u200b" * 20, "feff": "\ufeff" * 5, "zwj": "\u200d\u200d", "softhyphen": "\u00ad" * 4,
 "mixed_ws_zw": " \t\u200b\n\u200c\u2060 ", "wordjoiner": "\u2060" * 3, "lrm": "\u200e\u200f", "bidi": "\u202a\u202c",
 "arabic_mark": "\u061c", "tag_chars": "\U000e0041\U000e0042", "invis_math": "\u2061\u2062\u2063\u2064",
 "hangul_filler": "\u3164", "braille_blank": "\u2800", "variation": "\ufe0f", "combining_grapheme_joiner": "\u034f",
 "c1_ctrl": "\x85\x9f", "del": "\x7f", "obj_replacement": "\ufffc", "private_use": "\ue000\ue001", "mongolian_vs": "\u180e",
 "combining_only": "\u0301\u0302", "noncharacter": "\ufffe\uffff", "interlinear": "\ufff9\ufffa", "ctrl_plus_zw": "\x01\u200b",
 "nbsp": "\u00a0\u00a0", "ideographic_space": "\u3000",
 "control_only": "\x01\x02\x03", "nul": "\x00",
 "ZW_then_letter (should 201)": "\u200bHello", "plain (should 201)": "Hello world",
 "digit_only (should 201)": "12345", "punct_only (?)": "...", "emoji (?)": "\U0001F600",
}
for k, v in cases.items():
    r = c.post("/api/documents", json={"title": "t " + k[:20], "case_id": "R4-ZW", "raw_text": v})
    print(f"{k:34} -> {r.status_code} {r.text[:110] if r.status_code != 201 else ''}")
