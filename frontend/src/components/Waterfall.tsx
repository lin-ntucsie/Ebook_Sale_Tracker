import React, { useState, useEffect, useMemo, useRef } from 'react';
import { Series } from '../types/index.js';
import { SeriesCard } from './SeriesCard.js';

export function FadeInItem({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [isVisible, setIsVisible] = useState(false);

  useEffect(() => {
    if (!ref.current) return () => {};

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            setIsVisible(true);
            observer.disconnect();
          }
        });
      },
      { root: null, rootMargin: '50px', threshold: 0.1 },
    );

    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={ref}
      className={`transition-all duration-300 ease-out transform ${
        isVisible ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-8'
      }`}
    >
      {children}
    </div>
  );
}

interface WaterfallProps {
  data: Series[];
  resetKey: number;
}

interface ColumnItem extends Series {
  originalIndex: number;
}

export function Waterfall({ data, resetKey }: WaterfallProps): React.JSX.Element {
  const [numCols, setNumCols] = useState<number>(1);

  useEffect(() => {
    const handleResize = () => {
      const width = window.innerWidth;
      if (width >= 1280) setNumCols(4);
      else if (width >= 1024) setNumCols(3);
      else if (width >= 768) setNumCols(2);
      else setNumCols(1);
    };

    handleResize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  const distributedData: ColumnItem[][] = useMemo(() => {
    const cols: ColumnItem[][] = Array.from({ length: numCols }, () => []);
    const colHeights = new Array(numCols).fill(0);

    const indexedData: ColumnItem[] = data.map((series, index) => ({
      ...series,
      originalIndex: index,
    }));

    indexedData.forEach((series) => {
      let minColIndex = 0;
      for (let i = 1; i < numCols; i += 1) {
        if (colHeights[i] < colHeights[minColIndex]) {
          minColIndex = i;
        }
      }
      cols[minColIndex].push(series);

      const listHeightLimit = 49 * 4;
      const listRowSpace = 1 * 4;
      const listRowHeight = 20 + 16 + 4;

      const listHeight = Math.min(
        series.info.length * listRowHeight - listRowSpace,
        listHeightLimit,
      );

      const cardPadding = 4 * 4 * 2;
      const titleHeight = 24 + 16 + 4;
      const imageHeight = 36 * 4;

      const estimatedCardHeight = Math.max(listHeight + titleHeight, imageHeight) + cardPadding;

      colHeights[minColIndex] += estimatedCardHeight;
    });

    return cols;
  }, [data, numCols]);

  return (
    <div className="flex gap-6 items-start">
      {distributedData.map((col, colIndex) => (
        <div key={col[0]?.name || colIndex} className="flex-1 flex flex-col gap-6 min-w-0">
          {col.map((series) => (
            <FadeInItem key={`${series.name}-${resetKey}`}>
              <SeriesCard
                series={series}
                className=""
                priority={series.originalIndex < 2 * numCols ? 'high' : 'low'}
              />
            </FadeInItem>
          ))}
        </div>
      ))}
    </div>
  );
}

export default Waterfall;
