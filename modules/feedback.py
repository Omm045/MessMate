"""Meal ratings."""
import sqlite3

RATINGS = ["taste", "quality", "quantity", "hygiene"]


def calculate_overall(scores):
    if len(scores) != 4 or any(score not in range(1, 6) for score in scores):
        raise ValueError("All four ratings must be from 1 to 5.")
    return sum(scores) / 4


def submit_feedback(db, user_id, menu_id, scores, comment="", anonymous=False):
    overall = calculate_overall(scores)
    try:
        with db:
            db.execute(
                "INSERT INTO feedback (user_id, menu_id, taste, quality, quantity, hygiene, "
                "overall, comment, is_anonymous) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, menu_id, *scores, overall, comment.strip()[:300], int(anonymous)))
    except sqlite3.IntegrityError:
        # The UNIQUE rule allows one rating per student for each menu (date and meal)
        raise ValueError("You have already rated this meal.") from None
    return overall
