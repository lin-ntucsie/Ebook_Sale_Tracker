import React, { useContext, useCallback } from 'react';
import { Book, Series } from '../types/index.js';
import { SourceContext } from './Context.js';

interface SeriesCardProps {
  series: Series;
  priority?: 'high' | 'auto' | 'low';
  className?: string;
}

export function SeriesCard({
  series,
  className = '',
  priority = 'auto',
}: SeriesCardProps): React.JSX.Element {
  const source = useContext(SourceContext);

  const urlTable = useCallback(
    (book: Book) => {
      if (source === 'kindle') return `https://www.amazon.co.jp/dp/${book.asin}`;
      if (source === 'bw') return `https://bookwalker.jp/${book.bw_uuid}/`;
      if (source === 'kobo') return `https://books.rakuten.co.jp/rk/${book.kobo_uuid}/`;
      if (source === 'ebj') return `https://ebookjapan.yahoo.co.jp/books/${book.ebj_id}/`;
      return 'https://http.cat/404';
    },
    [source],
  );

  return (
    <div
      key={series.name}
      className={`bg-gray-800 shadow-md rounded-xl overflow-hidden transition-transform hover:scale-[1.02] border border-gray-700 ${className}`}
    >
      <div className="flex flex-row items-start p-4 gap-4">
        <img
          src={series.image.replace('SL500', 'SL250')}
          alt={series.name}
          fetchPriority={priority}
          loading={priority === 'low' ? 'lazy' : 'eager'}
          className="w-24 h-32 object-cover rounded-md flex-shrink-0"
        />

        <div className="flex flex-col flex-1 min-w-0">
          <h3 className="text-base font-semibold text-gray-100 whitespace-nowrap overflow-hidden">
            {series.name}
          </h3>
          <div className="flex flex-row items-start gap-1 mb-1">
            <p className="text-xs text-gray-400 flex-none">{series.info[0].genre || '不明'}</p>
            <p className="text-xs text-gray-400 truncate flex-1">
              出版社：{series.publisher || '不明'}
            </p>
          </div>

          <div className="space-y-1 overflow-y-auto max-h-49 card-scrollbar">
            {series.info.map((book) => (
              <div key={book.asin}>
                <a
                  href={urlTable(book)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-300 hover:underline font-medium block whitespace-nowrap overflow-hidden text-sm"
                >
                  {book.title}
                </a>
                <p className="text-xs text-gray-300">
                  ¥{book.price}
                  {`(${book.point}pt)`} ｜ {book.discount}%OFF
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default SeriesCard;
