import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Home from './pages/Home'
import Alerts from './pages/Alerts'
import Costs from './pages/Costs'
import Discounts from './pages/Discounts'
import Trends from './pages/Trends'
import Simulator from './pages/Simulator'
import Chat from './pages/Chat'
import Drafts from './pages/Drafts'
import Reports from './pages/Reports'
import MyData from './pages/MyData'
import Policy from './pages/Policy'

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/alertas" element={<Alerts />} />
          <Route path="/costos" element={<Costs />} />
          <Route path="/descuentos" element={<Discounts />} />
          <Route path="/fichas" element={<Trends />} />
          <Route path="/simulador" element={<Simulator />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/borradores" element={<Drafts />} />
          <Route path="/reportes" element={<Reports />} />
          <Route path="/mis-datos" element={<MyData />} />
          <Route path="/politica" element={<Policy />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
