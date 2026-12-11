"""Chat Agent - understands natural language, calls the other agents/tools, answers questions.

Works fully offline with rule-based intent detection. If OPENAI_API_KEY is set,
free-form questions the rules cannot handle are answered by an LLM that is given
the student's current task list as context.
"""
import os
import re
from datetime import date, timedelta

import database as db

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
TYPES = ["exam", "quiz", "assignment", "project", "lab", "record", "viva", "presentation", "test"]
STOP = {"add", "the", "a", "an", "i", "have", "for", "on", "by", "my", "to", "do", "with", "is", "of"}


def parse_date(text, today=None):
    """Return (iso_date, matched_text) or (None, None)."""
    today = today or date.today()
    t = text.lower()
    m = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](\d{4})\b", t)           # dd-mm-yyyy
    if m:
        d, mo, y = map(int, m.groups())
        return date(y, mo, d).isoformat(), m.group(0)
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", t)                      # yyyy-mm-dd
    if m:
        return m.group(0), m.group(0)
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", t)
    if not m:
        m2 = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2})(?:st|nd|rd|th)?\b", t)
        if m2:
            day, mon, matched = int(m2.group(2)), MONTHS[m2.group(1)], m2.group(0)
        else:
            day = None
    else:
        day, mon, matched = int(m.group(1)), MONTHS[m.group(2)], m.group(0)
    if day:
        d = date(today.year, mon, day)
        if d < today - timedelta(days=30):
            d = date(today.year + 1, mon, day)
        return d.isoformat(), matched
    if "day after tomorrow" in t:
        return (today + timedelta(days=2)).isoformat(), "day after tomorrow"
    if "tomorrow" in t:
        return (today + timedelta(days=1)).isoformat(), "tomorrow"
    if re.search(r"\btoday\b", t):
        return today.isoformat(), "today"
    m = re.search(r"\b(?:in\s+)?(\d+)\s+days?\b", t)
    if m and "in" in m.group(0):
        return (today + timedelta(days=int(m.group(1)))).isoformat(), m.group(0)
    for i, wd in enumerate(WEEKDAYS):
        if re.search(rf"\b{wd}\b", t) or re.search(rf"\b{wd[:3]}\b", t):
            ahead = (i - today.weekday()) % 7 or 7
            return (today + timedelta(days=ahead)).isoformat(), wd
    return None, None


