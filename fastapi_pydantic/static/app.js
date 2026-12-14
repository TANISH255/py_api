const PAGE_SIZE = 6;
const AVATAR_COLORS = [
  ["#eeeaff", "#6558c8"],
  ["#ffede3", "#bd7448"],
  ["#e6f5ee", "#4b9e75"],
  ["#e9f1ff", "#5079b6"],
  ["#fff1e0", "#b7813f"],
  ["#fce9f0", "#b45c80"],
];

const state = {
  students: [],
  visibleStudents: [],
  pageStudents: [],
  totalResults: 0,
  page: 1,
  editingId: null,
  toastTimer: null,
};

const elements = {
  rows: document.querySelector("#student-rows"),
  emptyState: document.querySelector("#empty-state"),
  search: document.querySelector("#search-input"),
  course: document.querySelector("#course-filter"),
  sort: document.querySelector("#sort-select"),
  dialog: document.querySelector("#student-dialog"),
  form: document.querySelector("#student-form"),
  error: document.querySelector("#form-error"),
  save: document.querySelector("#save-student"),
  toast: document.querySelector("#toast"),
};

function gradeFor(marks) {
  if (marks >= 90) return "A";
  if (marks >= 80) return "B";
  if (marks >= 70) return "C";
  if (marks >= 60) return "D";
  return "F";
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[character]);
}

function initialsFor(name) {
  return String(name)
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0))
    .join("")
    .toUpperCase();
}

function normalizeStudents(data) {
  const entries = Array.isArray(data) ? data.map((student) => [student.id, student]) : Object.entries(data);
  return entries.map(([id, student]) => ({
    ...student,
    id,
    age: Number(student.age),
    marks: Number(student.marks),
  }));
}

function matchesSearch(student, search) {
  return !search || [student.id, student.name, student.email, student.course]
    .some((value) => String(value ?? "").toLowerCase().includes(search));
}

function renderStats() {
  const count = state.students.length;
  const average = count
    ? Math.round(state.students.reduce((total, student) => total + student.marks, 0) / count)
    : 0;
  const courses = new Set(state.students.map((student) => student.course.toLowerCase()));
  const topPerformers = state.students.filter((student) => student.marks >= 90).length;

  document.querySelector("#total-students").textContent = count;
  document.querySelector("#average-score").textContent = average;
  document.querySelector("#total-courses").textContent = courses.size;
  document.querySelector("#top-performers").textContent = topPerformers;
  document.querySelector("#nav-count").textContent = count;
}

function renderCourseOptions() {
  const selectedCourse = elements.course.value;
  const courses = [...new Set(state.students.map((student) => student.course))]
    .sort((first, second) => first.localeCompare(second, undefined, { sensitivity: "base" }));

  elements.course.innerHTML = '<option value="">All courses</option>';
  for (const course of courses) {
    const option = document.createElement("option");
    option.value = course;
    option.textContent = course;
    elements.course.append(option);
  }
  elements.course.value = courses.includes(selectedCourse) ? selectedCourse : "";
}

function renderStudents() {
  const pageCount = Math.max(1, Math.ceil(state.totalResults / PAGE_SIZE));
  const firstIndex = state.totalResults ? (state.page - 1) * PAGE_SIZE : 0;

  document.querySelector("#table-total").textContent = state.totalResults;
  document.querySelector("#results-label").textContent = state.totalResults
    ? `Showing ${firstIndex + 1}–${Math.min(firstIndex + PAGE_SIZE, state.totalResults)} of ${state.totalResults} students`
    : "Showing 0 students";
  document.querySelector("#page-label").textContent = `${state.page} / ${pageCount}`;
  document.querySelector("#previous-page").disabled = state.page <= 1;
  document.querySelector("#next-page").disabled = state.page >= pageCount || state.totalResults === 0;
  elements.emptyState.hidden = state.totalResults !== 0;
  elements.rows.hidden = state.totalResults === 0;

  elements.rows.innerHTML = state.pageStudents.map((student) => {
    const color = AVATAR_COLORS[student.name.charCodeAt(0) % AVATAR_COLORS.length];
    const scoreClass = student.marks >= 90 ? "score-high" : student.marks < 60 ? "score-low" : "";
    const grade = gradeFor(student.marks);
    return `
      <tr>
        <td>
          <div class="student-cell">
            <span class="student-avatar" style="background:${color[0]};color:${color[1]}">${escapeHtml(initialsFor(student.name))}</span>
            <span class="student-details">
              <span class="student-name">${escapeHtml(student.name)} <span class="student-id">${escapeHtml(student.id)}</span></span>
              <span class="student-email">${escapeHtml(student.email || "No email provided")}</span>
            </span>
          </div>
        </td>
        <td><span class="course-pill" title="${escapeHtml(student.course)}">${escapeHtml(student.course)}</span></td>
        <td>${escapeHtml(student.age)} yrs</td>
        <td>
          <div class="score-cell">
            <span class="score-track"><span class="score-fill ${scoreClass}" style="width:${student.marks}%"></span></span>
            <span class="score-number">${student.marks}%</span>
          </div>
        </td>
        <td><span class="grade-pill grade-${grade.toLowerCase()}">${grade}</span></td>
        <td>
          <span class="row-actions">
            <button class="icon-button" type="button" data-action="edit" data-id="${escapeHtml(student.id)}" aria-label="Edit ${escapeHtml(student.name)}" title="Edit">✎</button>
            <button class="icon-button delete" type="button" data-action="delete" data-id="${escapeHtml(student.id)}" aria-label="Delete ${escapeHtml(student.name)}" title="Delete">⌫</button>
          </span>
        </td>
      </tr>`;
  }).join("");
}

