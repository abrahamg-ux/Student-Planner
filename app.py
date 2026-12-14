from database import init_db
from datetime import date
from flask import Flask, render_template, request, redirect, url_for
import sqlite3
import requests
import os
from dotenv import load_dotenv

load_dotenv()

USDA_API_KEY = os.getenv("USDA_API_KEY")

app = Flask(__name__)
init_db()

# Connect to database
def get_db_connection():
    conn = sqlite3.connect("student_planner.db")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


# Dashboard
# Dashboard
@app.route("/")
def home():
    conn = get_db_connection()

    assignments = conn.execute("""
        SELECT events.*, courses.course_name
        FROM events
        LEFT JOIN courses ON events.course_id = courses.id
        WHERE events.user_id = 1
        ORDER BY events.due_date ASC
    """).fetchall()

    goals = conn.execute("""
        SELECT * FROM goals
        WHERE user_id = 1
        ORDER BY id DESC
    """).fetchall()

    today = date.today().isoformat()

    meal_plan = conn.execute("""
        SELECT id FROM meal_plans
        WHERE user_id = 1 AND plan_date = ?
    """, (today,)).fetchone()

    nutrition_totals = {
        "calories": 0,
        "protein": 0,
        "fiber": 0
    }

    if meal_plan:
        meals = conn.execute("""
            SELECT calories, protein, fiber
            FROM meal_items
            WHERE meal_plan_id = ?
        """, (meal_plan["id"],)).fetchall()

        for meal in meals:
            nutrition_totals["calories"] += meal["calories"]
            nutrition_totals["protein"] += meal["protein"]
            nutrition_totals["fiber"] += meal["fiber"]


    upcoming_count = sum(
        1 for assignment in assignments
        if not assignment["completed"]
    )

    active_goals_count = sum(
        1 for goal in goals
        if not goal["completed"]
    )

    completed_tasks_count = conn.execute("""
        SELECT COUNT(*) FROM events
        WHERE user_id = 1 AND completed = 1
    """).fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        assignments=assignments,
        goals=goals,
        upcoming_count=upcoming_count,
        active_goals_count=active_goals_count,
        completed_tasks_count=completed_tasks_count,
        nutrition_totals=nutrition_totals
    )

@app.route("/nutrition")
def nutrition():
    food = request.args.get("food", "").strip()
    search_results = []
    error = None

    if food:
        if not USDA_API_KEY:
            error = "USDA API key was not found. Check your .env file."
        else:
            try:
                response = requests.get(
                    "https://api.nal.usda.gov/fdc/v1/foods/search",
                    params={
                        "api_key": USDA_API_KEY,
                        "query": food,
                        "pageSize": 10
                    },
                    timeout=15
                )

                response.raise_for_status()
                data = response.json()
                search_results = data.get("foods", [])

            except requests.RequestException:
                error = "Unable to connect to the USDA database. Please try again."

    return render_template(
        "nutrition.html",
        search_results=search_results,
        food=food,
        error=error
    )

@app.route("/nutrition/save", methods=["POST"])
def save_food():
    food_name = request.form.get("food_name")
    calories = float(request.form.get("calories") or 0)
    protein = float(request.form.get("protein") or 0)
    fiber = float(request.form.get("fiber") or 0)
    plan_date = request.form.get("plan_date") or date.today().isoformat()

    if food_name:
        conn = get_db_connection()

        meal_plan = conn.execute("""
            SELECT id FROM meal_plans
            WHERE user_id = 1 AND plan_date = ?
        """, (plan_date,)).fetchone()

        if meal_plan:
            meal_plan_id = meal_plan["id"]
        else:
            cursor = conn.execute("""
                INSERT INTO meal_plans (user_id, plan_date)
                VALUES (?, ?)
            """, (1, plan_date))

            meal_plan_id = cursor.lastrowid

        conn.execute("""
            INSERT INTO meal_items
            (meal_plan_id, food_name, calories, protein, fiber)
            VALUES (?, ?, ?, ?, ?)
        """, (meal_plan_id, food_name, calories, protein, fiber))

        conn.commit()
        conn.close()

    return redirect(url_for("nutrition", food=request.form.get("search_term", "")))
