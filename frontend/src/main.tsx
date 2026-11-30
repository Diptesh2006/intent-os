import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { EvidencePage } from './pages/EvidencePage';
import { Home } from './pages/Home';
import { IntentPage } from './pages/IntentPage';
import { MapPage } from './pages/MapPage';
import { ProofPage } from './pages/ProofPage';
import './styles.css';

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 10_000, refetchOnWindowFocus: false, retry: 1 } },
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/proof/:id" element={<ProofPage />} />
          <Route element={<Layout />}>
            <Route index element={<Home />} />
            <Route path="/intents/:id" element={<IntentPage />} />
            <Route path="/map" element={<MapPage />} />
            <Route path="/evidence" element={<EvidencePage />} />
            <Route path="*" element={<Home />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
