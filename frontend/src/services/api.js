import axios from 'axios'

/**
 * API client for DiagramIQ backend.
 *
 * Uses Vite's proxy in dev mode (/api → localhost:8000).
 */

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 120000, // 2 min — AI pipeline can be slow
  headers: {
    'Accept': 'application/json',
  },
})

/**
 * Upload a diagram image for evaluation.
 * @param {File} file - The image file to evaluate.
 * @param {string} diagramType - Type of diagram (default: 'human_heart').
 * @param {function} onProgress - Upload progress callback (0-100).
 * @returns {Promise<object>} Evaluation result.
 */
export async function evaluateDiagram(file, diagramType = 'human_heart', onProgress = null) {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post(`/evaluate?diagram_type=${diagramType}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (event) => {
      if (onProgress && event.total) {
        const pct = Math.round((event.loaded * 100) / event.total)
        onProgress(pct)
      }
    },
  })

  return response.data
}

export async function startEvaluationJob(file, diagramType = 'human_heart', onProgress = null) {
  const formData = new FormData()
  formData.append('file', file)

  const response = await api.post(`/evaluate-async?diagram_type=${diagramType}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: (event) => {
      if (onProgress && event.total) {
        const pct = Math.round((event.loaded * 100) / event.total)
        onProgress(pct)
      }
    },
  })

  return response.data
}

export async function getJobStatus(jobId) {
  const response = await api.get(`/jobs/${jobId}`)
  return response.data
}

/**
 * Check backend health.
 * @returns {Promise<object>} Health status.
 */
export async function getHealth() {
  const response = await api.get('/health')
  return response.data
}

/**
 * Get available answer schemas.
 * @returns {Promise<Array>} List of schema info objects.
 */
export async function getSchemas() {
  const response = await api.get('/schemas')
  return response.data
}

export default api