function render() {
  renderStats();
  renderCourseOptions();
  renderStudents();
}

function showToast(message, isError = false) {
  window.clearTimeout(state.toastTimer);
  elements.toast.textContent = message;
  elements.toast.classList.toggle("toast-error", isError);
  elements.toast.classList.add("visible");
  state.toastTimer = window.setTimeout(() => elements.toast.classList.remove("visible"), 3200);
}

async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = body?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => `${item.loc?.slice(-1)[0] ?? "Field"}: ${item.msg}`).join(". ")
      : detail || body?.message || `Request failed (${response.status})`;
    throw new Error(message);
  }
  return body;
}

const api = {
  listStudents: () => request("/students"),
  getStudent: (id) => request(`/student/${encodeURIComponent(id)}`),
  filterStudents: (course) => request(`/filter?${new URLSearchParams({ course })}`),
  sortStudents: (field, order) => request(`/sort?${new URLSearchParams({ sort_by: field, order })}`),
  paginateStudents: (page) => request(`/paginate?${new URLSearchParams({ page, limit: PAGE_SIZE })}`),
  createStudent: (student) => request("/create", { method: "POST", body: JSON.stringify(student) }),
  updateStudent: (id, student) => request(`/update/${encodeURIComponent(id)}`, {
    method: "PUT",
    body: JSON.stringify(student),
  }),
  deleteStudent: (id) => request(`/delete/${encodeURIComponent(id)}`, { method: "DELETE" }),
};

async function refreshTable() {
  const search = elements.search.value.trim().toLowerCase();
  const course = elements.course.value;
  const [sortField, sortOrder] = elements.sort.value.split(":");

  try {
    if (!search && !course && sortField === "default") {
      const result = await api.paginateStudents(state.page);
      const pageCount = Math.max(1, Math.ceil(result.total_records / PAGE_SIZE));
      if (state.page > pageCount) {
        state.page = pageCount;
        return refreshTable();
      }
      state.visibleStudents = state.students;
      state.pageStudents = normalizeStudents(result.students);
      state.totalResults = result.total_records;
      renderStudents();
      return;
    }

    let students = course
      ? normalizeStudents(await api.filterStudents(course))
      : state.students;

    if (sortField && sortField !== "default") {
      const sortedStudents = normalizeStudents(await api.sortStudents(sortField, sortOrder));
      if (course) {
        const matchingIds = new Set(students.map((student) => student.id.toLowerCase()));
        students = sortedStudents.filter((student) => matchingIds.has(student.id.toLowerCase()));
      } else {
        students = sortedStudents;
      }
    }

    state.visibleStudents = students.filter((student) => matchesSearch(student, search));
    const pageCount = Math.max(1, Math.ceil(state.visibleStudents.length / PAGE_SIZE));
    state.page = Math.min(state.page, pageCount);
    state.totalResults = state.visibleStudents.length;
    const start = (state.page - 1) * PAGE_SIZE;
    state.pageStudents = state.visibleStudents.slice(start, start + PAGE_SIZE);
    renderStudents();
  } catch (error) {
    state.visibleStudents = [];
    state.pageStudents = [];
    state.totalResults = 0;
    renderStudents();
    showToast(`Could not load students: ${error.message}`, true);
  }
}

async function loadStudents() {
  try {
    state.students = normalizeStudents(await api.listStudents());
    renderStats();
    renderCourseOptions();
    await refreshTable();
  } catch (error) {
    showToast(`Could not load students: ${error.message}`, true);
    state.students = [];
    state.visibleStudents = [];
    state.pageStudents = [];
    state.totalResults = 0;
    renderStats();
    renderStudents();
    elements.emptyState.hidden = false;
    elements.emptyState.querySelector("strong").textContent = "Could not load students";
    elements.emptyState.querySelector("p").textContent = "Check that the FastAPI server is running, then refresh.";
  }
}

