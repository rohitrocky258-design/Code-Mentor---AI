import { useEffect, useState } from 'react'
import toast from 'react-hot-toast'
import { Avatar } from '../components/AppLayout'
import { Button, Card, CardHeader, Input, PageHeader, Select } from '../components/ui'
import { apiError, profileApi } from '../lib/api'
import { useAuth } from '../lib/auth'
import { formatDateTime } from '../lib/format'
import { LANGUAGES } from '../lib/languages'

export default function Profile() {
  const { user, setUser } = useAuth()
  const [form, setForm] = useState({ full_name: '', bio: '', preferred_language: 'python', learning_level: 'beginner' })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (user) setForm({ full_name: user.full_name, bio: user.bio || '', preferred_language: user.preferred_language, learning_level: user.learning_level })
  }, [user])

  const save = async (e) => {
    e.preventDefault()
    if (form.full_name.trim().length < 2) { setError('Please enter your full name'); return }
    setError(null)
    setSaving(true)
    try {
      setUser(await profileApi.update({ ...form, full_name: form.full_name.trim() }))
      toast.success('Profile updated')
    } catch (err) { toast.error(apiError(err).message) } finally { setSaving(false) }
  }

  return (
    <div className="max-w-3xl">
      <PageHeader title="Profile" description="How CodeMentor knows you." />
      <Card className="mb-6 flex items-center gap-4 p-5">
        <Avatar name={user.full_name} className="size-14 text-lg" />
        <div><p className="font-semibold">{user.full_name}</p><p className="text-[13px] text-muted">{user.email}</p>
          <p className="mt-0.5 text-xs text-subtle">Member since {formatDateTime(user.created_at)}</p></div>
      </Card>
      <Card>
        <CardHeader title="Profile information" subtitle="Your learning level changes how the AI mentor explains things." />
        <form onSubmit={save} className="grid gap-4 p-5 sm:grid-cols-2">
          <Input label="Full name" value={form.full_name} error={error} onChange={(e) => setForm({ ...form, full_name: e.target.value })} maxLength={120} />
          <Input label="Email" value={user.email} disabled hint="Email can't be changed" />
          <Select label="Preferred programming language" value={form.preferred_language} onChange={(e) => setForm({ ...form, preferred_language: e.target.value })}>
            {LANGUAGES.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
          </Select>
          <Select label="Learning level" value={form.learning_level} onChange={(e) => setForm({ ...form, learning_level: e.target.value })}>
            <option value="beginner">Beginner</option><option value="intermediate">Intermediate</option><option value="advanced">Advanced</option>
          </Select>
          <label className="sm:col-span-2">
            <span className="mb-1.5 block text-[13px] font-medium">About you</span>
            <textarea value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} rows={3} maxLength={500}
              placeholder="What are you learning to code for?" className="w-full rounded-md border border-line bg-surface-2 p-3 text-sm focus:border-accent focus:outline-none" />
          </label>
          <div className="sm:col-span-2"><Button type="submit" variant="primary" loading={saving}>Save changes</Button></div>
        </form>
      </Card>
    </div>
  )
}
