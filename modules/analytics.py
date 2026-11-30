"""Pandas calculations and problem detection."""
from datetime import date, timedelta

import pandas as pd

from modules.menu import MEALS


def load_feedback(db, start, end):
    """Feedback between two dates, using the date of the meal."""
    return pd.read_sql_query(
        "SELECT m.date, m.meal_type, f.overall, f.comment FROM feedback f "
        "JOIN menu m ON m.id = f.menu_id WHERE m.date BETWEEN ? AND ? ORDER BY f.id",
        db, params=(start, end))


def load_complaints(db, start, end):
    return pd.read_sql_query(
        "SELECT date(created_at) AS date, category FROM complaints "
        "WHERE date(created_at) BETWEEN ? AND ?", db, params=(start, end))


def detect_problems(db, today=None):
    today = today or date.today()
    week_start = (today - timedelta(6)).isoformat()
    data = load_feedback(db, week_start, today.isoformat())
    alerts = []

    # Rule 1: today's lunch average is below 3.0
    lunch = data[(data["date"] == today.isoformat()) & (data["meal_type"] == "lunch")]
    if not lunch.empty and lunch["overall"].mean() < 3.0:
        alerts.append(f"Today's lunch average is low ({lunch['overall'].mean():.1f}).")

    # Rule 2: last 2 days are at least 1.0 below the earlier average, for each meal
    recent_start = (today - timedelta(1)).isoformat()
    for meal in MEALS:
        rows = data[data["meal_type"] == meal]
        daily = rows.groupby("date")["overall"].mean()
        earlier = daily[daily.index < recent_start]
        recent = daily[daily.index >= recent_start]
        if len(earlier) and len(recent) == 2 and earlier.mean() - recent.mean() >= 1.0:
            alerts.append(f"{meal.title()} ratings dropped from {earlier.mean():.1f} "
                          f"to {recent.mean():.1f} in the last 2 days.")

    # Rule 3: hygiene complaints are more than 30% above last week.
    # At least 3 are needed, so one complaint after a quiet week does not raise an alert.
    complaints = load_complaints(db, (today - timedelta(13)).isoformat(), today.isoformat())
    hygiene = complaints[complaints["category"] == "hygiene"]
    this_week = int((hygiene["date"] >= week_start).sum())
    last_week = len(hygiene) - this_week
    if this_week >= 3 and this_week > last_week * 1.3:
        alerts.append(f"Hygiene complaints rose from {last_week} to {this_week} this week.")
    return alerts
