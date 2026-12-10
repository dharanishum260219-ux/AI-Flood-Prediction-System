import axios from 'axios';

// In Vite development, /api is forwarded to the configured FastAPI target.
// A deployment can supply VITE_API_BASE_URL without placing secrets in React.
const API = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000,
});

async function data(request) {
  try {
    const response = await request;
    return response.data;
  } catch (error) {
    const status = error.response?.status;
    const detail = error.response?.data?.message || error.response?.data?.detail;
    const message = Array.isArray(detail)
      ? detail.map((item) => item.msg || String(item)).join('; ')
      : detail || (status === 502
        ? 'The API gateway returned 502. Check that the FastAPI backend is running and that API_PROXY_TARGET points to it.'
        : status
          ? `API request failed with status ${status}.`
          : error.message || 'The API request failed.');
    throw new Error(message, { cause: error });
  }
}

export async function getHealth() {
  try {
    const response = await API.get('/health');
    return response.data;
  } catch (error) {
    // Health intentionally returns 503 when the service is reachable but
    // degraded (for example, when a model artifact is missing).
    if (error.response?.data?.status) return error.response.data;
    return data(Promise.reject(error));
  }
}
export const getLocations = (params = {}) => data(API.get('/locations', { params }));
export const searchLocations = (query) => getLocations({ query });
export const getWeather = (latitude, longitude) => data(API.get('/weather', { params: { latitude, longitude } }));
export const getRainfall = (latitude, longitude, forecastDays = 7) => data(API.get('/rainfall', { params: { latitude, longitude, forecastDays } }));
export const getRiverLevel = (location) => data(API.get('/river-level', { params: { location } }));
export const getPredictions = (limit = 20, offset = 0) => data(API.get('/predictions', { params: { limit, offset } }));
export const getChartHistory = (locationId, limit = 180) => data(API.get('/history', { params: { locationId, limit } }));
export const getAlerts = (limit = 50) => data(API.get('/alerts', { params: { limit } }));
export const predictRisk = (values) => data(API.post('/predict', values));
export const predictFlood = predictRisk;

