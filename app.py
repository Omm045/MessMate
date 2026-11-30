"""MessMate web app. Run: python app.py"""
import csv
import io
import secrets
import sqlite3
from datetime import date, timedelta
from functools import wraps

import plotly.express as px
from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from plotly.offline import get_plotlyjs

from database.db import DB_FILE, connect
from database.seed import seed
from modules.analytics import detect_problems, load_complaints, load_feedback
from modules.auth import check_login, get_user
from modules.complaints import (CATEGORIES, STATUSES, add_complaint, all_complaints,
                                my_complaints, next_status)
from modules.feedback import RATINGS, submit_feedback
from modules.menu import MEALS, delete_menu, get_menu, save_menu

app = Flask(__name__)
# A new key at each start means everyone logs in again after a restart
app.config.update(SECRET_KEY=secrets.token_hex(32), DATABASE=DB_FILE,
                  SESSION_COOKIE_SAMESITE="Lax")


def get_db():
    if "db" not in g:
        g.db = connect(app.config["DATABASE"])
    return g.db


@app.teardown_appcontext
def close_db(_error):
    if "db" in g:
        g.pop("db").close()


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def before_request():
    if request.method == "POST":
        sent = request.form.get("csrf", "")
        if not sent or sent != session.get("csrf"):
            abort(400, "The form expired. Refresh the page and try again.")
    g.user = get_user(get_db(), session["user_id"]) if "user_id" in session else None


@app.errorhandler(sqlite3.Error)
def database_error(error):
    app.logger.error("Database error: %s", error)
    return "A database error occurred. Please try again.", 500


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("home"))
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def read_date(text, default):
    try:
        return date.fromisoformat(text or "").isoformat()
    except ValueError:
        return default.isoformat()


# ---------- Login ----------
@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        user = check_login(get_db(), request.form.get("email", ""),
                           request.form.get("password", ""))
        if user:
            session.clear()
            session["user_id"] = user["id"]
        else:
            flash("Wrong email or password.", "error")
        return redirect(url_for("home"))
    if g.user:
        return redirect(url_for("student" if g.user["role"] == "student" else "dashboard"))
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ---------- Student ----------
@app.route("/student")
@role_required("student")
def student():
    today = date.today().isoformat()
    return render_template("student.html", today=today, menu=get_menu(get_db(), today),
                           meals=MEALS, ratings=RATINGS, categories=CATEGORIES,
                           complaints=my_complaints(get_db(), g.user["id"]))


def todays_menu_id(meal):
    row = get_menu(get_db(), date.today().isoformat()).get(meal)
    return row["id"] if row else None


@app.post("/student/feedback")
@role_required("student")
def feedback():
    try:
        menu_id = todays_menu_id(request.form.get("meal"))
        if menu_id is None:
            raise ValueError("Choose a meal from today's menu.")
        try:
            scores = [int(request.form.get(name, "")) for name in RATINGS]
        except ValueError:
            raise ValueError("All four ratings must be from 1 to 5.") from None
        overall = submit_feedback(get_db(), g.user["id"], menu_id, scores,
                                  request.form.get("comment", ""), "anonymous" in request.form)
        flash(f"Feedback saved. Overall rating: {overall:.1f}", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("student"))


@app.post("/student/complaint")
@role_required("student")
def complaint():
    try:
        add_complaint(get_db(), g.user["id"], request.form.get("category"),
                      request.form.get("description", ""), "anonymous" in request.form,
                      todays_menu_id(request.form.get("meal")))
        flash("Complaint submitted.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("student"))


# ---------- Admin: dashboard ----------
def chart_html(figure):
    figure.update_layout(height=320, margin={"l": 40, "r": 20, "t": 50, "b": 40})
    return figure.to_html(full_html=False, include_plotlyjs=False,
                          config={"displayModeBar": False, "responsive": True})


def date_range():
    today = date.today()
    return (read_date(request.args.get("start"), today - timedelta(6)),
            read_date(request.args.get("end"), today))


@app.route("/plotly.js")
def plotly_js():
    return Response(get_plotlyjs(), mimetype="application/javascript")


@app.route("/admin")
@role_required("admin")
def dashboard():
    db = get_db()
    start, end = date_range()
    data = load_feedback(db, start, end)
    charts = []
    if not data.empty:
        daily = data.groupby("date", as_index=False)["overall"].mean()
        line = px.line(daily, x="date", y="overall", markers=True, title="Daily rating")
        line.update_xaxes(type="category")
        meals = data.groupby("meal_type", as_index=False)["overall"].mean()
        bar = px.bar(meals, x="meal_type", y="overall", title="Meal comparison",
                     category_orders={"meal_type": MEALS})
        for figure in (line, bar):
            figure.update_yaxes(range=[0, 5.2])
            charts.append(chart_html(figure))
    complaints = load_complaints(db, start, end)
    if not complaints.empty:
        share = (complaints["category"].value_counts(normalize=True) * 100).reset_index()
        share.columns = ["category", "percent"]
        charts.append(chart_html(px.bar(share, x="category", y="percent",
                                        title="Complaint category share (%)")))
    return render_template("dashboard.html", start=start, end=end, charts=charts,
                           alerts=detect_problems(db), total=len(data),
                           average=None if data.empty else data["overall"].mean(),
                           comments=data[data["comment"] != ""].tail(5).to_dict("records"))


@app.route("/admin/export.csv")
@role_required("admin")
def export():
    data = load_feedback(get_db(), *date_range())
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(data.columns)
    for row in data.itertuples(index=False):
        # A leading quote stops spreadsheets from running typed text as a formula
        writer.writerow(["'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@"))
                         else v for v in row])
    return Response(output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=feedback.csv"})


# ---------- Admin: menu and complaints ----------
@app.route("/admin/menu", methods=["GET", "POST"])
@role_required("admin")
def menu_page():
    day = read_date(request.values.get("date"), date.today())
    if request.method == "POST":
        try:
            if request.form.get("action") == "delete":
                delete_menu(get_db(), request.form.get("menu_id"))
                flash("Menu deleted.", "success")
            else:
                save_menu(get_db(), day, request.form.get("meal"),
                          request.form.get("items", ""))
                flash("Menu saved.", "success")
        except ValueError as error:
            flash(str(error), "error")
        return redirect(url_for("menu_page", date=day))
    return render_template("menu.html", day=day, menu=get_menu(get_db(), day), meals=MEALS)


@app.route("/admin/complaints")
@role_required("admin")
def complaints_page():
    return render_template("complaints.html", complaints=all_complaints(get_db()),
                           statuses=STATUSES)


@app.post("/admin/complaints/<int:complaint_id>")
@role_required("admin")
def update_complaint(complaint_id):
    try:
        new = next_status(get_db(), complaint_id, request.form.get("current"))
        flash(f"Complaint moved to {new}.", "success")
    except ValueError as error:
        flash(str(error), "error")
    return redirect(url_for("complaints_page"))


if __name__ == "__main__":
    if seed():
        print("First run: test data added.")
    app.run(host="127.0.0.1", port=5000)
