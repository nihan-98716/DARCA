export const API_BASE = import.meta.env.VITE_API_BASE
  || (import.meta.env.PROD ? "/api" : (
    (typeof window !== "undefined" && window.location.hostname)
      ? `http://${window.location.hostname}:5000/api`
      : "http://127.0.0.1:5000/api"
  ));

const TOKEN_KEY = "darca_access_token";
const REFRESH_KEY = "darca_refresh_token";

export function getAuthToken() {
  try {
    return localStorage.getItem(TOKEN_KEY) || "";
  } catch {
    return "";
  }
}

export function setAuthTokens(accessToken, refreshToken) {
  try {
    if (accessToken) localStorage.setItem(TOKEN_KEY, accessToken);
    if (refreshToken) localStorage.setItem(REFRESH_KEY, refreshToken);
  } catch {}
}

export function clearAuthTokens() {
  try {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_KEY);
  } catch {}
}

export async function authFetch(url, options = {}) {
  const token = getAuthToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  return fetch(url, { ...options, headers });
}

export async function computeSHA256(file) {
  const buf = await file.arrayBuffer();
  const hashBuf = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(hashBuf))
    .map(b => b.toString(16).padStart(2, "0"))
    .join("");
}

export function fmtTime(ts) {
  return new Date(ts * 1000).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata",
    year: "numeric", month: "short", day: "numeric",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
    hour12: true
  }) + " IST";
}

export function fmtIST(dateInput) {
  if (!dateInput) return "";
  try {
    const d = new Date(dateInput);
    if (isNaN(d.getTime())) return dateInput;
    return d.toLocaleString("en-IN", {
      timeZone: "Asia/Kolkata",
      year: "numeric", month: "short", day: "numeric",
      hour: "2-digit", minute: "2-digit", second: "2-digit",
      hour12: true
    }) + " IST";
  } catch {
    return dateInput;
  }
}

export function fileIcon(filename) {
  if (!filename) return "FILE";
  const ext = filename.split(".").pop().toLowerCase();
  const validExts = ["jpg", "jpeg", "png", "webp", "gif", "svg", "pdf", "mp4", "mov", "txt", "doc", "docx", "md", "json", "csv", "zip"];
  return validExts.includes(ext) ? ext.toUpperCase() : "DATA";
}