function openDialog(student = null) {
  state.editingId = student?.id ?? null;
  elements.form.reset();
  elements.error.hidden = true;
  elements.error.textContent = "";
  document.querySelector("#dialog-title").textContent = student ? "Edit student" : "Add a student";
  document.querySelector("#dialog-description").textContent = student
    ? "Update this student's classroom details."
    : "Add someone new to your classroom.";
  elements.save.textContent = student ? "Save changes" : "Add student";
  const idField = elements.form.elements.namedItem("id");
  idField.disabled = Boolean(student);
  document.querySelector("#student-id-field").hidden = Boolean(student);

  if (student) {
    for (const field of ["name", "email", "course", "age", "marks"]) {
      elements.form.elements.namedItem(field).value = student[field];
    }
  }
  elements.dialog.showModal();
  elements.form.elements.namedItem(student ? "name" : "id").focus();
}

async function editStudent(id) {
  try {
    const student = await api.getStudent(id);
    openDialog({ ...student, id });
  } catch (error) {
    showToast(`Could not load student: ${error.message}`, true);
  }
}

function closeDialog() {
  elements.dialog.close();
}

async function submitStudent(event) {
  event.preventDefault();
  elements.error.hidden = true;
  const formData = new FormData(elements.form);
  const payload = {
    name: String(formData.get("name")).trim(),
    email: String(formData.get("email")).trim(),
    course: String(formData.get("course")).trim(),
    age: Number(formData.get("age")),
    marks: Number(formData.get("marks")),
  };

  try {
    if (state.editingId) {
      await api.updateStudent(state.editingId, payload);
      showToast("Student details updated.");
    } else {
      payload.id = String(formData.get("id")).trim();
      await api.createStudent(payload);
      showToast("Student added to your classroom.");
    }
    closeDialog();
    await loadStudents();
  } catch (error) {
    elements.error.textContent = error.message;
    elements.error.hidden = false;
  }
}

async function deleteStudent(id) {
  const student = state.students.find((item) => item.id === id);
  if (!student || !window.confirm(`Remove ${student.name} from your classroom? This cannot be undone.`)) return;

  try {
    await api.deleteStudent(id);
    showToast(`${student.name} was removed.`);
    await loadStudents();
  } catch (error) {
    showToast(`Could not remove student: ${error.message}`, true);
  }
}

function exportStudents() {
  const students = state.visibleStudents;
  const columns = ["id", "name", "email", "course", "age", "marks", "grade"];
  const csvCell = (value) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [
    columns.join(","),
    ...students.map((student) => columns.map((column) => csvCell(
      column === "grade" ? gradeFor(student.marks) : student[column],
    )).join(",")),
  ].join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "classroom-students.csv";
  link.click();
  URL.revokeObjectURL(url);
  showToast(`Exported ${students.length} student${students.length === 1 ? "" : "s"}.`);
}

elements.search.addEventListener("input", () => {
  state.page = 1;
  refreshTable();
});
elements.course.addEventListener("change", () => {
  state.page = 1;
  refreshTable();
});
elements.sort.addEventListener("change", () => {
  state.page = 1;
  refreshTable();
});
elements.rows.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) return;
  if (button.dataset.action === "edit") {
    editStudent(button.dataset.id);
  } else if (button.dataset.action === "delete") {
    deleteStudent(button.dataset.id);
  }
});
document.querySelector("#add-student-button").addEventListener("click", () => openDialog());
document.querySelector("#close-dialog").addEventListener("click", closeDialog);
document.querySelector("#cancel-dialog").addEventListener("click", closeDialog);
document.querySelector("#previous-page").addEventListener("click", () => {
  state.page -= 1;
  refreshTable();
});
document.querySelector("#next-page").addEventListener("click", () => {
  state.page += 1;
  refreshTable();
});
document.querySelector("#export-button").addEventListener("click", exportStudents);
elements.form.addEventListener("submit", submitStudent);
elements.dialog.addEventListener("click", (event) => {
  if (event.target === elements.dialog) closeDialog();
});
document.addEventListener("keydown", (event) => {
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    elements.search.focus();
  }
});

document.querySelector("#today-date").textContent = new Intl.DateTimeFormat("en", {
  month: "short",
  day: "numeric",
  year: "numeric",
}).format(new Date());
document.querySelector("#current-year").textContent = new Date().getFullYear();
loadStudents();
