// 자료 연결 시험. 모든 종류(이야기·기록, 표기·인장, 옛 사진, 건물, 발굴 구역, 보고서, 인물)의 화면을 브라우저 없이 그려,
// data/search_names.json 에 적힌 연결이 하나도 빠지지 않고 양쪽 화면에 나오는지 본다. 하나라도 빠지면 실패한다.
//   node scripts/test_links.mjs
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
  ready: () => false, buildingById: (id) => bm.get(id) || null, isBuildingListed: () => true, isBuildingActive: () => true, categoryName: () => '건물', setTab: (t) => { state.leftIndexTab = t; }, presetEra: () => 1, presetPrefix: () => '', presetYearFull: () => '', setEra: (e) => { state.era = e; }, setSubYear: (y) => { state.subYear = y; }, eraOfYear: (y) => [[0, 1907], [1, 1910], [2, 1925], [3, 1945], [4, 1967], [5, 1977], [6, 2001], [7, 9999]].find((b) => y <= b[1])[0] }, { get: (t, k) => (k in t ? t[k] : nop) }));

// 모든 종류의 화면을 그려 자료에 적힌 연결이 하나도 빠지지 않고 화면에 나오는지 본다
const dict = J('search_names.json'); const N = new Map(dict.names.map((e) => [e.id, e])); const cById = new Map(contents.items.map((c) => [c.id, c]));
const cardOf = (e) => (e.links.find((l) => l.startsWith('people:')) || '').slice(7);
const PP = J('people_relations.json').people; const Z = J('excavation_zones.json').zones; const I = J('inscriptions.json').items; const R = J('reports.json').items;
ex.wire();
const screen = (key) => {
  const [k, id] = [key.slice(0, key.indexOf(':')), key.slice(key.indexOf(':') + 1)];
  el('inspector-body').innerHTML = '';
  if (k === 'content') { const c = cById.get(id); if (c.presetId) return ex.presetContentHtml(pById.get(c.presetId)); ex.openContent(id); return el('inspector-body').innerHTML; }
  if (k === 'inscription') { ex.openInscription(id); return el('inspector-body').innerHTML; }
  if (k === 'photo') return ex.presetContentHtml(pById.get(id));
  if (k === 'building') return ex.relatedHtml(id);
  if (k === 'zone') return ex.zoneRelatedHtml(id);
  if (k === 'person') { ex.openPerson(id); return el('inspector-body').innerHTML; }
  ex.openReport(id); const h = el('rpt-meta').innerHTML + el('rpt-pane-body').innerHTML; ex.closeReport(); return h;
};
const html = new Map(); const err = []; const kinds = {};
const keys = [...contents.items.map((c) => `content:${c.id}`), ...Object.keys(dict.items)];
for (const k of keys) { try { html.set(k, screen(k)); kinds[k.split(':')[0]] = (kinds[k.split(':')[0]] || 0) + 1; } catch (e) { err.push(`${k} ${e.stack.split('\n').slice(0, 2).join(' ')}`); } }
console.log('그린 화면', JSON.stringify(kinds), '오류', err.length, err.slice(0, 3));
// 1 자료 → 이름
const links = [...Object.entries(dict.contents).flatMap(([c, v]) => ['r', 't', 'm'].flatMap((q) => (v[q] || []).map((i) => [`content:${c}`, i]))), ...Object.entries(dict.items).flatMap(([k, v]) => v.map((i) => [k, i]))];
const miss = links.filter(([k, i]) => { const e = N.get(i); const card = cardOf(e); const h = html.get(k) || ''; if (k === `person:${card}`) return false; if (card && contents.items.some((c) => `content:${c.id}` === k && PP.some((p) => p.card === c.id && p.id === card))) return false; return !(card ? h.includes(`data-kind="person" data-id="${card}"`) : h.includes(`data-entry="${i}"`)); });

