import { useEffect, useRef, useState } from 'react'
import { ShieldCheck } from 'lucide-react'

async function send(action, body) {
  return fetch('/auth/recovery/' + action, {
    method: 'POST',
    credentials: 'same-origin',
    cache: 'no-store',
    redirect: 'error',
    body: new URLSearchParams(body),
  })
}

export default function RecoveryCodes() {
  const [editing, setEditing] = useState(false)
  const [preview, setPreview] = useState(null)
  const [saved, setSaved] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const previewHeading = useRef(null)

  function close(message = '') {
    setPreview(null)
    setEditing(false)
    setSaved(false)
    setError('')
    setNotice(message)
  }

  useEffect(() => {
    if (!preview) return
    previewHeading.current?.focus()
    const expire = () => close('Preview closed. Discard the unconfirmed codes and start again.')
    const timeout = setTimeout(expire, Math.max(0, preview.deadline - Date.now()))
    window.addEventListener('pagehide', expire)
    return () => {
      clearTimeout(timeout)
      window.removeEventListener('pagehide', expire)
    }
  }, [preview])

  async function prepare(event) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    event.currentTarget.reset()
    setBusy(true)
    setError('')
    const started = Date.now()
    try {
      const response = await send('prepare', fields)
      if (response.status === 401) {
        close()
        setError('Your session expired. Reload and sign in again.')
      } else if (response.status === 429) {
        setError('Too many attempts. Wait one minute and try again.')
      } else if (response.status === 403) {
        setError('Check your password and enter a new six-digit authenticator code.')
      } else if (response.ok) {
        const { codes, nonce, seconds } = await response.json()
        setPreview({ codes, nonce, deadline: started + seconds * 1000 })
      } else {
        setError('Unable to generate codes. Your current codes still work.')
      }
    } catch {
      setError('Connection interrupted. Your current codes still work.')
    } finally {
      setBusy(false)
    }
  }

  async function confirm() {
    if (!saved || busy) return
    setBusy(true)
    const { nonce } = preview
    setPreview(null)
    setEditing(false)
    setSaved(false)
    try {
      const response = await send('confirm', { nonce })
      if (response.status === 204) {
        close('Five new recovery codes are active. Your previous codes have been retired.')
      } else if (response.status === 409 || response.status === 401) {
        setError('This preview is no longer valid. Discard these codes and start again.')
      } else {
        throw new Error()
      }
    } catch {
      setError('Activation could not be confirmed. Keep both sets private and repeat replacement with a fresh code.')
    } finally {
      setBusy(false)
    }
  }

  function cancel() {
    if (preview) {
      // Without confirmation the preview expires even if cancellation cannot reach the server.
      send('cancel', { nonce: preview.nonce }).catch(() => {})
    }
    close('Replacement cancelled. Your current recovery codes still work.')
  }

  return (
    <section className="recovery" aria-labelledby="recovery-title">
      <h2 id="recovery-title"><ShieldCheck aria-hidden="true" size={19} /> Recovery codes</h2>
      <p>Use a recovery code with your password if you lose access to your authenticator.
        Replacing codes keeps your authenticator connected.</p>
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
      {!editing && (
        <button type="button" disabled={busy} onClick={() => {
          setError('')
          setNotice('')
          setEditing(true)
        }}>
          {busy ? 'Activating…' : 'Replace recovery codes'}
        </button>
      )}
      {editing && !preview && (
        <form method="post" action="/auth/recovery/prepare" onSubmit={prepare}>
          <label>Administrator password
            <input type="password" name="password" autoComplete="current-password" required autoFocus />
          </label>
          <label>Six-digit authenticator code
            <input name="code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6}
              autoComplete="one-time-code" required />
          </label>
          <p>If you just signed in, wait for the next code. Your current recovery codes stay active until you confirm.</p>
          <div className="actions">
            <button type="submit" className="primary" disabled={busy}>
              {busy ? 'Verifying…' : 'Generate five codes'}
            </button>
            <button type="button" disabled={busy} onClick={cancel}>Cancel</button>
          </div>
        </form>
      )}
      {preview && (
        <div className="recovery-preview">
          <h3 tabIndex={-1} ref={previewHeading}>Save these five codes now</h3>
          <p>Shown once, for up to five minutes. Save them in a password manager or on paper.
            Activating them will invalidate all previous recovery codes.</p>
          <pre aria-label="New recovery codes" translate="no">{preview.codes.join('\n')}</pre>
          <label className="recovery-saved">
            <input type="checkbox" checked={saved} onChange={(event) => setSaved(event.target.checked)} />
            I have saved all five codes
          </label>
          <div className="actions">
            <button type="button" className="primary" disabled={!saved || busy} onClick={confirm}>
              Activate new codes
            </button>
            <button type="button" onClick={cancel}>Cancel</button>
          </div>
        </div>
      )}
    </section>
  )
}
