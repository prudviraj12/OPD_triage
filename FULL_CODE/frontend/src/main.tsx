import '@fontsource-variable/inter'
import './styles.css'
import './features/features.css'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { App } from './App'

const cache = new QueryClient({
  defaultOptions: { queries: { staleTime: 2000, retry: false } },
})

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={cache}><BrowserRouter><App /></BrowserRouter></QueryClientProvider>
  </StrictMode>,
)
