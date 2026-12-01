from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from database import get_connection
from ai_service import prioritize_assignments

app = Flask(__name__, static_folder="../client", static_url_path="")
CORS(app)


# Serve frontend files
@app.route("/")
def serve_index():
    return app.send_static_file("index.html")


@app.route("/<path:filename>")
def serve_static(filename):
    return send_from_directory("../client", filename)


# Courses Routes
@app.route("/courses", methods=["GET"])
def get_courses():
    return jsonify({"message": "Get all courses"})


@app.route("/courses", methods=["POST"])
def create_course():
    return jsonify({"message": "Course created"})


@app.route("/courses/<int:id>", methods=["PUT"])
def update_course(id):
    return jsonify({"message": f"Course {id} updated"})


@app.route("/courses/<int:id>", methods=["DELETE"])
def delete_course(id):
    return jsonify({"message": f"Course {id} deleted"})


# Assignments Routes
@app.route("/assignments", methods=["GET"])
def get_assignments():
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT a.id, a.title, c.course_name,
                       a.due_date, a.priority,
                       a.estimated_minutes, a.is_completed
                FROM assignments a
                JOIN courses c ON a.course_id = c.id
                WHERE c.user_id = 1
                ORDER BY a.id
            """)

            tasks = [
                {
                    "id": row[0],
                    "title": row[1],
                    "course": row[2],
                    "dueDate": row[3].strftime("%Y-%m-%d"),
                    "priority": row[4],
                    "minutes": row[5],
                    "completed": row[6]
                }
                for row in cursor.fetchall()
            ]

        return jsonify(tasks)

    finally:
        conn.close()


@app.route("/assignments", methods=["POST"])
def create_assignment():
    data = request.get_json(silent=True) or {}

    title = data.get("title")
    course = data.get("course")
    due_date = data.get("dueDate")
    priority = data.get("priority", "Medium")
    minutes = data.get("minutes", 0)

    if not title or not course or not due_date:
        return jsonify({"error": "Missing required fields"}), 400

    conn = get_connection()

    try:
        with conn.cursor() as cursor:

            # Check if the course already exists
            cursor.execute("""
                SELECT id FROM courses
                WHERE course_name = %s AND user_id = 1
            """, (course,))

            existing_course = cursor.fetchone()

            if existing_course:
                course_id = existing_course[0]
            else:
                # Create a new course
                cursor.execute("""
                    INSERT INTO courses (user_id, course_name)
                    VALUES (1, %s)
                    RETURNING id
                """, (course,))

                course_id = cursor.fetchone()[0]

            # Save the assignment
            cursor.execute("""
                INSERT INTO assignments (
                    course_id, title, due_date,
                    priority, estimated_minutes, is_completed
                )
                VALUES (%s, %s, %s, %s, %s, FALSE)
                RETURNING id
            """, (
                course_id, title, due_date,
                priority, minutes
            ))

            assignment_id = cursor.fetchone()[0]

        conn.commit()

        return jsonify({
            "id": assignment_id,
            "title": title,
            "course": course,
            "dueDate": due_date,
            "priority": priority,
            "minutes": minutes,
            "completed": False
        }), 201

    except Exception:
        conn.rollback()
        app.logger.exception("Unable to save assignment")
        return jsonify({"error": "Unable to save assignment"}), 500

    finally:
        conn.close()

@app.route("/assignments/<int:id>", methods=["PUT"])
def update_assignment(id):
    data = request.get_json(silent=True) or {}

    if not isinstance(data.get("completed"), bool):
        return jsonify({"error": "Invalid completed status"}), 400

    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE assignments
                SET is_completed = %s
                WHERE id = %s
                AND course_id IN (
                    SELECT id FROM courses
                    WHERE user_id = 1
                )
            """, (data["completed"], id))

            if cursor.rowcount == 0:
                return jsonify({"error": "Assignment not found"}), 404

        conn.commit()

        return jsonify({"message": "Assignment updated"})

    except Exception:
        conn.rollback()
        app.logger.exception("Assignment update failed")
        return jsonify({"error": "Unable to update assignment"}), 500

    finally:
        conn.close()

