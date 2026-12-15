import base64
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

import psycopg2
from fastapi import Cookie, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

DB = dict(
    host="localhost",
    port=5432,
    dbname="guitar_school",
    user="postgres",
    password=os.getenv("PGPASSWORD", "1702"),
)
SECRET = os.getenv("APP_SECRET_KEY", "dev-secret-key")
COOKIE = "guitar_session"

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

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


def get_user_progress_stats(user_id: int) -> dict:
    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM lessons")
        total_lessons = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM lesson_progress WHERE user_id = %s", (user_id,))
        completed_lessons = cur.fetchone()[0]
    return {"completed_lessons": completed_lessons, "total_lessons": total_lessons}


def get_courses_with_counts(user_id: int | None = None) -> list[dict]:
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                c.id,
                c.slug,
                c.title,
                c.level,
                c.description,
                COUNT(l.id) AS total_lessons,
                COUNT(lp.lesson_id) FILTER (WHERE %s IS NOT NULL) AS completed_lessons,
                MIN(l.id) AS first_lesson_id
            FROM courses c
            LEFT JOIN lessons l ON l.course_id = c.id
            LEFT JOIN lesson_progress lp
                ON lp.lesson_id = l.id AND lp.user_id = %s
            GROUP BY c.id
            ORDER BY c.sort_order, c.id
            """,
            (user_id, user_id),
        )
        rows = cur.fetchall()
    return [
        {
            "id": r[0],
            "slug": r[1],
            "title": r[2],
            "level": r[3],
            "description": r[4],
            "total_lessons": r[5],
            "completed_lessons": r[6],
            "first_lesson_id": r[7],
        }
        for r in rows
    ]


def get_course_detail(course_id: int, user_id: int | None = None) -> tuple[dict | None, list[dict]]:
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT id, slug, title, level, description FROM courses WHERE id = %s",
            (course_id,),
        )
        c_row = cur.fetchone()
        if not c_row:
            return None, []

        cur.execute(
            """
            SELECT
                l.id,
                l.lesson_number,
                l.title,
                l.summary,
                (lp.lesson_id IS NOT NULL) AS completed
            FROM lessons l
            LEFT JOIN lesson_progress lp
                ON lp.lesson_id = l.id AND lp.user_id = %s
            WHERE l.course_id = %s
            ORDER BY l.lesson_number, l.id
            """,
            (user_id, course_id),
        )
        l_rows = cur.fetchall()

    course = {
        "id": c_row[0],
        "slug": c_row[1],
        "title": c_row[2],
        "level": c_row[3],
        "description": c_row[4],
    }
    lessons = [
        {
            "id": r[0],
            "lesson_number": r[1],
            "title": r[2],
            "summary": r[3],
            "completed": bool(r[4]),
        }
        for r in l_rows
    ]
    return course, lessons


def get_lesson_detail(lesson_id: int, user_id: int | None = None) -> dict | None:
    with db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                l.id,
                l.course_id,
                c.title AS course_title,
                l.lesson_number,
                l.title,
                l.summary,
                l.content,
                l.practice_tip,
                (lp.lesson_id IS NOT NULL) AS completed
            FROM lessons l
            JOIN courses c ON c.id = l.course_id
            LEFT JOIN lesson_progress lp
                ON lp.lesson_id = l.id AND lp.user_id = %s
            WHERE l.id = %s
            """,
            (user_id, lesson_id),
        )
        row = cur.fetchone()
        if not row:
            return None

        cur.execute(
            """
            SELECT id FROM lessons
            WHERE course_id = %s AND lesson_number < %s
            ORDER BY lesson_number DESC LIMIT 1
            """,
            (row[1], row[3]),
        )
        prev_row = cur.fetchone()

        cur.execute(
            """
            SELECT id FROM lessons
            WHERE course_id = %s AND lesson_number > %s
            ORDER BY lesson_number ASC LIMIT 1
            """,
            (row[1], row[3]),
        )
        next_row = cur.fetchone()

    return {
        "id": row[0],
        "course_id": row[1],
        "course_title": row[2],
        "lesson_number": row[3],
        "title": row[4],
        "summary": row[5],
        "content": row[6],
        "practice_tip": row[7],
        "completed": bool(row[8]),
        "prev_id": prev_row[0] if prev_row else None,
        "next_id": next_row[0] if next_row else None,
    }


