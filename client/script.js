const $ = id => document.getElementById(id);

const CURRENT_USER_ID = 1;
const API_BASE = "";

let tasks = [];
let currentFilter = "all";
let isAiPriorityView = false;
let selectedDate = dateKey(new Date());
let calendarMonth = new Date();
calendarMonth.setDate(1);

$("todayDate").textContent = new Date().toLocaleDateString("en-US", {
    weekday: "long", month: "short", day: "numeric", year: "numeric"
});

function dateKey(date) {
    return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
}

function addItem(parent, className, text, tag = "div") {
    const item = document.createElement(tag);
    item.className = className;
    item.textContent = text;
    parent.appendChild(item);
    return item;
}

function setAiPriorityMode(enabled) {
    isAiPriorityView = enabled;

    const btn = $("aiPriorityBtn");
    const banner = $("aiPriorityBanner");
    if (btn) {
        btn.classList.toggle("active", enabled);
        btn.textContent = enabled ? "↩ Standard View" : "✨ AI Priority View";
    }
    if (banner) {
        banner.hidden = !enabled;
    }

    renderTasks();
}

async function fetchAiPrioritization() {
    const btn = $("aiPriorityBtn");
    if (btn) {
        btn.disabled = true;
        btn.textContent = "Prioritizing...";
    }

    try {
        const res = await fetch(`${API_BASE}/api/ai/prioritize`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                user_id: CURRENT_USER_ID,
                persist_temporary: false,
                tasks
            })
        });

        if (!res.ok) {
            throw new Error(`Server responded with ${res.status}`);
        }

        const data = await res.json();
        const prioritized = Array.isArray(data.prioritized_assignments)
            ? data.prioritized_assignments
            : [];

        const byId = new Map();
        const byTitle = new Map();
        prioritized.forEach((item, idx) => {
            const meta = {
                aiRank: idx + 1,
                aiScore: item.ai_priority_score ?? item.priority_score ?? null,
                aiRationale: item.ai_rationale ?? item.rationale ?? ""
            };
            if (item.assignment_id !== undefined && item.assignment_id !== null) {
                byId.set(String(item.assignment_id), meta);
            }
            if (item.title) {
                byTitle.set(String(item.title).trim().toLowerCase(), meta);
            }
        });

        tasks = tasks.map(t => {
            const match =
                byId.get(String(t.id)) ||
                byTitle.get(t.title.trim().toLowerCase());

            return {
                ...t,
                aiRank: match ? match.aiRank : 9999,
                aiScore: match ? match.aiScore : null,
                aiRationale: match ? match.aiRationale : ""
            };
        });

        const incomplete = tasks
            .filter(t => !t.completed)
            .sort((a, b) => a.aiRank - b.aiRank || a.dueDate.localeCompare(b.dueDate));
        const completed = tasks.filter(t => t.completed);

        tasks = [...incomplete, ...completed];
        setAiPriorityMode(true);
    } catch (err) {
        console.error("AI Priority View error:", err);
        alert("Unable to fetch AI priority recommendations right now.");
        if (btn) {
            btn.textContent = isAiPriorityView ? "↩ Standard View" : "✨ AI Priority View";
        }
    } finally {
        if (btn) {
            btn.disabled = false;
        }
    }
}

