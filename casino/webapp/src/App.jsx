import { lazy, Suspense } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import Layout from "./components/Layout.jsx";
import { AppProvider } from "./context/AppContext.jsx";

// Страницы грузятся по требованию — главная открывается быстрее, а тяжёлые
// разделы (игровой стол, админка) подгружаются только при переходе.
const HomePage = lazy(() => import("./pages/HomePage.jsx"));
const GamePage = lazy(() => import("./pages/GamePage.jsx"));
const StatsPage = lazy(() => import("./pages/StatsPage.jsx"));
const DonatePage = lazy(() => import("./pages/DonatePage.jsx"));
const AdminPage = lazy(() => import("./pages/AdminPage.jsx"));

function PageLoader() {
  return (
    <div className="card center-card page-loader">
      <span className="spinner big" />
      <p className="muted">Загружаем раздел…</p>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppProvider>
        <Routes>
          <Route element={<Layout />}>
            <Route
              index
              element={(
                <Suspense fallback={<PageLoader />}>
                  <HomePage />
                </Suspense>
              )}
            />
            <Route
              path="game"
              element={(
                <Suspense fallback={<PageLoader />}>
                  <GamePage />
                </Suspense>
              )}
            />
            {/* Прямая ссылка-приглашение: /join/CODE — сразу входит в комнату */}
            <Route
              path="join/:code"
              element={(
                <Suspense fallback={<PageLoader />}>
                  <GamePage />
                </Suspense>
              )}
            />
            <Route
              path="stats"
              element={(
                <Suspense fallback={<PageLoader />}>
                  <StatsPage />
                </Suspense>
              )}
            />
            <Route
              path="donate"
              element={(
                <Suspense fallback={<PageLoader />}>
                  <DonatePage />
                </Suspense>
              )}
            />
            <Route
              path="admin"
              element={(
                <Suspense fallback={<PageLoader />}>
                  <AdminPage />
                </Suspense>
              )}
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </AppProvider>
    </BrowserRouter>
  );
}
