import { useState, useCallback } from 'react'
import { evaluateDiagram } from '../services/api.js'

/**
 * Custom hook for managing the diagram evaluation workflow.
 *
 * States: idle → uploading → processing → done / error
 */
export function useEvaluation() {
  const [state, setState] = useState('idle') // idle | uploading | processing | done | error
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const selectFile = useCallback((selectedFile) => {
    setFile(selectedFile)
    setResult(null)
    setError(null)
    setState('idle')

    // Create preview URL
    if (selectedFile) {
      const url = URL.createObjectURL(selectedFile)
      setPreview(url)
    } else {
      setPreview(null)
    }
  }, [])

  const evaluate = useCallback(async () => {
    if (!file) return

    setState('uploading')
    setUploadProgress(0)
    setError(null)

    try {
      const onProgress = (pct) => {
        setUploadProgress(pct)
        if (pct >= 100) {
          setState('processing')
        }
      }

      const data = await evaluateDiagram(file, 'human_heart', onProgress)
      setResult(data)
      setState('done')
    } catch (err) {
      const message = err.response?.data?.detail || err.message || 'Evaluation failed'
      setError(message)
      setState('error')
    }
  }, [file])

  const reset = useCallback(() => {
    setFile(null)
    setPreview(null)
    setResult(null)
    setError(null)
    setState('idle')
    setUploadProgress(0)
  }, [])

  return {
    state,
    file,
    preview,
    uploadProgress,
    result,
    error,
    selectFile,
    evaluate,
    reset,
  }
}