function renderTasks() {
    const list = $("taskList");
    list.innerHTML = "";

    const shown = tasks.filter(t =>
        currentFilter === "all" ||
        (currentFilter === "active" && !t.completed) ||
        (currentFilter === "completed" && t.completed)
    );

    if (!shown.length) {
        const empty = addItem(list, "empty-state", "");
        addItem(empty, "empty-icon", "✓");
        addItem(empty, "", "No tasks to show", "h3");
        addItem(empty, "", shown.length === 0 && currentFilter === "completed"
            ? "You haven't completed any tasks yet."
            : "Add a task to get started.", "p");
    }

    const firstIncompleteIndex = shown.findIndex(t => !t.completed);

    shown.forEach((t, index) => {
        const isTackleFirst = isAiPriorityView && !t.completed && index === firstIncompleteIndex;
        const item = addItem(list, isTackleFirst ? "task tackle-first" : "task", "");

        if (isAiPriorityView && !t.completed) {
            const badgeRow = addItem(item, "ai-badges", "");
            if (isTackleFirst) {
                addItem(badgeRow, "tackle-first-badge", "🔥 Tackle First");
            }
            if (t.aiScore !== null && t.aiScore !== undefined) {
                addItem(badgeRow, "ai-score-pill", `AI Score: ${t.aiScore}/100`);
            }
        }

        const top = addItem(item, "task-top", "");
        const check = addItem(top, "task-check", "", "input");
        check.type = "checkbox";
        check.checked = t.completed;
        check.setAttribute("aria-label", "Mark task complete");
        check.addEventListener("change", async () => {
            await updateTask(t.id,check.checked);
        });

        const details = addItem(top, "task-details", "");
        addItem(details, "", t.title, "h3");
        addItem(details, "", t.course, "p");
        addItem(details, "", "Due: " + t.dueDate, "p");
        addItem(details, "priority " + t.priority, "Priority: " + t.priority, "p");
        addItem(details, "", "Estimated time: " + t.minutes + " minutes", "p");

        if (isAiPriorityView && t.aiRationale) {
            addItem(details, "ai-rationale", "💡 " + t.aiRationale, "p");
        }

        const actions = addItem(item, "task-actions", "");
        const complete = addItem(actions, "complete-button",
            t.completed ? "Mark Incomplete" : "Mark Complete", "button");
        complete.addEventListener("click", async () => {
            await updateTask(t.id, !t.completed);
        });

        const remove = addItem(actions, "delete-button", "Delete", "button");
        remove.addEventListener("click", async () => {
            await deleteTask(t.id);
        });
    });

    $("taskCount").textContent = tasks.length + (tasks.length === 1 ? " task" : " tasks");
}

function renderStats() {
    const today = dateKey(new Date());
    $("totalTasks").textContent = tasks.length;
    $("completedTasks").textContent = tasks.filter(t => t.completed).length;
    $("upcomingTasks").textContent = tasks.filter(t =>
        !t.completed && t.dueDate >= today
    ).length;
}

function renderLists() {
    $("courseList").innerHTML = "";
    $("deadlineList").innerHTML = "";

    const courses = [...new Set(tasks.map(t => t.course))];

    if (!courses.length) {
        addItem($("courseList"), "empty-message", "Your courses will appear here.");
    }

    courses.forEach(course => {
        const count = tasks.filter(t => t.course === course).length;
        const item = addItem($("courseList"), "list-item", "");
        addItem(item, "", course, "strong");
        addItem(item, "", count + (count === 1 ? " task" : " tasks"), "span");
    });

    const deadlines = tasks.filter(t => !t.completed)
        .sort((a, b) => a.dueDate.localeCompare(b.dueDate))
        .slice(0, 5);

    if (!deadlines.length) {
        addItem($("deadlineList"), "empty-message", "No upcoming deadlines.");
    }

    deadlines.forEach(t => {
        const item = addItem($("deadlineList"), "list-item", "");
        addItem(item, "", t.title, "strong");
        addItem(item, "", t.course + " · Due " + t.dueDate, "span");
        addItem(item, "priority " + t.priority, t.priority + " priority", "span");
    });
}

function renderCalendar() {
    const grid = $("calendarGrid");
    const schedule = $("dailySchedule");
    grid.innerHTML = "";
    schedule.innerHTML = "";

    $("calendarMonth").textContent = calendarMonth.toLocaleDateString("en-US", {
        month: "long", year: "numeric"
    });

    ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].forEach(day =>
        addItem(grid, "calendar-weekday", day)
    );

    const first = new Date(calendarMonth.getFullYear(), calendarMonth.getMonth(), 1);
    const start = new Date(first);
    start.setDate(start.getDate() - first.getDay());
    const today = dateKey(new Date());

    for (let i = 0; i < 42; i++) {
        const date = new Date(start);
        date.setDate(start.getDate() + i);
        const key = dateKey(date);
        const day = addItem(grid, "calendar-day", "", "button");
        day.type = "button";

        if (date.getMonth() !== calendarMonth.getMonth()) day.classList.add("outside-month");
        if (key === selectedDate) day.classList.add("selected");
        if (key === today) day.classList.add("today");

        addItem(day, "", date.getDate(), "strong");

        const count = tasks.filter(t => t.dueDate === key && !t.completed).length;
        if (count) addItem(day, "", count + (count === 1 ? " task" : " tasks"), "small");

        day.addEventListener("click", () => {
            selectedDate = key;
            calendarMonth = new Date(date.getFullYear(), date.getMonth(), 1);
            renderCalendar();
        });
    }

    $("selectedDateTitle").textContent = "Daily Schedule — " +
        new Date(selectedDate + "T00:00:00").toLocaleDateString("en-US", {
            weekday: "long", month: "long", day: "numeric", year: "numeric"
        });

    const daily = tasks.filter(t => t.dueDate === selectedDate);

    if (!daily.length) {
        addItem(schedule, "empty-message", "No tasks due on this date.");
    }

    daily.forEach(t => {
        const item = addItem(schedule, "list-item", "");
        addItem(item, "", t.title + (t.completed ? " (Completed)" : ""), "strong");
        addItem(item, "", `${t.course} · ${t.minutes} minutes · ${t.priority} priority`, "span");
    });
}

