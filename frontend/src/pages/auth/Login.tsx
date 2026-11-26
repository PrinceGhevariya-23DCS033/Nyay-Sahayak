import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { useAuthStore } from '@/store/auth'
import { api } from '@/lib/api-client'
import { Scale, Loader2, AlertCircle } from 'lucide-react'

const schema = z.object({
  email: z.string().email(),
  password: z.string().min(6)
})

type Form = z.infer<typeof schema>

export default function Login() {
  const { register, handleSubmit, formState: { errors } } = useForm<Form>({ resolver: zodResolver(schema) })
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [loading, setLoading] = useState(false)
  const [submitError, setSubmitError] = useState('')

  const onSubmit = async (data: Form) => {
    setLoading(true)
    setSubmitError('')
    try {
      const form = new URLSearchParams()
      form.append('username', data.email)
      form.append('password', data.password)
      const res = await api.post('/auth/login', form, { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } })
      const me = await api.get('/auth/me', { headers: { Authorization: `Bearer ${res.data.access_token}` } })
      setAuth(res.data.access_token, me.data)
      navigate('/app')
    } catch (e: any) {
      setSubmitError(e.response?.data?.detail || 'Login failed. Check your email and password.')
    } finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#102f27] px-4 py-10">
      <div className="w-full max-w-md bg-[#f7f8f5] p-7 sm:p-9 rounded-2xl shadow-2xl border border-white/10">
        <Link to="/" className="flex justify-center items-center gap-2 text-[#17624d] font-semibold mb-8"><span className="w-9 h-9 rounded-xl bg-[#17624d] text-white flex items-center justify-center"><Scale className="w-5 h-5" /></span> Nyay-Sahayak</Link>
        <h1 className="text-3xl font-semibold mb-2 text-center">Welcome back</h1><p className="text-sm text-[#66736f] text-center mb-7">Continue your legal workspace.</p>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-semibold mb-1.5">Email</label>
            <input type="email" autoComplete="email" {...register('email')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.email && <p className="text-red-500 text-xs mt-1">Enter a valid email address.</p>}
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1.5">Password</label>
            <input type="password" autoComplete="current-password" {...register('password')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.password && <p className="text-red-500 text-xs mt-1">Use at least 6 characters.</p>}
          </div>
          {submitError && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex gap-2"><AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />{submitError}</div>}
          <button type="submit" disabled={loading} className="w-full bg-[#17624d] text-white py-3 rounded-xl hover:bg-[#0e3f33] disabled:opacity-60 font-semibold flex items-center justify-center gap-2">{loading && <Loader2 className="w-4 h-4 animate-spin" />}{loading ? 'Signing in...' : 'Log in'}</button>
        </form>
        <p className="mt-6 text-center text-sm text-[#66736f]">
          No account? <Link to="/signup" className="text-[#17624d] font-semibold hover:underline">Create one</Link>
        </p>
      </div>
    </div>
  )
}