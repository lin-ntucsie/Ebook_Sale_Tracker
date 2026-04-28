import React from 'react';

interface LoadingIconProps {
  size?: string;
  className?: string;
}

export function LoadingIconDots({
  size = 'md',
  className = '',
}: LoadingIconProps): React.JSX.Element {
  const sizeMap: Record<string, string> = {
    xs: 'w-4 h-4',
    sm: 'w-6 h-6',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  const sizeClass = sizeMap[size] || sizeMap.md;

  return (
    <span role="status" aria-label="Loading" className={`inline-flex items-center ${className}`}>
      <svg
        className={sizeClass}
        viewBox="0 0 120 30"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        focusable="false"
      >
        <circle cx="15" cy="15" r="10">
          <animate
            attributeName="opacity"
            from="0.2"
            to="1"
            dur="0.8s"
            begin="0s"
            repeatCount="indefinite"
          />
          <animate
            attributeName="r"
            from="6"
            to="10"
            dur="0.8s"
            begin="0s"
            repeatCount="indefinite"
          />
        </circle>
        <circle cx="60" cy="15" r="10">
          <animate
            attributeName="opacity"
            from="0.2"
            to="1"
            dur="0.8s"
            begin="0.16s"
            repeatCount="indefinite"
          />
          <animate
            attributeName="r"
            from="6"
            to="10"
            dur="0.8s"
            begin="0.16s"
            repeatCount="indefinite"
          />
        </circle>
        <circle cx="105" cy="15" r="10">
          <animate
            attributeName="opacity"
            from="0.2"
            to="1"
            dur="0.8s"
            begin="0.32s"
            repeatCount="indefinite"
          />
          <animate
            attributeName="r"
            from="6"
            to="10"
            dur="0.8s"
            begin="0.32s"
            repeatCount="indefinite"
          />
        </circle>
      </svg>
    </span>
  );
}

export function LoadingIcon({ size = 'md', className = '' }: LoadingIconProps): React.JSX.Element {
  const sizeMap: Record<string, string> = {
    xs: 'w-4 h-4',
    sm: 'w-6 h-6',
    md: 'w-8 h-8',
    lg: 'w-12 h-12',
  };

  const sizeClass = sizeMap[size] || sizeMap.md;

  return (
    <span role="status" aria-label="Loading" className={`inline-flex items-center ${className}`}>
      <svg
        className={`${sizeClass} animate-spin text-gray-300`}
        viewBox="0 0 24 24"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        focusable="false"
      >
        <circle
          className="opacity-25"
          cx="12"
          cy="12"
          r="6"
          stroke="currentColor"
          strokeWidth="4"
        />
        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
      </svg>
    </span>
  );
}

export function Loading(): React.JSX.Element {
  return (
    <div className="bg-gray-900 w-full min-h-screen flex justify-center items-center">
      <div className="inline-flex items-center text-2xl leading-none font-semibold text-white ease-in-out">
        <LoadingIcon size="lg" className="mr-3 -ml-1 mt-2" />
        Loading...
      </div>
    </div>
  );
}

export default Loading;
