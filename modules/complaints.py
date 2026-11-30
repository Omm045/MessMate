"""Complaints and status workflow."""

CATEGORIES = ["taste", "quality", "quantity", "hygiene", "temperature", "menu", "other"]
STATUSES = ["Open", "Acknowledged", "In Progress", "Resolved", "Closed"]


def add_complaint(db, user_id, category, description, anonymous=False, menu_id=None):
    description = description.strip()[:500]
    if category not in CATEGORIES or not description:
        raise ValueError("Choose a category and describe the problem.")
    with db:
        db.execute("INSERT INTO complaints (user_id, menu_id, category, description, "
                   "is_anonymous) VALUES (?, ?, ?, ?, ?)",
                   (user_id, menu_id, category, description, int(anonymous)))


def all_complaints(db):
    """For the admin. The name is hidden when a complaint is anonymous."""
    return db.execute(
        "SELECT c.id, date(c.created_at) AS day, c.category, c.description, c.status, "
        "m.date AS meal_date, m.meal_type, "
        "CASE WHEN c.is_anonymous THEN 'Anonymous' ELSE u.name END AS student "
        "FROM complaints c JOIN users u ON u.id = c.user_id "
        "LEFT JOIN menu m ON m.id = c.menu_id ORDER BY c.id DESC").fetchall()


def my_complaints(db, user_id):
    return db.execute("SELECT * FROM complaints WHERE user_id=? ORDER BY id DESC",
                      (user_id,)).fetchall()


def next_status(db, complaint_id, current):
    """Move one step. 'current' stops a repeated click from skipping a step."""
    if current not in STATUSES[:-1]:
        raise ValueError("This complaint cannot move further.")
    new = STATUSES[STATUSES.index(current) + 1]
    with db:
        cursor = db.execute("UPDATE complaints SET status=? WHERE id=? AND status=?",
                            (new, complaint_id, current))
    if not cursor.rowcount:
        raise ValueError("Complaint not found or already updated.")
    return new