@app.route("/assignments/<int:id>", methods=["DELETE"])
def delete_assignment(id):
    conn = get_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                DELETE FROM assignments
                WHERE id = %s
                AND course_id IN (
                    SELECT id FROM courses
                    WHERE user_id = 1
                )
            """, (id,))

            if cursor.rowcount == 0:
                return jsonify({"error": "Assignment not found"}), 404

        conn.commit()

        return jsonify({"message": "Assignment deleted"})

    except Exception:
        conn.rollback()
        app.logger.exception("Assignment deletion failed")
        return jsonify({"error": "Unable to delete assignment"}), 500

    finally:
        conn.close()

# AI Routes
@app.route("/api/ai/prioritize", methods=["POST"])
def prioritize_tasks():
    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    persist_temporary = bool(data.get("persist_temporary", False))
    client_tasks = data.get("tasks")

    if type(user_id) is not int or user_id <= 0:
        return jsonify({"error": "Valid user_id is required"}), 400

    conn = None

    try:
        courses = []
        assignments = []
        loaded_from_db = False

        # Try loading from PostgreSQL first
        try:
            conn = get_connection()

            with conn.cursor() as cursor:
                cursor.execute("""
                    SELECT id, course_name
                    FROM courses
                    WHERE user_id = %s
                """, (user_id,))

                courses = [
                    {"course_id": row[0], "course": row[1]}
                    for row in cursor.fetchall()
                ]

                cursor.execute("""
                    SELECT a.id, a.title, c.course_name, a.due_date,
                    a priority, a estimated_minutes
                    FROM assignments a
                    JOIN courses c ON a.course_id = c.id
                    WHERE c.user_id = %s
                    AND a.is_completed = FALSE
                """, (user_id,))

                assignments = [
                    {
                        "assignment_id": row[0],
                        "title": row[1],
                        "course": row[2],
                        "due_date": str(row[3]).strftime("%Y-%m-%d"),
                        "priority": row[4],
                        "minutes": row[5]
                    }
                    for row in cursor.fetchall()
                ]

                loaded_from_db = bool(assignments)

        except Exception as db_err:
            app.logger.warning(
                f"DB fetch skipped/failed, checking client tasks: {db_err}"
            )

        # Fallback to tasks sent from the frontend
        if not assignments and isinstance(client_tasks, list) and client_tasks:
            assignments = [
                {
                    "assignment_id": t.get("id", idx + 1),
                    "title": t.get("title", ""),
                    "course": t.get("course", "General"),
                    "due_date": str(t.get("dueDate", "")),
                    "priority": t.get("priority", "Medium"),
                    "minutes": t.get("minutes", 0)
                }
                for idx, t in enumerate(client_tasks)
                if not t.get("completed", False)
            ]

            courses = [
                {"course": c}
                for c in sorted({
                    a["course"]
                    for a in assignments
                    if a.get("course")
                })
            ]

        if not assignments:
            return jsonify({
                "recommendations": [],
                "prioritized_assignments": []
            })

        # Prepare tasks for the AI service
        ai_tasks = [
            {
                "id": task["assignment_id"],
                "title": task["title"],
                "course": task["course"],
                "due_date": task["due_date"],
                "priority": task.get("priority", "Medium"),
                "minutes": task.get("minutes", 0)
            }
            for task in assignments
        ]

        result = prioritize_assignments(ai_tasks)

        recommendations = (
            result.get("prioritized_tasks", [])
            if isinstance(result, dict)
            else []
        )

        rec_by_id = {
            str(item.get("id")): item
            for item in recommendations
            if isinstance(item, dict)
            and item.get("id") is not None
        }

        prioritized_assignments = []

        for task in assignments:
            rec = rec_by_id.get(str(task["assignment_id"]), {})
            score = rec.get("ai_score", 0)
            rationale = rec.get("rationale", "")

            prioritized_assignments.append({
                **task,
                "ai_priority_score": score,
                "ai_rationale": rationale
            })

        prioritized_assignments.sort(
            key=lambda t: (
                t["ai_priority_score"]
                if isinstance(t["ai_priority_score"], (int, float))
                else 0
            ),
            reverse=True
        )

        # Optional temporary DB update
        if persist_temporary and conn is not None and loaded_from_db:
            try:
                with conn.cursor() as cursor:
                    for task in prioritized_assignments:
                        cursor.execute("""
                            UPDATE assignments
                            SET ai_priority_score = %s,
                                ai_rationale = %s
                            WHERE id = %s
                        """, (
                            task["ai_priority_score"],
                            task["ai_rationale"],
                            task["assignment_id"]
                        ))

                conn.commit()

            except Exception as update_err:
                conn.rollback()
                app.logger.warning(
                    f"Temporary DB update skipped: {update_err}"
                )

        return jsonify({
            "recommendations": recommendations,
            "prioritized_assignments": prioritized_assignments
        })

    except Exception:
        if conn is not None:
            conn.rollback()

        app.logger.exception("AI prioritization failed")

        return jsonify({
            "error": "Unable to prioritize tasks"
        }), 503

    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    app.run(debug=True)
    