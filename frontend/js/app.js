import { api, getToken, setToken } from "./api.js";
import { renderTelemetryChart } from "./charts.js";

const PRESETS = {
  arid: {
    Soil_Moisture: 18,
    Soil_Humidity: 24,
    Temperature: 36,
    Air_temperature_C: 37,
    Air_humidity_: 28,
    rainfall: 0,
    Wind_speed_Kmh: 16,
    Pressure_KPa: 100.8,
    Time: 14,
    faults: [],
  },
  optimal: {
    Soil_Moisture: 64,
    Soil_Humidity: 68,
    Temperature: 21,
    Air_temperature_C: 22,
    Air_humidity_: 62,
    rainfall: 2.5,
    Wind_speed_Kmh: 7,
    Pressure_KPa: 101.6,
    Time: 7,
    faults: [],
  },
  rain: {
    Soil_Moisture: 86,
    Soil_Humidity: 88,
    Temperature: 17,
    Air_temperature_C: 16,
    Air_humidity_: 91,
    rainfall: 34,
    Wind_speed_Kmh: 24,
    Pressure_KPa: 99.7,
    Time: 18,
    faults: [],
  },
  fault: {
    Soil_Moisture: 27,
    Soil_Humidity: 32,
    Temperature: 31,
    Air_temperature_C: 32,
    Air_humidity_: 38,
    rainfall: 0,
    Wind_speed_Kmh: 12,
    Pressure_KPa: 101.1,
    Time: 12,
    faults: ["SM-01", "RAIN-01"],
  },
};

const state = {
  user: null,
  page: 1,
  pageSize: 8,
  total: 0,
  rows: [],
  socket: null,
};

const $ = (sel) => document.querySelector(sel);

function toast(message, isError = false) {
  const container = $("#toast-container");
  const el = document.createElement("div");
  el.className = `toast${isError ? " error" : ""}`;
  el.textContent = message;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4000);
}

function formatTime(iso) {
  if (!iso) return "Just now";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? String(iso) : d.toLocaleString();
}

function updateDecisionHero(record, confidence = null, recommendation = null) {
  const card = $("#decision-card");
  const title = $("#decision-title");
  const desc = $("#decision-desc");
  const badge = $("#decision-badge");
  const confEl = $("#decision-confidence");
  const sensorsEl = $("#decision-sensors");
  const updatedEl = $("#decision-updated");

  card.classList.remove("irrigate", "optimal");

  if (!record || record.prediction === undefined || record.prediction === null) {
    title.textContent = "Awaiting Telemetry";
    badge.className = "badge badge-neutral";
    badge.textContent = "STANDBY";
    return;
  }

  const irrigate = Number(record.prediction) === 1;
  card.classList.add(irrigate ? "irrigate" : "optimal");
  title.textContent = irrigate ? "Irrigate Now" : "Optimal Moisture";
  badge.className = `badge ${irrigate ? "badge-irrigate" : "badge-optimal"}`;
  badge.textContent = irrigate ? "ACTION: IRRIGATE" : "STATUS: HOLD";
  desc.textContent =
    recommendation ||
    (irrigate
      ? "LightGBM detected soil moisture deficit. Valve activation recommended."
      : "Soil and weather conditions are balanced. Holding irrigation saves water.");

  confEl.textContent = confidence !== null && confidence !== undefined ? `${(confidence * 100).toFixed(1)}%` : "Model Active";
  sensorsEl.textContent =
    record.number_of_working_sensors !== undefined && record.number_of_working_sensors !== null
      ? `${record.number_of_working_sensors} online`
      : "Dry-Run";
  updatedEl.textContent = formatTime(record.received_at || new Date().toISOString());

  // Update KPI cards
  const setKpi = (id, val, suffix = "") => {
    const el = $(id);
    if (el) el.textContent = val !== undefined && val !== null ? `${Number(val).toFixed(1)}${suffix}` : "—";
  };
  setKpi("#kpi-soil-moisture", record.Soil_Moisture, "%");
  setKpi("#kpi-soil-humidity", record.Soil_Humidity, "%");
  setKpi("#kpi-soil-temp", record.Temperature, "°C");
  setKpi("#kpi-air", record.Air_temperature_C, "°C");
  setKpi("#kpi-rainfall", record.rainfall, " mm");
  setKpi("#kpi-wind", record.Wind_speed_Kmh, " km/h");

  $("#kpi-air-sub").textContent = `Humidity: ${record.Air_humidity_ ?? "—"}%`;
  $("#kpi-pressure-sub").textContent = `Pressure: ${record.Pressure_KPa ?? "—"} kPa`;
  $("#kpi-time-sub").textContent = `Cycle Hour: ${record.Time ?? "—"}h`;

  $("#bar-soil-moisture").style.width = `${Math.max(0, Math.min(100, record.Soil_Moisture ?? 0))}%`;
  $("#bar-soil-humidity").style.width = `${Math.max(0, Math.min(100, record.Soil_Humidity ?? 0))}%`;
  $("#bar-soil-temp").style.width = `${Math.max(0, Math.min(100, ((record.Temperature ?? 0) / 50) * 100))}%`;
}

