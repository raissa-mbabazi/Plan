const dayInput = document.getElementById("dayInput");
const dateInput = document.getElementById("dateInput");
const taskInput = document.getElementById("taskInput");
const taskForm = document.getElementById("taskForm");
const formTitle = document.getElementById("formTitle");
const listTitle = document.getElementById("listTitle");
const completedHeading = document.getElementById("completedHeading");
const upcomingHeading = document.getElementById("upcomingHeading");
const activeViewButton = document.getElementById("activeViewButton");
const archiveViewButton = document.getElementById("archiveViewButton");
const prevMonthButton = document.getElementById("prevMonthButton");
const nextMonthButton = document.getElementById("nextMonthButton");
const monthLabel = document.getElementById("monthLabel");
const recurrenceType = document.getElementById("recurrenceType");
const recurrenceEvery = document.getElementById("recurrenceEvery");
const recurrenceCount = document.getElementById("recurrenceCount");
const cancelEditButton = document.getElementById("cancelEditButton");
const selectedDayChip = document.getElementById("selectedDayChip");
const calendarGrid = document.getElementById("calendarGrid");
const activePane = document.getElementById("activePane");
const upcomingPane = document.getElementById("upcomingPane");
const archivePane = document.getElementById("archivePane");
const archiveHeading = document.getElementById("archiveHeading");
const archiveCount = document.getElementById("archiveCount");
const archiveList = document.getElementById("archiveList");
const archiveDateInput = document.getElementById("archiveDateInput");
const clearArchiveSearchButton = document.getElementById("clearArchiveSearchButton");
const completedList = document.getElementById("completedList");
const upcomingList = document.getElementById("upcomingList");
const taskCount = document.getElementById("taskCount");
const todayChip = document.getElementById("todayChip");
const refreshButton = document.getElementById("refreshButton");

const dayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const todayDateValue = getTodayDateValue();
const todayDayName = dayNameFromDate(todayDateValue);
let allTasks = [];
let archivedTasks = [];
let editTaskId = null;
let selectedDateValue = todayDateValue;
let viewMode = "active";
let currentCalendarDate = startOfMonth(todayDateValue);
let archiveSearchDate = "";

function formatDateLabel(value) {
  if (!value) {
    return "";
  }

  const [year, month, day] = value.split("-").map(Number);
  const utcDate = new Date(Date.UTC(year, month - 1, day));
  return utcDate.toLocaleDateString(undefined, {
    weekday: "long",
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}

function getTodayDateValue() {
  return new Date().toISOString().slice(0, 10);
}

function startOfMonth(value) {
  const [year, month] = value.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, 1));
}

function formatMonthLabel(value) {
  return value.toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
}

function dayNameFromDate(value) {
  const [year, month, day] = value.split("-").map(Number);
  const utcDate = new Date(Date.UTC(year, month - 1, day));
  return dayNames[(utcDate.getUTCDay() + 6) % 7];
}

function syncDaySelect() {
  dayInput.innerHTML = dayNames.map((day) => `<option value="${day}">${day}</option>`).join("");
}

function syncDayToDate(value) {
  if (!value) {
    return;
  }

  dayInput.value = dayNameFromDate(value);
}

function setSelectedDate(value) {
  selectedDateValue = value;
  syncDayToDate(value);
  dateInput.value = value;
  selectedDayChip.textContent = `${dayNameFromDate(value)} · ${formatDateLabel(value)}`;
  renderCalendar();
  taskInput.focus();
}

async function fetchTasks() {
  const response = await fetch("/api/tasks");
  return response.json();
}

async function fetchArchivedTasks() {
  const query = archiveSearchDate ? `?date=${encodeURIComponent(archiveSearchDate)}` : "";
  const response = await fetch(`/api/archive/tasks${query}`);
  return response.json();
}

function renderTaskCard(task) {
  return `
    <article class="task-card ${task.is_done ? "done" : ""}" data-id="${task.id}">
      <input class="tick-box" type="checkbox" ${task.is_done ? "checked" : ""} aria-label="Mark task done">
      <div>
        <div class="task-title">${escapeHtml(task.title)}</div>
        <div class="task-meta">
          <span class="task-pill">${escapeHtml(task.day_name)}</span>
          <span>${formatDateLabel(task.task_date)}</span>
          <span>${escapeHtml(task.recurrence_label)}</span>
        </div>
      </div>
      <div class="task-actions">
        <button class="ghost-button" type="button" data-action="edit">Edit</button>
        <button class="ghost-button" type="button" data-action="delete">Delete</button>
      </div>
    </article>
  `;
}

function renderArchiveCard(task) {
  return `
    <article class="task-card archive-card">
      <div>
        <div class="task-title">${escapeHtml(task.title)}</div>
        <div class="archive-meta">
          <span class="task-pill">${escapeHtml(task.day_name)}</span>
          <span>${formatDateLabel(task.task_date)}</span>
          <span>${escapeHtml(task.recurrence_label)}</span>
          <span>Archived ${escapeHtml(task.archived_at || "")}</span>
        </div>
      </div>
    </article>
  `;
}

