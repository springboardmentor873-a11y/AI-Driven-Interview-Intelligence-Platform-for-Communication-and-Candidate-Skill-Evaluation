
import axios from "axios";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
});

api.interceptors.request.use((config) => {
  if (config.data instanceof FormData) {
    // Let the browser set multipart/form-data and its boundary.
    config.headers.delete("Content-Type");
  } else if (config.data !== undefined) {
    config.headers.set("Content-Type", "application/json");
  }

  return config;
});

export default api;
