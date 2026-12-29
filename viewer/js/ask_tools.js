// 「문장으로 묻기」에서 클로드가 부르는 도구. 뷰어가 이미 읽어 둔 자료에서 찾고 꺼내기만 한다(따로 만든 색인이 없다).
// 자료의 글은 종류마다 따로 넘긴다. 인용이 「content:번호/excerpt」 같은 이름으로 돌아오므로, 어느 글을 가리키는지 알 수 있다.
import { foldText, queryGroups, scoreEntry } from './explore.js';

export const KIND_KO = {
  report: '주제 연구 보고서', content: '이야기·기록', person: '인물 소개', inscription: '표기·인장', building: '건물', photo: '옛 사진', zone: '발굴조사',
};
const KIND_OF = Object.fromEntries(Object.entries(KIND_KO).map(([k, v]) => [v, k]));
const ROWS = 30;
const OPEN_MAX = 10;

const s = (x) => String(x ?? '').trim();
// 문장마다 자른다. 글자는 바꾸지 않는다
export const cutSentences = (t) => s(t).split(/(?<=[가-힣a-zA-Z)」』][.!?])\s+|(?<=。)|\n+/).map((x) => x.trim()).filter(Boolean);

const ENTITY = { amp: '&', lt: '<', gt: '>', quot: '"', nbsp: ' ', '#39': "'" };
function htmlBlocks(html) {
  return s(html)
    .replace(/<button[^>]*class="rpt-cite"[^>]*>.*?<\/button>/gs, '')
    .split(/<\/(?:p|h[1-6]|li|tr|figcaption|blockquote|div)>/)
    .map((x) => x.replace(/<\/t[dh]>/g, ' · ').replace(/<[^>]+>/g, '').replace(/&(amp|lt|gt|quot|nbsp|#39);/g, (_, k) => ENTITY[k]).replace(/\s+/g, ' ').replace(/ ([,.])/g, '$1').replace(/(\s·\s?)+$/, '').trim())
    .filter(Boolean);
}
const info = (pairs) => pairs.filter(([, v]) => s(v)).map(([k, v]) => `${k}: ${s(v)}`);

export function createAskTools(ix) {
  const get = {
    report: (id) => ix.reportById.get(id), content: (id) => ix.contentById.get(id), person: (id) => ix.personById.get(id),
    inscription: (id) => ix.inscriptionById.get(id), building: (id) => ix.buildingById(id), photo: (id) => ix.presets().find((p) => p.id === id),
    zone: (id) => ix.zones.find((z) => z.id === id),
  };
  const titleOf = {
    report: (r) => r.title, content: (c) => c.title, person: (p) => `${p.name} — ${p.role}`, inscription: (x) => x.title,
    building: (b) => b.name, photo: (p) => p.title, zone: (z) => `${z.yearLabel} ${z.title}`,
  };
  const dateOf = {
    report: (r) => r.period, content: (c) => c.date, person: (p) => p.life, inscription: (x) => x.date, building: (b) => b.builtText, photo: (p) => p.year, zone: (z) => z.period,
  };
  const imagesOf = {
    report: (r) => (r.plates || []).map((p) => p.url), content: (c) => c.images || [], person: (p) => (p.photo?.src ? [p.photo.src] : []),
    inscription: (x) => [x.detailImage, x.fullImage].filter(Boolean), building: () => [], photo: (p) => (p.photoUrl ? [p.photoUrl] : []), zone: () => [],
  };
  const split = (ref) => { const i = s(ref).indexOf(':'); return [s(ref).slice(0, i), s(ref).slice(i + 1)]; };
  // 옛 사진 항목에 합친 이야기·기록은 그 사진으로 연다
  const norm = (kind, id) => { const c = kind === 'content' ? ix.contentById.get(id) : null; return c?.presetId ? ['photo', c.presetId] : [kind, id]; };

  function find(ref) {
    const [kind, id] = norm(...split(ref));
    const item = get[kind]?.(id);
    return item ? { kind, id, ref: `${kind}:${id}`, item, title: titleOf[kind](item), date: s(dateOf[kind](item)), images: imagesOf[kind](item) } : null;
  }

  const WRITTEN = '자료를 모을 때 적은 글';
  function contentParts(c) {
    const checked = `원문 확인: ${c.check}`;
    const fiction = c.reality === 'fiction' ? '지어낸 이야기' : '';
    return [
      ['info', '자료 정보', fiction, info([['제목', c.title], ['원제', c.original], ['시기', c.date], ['곳', c.place], ['출처', c.source], ['제공', c.institution], ['관리번호', c.ref], ['원문 확인', c.check]])],
      ['excerpt', '발췌', [fiction, checked].filter(Boolean).join(' · '), cutSentences(c.excerpt)],
      ['excerptKo', '해석(자체번역)', fiction, cutSentences(c.excerptKo)],
      ['summary', '요약', [fiction, '자료를 모을 때 정리한 글', checked].filter(Boolean).join(' · '), cutSentences(c.summary)],
      ['look', '사진 설명', WRITTEN, cutSentences(c.look)],
    ];
  }
  const PARTS = {
    content: contentParts,
    report: (r) => [
      ['info', '자료 정보', '', info([['제목', r.title], ['다룬 시기', r.period], ['쓴 날', r.date]])],
      ['summary', '보고서 요약', '자료를 종합해 쓴 글', cutSentences(r.summary)],
      ['body', '보고서', '자료를 종합해 쓴 글', htmlBlocks(r.bodyHtml)],
      ['unknown', '보고서의 「아직 모르는 것」', '확인하지 못함', (r.unverified || []).map((u) => [u.title, u.note].filter(Boolean).join(' '))],
    ],
    person: (p) => [
      ['info', '자료 정보', '', info([['이름', p.name], ['한자', p.hanja], ['생몰', p.life], ['직함', p.role]])],
      ['intro', '인물 소개', '자료를 종합해 쓴 글', cutSentences(p.intro?.[0])],
      ['facts', '인물 소개', '자료를 종합해 쓴 글', (p.facts || []).map((f) => s(Array.isArray(f) ? f[0] : f))],
    ],
    inscription: (x) => [
      ['info', '자료 정보', '', info([['제목', x.title], ['시기', x.date], ['곳', x.place], ['적힌 위치', x.location], ['출처', x.source], ['제공', x.institution], ['관리번호', x.catalogId]])],
      ['inscription', '적힌 글자', '', cutSentences(x.inscription)],
      ['excerpt', '발췌', '', cutSentences(x.excerpt)],
      ['story', '설명', WRITTEN, cutSentences(x.story)],
      ['readingNote', '글자가 적힌 모습', WRITTEN, cutSentences(x.readingNote)],
    ],
    building: (b) => [
      ['info', '자료 정보', '', info([['이름', b.name], ['시대마다의 이름', Object.values(b.eraNames || {}).join(' / ')], ['지은 해', b.builtText || b.built], ['없어진 해', b.demolished], ['높이', b.height ? `${b.height}m` : ''], ['자료 등급', b.dataGrade], ['출처', b.source]])],
      ['note', '건물 설명', WRITTEN, cutSentences(b.note)],
    ],
    photo: (p) => {
      const m = ix.mergedByPreset.get(p.id);
      return [
        ['info', '자료 정보', '', info([['제목', p.title], ['연도', p.year], ['수록 연도', p.yearPublished], ['촬영 시기', [p.shotFrom, p.shotTo].filter(Boolean).join('～')], ['찍은 곳', p.spotName], ['방향', p.direction], ['출처', p.source]])],
        ['shot', '촬영 시기의 근거', WRITTEN, cutSentences(p.shotBasis)],
        ...(m ? contentParts(m).map(([k, ...x]) => [`c-${k}`, ...x]) : []),
      ];
    },
    zone: (z) => [
      ['info', '자료 정보', '', info([['제목', z.title], ['기간', z.period], ['기관', z.org], ['보고서', z.report], ['곳', z.loc], ['넓이', z.area]])],
      ['findings', '발굴조사 설명', WRITTEN, cutSentences(z.findings)],
      ['status', '보고서 공개 상태', WRITTEN, cutSentences(z.status)],
    ],
  };
  const partsOf = (hit) => PARTS[hit.kind](hit.item).filter(([, , , t]) => t.length).map(([key, label, note, texts]) => ({ key, label, note, texts }));

  // 인용이 가리키는 자료의 글자를 자료에서 다시 꺼낸다(클로드가 돌려준 글자를 쓰지 않는다)
  function quote(cite) {
    const cut = s(cite.source).lastIndexOf('/');
    const hit = find(s(cite.source).slice(0, cut));
    const part = hit && partsOf(hit).find((p) => p.key === cite.source.slice(cut + 1));
    const texts = part ? part.texts.slice(cite.start, cite.end) : [];
    return texts.length ? { ref: hit.ref, kind: hit.kind, id: hit.id, title: hit.title, about: info([['원제', hit.item.original], ['시기', hit.date], ['출처', hit.item.source]]).filter((x) => !texts.includes(x)), label: part.label, note: part.note, texts } : null;
  }

  const line = (h) => `${h.ref} | ${KIND_KO[h.kind]} | ${h.title} | ${h.date || '시기 없음'}${h.images.length ? ` | 그림 ${h.images.length}장` : ''}`;
  const inEra = { building: (b, e) => b.eras?.includes(e), photo: (p, e) => ix.presetEra(p) === e, person: () => true, zone: () => true };

  function search({ words = [], eras = [], kinds = [] }) {
    const want = kinds.map((k) => KIND_OF[k]).filter(Boolean);
    const queries = [...new Set(words.map(s).filter(Boolean))].slice(0, 12);
    if (!queries.length) throw new Error('찾을 낱말이 없습니다.');
    const hits = new Map();
    for (const q of queries) {
      const groups = queryGroups(q, ix.nameLookup);
      if (!groups.length) continue;
      for (const [kind, index] of Object.entries(ix.indexes())) {
        if (want.length && !want.includes(kind)) continue;
        for (const e of index) {
          if (kind === 'building' && e.item.category === 'context') continue;
          if (eras.length && !eras.some((n) => (inEra[kind] ? inEra[kind](e.item, n) : e.item.eras?.includes(n)))) continue;
          const score = scoreEntry(e, groups);
          if (!score) continue;
          const ref = `${kind}:${e.item.id}`;
          const h = hits.get(ref) || { score: 0, words: [] };
          h.score = Math.max(h.score, score / groups.length);
          h.words.push(q);
          hits.set(ref, h);
        }
      }
    }
    const rows = [...hits].sort((a, b) => b[1].words.length - a[1].words.length || b[1].score - a[1].score);
    const text = rows.slice(0, ROWS).map(([ref, h]) => `${line(find(ref))} | 걸린 낱말: ${h.words.join(', ')}`).join('\n');
    return {
      count: rows.length,
      text: rows.length ? `${rows.length}건을 찾았습니다.${rows.length > ROWS ? ` 앞의 ${ROWS}건만 적습니다.` : ''} 제목만 보고 답하지 말고 「열기」로 읽으십시오.\n${text}` : '찾은 자료가 없습니다.',
    };
  }

  function open({ refs = [] }) {
    const list = [...new Set(refs.map(s))].slice(0, OPEN_MAX);
    const hits = list.map(find);
    const blocks = [];
    const missing = list.filter((_, i) => !hits[i]);
    for (const h of new Map(hits.filter(Boolean).map((x) => [x.ref, x])).values()) {
      for (const p of partsOf(h)) {
        blocks.push({ kind: 'source', source: `${h.ref}/${p.key}`, title: `${h.title} — ${p.label}${p.note ? ` (${p.note})` : ''}`, texts: p.texts });
      }
      if (h.kind === 'report' && h.item.itemIds?.length) blocks.push({ kind: 'text', text: `${h.ref}의 근거 자료: ${h.item.itemIds.map((x) => `content:${x}`).join(', ')}` });
      if (h.images.length) blocks.push({ kind: 'text', text: `${h.ref}에 딸린 그림 ${h.images.length}장` });
    }
    if (missing.length) blocks.push({ kind: 'text', text: `없는 자료 번호: ${missing.join(', ')}` });
    return { opened: hits.filter(Boolean), blocks };
  }

  function related({ name }) {
    const key = foldText(name);
    if (!key) throw new Error('이름이 없습니다.');
    let entries = ix.nameLookup.get(key) || [];
    if (!entries.length) entries = [...new Set([...ix.nameLookup].filter(([k]) => k.includes(key)).flatMap(([, e]) => e))];
    entries = entries.filter((e) => e.kind !== '분야').slice(0, 3);
    const out = [];
    const rows = (refs, max = 40) => {
      const hits = [...new Map(refs.map(find).filter(Boolean).map((h) => [h.ref, h])).values()];
      return hits.slice(0, max).map(line).concat(hits.length > max ? [`(${hits.length}건 가운데 ${max}건만 적음)`] : []);
    };
    for (const e of entries) {
      out.push(`■ ${e.kind} 「${e.name}」${e.desc ? ` — ${e.desc}` : ''} · 다른 이름: ${e.names.filter((n) => n !== e.name).slice(0, 10).join(', ') || '없음'}`);
      const evs = ix.eventsOf(e.id);
      if (evs.length) out.push('이어진 일:', ...evs.slice(0, 40).map((v) => `${v.date} · ${v.what} (content:${v.cid})`));
      const refs = [...e.links.filter((l) => /^(report|people):/.test(l)).map((l) => l.replace(/^people:/, 'person:')), ...ix.itemsOf(e.id)];
      out.push('이어진 자료:', ...rows(refs));
    }
    const bs = ix.indexes().building.filter((x) => x.item.category !== 'context' && x.head.includes(key)).slice(0, 3);
    for (const { item: b } of bs) out.push(`■ 건물 「${b.name}」 (building:${b.id})`, '이어진 자료:', ...rows(ix.itemsOfBuilding(b.id)));
    return { count: entries.length + bs.length, text: out.length ? out.join('\n') : `「${name}」은 이름 사전에 없습니다. 「찾기」로 찾으십시오.` };
  }

  return { find, partsOf, quote, search, open, related };
}