class ChatAgent:
    name = "Chat Agent"

    def __init__(self, dashboard_fn):
        self.dashboard = dashboard_fn          # callable returning ranked/schedule/reminders

    # ------------------------------------------------------------ public
    def reply(self, message):
        msg = message.strip()
        low = msg.lower()
        if not msg:
            return "Say something like: “DSA quiz on Friday, 2 hours, hard”."

        m = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?)\s*(?:a|per|/|each)\s*day", low) or \
            re.search(r"(?:i have|study|available)\D{0,15}(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?)", low)
        if m and not re.search(r"\b(exam|quiz|assignment|project|lab|test)\b", low):
            h = float(m.group(1))
            db.set_hours_per_day(h)
            return f"Got it - I'll plan for {h:g} study hours per day and rebuilt your schedule."

        if re.match(r"^(done|finished|completed|submitted)\b", low) or " is done" in low:
            return self._complete(low)

        if re.search(r"\b(remove|delete|cancel)\b", low):
            return self._remove(low)

        if re.search(r"workload|how busy|overload|stress|burnout|how am i doing|progress|streak", low):
            return self._insights()

        if re.search(r"what should i (do|study|work)|do first|start with|study today|what next|priority", low):
            return self._what_first()

        if re.search(r"schedule|plan|timetable", low) and not re.search(r"\b(add|exam|quiz|assignment)\b", low):
            return self._schedule_summary()

        if re.search(r"deadline|due|pending|list|show (me )?(my )?tasks|what.*(tasks|left)", low) and \
                not re.search(r"\bon\b|\d", low):
            return self._deadlines()

        if re.search(r"\b(help|hello|hi|hey)\b", low) and len(low) < 25:
            return ("Hi! I'm your Academic Copilot. Try: “Web Tech exam on 5 Nov, 6 hours, important”, "
                    "“What should I do first?”, “I have 3 hours a day”, “Show my schedule”, "
                    "or “Done with lab record”.")

        task = self._parse_task(msg)
        if task:
            return self._add(task)

        return self._llm_fallback(msg) or ("I couldn't understand that. To add a task include a deadline, e.g. "
                                           "“Maths assignment on 30 Oct, 3 hours”. Type “help” for examples.")

    # ------------------------------------------------------------ intents
    def _parse_task(self, msg):
        iso, matched = parse_date(msg)
        if not iso:
            return None
        low = msg.lower()
        hm = re.search(r"(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?)\b", low)
        hours = float(hm.group(1)) if hm else 2.0
        importance = 3 if re.search(r"important|urgent|critical|high", low) else 1 if re.search(r"not important|low", low) else 2
        difficulty = 3 if re.search(r"\bhard|difficult|tough\b", low) else 1 if re.search(r"\beasy|simple\b", low) else 2
        type_ = next((t.capitalize() for t in TYPES if re.search(rf"\b{t}\b", low)), "Assignment")
        if type_ == "Exam" and importance == 2:
            importance = 3
        # build a clean title
        title = low
        for junk in [matched, hm.group(0) if hm else "", "important", "urgent", "hard", "easy", "difficult",
                     "not", "high", "low", "medium"]:
            if junk:
                title = title.replace(junk, " ")
        title = re.sub(r"[,.;]", " ", title)
        words = [w for w in title.split() if w not in STOP]
        title = " ".join(words).strip()
        title = " ".join(w if w.isupper() else w.capitalize() for w in title.split()) if title else type_
        # DSA etc. keep upper-case if user typed them that way
        orig = {w.lower(): w for w in msg.split()}
        title = " ".join(orig.get(w.lower(), w) if orig.get(w.lower(), "").isupper() else w for w in title.split())
        subject = re.sub(rf"\b({'|'.join(TYPES)})\b", "", title, flags=re.I).strip() or ""
        return dict(title=title, subject=subject, type=type_, deadline=iso, hours=hours,
                    importance=importance, difficulty=difficulty)

    def _add(self, t):
        db.add_task(t["title"], t["subject"], t["type"], t["deadline"], t["hours"], t["importance"], t["difficulty"])
        top = self._ranked()
        mine = next((r for r in top if r["title"] == t["title"] and r["deadline"] == t["deadline"]), None)
        extra = f" It ranks #{mine['rank']} with {mine['priority']} priority." if mine else ""
        return (f"Added “{t['title']}” ({t['type']}) due {date.fromisoformat(t['deadline']).strftime('%a, %d %b')}, "
                f"{t['hours']:g}h.{extra} Your schedule is updated.")

    def _complete(self, low):
        t = self._match_task(low)
        if not t:
            return "I couldn't find that task. Tell me which one, e.g. “Done with lab record”."
        db.mark_done(t["id"])
        return f"Nice work! Marked “{t['title']}” as done and re-planned your schedule."

    def _remove(self, low):
        t = self._match_task(low)
        if not t:
            return "I couldn't find that task to remove."
        db.delete_task(t["id"])
        return f"Removed “{t['title']}”."

    def _what_first(self):
        r = self._ranked()
        if not r:
            return "You have no pending tasks. Add one to get started!"
        t = r[0]
        sched = self.dashboard()["schedule"]["days"]
        today_blocks = sched[0]["blocks"] if sched and sched[0]["date"] == date.today().isoformat() else []
        plan = ", ".join(f"{b['title']} ({b['hours']:g}h)" for b in today_blocks)
        return (f"Start with “{t['title']}” - {t['priority']} priority (score {t['score']}): {t['reason']}."
                + (f" Today's plan: {plan}." if plan else ""))

    def _insights(self):
        d = self.dashboard()
        i, w = d["insights"], d["insights"]["workload"]
        tip = i["advice"][0] if i["advice"] else ""
        return (f"Workload: {w['level']} (you need ~{w['required_hpd']}h/day, you plan {d['hours_per_day']:g}h/day). "
                f"Done: {i['done_count']} task(s), streak: {i['streak']} day(s), focus today: {i['focus_today']:g} min. {tip}")

    def _schedule_summary(self):
        days = self.dashboard()["schedule"]["days"][:3]
        if not days:
            return "Nothing to schedule yet - add some tasks."
        return " | ".join(f"{d['label']}: " + ", ".join(f"{b['title']} {b['hours']:g}h" for b in d["blocks"])
                          for d in days)

    def _deadlines(self):
        r = sorted(self._ranked(), key=lambda x: x["deadline"])
        if not r:
            return "No pending tasks - you're all caught up!"
        return "Upcoming: " + "; ".join(
            f"{t['title']} ({date.fromisoformat(t['deadline']).strftime('%d %b')}, {t['deadline_status']})" for t in r[:6])

    # ------------------------------------------------------------ helpers
    def _ranked(self):
        return self.dashboard()["ranked"]

    def _match_task(self, low):
        words = {w for w in re.findall(r"[a-z0-9]+", low) if w not in STOP | {"done", "finished", "completed",
                 "submitted", "remove", "delete", "cancel", "task"}}
        best, best_n = None, 0
        for t in db.list_tasks():
            tw = set(re.findall(r"[a-z0-9]+", (t["title"] + " " + t["subject"]).lower()))
            n = len(words & tw)
            if n > best_n:
                best, best_n = t, n
        return best

    def _llm_fallback(self, msg):
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            return None
        try:
            from openai import OpenAI
            ctx = "; ".join(f"{t['title']} due {t['deadline']} ({t['priority']}, {t['hours']}h)"
                            for t in self._ranked()) or "no tasks"
            res = OpenAI(api_key=key).chat.completions.create(
                model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[{"role": "system", "content":
                           "You are a concise academic planning assistant for a college student. "
                           f"Today is {date.today():%A %d %B %Y}. Student's pending tasks: {ctx}."},
                          {"role": "user", "content": msg}], max_tokens=200)
            return res.choices[0].message.content.strip()
        except Exception as e:   # no internet / bad key -> fall back gracefully
            return f"(LLM unavailable: {type(e).__name__}) " + "Try “What should I do first?”"
