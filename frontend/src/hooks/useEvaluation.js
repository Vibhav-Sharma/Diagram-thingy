import { useState, useCallback, useRef } from 'react'
import { startEvaluationJob, getJobStatus } from '../services/api.js'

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
  const [jobId, setJobId] = useState(null)
  const [jobMessage, setJobMessage] = useState(null)
  const pollingAbortRef = useRef(false)

  const selectFile = useCallback((selectedFile) => {
    setFile(selectedFile)
    setResult(null)
    setError(null)
    setJobId(null)
    setJobMessage(null)
    pollingAbortRef.current = false
    setState('idle')

    if (selectedFile) {
      const url = URL.createObjectURL(selectedFile)
      setPreview(url)
    } else {
      setPreview(null)
    }
  }, [])

  const pollJob = useCallback(async (job) => {
    const maxAttempts = 30
    let attempt = 0

    while (attempt < maxAttempts && !pollingAbortRef.current) {
      attempt += 1
      try {
        const status = await getJobStatus(job)
        if (status.status === 'completed') {
          setResult(status.result)
          setState('done')
          setJobMessage('Evaluation complete')
          return
        }

        if (status.status === 'failed') {
          setError(status.error_message || 'Background evaluation failed')
          setState('error')
          return
        }

        setJobMessage('Evaluation running in the background...')
        await new Promise((resolve) => setTimeout(resolve, 2000))
      } catch (pollError) {
        setError(pollError.response?.data?.detail || pollError.message || 'Unable to get job status')
        setState('error')
        return
      }
    }

    if (!pollingAbortRef.current && state !== 'done' && state !== 'error') {
      setError('The evaluation is taking longer than expected. Check again in a moment.')
      setState('error')
    }
  }, [state])

  const evaluate = useCallback(async () => {
    if (!file) return

    setState('uploading')
    setUploadProgress(0)
    setError(null)
    setJobMessage('Submitting diagram for background evaluation...')

    try {
      const onProgress = (pct) => {
        setUploadProgress(pct)
        if (pct >= 100) {
          setState('processing')
          setJobMessage('Upload complete. Waiting for background evaluation...')
        }
      }

      const { job_id } = await startEvaluationJob(file, 'human_heart', onProgress)
      setJobId(job_id)
      setState('processing')
      setJobMessage('Background evaluation started')
      await pollJob(job_id)
    } catch (err) {
      const message = err.response?.data?.detail || err.message || 'Evaluation failed'
      setError(message)
      setState('error')
    }
  }, [file, pollJob])

  const reset = useCallback(() => {
    pollingAbortRef.current = true
    setFile(null)
    setPreview(null)
    setResult(null)
    setError(null)
    setJobId(null)
    setJobMessage(null)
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
    jobId,
    jobMessage,
    selectFile,
    evaluate,
    reset,
  }
}