function renderAll() {
    renderTasks();
    renderStats();
    renderLists();
    renderCalendar();
}

async function loadTasks() {
    try {
        const res = await fetch(`${API_BASE}/assignments`);

        if (!res.ok) {
            throw new Error("Unable to load tasks");
        }

        tasks = await res.json();
        renderAll();

    } catch (err) {
        console.error("Error loading tasks:", err);
        alert("Unable to load saved tasks.");
    }
}

async function updateTask(id, completed) {
    try {
        const res = await fetch(`${API_BASE}/assignments/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ completed })
        });

        if (!res.ok) {
            throw new Error("Unable to update task");
        }

        await loadTasks();

    } catch (err) {
        console.error("Error updating task:", err);
        alert("Unable to update task.");
        renderAll();
    }
}

async function deleteTask(id) {
    try {
        const res = await fetch(`${API_BASE}/assignments/${id}`, {
            method: "DELETE"
        });

        if (!res.ok) {
            throw new Error("Unable to delete task");
        }

        await loadTasks();

    } catch (err) {
        console.error("Error deleting task:", err);
        alert("Unable to delete task.");
    }
}

$("taskForm").addEventListener("submit",async event => {
    event.preventDefault();

    const title = $("taskTitle").value.trim();
    const course = $("course").value.trim();
    const dueDate = $("dueDate").value;
    const minutes = Number($("estimatedMinutes").value);

    if (!title || !course || !dueDate || minutes < 1) {
        alert("Please fill in all fields.");
        return;
    }

    const newTask = {
        title,
        course,
        dueDate,
        priority: $("priority").value,
        minutes,
        completed: false,
    };

    try{
        const res = await fetch(`${API_BASE}/assignments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(newTask)
        });
        if (!res.ok) {
            throw new Error("Unable to save task");
        }
    event.target.reset();
    await loadTasks();
    } catch (err) {
        console.error("Error saving task:", err);
        alert("Unable to save task.");
    }
});

if ($("aiPriorityBtn")) {
    $("aiPriorityBtn").addEventListener("click", () => {
        if (isAiPriorityView) {
            setAiPriorityMode(false);
        } else {
            fetchAiPrioritization();
        }
    });
}

if ($("resetOrderBtn")) {
    $("resetOrderBtn").addEventListener("click", () => {
        setAiPriorityMode(false);
    });
}

document.querySelectorAll("[data-filter]").forEach(button => {
    button.addEventListener("click", () => {
        currentFilter = button.dataset.filter;
        document.querySelectorAll("[data-filter]").forEach(b =>
            b.classList.toggle("active", b === button)
        );
        renderTasks();
    });
});

$("prevMonth").addEventListener("click", () => {
    calendarMonth.setMonth(calendarMonth.getMonth() - 1);
    renderCalendar();
});

$("nextMonth").addEventListener("click", () => {
    calendarMonth.setMonth(calendarMonth.getMonth() + 1);
    renderCalendar();
});

document.querySelectorAll("[data-view]").forEach(button => {
    button.addEventListener("click", () => {
        const calendar = button.dataset.view === "calendar";
        $("dashboardView").hidden = calendar;
        $("calendarView").hidden = !calendar;

        document.querySelectorAll("[data-view]").forEach(b =>
            b.classList.toggle("active", b === button)
        );

        if (calendar) renderCalendar();
    });
});

renderAll();
loadTasks();
