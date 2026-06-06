/**
 * API Configuration
 */

// 开发环境走 CRA proxy（相对路径），生产环境用环境变量或默认 8000
export const API_BASE_URL =
  process.env.REACT_APP_API_URL ||
  (process.env.NODE_ENV === 'development' ? '' : 'http://localhost:8000');

// API endpoints
export const API_ENDPOINTS = {
  training: `${API_BASE_URL}/api/v1/training`,
  visualization: `${API_BASE_URL}/api/v1/visualization`,
  recommendation: `${API_BASE_URL}/api/v1/recommendation`,
  datasets: `${API_BASE_URL}/api/v1/datasets`,
};

export default API_BASE_URL;
