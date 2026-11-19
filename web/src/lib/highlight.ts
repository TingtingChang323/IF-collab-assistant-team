export interface Segment {
  text: string;
  marked: boolean;
}

/**
 * Split `text` into plain and marked segments, marking the first occurrence of each evidence string.
 * Overlapping or touching evidence spans merge into one mark; evidence not found in the text is ignored.
 */
export function highlight(text: string, evidence: readonly string[]): Segment[] {
  const ranges: [number, number][] = [];
  for (const e of evidence) {
    const start = e ? text.indexOf(e) : -1;
    if (start >= 0) ranges.push([start, start + e.length]);
  }
  ranges.sort((a, b) => a[0] - b[0]);
  const merged: [number, number][] = [];
  for (const [start, end] of ranges) {
    const last = merged[merged.length - 1];
    if (last && start <= last[1]) last[1] = Math.max(last[1], end);
    else merged.push([start, end]);
  }
  const segments: Segment[] = [];
  let at = 0;
  for (const [start, end] of merged) {
    if (start > at) segments.push({ text: text.slice(at, start), marked: false });
    segments.push({ text: text.slice(start, end), marked: true });
    at = end;
  }
  if (at < text.length) segments.push({ text: text.slice(at), marked: false });
  return segments;
}
