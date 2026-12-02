import axios from "axios";

const API_ORIGIN = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

const api = axios.create({
  baseURL: `${API_ORIGIN}/api/v1`,
});

// Attach the JWT (if present) to every outgoing request.
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// On a 401, the token is stale/invalid — clear it so the app falls back to the login screen.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem("access_token");
    }
    return Promise.reject(error);
  },
);

// ---- Auth ----
export const registerUser = (payload) => api.post("/auth/register", payload);
export const loginUser = (email, password) => {
  const form = new URLSearchParams();
  form.append("username", email);
  form.append("password", password);
  return api.post("/auth/login", form, {
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
  });
};
export const getMe = () => api.get("/auth/me");
export const requestPasswordReset = (email) =>
  api.post("/auth/password-reset/request", { email });
export const confirmPasswordReset = (token, password) =>
  api.post("/auth/password-reset/confirm", { token, password });

// ---- Files ----
export const listFiles = () => api.get("/files");
export const getFile = (fileId) => api.get(`/files/${fileId}`);
export const uploadFile = (file) => {
  const formData = new FormData();
  formData.append("file", file);
  return api.post("/files/upload", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};
export const deleteFile = (fileId) => api.delete(`/files/${fileId}`);

// ---- Analysis ----
export const analyzeFile = (fileId) => api.post(`/analysis/${fileId}`);
export const listAnalyses = (fileId) => api.get(`/analysis/${fileId}`);

// ---- Refactor ----
export const refactorFile = (fileId, payload = {}) =>
  api.post(`/refactor/${fileId}`, payload);
export const listRefactors = (fileId) => api.get(`/refactor/${fileId}`);

// ---- Modify (AI-assisted change or manually edited code) ----
export const modifyFile = (fileId, payload) =>
  api.post(`/modify/${fileId}`, payload);

// ---- Metrics ----
export const compareMetrics = (fileId) => api.get(`/metrics/compare/${fileId}`);

// ---- Reports ----
export const downloadReportUrl = (fileId) => {
  const token = localStorage.getItem("access_token");
  return `${API_ORIGIN}/api/v1/reports/${fileId}/pdf${token ? `?token=${encodeURIComponent(token)}` : ""}`;
};

export const downloadPdfReport = async (fileId, filename = "report.pdf") => {
  const res = await api.get(`/reports/${fileId}/pdf`, { responseType: "blob" });
  const url = window.URL.createObjectURL(new Blob([res.data], { type: "application/pdf" }));
  const link = document.createElement("a");
  link.href = url;
  const safeFilename = filename ? `${filename.replace(/\.[^/.]+$/, "")}_report.pdf` : "refactor_report.pdf";
  link.setAttribute("download", safeFilename);
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
};

// ---- History ----
export const getHistory = () => api.get("/history");

export default api;
