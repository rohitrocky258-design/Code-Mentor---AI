import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { Toaster } from 'react-hot-toast'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './lib/auth'
import './index.css'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
        <Toaster
          position="bottom-right"
          toastOptions={{
            style: { background: 'var(--c-surface-2)', color: 'var(--c-fg)', border: '1px solid var(--c-border)', fontSize: 13 },
          }}
        />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
