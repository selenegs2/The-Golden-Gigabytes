from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from database import get_connection
from ai_service import prioritize_assignments

app = Flask(__name__, static_folder="../client", static_url_path="")
CORS(app)


# Serve frontend files directly from ../client so everything runs on one origin (http://127.0.0.1:5000)
@app.route("/")
def serve_index():
    return app.send_static_file("index.html")


@app.route("/<path:filename>")
def serve_static(filename):
    return send_from_directory("../client", filename)

# Serve frontend files directly so everything runs on one origin (http://127.0.0.1:5000)
#def serve_index():
# return send_from_directory(".", "index.html")

# Serve frontend files directly from ../client so everything runs on one origin (http://127.0.0.1:5000)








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
    return jsonify({"message": "Get all assignments"})


@app.route("/assignments", methods=["POST"])
def create_assignment():
    return jsonify({"message": "Assignment created"})


@app.route("/assignments/<int:id>", methods=["PUT"])
def update_assignment(id):
    return jsonify({"message": f"Assignment {id} updated"})


@app.route("/assignments/<int:id>", methods=["DELETE"])
def delete_assignment(id):
    return jsonify({"message": f"Assignment {id} deleted"})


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
                    SELECT a.id, a.title, c.course_name, a.due_date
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
                        "due_date": str(row[3])
                    }
                    for row in cursor.fetchall()
                ]
        except Exception as db_err:
            app.logger.warning(f"DB fetch skipped/failed, checking client tasks: {db_err}")

        # Fallback to tasks sent from the frontend if DB has none yet
        if not assignments and isinstance(client_tasks, list) and client_tasks:
            assignments = [
                {
                    "assignment_id": t.get("id", idx + 1),
                    "title": t.get("title", ""),
                    "course": t.get("course", "General"),
                    "due_date": str(t.get("dueDate", ""))
                }
                for idx, t in enumerate(client_tasks)
                if not t.get("completed", False)
            ]
            courses = [
                {"course": c}
                for c in sorted({a["course"] for a in assignments if a.get("course")})
            ]

        if not assignments:
            return jsonify({"recommendations": [], "prioritized_assignments": []})

        result = prioritize_assignments({
            "courses": courses,
            "assignments": assignments
        })

        recommendations = result.get("recommendations", []) if isinstance(result, dict) else []
        rec_by_id = {
            str(item.get("assignment_id")): item
            for item in recommendations
            if isinstance(item, dict) and item.get("assignment_id") is not None
        }

        prioritized_assignments = []
        for task in assignments:
            rec = rec_by_id.get(str(task["assignment_id"]), {})
            score = rec.get("priority_score", 0)
            rationale = rec.get("rationale", "")

            prioritized_assignments.append({
                **task,
                "ai_priority_score": score,
                "ai_rationale": rationale,
            })

        prioritized_assignments.sort(
            key=lambda t: t["ai_priority_score"] if isinstance(t["ai_priority_score"], (int, float)) else 0,
            reverse=True
        )

        # Optional temporary DB update when requested and DB connection is active
        if persist_temporary and conn is not None:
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
                app.logger.warning(f"Temporary DB update skipped: {update_err}")

        return jsonify({
            "recommendations": recommendations,
            "prioritized_assignments": prioritized_assignments
        })

    except Exception:
        if conn is not None:
            conn.rollback()
        app.logger.exception("AI prioritization failed")
        return jsonify({"error": "Unable to prioritize tasks"}), 503

    finally:
        if conn is not None:
            conn.close()


if __name__ == "__main__":
    app.run(debug=True)
    