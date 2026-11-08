export const catalogSearchText = (value: string) => value.normalize('NFKD').replace(/\p{M}/gu, '').replace(/[-_]+/g, ' ').toLowerCase().trim();
export const catalogMatches = (text: string, query: string) => catalogSearchText(text).includes(catalogSearchText(query));
