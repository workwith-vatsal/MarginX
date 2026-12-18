import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/inter'
import './styles.css'
import App from './App'
import { guest } from './api/client'

createRoot(document.getElementById('root')).render(
  <BrowserRouter basename={guest ? '/demo' : '/'}>
    <App />
  </BrowserRouter>,
)
