import axios from 'axios'

const TOKEN_KEY = 'cm-token'
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'

export const tokenStore = {
  get: () => { try { return localStorage.getItem(TOKEN_KEY) } catch { return null } },
  set: (t) => { try { localStorage.setItem(TOKEN_KEY, t) } catch { /* storage unavailable */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY) } catch { /* storage unavailable */ } },
}

const client = axios.create({ baseURL: API_BASE_URL, timeout: 120000 })

client.interceptors.request.use((config) => {
  const token = tokenStore.get()
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let onUnauthorized = () => {}
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn }

client.interceptors.response.use(
  (res) => res,
  (error) => {
    const status = error.response?.status
    const code = error.response?.data?.error?.code
    if (status === 401 && ['TOKEN_EXPIRED', 'TOKEN_REVOKED', 'INVALID_TOKEN', 'USER_NOT_FOUND'].includes(code)) {
      onUnauthorized()
    }
    return Promise.reject(error)
  },
)

/** Normalizes any axios error into { code, message, status, details }. */
export function apiError(err) {
  if (err?.response?.data?.error) return { ...err.response.data.error, status: err.response.status }
  if (err?.code === 'ECONNABORTED') return { code: 'TIMEOUT', message: 'The request timed out. Please try again.' }
  if (err?.request && !err.response) {
    return { code: 'NETWORK', message: `Cannot reach the CodeMentor API at ${API_BASE_URL}. Is the backend running?` }
  }
  return { code: 'UNKNOWN', message: err?.message || 'Something went wrong.' }
}

const data = (p) => p.then((r) => r.data)

export const authApi = {
  register: (body) => data(client.post('/auth/register', body)),
  login: (body) => data(client.post('/auth/login', body)),
  me: () => data(client.get('/auth/me')),
  logout: () => data(client.post('/auth/logout')),
}

export const systemApi = {
  health: () => data(client.get('/health')),
  runtimes: () => data(client.get('/runtimes')),
}

export const mentorApi = {
  status: () => data(client.get('/mentor/status')),
  ask: (body) => data(client.post('/mentor', body)),
  explain: (body) => data(client.post('/mentor/explain', body)),
  debug: (body) => data(client.post('/mentor/debug', body)),
  review: (body) => data(client.post('/mentor/review', body)),
  injectBug: (body) => data(client.post('/mentor/inject-bug', body)),
  trace: (body) => data(client.post('/mentor/trace', body)),
  sessions: () => data(client.get('/mentor/sessions')),
  session: (id) => data(client.get(`/mentor/sessions/${id}`)),
  createSession: (body) => data(client.post('/mentor/sessions', body)),
  clearSession: (id) => data(client.delete(`/mentor/sessions/${id}/messages`)),
  deleteSession: (id) => data(client.delete(`/mentor/sessions/${id}`)),
}

export const analysisApi = {
  analyze: (body) => data(client.post('/analyze', body)),
}

export const executionApi = {
  run: (body) => data(client.post('/run', body)),
  runTests: (body) => data(client.post('/run-tests', body)),
}

export const problemsApi = {
  list: (params) => data(client.get('/problems', { params })),
  get: (id) => data(client.get(`/problems/${id}`)),
}

export const dashboardApi = {
  get: () => data(client.get('/dashboard')),
  analytics: (days = 30) => data(client.get('/analytics', { params: { days } })),
  logActivity: (body) => data(client.post('/activity', body)),
}

export const submissionsApi = {
  list: (params) => data(client.get('/submissions', { params })),
  get: (id) => data(client.get(`/submissions/${id}`)),
  create: (body) => data(client.post('/submissions', body)),
}

export const learningApi = {
  path: () => data(client.get('/learning-path')),
  progress: () => data(client.get('/learning-path/progress')),
  recommendations: () => data(client.get('/recommendations')),
}

export const profileApi = {
  get: () => data(client.get('/profile')),
  update: (body) => data(client.put('/profile', body)),
  changePassword: (body) => data(client.post('/profile/password', body)),
}

export const snippetsApi = {
  list: () => data(client.get('/snippets')),
  create: (body) => data(client.post('/snippets', body)),
  update: (id, body) => data(client.put(`/snippets/${id}`, body)),
  remove: (id) => data(client.delete(`/snippets/${id}`)),
}

export default client
