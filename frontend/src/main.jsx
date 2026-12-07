import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import { DialogProvider } from './components/layout/DialogProvider'
import { I18nProvider } from './i18n/I18nProvider'
import { TelaDeErro } from './components/layout/TelaDeErro'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    {/* Uma falha ao desenhar mostra o que fazer, em vez de uma janela vazia (as abas têm a própria, em App). */}
    <TelaDeErro onde="app"><I18nProvider><DialogProvider><App /></DialogProvider></I18nProvider></TelaDeErro>
  </StrictMode>,
)
