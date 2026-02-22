const STORAGE_KEY = "task-scheduler-state-v2";

const state = {
  tasks: [],
  scheduleByDate: {},
  selectedDate: formatDate(new Date()),
  collapsedTaskIds: new Set(),
  searchKeyword: ""
};

const els = {
  taskTree: document.getElementById("task-tree"),
  newTaskForm: document.getElementById("new-task-form"),
  newTaskInput: document.getElementById("new-task-input"),
  taskSearch: document.getElementById("task-search"),
  expandAllBtn: document.getElementById("expand-all-btn"),
  collapseAllBtn: document.getElementById("collapse-all-btn"),
  scheduleDate: document.getElementById("schedule-date"),
  todayBtn: document.getElementById("today-btn"),
  clearDayBtn: document.getElementById("clear-day-btn"),
  taskPoolList: document.getElementById("task-pool-list"),
  scheduleGrid: document.getElementById("schedule-grid"),
  taskTemplate: document.getElementById("task-item-template")
};

init();

function init() {
  loadState();
  bindEvents();
  render();
}

function bindEvents() {
  els.newTaskForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const title = els.newTaskInput.value.trim();
    if (!title) return;
    state.tasks.push(createTask(title));
    els.newTaskInput.value = "";
    persistAndRender();
  });

  els.taskSearch.addEventListener("input", () => {
    state.searchKeyword = els.taskSearch.value.trim().toLowerCase();
    renderTaskTree();
  });

  els.expandAllBtn.addEventListener("click", () => {
    state.collapsedTaskIds.clear();
    renderTaskTree();
  });

  els.collapseAllBtn.addEventListener("click", () => {
    flattenTasks(state.tasks).forEach((t) => state.collapsedTaskIds.add(t.id));
    renderTaskTree();
  });

  els.scheduleDate.addEventListener("change", () => {
    state.selectedDate = els.scheduleDate.value;
    renderSchedule();
  });

  els.todayBtn.addEventListener("click", () => {
    state.selectedDate = formatDate(new Date());
    renderSchedule();
  });

  els.clearDayBtn.addEventListener("click", () => {
    if (!window.confirm("确认清空当天所有时段排期？")) return;
    state.scheduleByDate[state.selectedDate] = {};
    persistAndRender();
  });
}

function createTask(title) {
  return { id: crypto.randomUUID(), title, children: [] };
}

function render() {
  els.scheduleDate.value = state.selectedDate;
  renderTaskTree();
  renderTaskPool();
  renderSchedule();
}

function renderTaskTree() {
  els.taskTree.innerHTML = "";
  if (state.tasks.length === 0) {
    els.taskTree.innerHTML = "<p class='hint'>暂无任务，请先创建任务。</p>";
    return;
  }
  state.tasks.forEach((task) => {
    const node = buildTaskNode(task, null);
    if (node) els.taskTree.appendChild(node);
  });
}

function buildTaskNode(task, parentId) {
  if (!taskMatchesFilter(task, state.searchKeyword)) return null;

  const fragment = els.taskTemplate.content.cloneNode(true);
  const wrapper = fragment.querySelector(".task-item-wrapper");
  const label = fragment.querySelector(".task-label");
  const toggleBtn = fragment.querySelector(".toggle-btn");
  const addSubtaskBtn = fragment.querySelector(".add-subtask-btn");
  const renameTaskBtn = fragment.querySelector(".rename-task-btn");
  const deleteTaskBtn = fragment.querySelector(".delete-task-btn");
  const subtaskList = fragment.querySelector(".subtask-list");

  label.innerHTML = highlight(task.title, state.searchKeyword);

  const hasChildren = task.children.length > 0;
  const collapsed = state.collapsedTaskIds.has(task.id);
  toggleBtn.style.visibility = hasChildren ? "visible" : "hidden";
  toggleBtn.textContent = collapsed ? "▸" : "▾";
  toggleBtn.addEventListener("click", () => {
    if (!hasChildren) return;
    if (collapsed) state.collapsedTaskIds.delete(task.id);
    else state.collapsedTaskIds.add(task.id);
    renderTaskTree();
  });

  addSubtaskBtn.addEventListener("click", () => {
    const name = window.prompt("请输入子任务名称");
    if (!name || !name.trim()) return;
    const target = findTaskById(task.id, state.tasks);
    if (!target) return;
    target.children.push(createTask(name.trim()));
    state.collapsedTaskIds.delete(task.id);
    persistAndRender();
  });

  renameTaskBtn.addEventListener("click", () => {
    const next = window.prompt("请输入新名称", task.title);
    if (!next || !next.trim()) return;
    task.title = next.trim();
    renameTaskInSchedules(task.id, task.title);
    persistAndRender();
  });

  deleteTaskBtn.addEventListener("click", () => {
    const idsToRemove = collectTaskIds(task);
    deleteTask(task.id, parentId);
    removeTasksFromAllSchedules(new Set(idsToRemove));
    idsToRemove.forEach((id) => state.collapsedTaskIds.delete(id));
    persistAndRender();
  });

  if (!collapsed) {
    task.children.forEach((child) => {
      const childNode = buildTaskNode(child, task.id);
      if (childNode) subtaskList.appendChild(childNode);
    });
  }

  return wrapper;
}

