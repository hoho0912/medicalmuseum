// 통합 검색·목록·상세·오른쪽 창(지도 설정/사진 비교/안내)을 다룬다.
// 화면 단계: 첫 화면(3D) → 목록 → 상세 → 상세 안의 접힌 칸(근거·수치).
// 3D 장면은 app.js 가 맡고, 여기서는 api 로 받은 함수만 부른다.

import { personHeadHtml, personRefs } from './person_card.js';

const CATEGORY_KO = {
  real_figure: '인물',
  historical_story: '역사 이야기·사건',
  newspaper_article: '신문기사',
  literature_essay: '문학·수필',
  media_visual_audio: '사진·그림·영상·음원',
};
const REGION_KO = { KR: '한국', JP: '일본', EN: '영어권' };
const PRECISION_KO = {
  building_exact: '건물이 확인된 자료',
  campus_zone: '구역까지만 확인된 자료(이어진 건물은 그 구역의 건물)',
  site_wide: '병원 터 전체에 걸친 자료',
};
const NDL_ACCESS_KO = {
  internet: '인터넷 공개 (로그인 없이 원문 열람 가능)',
  web_public: 'NDL 웹 공개 자료',
  ooc: '송신 서비스 한정 (등록 이용자·참여 도서관 로그인 시 원문 열람)',
  ndl_only: '국립국회도서관 관내 한정 (외부 원문 미공개)',
};
const NDL_LINK_LABEL = {
  ooc: 'NDL 서지 보기 (송신 한정 · 로그인 시 원문 열람)',
  ndl_only: 'NDL 서지 보기 (관내 한정 · 외부 원문 미공개)',
};
const ONLINE_ACCESS_KO = {
  public: '온라인 원문·도판 공개',
  metadata_only: '온라인 서지 공개 · 원문 미공개 (소장처 실물 보관)',
};
const ONLINE_ACCESS_SHORT = {
  public: '온라인 공개',
  metadata_only: '온라인 미공개(서지 기록)',
};
const ONLINE_ACCESS_LINK = {
  metadata_only: '아카이브 서지 보기 (온라인 원문 미공개)',
};
const INSC_SCOPE_KO = {
  direct_daehan: '대한의원 직접 표기',
  transition_comparison: '개칭·전환 비교',
};
const INSC_KIND_KO = {
  visual: '실물 도판',
  text: '원문 텍스트',
};
const INSC_MEDIA_KO = {
  architectural_drawing: '건축도면',
  seal_stamp: '관인·도장',
  signage_exterior: '현판·간판',
  photo_postcard: '사진·엽서',
  publication_print: '간행물·화보',
  historical_map: '고지도·지명',
  official_document: '공문서·관보',
};
const TABS = ['all', 'buildings', 'contents', 'inscriptions', 'photos', 'excavation'];
const PAGE_STEP = 200;

// 일본 자료의 약자를 정자로 바꿔, 「総督府」와 「總督府」 어느 쪽으로 찾아도 나오게 한다
const HAN_FOLD = {
  総: '總', 医: '醫', 国: '國', 学: '學', 図: '圖', 会: '會', 薬: '藥', 広: '廣', 区: '區', 旧: '舊',
  楽: '樂', 伝: '傳', 写: '寫', 真: '眞', 実: '實', 検: '檢', 鉄: '鐵', 竜: '龍', 沢: '澤', 経: '經', 済: '濟',
  啚: '圖', 舘: '館',
};
let hanRe = new RegExp(`[${Object.keys(HAN_FOLD).join('')}]`, 'g');
// 이름 사전(scripts/names.py)의 약자 표를 더한다. 사전과 뷰어가 같은 표로 견준다.
export function extendHan(pairs) {
  for (const p of String(pairs || '').split(' ')) { const [a, b] = [...p]; if (a && b) HAN_FOLD[a] = b; }
  hanRe = new RegExp(`[${Object.keys(HAN_FOLD).join('')}]`, 'g');
}

