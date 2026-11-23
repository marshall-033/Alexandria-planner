"""«Дни без хвостов»: how many working days in a row the user had the inbox sorted and nothing overdue.

A day counts the first time the user opens the board that day and it is clean. Working days are the ones
chosen for the morning digest (Mon–Fri by default): a free Saturday neither counts nor breaks the series.
"""

from datetime import date, timedelta

from .models import User
from .repeat import local_today

MILESTONES = (3, 7, 14, 30, 50, 100, 200, 365)


def workdays(user: User) -> str:
    return user.digest_days or "1234567"


def prev_workday(user: User, d: date) -> date:
    days = workdays(user)
    x = d - timedelta(days=1)
    for _ in range(7):
        if str(x.isoweekday()) in days:
            return x
        x -= timedelta(days=1)
    return x


def current(user: User, today: date) -> int:
    """The series still alive today: last counted day is today or the previous working day."""
    if user.streak_last is None:
        return 0
    if user.streak_last == today or user.streak_last >= prev_workday(user, today):
        return user.streak_count
    return 0


def record(user: User, inbox: int, overdue: int, today: date | None = None) -> dict:
    today = today or local_today(user)
    milestone = None
    workday = str(today.isoweekday()) in workdays(user)
    clean = inbox == 0 and overdue == 0
    if workday and clean and user.streak_last != today:
        alive = user.streak_last is not None and user.streak_last >= prev_workday(user, today)
        user.streak_count = (user.streak_count if alive else 0) + 1
        user.streak_last = today
        user.streak_best = max(user.streak_best or 0, user.streak_count)
        if user.streak_count in MILESTONES:
            milestone = user.streak_count
    return {
        "count": current(user, today),
        "best": user.streak_best or 0,
        "today": user.streak_last == today,
        "workday": workday,
        "clean": clean,
        "milestone": milestone,
    }
