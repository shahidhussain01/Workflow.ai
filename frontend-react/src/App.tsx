import { useEffect, useState } from 'react'
import './App.css'

interface Dashboard {
  customers: number
  active_projects: number
  open_tasks: number
  overdue_tasks: number
  unpaid_total: number
  summary_en: string
  summary_de: string
}
interface Project { id: number; title: string; status: string }
interface Task { id: number; title: string; status: string }
interface SearchResult { customers: Array<{id:number;name:string}>; projects: Project[]; tasks: Task[] }
interface Report { projects_by_status: Record<string,number>; tasks_by_status: Record<string,number>; invoice_totals_by_status: Record<string,number> }

async function api<T>(path: string, token: string, options: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...options,
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
  })
  if (!response.ok) throw new Error(await response.text())
  return response.json() as Promise<T>
}

export default function App() {
  const [token, setToken] = useState(localStorage.getItem('wf_token') ?? '')
  const [name, setName] = useState('Demo User')
  const [email, setEmail] = useState('demo@workflow.ai')
  const [password, setPassword] = useState('demo1234')
  const [dashboard, setDashboard] = useState<Dashboard | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [tasks, setTasks] = useState<Task[]>([])
  const [projectTitle, setProjectTitle] = useState('')
  const [taskTitle, setTaskTitle] = useState('')
  const [message, setMessage] = useState('')
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult | null>(null)
  const [report, setReport] = useState<Report | null>(null)

  async function load(activeToken = token) {
    if (!activeToken) return
    setDashboard(await api<Dashboard>('/api/dashboard', activeToken))
    setProjects(await api<Project[]>('/api/projects', activeToken))
    setTasks(await api<Task[]>('/api/tasks', activeToken))
    setReport(await api<Report>('/api/reports/overview', activeToken))
  }

  useEffect(() => { load().catch(() => setMessage('Backend offline or login expired')) }, [])

  async function login() {
    try {
      const data = await api<{ token: string; name: string }>('/api/register', '', {
        method: 'POST', body: JSON.stringify({ name, email, password }),
      }).catch(() => api<{ token: string; name: string }>('/api/login', '', {
        method: 'POST', body: JSON.stringify({ email, password }),
      }))
      setToken(data.token)
      localStorage.setItem('wf_token', data.token)
      setMessage(`Logged in as ${data.name}`)
      await load(data.token)
    } catch {
      setMessage('Login failed. Is the backend running on port 8000?')
    }
  }

  async function add(kind: 'projects' | 'tasks', title: string) {
    if (!title.trim()) return
    await api(`/api/${kind}`, token, { method: 'POST', body: JSON.stringify({ title }) })
    setProjectTitle(''); setTaskTitle('')
    await load()
  }

  async function search() {
    if (!token) return
    setResults(await api<SearchResult>(`/api/search?q=${encodeURIComponent(query)}`, token))
  }

  const cards: Array<[string, number]> = dashboard ? [
    ['Customers', dashboard.customers],
    ['Active projects', dashboard.active_projects],
    ['Open tasks', dashboard.open_tasks],
    ['Overdue tasks', dashboard.overdue_tasks],
    ['Unpaid invoices', dashboard.unpaid_total],
  ] : []

  return (
    <main>
      <header>
        <h1>WorkFlow AI</h1>
        <p>Business operations software — React + TypeScript frontend, FastAPI backend.</p>
      </header>
      <section>
        <h2>Demo login</h2>
        <input value={name} onChange={e => setName(e.target.value)} placeholder="Name" />
        <input value={email} onChange={e => setEmail(e.target.value)} placeholder="Email" />
        <input type="password" value={password} onChange={e => setPassword(e.target.value)} placeholder="Password" />
        <button onClick={login}>Register / Login</button>
        <span>{message}</span>
      </section>
      <div className="cards">
        {cards.map(([label, value]) => (
          <div className="card" key={label}><div className="num">{value}</div><div>{label}</div></div>
        ))}
      </div>
      <section>
        <h2>AI summary</h2>
        <p>{dashboard?.summary_en ?? 'Login to load your dashboard.'}</p>
        <p>{dashboard?.summary_de}</p>
      </section>
      <section>
        <h2>Add work</h2>
        <input value={projectTitle} onChange={e => setProjectTitle(e.target.value)} placeholder="Project title" />
        <button onClick={() => add('projects', projectTitle)}>Add project</button>
        <input value={taskTitle} onChange={e => setTaskTitle(e.target.value)} placeholder="Task title" />
        <button onClick={() => add('tasks', taskTitle)}>Add task</button>
      </section>
      <section>
        <h2>Search</h2>
        <input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search customers, projects, tasks" />
        <button onClick={search}>Search</button>
        {results && <ul>
          {results.customers.map(c => <li key={'c'+c.id}>Customer: {c.name}</li>)}
          {results.projects.map(p => <li key={'p'+p.id}>Project: {p.title}</li>)}
          {results.tasks.map(t => <li key={'t'+t.id}>Task: {t.title}</li>)}
        </ul>}
      </section>
      <section>
        <h2>Business report</h2>
        <p>Projects: {report ? Object.entries(report.projects_by_status).map(([k,v]) => `${k}: ${v}`).join(', ') : '—'}</p>
        <p>Tasks: {report ? Object.entries(report.tasks_by_status).map(([k,v]) => `${k}: ${v}`).join(', ') : '—'}</p>
        <p>Invoices: {report ? Object.entries(report.invoice_totals_by_status).map(([k,v]) => `${k}: ${v}`).join(', ') : '—'}</p>
      </section>
      <section>
        <h2>Projects</h2>
        <ul>{projects.map(p => <li key={p.id}>{p.title} — {p.status}</li>)}</ul>
        <h2>Tasks</h2>
        <ul>{tasks.map(t => <li key={t.id}>{t.title} — {t.status}</li>)}</ul>
      </section>
    </main>
  )
}