function taskMatchesFilter(task, keyword) {
  if (!keyword) return true;
  if (task.title.toLowerCase().includes(keyword)) return true;
  return task.children.some((child) => taskMatchesFilter(child, keyword));
}

function highlight(text, keyword) {
  if (!keyword) return escapeHtml(text);
  const index = text.toLowerCase().indexOf(keyword);
  if (index === -1) return escapeHtml(text);
  const before = escapeHtml(text.slice(0, index));
  const hit = escapeHtml(text.slice(index, index + keyword.length));
  const after = escapeHtml(text.slice(index + keyword.length));
  return `${before}<span class="match">${hit}</span>${after}`;
}

function escapeHtml(str) {
  return str.replace(/[&<>'"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "'": "&#39;", '"': "&quot;" }[c]));
}

function collectTaskIds(task, out = []) {
  out.push(task.id);
  task.children.forEach((child) => collectTaskIds(child, out));
  return out;
}

function deleteTask(taskId, parentId) {
  if (parentId === null) {
    state.tasks = state.tasks.filter((item) => item.id !== taskId);
    return;
  }
  const parent = findTaskById(parentId, state.tasks);
  if (!parent) return;
  parent.children = parent.children.filter((item) => item.id !== taskId);
}

function findTaskById(taskId, list) {
  for (const item of list) {
    if (item.id === taskId) return item;
    const found = findTaskById(taskId, item.children);
    if (found) return found;
  }
  return null;
}

function flattenTasks(list, depth = 0, out = []) {
  list.forEach((item) => {
    out.push({ id: item.id, title: item.title, depth });
    flattenTasks(item.children, depth + 1, out);
  });
  return out;
}

function renderTaskPool() {
  els.taskPoolList.innerHTML = "";
  const flatTasks = flattenTasks(state.tasks);
  if (flatTasks.length === 0) {
    els.taskPoolList.innerHTML = "<p class='hint'>任务池为空。</p>";
    return;
  }
  flatTasks.forEach((task) => {
    const div = document.createElement("div");
    div.className = "draggable-task";
    div.draggable = true;
    div.dataset.taskId = task.id;
    div.textContent = `${"— ".repeat(task.depth)}${task.title}`;
    div.addEventListener("dragstart", (event) => {
      event.dataTransfer.setData("application/json", JSON.stringify({ taskId: task.id, sourceDate: null, sourceSlot: null, sourceIndex: null }));
    });
    els.taskPoolList.appendChild(div);
  });
}

function renderSchedule() {
  els.scheduleDate.value = state.selectedDate;
  els.scheduleGrid.innerHTML = "";

  const slots = generateSlots("08:00", "20:00", 60);
  const daySchedule = getDaySchedule(state.selectedDate);

  slots.forEach((slot) => {
    const row = document.createElement("div");
    row.className = "time-slot";
    const label = document.createElement("div");
    label.className = "time-label";
    label.textContent = slot;
    const content = document.createElement("div");
    content.className = "time-content";
    content.dataset.slot = slot;

    content.addEventListener("dragover", (event) => {
      event.preventDefault();
      content.classList.add("drop-target");
    });
    content.addEventListener("dragleave", () => content.classList.remove("drop-target"));
    content.addEventListener("drop", (event) => {
      event.preventDefault();
      content.classList.remove("drop-target");
      const payload = event.dataTransfer.getData("application/json");
      if (!payload) return;
      const { taskId, sourceDate, sourceSlot, sourceIndex } = JSON.parse(payload);
      const task = findTaskById(taskId, state.tasks);
      if (!task) return;

      const schedule = getDaySchedule(state.selectedDate);
      schedule[slot] ||= [];
      schedule[slot].push({ taskId, title: task.title });

      if (sourceDate && sourceSlot !== null && sourceIndex !== null) {
        const src = getDaySchedule(sourceDate)[sourceSlot] || [];
        src.splice(sourceIndex, 1);
      }
      persistAndRender();
    });

    const scheduled = daySchedule[slot] || [];
    if (scheduled.length > 2) content.classList.add("overbooked");

    scheduled.forEach((entry, index) => {
      const item = document.createElement("div");
      item.className = "scheduled-task";
      item.draggable = true;
      item.addEventListener("dragstart", (event) => {
        event.dataTransfer.setData("application/json", JSON.stringify({ taskId: entry.taskId, sourceDate: state.selectedDate, sourceSlot: slot, sourceIndex: index }));
      });

      const title = document.createElement("span");
      title.textContent = entry.title;
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "remove-scheduled";
      removeBtn.textContent = "移除";
      removeBtn.addEventListener("click", () => {
        const schedule = getDaySchedule(state.selectedDate);
        schedule[slot].splice(index, 1);
        persistAndRender();
      });

      item.append(title, removeBtn);
      content.appendChild(item);
    });

    row.append(label, content);
    els.scheduleGrid.appendChild(row);
  });
}

function getDaySchedule(date) {
  state.scheduleByDate[date] ||= {};
  return state.scheduleByDate[date];
}

function generateSlots(start, end, stepMinutes) {
  const slots = [];
  let current = toMinutes(start);
  const endValue = toMinutes(end);
  while (current <= endValue) {
    slots.push(toClock(current));
    current += stepMinutes;
  }
  return slots;
}

function toMinutes(clock) {
  const [hours, minutes] = clock.split(":").map(Number);
  return hours * 60 + minutes;
}

function toClock(totalMinutes) {
  const h = String(Math.floor(totalMinutes / 60)).padStart(2, "0");
  const m = String(totalMinutes % 60).padStart(2, "0");
  return `${h}:${m}`;
}

function formatDate(date) {
  const tzOffset = date.getTimezoneOffset() * 60000;
  return new Date(date.getTime() - tzOffset).toISOString().slice(0, 10);
}

function renameTaskInSchedules(taskId, title) {
  Object.values(state.scheduleByDate).forEach((daySchedule) => {
    Object.keys(daySchedule).forEach((slot) => {
      daySchedule[slot].forEach((entry) => {
        if (entry.taskId === taskId) entry.title = title;
      });
    });
  });
}

function removeTasksFromAllSchedules(taskIds) {
  Object.values(state.scheduleByDate).forEach((daySchedule) => {
    Object.keys(daySchedule).forEach((slot) => {
      daySchedule[slot] = daySchedule[slot].filter((entry) => !taskIds.has(entry.taskId));
    });
  });
}

function persistAndRender() {
  saveState();
  render();
}

function saveState() {
  localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      tasks: state.tasks,
      scheduleByDate: state.scheduleByDate,
      selectedDate: state.selectedDate,
      collapsedTaskIds: Array.from(state.collapsedTaskIds)
    })
  );
}

function loadState() {
  const raw = localStorage.getItem(STORAGE_KEY);
  if (!raw) return;
  try {
    const parsed = JSON.parse(raw);
    state.tasks = parsed.tasks || [];
    state.scheduleByDate = parsed.scheduleByDate || {};
    state.selectedDate = parsed.selectedDate || state.selectedDate;
    state.collapsedTaskIds = new Set(parsed.collapsedTaskIds || []);
  } catch {
    localStorage.removeItem(STORAGE_KEY);
  }
}
