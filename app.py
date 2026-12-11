"""AI-Powered Student Academic Copilot - Flask backend."""
from datetime import date, datetime, timedelta

from dotenv import load_dotenv
from flask import Flask, Response, jsonify, render_template, request

import database as db
from agents import (DeadlineAgent, PriorityAgent, PlannerAgent, ReminderAgent,
                    InsightAgent, ChatAgent)

load_dotenv()
app = Flask(__name__)
db.init_db()

deadline_agent, priority_agent = DeadlineAgent(), PriorityAgent()
planner_agent, reminder_agent = PlannerAgent(), ReminderAgent()
insight_agent = InsightAgent()


def dashboard():
    """Run the agent pipeline: Deadline -> Priority -> Planner -> Reminder -> Insight."""
    ranked = priority_agent.rank(deadline_agent.analyze(db.list_tasks()))
    hpd = db.get_hours_per_day()
    schedule = planner_agent.build(ranked, hpd)
    done = db.list_done()
    insights = insight_agent.analyze(ranked, schedule, hpd, done, db.all_done_dates(),
                                     db.focus_minutes(True), db.focus_minutes(False))
    return {"ranked": ranked, "done_tasks": done, "hours_per_day": hpd, "schedule": schedule,
            "reminders": reminder_agent.check(ranked), "insights": insights,
            "stats": {"pending": len(ranked),
                      "high": sum(t["priority"] == "High" for t in ranked),
                      "total_hours": sum(t["hours"] for t in ranked)}}


chat_agent = ChatAgent(dashboard)


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/dashboard")
def api_dashboard():
    return jsonify(dashboard())


@app.post("/api/tasks")
def api_add_task():
    d = request.get_json(force=True)
    if not d.get("title") or not d.get("deadline"):
        return jsonify(error="Title and deadline are required"), 400
    tid = db.add_task(d["title"].strip(), d.get("subject", "").strip(), d.get("type", "Assignment"),
                      d["deadline"], float(d.get("hours", 2)), int(d.get("importance", 2)),
                      int(d.get("difficulty", 2)))
    return jsonify(id=tid), 201


@app.post("/api/tasks/<int:tid>/done")
def api_done(tid):
    db.mark_done(tid)
    return jsonify(ok=True)


@app.post("/api/tasks/<int:tid>/status")
def api_status(tid):
    status = request.get_json(force=True).get("status")
    if status not in ("todo", "doing", "done"):
        return jsonify(error="bad status"), 400
    db.set_status(tid, status)
    return jsonify(ok=True)


@app.delete("/api/tasks/<int:tid>")
def api_delete(tid):
    db.delete_task(tid)
    return jsonify(ok=True)


@app.post("/api/settings")
def api_settings():
    h = float(request.get_json(force=True).get("hours_per_day", 4))
    db.set_hours_per_day(max(0.5, min(h, 16)))
    return jsonify(ok=True)


@app.post("/api/focus")
def api_focus():
    d = request.get_json(force=True)
    db.add_focus(d.get("task_id"), float(d.get("minutes", 25)))
    return jsonify(ok=True)


@app.post("/api/chat")
def api_chat():
    return jsonify(reply=chat_agent.reply(request.get_json(force=True).get("message", "")))


@app.get("/api/export.ics")
def api_export_ics():
    """Download deadlines + study blocks as an .ics file (Google / Apple / Outlook Calendar)."""
    esc = lambda s: str(s).replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;")
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Academic Copilot//EN", "CALSCALE:GREGORIAN"]
    d = dashboard()
    for t in d["ranked"]:
        day = date.fromisoformat(t["deadline"])
        lines += ["BEGIN:VEVENT", f"UID:due-{t['id']}@academic-copilot", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{day:%Y%m%d}", f"DTEND;VALUE=DATE:{day + timedelta(days=1):%Y%m%d}",
                  f"SUMMARY:{esc('DUE: ' + t['title'])}",
                  f"DESCRIPTION:{esc(t['type'] + ' - ' + t['priority'] + ' priority')}", "END:VEVENT"]
    for sd in d["schedule"]["days"]:
        start = datetime.fromisoformat(sd["date"] + "T18:00:00")      # study sessions start at 6 PM
        for b in sd["blocks"]:
            end = start + timedelta(hours=b["hours"])
            lines += ["BEGIN:VEVENT", f"UID:study-{sd['date']}-{b['task_id']}@academic-copilot",
                      f"DTSTAMP:{stamp}", f"DTSTART:{start:%Y%m%dT%H%M%S}", f"DTEND:{end:%Y%m%dT%H%M%S}",
                      f"SUMMARY:{esc('Study: ' + b['title'])}", "END:VEVENT"]
            start = end
    lines.append("END:VCALENDAR")
    return Response("\r\n".join(lines) + "\r\n", mimetype="text/calendar",
                    headers={"Content-Disposition": "attachment; filename=academic-copilot.ics"})


@app.post("/api/seed")
def api_seed():
    """Sample data, always relative to today so the demo never looks stale."""
    t = date.today()
    f = lambda n: (t + timedelta(days=n)).isoformat()
    db.clear_tasks()
    for row in [("Machine Learning Assignment 3", "MLT", "Assignment", f(1), 2, 2, 2),
                ("Web Tech Exam", "Web Tech", "Exam", f(6), 6, 3, 2),
                ("DSA Quiz", "DSA", "Quiz", f(3), 2, 2, 3),
                ("DBMS Lab Record", "DBMS", "Lab", f(2), 3, 2, 1),
                ("Mini Project Report", "Project", "Project", f(10), 5, 3, 2),
                ("Maths Unit 2 Revision", "Maths", "Assignment", f(14), 4, 1, 2)]:
        db.add_task(*row)
    # a couple of finished tasks so Board / Insights / streak look alive in the demo
    for title, subj, typ, ago in [("OS Assignment 2", "OS", "Assignment", 0), ("Python Lab File", "Python", "Lab", 1)]:
        tid = db.add_task(title, subj, typ, f(-ago), 2, 2, 1)
        with db.get_conn() as c:
            c.execute("UPDATE tasks SET done=1, status='done', done_at=? WHERE id=?", (f(-ago), tid))
    return jsonify(ok=True)


@app.post("/api/clear")
def api_clear():
    db.clear_tasks()
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(debug=True, port=5001)