function renderCalendar() {
  const year = currentCalendarDate.getUTCFullYear();
  const month = currentCalendarDate.getUTCMonth();
  const firstVisible = new Date(Date.UTC(year, month, 1));
  const firstDayIndex = (firstVisible.getUTCDay() + 6) % 7;
  const leadingDays = firstDayIndex;
  const daysInMonth = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  const totalCells = Math.ceil((leadingDays + daysInMonth) / 7) * 7;

  monthLabel.textContent = formatMonthLabel(firstVisible);

  const cells = [];
  for (let index = 0; index < totalCells; index += 1) {
    const dayNumber = index - leadingDays + 1;
    if (dayNumber < 1 || dayNumber > daysInMonth) {
      cells.push('<div class="calendar-day muted" aria-hidden="true"></div>');
      continue;
    }

    const dayValue = new Date(Date.UTC(year, month, dayNumber)).toISOString().slice(0, 10);
    const isToday = dayValue === todayDateValue;
    const isSelected = dayValue === selectedDateValue;
    cells.push(`
      <button type="button" class="calendar-day ${isSelected ? "active" : ""}" data-date="${dayValue}">
        <span class="day-number">${dayNumber}</span>
        <span class="day-note">${isToday ? "Today" : dayNameFromDate(dayValue)}</span>
      </button>
    `);
  }

  calendarGrid.innerHTML = cells.join("");
}

function setViewMode(mode) {
  viewMode = mode;
  const isActive = viewMode === "active";
  activePane.classList.toggle("hidden", !isActive);
  upcomingPane.classList.toggle("hidden", !isActive);
  archivePane.classList.toggle("hidden", isActive);
  activeViewButton.classList.toggle("active-action", isActive);
  archiveViewButton.classList.toggle("active-action", !isActive);
}

function renderTasks(tasks) {
  allTasks = tasks;
  const selectedTasks = tasks.filter((task) => task.task_date === selectedDateValue);
  taskCount.textContent = `${selectedTasks.length} task${selectedTasks.length === 1 ? "" : "s"} saved`;
  selectedDayChip.textContent = `${dayNameFromDate(selectedDateValue)} · ${formatDateLabel(selectedDateValue)}`;
  listTitle.textContent = `${formatDateLabel(selectedDateValue)} details`;
  completedHeading.textContent = `Completed on ${dayNameFromDate(selectedDateValue)}`;
  upcomingHeading.textContent = `Upcoming on ${dayNameFromDate(selectedDateValue)}`;
  renderCalendar();

  if (!selectedTasks.length) {
    completedList.innerHTML = `
      <div class="empty-state">No completed tasks for this day yet.</div>
    `;
    upcomingList.innerHTML = `
      <div class="empty-state">
        No tasks for ${formatDateLabel(selectedDateValue)} yet. Pick that date and add your plans.
      </div>
    `;
    return;
  }

  const completedToday = selectedTasks.filter((task) => task.is_done);
  const upcoming = selectedTasks.filter((task) => !task.is_done);

  completedList.innerHTML = completedToday.length
    ? completedToday.map(renderTaskCard).join("")
    : `<div class="empty-state">No completed tasks for this date.</div>`;

  upcomingList.innerHTML = upcoming.length
    ? upcoming.map(renderTaskCard).join("")
    : `<div class="empty-state">No upcoming tasks for this date.</div>`;
}

function renderArchiveTasks(tasks) {
  archivedTasks = tasks;
  archiveHeading.textContent = "Archive";
  archiveCount.textContent = `${tasks.length} archived task${tasks.length === 1 ? "" : "s"}`;
  archiveList.innerHTML = tasks.length
    ? tasks.map(renderArchiveCard).join("")
    : `<div class="empty-state">No archived tasks yet.</div>`;
}

