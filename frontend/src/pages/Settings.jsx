import { LogOut, Moon, Sun } from 'lucide-react'
import { useState } from 'react'
import toast from 'react-hot-toast'
import { useNavigate } from 'react-router-dom'
import { Badge, Button, Card, CardHeader, Input, PageHeader, cx } from '../components/ui'
import { apiError, profileApi, systemApi } from '../lib/api'
import { useAuth } from '../lib/auth'
import { applyTheme } from '../lib/theme'
import { useApi } from '../lib/useApi'

export default function Settings() {
  const { user, setUser, logout } = useAuth()
  const navigate = useNavigate()
  const health = useApi(() => systemApi.health())
  const runtimes = useApi(() => systemApi.runtimes())
  const [pw, setPw] = useState({ current_password: '', new_password: '', confirm: '' })
  const [pwErr, setPwErr] = useState({})
  const [pwSaving, setPwSaving] = useState(false)

  const setTheme = async (theme) => {
    applyTheme(theme)
    try { setUser(await profileApi.update({ theme })); toast.success(`${theme === 'dark' ? 'Dark' : 'Light'} theme saved`) } catch (e) { toast.error(apiError(e).message) }
  }

  const changePassword = async (e) => {
    e.preventDefault()
    const errs = {}
    if (!pw.current_password) errs.current_password = 'Required'
    if (pw.new_password.length < 8 || !/[A-Za-z]/.test(pw.new_password) || !/\d/.test(pw.new_password)) errs.new_password = '8+ characters with a letter and a number'
    if (pw.confirm !== pw.new_password) errs.confirm = 'Passwords do not match'
    setPwErr(errs)
    if (Object.keys(errs).length) return
    setPwSaving(true)
    try {
      await profileApi.changePassword({ current_password: pw.current_password, new_password: pw.new_password })
      setPw({ current_password: '', new_password: '', confirm: '' })
      toast.success('Password changed')
    } catch (err) {
      const a = apiError(err)
      if (a.code === 'WRONG_PASSWORD') setPwErr({ current_password: a.message }); else toast.error(a.message)
    } finally { setPwSaving(false) }
  }

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Settings" />
      <Card>
        <CardHeader title="Appearance" subtitle="Saved to your account" />
        <div className="flex gap-3 p-5">
          {[['dark', Moon, 'Dark'], ['light', Sun, 'Light']].map(([id, Icon, label]) => (
            <button key={id} onClick={() => setTheme(id)} className={cx('flex flex-1 items-center gap-3 rounded-md border p-3.5 text-left text-[13px] cursor-pointer',
              user.theme === id ? 'border-accent bg-accent-soft' : 'border-line hover:bg-surface-2')}>
              <Icon className="size-4" />{label}
            </button>
          ))}
        </div>
      </Card>

      <Card>
        <CardHeader title="Change password" />
        <form onSubmit={changePassword} className="grid gap-4 p-5 sm:grid-cols-3">
          <Input label="Current password" type="password" autoComplete="current-password" value={pw.current_password} error={pwErr.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} />
          <Input label="New password" type="password" autoComplete="new-password" value={pw.new_password} error={pwErr.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
          <Input label="Confirm new password" type="password" autoComplete="new-password" value={pw.confirm} error={pwErr.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} />
          <div className="sm:col-span-3"><Button type="submit" loading={pwSaving}>Update password</Button></div>
        </form>
      </Card>

      <Card>
        <CardHeader title="System status" subtitle="What this server can do right now" />
        <div className="space-y-3 p-5 text-[13px]">
          <div className="flex items-center justify-between"><span>AI mentor</span>
            {health.data ? (health.data.ai_configured ? <Badge tone="success">Configured · {health.data.ai_model}</Badge> : <Badge tone="warning">Not configured</Badge>) : <Badge>…</Badge>}</div>
          {runtimes.data?.languages.map((l) => (
            <div key={l.language} className="flex items-center justify-between gap-3"><span>{l.label}</span>
              <span title={l.reason}>{l.available ? <Badge tone="success">Can execute</Badge> : <Badge tone="warning">Execution unavailable</Badge>}</span></div>
          ))}
          {runtimes.data && !runtimes.data.docker_available && <p className="text-xs text-muted">{runtimes.data.setup_instructions}</p>}
        </div>
      </Card>

      <Card>
        <CardHeader title="Account" />
        <div className="flex items-center justify-between p-5 text-[13px]">
          <span className="text-muted">Signed in as {user.email}</span>
          <Button variant="danger" icon={LogOut} onClick={async () => { await logout(); navigate('/login') }}>Logout</Button>
        </div>
      </Card>
    </div>
  )
}
