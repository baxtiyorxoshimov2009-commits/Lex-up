import os, hmac, hashlib, time, json
from urllib.parse import parse_qsl
import requests
from flask import Flask, request, jsonify, send_from_directory

BOT_TOKEN = os.environ["BOT_TOKEN"]
# Vergul bilan: @kanal1,@kanal2   (bot har bir kanalda ADMIN bo‘lishi shart)
CHANNELS = [c.strip() for c in os.environ.get("CHANNELS", "@lex_up_academy").split(",") if c.strip()]
MAX_AGE = int(os.environ.get("MAX_AGE", "86400"))  # initData yaroqlilik muddati, soniya

app = Flask(__name__, static_folder=None)
HERE = os.path.dirname(os.path.abspath(__file__))


def verify_init_data(init_data: str):
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    got = pairs.pop("hash", None)
    if not got:
        return None
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calc = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calc, got):
        return None
    if time.time() - int(pairs.get("auth_date", "0")) > MAX_AGE:
        return None
    return json.loads(pairs["user"])


def is_member(user_id: int, chat: str) -> bool:
    try:
        r = requests.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/getChatMember",
            params={"chat_id": chat, "user_id": user_id},
            timeout=8,
        ).json()
    except requests.RequestException:
        return False
    if not r.get("ok"):
        return False
    m = r["result"]
    return m["status"] in ("creator", "administrator", "member") or (
        m["status"] == "restricted" and m.get("is_member")
    )


@app.post("/api/check")
def check():
    data = request.get_json(silent=True) or {}
    user = verify_init_data(data.get("initData", ""))
    if not user:
        return jsonify(ok=False, reason="bad_auth"), 401
    missing = [c for c in CHANNELS if not is_member(user["id"], c)]
    if missing:
        return jsonify(
            ok=False,
            reason="not_subscribed",
            channels=[{"name": c, "url": "https://t.me/" + c.lstrip("@")} for c in missing],
        )
    return jsonify(ok=True)


def find_page():
    # index.html bo‘lmasa, papkadagi birinchi .html faylni oladi (masalan "index (3).html")
    if os.path.exists(os.path.join(HERE, "index.html")):
        return "index.html"
    for f in sorted(os.listdir(HERE)):
        if f.lower().endswith(".html"):
            return f
    return "index.html"


@app.get("/")
def index():
    return send_from_directory(HERE, find_page())


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000)
