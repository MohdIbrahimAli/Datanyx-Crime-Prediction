import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import AppShell from './components/AppShell.jsx'
import LoadingState from './components/LoadingState.jsx'
import Overview from './pages/Overview.jsx'

// Heavier pages (maps, charts, markdown) load on first visit so the landing page opens fast.
const LiveMap = lazy(() => import('./pages/LiveMap.jsx'))
const Trends = lazy(() => import('./pages/Trends.jsx'))
const Alerts = lazy(() => import('./pages/Alerts.jsx'))
const ModelLab = lazy(() => import('./pages/ModelLab.jsx'))
const Methodology = lazy(() => import('./pages/Methodology.jsx'))

const page = (Component) => (
  <Suspense fallback={<LoadingState label="Loading page" height="min-h-80" />}>
    <Component />
  </Suspense>
)

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<Overview />} />
          <Route path="map" element={page(LiveMap)} />
          <Route path="trends" element={page(Trends)} />
          <Route path="alerts" element={page(Alerts)} />
          <Route path="model" element={page(ModelLab)} />
          <Route path="methodology" element={page(Methodology)} />
          <Route path="*" element={<Overview />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