const thing = (k) => { const c = k.startsWith('content:') ? cById.get(k.slice(8)) : null; const p = c && PP.find((x) => x.card === c.id); return c?.presetId ? `photo:${c.presetId}` : p ? `person:${p.id}` : k; };
const things = new Map(); for (const [k, i] of links) { if (!things.has(i)) things.set(i, new Set()); things.get(i).add(thing(k)); }
const single = miss.filter(([, i]) => things.get(i).size < 2); const real = miss.filter(([, i]) => things.get(i).size >= 2);
console.log('자료와 이름의 연결', links.length, '자료 1건에만 나와 이을 다른 자료가 없는 이름의 연결', single.length, '이름', new Set(single.map((x) => x[1])).size, '화면에 단추가 없는 것', real.length, real.slice(0, 12).map(([k, i]) => `${k}~${N.get(i).name}`).join(' / '));
// 2 이름 → 자료: 단추를 눌러 나온 목록이 그 이름에 이어진 자료 전부인지
const click = heard.get('inspector-body|click'); let ok = 0; const bad = [];
const want = new Map(); for (const [k, i] of links) { if (!want.has(i)) want.set(i, new Set()); const c = k.startsWith('content:') ? cById.get(k.slice(8)) : null; want.get(i).add(c?.presetId ? `photo:${c.presetId}` : c && PP.some((p) => p.card === c.id) ? `person:${PP.find((p) => p.card === c.id).id}` : k); }
for (const e of dict.names) {
  if (cardOf(e) || !want.has(e.id)) continue;
  click({ target: { closest: (q) => (q === '[data-entry]' ? { dataset: { entry: e.id } } : null) } });
  // 이름 단추는 왼쪽 목록이 아니라 자료 칸에 이어진 자료를 보인다. 그 칸의 줄을 센다
  const got = new Set([...el('inspector-body').innerHTML.matchAll(/data-kind="(\w+)" data-id="([^"]+)"/g)].map(([, k, id]) => { const p = k === 'content' && PP.find((x) => x.card === id); return p ? `person:${p.id}` : `${k}:${id}`; }));
  const w = want.get(e.id); const shown = [...html.values()].map((h) => h.match(new RegExp(`data-entry="${e.id}"[^>]*>[^<]*<strong>(\\d+)`))?.[1]).find(Boolean);
  if (got.size === w.size && [...w].every((k) => got.has(k)) && (!shown || Number(shown) === w.size)) ok++; else bad.push(`${e.name} 목록 ${got.size} 연결 ${w.size} 단추 ${shown}`);
}
console.log('이름을 눌러 나온 목록이 연결과 같은 이름', ok, '다른 이름', bad.length, bad.slice(0, 12).join(' / '));
// 3 인물 화면: 그 사람이 나오는 자료가 모두 있는지
const pbad = []; for (const p of PP) { const h = html.get(`person:${p.id}`) || ''; for (const e of dict.names.filter((x) => cardOf(x) === p.id)) for (const [k, i] of links) if (i === e.id && k.startsWith('content:') && p.card !== k.slice(8) && !h.includes(`data-id="${k.slice(8)}"`)) pbad.push(`${p.name}~${k}`); }
console.log('인물 화면에 빠진 이야기·기록', pbad.length, pbad.slice(0, 5).join(' / '));
// 4 짝·같은 날·같은 책·건물
const need = [];
for (const [a, b] of dict.pairs) need.push([a, b], [b, a]);
for (const [, ids] of [...dict.days, ...dict.books]) for (const a of ids) for (const b of ids) if (a !== b) need.push([`content:${a}`, `content:${b}`]);
for (const c of contents.items) for (const b of c.buildings) { if (c.presetId) continue; need.push([`building:${b}`, `content:${c.id}`]); if (!PP.some((p) => p.card === c.id)) need.push([`content:${c.id}`, `building:${b}`]); }
for (const x of I) { for (const b of x.buildings) need.push([`inscription:${x.id}`, `building:${b}`], [`building:${b}`, `inscription:${x.id}`]); for (const r of x.relatedIds || []) need.push([`inscription:${x.id}`, `inscription:${r}`], [`inscription:${r}`, `inscription:${x.id}`]); if (x.contentId) { need.push([`inscription:${x.id}`, `content:${x.contentId}`]); if (!cById.get(x.contentId).presetId) need.push([`content:${x.contentId}`, `inscription:${x.id}`]); } }
for (const [p, bs] of Object.entries(dict.photoBuildings)) for (const b of bs) need.push([`photo:${p}`, `building:${b}`], [`building:${b}`, `photo:${p}`]);
for (const r of R) for (const b of r.buildings) need.push([`building:${b}`, `report:${r.id}`], [`report:${r.id}`, `building:${b}`]);
for (const [z, bs] of Object.entries(dict.zoneBuildings)) for (const b of bs) need.push([`zone:${z}`, `building:${b}`], [`building:${b}`, `zone:${z}`]);
const has = ([a, b]) => { const [k, id] = [b.slice(0, b.indexOf(':')), b.slice(b.indexOf(':') + 1)]; return (html.get(a) || '').includes(`data-kind="${k}" data-id="${esc(id)}"`); };
const nb = need.filter((x) => html.has(x[0]) && !has(x)); const nohtml = need.filter((x) => !html.has(x[0]));
console.log('짝·같은 날·같은 책·건물·발굴 연결', need.length, '화면에 없는 것', nb.length, nb.slice(0, 10).map((x) => x.join('→')).join(' / '), '화면을 그리지 않은 것', nohtml.length, nohtml.slice(0, 3).join(' '));
// 글을 읽고 이을 사람·사건·자료가 없다고 가려 둔 화면. 까닭이 있는 것만 뺀다(2027-01-01 사용자가 질문 창에서 고르심)
const NO_LINK = { 'content:en_west_bowman_1915_korean_medicine': '한국 전통의학사 논문. 일 표에 논문 발표 1줄뿐이고 이을 이름이 없다(contents/item_events.json)', 'building:w415971814': '이 건물을 다룬 자료가 없다. 이름에 든 「대학로」는 잇지 않게 빈 칸으로 둠(contents/item_names.json)' };
const empty = [...html].filter(([k, h]) => !/data-entry|data-kind=/.test(h) && !NO_LINK[k]).map(([k]) => k); console.log('다른 자료로 갈 단추가 없는 화면', empty.length, empty.slice(0, 10).join(' '), '까닭이 있어 둔 것', Object.keys(NO_LINK).length);

// 5 자료의 시대에 서 있지 않은 건물에 이은 연결. 터나 앞 단계를 다룬 자료처럼 까닭이 있는 것만 뺀다
const OTHER_ERA = { 'content:news_chosun_192706_psychward:psych_ward_1913': '기사의 「동8호실」은 1913년에 지은 병실의 이름, 모형은 2기에만', 'inscription:DH-VIS-041:daehan_main': '대한의원을 짓기 직전의 터를 그린 지도', 'inscription:DH-VIS-037:west_boiler_main_1916': '도면이 그린 간호부숙사, 모형은 2기부터', 'inscription:DH-VIS-037:nurse_dorm_s_1916': '도면이 그린 간호부숙사, 모형은 2기부터', 'inscription:DH-VIS-037:west_ward_aux3_1916': '도면이 그린 붕대세탁장, 모형은 2기부터' };
const erasOf = new Map(B.map((b) => [b.id, b.eras]));
const off = [...contents.items.map((c) => [`content:${c.id}`, c]), ...I.map((x) => [`inscription:${x.id}`, x]), ...R.map((r) => [`report:${r.id}`, r])].flatMap(([k, x]) => (x.eras.length ? x.buildings.filter((b) => !erasOf.get(b).some((e) => x.eras.includes(e)) && !OTHER_ERA[`${k}:${b}`]).map((b) => `${k}→${b}`) : []));
console.log('자료의 시대에 없는 건물에 이은 연결', off.length, off.slice(0, 12).join(' / '), '까닭이 있어 둔 것', Object.keys(OTHER_ERA).length);

// 6 시대별 목록의 줄을 시대마다 모두 눌러, 보던 시대가 다른 시대로 바뀌지 않는지. 바뀌면 왼쪽 목록이 통째로 달라진다
const moved = []; let rows = 0;
const pick = (era, key, f) => { state.era = era; const sub = era === 2 ? 1925 : 1945; state.subYear = sub; f(); rows++; if (state.era !== era || state.subYear !== sub) moved.push(`${key} ${era}기→${state.era}기`); };
for (let e = 0; e < 8; e++) {
  for (const c of contents.items) if (!c.presetId && (c.listEras || c.eras).includes(e)) pick(e, `content:${c.id}`, () => ex.openContent(c.id));
  for (const x of I) if (x.eras.includes(e)) pick(e, `inscription:${x.id}`, () => ex.openInscription(x.id));
}
console.log('시대별 목록에서 눌러 본 줄', rows, '시대가 바뀐 것', moved.length, moved.slice(0, 10).join(' / '));
// 7 눌러도 같은 화면이 다시 열리는 단추
const same = [...html].filter(([k, h]) => { const t = thing(k); return h.includes(`data-kind="${t.slice(0, t.indexOf(':'))}" data-id="${esc(t.slice(t.indexOf(':') + 1))}"`) || (k.startsWith('content:') && t !== k && h.includes(`data-kind="content" data-id="${esc(k.slice(8))}"`)); }).map(([k]) => k);
console.log('누르면 같은 화면이 다시 열리는 단추가 있는 화면', same.length, same.slice(0, 8).join(' '));

const failed = [['목록에서 누르면 시대가 바뀌는 줄', moved], ['같은 화면을 다시 여는 단추', same], ['그리기 오류', err], ['자료의 시대에 없는 건물', off], ['화면에 단추가 없는 이름', real], ['목록이 연결과 다른 이름', bad], ['인물 화면에 빠진 자료', pbad], ['화면에 없는 짝·건물·발굴 연결', nb], ['그리지 못한 화면', nohtml], ['다른 자료로 갈 단추가 없는 화면', empty]].filter(([, l]) => l.length);
if (failed.length) { console.error('실패: ' + failed.map(([n, l]) => `${n} ${l.length}`).join(', ')); process.exit(1); }
console.log('ALL LINK TESTS PASSED');
