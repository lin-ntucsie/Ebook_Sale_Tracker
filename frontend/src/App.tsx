import React, { Suspense } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { SalePage } from './components/SalePage.js';
import { Loading } from './components/Loading.js';
import { ErrorBoundary } from './components/ErrorBoundary.js';

const queryClient = new QueryClient();

export function App(): React.JSX.Element {
  return (
    <QueryClientProvider client={queryClient}>
      <ErrorBoundary>
        <Suspense fallback={<Loading />}>
          <SalePage />
        </Suspense>
      </ErrorBoundary>
    </QueryClientProvider>
  );
}

export default App;