function updateStats(stats) {
  const rate = Number(stats.irrigation_rate_percent || 0);
  const circumference = 301.59;
  const offset = circumference - (rate / 100) * circumference;

  $("#rate-ring").style.strokeDashoffset = String(offset);
  $("#stat-rate").textContent = `${rate.toFixed(1)}%`;
  $("#stat-total").textContent = String(stats.total_readings ?? 0);
  $("#stat-irr-count").textContent = String(stats.irrigation_needed_count ?? 0);
  $("#stat-avg-moisture").textContent =
    stats.avg_soil_moisture !== null && stats.avg_soil_moisture !== undefined
      ? `${stats.avg_soil_moisture}%`
      : "—";
  $("#stat-faults").textContent = String(stats.non_working_sensor_events ?? 0);
}

function renderHistoryTable(rows) {
  const tbody = $("#history-tbody");
  tbody.innerHTML = "";

  if (!rows || rows.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 8;
    td.className = "empty-cell";
    td.textContent = state.user
      ? "No telemetry records match the current filter."
      : "Sign in to inspect persisted telemetry history.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  rows.forEach((row) => {
    const tr = document.createElement("tr");

    const cells = [
      `#${row.id}`,
      formatTime(row.received_at),
      `${row.Soil_Moisture ?? "—"}%`,
      `${row.Soil_Humidity ?? "—"}%`,
      `${row.Air_temperature_C ?? "—"}°C`,
      `${row.rainfall ?? "—"} mm`,
    ];

    cells.forEach((text) => {
      const td = document.createElement("td");
      td.textContent = text;
      tr.appendChild(td);
    });

    const decisionTd = document.createElement("td");
    const badge = document.createElement("span");
    const irr = Number(row.prediction) === 1;
    badge.className = `badge ${irr ? "badge-irrigate" : "badge-optimal"}`;
    badge.textContent = irr ? "IRRIGATE" : "HOLD";
    decisionTd.appendChild(badge);
    tr.appendChild(decisionTd);

    const faultTd = document.createElement("td");
    const faults = (row.non_working_sensors || []).map((f) => f.sensor_name);
    faultTd.textContent = faults.length > 0 ? faults.join(", ") : "None";
    tr.appendChild(faultTd);

    tbody.appendChild(tr);
  });
}

function renderFaultList(items) {
  const ul = $("#fault-list");
  ul.innerHTML = "";

  if (!items || items.length === 0) {
    const li = document.createElement("li");
    li.className = "empty-cell";
    li.textContent = state.user ? "All sensors healthy. No faults logged." : "Sign in to view hardware faults.";
    ul.appendChild(li);
    return;
  }

  items.slice(0, 20).forEach((item) => {
    const li = document.createElement("li");
    li.className = "fault-item";

    const name = document.createElement("strong");
    name.textContent = item.sensor_name;

    const meta = document.createElement("span");
    meta.className = "mono";
    meta.textContent = `Reading #${item.sensor_data_id}`;

    li.append(name, meta);
    ul.appendChild(li);
  });
}

function readSimulatorForm() {
  const form = $("#sim-form");
  const data = {};
  form.querySelectorAll('input[type="range"]').forEach((input) => {
    data[input.name] = parseFloat(input.value);
  });
  const faults = Array.from(form.querySelectorAll('input[name="faults"]:checked')).map(
    (cb) => cb.value
  );
  return { features: data, faults };
}

function applyPreset(name) {
  const preset = PRESETS[name];
  if (!preset) return;
  const form = $("#sim-form");
  form.querySelectorAll('input[type="range"]').forEach((input) => {
    if (preset[input.name] !== undefined) {
      input.value = preset[input.name];
      const label = $(`#val-${input.name}`);
      if (label) label.textContent = String(preset[input.name]);
    }
  });
  form.querySelectorAll('input[name="faults"]').forEach((cb) => {
    cb.checked = preset.faults.includes(cb.value);
  });
}

