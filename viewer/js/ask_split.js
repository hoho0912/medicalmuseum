// 클로드의 답을 「구축된 자료」와 「클로드의 추론」으로 나눈다.
// 클로드가 스스로 붙인 구분만 믿지 않는다. 자료 부분에 적혔어도 API가 붙인 인용이 없으면 추론으로 옮긴다.
// 뷰어(ask.js)와 중계 서버(relay/ask/server.mjs)가 이 파일 하나를 함께 쓴다.

export const NOT_FOUND = '구축된 자료에서 찾지 못했습니다';
const HEAD_FACT = /^#{1,4}\s*구축된\s*자료\s*$/;
const HEAD_INFER = /^#{1,4}\s*클로드의\s*추론\s*$/;
const NOTHING = /^(추론한\s*(것|내용)이\s*없(습니다|다)|없(음|습니다|다))\.?$/;
// 문장 끝에 붙는 표시: [[content:번호]] 또는 [[그림 content:번호 1]]
const MARK = /\[\[\s*(그림\s+)?([a-z]+:[^\]\s]+)(?:\s+(\d+))?\s*\]\]/g;
const letters = (s) => (s.match(/[\p{L}\p{N}]/gu) || []).length;

// 답의 글자마다 어느 인용에 들었는지를 적어 줄과 문장으로 자른다
function sentencesOf(content) {
  const lines = [[]];
  for (const b of content || []) {
    if (b.type !== 'text') continue;
    const cites = (b.citations || []).filter((c) => c.type === 'search_result_location')
      .map((c) => ({ source: c.source, start: c.start_block_index, end: c.end_block_index }));
    String(b.text).split('\n').forEach((part, i) => {
      if (i) lines.push([]);
      if (part) lines[lines.length - 1].push({ text: part, cites });
    });
  }
  const out = [];
  for (const runs of lines) {
    const text = runs.map((r) => r.text).join('');
    if (!text.trim()) continue;
    // 줄 전체가 굵은 글씨인 것은 클로드가 붙인 소제목이라 문장으로 세지 않는다
    if (/^\s*#{1,4}\s/.test(text) || (/^\s*\*\*[^*]+\*\*\s*$/.test(text) && !runs.some((r) => r.cites.length))) { out.push({ text: text.trim(), cites: [], cited: 0, all: 0, head: true }); continue; }
    // 문장 끝(다. 요. 등) 뒤의 띄어쓰기에서 자른다. 뒤에 표시([[…]])만 남으면 앞 문장에 붙인다
    const cuts = [0];
    for (const m of text.matchAll(/[.!?。]['"」』”’)]*\s*(?:\[\[[^\]]*\]\]\s*)*(?=[^\s[]|\[(?!\[))/g)) {
      const end = m.index + m[0].length;
      const before = text.slice(0, m.index);
      if (!/\s$/.test(m[0]) && !/\]\]$/.test(m[0].trim())) continue;
      if (/(^|\s|-)\d+$/.test(before) || !/[가-힣]$/.test(before)) continue;
      cuts.push(end);
    }
    cuts.push(text.length);
    for (let i = 0; i + 1 < cuts.length; i++) {
      const [from, to] = [cuts[i], cuts[i + 1]];
      let at = 0; let cited = 0; let all = 0;
      const cites = [];
      for (const r of runs) {
        const a = Math.max(from, at); const z = Math.min(to, at + r.text.length);
        if (z > a) {
          const piece = r.text.slice(a - at, z - at).replace(MARK, '');
          const n = letters(piece);
          all += n;
          if (r.cites.length && n) {
            cited += n;
            for (const c of r.cites) if (!cites.some((x) => x.source === c.source && x.start === c.start && x.end === c.end)) cites.push(c);
          }
        }
        at += r.text.length;
      }
      const piece = text.slice(from, to).trim();
      if (letters(piece)) out.push({ text: piece, cites, cited, all });
    }
  }
  return out;
}

function clean(raw) {
  const refs = []; const images = [];
  for (const m of raw.matchAll(MARK)) {
    if (m[1]) images.push({ ref: m[2], n: Number(m[3]) || 1 });
    else refs.push(m[2]);
  }
  const text = raw.replace(MARK, '').replace(/\*\*/g, '').replace(/^\s*(?:[-*•]|\d+\.)\s+/, '').replace(/\s+([.,])/g, '$1').trim();
  return { text, refs: [...new Set(refs)], images };
}

export function splitAnswer(content) {
  const facts = []; const inferences = [];
  let part = null; let notFound = false; let moved = 0; let sawFact = false; let sawInfer = false;
  for (const s of sentencesOf(content)) {
    if (s.head) {
      if (HEAD_FACT.test(s.text)) { part = 'fact'; sawFact = true; } else if (HEAD_INFER.test(s.text)) { part = 'infer'; sawInfer = true; }
      continue;
    }
    const c = clean(s.text);
    if (!letters(c.text)) continue;
    if (c.text.replace(/\.$/, '') === NOT_FOUND) { notFound = true; continue; }
    if (part === 'infer' && NOTHING.test(c.text)) continue;
    const row = { text: c.text, cites: s.cites, refs: c.refs, images: c.images };
    // 문장의 글자 열 가운데 아홉이 인용에 들어야 자료로 본다. 그림을 가리킨 문장은 언제나 추론이다
    if (part === 'fact' && s.cites.length && s.cited >= s.all * 0.9 && !c.images.length) facts.push(row);
    else { inferences.push(row); if (part === 'fact') moved++; }
  }
  // 두 부분으로 나뉘지 않은 답은 전체를 추론으로 본다
  const divided = sawFact && sawInfer;
  if (!divided) { inferences.unshift(...facts.splice(0)); }
  return { facts, inferences, notFound: notFound && !facts.length, moved, divided };
}
