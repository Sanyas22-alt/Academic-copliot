"""Deadline Agent - monitors tasks and reports how close each deadline is."""
from datetime import date


class DeadlineAgent:
    name = "Deadline Agent"

    def analyze(self, tasks, today=None):
        today = today or date.today()
        out = []
        for t in tasks:
            days_left = (date.fromisoformat(t["deadline"]) - today).days
            if days_left < 0:
                status = "overdue"
            elif days_left == 0:
                status = "due today"
            elif days_left <= 2:
                status = "due soon"
            else:
                status = "upcoming"
            out.append({**t, "days_left": days_left, "deadline_status": status})
        return out
