"""Priority Agent - scores every task and labels it High / Medium / Low.

score = urgency (0-50) + importance (10-30) + difficulty (5-15)
        + workload (0-10) + exam/quiz bonus (0-5)        -> capped at 100
"""
import math

LEVELS = {1: "Low", 2: "Medium", 3: "High"}


class PriorityAgent:
    name = "Priority Agent"

    def score(self, t):
        d = t["days_left"]
        urgency = 50 if d <= 0 else 50 * math.exp(-d / 7)   # decays as deadline is further away
        importance = t["importance"] * 10
        difficulty = t["difficulty"] * 5
        workload = min(t["hours"], 8) * 1.25
        bonus = 5 if t["type"].lower() in ("exam", "quiz") else 0
        return round(min(100, urgency + importance + difficulty + workload + bonus))

    def rank(self, analyzed_tasks):
        ranked = []
        for t in analyzed_tasks:
            s = self.score(t)
            level = "High" if s >= 65 else "Medium" if s >= 45 else "Low"
            ranked.append({**t, "score": s, "priority": level, "reason": self._reason(t)})
        ranked.sort(key=lambda x: (-x["score"], x["deadline"]))
        for i, t in enumerate(ranked, 1):
            t["rank"] = i
        return ranked

    @staticmethod
    def _reason(t):
        d = t["days_left"]
        bits = ["overdue!" if d < 0 else "due today" if d == 0 else f"{d} day(s) left",
                f"{LEVELS[t['importance']].lower()} importance"]
        if t["difficulty"] == 3:
            bits.append("hard")
        if t["hours"] >= 5:
            bits.append("long workload")
        return ", ".join(bits)
