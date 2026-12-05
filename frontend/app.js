const byId = (id) => document.getElementById(id);
const statuses = ["Belum mulai", "Dikerjakan", "Selesai"];
const authForm = byId("auth-form");
const taskForm = byId("task-form");
const dialog = byId("task-dialog");
const search = byId("search");
const filter = byId("filter");
let mode = "login";
let tasks = [];

async function api(path, method = "GET", data) {
  const options = { method };
  if (data !== undefined) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(data);
  }
  const response = await fetch("/api/" + path, options);
  const payload = await response.json();
  if (!response.ok) throw new Error(payload.error);
  return payload;
}

function feedback(id, message = "", success = false) {
  const output = byId(id);
  output.textContent = message;
  output.hidden = !message;
  output.classList.toggle("success", success);
}

function showAuth(nextMode, message = "") {
  mode = nextMode;
  const register = mode === "register";
  byId("dashboard").hidden = true;
  byId("logout").hidden = true;
  byId("auth").hidden = false;
  byId("auth-title").textContent = register ? "Buat akun" : "Masuk";
  byId("auth-intro").textContent = register
    ? "Daftar untuk mulai mencatat tugas kuliahmu."
    : "Masuk untuk melihat dan mengelola tugas kuliahmu.";
  byId("name-field").hidden = !register;
  authForm.elements.name.required = register;
  authForm.elements.password.autocomplete = register ? "new-password" : "current-password";
  byId("auth-submit").textContent = register ? "Daftar" : "Masuk";
  byId("switch-copy").textContent = register ? "Sudah punya akun?" : "Belum punya akun?";
  byId("switch-mode").textContent = register ? "Masuk" : "Daftar";
  authForm.reset();
  feedback("auth-error", message, true);
}

async function openDashboard(name) {
  byId("auth").hidden = true;
  byId("dashboard").hidden = false;
  byId("logout").hidden = false;
  byId("welcome").textContent = "Halo, " + name + ".";
  search.value = "";
  filter.value = "";
  await loadTasks();
}

async function loadTasks() {
  try {
    tasks = await api("tasks");
    feedback("dashboard-error");
    renderTasks();
  } catch (error) {
    tasks = [];
    renderTasks();
    byId("empty").hidden = true;
    feedback("dashboard-error", error.message);
  }
}

function renderTasks() {
  const counts = ["count-new", "count-active", "count-done"];
  statuses.forEach((status, index) => {
    byId(counts[index]).textContent = tasks.filter((task) => task.status === status).length;
  });
  const query = search.value.trim().toLocaleLowerCase("id");
  const visible = tasks.filter((task) => {
    const matchesStatus = !filter.value || filter.value === task.status;
    const matchesSearch = (task.title + " " + task.course).toLocaleLowerCase("id").includes(query);
    return matchesStatus && matchesSearch;
  });
  byId("tasks").replaceChildren(...visible.map(taskRow));
  byId("table-wrap").hidden = visible.length === 0;
  const empty = byId("empty");
  empty.hidden = visible.length !== 0;
  empty.textContent = tasks.length ? "Tidak ada tugas yang cocok dengan pencarian." : "Belum ada tugas. Tambahkan tugas pertamamu.";
}

function taskRow(task) {
  const row = document.createElement("tr");
  const name = row.insertCell();
  const title = document.createElement("strong");
  const course = document.createElement("small");
  title.textContent = task.title;
  course.textContent = task.course;
  name.append(title, course);

  const formatter = new Intl.DateTimeFormat("id-ID", { dateStyle: "medium", timeZone: "UTC" });
  row.insertCell().textContent = formatter.format(new Date(task.due_date + "T00:00:00Z"));

  const select = document.createElement("select");
  select.setAttribute("aria-label", "Status " + task.title);
  statuses.forEach((status) => select.add(new Option(status, status)));
  select.value = task.status;
  select.dataset.status = task.status;
  select.addEventListener("change", async () => {
    select.disabled = true;
    try {
      await api("tasks/" + task.id, "PATCH", { status: select.value });
      await loadTasks();
    } catch (error) {
      select.value = task.status;
      feedback("dashboard-error", error.message);
    } finally {
      select.disabled = false;
    }
  });
  row.insertCell().append(select);
  return row;
}

byId("switch-mode").addEventListener("click", () => showAuth(mode === "login" ? "register" : "login"));
search.addEventListener("input", renderTasks);
filter.addEventListener("change", renderTasks);

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = byId("auth-submit");
  const switchButton = byId("switch-mode");
  submit.disabled = true;
  switchButton.disabled = true;
  try {
    const register = mode === "register";
    const data = Object.fromEntries(new FormData(authForm));
    const result = await api(register ? "register" : "login", "POST", data);
    if (register) {
      showAuth("login", "Akun berhasil dibuat. Silakan masuk.");
      authForm.elements.email.value = data.email;
    } else {
      await openDashboard(result.name);
    }
  } catch (error) {
    feedback("auth-error", error.message);
  } finally {
    submit.disabled = false;
    switchButton.disabled = false;
  }
});

byId("logout").addEventListener("click", async () => {
  try {
    await api("logout", "POST", {});
    tasks = [];
    showAuth("login");
  } catch (error) {
    feedback("dashboard-error", error.message);
  }
});

byId("open-task").addEventListener("click", () => {
  taskForm.reset();
  feedback("task-error");
  dialog.showModal();
});
byId("close-task").addEventListener("click", () => dialog.close());

taskForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const submit = taskForm.querySelector("button.primary");
  submit.disabled = true;
  try {
    await api("tasks", "POST", Object.fromEntries(new FormData(taskForm)));
    dialog.close();
    search.value = "";
    filter.value = "";
    await loadTasks();
  } catch (error) {
    feedback("task-error", error.message);
  } finally {
    submit.disabled = false;
  }
});

api("me").then((user) => openDashboard(user.name)).catch(() => showAuth("login"));