function connectSocket() {
  if (state.socket) {
    state.socket.disconnect();
    state.socket = null;
  }

  const token = getToken();
  const pillDot = $("#socket-pill .dot");
  const pillText = $("#socket-text");

  if (!token || typeof window.io !== "function") {
    pillDot.className = "dot dot-muted";
    pillText.textContent = token ? "Stream Unavailable" : "Sign In for Stream";
    return;
  }

  const socket = window.io("/", {
    path: "/socket.io",
    auth: { token },
  });

  socket.on("connect", () => {
    pillDot.className = "dot dot-ok";
    pillText.textContent = "Live Stream";
  });

  socket.on("disconnect", () => {
    pillDot.className = "dot dot-warn";
    pillText.textContent = "Disconnected";
  });

  socket.on("sensor_data", (payload) => {
    toast(`Live telemetry received (#${payload.id})`);
    updateDecisionHero(payload);
    loadProtectedData();
  });

  state.socket = socket;
}

async function checkHealth() {
  try {
    const h = await api.health();
    const ok = h.status === "ok";
    $("#health-pill .dot").className = `dot ${ok ? "dot-ok" : "dot-warn"}`;
    $("#health-text").textContent = ok ? "API & Model Ready" : "Degraded";
  } catch {
    $("#health-pill .dot").className = "dot dot-err";
    $("#health-text").textContent = "API Offline";
  }
}

async function loadProtectedData() {
  if (!getToken()) return;

  try {
    const startDate = $("#filter-start").value || undefined;
    const endDate = $("#filter-end").value || undefined;

    const [stats, history, faults] = await Promise.all([
      api.getStats(),
      api.getSensorData({ page: state.page, pageSize: state.pageSize, startDate, endDate }),
      api.getNonWorkingSensors(),
    ]);

    updateStats(stats);
    state.rows = history.results || [];
    state.total = history.total || 0;

    renderHistoryTable(state.rows);
    renderTelemetryChart($("#telemetry-chart"), state.rows);
    renderFaultList(faults.results || []);

    if (state.rows.length > 0 && state.page === 1) {
      updateDecisionHero(state.rows[0]);
    }

    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    $("#page-info").textContent = `Page ${state.page} of ${totalPages} (${state.total} records)`;
    $("#prev-page-btn").disabled = state.page <= 1;
    $("#next-page-btn").disabled = state.page >= totalPages;
  } catch (err) {
    if (err.status === 401) {
      signOut(false);
    } else {
      toast(err.message, true);
    }
  }
}

function updateAuthUI() {
  const authArea = $("#auth-area");
  const banner = $("#auth-banner");
  const purgeBtn = $("#purge-btn");

  authArea.innerHTML = "";
  if (state.user) {
    banner.hidden = true;
    purgeBtn.hidden = !state.user.is_superuser;

    const pill = document.createElement("span");
    pill.className = "status-pill";
    pill.textContent = `@${state.user.username}`;

    const outBtn = document.createElement("button");
    outBtn.className = "btn btn-ghost btn-sm";
    outBtn.textContent = "Sign Out";
    outBtn.addEventListener("click", () => signOut(true));

    authArea.append(pill, outBtn);
  } else {
    banner.hidden = false;
    purgeBtn.hidden = true;

    const inBtn = document.createElement("button");
    inBtn.className = "btn btn-primary";
    inBtn.textContent = "Sign In";
    inBtn.addEventListener("click", openAuthModal);
    authArea.appendChild(inBtn);
  }
}

function signOut(showToast = true) {
  setToken(null);
  state.user = null;
  state.rows = [];
  updateAuthUI();
  connectSocket();
  renderHistoryTable([]);
  renderTelemetryChart($("#telemetry-chart"), []);
  renderFaultList([]);
  if (showToast) toast("Signed out");
}

function openAuthModal() {
  $("#auth-modal").hidden = false;
}

function closeAuthModal() {
  $("#auth-modal").hidden = true;
  $("#login-error").hidden = true;
  $("#register-error").hidden = true;
}

function exportCsv() {
  if (!state.rows.length) {
    toast("No rows loaded to export", true);
    return;
  }
  const headers = [
    "id",
    "received_at",
    "Soil_Moisture",
    "Soil_Humidity",
    "Temperature",
    "Air_temperature_C",
    "Air_humidity_",
    "rainfall",
    "Wind_speed_Kmh",
    "Pressure_KPa",
    "prediction",
  ];
  const lines = [headers.join(",")];
  state.rows.forEach((r) => {
    lines.push(headers.map((h) => JSON.stringify(r[h] ?? "")).join(","));
  });
  const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "aquamind_telemetry.csv";
  a.click();
  URL.revokeObjectURL(url);
}

