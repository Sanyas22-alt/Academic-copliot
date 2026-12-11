"""SQLite storage layer: tasks, settings, focus sessions. Auto-migrates older databases."""
import sqlite3
from datetime import date
from pathlib import Path

DB_PATH = Path(__file__).parent / "academic.db"


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT DEFAULT '',
            type TEXT DEFAULT 'Assignment',
            deadline TEXT NOT NULL,          -- ISO date YYYY-MM-DD
            hours REAL DEFAULT 2,
            importance INTEGER DEFAULT 2,    -- 1 low, 2 medium, 3 high
            difficulty INTEGER DEFAULT 2,    -- 1 easy, 2 medium, 3 hard
            done INTEGER DEFAULT 0
        )""")
        # --- migration for databases created by the first version ---
        cols = {r["name"] for r in c.execute("PRAGMA table_info(tasks)")}
        if "status" not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN status TEXT DEFAULT 'todo'")
        if "done_at" not in cols:
            c.execute("ALTER TABLE tasks ADD COLUMN done_at TEXT")
        c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("INSERT OR IGNORE INTO settings VALUES ('hours_per_day', '4')")
        c.execute("""CREATE TABLE IF NOT EXISTS focus_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, task_id INTEGER, minutes REAL, day TEXT)""")


# ---------------------------------------------------------------- tasks
def add_task(title, subject, type_, deadline, hours, importance, difficulty):
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO tasks (title, subject, type, deadline, hours, importance, difficulty) "
            "VALUES (?,?,?,?,?,?,?)",
            (title, subject, type_, deadline, hours, importance, difficulty))
        return cur.lastrowid


def list_tasks(include_done=False):
    q = "SELECT * FROM tasks" + ("" if include_done else " WHERE done=0")
    with get_conn() as c:
        return [dict(r) for r in c.execute(q + " ORDER BY deadline")]


def list_done(limit=15):
    with get_conn() as c:
        return [dict(r) for r in c.execute(
            "SELECT * FROM tasks WHERE done=1 ORDER BY done_at DESC, id DESC LIMIT ?", (limit,))]


def all_done_dates():
    with get_conn() as c:
        return [r[0] for r in c.execute("SELECT done_at FROM tasks WHERE done=1 AND done_at IS NOT NULL")]


def mark_done(task_id):
    with get_conn() as c:
        c.execute("UPDATE tasks SET done=1, status='done', done_at=? WHERE id=?",
                  (date.today().isoformat(), task_id))


def set_status(task_id, status):
    """status: 'todo' | 'doing' | 'done'  (used by the Kanban board)."""
    if status == "done":
        return mark_done(task_id)
    with get_conn() as c:
        c.execute("UPDATE tasks SET done=0, status=?, done_at=NULL WHERE id=?", (status, task_id))


def delete_task(task_id):
    with get_conn() as c:
        c.execute("DELETE FROM tasks WHERE id=?", (task_id,))
        c.execute("DELETE FROM focus_sessions WHERE task_id=?", (task_id,))


def clear_tasks():
    with get_conn() as c:
        c.execute("DELETE FROM tasks")
        c.execute("DELETE FROM focus_sessions")


# ---------------------------------------------------------------- settings
def get_hours_per_day():
    with get_conn() as c:
        return float(c.execute("SELECT value FROM settings WHERE key='hours_per_day'").fetchone()[0])


def set_hours_per_day(h):
    with get_conn() as c:
        c.execute("UPDATE settings SET value=? WHERE key='hours_per_day'", (str(h),))


# ---------------------------------------------------------------- focus timer
def add_focus(task_id, minutes):
    with get_conn() as c:
        c.execute("INSERT INTO focus_sessions (task_id, minutes, day) VALUES (?,?,?)",
                  (task_id, minutes, date.today().isoformat()))


def focus_minutes(today_only=True):
    q = "SELECT COALESCE(SUM(minutes),0) FROM focus_sessions"
    args = ()
    if today_only:
        q += " WHERE day=?"
        args = (date.today().isoformat(),)
    with get_conn() as c:
        return round(c.execute(q, args).fetchone()[0], 1)
