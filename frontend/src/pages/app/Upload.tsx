import { useState, useEffect, useRef, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '@/lib/api-client'
import { UploadCloud, File, Loader2, AlertCircle, X, CheckCircle } from 'lucide-react'
import EngagingLoader from '@/components/common/EngagingLoader'

const STAGES = [
  'uploading',
  'downloading',
  'ocr',
  'document_intelligence',
  'classification',
  'clause_segmentation',
  'entity_extraction',
  'rule_engine',
  'clause_explanation',
  'summarization',
  'risk_scoring',
  'human_review_queue',
  'vector_indexing',
  'finalizing',
  'done',
]

function getProgressPercent(stage: string): number {
  const idx = STAGES.indexOf(stage)
  if (idx >= 0) return Math.min(Math.round((idx / STAGES.length) * 100), 99)
  return 10
}

function formatStage(stage: string): string {
  if (!stage) return 'Starting...'
  return stage.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

export default function Upload() {
  const [file, setFile] = useState<File | null>(null)
  const [drag, setDrag] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [stage, setStage] = useState('')
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState(false)
  const navigate = useNavigate()
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const clearTimers = useCallback(() => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current)
      intervalRef.current = null
    }
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current)
      timeoutRef.current = null
    }
  }, [])

  useEffect(() => {
    return () => clearTimers()
  }, [clearTimers])

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDrag(false)
    setError('')
    if (e.dataTransfer.files?.[0]) setFile(e.dataTransfer.files[0])
  }

  const submit = async () => {
    if (!file) return
    setUploading(true)
    setError('')
    setSuccess(false)
    setStage('uploading')
    setProgress(5)
    const form = new FormData()
    form.append('file', file)
    try {
      const res = await api.post('/upload/', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 60000,
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
            setProgress(Math.min(percent, 95))
          }
        },
      })
      const docId = res.data.document_id
      const celeryAvailable = res.data.celery_available !== false

      if (!celeryAvailable) {
        setStage('processing_sync')
        setProgress(50)
      }

      // Poll for status every 2 seconds
      let polls = 0
      const maxPolls = 300 // 10 minutes max
      intervalRef.current = setInterval(async () => {
        polls += 1
        if (polls > maxPolls) {
          clearTimers()
          setUploading(false)
          setStage('')
          setError('Document processing is taking longer than expected. Please check the Documents page later.')
          return
        }
        try {
          const statusRes = await api.get(`/documents/${docId}`, { timeout: 10000 })
          const data = statusRes.data
          const status = data.status
          const currentStage = data.processing_stage || 'processing'

          if (status === 'completed') {
            clearTimers()
            setStage('done')
            setProgress(100)
            setSuccess(true)
            setTimeout(() => navigate(`/app/documents/${docId}`), 800)
          } else if (status === 'failed') {
            clearTimers()
            setStage('failed')
            setProgress(0)
            setError(data.error || 'Document processing failed on the server.')
            setUploading(false)
          } else {
            setStage(currentStage)
            setProgress(getProgressPercent(currentStage))
          }
        } catch (pollErr: any) {
          clearTimers()
          setStage('')
          setError(pollErr.response?.data?.detail || 'Failed to check document status.')
          setUploading(false)
        }
      }, 2000)
    } catch (e: any) {
      setUploading(false)
      setStage('')
      setProgress(0)
      setError(e.response?.data?.detail || e.message || 'Upload failed. Please try again.')
    }
  }

  const reset = () => {
    clearTimers()
    setFile(null)
    setUploading(false)
    setStage('')
    setProgress(0)
    setError('')
    setSuccess(false)
  }

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div><div className="eyebrow mb-2">Document analysis</div><h1 className="text-3xl lg:text-4xl font-semibold">Bring a document into focus.</h1><p className="text-[#66736f] mt-2">Upload a PDF, scan, image, or text file to extract clauses, risks, and next steps.</p></div>
      <div
        onDragOver={(e) => { e.preventDefault(); setDrag(true) }}
        onDragLeave={() => setDrag(false)}
        onDrop={handleDrop}
        className={`border-2 border-dashed rounded-2xl p-12 text-center transition bg-white ${drag ? 'border-[#17624d] bg-[#dcefe7]' : 'border-[#b9cec5]'}`}
      >
        <UploadCloud className="w-10 h-10 text-[#17624d] mx-auto mb-4" />
        <p className="text-gray-600 mb-2">Drag & drop a PDF, image, or text file</p>
        <input type="file" className="hidden" id="file" onChange={(e) => { setFile(e.target.files?.[0] || null); setError('') }} accept=".pdf,.png,.jpg,.jpeg,.txt" />
        <label htmlFor="file" className="text-[#17624d] font-semibold cursor-pointer hover:underline">Browse files</label>
        <p className="text-xs text-gray-400 mt-2">Max file size: 20 MB</p>
      </div>

      {error && (
        <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-xl flex items-start gap-3">
          <AlertCircle className="w-5 h-5 text-red-600 mt-0.5 shrink-0" />
          <div className="text-sm text-red-700 flex-1">{error}</div>
          <button onClick={() => setError('')} className="text-red-400 hover:text-red-600"><X className="w-4 h-4" /></button>
        </div>
      )}

      {file && !success && (
        <div className="mt-6 app-surface p-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <File className="w-6 h-6 text-blue-600" />
            <div>
              <div className="font-medium">{file.name}</div>
              <div className="text-xs text-gray-500">{(file.size / 1024).toFixed(1)} KB</div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            {!uploading && (
              <button onClick={reset} className="px-3 py-2 text-gray-500 hover:text-gray-700 text-sm"><X className="w-4 h-4" /></button>
            )}
            <button onClick={submit} disabled={uploading} className="px-4 py-2 bg-[#17624d] text-white rounded-xl hover:bg-[#0e3f33] disabled:opacity-50 flex items-center gap-2">
              {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
              {uploading ? 'Processing...' : 'Analyze'}
            </button>
          </div>
        </div>
      )}

      {uploading && (
        <div className="mt-6">
          <EngagingLoader stage={stage} progress={progress} />
        </div>
      )}

      {success && (
        <div className="mt-6 p-4 bg-green-50 border border-green-200 rounded-xl flex items-center gap-3">
          <CheckCircle className="w-5 h-5 text-green-600 mt-0.5 shrink-0" />
          <div className="text-sm text-green-700">Analysis complete! Redirecting to results...</div>
        </div>
      )}
    </div>
  )
}
