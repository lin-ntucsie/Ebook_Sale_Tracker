import React, { useState, useEffect, useMemo, useRef, useDeferredValue } from 'react';
import { useSuspenseQuery } from '@tanstack/react-query';
import { Series } from '../types/index.js';
import { Waterfall } from './Waterfall.js';
import { SourceContext } from './Context.js';

export interface BookFilter {
  threshold: number;
  genre: string;
  publisher: string;
  search: string;
}

export function SalePage(): React.JSX.Element {
  const defaultVisibleCount = 12;

  const [bookSource, setBookSource] = useState<string>('kindle');
  const [publisherFilter, setPublisherFilter] = useState<string>('all');
  const [genreFilter, setGenreFilter] = useState<string>('all');
  const [discountThreshold, setDiscountThreshold] = useState<number>(30);
  const [sortType, setSortType] = useState<string>('discount');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [visibleCount, setVisibleCount] = useState<number>(defaultVisibleCount);
  const [filterGroupId, setFilterGroupId] = useState<number>(0);

  const deferredQuery = useDeferredValue(searchQuery);

  const loaderRef = useRef<HTMLDivElement>(null);

  const { data } = useSuspenseQuery<Series[]>({
    queryFn: async () => {
      try {
        const res = await fetch('./price_cache.json.gz');
        if (!res.ok) throw new Error('gz fetch failed');

        const encoding = res.headers.get('Content-Encoding');
        if (encoding === 'gzip') {
          return await res.json();
        }

        const ds = new DecompressionStream('gzip');
        const decompressedStream = res.body!.pipeThrough(ds);
        const text = await new Response(decompressedStream).text();

        return JSON.parse(text);
      } catch {
        const fallBackRes = await fetch('./price_cache.json');
        if (!fallBackRes.ok) throw new Error('fetch failed');
        return fallBackRes.json();
      }
    },
    queryKey: ['SALE'],
    staleTime: Infinity,
    refetchInterval: 86400000,
    retry: 1,
  });

  const priceDate = useMemo(() => {
    if (bookSource === 'bw') {
      const bwData: Array<Series> = JSON.parse(JSON.stringify(data));
      return bwData.map((series) => {
        const seriesBWInfo = series.info.map((book) => {
          if (book.bw_price !== undefined && book.bw_discount !== undefined) {
            const bwPrice = {
              ...book,
              point: 0,
              price: book.bw_price,
              discount: book.bw_discount,
            };
            return bwPrice;
          }
          return book;
        });
        return { ...series, info: seriesBWInfo };
      });
    }
    if (bookSource === 'kobo') {
      const koboData: Array<Series> = JSON.parse(JSON.stringify(data));
      return koboData.map((series) => {
        const seriesKoboInfo = series.info.map((book) => {
          if (book.kobo_price !== undefined && book.kobo_discount !== undefined) {
            const koboPrice = {
              ...book,
              point: 0,
              price: book.kobo_price,
              discount: book.kobo_discount,
            };
            return koboPrice;
          }
          return book;
        });
        return { ...series, info: seriesKoboInfo };
      });
    }
    if (bookSource === 'ebj') {
      const ebjData: Array<Series> = JSON.parse(JSON.stringify(data));
      return ebjData.map((series) => {
        const seriesEBJInfo = series.info.map((book) => {
          if (book.ebj_price !== undefined && book.ebj_discount !== undefined) {
            const ebjPrice = {
              ...book,
              point: 0,
              price: book.ebj_price,
              discount: book.ebj_discount,
            };
            return ebjPrice;
          }
          return book;
        });
        return { ...series, info: seriesEBJInfo };
      });
    }
    return data;
  }, [data, bookSource]);

  const genreOptions = useMemo(() => {
    const countMap: Record<string, number> = {};
    let total = 0;
    priceDate?.forEach((series) => {
      const validBooks = series.info.filter((b) => {
        return b.discount >= discountThreshold;
      });
      validBooks.forEach((book) => {
        const gen = book.genre || '不明';
        countMap[gen] = (countMap[gen] || 0) + 1;
        total += 1;
      });
    });
    if (genreFilter !== 'all') {
      countMap[genreFilter] = countMap[genreFilter] || 0;
    }
    const result = Object.entries(countMap).sort((a, b) => b[1] - a[1]);
    return [['すべて', total] as [string, number], ...result];
  }, [priceDate, discountThreshold, genreFilter]);

  const publisherOptions = useMemo(() => {
    const countMap: Record<string, number> = {};
    let total = 0;
    priceDate?.forEach((series) => {
      const validBooks = series.info.filter((b) => {
        const validDiscount = b.discount >= discountThreshold;
        const validGenre = genreFilter === 'all' || genreFilter === b.genre;
        return validDiscount && validGenre;
      });
      if (validBooks.length > 0) {
        const pub = series.publisher || '不明';
        countMap[pub] = (countMap[pub] || 0) + validBooks.length;
        total += validBooks.length;
      }
    });
    if (publisherFilter !== 'all') {
      countMap[publisherFilter] = countMap[publisherFilter] || 0;
    }
    const result = Object.entries(countMap).sort((a, b) => b[1] - a[1]);
    return [['すべて', total] as [string, number], ...result];
  }, [priceDate, discountThreshold, genreFilter, publisherFilter]);

  const filteredBooks = useMemo(() => {
    const lowerQuery = deferredQuery.trim().toLowerCase();
    return (
      priceDate
        ?.filter((series) => {
          const pub = series.publisher || '不明';
          return publisherFilter === 'all' || pub === publisherFilter;
        })
        .map((series) => {
          let validBooks = series.info.filter((b) => b.discount >= discountThreshold);
          if (genreFilter !== 'all') {
            validBooks = validBooks.filter((b) => b.genre === genreFilter);
          }
          if (lowerQuery) {
            validBooks = validBooks.filter((bk) => bk.title.toLowerCase().includes(lowerQuery));
          }
          return { ...series, info: validBooks };
        })
        .filter((series) => series.info.length > 0) || []
    );
  }, [priceDate, publisherFilter, genreFilter, deferredQuery, discountThreshold]);

  const sortedBooks = useMemo(() => {
    const statsCache = new Map<string, number>();

    return filteredBooks.toSorted((a: Series, b: Series) => {
      const getStats = (s: Series): number => {
        if (statsCache.has(s.name)) return statsCache.get(s.name)!;
        let result = 0;
        if (sortType === 'price') {
          result = Math.min(...s.info.map((bk) => bk.price));
        } else if (sortType === 'point') {
          result = Math.max(...s.info.map((bk) => bk.point));
        } else if (sortType === 'discount') {
          result = Math.max(...s.info.map((bk) => bk.discount));
        } else if (sortType === 'update') {
          const dates = s.info.map((bk) => new Date(bk.update.replace(/-/g, '/')));
          const valids = dates.filter((d) => !Number.isNaN(d.getTime()));
          result = valids.length > 0 ? Math.max(...valids.map((d) => d.getTime())) : 0;
        } else if (sortType === 'release') {
          const dates = s.info.map((bk) => new Date(bk.release.replace(/-/g, '/')));
          const valids = dates.filter((d) => !Number.isNaN(d.getTime()));
          result = valids.length > 0 ? Math.max(...valids.map((d) => d.getTime())) : 0;
        } else return 0;

        statsCache.set(s.name, result);
        return result;
      };

      const A = getStats(a);
      const B = getStats(b);

      if (sortType === 'price') return A - B;
      return B - A;
    });
  }, [filteredBooks, sortType]);

  useEffect(() => {
    setVisibleCount(defaultVisibleCount);
    setFilterGroupId((prev) => prev + 1);
  }, [sortedBooks]);

  useEffect(() => {
    if (!loaderRef.current) return () => {};

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries[0].isIntersecting) {
          setVisibleCount((prev) => prev + defaultVisibleCount);
        }
      },
      { root: null, rootMargin: '200px' },
    );

    observer.observe(loaderRef.current);

    return () => observer.disconnect();
  }, []);

  return (
    <div className="p-6 bg-gray-900 min-h-screen text-gray-200">
      <div className="flex flex-wrap gap-4 justify-center">
        <h1 className="text-3xl font-bold mb-6 text-center text-gray-100">📚 電子書籍セール一覧</h1>
        <div className="flex flex-row items-center mb-6">
          <select
            name="bookSource"
            value={bookSource}
            onChange={(e) => setBookSource(e.target.value)}
            className="text-xl font-bold border border-gray-600 p-2 rounded bg-gray-800 text-gray-200"
          >
            <option value="kindle">Kindle</option>
            <option value="bw">BOOK☆WALKER</option>
            <option value="kobo">楽天Kobo</option>
            <option value="ebj">ebookjapan</option>
          </select>
        </div>
      </div>

      <div className="flex flex-wrap gap-4 mb-8 justify-center">
        <div className="flex flex-row items-center">
          <p className="mr-2 text-lg font-bold">割引率しきい値：</p>
          <select
            name="discountThreshold"
            value={discountThreshold}
            onChange={(e) => setDiscountThreshold(parseInt(e.target.value, 10))}
            className="border border-gray-600 p-2 rounded bg-gray-800 text-gray-200 max-w-28"
          >
            <option value="70">{'>70%OFF'}</option>
            <option value="50">{'>50%OFF'}</option>
            <option value="30">{'>30%OFF'}</option>
            <option value="0">{'>0%OFF'}</option>
          </select>
        </div>

        <div className="flex flex-row items-center">
          <p className="mr-2 text-lg font-bold">ジャンル：</p>
          <select
            name="genreFilter"
            value={genreFilter}
            onChange={(e) => setGenreFilter(e.target.value)}
            className="border border-gray-600 p-2 rounded bg-gray-800 text-gray-200 max-w-28"
          >
            {genreOptions.map(([gen, num]) => (
              <option key={gen} value={gen === 'すべて' ? 'all' : gen}>{`${gen} (${num})`}</option>
            ))}
          </select>
        </div>

        <div className="flex flex-row items-center">
          <p className="mr-2 text-lg font-bold">出版社：</p>
          <select
            name="publisherFilter"
            value={publisherFilter}
            onChange={(e) => setPublisherFilter(e.target.value)}
            className="border border-gray-600 p-2 rounded bg-gray-800 text-gray-200 max-w-28"
          >
            {publisherOptions.map(([pub, num]) => (
              <option key={pub} value={pub === 'すべて' ? 'all' : pub}>{`${pub} (${num})`}</option>
            ))}
          </select>
        </div>

        <div className="flex flex-row items-center">
          <p className="mr-2 text-lg font-bold">並び替え：</p>
          <select
            name="sortType"
            value={sortType}
            onChange={(e) => setSortType(e.target.value)}
            className="border border-gray-600 p-2 rounded bg-gray-800 text-gray-200 max-w-28"
          >
            <option value="discount">割引率</option>
            <option value="update">新着</option>
            <option value="price">価格</option>
            <option value="point">ポイント</option>
            <option value="release">発売日</option>
          </select>
        </div>

        <div className="flex flex-row items-center">
          <p className="mr-2 text-lg font-bold">タイトル：</p>
          <input
            name="searchQuery"
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="タイトルを検索..."
            className="border border-gray-600 p-2 rounded w-40 bg-gray-800 text-gray-200 placeholder-gray-500"
          />
        </div>
      </div>

      <SourceContext.Provider value={bookSource}>
        <Waterfall data={sortedBooks.slice(0, visibleCount)} resetKey={filterGroupId} />
      </SourceContext.Provider>

      <div ref={loaderRef} className="h-1 w-full" />

      <button
        type="button"
        onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
        className="fixed bottom-6 right-6 bg-pink-600 hover:bg-pink-700 text-white p-3 rounded-full shadow-lg transition-all"
      >
        トップへ戻る
      </button>
    </div>
  );
}

export default SalePage;
