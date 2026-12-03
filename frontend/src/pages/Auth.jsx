import { useState } from 'react'
import toast from 'react-hot-toast'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import Logo from '../components/Logo'
import { Button, Input, Notice } from '../components/ui'
import { apiError } from '../lib/api'
import { useAuth } from '../lib/auth'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

function Shell({ title, subtitle, children, footer }) {
  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-bg px-4 py-12">
      <div className="mb-8"><Logo /></div>
      <div className="w-full max-w-sm rounded-lg border border-line bg-surface p-7">
        <h1 className="text-lg font-semibold">{title}</h1>
        <p className="mt-1 text-[13px] text-muted">{subtitle}</p>
        <div className="mt-6">{children}</div>
      </div>
      <p className="mt-6 text-[13px] text-muted">{footer}</p>
    </div>
  )
}

export function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ email: '', password: '' })
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState(null)
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!EMAIL_RE.test(form.email)) errs.email = 'Enter a valid email address'
    if (!form.password) errs.password = 'Password is required'
    setErrors(errs)
    if (Object.keys(errs).length) return
    setLoading(true)
    setServerError(null)
    try {
      const u = await login(form.email.trim(), form.password)
      toast.success(`Welcome back, ${u.full_name.split(' ')[0]}!`)
      navigate(location.state?.from || '/dashboard', { replace: true })
    } catch (err) {
      setServerError(apiError(err).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Shell title="Log in" subtitle="Continue your learning journey." footer={<>New to CodeMentor? <Link to="/register" className="text-accent hover:underline">Create an account</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {serverError && <Notice tone="danger">{serverError}</Notice>}
        <Input label="Email" name="email" type="email" autoComplete="email" value={form.email} error={errors.email}
          onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="you@example.com" />
        <Input label="Password" name="password" type="password" autoComplete="current-password" value={form.password}
          error={errors.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        <Button type="submit" variant="primary" className="w-full" loading={loading}>Log in</Button>
      </form>
    </Shell>
  )
}

export function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ full_name: '', email: '', password: '', confirm_password: '' })
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState(null)
  const [loading, setLoading] = useState(false)
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })

  const validate = () => {
    const errs = {}
    if (form.full_name.trim().length < 2) errs.full_name = 'Please enter your full name'
    if (!EMAIL_RE.test(form.email)) errs.email = 'Enter a valid email address'
    if (form.password.length < 8) errs.password = 'At least 8 characters'
    else if (!/[A-Za-z]/.test(form.password) || !/\d/.test(form.password)) errs.password = 'Include at least one letter and one number'
    if (form.confirm_password !== form.password) errs.confirm_password = 'Passwords do not match'
    return errs
  }

  const submit = async (e) => {
    e.preventDefault()
    const errs = validate()
    setErrors(errs)
    if (Object.keys(errs).length) return
    setLoading(true)
    setServerError(null)
    try {
      await register({ ...form, email: form.email.trim() })
      toast.success('Account created. Welcome to CodeMentor AI!')
      navigate('/dashboard', { replace: true })
    } catch (err) {
      const e2 = apiError(err)
      if (e2.code === 'EMAIL_TAKEN') setErrors({ email: e2.message })
      else setServerError(e2.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <Shell title="Create your account" subtitle="Start learning to think like a programmer." footer={<>Already have an account? <Link to="/login" className="text-accent hover:underline">Log in</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        {serverError && <Notice tone="danger">{serverError}</Notice>}
        <Input label="Full name" name="full_name" autoComplete="name" value={form.full_name} onChange={set('full_name')} error={errors.full_name} />
        <Input label="Email" name="email" type="email" autoComplete="email" value={form.email} onChange={set('email')} error={errors.email} />
        <Input label="Password" name="password" type="password" autoComplete="new-password" value={form.password} onChange={set('password')}
          error={errors.password} hint="8+ characters with a letter and a number" />
        <Input label="Confirm password" name="confirm_password" type="password" autoComplete="new-password" value={form.confirm_password}
          onChange={set('confirm_password')} error={errors.confirm_password} />
        <Button type="submit" variant="primary" className="w-full" loading={loading}>Create account</Button>
      </form>
    </Shell>
  )
}
