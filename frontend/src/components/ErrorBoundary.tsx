import React from 'react';

interface ErrorIconProps {
  className?: string;
}

export function ErrorIcon({ className = 'w-24 h-24' }: ErrorIconProps): React.JSX.Element {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="1.5" />
      <path d="M12 8v5" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
      <path d="M12 16h.01" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
    </svg>
  );
}

export interface ErrorPageProps {
  status?: number;
  title?: string;
  message?: string;
  retryLabel?: string;
  homeLabel?: string;
  onRetry?: () => void;
  homeHref?: string;
}

export function ErrorPage({
  status = 500,
  title,
  message,
  retryLabel = '再試行',
  homeLabel = 'ホームに戻る',
  onRetry,
  homeHref = '/',
}: ErrorPageProps): React.JSX.Element {
  const defaultTitle = 'サービス利用不可';
  const defaultMessage =
    status === 404
      ? 'お探しのページは存在しないか、移動した可能性があります。URL をご確認ください。'
      : '問題が発生しました。時間をおいて再度お試しください。';

  return (
    <div className="min-h-screen flex items-center justify-center bg-gradient-to-b from-gray-900 to-gray-800 p-6">
      <main
        role="main"
        className="max-w-3xl w-full bg-gray-900 border border-gray-800 shadow-lg rounded-2xl p-8 md:p-12 text-gray-100"
        aria-labelledby="error-heading"
      >
        <div className="flex flex-col md:flex-row items-center gap-8">
          <div className="flex-shrink-0 flex items-center justify-center rounded-full bg-red-900/40 p-4 md:p-6">
            <ErrorIcon className="w-20 h-20 text-red-600 dark:text-red-400" />
          </div>

          <div className="flex-1">
            <h1 id="error-heading" className="text-2xl md:text-3xl font-semibold leading-tight">
              {title || defaultTitle}
            </h1>

            <p className="mt-2 text-sm md:text-base text-gray-300">{message || defaultMessage}</p>

            <div className="mt-6 flex flex-wrap gap-3 items-center">
              {onRetry ? (
                <button
                  type="button"
                  onClick={onRetry}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-red-300"
                >
                  {retryLabel}
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => window.location.reload()}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-500 text-white font-medium shadow-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-red-300"
                >
                  ページを再読み込み
                </button>
              )}

              <a
                href={homeHref}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-gray-700 bg-transparent hover:bg-gray-50 dark:hover:bg-gray-800 text-sm"
              >
                {homeLabel}
              </a>
            </div>
          </div>
        </div>

        <footer className="mt-8 text-xs text-gray-400">
          もし問題が続く場合はサポートまでお問い合わせください。
        </footer>
      </main>
    </div>
  );
}

export interface ErrorBoundaryProps {
  children: React.ReactNode;
  onError?: (error: Error, info: React.ErrorInfo) => void;
  fallback?:
    | React.ReactNode
    | ((args: { error: Error; info: React.ErrorInfo | null }) => React.ReactNode);
}

interface ErrorBoundaryState {
  error: Error | null;
  info: React.ErrorInfo | null;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { error: null, info: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error, info: null };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo) {
    this.setState({ info });
    const { onError } = this.props;
    if (onError) {
      try {
        onError(error, info);
      } catch {
        throw new Error('Internal Server Error');
      }
    }
  }

  render() {
    const { error, info } = this.state;
    const { fallback, children } = this.props;
    if (error) {
      if (fallback) {
        return typeof fallback === 'function' ? fallback({ error, info }) : fallback;
      }

      return (
        <ErrorPage
          status={500}
          title="予期せぬエラーが発生しました"
          message={error?.message || 'アプリでエラーが発生しました。'}
        />
      );
    }
    return children;
  }
}

export default ErrorBoundary;