export function foldText(s) {
  let t = String(s || '').normalize('NFC');
  if (/[À-ɏḀ-ỿ]/.test(t)) t = t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').normalize('NFC');
  return t.toLowerCase()
    .replace(hanRe, (c) => HAN_FOLD[c])
    .replace(/[\s·・‧,.'’‘"“”()（）「」『』《》〈〉[\]\-‐–—]/g, '');
}

export function queryTokens(q) {
  return String(q || '').trim().split(/\s+/).map(foldText).filter(Boolean);
}

// 이름 사전에서 이름 → 대상. 여러 뜻이 있는 이름(vague)으로도 대상을 찾지만, 다른 이름으로 찾을 때 그 이름까지 넓히지는 않는다.
export function buildNameLookup(entries) {
  const map = new Map();
  for (const e of entries || []) {
    for (const n of [...e.names, ...e.vague]) {
      const k = foldText(n);
      if (!k) continue;
      if (!map.has(k)) map.set(k, []);
      if (!map.get(k).includes(e)) map.get(k).push(e);
    }
  }
  return map;
}

// 찾는 말을 묶음으로 나눈다. 띄어 쓴 이름(「사토 스스무」)은 사전에 있으면 한 묶음이다.
// 묶음 1개는 any 가운데 하나가 들어 있거나, ids 가 가리키는 대상에 이어진 자료면 맞는다.
export function queryGroups(q, lookup = new Map(), exact = false) {
  const words = String(q || '').trim().split(/\s+/).map((raw) => ({ raw, k: foldText(raw) })).filter((w) => w.k);
  const out = [];
  for (let i = 0; i < words.length;) {
    let n = 1;
    let entries = [];
    if (!exact) {
      for (n = words.length - i; n >= 1; n--) {
        entries = lookup.get(words.slice(i, i + n).map((w) => w.k).join('')) || [];
        if (entries.length) break;
      }
      n = Math.max(n, 1);
    }
    const part = words.slice(i, i + n);
    const key = part.map((w) => w.k).join('');
    out.push({
      text: part.map((w) => w.raw).join(' '), entries,
      any: [...new Set([key, ...entries.flatMap((e) => e.names.map(foldText))])].filter(Boolean),
      ids: new Set(entries.map((e) => e.id)),
    });
    i += n;
  }
  return out;
}

// 모든 묶음이 맞아야 찾은 것으로 본다. 제목에 있으면 앞에 놓는다.
export function scoreEntry(entry, groups) {
  let score = 0;
  for (const g of groups) {
    const { any, ids = null } = typeof g === 'string' ? { any: [g] } : g;
    if (any.some((t) => entry.head.includes(t))) score += 3;
    else if (ids && entry.refs?.some((r) => ids.has(r))) score += 2;
    else if (any.some((t) => entry.body.includes(t))) score += 1;
    else return 0;
  }
  return score;
}

const yearsIn = (date) => (String(date || '').match(/(?<!\d)(?:1[89]|20)\d\d(?!\d)/g) || []).map(Number);

// 이야기·기록 또는 표기·인장을 열 때 갈 시대: 지금 시대가 들어 있으면 그대로, 아니면 자료의 시기에 적힌 해가 드는 시대, 그것도 없으면 첫 시대
export function contentEraFor(item, currentEra, hasBuildingInEra, eraOfYear = () => null) {
  const all = item.eras || [];
  if (!all.length) return null;
  // 이어진 건물이 서 있는 시대가 있으면 그 가운데서 고른다
  const withBuilding = all.filter((e) => hasBuildingInEra(item, e));
  const eras = withBuilding.length ? withBuilding : all;
  if (eras.includes(currentEra)) return currentEra;
  const dated = yearsIn(item.date).map(eraOfYear).find((e) => eras.includes(e));
  return dated ?? eras[0];
}

// 2기·3기는 세부 시점이 3단계다. 자료의 시기에 적힌 해 가운데 그 시대에 드는 첫 해로 어느 단계인지 고른다.
export function contentSubYear(item, era) {
  if (era === 2) {
    const year = yearsIn(item.date).find((y) => y >= 1910 && y <= 1925);
    if (!year) return null;
    if (year <= 1916) return 1916;
    if (year <= 1923) return 1923;
    return 1925;
  }
  if (era === 3) {
    const year = yearsIn(item.date).find((y) => y >= 1926 && y <= 1945);
    if (!year) return null;
    if (year <= 1934) return 1928;
    if (year <= 1938) return 1936;
    return 1945;
  }
  return null;
}

const SITE_TITLE = '대한의원 일대 3D 지도';

export function createExplorer(api) {
  const { state, escapeHtml: esc } = api;
  const $ = (id) => document.getElementById(id);
  const contents = api.contents?.items || [];
  // 이름 사전과 분야 14개(scripts/build_search_names.py). 읽지 못하면 넣은 낱말만으로 찾는다.
  const dict = api.searchNames || { names: [], fields: [], fieldGroups: [], contents: {} };
  extendHan(dict.han);
  const fieldEntries = dict.fields.map((name, n) => ({ id: `field:${n}`, kind: '분야', name, desc: '', names: [name], vague: [], links: [] }));
  const nameLookup = buildNameLookup([...dict.names, ...fieldEntries]);
  const entriesByLink = new Map();
  for (const e of dict.names) for (const l of e.links) entriesByLink.set(l, [...(entriesByLink.get(l) || []), e.id]);
  const fieldsOf = (c) => dict.contents[c.id]?.f || [];
  const fieldText = (c) => fieldsOf(c).map((n) => dict.fields[n]).join(' · ');
  let exactOnly = false; // 「넣은 낱말만 찾기」를 누른 상태
  const contentById = new Map(contents.map((c) => [c.id, c]));
  // 인물 관계도(people.html)의 사람. 소개 글과 사진은 이 자료 한 곳의 것을 쓴다.
  const people = api.people?.people || [];
  const personById = new Map(people.map((p) => [p.id, p]));
  const personByCard = new Map(people.filter((p) => p.card).map((p) => [p.card, p]));
  const peopleByContent = new Map();
  for (const p of people) {
    for (const cid of personRefs(p, api.people.links).contents) {
      if (!peopleByContent.has(cid)) peopleByContent.set(cid, []);
      peopleByContent.get(cid).push(p);
    }
  }
  // 어떤 사람의 소개로 쓰인 인물 자료는 목록에서도 관계도의 이름과 직함, 소개로 보인다
  const contentTitle = (c) => { const p = personByCard.get(c.id); return p ? `${p.name} — ${p.role}` : c.title; };
  const contentSummary = (c) => personByCard.get(c.id)?.intro?.[0] || c.summary;
  const listed = contents.filter((c) => !c.presetId);
  const mergedByPreset = new Map(contents.filter((c) => c.presetId).map((c) => [c.presetId, c]));
  const contentsByBuilding = new Map();
  for (const c of listed) {
    for (const b of c.buildings) {
      if (!contentsByBuilding.has(b)) contentsByBuilding.set(b, []);
      contentsByBuilding.get(b).push(c);
    }
  }

  const inscriptions = api.inscriptions?.items || [];
  const inscriptionThemes = api.inscriptions?.themes || [];
  const inscriptionById = new Map(inscriptions.map((x) => [x.id, x]));
  const inscriptionsByBuilding = new Map();
  const inscriptionsByContent = new Map();
  for (const x of inscriptions) {
    for (const b of x.buildings || []) {
      if (!inscriptionsByBuilding.has(b)) inscriptionsByBuilding.set(b, []);
      inscriptionsByBuilding.get(b).push(x);
    }
    if (x.contentId) {
      if (!inscriptionsByContent.has(x.contentId)) inscriptionsByContent.set(x.contentId, []);
      inscriptionsByContent.get(x.contentId).push(x);
    }
  }

  const reports = api.reports?.items || [];
  const reportById = new Map(reports.map((r) => [r.id, r]));
  const reportsByContent = new Map();
  for (const r of reports) {
    for (const cid of [...(r.itemIds || []), ...(r.relatedIds || [])]) {
      if (!reportsByContent.has(cid)) reportsByContent.set(cid, []);
      reportsByContent.get(cid).push(r);
    }
  }
  let contentMode = 'items'; // 'reports' | 'items'
  let activeReportId = null;
  let reportTab = 'body';
  let sourceId = null; // 보고서 안에 펼쳐 둔 근거 자료

  const reportIndex = reports.map((r) => ({
    item: r,
    head: foldText(`${r.title} ${r.shortTitle} ${r.keywords || ''}`),
    body: foldText(`${r.summary || ''} ${r.period || ''} ${r.searchText || ''} 보고서 종합 연구`),
    refs: entriesByLink.get(`report:${r.id}`),
  }));

  const contentIndex = listed.map((c) => ({
    item: c,
    head: foldText(`${c.title} ${c.original || ''} ${personByCard.has(c.id) ? contentTitle(c) : ''}`),
    body: foldText(`${c.date} ${c.place} ${c.summary} ${c.excerpt} ${c.source} ${c.institution} ${c.ref || ''} ${c.wave || ''} ${CATEGORY_KO[c.category]} ${REGION_KO[c.region]} ${ONLINE_ACCESS_KO[c.onlineAccess] || ''} ${ONLINE_ACCESS_SHORT[c.onlineAccess] || ''}`),
    refs: [...(dict.contents[c.id]?.r || []), ...fieldsOf(c).map((n) => `field:${n}`), ...(entriesByLink.get(`people:${personByCard.get(c.id)?.id}`) || [])],
  }));
  const inscriptionIndex = inscriptions.map((x) => ({
    item: x,
    head: foldText(`${x.title} ${x.inscription || ''} ${x.id}`),
    body: foldText(`${x.date || ''} ${x.theme || ''} ${x.place || ''} ${x.story || ''} ${x.readingNote || ''} ${x.excerpt || ''} ${x.scriptStyle || ''} ${x.docType || ''} ${INSC_MEDIA_KO[x.mediaType] || ''} ${INSC_SCOPE_KO[x.scope] || ''} ${INSC_KIND_KO[x.kind] || ''} ${x.source || ''} ${x.institution || ''} ${x.catalogId || ''} 표기 인장 현판`),
  }));
  const buildingIndex = api.buildings.map((b) => ({
    item: b,
    head: foldText(`${b.name} ${Object.values(b.eraNames || {}).join(' ')}`),
    body: foldText(`${b.note || ''} ${b.builtText || ''}`),
  }));
  const photoIndex = new Map();
  function photoEntry(p) {
    if (!photoIndex.has(p.id)) {
      const m = mergedByPreset.get(p.id);
      photoIndex.set(p.id, {
        item: p,
        head: foldText(p.title),
        body: foldText(`${p.year} ${p.source || ''} ${(p.visibleLandmarks || []).join(' ')} ${p.spotName || ''} 옛 사진 ${m ? `${m.title} ${m.original || ''} ${m.summary} ${m.excerpt} ${m.institution}` : ''}`),
      });
    }
    return photoIndex.get(p.id);
  }
  const excavationIndex = (api.excavationZones || []).map((z) => ({
    item: z,
    head: foldText(z.title),
    body: foldText(`${z.yearLabel} ${z.period} ${z.org} ${z.report} ${z.loc} ${z.findings} 발굴조사`),
  }));

  // 목록별 표시 상한(200건씩 단계 확장)
  const listLimits = new Map();
  let lastFilterSig = '';

  // ---------- 찾기 ----------
  const hasQuery = () => queryTokens(state.searchQuery).length > 0;
  const groups = () => queryGroups(state.searchQuery, nameLookup, exactOnly);
  function find(index, inEra) {
    const tokens = groups();
    const rows = [];
    for (const entry of index) {
      if (state.searchScope === 'era' && !inEra(entry.item)) continue;
      const score = tokens.length ? scoreEntry(entry, tokens) : 1;
      if (score) rows.push({ item: entry.item, score });
    }
    if (tokens.length) rows.sort((a, b) => b.score - a.score);
    return rows.map((r) => r.item);
  }
  function findContents(filtered = true, withField = true) {
    const cat = filtered ? ($('sel-content-cat')?.value || 'all') : 'all';
    const region = filtered ? ($('sel-content-region')?.value || 'all') : 'all';
    const field = filtered && withField ? ($('sel-content-field')?.value || 'all') : 'all';
    return find(contentIndex, (c) => c.eras.includes(state.era))
      .filter((c) => (cat === 'all' || c.category === cat) && (region === 'all' || c.region === region) && (field === 'all' || fieldsOf(c).includes(Number(field))));
  }
  const findReports = () => find(reportIndex, (r) => r.eras.includes(state.era));
  function findInscriptions(filtered = true) {
    const scope = filtered ? ($('sel-insc-scope')?.value || 'all') : 'all';
    const kind = filtered ? ($('sel-insc-kind')?.value || 'all') : 'all';
    const theme = filtered ? ($('sel-insc-theme')?.value || 'all') : 'all';
    return find(inscriptionIndex, (x) => x.eras.includes(state.era))
      .filter((x) => (scope === 'all' || x.scope === scope)
        && (kind === 'all' || x.kind === kind)
        && (theme === 'all' || x.themeId === theme));
  }
  function findBuildings(cat = 'all') {
    const prio = { heritage: 0, palace: 1, hospital: 2, demolished: 3, campus: 4, context: 5 };
    const rows = find(buildingIndex, api.isBuildingListed)
      .filter((b) => (cat === 'all' || b.category === cat) && (b.category !== 'context' || (hasQuery() && state.showContext)));
    if (hasQuery()) rows.sort((a, b) => Number(a.category === 'context') - Number(b.category === 'context'));
    else rows.sort((a, b) => (prio[a.category] ?? 9) - (prio[b.category] ?? 9) || b.area - a.area);
    return rows;
  }
  const findPhotos = () => find(api.presets().map(photoEntry), (p) => api.presetEra(p) === state.era);
  const findZones = () => find(excavationIndex, () => true);

  // ---------- 목록의 차례 ----------
  // 날짜 칸은 글이어서 처음 나오는 4자리 연도를 그 자료의 연도로 본다. 연도가 없는 것은 맨 뒤에 둔다.
  const firstYear = (text) => {
    const t = String(text ?? '');
    if (/^\s*(undated|n\.d\.|연대\s*미상|미상)/i.test(t)) return null;
    const m = /(1[0-9]{3}|20[0-9]{2})/.exec(t);
    return m ? Number(m[1]) : null;
  };
  const YEAR_OF = {
    content: (c) => firstYear(c.date),
    report: (r) => firstYear(r.period),
    inscription: (x) => Number(x.sortYear) || firstYear(x.date),
    building: (b) => firstYear(b.built) ?? firstYear(b.builtText),
    photo: (p) => firstYear(p.shotFrom) ?? firstYear(p.year),
    zone: (z) => firstYear(z.yearLabel),
  };
  const NAME_OF = {
    content: contentTitle, report: (r) => r.shortTitle || r.title, inscription: (x) => x.title,
    building: (b) => b.name, photo: (p) => p.title, zone: (z) => z.title,
  };
  let listSort = 'default';
  function sorted(kind, rows) {
    if (listSort === 'default') return rows;
    const out = [...rows];
    if (listSort === 'name') {
      const name = NAME_OF[kind];
      return out.sort((a, b) => String(name(a)).localeCompare(String(name(b)), 'ko'));
    }
    const year = YEAR_OF[kind];
    const dir = listSort === 'old' ? 1 : -1;
    return out.sort((a, b) => {
      const ya = year(a); const yb = year(b);
      if (ya == null || yb == null) return Number(ya == null) - Number(yb == null);
      return (ya - yb) * dir;
    });
  }

  // ---------- 지금 목록을 표 파일로 ----------
  // 줄마다 이 사이트에서 그 항목을 바로 여는 주소를 넣어, 받은 표에서 다시 화면으로 올 수 있게 한다.
  const CSV_COLS = {
    content: [['번호', (c) => c.id], ['제목', (c) => c.title], ['원제', (c) => c.original], ['종류', (c) => CATEGORY_KO[c.category]], ['분야', fieldText],
      ['날짜', (c) => c.date], ['시대', (c) => eraText(c.eras)], ['장소', (c) => c.place], ['출처', (c) => c.source],
      ['제공', (c) => c.institution], ['관리번호', (c) => c.ref], ['나온 곳', (c) => REGION_KO[c.region]], ['원문 확인', (c) => c.check],
      ['온라인 공개', (c) => ONLINE_ACCESS_KO[c.onlineAccess] || NDL_ACCESS_KO[c.ndlAccess] || ''],
      ['이용 조건', (c) => c.rights], ['원문 주소', (c) => c.url]],
    report: [['번호', (r) => r.id], ['제목', (r) => r.title], ['시기', (r) => r.period], ['시대', (r) => eraText(r.eras)],
      ['요약', (r) => r.summary], ['근거 자료 수', (r) => r.itemCount], ['도판 수', (r) => r.plateCount], ['아직 모르는 것 수', (r) => r.unverifiedCount]],
    inscription: [['번호', (x) => x.id], ['제목', (x) => x.title], ['적힌 글자', (x) => x.inscription], ['날짜', (x) => x.date],
      ['시대', (x) => eraText(x.eras)], ['테마', (x) => x.theme], ['구분', (x) => INSC_SCOPE_KO[x.scope] || x.scope],
      ['형태', (x) => INSC_KIND_KO[x.kind] || x.kind], ['출처', (x) => x.source], ['소장처', (x) => x.institution],
      ['관리번호', (x) => x.catalogId], ['이용 조건', (x) => x.rights], ['원문 주소', (x) => x.url]],
    building: [['번호', (b) => b.id], ['이름', (b) => b.name], ['종류', (b) => api.categoryName(b.category)], ['시대', (b) => eraText(b.eras)],
      ['지은 해', (b) => b.builtText || b.built], ['없어진 해', (b) => b.demolished], ['높이(m)', (b) => b.height],
      ['자료 등급', (b) => b.dataGrade], ['모양의 근거', (b) => b.source], ['연도의 근거', (b) => b.yearSource]],
    photo: [['번호', (p) => p.id], ['제목', (p) => p.title], ['연도', (p) => api.presetYearFull(p)], ['시대', (p) => `${api.presetEra(p)}기`],
      ['찍은 곳', (p) => p.spotName], ['보이는 것', (p) => (p.visibleLandmarks || []).join(' · ')], ['출처', (p) => p.source]],
    zone: [['번호', (z) => z.num], ['조사', (z) => z.title], ['기간', (z) => z.period], ['기관', (z) => z.org], ['보고서', (z) => z.report],
      ['넓이', (z) => z.area], ['위치', (z) => z.loc], ['나온 것', (z) => z.findings], ['자료 상태', (z) => z.status]],
  };
  function currentList() {
    const tab = state.leftIndexTab;
    if (tab === 'buildings') return ['building', '건물', sorted('building', findBuildings(state.catFilter))];
    if (tab === 'contents') {
      return contentMode === 'reports'
        ? ['report', '주제보고서', sorted('report', findReports())]
        : ['content', '이야기기록', sorted('content', findContents())];
    }
    if (tab === 'inscriptions') return ['inscription', '표기인장', sorted('inscription', findInscriptions())];
    if (tab === 'photos') return ['photo', '옛사진', sorted('photo', findPhotos())];
    if (tab === 'excavation') return ['zone', '발굴조사', findZones()];
    return null;
  }
  function downloadList() {
    const cur = currentList();
    if (!cur || !cur[2].length) return;
    const [kind, name, rows] = cur;
    const cols = [...CSV_COLS[kind], ['이 사이트에서 여는 주소', (item) => addressFor(kind, item.id)]];
    const cell = (v) => `"${String(v ?? '').replace(/"/g, '""').replace(/\r?\n/g, ' ')}"`;
    const lines = [cols.map((c) => cell(c[0])).join(','), ...rows.map((item) => cols.map((c) => cell(c[1](item))).join(','))];
    const d = new Date();
    const day = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`;
    const scope = state.searchScope === 'era' ? `${state.era}기` : '모든시대';
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['\ufeff', lines.join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    a.download = `대한의원_${name}_${scope}_${rows.length}건_${day}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    api.toast?.(`${rows.length.toLocaleString('ko-KR')}건을 표 파일로 받았습니다.`);
  }

  // ---------- 주소: 지금 보는 것을 주소에 적고, 그 주소로 같은 화면을 연다 ----------
  // 적는 것은 시대와 열어 둔 것 1건이다(#era=1&report=...). 카메라 시점과 바탕 지도는 적지 않는다.
  const ADDRESS_KINDS = ['report', 'person', 'content', 'inscription', 'building', 'photo', 'zone'];
  let addressReady = false;
  let applyingAddress = false;
  function openThing() {
    if (activeReportId) return ['report', activeReportId];
    if (state.activePresetId && !String(state.activePresetId).startsWith('user_')) return ['photo', state.activePresetId];
    if (state.selectedPersonId) return ['person', state.selectedPersonId];
    if (state.selectedContentId) return ['content', state.selectedContentId];
    if (state.selectedInscriptionId) return ['inscription', state.selectedInscriptionId];
    if (state.selectedExcavationId) return ['zone', state.selectedExcavationId];
    if (state.selectedId) return ['building', state.selectedId];
    return null;
  }
  function hashFor(era, kind, id) {
    return `#era=${era}${kind ? `&${kind}=${encodeURIComponent(id)}` : ''}`;
  }
  function addressFor(kind, id) {
    const item = { content: contentById, inscription: inscriptionById, report: reportById }[kind]?.get(id);
    const era = item?.eras?.length && !item.eras.includes(state.era) ? item.eras[0] : state.era;
    return `${location.origin}${location.pathname}${hashFor(era, kind, id)}`;
  }
  function thingTitle(kind, id) {
    if (kind === 'report') return reportById.get(id)?.title;
    if (kind === 'person') return personById.get(id)?.name;
    if (kind === 'content') return contentById.get(id)?.title;
    if (kind === 'inscription') return inscriptionById.get(id)?.title;
    if (kind === 'building') { const b = api.buildingById(id); return b ? shortName(b) : null; }
    if (kind === 'photo') return api.presets().find((p) => p.id === id)?.title;
    if (kind === 'zone') return (api.excavationZones || []).find((z) => z.id === id)?.title;
    return null;
  }
  let lastHash = null;
  function syncAddress() {
    if (!addressReady || applyingAddress) return;
    const thing = openThing();
    const hash = hashFor(state.era, thing?.[0], thing?.[1]);
    const name = thing ? thingTitle(thing[0], thing[1]) : null;
    document.title = `${name ? `${name} — ` : ''}${SITE_TITLE}`;
    if (hash === lastHash) return;
    // 열어 둔 것이 바뀌면 브라우저의 뒤로 가기에 한 걸음을 남기고, 시대만 바뀌면 주소만 고친다
    const prevThing = (lastHash || '').split('&').slice(1).join('&');
    const nextThing = hash.split('&').slice(1).join('&');
    try {
      if (lastHash !== null && prevThing !== nextThing) history.pushState(null, '', hash);
      else history.replaceState(null, '', hash);
    } catch (_) { /* file:// 로 열면 주소를 고치지 못한다 */ }
    lastHash = hash;
  }
  let touchQueued = false;
  // 화면이 바뀌는 곳마다 부른다. 상태가 다 바뀐 뒤에 한 번만 주소를 고치게 한 박자 늦춘다.
  function touchAddress() {
    if (touchQueued) return;
    touchQueued = true;
    setTimeout(() => { touchQueued = false; syncAddress(); }, 0);
  }
  function applyAddress() {
    if (addressReady && location.hash === lastHash) return;
    const params = new URLSearchParams(location.hash.replace(/^#/, ''));
    const era = Number(params.get('era'));
    const kind = ADDRESS_KINDS.find((k) => params.get(k));
    const id = kind ? params.get(kind) : null;
    applyingAddress = true;
    let missing = false;
    try {
      const cur = openThing();
      if (cur && (cur[0] !== kind || cur[1] !== id)) {
        if (activeReportId) hideReport();
        if (state.activePresetId) api.leavePhoto();
        api.clearSelection();
        openDrawer(null);
        trail = [];
      }
      if (params.has('era') && Number.isInteger(era) && era >= 0 && era <= 7 && era !== state.era) api.setEra(era);
      if (kind && !(cur && cur[0] === kind && cur[1] === id)) {
        if (thingTitle(kind, id) == null) missing = true;
        else OPENERS[kind](id, kind === 'report' ? null : {});
      }
    } finally {
      applyingAddress = false;
    }
    addressReady = true;
    lastHash = null;
    syncAddress();
    syncBack();
    if (missing) api.toast?.('주소에 적힌 항목을 찾지 못했습니다. 지워졌거나 번호가 바뀐 항목입니다.');
  }
  async function copyAddress() {
    syncAddress();
    const url = location.href;
    try {
      await navigator.clipboard.writeText(url);
      api.toast?.('이 화면을 여는 주소를 복사했습니다.');
    } catch (_) {
      api.toast?.('복사하지 못했습니다. 브라우저 주소 칸의 주소를 복사하세요.');
    }
  }

  // ---------- 시대별로 쓴 지도 ----------
  const OUTER_KO = {
    '1907_keijo_10k_affine_outer': '1907 최신경성전도 (1:10,000)',
    map_1922_topo_outer: '1922 조선총독부 경성도 (1:10,000)',
    '1927_daehakro_7500_similarity_outer_6400x3520': '1927 지형도 (1:7,500)',
    none_full_coverage: '없음 (기본 지도가 전체를 덮음)',
  };
  function renderMapUsage() {
    const el = $('map-usage');
    const layers = api.mapMetrics()?.layers;
    if (!el || !layers) return;
    const name = (key) => document.querySelector(`#sel-map-layer option[value="${key}"]`)?.textContent.replace(/ — .*$/, '') || key;
    const rows = [];
    for (let era = 0; era <= 7; era++) {
      const mine = Object.values(layers).filter((l) => l.assignedEra === era);
      const order = { primary: 0, sub_primary: 1, secondary: 2 };
      mine.sort((a, b) => (order[a.eraRole] ?? 9) - (order[b.eraRole] ?? 9));
      mine.forEach((l, i) => {
        const role = { primary: l.layerKey === '1913_cadastral' ? '기본 (1910～16)' : '기본', sub_primary: '기본 (1917～25)', secondary: '비교', secondary_ortho: '비교' }[l.eraRole] || '비교';
        rows.push(`<tr data-map="${esc(l.layerKey)}" class="${l.layerKey === state.mapLayer ? 'on' : ''}">
          ${i === 0 ? `<th rowspan="${mine.length}">${era}기</th>` : ''}
          <td><button type="button" class="link-btn">${esc(name(l.layerKey))}</button><span class="map-role">${role}</span></td>
          <td>${typeof l.canvasCoveragePct === 'number' ? `${Math.round(l.canvasCoveragePct)}%` : '-'}</td>
          <td>${esc(OUTER_KO[l.outerBackdrop] || l.outerBackdrop || '-')}</td></tr>`);
      });
    }
    el.innerHTML = `<table><thead><tr><th>시대</th><th>지도</th><th>덮는 범위</th><th>바깥에 깐 지도</th></tr></thead><tbody>${rows.join('')}</tbody></table>`;
  }

  // ---------- 첫 화면의 자료 안내 ----------
  function renderSummary() {
    const el = $('era-summary');
    touchAddress();
    if (!el || !api.ready()) return;
    const busy = isListOpen() || state.photoOverlayActive || state.activePresetId || state.pnpActive;
    el.classList.toggle('hidden', Boolean(busy));
    if (busy) return;
    const era = state.era;
    const counts = [
      ['buildings', '건물', api.buildings.filter((b) => b.category !== 'context' && api.isBuildingListed(b)).length, '동'],
      ...(reports.length ? [['reports', '주제 보고서', reports.filter((r) => r.eras.includes(era)).length, '편']] : []),
      ['contents', '이야기·기록', listed.filter((c) => c.eras.includes(era)).length, '건'],
      ...(inscriptions.length ? [['inscriptions', '표기·인장', inscriptions.filter((x) => x.eras.includes(era)).length, '건']] : []),
      ['photos', '옛 사진', api.presets().filter((p) => api.presetEra(p) === era).length, '장'],
      ['excavation', '발굴조사', (api.excavationZones || []).length, '곳'],
    ];
    const era1ClockBtn = (era === 1 || state.mapLayer === '1908_blueprint') && api.hasClockVisibility?.()
      ? `<button type="button" class="era-summary-layer-btn${state.showClockVisibility ? ' active' : ''}" data-toggle-clock-vis aria-pressed="${Boolean(state.showClockVisibility)}" title="1908년 대한의원 시계탑 3면(동·남·서) 가시범위 계산 레이어를 지도에 켜거나 끕니다">시계탑 가시범위 <strong>${state.showClockVisibility ? '켜짐' : '보기'}</strong></button>`
      : '';
    el.innerHTML = `<span class="era-summary-title">${era}기에 있는 자료</span>`
      + counts.map(([tab, name, n, unit]) => `<button type="button" data-go-tab="${tab}"${n ? '' : ' disabled'}>${name} <strong>${n}${unit}</strong></button>`).join('')
      + era1ClockBtn;
  }

  // ---------- 지나온 화면: 뒤로 가기와 처음 화면 ----------
  let trail = [];
  let replaying = false;
  // 눌러서 열 수 있는 것은 종류마다 여는 법을 여기에만 적는다. 누를 때(onPick)와 돌아갈 때(reopen)가 이 표를 함께 읽어,
  // 새 종류의 화면을 더하면 돌아가는 길도 함께 생긴다.
  const OPENERS = {
    building: (id) => api.goToBuilding(id),
    content: (id, opts) => openContent(id, opts),
    person: (id) => openPerson(id),
    inscription: (id, opts) => openInscription(id, opts),
    photo: (id) => openPhoto(id),
    zone: (id) => api.selectZone(id),
    report: (id, view) => openReport(id, view?.tab, view),
  };
  function visit(kind, id, view) {
    if (replaying) return;
    const last = trail[trail.length - 1];
    if (!last || last.kind !== kind || last.id !== id) trail.push({ kind, id, view });
    else last.view = view;
    syncBack();
    touchAddress();
  }
  const lastReportStep = () => trail.findLast((s) => s.kind === 'report');
  function syncBack() {
    const prev = trail[trail.length - 2];
    const step = lastReportStep();
    // 바로 앞이 보고서면 아래의 「보고서로 돌아가기」가 같은 일을 하므로 「뒤로」는 감춘다
    $('btn-detail-back').classList.toggle('hidden', !prev || prev.kind === 'report');
    const ret = $('btn-return-report');
    ret.classList.toggle('hidden', !step);
    if (step) ret.querySelector('strong').textContent = reportById.get(step.id)?.title || '';
  }
  function reopen(step) {
    replaying = true;
    try {
      if (step.kind === 'report') {
        api.clearSelection();
        openDrawer(null);
      }
      OPENERS[step.kind](step.id, step.view);
    } finally {
      replaying = false;
    }
    syncBack();
  }
  // 바로 앞에 보던 것으로 돌아간다. 앞에 본 것이 없으면 열어 둔 창만 닫는다.
  function back() {
    const leaving = trail.pop();
    const prev = trail[trail.length - 1];
    if (leaving?.kind === 'photo') api.leavePhoto();
    if (prev) reopen(prev);
    else {
      api.clearSelection();
      openDrawer(null);
    }
    syncBack();
    render();
    renderSummary();
  }
  // 보고서에서 지도로 나갔다가 몇 단계를 더 옮겨 갔어도 그 보고서의 읽던 곳으로 바로 돌아간다
  function returnToReport() {
    const step = lastReportStep();
    if (!step) return;
    if (trail[trail.length - 1].kind === 'photo') api.leavePhoto();
    trail.length = trail.lastIndexOf(step) + 1;
    reopen(step);
    render();
    renderSummary();
  }
  function home() {
    trail = [];
    api.leavePhoto();
    api.clearSelection();
    api.setClockVisibility?.(false);
    openDrawer(null);
    if (isListOpen()) closeList();
    $('inp-bldg-search').value = '';
    state.searchQuery = '';
    state.searchScope = 'era';
    api.flyHome();
    syncBack();
    renderSummary();
  }

  // ---------- 목록 ----------
  const eraText = (eras) => (eras.length ? eras.map((e) => `${e}기`).join('·') : '시대 없음');
  function isSelected(kind, id) {
    if (kind === 'content') return state.selectedPersonId ? personByCard.get(id)?.id === state.selectedPersonId : state.selectedContentId === id;
    if (kind === 'inscription') return state.selectedInscriptionId === id;
    if (kind === 'building') return !state.selectedContentId && !state.selectedInscriptionId && state.selectedId === id;
    if (kind === 'photo') return state.activePresetId === id;
    return state.selectedExcavationId === id;
  }
  function row(kind, id, title, meta, extra = '') {
    return `<button type="button" class="res-item${isSelected(kind, id) ? ' selected' : ''}" data-kind="${kind}" data-id="${esc(id)}">${extra}<span class="res-body"><span class="res-title">${esc(title)}</span><span class="res-meta">${esc(meta)}</span></span></button>`;
  }
  const thumb = (url) => `<img class="res-thumb" src="${esc(url)}" alt="" loading="lazy" />`;
  const contentRow = (c) => row('content', c.id, contentTitle(c),
    `${CATEGORY_KO[c.category]}${c.reality === 'fiction' ? ' · 소설·영화(지어낸 이야기)' : ''}${c.onlineAccess ? ` · ${ONLINE_ACCESS_SHORT[c.onlineAccess]}` : ''} · ${c.date}${c.onlineAccess ? ` · ${c.institution}` : ''}`,
    c.images ? thumb(c.images[0]) : (c.onlineAccess === 'metadata_only' ? '<span class="insc-kind-dot is-meta-only">서지 기록</span>' : ''));
  const reportRow = (r) => `<button type="button" class="res-item res-item-report${activeReportId === r.id ? ' selected' : ''}" data-kind="report" data-id="${esc(r.id)}"><span class="rpt-badge-dot">보고서</span><span class="res-body"><span class="res-title">${esc(r.shortTitle)}</span><span class="rpt-answer">${esc(r.summary)}</span><span class="res-meta">${esc(r.period)} · 자료 ${r.itemCount}건${r.plateCount ? ` · 도판 ${r.plateCount}장` : ''}${r.unverifiedCount ? ` · 모르는 것 ${r.unverifiedCount}가지` : ''}</span></span></button>`;
  const inscriptionRow = (x) => row('inscription', x.id, x.title,
    `${INSC_SCOPE_KO[x.scope] || x.scope} · ${x.theme} · ${x.date}`,
    x.detailImage ? thumb(x.detailImage) : `<span class="insc-kind-dot">${esc(x.docType || '문헌')}</span>`);
  function buildingRow(b) {
    const inEra = state.searchScope === 'era';
    const name = inEra ? (b.eraNames?.[`era${state.era}`] || b.name) : b.name;
    const n = contentsByBuilding.get(b.id)?.length || 0;
    const ni = inscriptionsByBuilding.get(b.id)?.length || 0;
    const when = inEra ? `높이 ${b.height}m${api.isBuildingActive(b) ? '' : ' · 소실'}` : eraText(b.eras);
    return row('building', b.id, name, `${api.categoryName(b.category)} · ${when}${n ? ` · 이야기 ${n}건` : ''}${ni ? ` · 표기 ${ni}건` : ''}`);
  }
  const photoRow = (p) => row('photo', p.id, p.title, `${api.presetPrefix(p)} 지도에 겹쳐 보기`, thumb(p.photoUrl));
  const zoneRow = (z) => row('zone', z.id, `${z.yearLabel} · ${z.title}`, z.org,
    `<span class="exc-num-dot" style="background:${esc(z.color)}">${esc(z.num)}</span>`);
  function emptyRow() {
    const hint = state.searchScope === 'era' ? '위의 「모든 시대」를 누르면 다른 시대까지 찾습니다.' : '낱말을 줄이거나 바꿔 보세요.';
    return `<p class="empty-hint">찾은 것이 없습니다. ${hint}</p>`;
  }
  function fill(id, rows, toHtml) {
    const limit = listLimits.get(id) || PAGE_STEP;
    const shown = rows.slice(0, limit);
    const rest = rows.length - shown.length;
    const nextStep = Math.min(rest, PAGE_STEP);
    const more = rest > 0
      ? `<div class="list-more-row"><span class="list-more-info">${rows.length.toLocaleString('ko-KR')}건 가운데 ${shown.length.toLocaleString('ko-KR')}건을 보였습니다.</span><div class="list-more-btns"><button type="button" class="chip-btn" data-more-list="${esc(id)}">다음 ${nextStep}건 더 보기</button>${rest <= 1000 ? `<button type="button" class="chip-btn" data-more-list="${esc(id)}" data-more-all="1">모두 보기 (${rows.length.toLocaleString('ko-KR')}건)</button>` : ''}</div></div>`
      : '';
    $(id).innerHTML = rows.length ? shown.map(toHtml).join('') + more : emptyRow();
  }

  // 분야 고르기: 고른 시대·찾는 말·종류에 맞는 자료 수를 분야마다 적는다
  function renderFieldSelect() {
    const sel = $('sel-content-field');
    if (!sel || !dict.fields.length) return;
    const rows = findContents(true, false);
    const n = dict.fields.map(() => 0);
    for (const c of rows) for (const f of fieldsOf(c)) n[f]++;
    for (const o of sel.options) o.textContent = o.value === 'all' ? `모든 분야 (${rows.length})` : `${dict.fields[o.value]} (${n[o.value]})`;
  }
  function setField(n) {
    // 분야를 고르면 그 분야의 자료를 모두 보인다. 앞에 넣은 찾는 말과 다른 거르기는 푼다
    $('inp-bldg-search').value = '';
    state.searchQuery = '';
    exactOnly = false;
    for (const id of ['sel-content-cat', 'sel-content-region']) $(id).value = 'all';
    $('sel-content-field').value = String(n);
    state.searchScope = 'all';
    contentMode = 'items';
    openList('contents');
    render();
  }

  // 이름 사전으로 넓혀 찾았으면 무엇을 함께 찾았는지 목록 위에 보인다
  function renderNameNote() {
    const box = $('name-note');
    if (!box) return;
    const found = queryGroups(state.searchQuery, nameLookup).filter((g) => g.entries.length);
    const lines = found.map((g) => {
      const typed = foldText(g.text);
      const field = g.entries.find((e) => e.kind === '분야');
      const named = g.entries.filter((e) => e.kind !== '분야');
      const others = [...new Map(named.flatMap((e) => e.names).filter((n) => foldText(n) !== typed).map((n) => [foldText(n), n])).values()];
      const vague = named.length > 1 || named.some((e) => !e.names.some((n) => foldText(n) === typed));
      const more = others.length > 8 ? ` 외 ${others.length - 8}개` : '';
      return [
        !exactOnly && others.length ? `<div>「${esc(g.text)}」의 다른 이름도 함께 찾았습니다: ${others.slice(0, 8).map(esc).join(' · ')}${more}</div>` : '',
        vague ? `<div class="chip-row">${named.map((e) => `<button type="button" class="chip-btn" data-name-query="${esc(e.name)}" title="이 이름으로 다시 찾습니다">${esc(e.name)}${e.desc ? ` — ${esc(e.desc)}` : ''}</button>`).join('')}</div>` : '',
        field ? `<div class="chip-row"><button type="button" class="chip-btn" data-field="${esc(field.id.slice(6))}" title="이 분야의 자료를 모두 봅니다">분야 「${esc(field.name)}」 모두 보기</button></div>` : '',
      ].join('');
    }).join('');
    const canWiden = found.some((g) => g.any.length > 1 || g.ids.size);
    box.innerHTML = canWiden ? `${lines}<button type="button" class="link-btn" data-name-exact>${exactOnly ? '다른 이름도 함께 찾기' : '넣은 낱말만 찾기'}</button>` : '';
    box.classList.toggle('hidden', !canWiden);
  }

  function render() {
    if (!api.ready() || !isListOpen()) return;
    renderNameNote();
    const filterSig = [
      state.leftIndexTab, state.era, state.searchScope, state.searchQuery, state.catFilter, contentMode, listSort, exactOnly, $('sel-content-field')?.value,
      $('sel-content-cat')?.value, $('sel-content-region')?.value,
      $('sel-insc-scope')?.value, $('sel-insc-kind')?.value, $('sel-insc-theme')?.value,
    ].join('|');
    if (filterSig !== lastFilterSig) {
      listLimits.clear();
      lastFilterSig = filterSig;
    }
    $('btn-scope-era').classList.toggle('active', state.searchScope === 'era');
    $('btn-scope-all').classList.toggle('active', state.searchScope !== 'era');
    $('btn-scope-era').textContent = `지금 시대(${state.era}기)`;
    const pill = $('bldg-count-pill');
    const tab = state.leftIndexTab;
    $('list-tools')?.classList.toggle('hidden', tab === 'all');
    $('sel-list-sort')?.classList.toggle('hidden', tab === 'excavation');
    if (tab === 'all') {
      const groups = [
        ...(reports.length ? [['reports', '주제 연구 보고서', findReports(), reportRow]] : []),
        ['contents', '이야기·기록', findContents(false), contentRow],
        ...(inscriptions.length ? [['inscriptions', '표기·인장', findInscriptions(false), inscriptionRow]] : []),
        ['buildings', '건물', findBuildings(), buildingRow],
        ['photos', '옛 사진', findPhotos(), photoRow],
        ['excavation', '발굴조사', findZones(), zoneRow],
      ].filter((g) => g[2].length);
      $('all-list').innerHTML = groups.map(([key, name, rows, toHtml]) => `
        <div class="group-head"><span>${name} <strong>${rows.length.toLocaleString('ko-KR')}</strong></span>${rows.length > 4 ? `<button type="button" class="link-btn" data-go-tab="${key}">모두 보기</button>` : ''}</div>
        ${rows.slice(0, 4).map(toHtml).join('')}`).join('') || emptyRow();
      pill.textContent = `${groups.reduce((n, g) => n + g[2].length, 0).toLocaleString('ko-KR')}건`;
    } else if (tab === 'buildings') {
      const rows = sorted('building', findBuildings(state.catFilter));
      fill('bldg-list', rows, buildingRow);
      pill.textContent = `${rows.length.toLocaleString('ko-KR')}동`;
    } else if (tab === 'contents') {
      const rptRows = sorted('report', findReports());
      const itemRows = sorted('content', findContents());
      renderFieldSelect();
      const btnRpt = $('btn-content-mode-reports');
      const btnItm = $('btn-content-mode-items');
      if (btnRpt) {
        btnRpt.classList.toggle('active', contentMode === 'reports');
        btnRpt.textContent = `주제 보고서 (${rptRows.length})`;
      }
      if (btnItm) {
        btnItm.classList.toggle('active', contentMode !== 'reports');
        btnItm.textContent = `개별 자료 (${itemRows.length})`;
      }
      $('content-item-filters')?.classList.toggle('hidden', contentMode === 'reports');
      $('content-field-row')?.classList.toggle('hidden', contentMode === 'reports' || !dict.fields.length);
      if (contentMode === 'reports') {
        fill('content-list', rptRows, reportRow);
        pill.textContent = `${rptRows.length}편`;
      } else {
        fill('content-list', itemRows, contentRow);
        if (hasQuery() && rptRows.length) {
          const banner = `<div class="related-reports-banner"><div class="related-reports-head">관련 주제 연구 보고서 <strong>${rptRows.length}편</strong></div>${rptRows.slice(0, 3).map(reportRow).join('')}</div>`;
          $('content-list').insertAdjacentHTML('afterbegin', banner);
        }
        pill.textContent = `${itemRows.length}건`;
      }
    } else if (tab === 'inscriptions') {
      const rows = sorted('inscription', findInscriptions());
      fill('inscription-list', rows, inscriptionRow);
      pill.textContent = `${rows.length}건`;
    } else if (tab === 'photos') {
      const rows = sorted('photo', findPhotos());
      fill('photo-list', rows, photoRow);
      $('chk-photos-onmap').checked = state.showFrustums;
      pill.textContent = `${rows.length}장`;
    } else {
      api.renderExcavationList();
    }
  }

  function isListOpen() { return !$('panel-left').classList.contains('collapsed'); }
  function openList(tab = null) {
    const wasOpen = isListOpen();
    $('panel-left').classList.remove('collapsed');
    document.body.classList.add('list-open');
    $('btn-open-list').setAttribute('aria-expanded', 'true');
    $('btn-open-list').classList.add('active');
    if (window.innerWidth < 1000 && state.drawer) openDrawer(null);
    if (tab || !wasOpen) api.setTab(tab || state.leftIndexTab);
    else render();
    if (!wasOpen) api.onLayout();
    renderSummary();
  }
  function closeList() {
    $('panel-left').classList.add('collapsed');
    document.body.classList.remove('list-open');
    $('btn-open-list').setAttribute('aria-expanded', 'false');
    $('btn-open-list').classList.remove('active');
    releaseAutoLayer(null);
    api.onLayout();
    renderSummary();
  }

  // 옛 사진·발굴조사 목록을 여는 동안만 지도에 위치를 켜고, 나가면 끈다. 사용자가 직접 켠 것은 그대로 둔다.
  let autoLayer = null;
  function releaseAutoLayer(nextTab) {
    if (!autoLayer || autoLayer === nextTab) return;
    const was = autoLayer;
    autoLayer = null;
    if (was === 'photos') api.setPhotoMarkers(false);
    else if (!state.selectedExcavationId) api.setExcavationVisible(false);
  }
  const keepLayer = () => { autoLayer = null; };
  function onTab(tab) {
    releaseAutoLayer(tab);
    for (const t of TABS) {
      const on = t === tab;
      $(`tab-idx-${t}`)?.classList.toggle('active', on);
      $(`tab-idx-${t}`)?.setAttribute('aria-selected', String(on));
      $(`pane-idx-${t}`)?.classList.toggle('hidden', !on);
    }
    if (tab === 'photos' && !state.showFrustums) { autoLayer = 'photos'; api.setPhotoMarkers(true); }
    if (tab === 'excavation' && !state.showExcavation) { autoLayer = 'excavation'; api.setExcavationVisible(true); }
    render();
  }

  // ---------- 오른쪽 창 ----------
  function openDrawer(name) {
    state.drawer = name || null;
    document.querySelectorAll('.drawer').forEach((el) => el.classList.toggle('hidden', el.dataset.drawerName !== name));
    document.querySelectorAll('[data-drawer]').forEach((el) => {
      el.classList.toggle('active', el.dataset.drawer === name);
      el.setAttribute('aria-expanded', String(el.dataset.drawer === name));
    });
    $('panel-right').classList.toggle('collapsed', !name);
    document.body.classList.toggle('drawer-open', Boolean(name));
    if (name && window.innerWidth < 1000 && isListOpen()) closeList();
    if (name) $('panel-right').scrollTop = 0;
    api.onLayout();
  }

  // ---------- 상세 ----------
  // 목록 앞의 몇 줄만 펼쳐 보이고 나머지는 「더 보기」로 접는다
  function block(title, rows, toHtml, first, unit) {
    if (!rows.length) return '';
    const rest = rows.slice(first);
    return `<div class="sub-head">${title} <strong>${rows.length}</strong></div>${rows.slice(0, first).map(toHtml).join('')}`
      + (rest.length ? `<details class="more"><summary>${rest.length}${unit} 더 보기</summary>${rest.map(toHtml).join('')}</details>` : '');
  }
  function relatedHtml(bid) {
    const all = contentsByBuilding.get(bid) || [];
    const inscs = inscriptionsByBuilding.get(bid) || [];
    const photos = api.presets().filter((p) => (p.landmarks || []).some((l) => l.id === bid));
    const here = all.filter((c) => c.precision === 'building_exact');
    const around = all.filter((c) => c.precision !== 'building_exact');
    const nowFirst = (a, b) => Number(b.eras.includes(state.era)) - Number(a.eras.includes(state.era));
    return block('이 건물의 이야기·기록', [...here].sort(nowFirst), contentRow, 3, '건')
      + block('이 건물의 실물 표기·인장', [...inscs].sort(nowFirst), inscriptionRow, 2, '건')
      + block('이 건물이 나온 옛 사진', photos, photoRow, 2, '장')
      + block('둘레 구역의 이야기·기록', [...around].sort(nowFirst), contentRow, 2, '건');
  }

  let backToBuilding = null;
  const shortName = (b) => b.name.split(' (')[0];
  const linkHtml = (url, label = '원문 열기') => (/^https?:\/\//.test(url || '')
    ? `<a class="btn-secondary detail-link" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)}</a>` : '');
  // 원본 파일은 구글 드라이브에 있고 링크는 data/download_links.json 의 contents 칸에 있다(scripts/content_originals.py)
  const sizeText = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)}MB` : `${Math.max(1, Math.round(n / 1024))}KB`);
  function originalsHtml(id) {
    const files = (api.originals?.[id] || []).filter((f) => /^https:\/\/drive\.google\.com\//.test(f.url || ''));
    if (!files.length) return '';
    return `<div class="sub-head">원본 받기 <strong>${files.length}</strong></div><ul class="original-files">${files.map((f) => `<li><a href="${esc(f.url)}" target="_blank" rel="noopener noreferrer">${esc(f.name.split('/').pop())}</a> <span>${sizeText(f.bytes)}</span></li>`).join('')}</ul>`;
  }
  const folded = (title, html, cls = '') => (html ? `<details class="more${cls ? ` ${cls}` : ''}"><summary>${title}</summary>${html}</details>` : '');
  const para = (text) => (text ? `<p class="detail-text">${esc(text)}</p>` : '');

  function ndlSnippetNoteHtml(c) {
    if (c.excerptMode !== 'ndl_snippet') return '';
    if (c.ndlAccess === 'ndl_only') {
      return '<div class="ndl-snippet-note"><strong>부분 발췌 조각 확인 · 관내 한정 (누락 없는 원문 아님)</strong><p>원문 쪽 전체를 열어 본 자료가 아니며, NDL 본문 검색에서 반환된 OCR 발췌 조각만 이어 확인했다. 앞뒤와 중간에 빠진 부분이나 OCR 오인식이 있을 수 있다. 관내 한정 자료여서 외부에서는 원문 쪽이 열리지 않는다.</p></div>';
    }
    if (c.ndlAccess === 'ooc') {
      return '<div class="ndl-snippet-note"><strong>부분 발췌 조각 확인 · 송신 서비스 한정 (누락 없는 원문 아님)</strong><p>원문 쪽 전체를 열어 본 자료가 아니며, NDL 본문 검색에서 반환된 OCR 발췌 조각만 이어 확인했다. 앞뒤와 중간에 빠진 부분이나 OCR 오인식이 있을 수 있다. 등록 이용자와 참여 도서관만 볼 수 있는 자료여서 일반 접속에서는 원문 쪽이 열리지 않는다.</p></div>';
    }
    return '<div class="ndl-snippet-note is-public"><strong>부분 발췌 조각 확인 · 인터넷 공개 (누락 없는 원문 아님)</strong><p>아래 인용은 원문 전문이 아니라 NDL 본문 검색의 OCR 발췌 조각을 옮긴 것으로, 앞뒤·중간 생략이나 OCR 오인식이 있을 수 있다. 인터넷 공개 자료이므로 아래 단추로 원문 쪽 전체를 열 수 있다.</p></div>';
  }

  function ndlGuideHtml(c) {
    if (!c.isNdl) return '';
    const g = api.ndlGuide;
    const body = g && Array.isArray(g.sections)
      ? `<div class="ndl-guide-body">
          ${g.lead ? `<p class="ndl-guide-lead">${esc(g.lead)}</p>` : ''}
          ${g.sections.map((sec) => `
            <div class="ndl-guide-sec">
              <div class="ndl-guide-h">${esc(sec.heading)}</div>
              ${(sec.paragraphs || []).map((p) => `<p>${esc(p)}</p>`).join('')}
              ${(sec.items || []).length ? `<dl class="ndl-guide-dl">${sec.items.map((it) => `<dt>${esc(it.label)}</dt><dd>${esc(it.description)}</dd>`).join('')}</dl>` : ''}
              ${(sec.bullets || []).length ? `<ul class="ndl-guide-ul">${sec.bullets.map((b) => `<li>${esc(b)}</li>`).join('')}</ul>` : ''}
            </div>`).join('')}
          <a class="ndl-guide-page-link" href="./ndl_guide.html" target="_blank" rel="noopener noreferrer">NDL 검색·열람 안내 별도 페이지로 보기 →</a>
        </div>`
      : '<div class="ndl-guide-body"><p>일본 국립국회도서관(NDL) 비공개·송신 한정 자료는 원문 쪽 열람이 제한되어, 본문 검색에서 나오는 50~100자 OCR 발췌 조각을 이어 확인했다.</p><a class="ndl-guide-page-link" href="./ndl_guide.html" target="_blank" rel="noopener noreferrer">NDL 검색·열람 안내 별도 페이지로 보기 →</a></div>';
    return folded('일본 국립국회도서관(NDL) 검색·열람 안내', body, 'ndl-guide');
  }

  const buildingChips = (rows) => `<div class="chip-row">${rows.map((b) => `<button type="button" class="chip-btn" data-kind="building" data-id="${esc(b.id)}">${esc(shortName(b))}</button>`).join('')}</div>`;
  const reportBanner = (r, tag) => `<button type="button" class="rpt-link-banner" data-kind="report" data-id="${esc(r.id)}"><span class="rpt-link-tag">${tag}</span><strong>${esc(r.shortTitle)}</strong><span class="rpt-link-meta">자료 ${r.itemCount}건${r.plateCount ? ` · 도판 ${r.plateCount}장` : ''}${r.unverifiedCount ? ` · 모르는 것 ${r.unverifiedCount}가지` : ''}</span></button>`;

  function onlineAccessNoteHtml(c) {
    if (c.onlineAccess === 'metadata_only') {
      return `<div class="ndl-snippet-note"><strong>온라인 서지 공개 · 원문 미공개 사료</strong><p>${esc(c.institution)}에 사료 제목·생산자·생산일자·사료번호 등 서지 기록만 온라인 공개되어 있고 원문 스캔은 비공개다. 제목과 요약, 출처(${esc(c.source)})는 공개된 기록을 따랐다.</p></div>`;
    }
    if (c.onlineAccess === 'public') {
      return `<div class="ndl-snippet-note is-public"><strong>온라인 공개 사료</strong><p>${esc(c.institution)}에서 온라인으로 공개한 원문과 도판에서 제목, 내용, 출처(${esc(c.source)})를 확인했다.</p></div>`;
    }
    return '';
  }

  // 자료의 원문과 출처: 이야기·기록 상세와 인물 칸의 맨 아래에 같은 모양으로 놓는다
  function sourceHtml(c) {
    const isSnippet = c.excerptMode === 'ndl_snippet';
    const hasKo = Boolean(c.excerptKo);
    const facts = [
      ['출처', c.source], ['관리번호', c.ref], ['제공', c.institution], ['원문 확인', c.check],
      ['온라인 공개 여부', ONLINE_ACCESS_KO[c.onlineAccess] || ''],
      ['NDL 공개 범위', NDL_ACCESS_KO[c.ndlAccess] || ''],
      ['인용 성격', isSnippet ? 'NDL 본문 검색 OCR 발췌 조각 (전체 원문 아님)' : ''],
      ['해석', hasKo ? '한국어 자체번역 첨부' : ''],
      ['위치', [c.place, PRECISION_KO[c.precision]].filter(Boolean).join(' — ')],
      ['시대', eraText(c.eras)], ['이용 조건', c.rights],
    ].filter((f) => f[1]).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('');
    const koHtml = hasKo
      ? `<div class="excerpt-ko-box"><div class="excerpt-ko-head">해석 (자체번역)</div><p class="excerpt-ko-text">${esc(c.excerptKo)}</p><p class="excerpt-ko-note">다른 연구자의 이해를 돕기 위해 덧붙인 자체번역이다. 학술 인용은 위 원문을 기준으로 한다.</p></div>`
      : '';
    const excerptTextHtml = c.excerpt
      ? (isSnippet
        ? `<div class="ndl-snippet-excerpt"><div class="ndl-snippet-excerpt-tag">NDL 검색 발췌 조각 · 앞뒤·중간 누락 및 OCR 오인식 포함 가능</div><div class="ndl-snippet-gap">… 앞부분 생략·미확인 구간 있음 …</div><p class="detail-text">${esc(c.excerpt)}</p><div class="ndl-snippet-gap">… 뒷부분 생략·미확인 구간 있음 …</div></div>`
        : para(c.excerpt))
      : '';
    const excerptBody = (c.excerpt || hasKo)
      ? `${excerptTextHtml}${koHtml}`
      : '';
    const excerptTitle = isSnippet
      ? (hasKo ? 'NDL 본문 검색 발췌 조각 (전문 아님 · 자체번역 포함)' : 'NDL 본문 검색 발췌 조각 (전문 아님)')
      : c.onlineAccess === 'metadata_only'
        ? '공개된 아카이브 서지 기록'
        : (hasKo ? '원문에서 옮긴 글 · 해석(자체번역)' : '원문에서 옮긴 글');
    const linkLabel = ONLINE_ACCESS_LINK[c.onlineAccess] || NDL_LINK_LABEL[c.ndlAccess] || '원문 열기';
    return `${ndlSnippetNoteHtml(c)}
      ${folded(excerptTitle, excerptBody)}
      ${folded('그림·사진에 보이는 것', para(c.look))}
      ${folded('출처와 원문 확인', `<dl class="exc-insp-kv">${facts}</dl>`)}
      ${ndlGuideHtml(c)}
      ${(c.texts || []).map((t, i) => `<a class="btn-secondary detail-link" href="${esc(t)}" target="_blank" rel="noopener">저장해 둔 원문 글 열기${c.texts.length > 1 ? ` ${i + 1}` : ''}</a>`).join('')}
      ${originalsHtml(c.id)}
      ${linkHtml(c.url, linkLabel)}`;
  }

  // 그 사람이 나오는 이야기·기록과 보고서, 그 이야기·기록에 이어진 건물
  function personThings(p) {
    const refs = personRefs(p, api.people.links);
    const items = refs.contents.map((id) => contentById.get(id)).filter(Boolean);
    return {
      items,
      card: contentById.get(p.card) || null,
      reports: refs.reports.map((id) => reportById.get(id)).filter(Boolean),
      buildings: [...new Set(items.flatMap((c) => c.buildings))].map(api.buildingById).filter(Boolean),
    };
  }
  function personHtml(p) {
    const { items, card, reports: reps, buildings } = personThings(p);
    const zoneOnly = items.some((c) => c.buildings.length && c.precision !== 'building_exact');
    return `${personHeadHtml(p)}
      <a class="btn-secondary detail-link" href="./people.html?p=${encodeURIComponent(p.id)}">인물 관계도에서 약력과 이어진 사람 보기</a>
      ${buildings.length ? `<div class="sub-head">이어진 건물 <strong>${buildings.length}</strong></div>${buildingChips(buildings)}${zoneOnly ? '<p class="person-note">이 사람이 나오는 자료에 이어진 건물이다. 구역까지만 확인된 자료에는 그 구역의 건물을 이었다.</p>' : ''}` : ''}
      ${reps.length ? `<div class="sub-head">이 사람이 나오는 주제 연구 보고서 <strong>${reps.length}</strong></div>${reps.map((r) => reportBanner(r, '보고서 읽기')).join('')}` : ''}
      ${block('이 사람이 나오는 이야기·기록', items.filter((c) => c !== card), contentRow, 3, '건')}
      ${card ? sourceHtml(card) : ''}`;
  }

  // inReport 는 보고서 안에 펼칠 때 그 보고서의 id. 이미 읽고 있거나 돌아갈 단추가 있는 보고서는 아래 목록에서 뺀다.
  function contentHtml(c, inReport = null) {
    const linked = c.buildings.map(api.buildingById).filter(Boolean);
    const from = backToBuilding && !inReport ? api.buildingById(backToBuilding) : null;
    const relReports = (reportsByContent.get(c.id) || []).filter((r) => r.id !== (inReport || lastReportStep()?.id));
    const relInscs = inscriptionsByContent.get(c.id) || [];
    const imgs = (c.images || []).map((u) => `<button type="button" class="detail-img" data-zoom="${esc(u)}" title="크게 보기"><img src="${esc(u)}" alt="${esc(c.title)}" /></button>`).join('');
    const named = peopleByContent.get(c.id) || [];
    return `${from ? `<button type="button" class="link-btn" data-kind="building" data-id="${esc(from.id)}">← ${esc(shortName(from))}</button>` : ''}
      <div class="insp-title">${esc(c.title)}</div>
      ${c.original ? `<div class="detail-original">${esc(c.original)}</div>` : ''}
      <div class="detail-date">${esc(c.date)}${c.onlineAccess ? ` · ${esc(ONLINE_ACCESS_SHORT[c.onlineAccess])} · ${esc(c.institution)}` : ''}</div>
      ${named.length ? `<div class="sub-head">이 자료에 나오는 사람</div><div class="chip-row">${named.map((p) => `<button type="button" class="chip-btn" data-kind="person" data-id="${esc(p.id)}">${esc(p.name)}</button>`).join('')}</div>` : ''}
      ${relReports.map((r) => reportBanner(r, `이 자료가 나오는 ${inReport ? '다른 ' : ''}보고서 읽기`)).join('')}
      ${c.reality === 'fiction' ? '<div class="fiction-note">소설·영화의 허구다.</div>' : ''}
      ${onlineAccessNoteHtml(c)}
      ${imgs}
      ${para(c.summary)}
      ${fieldsOf(c).length && !inReport ? `<div class="sub-head">분야</div><div class="chip-row">${fieldsOf(c).map((n) => `<button type="button" class="chip-btn" data-field="${n}" title="이 분야의 자료를 모두 봅니다">${esc(dict.fields[n])}</button>`).join('')}</div>` : ''}
      ${linked.length
    ? `<div class="sub-head">이어진 건물</div>${buildingChips(linked)}`
    : '<div class="detail-original">지도에 이어진 건물이 없는 자료다.</div>'}
      ${relInscs.length
    ? `<div class="sub-head">관련 실물 표기·인장</div><div class="chip-row">${relInscs.map((x) => `<button type="button" class="chip-btn" data-kind="inscription" data-id="${esc(x.id)}">${esc(x.id)} · ${esc(x.inscription.slice(0, 22))}${x.inscription.length > 22 ? '…' : ''}</button>`).join('')}</div>`
    : ''}
      ${sourceHtml(c)}`;
  }

  function inscriptionHtml(x) {
    const linked = (x.buildings || []).map(api.buildingById).filter(Boolean);
    const from = backToBuilding ? api.buildingById(backToBuilding) : null;
    const relItems = (x.relatedIds || []).map((rid) => inscriptionById.get(rid)).filter(Boolean);
    const linkedContent = x.contentId ? contentById.get(x.contentId) : null;
    const typeLabel = x.kind === 'visual'
      ? [INSC_MEDIA_KO[x.mediaType] || x.mediaType, x.scriptStyle].filter(Boolean).join(' · ')
      : (x.docType || '원문 텍스트');
    const imagesHtml = x.kind === 'visual'
      ? `${x.detailImage ? `<div class="detail-img-wrap"><div class="detail-img-cap">글자 부분 (누르면 크게 보기)</div><button type="button" class="detail-img" data-zoom="${esc(x.detailImage)}" title="글자 부분 크게 보기"><img src="${esc(x.detailImage)}" alt="${esc(x.title)} 글자 부분" /></button></div>` : ''}
         ${x.fullImage ? `<div class="detail-img-wrap"><div class="detail-img-cap">전체 원판 (누르면 크게 보기)</div><button type="button" class="detail-img" data-zoom="${esc(x.fullImage)}" title="전체 원판 크게 보기"><img src="${esc(x.fullImage)}" alt="${esc(x.title)} 전체 원판" /></button></div>` : ''}`
      : '';
    const facts = [
      ['항목 번호', x.id],
      ['구분', `${INSC_SCOPE_KO[x.scope] || x.scope} · ${INSC_KIND_KO[x.kind] || x.kind}`],
      ['테마', x.theme],
      ['매체·서체', typeLabel],
      ['표기 위치', x.location],
      ['출처', x.source],
      ['소장처', x.institution],
      ['관리번호', x.catalogId],
      ['위치', [x.place, PRECISION_KO[x.precision]].filter(Boolean).join(' — ')],
      ['시대', eraText(x.eras)],
      ['이용 조건', x.rights],
    ].filter((f) => f[1]).map(([k, v]) => `<dt>${k}</dt><dd>${esc(v)}</dd>`).join('');

    return `${from ? `<button type="button" class="link-btn" data-kind="building" data-id="${esc(from.id)}">← ${esc(shortName(from))}</button>` : ''}
      <div class="insp-title">${esc(x.title)}</div>
      <div class="detail-date">${esc(x.date)} · ${esc(x.theme)}${typeLabel ? ` · ${esc(typeLabel)}` : ''}</div>
      <div class="insc-quote-box">
        <div class="insc-quote-label">${x.kind === 'visual' ? '적힌 글자' : '원문 표기'}</div>
        <div class="insc-quote-text">${esc(x.inscription)}</div>
      </div>
      ${imagesHtml}
      ${para(x.story)}
      ${linked.length
    ? `<div class="sub-head">이어진 건물</div><div class="chip-row">${linked.map((b) => `<button type="button" class="chip-btn" data-kind="building" data-id="${esc(b.id)}">${esc(shortName(b))}</button>`).join('')}</div>`
    : ''}
      ${linkedContent
    ? `<div class="sub-head">연계 이야기·기록</div><button type="button" class="chip-btn" data-kind="content" data-id="${esc(linkedContent.id)}">${esc(contentTitle(linkedContent))}</button>`
    : ''}
      ${relItems.length
    ? `<div class="sub-head">비교·관련 표기</div><div class="chip-row">${relItems.map((r) => `<button type="button" class="chip-btn" data-kind="inscription" data-id="${esc(r.id)}">${esc(r.id)} · ${esc(r.date)}</button>`).join('')}</div>`
    : ''}
      ${x.kind === 'visual' ? folded('글자가 적힌 모습', para(x.readingNote)) : folded('원문 발췌', para(x.excerpt))}
      ${folded('출처와 이용 조건', `<dl class="exc-insp-kv">${facts}</dl>`)}
      ${linkHtml(x.url)}`;
  }

  function openContent(id, opts = {}) {
    const c = contentById.get(id);
    if (!c) return;
    if (c.presetId) { openPhoto(c.presetId); return; }
    if (personByCard.has(id)) { openPerson(personByCard.get(id).id); return; }
    backToBuilding = opts.from || null;
    api.leavePhoto();
    const era = contentEraFor(c, state.era, (item, e) => item.buildings.some((b) => api.buildingById(b)?.eras.includes(e)), api.eraOfYear);
    if (era !== null && era !== state.era) api.setEra(era);
    const sub = contentSubYear(c, state.era);
    if (sub && sub !== state.subYear) api.setSubYear(sub);
    api.focusContent(c);
    visit('content', c.id);
    $('insp-title-heading').textContent = CATEGORY_KO[c.category];
    $('insp-badge').textContent = REGION_KO[c.region];
    $('inspector-body').innerHTML = contentHtml(c);
    openDrawer('detail');
    render();
  }
  // 인물 칸: 그 사람이 활동한 해가 드는 시대 가운데 이어진 건물이 서 있는 때로 옮겨 연다
  function openPerson(id) {
    const p = personById.get(id);
    if (!p) return;
    const { items, buildings } = personThings(p);
    const years = [...(p.spans || []), ...(p.points || []).map((x) => [x[0], x[0]])].sort((a, b) => a[0] - b[0]);
    const own = new Set(years.flatMap(([from, to]) => {
      const out = [];
      for (let y = Math.floor(from); y <= Math.floor(to); y++) out.push(api.eraOfYear(y));
      return out;
    }));
    const cited = [...new Set(items.flatMap((c) => c.eras))].sort((a, b) => a - b);
    const both = cited.filter((e) => own.has(e));
    const when = { eras: both.length ? both : cited, date: years.map(([from]) => Math.floor(from)).join(' ') };
    api.leavePhoto();
    const era = contentEraFor(when, state.era, (_p, e) => buildings.some((b) => b.eras.includes(e)), api.eraOfYear);
    if (era !== null && era !== state.era) {
      api.setEra(era);
      const sub = contentSubYear(when, era);
      if (sub && sub !== state.subYear) api.setSubYear(sub);
    }
    api.focusContent({ personId: p.id, buildings: buildings.map((b) => b.id) });
    visit('person', p.id);
    $('insp-title-heading').textContent = CATEGORY_KO.real_figure;
    $('insp-badge').textContent = '이야기·기록';
    $('inspector-body').innerHTML = personHtml(p);
    openDrawer('detail');
    render();
  }
  function openInscription(id, opts = {}) {
    const x = inscriptionById.get(id);
    if (!x) return;
    backToBuilding = opts.from || null;
    api.leavePhoto();
    const era = contentEraFor(x, state.era, (item, e) => (item.buildings || []).some((b) => api.buildingById(b)?.eras.includes(e)), api.eraOfYear);
    if (era !== null && era !== state.era) api.setEra(era);
    const sub = contentSubYear(x, state.era);
    if (sub && sub !== state.subYear) api.setSubYear(sub);
    api.focusInscription?.(x);
    visit('inscription', x.id);
    $('insp-title-heading').textContent = x.kind === 'visual' ? '실물 표기·인장' : '원문 표기';
    $('insp-badge').textContent = x.scope === 'direct_daehan' ? '대한의원 표기' : '전환 비교';
    $('inspector-body').innerHTML = inscriptionHtml(x);
    openDrawer('detail');
    render();
  }
  function openPhoto(id) {
    if (state.drawer === 'detail' || (state.drawer && window.innerWidth < 1300)) openDrawer(null);
    if (window.innerWidth < 1300 && isListOpen()) closeList();
    api.activatePhoto(id);
    render();
  }
  function presetContentHtml(p) {
    const m = mergedByPreset.get(p.id);
    return `<div class="insp-title">${esc(p.title)}</div>
      <div class="detail-date">${esc(api.presetYearFull(p))}</div>
      ${para(m?.summary)}
      ${para((p.visibleLandmarks || []).length ? `보이는 것: ${p.visibleLandmarks.join(' · ')}` : '')}
      ${m ? originalsHtml(m.id) : ''}
      ${linkHtml(m?.url)}`;
  }

  function setReportTab(tabName) {
    document.querySelectorAll('.rpt-tab').forEach((b) => {
      const on = b.dataset.rptTab === tabName;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', String(on));
    });
    for (const k of ['body', 'items', 'plates', 'unverified']) {
      $(`rpt-pane-${k}`)?.classList.toggle('hidden', k !== tabName);
    }
    if ($('rpt-scroll')) $('rpt-scroll').scrollTop = 0;
    reportTab = tabName;
    markCites();
  }

  // 번호나 자료를 누르면 보고서를 닫지 않고 옆에 그 자료를 펼친다
  function markCites() {
    for (const el of $('rpt-scroll').querySelectorAll('[data-kind="content"]')) el.classList.toggle('active', el.dataset.id === sourceId);
  }
  function openSource(id) {
    const c = contentById.get(id);
    if (!c) return;
    sourceId = c.id;
    const cite = [...$('rpt-pane-body').querySelectorAll('.rpt-cite')].find((el) => el.dataset.id === c.id);
    $('rpt-source-label').textContent = cite ? `근거 자료 ${cite.textContent}` : '함께 볼 자료';
    const person = personByCard.get(c.id);
    $('rpt-source-body').innerHTML = person ? personHtml(person) : contentHtml(c, activeReportId);
    $('rpt-source-body').scrollTop = 0;
    const onMap = c.presetId || c.buildings.some((b) => api.buildingById(b));
    $('btn-rpt-source-map').classList.toggle('hidden', !onMap);
    $('btn-rpt-source-map').textContent = c.presetId ? '옛 사진 화면으로 보기' : '지도에서 보기';
    $('rpt-source').classList.remove('hidden');
    $('rpt-sheet').classList.add('with-source');
    markCites();
  }
  function closeSource() {
    sourceId = null;
    $('rpt-source').classList.add('hidden');
    $('rpt-sheet').classList.remove('with-source');
    markCites();
  }

  // 보고서에서 다른 화면으로 나갈 때 읽던 곳을 적어 둔다
  function leaveReport() {
    visit('report', activeReportId, { tab: reportTab, scroll: $('rpt-scroll').scrollTop, source: sourceId });
    hideReport();
  }
  function hideReport() {
    activeReportId = null;
    $('report-reader')?.classList.add('hidden');
    touchAddress();
  }
  // 닫으면 보고서를 열기 전에 보던 화면이 나온다
  function closeReport() {
    hideReport();
    const wasTrail = trail[trail.length - 1]?.kind === 'report';
    while (trail[trail.length - 1]?.kind === 'report') trail.pop();
    if (wasTrail && trail.length) reopen(trail[trail.length - 1]);
    syncBack();
    render();
  }

  function openReport(id, tabName = 'body', view = null) {
    const r = reportById.get(id);
    if (!r) return;
    activeReportId = r.id;
    const top = trail[trail.length - 1];
    $('btn-rpt-back').classList.toggle('hidden', !(top?.kind === 'report' && top.id !== r.id));
    $('rpt-eyebrow').textContent = `주제 연구 보고서 · ${r.period}`;
    $('rpt-title').textContent = r.title;
    const bldgs = (r.buildings || []).map(api.buildingById).filter(Boolean);
    $('rpt-meta').innerHTML = `
      <span class="rpt-stat">근거 자료 <strong>${r.itemCount}건</strong></span>
      <span class="rpt-stat">도판 <strong>${r.plateCount}장</strong></span>
      <span class="rpt-stat">아직 모르는 것 <strong>${r.unverifiedCount}가지</strong></span>
      ${bldgs.length ? `<span class="rpt-bldg-chips">${bldgs.slice(0, 5).map((b) => `<button type="button" class="chip-btn" data-kind="building" data-id="${esc(b.id)}">${esc(shortName(b))}</button>`).join('')}</span>` : ''}
    `;
    $('tab-rpt-items').textContent = `근거 자료 (${r.itemCount})`;
    $('tab-rpt-plates').textContent = `도판 모아보기 (${r.plateCount})`;
    $('tab-rpt-plates').classList.toggle('hidden', r.plateCount === 0);
    $('tab-rpt-unverified').textContent = `아직 모르는 것 (${r.unverifiedCount})`;
    $('tab-rpt-unverified').classList.toggle('hidden', r.unverifiedCount === 0);

    $('rpt-pane-body').innerHTML = `<div class="rpt-lead">${esc(r.summary)}</div>${r.bodyHtml}`;

    const items = (r.itemIds || []).map((cid) => contentById.get(cid)).filter(Boolean);
    const related = (r.relatedIds || []).map((cid) => contentById.get(cid)).filter(Boolean);
    $('rpt-pane-items').innerHTML = items.length
      ? `<p class="rpt-pane-hint">항목을 누르면 보고서 옆에 자료의 내용과 원문 도판이 펼쳐집니다.</p>
         <div class="rpt-items-list">${items.map((c) => `
          <button type="button" class="rpt-item-card" data-kind="content" data-id="${esc(c.id)}">
            ${c.images?.[0] ? `<img class="res-thumb" src="${esc(c.images[0])}" alt="" loading="lazy" />` : (c.onlineAccess === 'metadata_only' ? '<span class="insc-kind-dot is-meta-only">서지 기록</span>' : '')}
            <span class="res-body">
              <span class="rpt-item-title">${esc(contentTitle(c))}</span>
              <span class="res-meta">${esc(c.date)}${c.onlineAccess ? ` · ${esc(ONLINE_ACCESS_SHORT[c.onlineAccess])}` : ''}${c.ref ? ` · ${esc(c.ref)}` : ''} · ${esc(c.institution)}</span>
              <span class="rpt-item-sum">${esc(contentSummary(c))}</span>
            </span>
          </button>`).join('')}</div>${related.length ? `<h3 class="rpt-related-head">함께 볼 자료</h3><div class="chip-row">${related.map((c) => `<button type="button" class="chip-btn" data-kind="content" data-id="${esc(c.id)}">${esc(contentTitle(c))}</button>`).join('')}</div>` : ''}`
      : '<p class="empty-hint">연결된 개별 자료가 없습니다.</p>';

    $('rpt-pane-plates').innerHTML = (r.plates || []).length
      ? `<p class="rpt-pane-hint">도판을 누르면 원본 크기로 확대됩니다.</p>
         <div class="rpt-plates-grid">${r.plates.map((p) => `
          <figure class="rpt-plate-card">
            <button type="button" class="detail-img" data-zoom="${esc(p.url)}" title="크게 보기"><img src="${esc(p.url)}" alt="${esc(p.title)}" loading="lazy" /></button>
            <figcaption>
              <button type="button" class="link-btn" data-kind="content" data-id="${esc(p.itemId)}">${esc(p.title)}</button>
              <span>${esc(p.date)}</span>
            </figcaption>
          </figure>`).join('')}</div>`
      : '<p class="empty-hint">수록된 도판이 없습니다.</p>';

    $('rpt-pane-unverified').innerHTML = (r.unverified || []).length
      ? `<p class="rpt-pane-hint">자료에서 답을 찾지 못한 물음이다.</p>
         <div class="rpt-unv-list">${r.unverified.map((u) => `
          <div class="rpt-unv-card">
            <div class="rpt-unv-head"><span class="rpt-unv-badge">${esc(u.status || '미확인')}</span><strong>${esc(u.title)}</strong></div>
            ${u.ref ? `<div class="rpt-unv-ref">${esc(u.ref)}</div>` : ''}
            ${u.note ? `<p class="rpt-unv-note">${esc(u.note)}</p>` : ''}
            ${/^https?:\/\//.test(u.url || '') ? `<a class="link-btn" href="${esc(u.url)}" target="_blank" rel="noopener noreferrer">관련 목록 열기 ↗</a>` : ''}
          </div>`).join('')}</div>`
      : '<p class="empty-hint">확인하지 못한 항목이 없습니다.</p>';

    setReportTab(tabName);
    $('report-reader').classList.remove('hidden');
    if (view?.source) openSource(view.source);
    else closeSource();
    if (view?.scroll) $('rpt-scroll').scrollTop = view.scroll;
    render();
    touchAddress();
  }

  function onPick(e) {
    const moreBtn = e.target.closest('[data-more-list]');
    if (moreBtn) {
      const listId = moreBtn.dataset.moreList;
      const cur = listLimits.get(listId) || PAGE_STEP;
      listLimits.set(listId, moreBtn.dataset.moreAll ? Infinity : cur + PAGE_STEP);
      render();
      return;
    }
    const zoom = e.target.closest('[data-zoom]');
    if (zoom) {
      $('lightbox-img').src = zoom.dataset.zoom;
      $('lightbox').classList.remove('zoomed');
      $('lightbox').classList.remove('hidden');
      return;
    }
    const fieldBtn = e.target.closest('[data-field]');
    if (fieldBtn) { setField(fieldBtn.dataset.field); return; }
    const nameBtn = e.target.closest('[data-name-query]');
    if (nameBtn) { $('inp-bldg-search').value = nameBtn.dataset.nameQuery; state.searchQuery = nameBtn.dataset.nameQuery; exactOnly = false; render(); return; }
    if (e.target.closest('[data-name-exact]')) { exactOnly = !exactOnly; render(); return; }
    const go = e.target.closest('[data-go-tab]');
    if (go) {
      if (go.dataset.goTab === 'reports') {
        contentMode = 'reports';
        api.setTab('contents');
      } else {
        if (go.dataset.goTab === 'contents') contentMode = 'items';
        api.setTab(go.dataset.goTab);
      }
      return;
    }
    const el = e.target.closest('[data-kind]');
    if (!el) return;
    const { kind, id } = el.dataset;
    if (activeReportId && el.closest('#report-reader')) {
      if (kind === 'content') {
        openSource(id);
        el.scrollIntoView({ block: 'nearest' });
        return;
      }
      leaveReport();
    }
    const fromBuilding = el.closest('#inspector-body') && !state.selectedContentId && !state.selectedInscriptionId ? state.selectedId : null;
    if (kind === 'zone') keepLayer();
    OPENERS[kind](id, kind === 'report' ? null : { from: fromBuilding });
  }

  function closeDetail() {
    if (state.drawer === 'detail') {
      trail = [];
      syncBack();
      api.clearSelection();
    }
    openDrawer(null);
    touchAddress();
  }

  function populateInscriptionFilters() {
    const themeSel = $('sel-insc-theme');
    if (themeSel && inscriptionThemes.length) {
      const counts = new Map();
      for (const x of inscriptions) counts.set(x.themeId, (counts.get(x.themeId) || 0) + 1);
      themeSel.innerHTML = `<option value="all">모든 테마 (${inscriptions.length})</option>`
        + inscriptionThemes.map((t) => `<option value="${esc(t.id)}">${esc(t.label)} (${counts.get(t.id) || 0})</option>`).join('');
    }
    const kindSel = $('sel-insc-kind');
    if (kindSel && inscriptions.length) {
      const visN = inscriptions.filter((x) => x.kind === 'visual').length;
      const txtN = inscriptions.filter((x) => x.kind === 'text').length;
      const optV = kindSel.querySelector('option[value="visual"]');
      const optT = kindSel.querySelector('option[value="text"]');
      if (optV) optV.textContent = `실물 도판 (${visN})`;
      if (optT) optT.textContent = `원문 텍스트 (${txtN})`;
    }
  }

  function wire() {
    populateInscriptionFilters();
    if ($('sel-content-field')) {
      $('sel-content-field').innerHTML = '<option value="all">모든 분야</option>' + dict.fieldGroups.map((g) => `<optgroup label="${esc(g.name)}">${g.fields.map((n) => `<option value="${n}">${esc(dict.fields[n])}</option>`).join('')}</optgroup>`).join('');
      $('sel-content-field').addEventListener('change', render);
    }
    const inp = $('inp-bldg-search');
    let scopeChosen = false;
    const setScope = (scope) => { state.searchScope = scope; scopeChosen = true; render(); };
    inp.addEventListener('input', () => {
      state.searchQuery = inp.value;
      exactOnly = false;
      // 낱말을 넣으면 모든 시대에서 찾고, 지우면 지금 시대 목록으로 돌아간다. 사용자가 고른 범위는 바꾸지 않는다.
      if (!scopeChosen) state.searchScope = hasQuery() ? 'all' : 'era';
      if (hasQuery() && !isListOpen()) openList('all');
      else render();
    });
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') openList(); });
    $('btn-open-list').addEventListener('click', () => (isListOpen() ? closeList() : openList()));
    $('btn-close-list').addEventListener('click', closeList);
    for (const t of TABS) $(`tab-idx-${t}`)?.addEventListener('click', () => api.setTab(t));
    $('btn-scope-era').addEventListener('click', () => setScope('era'));
    $('btn-scope-all').addEventListener('click', () => setScope('all'));
    $('sel-content-cat')?.addEventListener('change', render);
    $('sel-content-region')?.addEventListener('change', render);
    $('btn-content-mode-reports')?.addEventListener('click', () => { contentMode = 'reports'; render(); });
    $('btn-content-mode-items')?.addEventListener('click', () => { contentMode = 'items'; render(); });
    $('sel-insc-scope')?.addEventListener('change', render);
    $('sel-insc-kind')?.addEventListener('change', render);
    $('sel-insc-theme')?.addEventListener('change', render);
    $('sel-list-sort')?.addEventListener('change', (e) => { listSort = e.target.value; render(); });
    $('btn-list-csv')?.addEventListener('click', downloadList);
    $('btn-copy-link')?.addEventListener('click', copyAddress);
    $('btn-rpt-copy-link')?.addEventListener('click', copyAddress);
    $('btn-rpt-print')?.addEventListener('click', () => window.print());
    window.addEventListener('popstate', applyAddress);
    window.addEventListener('hashchange', applyAddress);
    window.addEventListener('pointerup', touchAddress);
    // 글자 칸 밖에서 / 를 누르면 검색 칸으로 간다
    window.addEventListener('keydown', (e) => {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey) return;
      const t = e.target;
      if (t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return;
      e.preventDefault();
      inp.focus();
      inp.select();
    });
    $('chk-photos-onmap').addEventListener('change', (e) => { keepLayer(); api.setPhotoMarkers(e.target.checked); });
    $('btn-toggle-excavation').addEventListener('click', keepLayer);
    $('panel-left').addEventListener('click', onPick);
    $('era-summary').addEventListener('click', (e) => {
      const clk = e.target.closest('[data-toggle-clock-vis]');
      if (clk) {
        api.toggleClockVisibility?.();
        return;
      }
      const b = e.target.closest('[data-go-tab]');
      if (!b) return;
      if (b.dataset.goTab === 'reports') {
        contentMode = 'reports';
        openList('contents');
      } else {
        if (b.dataset.goTab === 'contents') contentMode = 'items';
        openList(b.dataset.goTab);
      }
    });
    $('btn-rpt-close')?.addEventListener('click', closeReport);
    $('btn-rpt-back').addEventListener('click', returnToReport);
    $('btn-return-report').addEventListener('click', returnToReport);
    $('btn-rpt-source-close').addEventListener('click', closeSource);
    $('btn-rpt-source-map').addEventListener('click', () => {
      const id = sourceId;
      leaveReport();
      OPENERS.content(id);
    });
    $('report-reader')?.addEventListener('click', (e) => {
      if (e.target === $('report-reader')) { closeReport(); return; }
      const tabBtn = e.target.closest('[data-rpt-tab]');
      if (tabBtn) { setReportTab(tabBtn.dataset.rptTab); return; }
      onPick(e);
    });
    $('btn-home').addEventListener('click', home);
    $('map-usage').addEventListener('click', (e) => { const tr = e.target.closest('tr[data-map]'); if (tr) api.setMapLayer(tr.dataset.map); });
    $('page-version').addEventListener('click', () => openDrawer('help'));
    renderMapUsage();
    $('btn-detail-back').addEventListener('click', back);
    // 사진을 닫으면 사진을 열기 전에 보던 건물·이야기로 돌아간다
    $('btn-pcb-close').addEventListener('click', () => { if (trail[trail.length - 1]?.kind === 'photo') back(); });
    $('inspector-body').addEventListener('click', onPick);
    document.querySelectorAll('[data-drawer]').forEach((b) => {
      b.addEventListener('click', () => openDrawer(state.drawer === b.dataset.drawer ? null : b.dataset.drawer));
    });
    document.querySelectorAll('[data-close-drawer]').forEach((b) => b.addEventListener('click', closeDetail));
    $('btn-pcb-info').addEventListener('click', () => openDrawer(state.drawer === 'photo' ? null : 'photo'));
    // 그림을 누르면 원래 크기와 화면에 맞춘 크기를 오가고, 그림 밖을 누르면 닫는다
    $('lightbox').addEventListener('click', (e) => {
      if (e.target === $('lightbox-img')) $('lightbox').classList.toggle('zoomed');
      else $('lightbox').classList.add('hidden');
    });
    window.addEventListener('keydown', (e) => {
      if (e.key !== 'Escape') return;
      if (!$('lightbox').classList.contains('hidden')) {
        $('lightbox').classList.add('hidden');
        e.stopImmediatePropagation();
      } else if ($('report-reader') && !$('report-reader').classList.contains('hidden')) {
        if (sourceId) closeSource();
        else closeReport();
        e.stopImmediatePropagation();
      } else if (state.photoOverlayActive || state.activePresetId) {
        if (trail[trail.length - 1]?.kind === 'photo') { e.stopImmediatePropagation(); back(); }
      } else if (state.drawer === 'detail' && trail.length > 1) back();
      else if (state.drawer) closeDetail();
      else if (isListOpen()) closeList();
    }, true);
    if (contents.length || inscriptions.length || reports.length) {
      const parts = [];
      if (reports.length) parts.push(`주제 연구 보고서 ${reports.length}편`);
      if (contents.length) parts.push(`수집한 이야기와 기록 ${contents.length}건(그 가운데 ${mergedByPreset.size}건은 옛 사진 항목에 합침)`);
      if (inscriptions.length) {
        const visN = inscriptions.filter((x) => x.kind === 'visual').length;
        const txtN = inscriptions.filter((x) => x.kind === 'text').length;
        parts.push(`대한의원 실물 표기·인장 ${inscriptions.length}건(실물 도판 ${visN}건·원문 텍스트 ${txtN}건)`);
      }
      $('help-contents-summary').textContent = `${parts.join(', ')}을 함께 찾습니다.`;
    }
  }

  return {
    wire, render, renderSummary, renderMapUsage, applyAddress, addressFor, visit, back, home, onTab, openList, closeList, openDrawer, openContent, openPerson, openInscription, openReport, closeReport, openPhoto, relatedHtml, presetContentHtml,
    findContents, findReports, findInscriptions, findBuildings, findPhotos, findZones,
  };
}
