import axios from 'axios';

// 从 Vite 环境变量中读取后端 API 地址
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 请求拦截器：每次请求自动带上 Token
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// 响应拦截器：处理 401 过期
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response && error.response.status === 401) {
      // Token 失效，清除并跳转登录（这里先只清除，跳转由 UI 处理）
      localStorage.removeItem('token');
      // 可以选择 window.location.href = '/login' 但最好在 React 组件里处理
    }
    return Promise.reject(error);
  }
);

export default api;