async function bootstrap() {
  await checkHealth();

  if (getToken()) {
    try {
      state.user = await api.me();
    } catch {
      setToken(null);
    }
  }

  updateAuthUI();
  connectSocket();
  if (state.user) {
    await loadProtectedData();
  } else {
    renderHistoryTable([]);
    renderFaultList([]);
  }
}

// Event Wiring
document.addEventListener("DOMContentLoaded", () => {
  // Range live labels
  $("#sim-form").querySelectorAll('input[type="range"]').forEach((input) => {
    input.addEventListener("input", () => {
      const label = $(`#val-${input.name}`);
      if (label) label.textContent = input.value;
    });
  });

  // Presets
  document.querySelectorAll("[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => applyPreset(btn.dataset.preset));
  });

  // Dry-run predict
  $("#predict-only-btn").addEventListener("click", async () => {
    const { features } = readSimulatorForm();
    try {
      const res = await api.predictOnly(features);
      updateDecisionHero({ ...features, prediction: res.prediction }, res.confidence, res.recommendation);
      toast(`Dry-run prediction: ${res.prediction === 1 ? "IRRIGATE" : "HOLD"}`);
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Ingest telemetry
  $("#sim-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const { features, faults } = readSimulatorForm();
    const payload = {
      ...features,
      Non_working_sensors: faults,
      number_of_working_sensors: Math.max(0, 8 - faults.length),
    };
    try {
      const res = await api.ingestSensorData(payload);
      updateDecisionHero(res.results, res.confidence, res.recommendation);
      toast(`Telemetry #${res.results.id} saved & broadcast`);
      if (state.user) {
        state.page = 1;
        await loadProtectedData();
      } else {
        renderTelemetryChart($("#telemetry-chart"), [res.results]);
      }
    } catch (err) {
      toast(err.message, true);
    }
  });

  // Auth modal & tabs
  $("#banner-signin-btn").addEventListener("click", openAuthModal);
  $("#close-auth-btn").addEventListener("click", closeAuthModal);
  document.querySelectorAll(".tab-btn").forEach((tab) => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const isLogin = tab.dataset.tab === "login";
      $("#login-form").hidden = !isLogin;
      $("#register-form").hidden = isLogin;
    });
  });

  $("#login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const errEl = $("#login-error");
    errEl.hidden = true;
    try {
      const tok = await api.login({
        email: fd.get("email"),
        password: fd.get("password"),
      });
      setToken(tok.access_token);
      state.user = await api.me();
      closeAuthModal();
      updateAuthUI();
      connectSocket();
      await loadProtectedData();
      toast(`Welcome back, ${state.user.first_name}`);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  $("#register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const errEl = $("#register-error");
    errEl.hidden = true;
    try {
      await api.register({
        first_name: fd.get("first_name"),
        last_name: fd.get("last_name") || null,
        username: fd.get("username"),
        email: fd.get("email"),
        password: fd.get("password"),
      });
      const tok = await api.login({
        email: fd.get("email"),
        password: fd.get("password"),
      });
      setToken(tok.access_token);
      state.user = await api.me();
      closeAuthModal();
      updateAuthUI();
      connectSocket();
      await loadProtectedData();
      toast(`Account created for @${state.user.username}`);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.hidden = false;
    }
  });

  // Filters, pagination, export, purge, refresh, theme
  $("#apply-filter-btn").addEventListener("click", () => {
    state.page = 1;
    loadProtectedData();
  });
  $("#clear-filter-btn").addEventListener("click", () => {
    $("#filter-start").value = "";
    $("#filter-end").value = "";
    state.page = 1;
    loadProtectedData();
  });
  $("#prev-page-btn").addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      loadProtectedData();
    }
  });
  $("#next-page-btn").addEventListener("click", () => {
    state.page += 1;
    loadProtectedData();
  });
  $("#refresh-btn").addEventListener("click", () => {
    checkHealth();
    loadProtectedData();
  });
  $("#export-csv-btn").addEventListener("click", exportCsv);
  $("#purge-btn").addEventListener("click", async () => {
    if (!confirm("Purge all sensor telemetry records? This cannot be undone.")) return;
    try {
      await api.purgeAll();
      toast("Telemetry purged");
      state.page = 1;
      await loadProtectedData();
    } catch (err) {
      toast(err.message, true);
    }
  });
  $("#theme-toggle").addEventListener("click", () => {
    const root = document.documentElement;
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
  });

  bootstrap();
});
