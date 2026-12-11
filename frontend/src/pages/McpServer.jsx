import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { Cable, Copy, KeyRound } from 'lucide-react'
import api from '../lib/api'
import { useToast } from '../lib/ToastContext'

const TOOL_HELP = {
  execute_pipeline: 'Run a pipeline by project and pipeline id',
  list_pipelines: 'List pipelines in a project',
  list_projects: 'List projects visible to this credential',
  get_transaction: 'Fetch a transaction by id',
  trigger_schedule: 'Run a scheduled job immediately',
}

export default function McpServer() {
  const { toast } = useToast()
  const [cfg, setCfg] = useState(null)
  const [saving, setSaving] = useState(false)

  async function load() {
    const { data } = await api.get('/mcp')
    setCfg(data)
  }

  useEffect(() => {
    load().catch((err) => toast(err?.response?.data?.detail || 'Failed to load MCP settings', { kind: 'error' }))
  }, [])

  const clientJson = useMemo(() => {
    if (!cfg) return ''
    const url = cfg.endpoint_url || 'http://localhost:8000/mcp'
    return JSON.stringify(
      {
        mcpServers: {
          nexus: {
            url,
            headers: {
              'X-Consumer-Key': 'YOUR_KEY',
              'X-Consumer-Secret': 'YOUR_SECRET',
            },
          },
        },
      },
      null,
      2,
    )
  }, [cfg])

  async function save(next) {
    setSaving(true)
    try {
      const { data } = await api.put('/mcp', next)
      setCfg((prev) => ({ ...prev, ...data }))
      toast('MCP settings saved')
      await load()
    } catch (err) {
      toast(err?.response?.data?.detail || 'Save failed', { kind: 'error' })
    } finally {
      setSaving(false)
    }
  }

  function toggleEnabled() {
    if (!cfg) return
    save({ enabled: !cfg.enabled })
  }

  function toggleTool(name) {
    if (!cfg) return
    const tools = { ...(cfg.tools || {}), [name]: !cfg.tools?.[name] }
    save({ tools })
  }

  function copyText(text) {
    navigator.clipboard.writeText(text).then(
      () => toast('Copied'),
      () => toast('Copy failed', { kind: 'error' }),
    )
  }

  if (!cfg) return <div className="empty-state">Loading…</div>

  const tools = cfg.tools || {}

  return (
    <div>
      <div className="page-title-row">
        <div>
          <h1>MCP Server</h1>
          <p>Model Context Protocol — Streamable HTTP for AI clients (Cursor, Claude, agents).</p>
        </div>
        <span className={`badge ${cfg.enabled ? 'badge-green' : 'badge-gray'}`}>{cfg.enabled ? 'Enabled' : 'Disabled'}</span>
      </div>

      <div className="panel">
        <div className="panel-header"><h3><Cable size={15} /> Connection</h3></div>
        <div className="panel-body">
          <div className="form-row-2">
            <div className="field">
              <label>Enable MCP endpoint</label>
              <button type="button" className="btn" onClick={toggleEnabled} disabled={saving}>
                {cfg.enabled ? 'Disable' : 'Enable'}
              </button>
            </div>
            <div className="field">
              <label>Endpoint</label>
              <div className="mono" style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <span>{cfg.endpoint_url}</span>
                <button type="button" className="btn btn-sm" onClick={() => copyText(cfg.endpoint_url)}><Copy size={13} /></button>
              </div>
            </div>
          </div>
          <p className="muted" style={{ marginTop: 10 }}>
            Protocol: {cfg.protocol || 'Streamable HTTP'} · Version {cfg.protocol_version || '2025-03-26'}
          </p>
        </div>
      </div>

      <div className="panel" style={{ marginTop: 16 }}>
        <div className="panel-header"><h3><KeyRound size={15} /> Authentication</h3></div>
        <div className="panel-body">
          <p>
            MCP uses the same API clients as the Execute API. Issue a consumer key under{' '}
            <Link to="/api-clients">Administration → API clients</Link>.
            Optional project scope applies to MCP tools.
          </p>
          <p className="muted" style={{ marginTop: 8 }}>
            Supported: {(cfg.auth || []).join(' · ')}
          </p>
        </div>
      </div>

      <div className="panel" style={{ marginTop: 16 }}>
        <div className="panel-header"><h3>Exposed tools</h3></div>
        <table>
          <thead><tr><th>Tool</th><th>Description</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {(cfg.available_tools || Object.keys(TOOL_HELP)).map((name) => (
              <tr key={name}>
                <td className="mono">{name}</td>
                <td>{TOOL_HELP[name] || ''}</td>
                <td><span className={`badge ${tools[name] ? 'badge-green' : 'badge-gray'}`}>{tools[name] ? 'Enabled' : 'Disabled'}</span></td>
                <td>
                  <button type="button" className="btn btn-sm" disabled={saving} onClick={() => toggleTool(name)}>
                    {tools[name] ? 'Disable' : 'Enable'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="muted" style={{ padding: 12 }}>Only enable tools you want AI clients to call.</p>
      </div>

      <div className="panel" style={{ marginTop: 16 }}>
        <div className="panel-header" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <h3>Client configuration</h3>
          <button type="button" className="btn btn-sm" onClick={() => copyText(clientJson)}><Copy size={13} /> Copy JSON</button>
        </div>
        <div className="panel-body">
          <pre className="mono" style={{ whiteSpace: 'pre-wrap', margin: 0 }}>{clientJson}</pre>
          <p className="muted" style={{ marginTop: 10 }}>
            MCP does not store separate credentials. Disable the endpoint to reject all MCP traffic immediately.
          </p>
        </div>
      </div>
    </div>
  )
}
