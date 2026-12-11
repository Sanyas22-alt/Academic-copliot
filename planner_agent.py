"""Planner Agent - turns the ranked list into a day-by-day study schedule.

Strategy: "least slack first". Each day, tasks are ordered by slack =
(days until deadline) - (days of work still needed). Tasks with the least
breathing room go first; the Priority Agent's rank breaks ties. This stops a
high-scoring but distant task from starving one that is about to expire.
"""
from datetime import date, timedelta

MAX_BLOCK = 3.0   # max hours on one task per day (keeps days balanced)


class PlannerAgent:
    name = "Planner Agent"

    def build(self, ranked, hours_per_day, today=None, horizon=30):
        today = today or date.today()
        remaining = {t["id"]: float(t["hours"]) for t in ranked}
        days = []
        for offset in range(horizon):
            day = today + timedelta(days=offset)
            capacity, blocks = float(hours_per_day), []
            order = sorted(ranked, key=lambda t: (
                (date.fromisoformat(t["deadline"]) - day).days - remaining[t["id"]] / max(hours_per_day, 0.5),
                t["rank"]))
            for t in order:                        # least slack first
                if capacity <= 0:
                    break
                left = remaining[t["id"]]
                if left <= 0:
                    continue
                give = min(left, capacity, MAX_BLOCK)
                blocks.append({"task_id": t["id"], "title": t["title"], "subject": t["subject"],
                               "hours": give, "priority": t["priority"]})
                remaining[t["id"]] -= give
                capacity -= give
            for b in blocks:                       # use leftover time beyond the block cap
                if capacity <= 0:
                    break
                extra = min(remaining[b["task_id"]], capacity)
                b["hours"] += extra
                remaining[b["task_id"]] -= extra
                capacity -= extra
            if blocks:
                days.append({"date": day.isoformat(), "label": self._label(day, today),
                             "total": sum(b["hours"] for b in blocks), "blocks": blocks})
            if all(v <= 0 for v in remaining.values()):
                break
        finish = {b["task_id"]: d["date"] for d in days for b in d["blocks"]}
        warnings = [f"'{t['title']}' cannot finish before its deadline at {hours_per_day:g}h/day - "
                    f"try adding more study hours."
                    for t in ranked if finish.get(t["id"], "") > t["deadline"]]
        return {"days": days, "warnings": warnings}

    @staticmethod
    def _label(day, today):
        if day == today:
            return "Today · " + day.strftime("%a, %d %b")
        if day == today + timedelta(days=1):
            return "Tomorrow · " + day.strftime("%a, %d %b")
        return day.strftime("%a, %d %b")
