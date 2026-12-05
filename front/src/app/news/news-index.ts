/** Public news index entry (mirrors front/public/news/index.json). */
export interface NewsPostMeta {
  slug: string;
  date: string;
  title: string;
  summary: string;
  seoDescription: string;
}

export const NEWS_INDEX_URL = '/news/index.json';

export function newsBodyUrl(slug: string): string {
  return `/news/${encodeURIComponent(slug)}.md`;
}
