"""Single administrator, persistent second factor and per-process browser sessions."""
import base64
import hashlib
import io
import secrets
import time
from urllib.parse import parse_qs

import pyotp
import qrcode
import sqlalchemy as sa
from cryptography.fernet import Fernet, InvalidToken
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from app.db.connection import database

COOKIE = "__Host-marginx"
TTL = 8 * 3600
# Separate from the analytics schema. Only hosted startup provisions this singleton.
DDL = """CREATE TABLE IF NOT EXISTS marginx_admin (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    seed bytea NOT NULL, last_step bigint NOT NULL, recovery text[] NOT NULL
)"""


def digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def page(message="", setup="", status=401):
    fields = setup or """
    <label>Administrator password<input type="password" name="password"
    autocomplete="current-password" required></label>
    <label>Authenticator or recovery code<input name="code" autocomplete="one-time-code"
    placeholder="Leave blank for first setup"></label>"""
    return HTMLResponse(f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>MarginX | Administrator</title>
    <style>body{{background:#f3f6f9;color:#18334b;font:16px/1.5 system-ui}}
    main{{max-width:400px;margin:6vh auto;background:white;border-radius:16px;padding:2rem}}
    label,input,button{{display:block;width:100%;box-sizing:border-box}}
    input,button{{padding:.8rem;border:1px solid #9aaaba;border-radius:7px;font:inherit;margin:.3rem 0 1rem}}
    button{{background:#07665e;color:white;cursor:pointer}}a,b{{color:#07665e}}
    img{{display:block;margin:auto;width:240px;max-width:100%}}code{{overflow-wrap:anywhere}}</style>
    <main><b>MarginX</b><h1>{'Set up two-factor access' if setup else 'Administrator'}</h1>
    <p>{message}</p><form method="post" action="/auth/login">{fields}
    <button>{'Confirm setup' if setup else 'Sign in'}</button></form>
    <a href="/demo/">View the public demo</a></main></html>""", status_code=status)


class Admin:
    def __init__(self, password):
        self.password = password.encode()
        # Render generates a high-entropy random credential. Rotation requires recovery.
        key = hashlib.sha256(b"MarginX seed v1\0" + self.password).digest()
        self.box = Fernet(base64.urlsafe_b64encode(key))
        self.sessions = {}
        self.pending = {}

    def active(self, request):
        return self.sessions.get(request.cookies.get(COOKIE), 0) > time.monotonic()

    def logout(self, request):
        self.sessions.pop(request.cookies.get(COOKIE), None)
        response = RedirectResponse("/", 303)
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite="strict")
        return response

    def enroll(self, previous):
        nonce = secrets.token_urlsafe(32)
        seed = pyotp.random_base32()
        codes = [secrets.token_hex(12) for _ in range(5)]
        self.pending[nonce] = (time.monotonic() + 600, previous, seed, list(map(digest, codes)))
        image = io.BytesIO()
        qrcode.make(pyotp.TOTP(seed).provisioning_uri("Administrator", issuer_name="MarginX"),
                    box_size=5).save(image, format="PNG")
        qr = base64.b64encode(image.getvalue()).decode()
        return page("Scan with your authenticator within 10 minutes.", f"""
        <img alt="Authenticator setup" src="data:image/png;base64,{qr}">
        Manual key <code>{seed}</code>
        <p>Save these private recovery codes offline before confirming.
        Using one replaces this factor and all codes after confirmation.</p>
        <pre>{'<br>'.join(codes)}</pre>
        <input type="hidden" name="setup" value="{nonce}">
        <label>Enter the six digits<input name="code" inputmode="numeric"
        autocomplete="one-time-code" pattern="[0-9]{{6}}" required></label>""", 200)

    def verify(self, setup, code):
        with database().begin() as conn:
            row = conn.execute(sa.text(
                "SELECT seed,last_step,recovery FROM marginx_admin FOR UPDATE"
            )).first()
            previous = bytes(row.seed) if row else None
            if setup:
                pending = self.pending.get(setup)
                if not pending or pending[0] <= time.monotonic() or pending[1] != previous:
                    return None
                _, _, seed, hashes = pending
            elif not row or digest(code) in row.recovery:
                return self.enroll(previous)
            else:
                try:
                    seed = self.box.decrypt(previous).decode()
                except InvalidToken:
                    return None
            now = int(time.time()) // 30
            otp = pyotp.TOTP(seed)
            step = next((i for i in (now, now-1, now+1)
                         if secrets.compare_digest(otp.at(i*30).encode(), code.encode())), None)
            if step is None or (not setup and step <= row.last_step):
                return None
            if setup:
                result = conn.execute(sa.text("""
                    INSERT INTO marginx_admin(seed,last_step,recovery) VALUES (:seed,:step,:codes)
                    ON CONFLICT (singleton) DO UPDATE SET seed=excluded.seed,
                        last_step=excluded.last_step,recovery=excluded.recovery
                    WHERE marginx_admin.seed=:previous
                """), dict(seed=self.box.encrypt(seed.encode()), step=step,
                           codes=hashes, previous=previous))
                return "reset" if result.rowcount else None
            conn.execute(sa.text("UPDATE marginx_admin SET last_step=:step"), dict(step=step))
            return "ok"

    @staticmethod
    async def parse_login(request):
        if request.headers.get("content-type", "").split(";")[0] != "application/x-www-form-urlencoded":
            return Response(status_code=415)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > 4096:
                return Response(status_code=413)
            body.extend(chunk)
        try:
            fields = parse_qs(body.decode(), max_num_fields=4)
        except ValueError:
            return Response(status_code=400)
        return fields

    async def login(self, fields):
        setup = fields.get("setup", [""])[0]
        code = fields.get("code", [""])[0].strip()
        password = fields.get("password", [""])[0]
        for cache in (self.sessions, self.pending):
            for key, value in list(cache.items()):
                if (value if cache is self.sessions else value[0]) <= time.monotonic():
                    del cache[key]
        result = None
        if setup or secrets.compare_digest(password.encode(), self.password):
            if len(self.pending) >= 10 and not setup:
                self.pending.pop(next(iter(self.pending)))
            result = await run_in_threadpool(self.verify, setup, code)
        if isinstance(result, Response):
            return result
        if not result:
            return page("Sign-in failed. Check your details or wait for a new code.")
        if result == "reset":
            self.pending.clear()
            self.sessions.clear()
        token = secrets.token_urlsafe(32)
        if len(self.sessions) >= 8:
            self.sessions.pop(next(iter(self.sessions)))
        self.sessions[token] = time.monotonic() + TTL
        response = RedirectResponse("/", 303)
        response.set_cookie(COOKIE, token, max_age=TTL, secure=True, httponly=True, samesite="strict")
        return response
