"""Menu management."""
import sqlite3

MEALS = ["breakfast", "lunch", "dinner"]


def get_menu(db, day):
    """Return {meal_type: row} for one date."""
    rows = db.execute("SELECT * FROM menu WHERE date=?", (day,)).fetchall()
    return {row["meal_type"]: row for row in rows}


def save_menu(db, day, meal, items):
    """Add a menu, or edit it if one exists. The menu id stays the same."""
    items = items.strip()
    if meal not in MEALS or not items:
        raise ValueError("Enter the food items.")
    with db:
        db.execute("INSERT INTO menu (date, meal_type, items) VALUES (?, ?, ?) "
                   "ON CONFLICT (date, meal_type) DO UPDATE SET items=excluded.items",
                   (day, meal, items))


def delete_menu(db, menu_id):
    try:
        with db:
            cursor = db.execute("DELETE FROM menu WHERE id=?", (menu_id,))
    except sqlite3.IntegrityError:
        raise ValueError("This menu has feedback or complaints, so edit it instead.") from None
    if not cursor.rowcount:
        raise ValueError("Menu not found.")
