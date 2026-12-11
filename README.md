# AI-Powered Student Academic Copilot
Mini Project · Group 4 · CSD · GCET Greater Noida

A multi-agent academic planner with a Notion-style interface. Students add tasks (form or plain
English / voice); six agents analyse deadlines, rank priorities, build a study schedule, raise
reminders, measure workload and answer questions.

## Run on Mac (Terminal)
```bash
cd academic-copilot          # the folder that contains app.py
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env         # optional: add OPENAI_API_KEY for LLM answers
python app.py
```
Open http://127.0.0.1:5000  (if port 5000 is busy, change `port=5000` to `5001` in app.py).
Upgrading from the first version? Just replace the files. Your old `academic.db` upgrades itself.

## The six agents
| Agent | Job |
|---|---|
| Deadline Agent | days left, overdue / due-soon status |
| Priority Agent | score 0-100 -> High / Medium / Low |
| Planner Agent | least-slack-first daily schedule |
| Reminder Agent | overdue / due-in-2-days alerts (+ browser notifications) |
| Insight Agent | workload meter, progress, streak, subject breakdown, advice |
| Chat Agent | natural language -> actions; optional LLM for free-form questions |

## Features
- Today dashboard: focus-now pick, today's plan, workload meter, advice, streak
- Kanban board with drag-and-drop (To do / In progress / Done)
- Month calendar of deadlines
- Insights: completion donut, hours per subject, next-7-days load
- Pomodoro focus timer (sessions are logged and counted in Insights)
- Copilot chat drawer with voice input (Chrome / Safari) and read-aloud
- Export deadlines + study blocks to Google / Apple / Outlook Calendar (.ics)
- Dark mode, browser alerts, search + priority filters

## Priority formula
score = urgency (50·e^(-days/7), 50 if overdue) + importance×10 + difficulty×5 + min(hours,8)×1.25 + 5 if exam/quiz
High >= 65, Medium >= 45, Low below.

## Demo script (6-7 min)
1. **Load sample data** (sidebar). Show Today: reminders, focus-now, workload, streak.
2. **Board**: drag a card to In progress, then to Done. Show the schedule re-plan.
3. **Ask Copilot**: `What should I do first?` then `Web Tech exam on 5 Nov, 6 hours, important`.
4. Tap 🎤 and say "How is my workload?" (voice).
5. `I have 1 hour a day` -> workload turns Overloaded + warnings. Then `I have 6 hours a day`.
6. **Calendar** and **Insights** views.
7. **Focus timer** -> click "1-min demo" -> it logs a session.
8. **Export to calendar** -> open the .ics file. Toggle **Dark mode**.
