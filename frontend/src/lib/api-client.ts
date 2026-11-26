import axios from 'axios'
import { useAuthStore } from '@/store/auth'

// Vite proxies /api to the FastAPI server during local development.
// Set VITE_API_URL only when the frontend is deployed separately from the API.
const metaEnv = (import.meta as unknown as { env?: Record<string, string> }).env
const baseURL = (metaEnv?.VITE_API_URL || '/api/v1').replace(/\/$/, '')

export const api = axios.create({
  baseURL,
  headers: { 'Content-Type': 'application/json' },
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().token
  if (token) {
    config.headers = config.headers ?? {}
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAuthStore.getState().logout()
      if (window.location.pathname !== '/login') window.location.assign('/login')
    }
    return Promise.reject(error)
  },
)