@app.route("/meal-plan")
def meal_plan():
    plan_date = request.args.get("date") or date.today().isoformat()

    conn = get_db_connection()

    meal_plan = conn.execute("""
        SELECT id FROM meal_plans
        WHERE user_id = 1 AND plan_date = ?
    """, (plan_date,)).fetchone()

    meals = []
    totals = {
        "calories": 0,
        "protein": 0,
        "fiber": 0
    }

    if meal_plan:
        meals = conn.execute("""
            SELECT * FROM meal_items
            WHERE meal_plan_id = ?
            ORDER BY id DESC
        """, (meal_plan["id"],)).fetchall()

        for meal in meals:
            totals["calories"] += meal["calories"]
            totals["protein"] += meal["protein"]
            totals["fiber"] += meal["fiber"]

    conn.close()

    return render_template(
        "meal_plan.html",
        meals=meals,
        totals=totals,
        plan_date=plan_date
    )
@app.route("/meal-plan/delete/<int:meal_id>", methods=["POST"])
def delete_meal(meal_id):
    plan_date = request.form.get("plan_date") or date.today().isoformat()

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM meal_items
        WHERE id = ?
        AND meal_plan_id IN (
            SELECT id FROM meal_plans
            WHERE user_id = 1 AND plan_date = ?
        )
    """, (meal_id, plan_date))

    conn.commit()
    conn.close()

    return redirect(url_for("meal_plan", date=plan_date))
# Mark an assignment as completed

@app.route("/complete/<int:event_id>", methods=["POST"])
def complete_assignment(event_id):

    conn = get_db_connection()
           
    conn.execute("""
        UPDATE events
        SET completed = 1
        WHERE id = ? AND user_id = 1
    """, (event_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("planner"))


# Delete an assignment
@app.route("/delete/<int:event_id>", methods=["POST"])
def delete_assignment(event_id):

    conn = get_db_connection()

    conn.execute("""
        DELETE FROM events
        WHERE id = ? AND user_id = 1
    """, (event_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("planner"))

# Academic Planner
@app.route("/planner", methods=["GET", "POST"])

def planner():

    conn = get_db_connection()

    if request.method == "POST":

        action = request.form.get("action")

        # Add a course
        if action == "add_course":

            course_name = request.form.get("course_name")
            days = request.form.get("days")
            start_time = request.form.get("start_time")
            end_time = request.form.get("end_time")

            if course_name:
                conn.execute("""
                    INSERT INTO courses
                    (user_id, course_name, days, start_time, end_time)
                    VALUES (?, ?, ?, ?, ?)
                """, (1, course_name, days, start_time, end_time))

        # Add an assignment
        elif action == "add_event":

            title = request.form.get("title")
            description = request.form.get("description")
            due_date = request.form.get("due_date")
            course_id = request.form.get("course_id")

            if title:
                if not course_id:
                    course_id = None

                conn.execute("""
                    INSERT INTO events
                    (user_id, course_id, title, description, due_date)
                    VALUES (?, ?, ?, ?, ?)
                """, (1, course_id, title, description, due_date))

        conn.commit()
        conn.close()

        return redirect(url_for("planner"))

    # Retrieve courses
    courses = conn.execute("""
        SELECT * FROM courses
        WHERE user_id = 1
        ORDER BY course_name
    """).fetchall()

    # Retrieve assignments
    assignments = conn.execute("""
        SELECT events.*, courses.course_name
        FROM events
        LEFT JOIN courses ON events.course_id = courses.id
        WHERE events.user_id = 1
        ORDER BY events.due_date ASC
    """).fetchall()

    conn.close()

    return render_template(
        "planner.html",
        courses=courses,
        assignments=assignments
    )


@app.route("/goals", methods=["GET", "POST"])
def goals():
    conn = get_db_connection()

    if request.method == "POST":
        title = request.form.get("title")
        target_date = request.form.get("target_date")

        if title:
            conn.execute("""
                INSERT INTO goals (user_id, title, target_date)
                VALUES (?, ?, ?)
            """, (1, title, target_date))

            conn.commit()

        conn.close()
        return redirect(url_for("goals"))

    all_goals = conn.execute("""
        SELECT * FROM goals
        WHERE user_id = 1
        ORDER BY target_date ASC
    """).fetchall()

    conn.close()

    return render_template("goals.html", goals=all_goals)

@app.route("/goals/complete/<int:goal_id>", methods=["POST"])
def complete_goal(goal_id):
    conn = get_db_connection()

    conn.execute("""
        UPDATE goals
        SET completed = 1
        WHERE id = ? AND user_id = 1
    """, (goal_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("goals"))


@app.route("/goals/delete/<int:goal_id>", methods=["POST"])
def delete_goal(goal_id):
    conn = get_db_connection()

    conn.execute("""
        DELETE FROM goals
        WHERE id = ? AND user_id = 1
    """, (goal_id,))

    conn.commit()
    conn.close()

    return redirect(url_for("goals"))

if __name__ == "__main__":
    app.run(debug=True)
