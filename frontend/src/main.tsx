import { StrictMode, useEffect } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import Stage2Access from './Stage2Access.tsx'

function LocalPreviewRedirect() {
  const configuredPort = import.meta.env.VITE_EEP_PREVIEW_PORT || '8443'
  const port = Number(configuredPort)
  const validPort = /^\d{1,5}$/.test(configuredPort) && port >= 1 && port <= 65535
  const previewUrl = validPort ? `https://127.0.0.1:${port}/${window.location.hash}` : null
  useEffect(() => { if (previewUrl) window.location.replace(previewUrl) }, [previewUrl])
  if (!previewUrl) return <main style={{fontFamily:'system-ui',maxWidth:520,margin:'12vh auto',padding:24}}>
    <h1>Check the preview port</h1><p>Set VITE_EEP_PREVIEW_PORT to the port used by your local preview (1–65535), then restart the frontend development server.</p>
  </main>
  return <main style={{fontFamily:'system-ui',maxWidth:520,margin:'12vh auto',padding:24}}>
    <h1>Opening Environiqa Engineering</h1><p>Opening the local preview. Start the preview on port {port} and keep its terminal open.</p>
    <a href={previewUrl}>Open sign-in</a>
  </main>
}

const localDev = import.meta.env.DEV && ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {localDev && import.meta.env.VITE_EEP_LEGACY !== '1' ? <LocalPreviewRedirect /> :
      import.meta.env.VITE_EEP_STAGE2 === '1' ? <Stage2Access /> : <App />}
  </StrictMode>,
)
