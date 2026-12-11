"""Insight Agent - measures workload, progress and gives study advice.

Rule-based analytics (no ML): it answers "Am I overloaded?", "Where does my time go?"
and "What should I watch out for?".
"""
from datetime import date, timedelta


class InsightAgent:
    name = "Insight Agent"

    def analyze(self, ranked, schedule, hours_per_day, done_tasks, done_dates,
                focus_today, focus_total, today=None):
        today = today or date.today()

        # 1. where does my time go?  (pending hours per subject)
        subj = {}
        for t in ranked:
            key = t["subject"] or t["type"]
            subj[key] = subj.get(key, 0) + t["hours"]
        by_subject = [{"subject": k, "hours": round(v, 1)} for k, v in sorted(subj.items(), key=lambda x: -x[1])]

        # 2. next 7 days load vs capacity
        planned = {d["date"]: d["total"] for d in schedule["days"]}
        load = []
        for i in range(7):
            d = today + timedelta(days=i)
            load.append({"label": d.strftime("%a"), "date": d.isoformat(),
                         "hours": planned.get(d.isoformat(), 0), "capacity": hours_per_day})

        # 3. workload meter: hours/day needed to meet every deadline vs hours/day available
        required = self._required_hpd(ranked)
        ratio = required / hours_per_day if hours_per_day else 0
        level = ("Light" if ratio <= 0.5 else "Balanced" if ratio <= 0.85
                 else "Heavy" if ratio <= 1.0 else "Overloaded")

        # 4. progress
        done_count, pending = len(done_tasks), len(ranked)
        total = done_count + pending
        rate = round(100 * done_count / total) if total else 0

        return {"by_subject": by_subject, "load": load,
                "workload": {"level": level, "ratio": round(ratio, 2), "required_hpd": round(required, 1)},
                "done_count": done_count, "pending_count": pending, "completion_rate": rate,
                "streak": self._streak(done_dates, today),
                "focus_today": focus_today, "focus_total": focus_total,
                "advice": self._advice(ranked, load, required, hours_per_day, level)}

    @staticmethod
    def _required_hpd(ranked):
        cum = req = 0.0
        for t in sorted(ranked, key=lambda t: t["deadline"]):
            cum += t["hours"]
            req = max(req, cum / (max(t["days_left"], 0) + 1))
        return req

    @staticmethod
    def _streak(done_dates, today):
        days = set(done_dates)
        cur = today if today.isoformat() in days else today - timedelta(days=1)
        n = 0
        while cur.isoformat() in days:
            n += 1
            cur -= timedelta(days=1)
        return n

    @staticmethod
    def _advice(ranked, load, required, hpd, level):
        tips = []
        if not ranked:
            return ["You're all caught up. Add a task or enjoy the free time."]
        overdue = [t for t in ranked if t["days_left"] < 0]
        if overdue:
            tips.append(f"{len(overdue)} task(s) are overdue. Clear '{overdue[0]['title']}' first.")
        if level == "Overloaded":
            tips.append(f"You'd need about {required:.1f}h/day to finish everything on time, but you plan "
                        f"{hpd:g}h/day. Increase study hours or talk to your teacher about extensions.")
        elif level == "Heavy":
            tips.append("Your plan is tight. Avoid adding new commitments this week.")
        busiest = max(load, key=lambda x: x["hours"])
        if busiest["hours"] > 0:
            tips.append(f"Your busiest day is {busiest['label']} ({busiest['hours']:g}h). Keep it free of other plans.")
        hard = next((t for t in ranked if t["difficulty"] == 3 and 0 <= t["days_left"] <= 5), None)
        if hard:
            tips.append(f"'{hard['title']}' is hard and due in {hard['days_left']} day(s). Start early while you're fresh.")
        free = next((d for i, d in enumerate(load) if i > 0 and d["hours"] == 0), None)
        if free:
            tips.append(f"{free['label']} is a free day. Good for revision, or a well-earned rest.")
        return tips
