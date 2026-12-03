import base64
import hashlib
import hmac
import os
import re
import secrets
import psycopg2
from fastapi import Cookie, FastAPI, Form
from fastapi.responses import HTMLResponse, RedirectResponse

DB = dict(
    host="localhost",
    port=5432,
    dbname="guitar_school",
    user="postgres",
    password=os.getenv("PGPASSWORD", "1702"),
)
SECRET = os.getenv("APP_SECRET_KEY", "dev-secret-key")
COOKIE = "guitar_session"

app = FastAPI(title="Guitar School")


def db():
    return psycopg2.connect(**DB)


def hash_pw(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 100_000).hex()
    return f"{salt}${digest}"


def check_pw(password: str, saved: str) -> bool:
    if "$" not in saved:
        return False
    salt = saved.split("$", 1)[0]
    return hmac.compare_digest(hash_pw(password, salt), saved)


def validate(login: str, password: str, name: str) -> str | None:
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", login):
        return "Login: 3-30 characters (letters, numbers, _)"
    if len(password) < 6:
        return "Password must be at least 6 characters"
    if not name.strip():
        return "Name cannot be empty"
    return None


def sign_id(user_id: int) -> str:
    sig = hmac.new(SECRET.encode(), str(user_id).encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{user_id}.{sig}".encode()).decode()


def read_id(token: str | None) -> int | None:
    if not token:
        return None
    try:
        uid_str, sig = base64.urlsafe_b64decode(token.encode()).decode().split(".", 1)
        uid = int(uid_str)
        expected = hmac.new(SECRET.encode(), uid_str.encode(), hashlib.sha256).hexdigest()
        return uid if hmac.compare_digest(sig, expected) else None
    except Exception:
        return None


def get_user(user_id: int) -> dict | None:
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, login, name, to_char(created_at, 'DD.MM.YYYY') FROM users WHERE id = %s",
            (user_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {"id": row[0], "login": row[1], "name": row[2], "created_at": row[3]}


def render_page(title: str, body: str, msg: str = "") -> HTMLResponse:
    alert = f"<div class='alert'>{msg}</div>" if msg else ""
    return HTMLResponse(f"""
    <!doctype html>
    <html lang="en">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>{title}</title>
        <style>
            body {{
                font-family: system-ui, -apple-system, sans-serif;
                background: #111318;
                color: #f3f4f6;
                max-width: 720px;
                margin: 40px auto;
                padding: 0 20px;
                line-height: 1.5;
            }}
            .card {{
                background: #1b1f27;
                border: 1px solid #2b313d;
                border-radius: 12px;
                padding: 22px;
                margin-bottom: 18px;
            }}
            .grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
                gap: 18px;
            }}
            h1, h2 {{ margin-top: 0; }}
            input, button {{
                display: block;
                width: 100%;
                box-sizing: border-box;
                padding: 10px 12px;
                margin: 8px 0 14px;
                border-radius: 8px;
                font-size: 14px;
            }}
            input {{
                background: #111318;
                border: 1px solid #2b313d;
                color: #f3f4f6;
            }}
            button {{
                background: #f59e0b;
                border: none;
                color: #111318;
                font-weight: 700;
                cursor: pointer;
                margin-bottom: 0;
            }}
            .alert {{
                background: rgba(245, 158, 11, 0.15);
                border: 1px solid rgba(245, 158, 11, 0.4);
                color: #fcd34d;
                padding: 12px 16px;
                border-radius: 8px;
                margin-bottom: 18px;
            }}
            .muted {{ color: #9ca3af; }}
            a {{ color: #f59e0b; text-decoration: none; }}
        </style>
    </head>
    <body>
        {alert}
        {body}
    </body>
    </html>
    """)


@app.get("/", response_class=HTMLResponse)
def index(msg: str = "", guitar_session: str | None = Cookie(default=None)):
    uid = read_id(guitar_session)
    if uid and get_user(uid):
        return RedirectResponse("/cabinet", status_code=303)

    return render_page(
        "Guitar School — Login & Registration",
        """
        <div class="card">
            <h1>Guitar Learning Platform</h1>
            <p class="muted">Create an account or log in to access your personal cabinet.</p>
        </div>
        <div class="grid">
            <div class="card">
                <h2>Register</h2>
                <form method="post" action="/register">
                    <input name="login" placeholder="Login (letters, numbers, _)" required>
                    <input name="name" placeholder="Display name" required>
                    <input type="password" name="password" placeholder="Password (min 6 chars)" required>
                    <input type="password" name="password2" placeholder="Confirm password" required>
                    <button type="submit">Create Account</button>
                </form>
            </div>
            <div class="card">
                <h2>Log In</h2>
                <form method="post" action="/login">
                    <input name="login" placeholder="Login" required>
                    <input type="password" name="password" placeholder="Password" required>
                    <button type="submit">Enter Cabinet</button>
                </form>
            </div>
        </div>
        """,
        msg,
    )


@app.post("/register")
def register(
    login: str = Form(...),
    name: str = Form(...),
    password: str = Form(...),
    password2: str = Form(...),
):
    login = login.strip()
    if password != password2:
        return RedirectResponse("/?msg=Passwords+do+not+match", status_code=303)

    error = validate(login, password, name)
    if error:
        return RedirectResponse(f"/?msg={error.replace(' ', '+')}", status_code=303)

    try:
        with db() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (login, password_hash, name) VALUES (%s, %s, %s)",
                (login, hash_pw(password), name.strip()),
            )
        return RedirectResponse("/?msg=Account+created.+Please+log+in.", status_code=303)
    except psycopg2.errors.UniqueViolation:
        return RedirectResponse("/?msg=Login+is+already+taken", status_code=303)


@app.post("/login")
def login(login: str = Form(...), password: str = Form(...)):
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, password_hash FROM users WHERE login = %s", (login.strip(),))
        row = cur.fetchone()

    if not row or not check_pw(password, row[1]):
        return RedirectResponse("/?msg=Invalid+login+or+password", status_code=303)

    response = RedirectResponse("/cabinet", status_code=303)
    response.set_cookie(COOKIE, sign_id(row[0]), httponly=True, samesite="lax")
    return response


@app.get("/cabinet", response_class=HTMLResponse)
def cabinet(msg: str = "", guitar_session: str | None = Cookie(default=None)):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    if not user:
        return RedirectResponse("/?msg=Please+log+in+first", status_code=303)

    return render_page(
        "Personal Cabinet",
        f"""
        <div class="card">
            <h1>Hello, {user["name"]}!</h1>
            <p class="muted">
                Login: @{user["login"]} &bull; Joined: {user["created_at"]} &bull;
                <a href="/logout">Log out</a>
            </p>
        </div>
        <div class="card">
            <h2>Update Display Name</h2>
            <form method="post" action="/cabinet/name">
                <input name="name" value="{user["name"]}" required>
                <button type="submit">Save Changes</button>
            </form>
        </div>
        """,
        msg,
    )


@app.post("/cabinet/name")
def update_name(name: str = Form(...), guitar_session: str | None = Cookie(default=None)):
    uid = read_id(guitar_session)
    if not uid:
        return RedirectResponse("/?msg=Please+log+in+first", status_code=303)
    if not name.strip():
        return RedirectResponse("/cabinet?msg=Name+cannot+be+empty", status_code=303)

    with db() as conn, conn.cursor() as cur:
        cur.execute("UPDATE users SET name = %s WHERE id = %s", (name.strip(), uid))
    return RedirectResponse("/cabinet?msg=Name+updated", status_code=303)


@app.get("/logout")
def logout():
    response = RedirectResponse("/?msg=Logged+out", status_code=303)
    response.delete_cookie(COOKIE)
    return response