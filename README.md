# MessMate

Simple mess feedback web app: Python (Flask), SQLite, Pandas, Plotly, HTML and CSS.

## Run (inside this folder)

    python3 -m venv .venv
    source .venv/bin/activate         (macOS or Linux)
    .venv\Scripts\activate            (Windows, use "python" instead of "python3")
    pip install -r requirements.txt
    python app.py

Open http://127.0.0.1:5000. Test data is added on the first run.

| Role    | Email                  | Password   |
|---------|------------------------|------------|
| Student | student1@messmate.test | student123 |
| Admin   | admin@messmate.test    | admin123   |

Students 2 to 8 use the same password. These are demo accounts for local use only.
To reset the data (and get menus for the current date), stop the app and delete
`data/messmate.db`.

## Tests

    python -m unittest tests -v

## Structure

    app.py          web routes (the backend)
    database/       tables and test data
    modules/        auth, menu, feedback, complaints, analytics
    templates/      HTML pages (the frontend)
    static/         CSS
    tests.py        automated tests

## Notes
- Flask and HTML/CSS are used instead of Streamlit.
- One rating per student for each meal and date. Only today's meals can be rated.
- A menu with feedback or complaints can be edited but not deleted.
- The hygiene alert also needs at least 3 complaints this week.
- Anonymous names are hidden from the admin, but the database still stores the link.
- Not included: Telegram, QR codes, photo complaints, AI summaries, account sign-up.
