// 「문장으로 묻기」 시험. 답을 자료와 추론으로 나누는 규칙과, 도구가 뷰어 자료에서 글을 바르게 꺼내는지를 브라우저와 클로드 없이 본다.
//   node scripts/test_ask.mjs
import assert from 'node:assert/strict';
import fs from 'node:fs';
const J = (f) => JSON.parse(fs.readFileSync(`viewer/data/${f}`, 'utf8'));
const els = new Map();
const heard = new Map();
const mk = (id) => new Proxy({ id, value: 'all', innerHTML: '', textContent: '', dataset: {}, style: {}, options: [], children: [], checked: false }, {
  get(t, k) {
    if (k === 'classList') return { add() {}, remove() {}, toggle() {}, contains: () => false };
    if (k === 'addEventListener') return (type, f) => heard.set(`${id}|${type}`, f);
    if (k in t) return t[k];
    if (k === 'querySelectorAll') return () => [];
    if (k === 'querySelector' || k === 'closest') return () => null;
    if (typeof k === 'symbol') return undefined;
    return () => undefined;
  }, set(t, k, v) { t[k] = v; return true; } });
const el = (id) => { if (!els.has(id)) els.set(id, mk(id)); return els.get(id); };
const listeners = [];
globalThis.document = { getElementById: el, querySelector: () => mk('q'), querySelectorAll: () => [], addEventListener: (t, f) => listeners.push([t, f]), createElement: () => mk('n'), body: mk('body'), head: mk('head'), title: '' };
globalThis.location = { hash: '', href: 'http://x/', pathname: '/', search: '' };
globalThis.history = { replaceState() {}, pushState() {}, state: null };
globalThis.window = { addEventListener() {}, innerWidth: 1400, innerHeight: 900, matchMedia: () => ({ matches: false, addEventListener() {} }) };
globalThis.requestAnimationFrame = (f) => f();
import os from 'node:os'; import path from 'node:path';
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'exp-')); fs.writeFileSync(path.join(tmp, 'package.json'), '{"type":"module"}');
for (const f of fs.readdirSync('viewer/js')) if (f.endsWith('.js')) fs.copyFileSync(`viewer/js/${f}`, path.join(tmp, f));
const { createExplorer } = await import(path.join(tmp, 'explore.js'));
const B = J('buildings.json'); const bm = new Map(B.map((b) => [b.id, b])); const contents = J('contents.json');
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const state = { era: 1, searchScope: 'all', searchQuery: '', leftIndexTab: 'contents', catFilter: 'all' };
const presets = J('photo_presets.json'); const pList = Array.isArray(presets) ? presets : presets.items || Object.values(presets).find(Array.isArray); const pById = new Map(pList.map((p) => [p.id, p])); const nop = () => {};
const ex = createExplorer(new Proxy({ state, escapeHtml: esc, people: J('people_relations.json'), contents, inscriptions: J('inscriptions.json'), reports: J('reports.json'), searchNames: J('search_names.json'), originals: J('download_links.json').contents, buildings: B, excavationZones: J('excavation_zones.json').zones, presets: () => (Array.isArray(presets) ? presets : presets.items || Object.values(presets).find(Array.isArray)),
  ready: () => false, buildingById: (id) => bm.get(id) || null, isBuildingListed: () => true, isBuildingActive: () => true, categoryName: () => '건물', setTab: (t) => { state.leftIndexTab = t; }, presetEra: () => 1, presetPrefix: () => '', presetYearFull: () => '', eraOfYear: () => 1 }, { get: (t, k) => (k in t ? t[k] : nop) }));

const { splitAnswer } = await import(path.join(tmp, 'ask_split.js'));
const { createAskTools } = await import(path.join(tmp, 'ask_tools.js'));

