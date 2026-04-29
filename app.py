from flask import Flask, render_template, request, redirect, session
import sqlite3
from contextlib import contextmanager

app = Flask(__name__)
app.secret_key = 'goonsesh1230987'

DATABASE = "loginss.db"


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE, timeout=10)
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.route('/')
def home():
    return redirect('/booking')


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        with get_db() as conn:
            user = conn.execute(
                "SELECT * FROM users WHERE username = ? AND password = ?",
                (username, password)
            ).fetchone()

        if user:
            session["username"] = username
            session["user_id"] = user[0]
            return redirect('/booking')
        else:
            return render_template("login.html", error="Invalid username or password.")

    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        with get_db() as conn:
            existing = conn.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()

            if existing:
                return render_template("signup.html", error="Username already taken.")

            conn.execute(
                "INSERT INTO users (username, password) VALUES (?, ?)",
                (username, password)
            )

        return redirect('/login')

    return render_template("signup.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect('/login')


@app.route("/booking")
def booking():
    if "username" not in session:
        return redirect("/login")

    username = session["username"]

    if username == "admin":
        return redirect("/adminpanel")

    with get_db() as conn:
        movies = conn.execute("SELECT * FROM movies").fetchall()

    return render_template("booking.html", username=username, movies=movies)


@app.route("/seats")
def seats():
    if "username" not in session:
        return redirect("/login")

    movie_id = request.args.get("movie_id")

    if not movie_id:
        return redirect("/booking")

    with get_db() as conn:
        movie = conn.execute(
            "SELECT * FROM movies WHERE movie_id = ?", (movie_id,)
        ).fetchone()

        booked_seats = [
            row[0] for row in conn.execute(
                "SELECT seat_number FROM seats WHERE movie_id = ?", (movie_id,)
            ).fetchall()
        ]

    if not movie:
        return redirect("/booking")

    return render_template(
        "seats.html",
        username=session["username"],
        movie_id=movie_id,
        movie=movie,
        booked_seats=booked_seats
    )


@app.route("/adminpanel", methods=["GET", "POST"])
def admin():
    if session.get("username") != "admin":
        return redirect("/login")

    if request.method == "POST":
        action = request.form.get("action")

        with get_db() as conn:
            if action == "add":
                conn.execute(
                    "INSERT INTO movies (movie, duration, date_time, price) VALUES (?, ?, ?, ?)",
                    (
                        request.form["movie"],
                        request.form["duration"],
                        request.form["date_time"],
                        request.form["price"]
                    )
                )
            elif action == "delete":
                movie_id = request.form["movie_id"]
                conn.execute("DELETE FROM seats WHERE movie_id = ?", (movie_id,))
                conn.execute("DELETE FROM movies WHERE movie_id = ?", (movie_id,))

    with get_db() as conn:
        movies = conn.execute("SELECT * FROM movies").fetchall()

    return render_template("adminpanel.html", movies=movies)


@app.route("/book_seats", methods=["POST"])
def book_seats():
    if "username" not in session:
        return redirect("/login")

    movie_id = request.form.get("movie_id")
    seats = request.form.getlist("seats")
    user_id = session.get("user_id")

    if not seats:
        return redirect(f"/seats?movie_id={movie_id}")

    try:
        with get_db() as conn:
            for seat in seats:
                conn.execute(
                    "INSERT OR IGNORE INTO seats (movie_id, seat_number) VALUES (?, ?)",
                    (movie_id, seat)
                )
                seat_row = conn.execute(
                    "SELECT id FROM seats WHERE movie_id = ? AND seat_number = ?",
                    (movie_id, seat)
                ).fetchone()

                if seat_row:
                    conn.execute(
                        "INSERT INTO bookings (user_id, seat_id) VALUES (?, ?)",
                        (user_id, seat_row[0])
                    )
    except Exception:
        return redirect(f"/seats?movie_id={movie_id}&error=booking_failed")

    return redirect(f"/seats?movie_id={movie_id}")


@app.route("/mybookings")
def my_bookings():
    if "username" not in session:
        return redirect("/login")

    user_id = session.get("user_id")

    with get_db() as conn:
        bookings = conn.execute("""
            SELECT m.movie, m.date_time, m.price, s.seat_number
            FROM bookings b
            JOIN seats s ON b.seat_id = s.id
            JOIN movies m ON s.movie_id = m.movie_id
            WHERE b.user_id = ?
            ORDER BY m.date_time
        """, (user_id,)).fetchall()

    return render_template("mybookings.html", username=session["username"], bookings=bookings)


if __name__ == '__main__':
    app.run(debug=True)