import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { preloadPhotos } from './phone/preloadPhotos'

// Warm the family photos before the first payee grid opens (they flashed as empty circles).
preloadPhotos()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