function escapeHtml(value) {
  return value
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

async function loadTasks() {
  const tasks = await fetchTasks();
  renderTasks(tasks);
  if (viewMode === "archive") {
    const archiveTasks = await fetchArchivedTasks();
    renderArchiveTasks(archiveTasks);
  }
}

async function toggleTask(taskId, isDone) {
  await fetch(`/api/tasks/${taskId}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ is_done: isDone }),
  });
  await loadTasks();
}

async function deleteTask(taskId) {
  await fetch(`/api/tasks/${taskId}`, { method: "DELETE" });
  await loadTasks();
}

function setEditMode(task) {
  editTaskId = task.id;
  formTitle.textContent = "Edit task";
  taskForm.querySelector('button[type="submit"]').textContent = "Save changes";
  cancelEditButton.classList.remove("hidden");
  dayInput.value = task.day_name;
  dateInput.value = task.task_date;
  selectedDateValue = task.task_date;
  currentCalendarDate = startOfMonth(task.task_date);
  renderCalendar();
  taskInput.value = task.title;
  recurrenceType.value = task.recurrence_type;
  recurrenceEvery.value = task.recurrence_every;
  recurrenceCount.value = task.recurrence_count;
}

function resetEditMode() {
  editTaskId = null;
  formTitle.textContent = "Add a task";
  taskForm.querySelector('button[type="submit"]').textContent = "Add to plan";
  cancelEditButton.classList.add("hidden");
  taskForm.reset();
  syncDaySelect();
  dateInput.value = getTodayDateValue();
  selectedDateValue = dateInput.value;
  syncDayToDate(dateInput.value);
  recurrenceType.value = "none";
  recurrenceEvery.value = 1;
  recurrenceCount.value = 1;
}

taskForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const selectedDate = dateInput.value || getTodayDateValue();
  const payload = {
    date: selectedDate,
    day_name: dayInput.value,
    title: taskInput.value.trim(),
    recurrence_type: recurrenceType.value,
    recurrence_every: Number(recurrenceEvery.value || 1),
    recurrence_count: Number(recurrenceCount.value || 1),
  };

  const response = await fetch(editTaskId ? `/api/tasks/${editTaskId}` : "/api/tasks", {
    method: editTaskId ? "PATCH" : "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  if (response.ok) {
    resetEditMode();
    await loadTasks();
  }
});

function findTaskById(taskId) {
  return allTasks.find((task) => String(task.id) === String(taskId));
}

function handleAction(taskCard, action) {
  const task = findTaskById(taskCard.dataset.id);
  if (!task) {
    return;
  }

  if (action === "edit") {
    setEditMode(task);
  }
}

function bindTaskArea(listElement) {
  listElement.addEventListener("change", async (event) => {
    if (!event.target.classList.contains("tick-box")) {
      return;
    }

    const taskCard = event.target.closest(".task-card");
    if (!taskCard) {
      return;
    }

    await toggleTask(taskCard.dataset.id, event.target.checked);
  });

  listElement.addEventListener("click", async (event) => {
    const actionButton = event.target.closest("[data-action]");
    if (!actionButton) {
      return;
    }

    const taskCard = actionButton.closest(".task-card");
    if (!taskCard) {
      return;
    }

    const action = actionButton.dataset.action;
    if (action === "delete") {
      await deleteTask(taskCard.dataset.id);
      return;
    }

    handleAction(taskCard, action);
  });
}

bindTaskArea(completedList);
bindTaskArea(upcomingList);

cancelEditButton.addEventListener("click", () => {
  resetEditMode();
});

dateInput.addEventListener("change", () => {
  selectedDateValue = dateInput.value;
  currentCalendarDate = startOfMonth(dateInput.value);
  syncDayToDate(dateInput.value);
  renderCalendar();
  loadTasks();
});
refreshButton.addEventListener("click", loadTasks);
activeViewButton.addEventListener("click", () => {
  setViewMode("active");
  loadTasks();
});

archiveViewButton.addEventListener("click", async () => {
  setViewMode("archive");
  await loadTasks();
});

prevMonthButton.addEventListener("click", () => {
  currentCalendarDate = new Date(Date.UTC(currentCalendarDate.getUTCFullYear(), currentCalendarDate.getUTCMonth() - 1, 1));
  renderCalendar();
});

nextMonthButton.addEventListener("click", () => {
  currentCalendarDate = new Date(Date.UTC(currentCalendarDate.getUTCFullYear(), currentCalendarDate.getUTCMonth() + 1, 1));
  renderCalendar();
});

calendarGrid.addEventListener("click", (event) => {
  const button = event.target.closest("[data-date]");
  if (!button) {
    return;
  }

  setSelectedDate(button.dataset.date);
  setViewMode("active");
  document.getElementById("taskForm").scrollIntoView({ behavior: "smooth", block: "start" });
  loadTasks();
});

archiveDateInput.addEventListener("change", async () => {
  archiveSearchDate = archiveDateInput.value;
  if (viewMode === "archive") {
    await loadTasks();
  }
});

clearArchiveSearchButton.addEventListener("click", async () => {
  archiveSearchDate = "";
  archiveDateInput.value = "";
  if (viewMode === "archive") {
    await loadTasks();
  }
});

function scheduleMidnightRefresh() {
  const now = new Date();
  const nextMidnight = new Date(now);
  nextMidnight.setHours(24, 0, 0, 0);
  const delay = nextMidnight.getTime() - now.getTime();

  window.setTimeout(async () => {
    await loadTasks();
    scheduleMidnightRefresh();
  }, delay);
}

function initialize() {
  syncDaySelect();
  dateInput.value = todayDateValue;
  syncDayToDate(todayDateValue);
  todayChip.textContent = formatDateLabel(todayDateValue);
  selectedDayChip.textContent = `${todayDayName} · ${formatDateLabel(todayDateValue)}`;
  renderCalendar();
  setViewMode("active");
  loadTasks();
  scheduleMidnightRefresh();
}

initialize();