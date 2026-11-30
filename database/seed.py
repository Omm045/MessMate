"""Fill an empty database with test data: python -m database.seed"""
import random
from datetime import date, timedelta

from database.db import DB_FILE, connect
from modules.auth import add_user
from modules.complaints import add_complaint
from modules.feedback import submit_feedback
from modules.menu import MEALS, get_menu, save_menu

FOOD = {"breakfast": ["Poha, Tea", "Idli, Sambar", "Paratha, Curd", "Upma, Coffee"],
        "lunch": ["Rice, Dal, Paneer", "Rajma, Rice", "Chole, Roti", "Veg Biryani, Raita"],
        "dinner": ["Roti, Sabzi, Kheer", "Khichdi, Papad", "Dal Fry, Jeera Rice"]}


def seed(path=DB_FILE):
    """Return False if the database already has users."""
    db = connect(path)
    if db.execute("SELECT 1 FROM users").fetchone():
        db.close()
        return False
    rng = random.Random(42)
    today = date.today()

    add_user(db, "Mess Admin", "admin@messmate.test", "admin123", "admin")
    students = [add_user(db, f"Student {n}", f"student{n}@messmate.test", "student123",
                         "student", f"STU{n:03}", "A", str(100 + n))
                for n in range(1, 9)]

    # Menus: the last 6 days, today and tomorrow
    for offset in range(-6, 2):
        day = (today + timedelta(offset)).isoformat()
        for meal in MEALS:
            save_menu(db, day, meal, rng.choice(FOOD[meal]))

    # Feedback. Lunch is deliberately bad on the last 2 days.
    for offset in range(-6, 1):
        day = (today + timedelta(offset)).isoformat()
        for row in get_menu(db, day).values():
            bad = row["meal_type"] == "lunch" and offset >= -1
            # Student 1 has no rating today, so you can try the form
            for user_id in students[1:] if offset == 0 else students:
                scores = [rng.randint(1, 3) if bad else rng.randint(3, 5) for _ in range(4)]
                submit_feedback(db, user_id, row["id"], scores)

    for number, category in enumerate(["taste", "hygiene", "hygiene", "hygiene", "quantity"]):
        add_complaint(db, students[number], category, f"Sample {category} complaint",
                      anonymous=number % 2 == 1)
    db.close()
    return True


if __name__ == "__main__":
    print("Test data added." if seed() else "Database already has data. Nothing changed.")