def get_library_items(q: str = "", item_type: str = "") -> list[dict]:
    clauses = []
    params: list = []

    if item_type in ("chord", "tab"):
        clauses.append("item_type = %s")
        params.append(item_type)

    if q.strip():
        clauses.append("(title ILIKE %s OR notation ILIKE %s OR notes ILIKE %s)")
        pattern = f"%{q.strip()}%"
        params.extend([pattern, pattern, pattern])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"""
        SELECT id, title, item_type, difficulty, tuning, notation, notes
        FROM chords_and_tabs
        {where_sql}
        ORDER BY item_type, id
    """

    with db() as conn, conn.cursor() as cur:
        cur.execute(query, tuple(params))
        rows = cur.fetchall()

    return [
        {
            "id": r[0],
            "title": r[1],
            "item_type": r[2],
            "difficulty": r[3],
            "tuning": r[4],
            "notation": r[5],
            "notes": r[6],
        }
        for r in rows
    ]


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    if uid and get_user(uid):
        return RedirectResponse("/cabinet", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"msg": msg},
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
def cabinet(
    request: Request,
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    if not user:
        return RedirectResponse("/?msg=Please+log+in+first", status_code=303)

    stats = get_user_progress_stats(user["id"])
    return templates.TemplateResponse(
        request=request,
        name="cabinet.html",
        context={"user": user, "stats": stats, "msg": msg},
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


@app.get("/courses", response_class=HTMLResponse)
def courses_page(
    request: Request,
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    courses = get_courses_with_counts(user["id"] if user else None)
    return templates.TemplateResponse(
        request=request,
        name="courses.html",
        context={"user": user, "courses": courses, "selected_course": None, "lessons": [], "msg": msg},
    )


@app.get("/courses/{course_id}", response_class=HTMLResponse)
def course_detail_page(
    course_id: int,
    request: Request,
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    courses = get_courses_with_counts(user["id"] if user else None)
    selected_course, lessons = get_course_detail(course_id, user["id"] if user else None)
    if not selected_course:
        return RedirectResponse("/courses?msg=Course+not+found", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="courses.html",
        context={
            "user": user,
            "courses": courses,
            "selected_course": selected_course,
            "lessons": lessons,
            "msg": msg,
        },
    )


@app.get("/lessons/{lesson_id}", response_class=HTMLResponse)
def lesson_page(
    lesson_id: int,
    request: Request,
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    lesson = get_lesson_detail(lesson_id, user["id"] if user else None)
    if not lesson:
        return RedirectResponse("/courses?msg=Lesson+not+found", status_code=303)

    return templates.TemplateResponse(
        request=request,
        name="lesson.html",
        context={"user": user, "lesson": lesson, "msg": msg},
    )


@app.post("/lessons/{lesson_id}/complete")
def complete_lesson(
    lesson_id: int,
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    if not user:
        return RedirectResponse("/?msg=Please+log+in+to+save+progress", status_code=303)

    with db() as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM lessons WHERE id = %s", (lesson_id,))
        if not cur.fetchone():
            return RedirectResponse("/courses?msg=Lesson+not+found", status_code=303)

        cur.execute(
            """
            INSERT INTO lesson_progress (user_id, lesson_id)
            VALUES (%s, %s)
            ON CONFLICT (user_id, lesson_id) DO NOTHING
            """,
            (user["id"], lesson_id),
        )
    return RedirectResponse(f"/lessons/{lesson_id}?msg=Lesson+marked+completed", status_code=303)


@app.get("/library", response_class=HTMLResponse)
def library_page(
    request: Request,
    q: str = "",
    item_type: str = "",
    msg: str = "",
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    user = get_user(uid) if uid else None
    items = get_library_items(q=q, item_type=item_type)
    return templates.TemplateResponse(
        request=request,
        name="library.html",
        context={
            "user": user,
            "items": items,
            "q": q,
            "item_type": item_type,
            "msg": msg,
        },
    )


@app.post("/library")
def create_library_item(
    title: str = Form(...),
    item_type: str = Form(...),
    difficulty: str = Form("Beginner"),
    tuning: str = Form("Standard (E A D G B E)"),
    notation: str = Form(...),
    notes: str = Form(""),
    guitar_session: str | None = Cookie(default=None),
):
    uid = read_id(guitar_session)
    if not uid or not get_user(uid):
        return RedirectResponse("/?msg=Please+log+in+to+add+chords+or+tabs", status_code=303)

    if item_type not in ("chord", "tab"):
        return RedirectResponse("/library?msg=Invalid+type", status_code=303)
    if not title.strip() or not notation.strip():
        return RedirectResponse("/library?msg=Title+and+notation+are+required", status_code=303)

    with db() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO chords_and_tabs (title, item_type, difficulty, tuning, notation, notes)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                title.strip(),
                item_type,
                difficulty.strip() or "Beginner",
                tuning.strip() or "Standard (E A D G B E)",
                notation.strip(),
                notes.strip(),
            ),
        )
    return RedirectResponse("/library?msg=Added+to+library", status_code=303)


@app.get("/logout")
def logout():
    response = RedirectResponse("/?msg=Logged+out", status_code=303)
    response.delete_cookie(COOKIE)
    return response
