/** A span of one paragraph (a claim or a selection) used by the Sources tab. */
export interface Passage { paragraphIndex: number; start: number; end: number }
export const passageKey = (p: Passage) => `${p.paragraphIndex}:${p.start}:${p.end}`
