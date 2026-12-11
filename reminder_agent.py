"""Reminder Agent - alerts the student about overdue / upcoming deadlines."""


class ReminderAgent:
    name = "Reminder Agent"

    def check(self, ranked):
        alerts = []
        for t in ranked:
            d = t["days_left"]
            if d < 0:
                alerts.append({"level": "danger", "text": f"OVERDUE: {t['title']} was due {abs(d)} day(s) ago."})
            elif d == 0:
                alerts.append({"level": "danger", "text": f"{t['title']} is due TODAY."})
            elif d <= 2:
                alerts.append({"level": "warning", "text": f"{t['title']} is due in {d} day(s) ({t['hours']:g}h of work)."})
        return alerts
