import axios from "axios";

const baseURL = import.meta.env.VITE_API_URL || "/";

const api = axios.create({ baseURL });

api.interceptors.request.use((cfg) => {
  const token = localStorage.getItem("token");
  if (token) cfg.headers.Authorization = `Bearer ${token}`;
  return cfg;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err?.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("user");
      if (location.pathname !== "/login") location.href = "/login";
    }
    return Promise.reject(err);
  }
);

export default api;
export const setAuth = (token, user) => {
  localStorage.setItem("token", token);
  localStorage.setItem("user", JSON.stringify(user));
};
export const getUser  = () => {
  try { return JSON.parse(localStorage.getItem("user") || "null"); } catch { return null; }
};
export const logout = () => {
  localStorage.removeItem("token");
  localStorage.removeItem("user");
};