// 1 나누는 규칙
const cite = (source, start = 0, end = 1) => ({ type: 'search_result_location', source, start_block_index: start, end_block_index: end, cited_text: 'x' });
const T = (text, ...c) => ({ type: 'text', text, ...(c.length ? { citations: c } : {}) });
let a = splitAnswer([T('## 구축된 자료\n- '), T('본관은 1908년에 지었다.', cite('content:a/excerpt')), T('\n- 인용이 없는 문장이다.\n- '), T('사진에 탑이 보인다.', cite('content:a/look')), T(' [[그림 content:a 1]]\n\n## 클로드의 추론\n- '), T('두 기록은 같은 해를 가리킨다.', cite('content:b/summary')), T(' [[content:a]] [[content:b]]')]);
assert.deepEqual(a.facts.map((x) => x.text), ['본관은 1908년에 지었다.']);
assert.deepEqual(a.inferences.map((x) => x.text), ['인용이 없는 문장이다.', '사진에 탑이 보인다.', '두 기록은 같은 해를 가리킨다.']);
assert.deepEqual(a.inferences[1].images, [{ ref: 'content:a', n: 1 }]);
assert.deepEqual(a.inferences[2].refs, ['content:a', 'content:b']);
assert.equal(a.moved, 2);
a = splitAnswer([T('본관은 1908년에 지었다.', cite('content:a/excerpt'))]);
assert.equal(a.facts.length, 0); assert.equal(a.inferences.length, 1); assert.equal(a.divided, false);
a = splitAnswer([T('## 구축된 자료\n구축된 자료에서 찾지 못했습니다.\n\n## 클로드의 추론\n추론한 것이 없습니다.')]);
assert.ok(a.notFound && !a.facts.length && !a.inferences.length);
a = splitAnswer([T('## 구축된 자료\n- '), T('앞 문장은 자료에 있다.', cite('content:a/excerpt')), T(' 뒤 문장은 인용이 없다.\n## 클로드의 추론\n추론한 것이 없습니다.')]);
assert.deepEqual([a.facts.length, a.inferences.length], [1, 1]);

a = splitAnswer([T('## 구축된 자료\n- '), T('자료의 문장이다.', cite('content:a/excerpt')), T('\n## 클로드의 추론\n**소제목**\n- 추론이다. [[content:a]]')]);
assert.deepEqual(a.inferences.map((x) => x.text), ['추론이다.']);

// 2 도구
const tools = createAskTools(ex.askData);
const all = [...contents.items.map((c) => `content:${c.id}`), ...J('reports.json').items.map((r) => `report:${r.id}`), ...J('inscriptions.json').items.map((x) => `inscription:${x.id}`), ...pList.map((p) => `photo:${p.id}`), ...J('people_relations.json').people.map((p) => `person:${p.id}`), ...J('excavation_zones.json').zones.map((z) => `zone:${z.id}`), ...B.filter((b) => b.category !== 'context').map((b) => `building:${b.id}`)];
let parts = 0; const raw = new Map();
const flat = (s) => String(s).replace(/\s+/g, '');
for (const ref of all) {
  const h = tools.find(ref); assert.ok(h, `${ref} 없음`);
  for (const p of tools.partsOf(h)) {
    parts++;
    const q = tools.quote({ source: `${h.ref}/${p.key}`, start: 0, end: p.texts.length });
    assert.deepEqual(q.texts, p.texts, ref);
  }
  if (h.kind === 'content') for (const [k, v] of [['excerpt', h.item.excerpt], ['summary', h.item.summary]]) assert.equal(flat(tools.quote({ source: `${h.ref}/${k}`, start: 0, end: 999 }).texts.join('')), flat(v), `${ref} ${k}의 글자가 자료와 다르다`);
}
assert.equal(tools.quote({ source: 'content:없는것/excerpt', start: 0, end: 1 }), null);
const f = tools.search({ words: ['전염병', '콜레라', '虎列刺', 'cholera'] }); assert.ok(f.count > 0 && /content:/.test(f.text));
assert.throws(() => tools.search({ words: [] }));
assert.ok(tools.related({ name: '지석영' }).text.includes('이어진 일'));
assert.ok(tools.related({ name: '대한의원 본관' }).count > 0);
const o = tools.open({ refs: ['report:report_na_seokju', 'content:없는것'] });
assert.ok(o.blocks.some((b) => b.source === 'report:report_na_seokju/body' && b.texts.every((x) => !/[<>]/.test(x))) && o.blocks.some((b) => /없는 자료 번호/.test(b.text || '')));
console.log(`자료 ${all.length}건, 글 ${parts}개를 꺼내 자료와 견줌: 모두 같음. 「콜레라」 찾기 ${f.count}건`);
if (process.argv[2] === 'show') { console.log(f.text.slice(0, 1500)); console.log(tools.related({ name: '지석영' }).text.slice(0, 1800)); console.log(JSON.stringify(o.blocks, null, 1).slice(0, 2500)); }
