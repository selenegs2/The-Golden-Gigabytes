import json
import os
from datetime import datetime, date
from openai import OpenAI, RateLimitError

client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


def _normalize_tasks(tasks):
    """Ensure tasks is a list of dicts, even if passed as a JSON string or plain strings."""
    if isinstance(tasks, str):
        try:
            tasks = json.loads(tasks)
        except json.JSONDecodeError:
            tasks = [tasks]

    if not isinstance(tasks, list):
        return []

    normalized = []
    for idx, item in enumerate(tasks, start=1):
        if isinstance(item, str):
            try:
                parsed = json.loads(item)
                if isinstance(parsed, dict):
                    normalized.append(parsed)
                    continue
            except json.JSONDecodeError:
                pass
            normalized.append({
                "id": idx,
                "title": item,
                "priority": "medium",
                "due_date": None
            })
        elif isinstance(item, dict):
            normalized.append(item)
    return normalized


def _local_fallback_prioritize(tasks):
    """Rule-based backup ranking when OpenAI API credits are unavailable."""
    today = date.today()
    priority_weights = {"high": 35, "medium": 20, "low": 10}
    ranked = []

    for task in tasks:
        prio = str(task.get("priority", "medium")).lower()
        score = priority_weights.get(prio, 20)
        due_str = task.get("due_date") or task.get("dueDate")
        reason_parts = [f"{prio.capitalize()} priority"]

        if due_str:
            try:
                due_dt = datetime.strptime(str(due_str)[:10], "%Y-%m-%d").date()
                days_left = (due_dt - today).days
                if days_left < 0:
                    score += 60
                    reason_parts.append(f"overdue by {abs(days_left)} day(s)")
                elif days_left == 0:
                    score += 55
                    reason_parts.append("due today")
                elif days_left <= 2:
                    score += 45
                    reason_parts.append(f"due in {days_left} day(s)")
                elif days_left <= 7:
                    score += 25
                    reason_parts.append(f"due in {days_left} days")
                else:
                    score += 10
                    reason_parts.append(f"due {due_str}")
            except ValueError:
                pass

        ranked.append({
            "id": task.get("id"),
            "ai_score": min(score, 100),
            "rationale": f"{' — '.join(reason_parts)}. Tackle earlier items first to avoid deadline crunch."
        })

    ranked.sort(key=lambda item: item["ai_score"], reverse=True)
    return {
        "summary": "Prioritized by urgency, deadline proximity, and task priority level.",
        "prioritized_tasks": ranked
    }


def prioritize_assignments(tasks):
    clean_tasks = _normalize_tasks(tasks)
    if not clean_tasks:
        return {"summary": "No pending tasks to prioritize.", "prioritized_tasks": []}

    prompt = (
        "You are an academic productivity assistant for college students. "
        "Rank these tasks from most urgent/important to least urgent. "
        "Return valid JSON with keys: 'summary' (1 short sentence) and "
        "'prioritized_tasks' (list of objects with 'id', 'ai_score' 1-100, and 'rationale' under 18 words).\n\n"
        f"Tasks: {json.dumps(clean_tasks)}"
    )

    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3
        )
        return json.loads(response.choices[0].message.content)
    except RateLimitError:
        return _local_fallback_prioritize(clean_tasks)
    