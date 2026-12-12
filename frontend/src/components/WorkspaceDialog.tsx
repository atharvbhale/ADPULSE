import { useState } from 'react'
import type { FormEvent } from 'react'
import { Archive, Check, Pencil, Plus, X } from 'lucide-react'
import type { Workspace } from '../lib/api'

type Props = {
  workspaces: Workspace[]
  activeWorkspaceId: number
  busy?: boolean
  onClose: () => void
  onCreate: (name: string) => Promise<void>
  onRename: (id: number, name: string) => Promise<void>
  onArchive: (workspace: Workspace) => Promise<void>
}

export default function WorkspaceDialog({
  workspaces,
  activeWorkspaceId,
  busy = false,
  onClose,
  onCreate,
  onRename,
  onArchive,
}: Props) {
  const [newName, setNewName] = useState('')
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editingName, setEditingName] = useState('')
  const [working, setWorking] = useState(false)
  const [error, setError] = useState('')

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setWorking(true)
    setError('')
    try {
      await onCreate(newName.trim())
      setNewName('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not create workspace.')
    } finally {
      setWorking(false)
    }
  }

  async function saveRename(id: number) {
    if (!editingName.trim()) return
    setWorking(true)
    setError('')
    try {
      await onRename(id, editingName.trim())
      setEditingId(null)
      setEditingName('')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not rename workspace.')
    } finally {
      setWorking(false)
    }
  }

  async function archive(workspace: Workspace) {
    if (workspace.is_default) return
    const confirmed = window.confirm(`Archive “${workspace.name}”? Its ads will be moved into the default workspace.`)
    if (!confirmed) return
    setWorking(true)
    setError('')
    try {
      await onArchive(workspace)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not archive workspace.')
    } finally {
      setWorking(false)
    }
  }

  return (
    <div className="dialog-backdrop" role="presentation" onMouseDown={event => {
      if (event.target === event.currentTarget && !working && !busy) onClose()
    }}>
      <section className="workspace-dialog" role="dialog" aria-modal="true" aria-labelledby="workspace-dialog-title">
        <div className="dialog-heading">
          <div>
            <span className="eyebrow accent">WORKSPACE CONTROL</span>
            <h2 id="workspace-dialog-title">Organise your research.</h2>
            <p className="dialog-intro">Keep ad libraries, analysis history and experiments grouped by project.</p>
          </div>
          <button className="icon-btn" type="button" aria-label="Close workspace settings" onClick={onClose} disabled={working || busy}><X size={16} /></button>
        </div>

        <form className="workspace-create-form" onSubmit={create}>
          <label className="field-label" htmlFor="new-workspace-name">CREATE WORKSPACE</label>
          <div className="workspace-create-row">
            <input id="new-workspace-name" className="dialog-input" value={newName} onChange={event => setNewName(event.target.value)} maxLength={120} minLength={2} placeholder="e.g. SaaS competitor research" required />
            <button className="primary-btn" type="submit" disabled={working || busy || newName.trim().length < 2}><Plus size={14} /> Create</button>
          </div>
        </form>

        <div className="workspace-manager-list">
          <div className="section-subhead"><b>YOUR WORKSPACES</b><span>{workspaces.length} ACTIVE</span></div>
          {workspaces.map(workspace => (
            <div className={`workspace-manager-row ${workspace.id === activeWorkspaceId ? 'active' : ''}`} key={workspace.id}>
              <div className="workspace-manager-main">
                <span className="workspace-avatar">{workspace.name.slice(0, 1).toUpperCase()}</span>
                <div className="workspace-manager-copy">
                  {editingId === workspace.id ? (
                    <input className="workspace-rename-input" value={editingName} onChange={event => setEditingName(event.target.value)} maxLength={120} autoFocus />
                  ) : (
                    <><b>{workspace.name}</b><small>{workspace.ad_count} ads · {workspace.is_default ? 'Default workspace' : 'Project workspace'}</small></>
                  )}
                </div>
              </div>
              <div className="workspace-manager-actions">
                {editingId === workspace.id ? (
                  <>
                    <button className="icon-btn" type="button" title="Save name" onClick={() => saveRename(workspace.id)} disabled={working || editingName.trim().length < 2}><Check size={14} /></button>
                    <button className="icon-btn" type="button" title="Cancel rename" onClick={() => setEditingId(null)} disabled={working}><X size={14} /></button>
                  </>
                ) : (
                  <>
                    <button className="icon-btn" type="button" title="Rename workspace" onClick={() => { setEditingId(workspace.id); setEditingName(workspace.name) }} disabled={working || busy}><Pencil size={14} /></button>
                    {!workspace.is_default && <button className="icon-btn danger-icon" type="button" title="Archive workspace" onClick={() => archive(workspace)} disabled={working || busy}><Archive size={14} /></button>}
                  </>
                )}
              </div>
            </div>
          ))}
          {!workspaces.length && <p className="muted">No active workspaces found.</p>}
        </div>

        {error && <div className="dialog-error" role="alert">{error}</div>}
        <div className="dialog-actions"><button className="secondary-btn" type="button" onClick={onClose} disabled={working || busy}>Done</button></div>
        <p className="dialog-footnote">Local workspace separation is active. Authentication and multi-user access controls are still required before public deployment.</p>
      </section>
    </div>
  )
}
