const TOKEN_KEY = "aquamind_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  if (options.body && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(path, { ...options, headers });
  const contentType = res.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await res.json()
    : await res.text();

  if (!res.ok) {
    const msg =
      (payload && typeof payload === "object" && (payload.detail || payload.message)) ||
      `Request failed (${res.status})`;
    const err = new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
    err.status = res.status;
    throw err;
  }

  return payload;
}

export const api = {
  health: () => request("/api/health"),
  register: (data) => request("/api/auth/register", { method: "POST", body: JSON.stringify(data) }),
  login: (data) => request("/api/auth/login", { method: "POST", body: JSON.stringify(data) }),
  me: () => request("/api/auth/me"),
  predictOnly: (features) =>
    request("/api/system/predict", { method: "POST", body: JSON.stringify(features) }),
  ingestSensorData: (payload) =>
    request("/api/system/sensor_data", { method: "POST", body: JSON.stringify(payload) }),
  getStats: () => request("/api/system/stats"),
  getSensorData: ({ page = 1, pageSize = 10, startDate, endDate } = {}) => {
    const params = new URLSearchParams({
      page: String(page),
      page_size: String(pageSize),
    });
    if (startDate && endDate) {
      params.set("start_date", `${startDate}T00:00:00`);
      params.set("end_date", `${endDate}T23:59:59`);
    }
    return request(`/api/system/get_sensordata?${params.toString()}`);
  },
  getLastSensorData: () => request("/api/system/get_sensordata/last"),
  getNonWorkingSensors: () => request("/api/system/non_working_sensors"),
  purgeAll: () => request("/api/system/sensordata/purge", { method: "DELETE" }),
};
