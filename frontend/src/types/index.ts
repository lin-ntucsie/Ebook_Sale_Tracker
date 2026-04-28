export interface Book {
  asin: string;
  title: string;
  price: number;
  point: number;
  discount: number;
  update: string;
  genre: string;
  release: string;
  bw_uuid?: string;
  bw_price?: number;
  bw_discount?: number;
  kobo_uuid?: string;
  kobo_price?: number;
  kobo_discount?: number;
  ebj_id?: string;
  ebj_price?: number;
  ebj_discount?: number;
}

export interface Series {
  name: string;
  srasin?: string;
  publisher?: string;
  image: string;
  info: Book[];
}
