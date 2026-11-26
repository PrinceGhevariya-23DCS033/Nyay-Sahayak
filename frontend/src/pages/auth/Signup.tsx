import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { api } from '@/lib/api-client'
import { Scale, Loader2, AlertCircle } from 'lucide-react'

const schema = z.object({
  full_name: z.string().min(2),
  email: z.string().email(),
  password: z.string().min(6),
  confirm: z.string().min(6)
}).refine((d) => d.password === d.confirm, { message: 'Passwords do not match', path: ['confirm'] })

type Form = z.infer<typeof schema>

export default function Signup() {
  const { register, handleSubmit, formState: { errors } } = useForm<Form>({ resolver: zodResolver(schema) })
  const navigate = useNavigate()
  const [loading, setLoading] = useState(false)
  const [submitError, setSubmitError] = useState('')

  const onSubmit = async (data: Form) => {
    setLoading(true); setSubmitError('')
    try { await api.post('/auth/signup', { email: data.email, password: data.password, full_name: data.full_name }); navigate('/login') }
    catch (e: any) { setSubmitError(e.response?.data?.detail || 'Could not create your account. Please try again.') }
    finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-[#102f27] px-4 py-10">
      <div className="w-full max-w-md bg-[#f7f8f5] p-7 sm:p-9 rounded-2xl shadow-2xl border border-white/10">
        <Link to="/" className="flex justify-center items-center gap-2 text-[#17624d] font-semibold mb-8"><span className="w-9 h-9 rounded-xl bg-[#17624d] text-white flex items-center justify-center"><Scale className="w-5 h-5" /></span> Nyay-Sahayak</Link>
        <h1 className="text-3xl font-semibold mb-2 text-center">Create your workspace</h1><p className="text-sm text-[#66736f] text-center mb-7">A clearer place to review, research, and draft.</p>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div>
            <label className="block text-sm font-semibold mb-1.5">Full name</label>
            <input autoComplete="name" {...register('full_name')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.full_name && <p className="text-red-500 text-xs mt-1">{errors.full_name.message}</p>}
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1.5">Email</label>
            <input type="email" autoComplete="email" {...register('email')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.email && <p className="text-red-500 text-xs mt-1">{errors.email.message}</p>}
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1.5">Password</label>
            <input type="password" autoComplete="new-password" {...register('password')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.password && <p className="text-red-500 text-xs mt-1">{errors.password.message}</p>}
          </div>
          <div>
            <label className="block text-sm font-semibold mb-1.5">Confirm password</label>
            <input type="password" autoComplete="new-password" {...register('confirm')} className="w-full border rounded-xl px-3.5 py-3 bg-white" />
            {errors.confirm && <p className="text-red-500 text-xs mt-1">{errors.confirm.message}</p>}
          </div>
          {submitError && <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm flex gap-2"><AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />{submitError}</div>}
          <button type="submit" disabled={loading} className="w-full bg-[#17624d] text-white py-3 rounded-xl hover:bg-[#0e3f33] disabled:opacity-60 font-semibold flex items-center justify-center gap-2">{loading && <Loader2 className="w-4 h-4 animate-spin" />}{loading ? 'Creating account...' : 'Create account'}</button>
        </form>
        <p className="mt-4 text-center text-sm text-gray-600">
          Already have an account? <Link to="/login" className="text-[#17624d] font-semibold hover:underline">Log in</Link>
        </p>
      </div>
    </div>
  )
}