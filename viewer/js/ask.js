// 「문장으로 묻기」: 물음을 중계 서버로 보내고, 클로드가 부르는 도구를 브라우저 안에서 실행해 돌려주고, 답을 자료와 추론으로 나누어 보인다.
// API 키와 지시문, 모델, 상한은 중계 서버(relay/ask)에만 있다. 서버가 멈추면 이 칸만 멈춘다.
import { createAskTools } from './ask_tools.js';
import { splitAnswer, NOT_FOUND } from './ask_split.js';

const RELAY = 'https://srv1578598.hstgr.cloud/daehan-ask';
const PASS_KEY = 'daehan-ask-pass';
const SIDE = 1600; // 보내는 그림의 긴 변

async function loadImage(url) {
  const img = new Image();
  img.src = url;
  await img.decode();
  return img;
}

// 그림을 열거나 한 구역을 잘라 키워 JPEG 로 만든다. 구역은 그림의 왼쪽 위가 (0, 0), 오른쪽 아래가 (1, 1)인 비율이다
async function drawImage(url, area) {
  const img = await loadImage(url);
  const [W, H] = [img.naturalWidth, img.naturalHeight];
  let [x, y, w, h] = [0, 0, W, H];
  if (area) {
    const v = ['left', 'top', 'right', 'bottom'].map((k) => Math.min(1, Math.max(0, Number(area[k]))));
    if (v.some(Number.isNaN) || v[2] - v[0] < 0.02 || v[3] - v[1] < 0.02) throw new Error('구역은 0에서 1 사이의 비율로, left < right 이고 top < bottom 이어야 합니다.');
    [x, y, w, h] = [v[0] * W, v[1] * H, (v[2] - v[0]) * W, (v[3] - v[1]) * H];
  }
  const long = Math.max(w, h);
  const k = area ? Math.min(SIDE / long, 4) : Math.min(1, SIDE / long);
  const cv = document.createElement('canvas');
  cv.width = Math.max(1, Math.round(w * k));
  cv.height = Math.max(1, Math.round(h * k));
  const g = cv.getContext('2d');
  g.imageSmoothingQuality = 'high';
  g.fillStyle = '#fff';
  g.fillRect(0, 0, cv.width, cv.height);
  g.drawImage(img, x, y, w, h, 0, 0, cv.width, cv.height);
  return { data: cv.toDataURL('image/jpeg', 0.88).split(',')[1], width: W, height: H };
}

export function wireAsk({ data, escapeHtml: esc }) {
  const $ = (id) => document.getElementById(id);
  const tools = createAskTools(data);
  const out = $('ask-out');
  let busy = false;

  const store = { get: () => { try { return localStorage.getItem(PASS_KEY) || ''; } catch (_) { return ''; } }, set: (v) => { try { if (v) localStorage.setItem(PASS_KEY, v); else localStorage.removeItem(PASS_KEY); } catch (_) { /* 저장하지 못하면 물을 때마다 넣는다 */ } } };
  const showForm = (on) => $('ask-form').classList.toggle('hidden', !on);
  const showPass = (on) => $('ask-pass').classList.toggle('hidden', !on);
  showPass(!store.get());

  async function post(path, body, pass) {
    let res;
    try {
      res = await fetch(`${RELAY}${path}`, { method: 'POST', headers: { 'content-type': 'application/json', authorization: `Bearer ${encodeURIComponent(pass)}` }, body: JSON.stringify(body) });
    } catch (_) {
      throw new Error('중계 서버에 닿지 못했습니다. 낱말로 찾기는 그대로 쓸 수 있습니다.');
    }
    const json = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(json.error || `중계 서버가 ${res.status}번 오류로 답했습니다.`), { status: res.status });
    return json;
  }

  // 도구 1개를 실행한다. log 는 화면에 적는 글이다
  async function run(call, seen) {
    const input = call.input || {};
    if (call.name === 'find') {
      const r = tools.search(input);
      return { log: `찾음: ${(input.words || []).join(', ')} (${r.count}건)`, blocks: [{ kind: 'text', text: r.text }] };
    }
    if (call.name === 'open') {
      const r = tools.open(input);
      for (const h of r.opened) seen.refs.add(h.ref);
      return { log: `읽음: ${r.opened.map((h) => h.title).join(' / ') || '없는 자료 번호'}`, blocks: r.blocks };
    }
    if (call.name === 'related') {
      const r = tools.related(input);
      return { log: `이어진 자료를 봄: ${input.name}`, blocks: [{ kind: 'text', text: r.text }] };
    }
    if (call.name === 'view_image') {
      const h = tools.find(input.ref);
      const n = Number(input.n) || 1;
      const url = h?.images[n - 1];
      if (!url) throw new Error('그 번호의 그림이 없습니다.');
      const img = await drawImage(url, input.area);
      seen.images.set(`${h.ref} ${n}`, { url, hit: h });
      return { log: `그림을 ${input.area ? '키워 ' : ''}봄: ${h.title}`, blocks: [{ kind: 'text', text: `${h.ref}의 그림 ${n} (${img.width}×${img.height}${input.area ? ', 요청한 구역을 키움' : ''})` }, { kind: 'image', data: img.data }] };
    }
    throw new Error('없는 도구입니다.');
  }

  const openBtn = (h) => `<button type="button" class="link-btn" data-kind="${esc(h.kind)}" data-id="${esc(h.id)}">${esc(h.title)}</button>`;
  const quoteHtml = (q) => `<div class="ask-src"><div class="ask-src-head"><strong>${esc(q.label)}</strong>${q.note ? ` · ${esc(q.note)}` : ''}</div><p>${q.texts.map(esc).join(' ')}</p>${openBtn(q)}${q.about.length ? `<div class="ask-src-date">${q.about.map(esc).join('<br />')}</div>` : ''}</div>`;
  const figHtml = (im) => `<figure class="ask-fig"><img src="${esc(im.url)}" alt="${esc(im.hit.title)}" loading="lazy" data-zoom="${esc(im.url)}" /><figcaption>${openBtn(im.hit)}</figcaption></figure>`;

  // 답을 자료와 추론으로 나눈다. 인용이 붙은 문장도 아래에 보일 글과 한 번 더 견주어, 글에 없는 말이 든 문장은 추론으로 옮긴다
  async function divide(r, pass) {
    const a = splitAnswer(r.content);
    const cited = a.facts.map((f) => ({ ...f, quotes: f.cites.map(tools.quote).filter(Boolean) }));
    a.facts = cited.filter((f) => f.quotes.length);
    a.inferences.push(...cited.filter((f) => !f.quotes.length));
    if (!r.check) return a;
    $('ask-wait').textContent = '답의 문장을 자료의 글과 견주고 있습니다.';
    let results = null;
    try {
      ({ results } = await post('/check', { id: r.id, items: a.facts.map((f) => ({ sentence: f.text, texts: f.quotes.flatMap((q) => [`제목: ${q.title}`, ...q.texts, ...q.about]) })) }, pass));
    } catch (_) { /* 견주지 못한 것으로 본다 */ }
    if (!results) { a.unchecked = true; return a; }
    const missing = new Map(results.map((x) => [x.n, x.missing]));
    const keep = [];
    a.facts.forEach((f, n) => {
      const m = missing.get(n);
      if (m && !m.length) keep.push(f); else a.inferences.push({ ...f, missing: m || [] });
    });
    a.facts = keep;
    return a;
  }

  function answerHtml(r, a, seen) {
    const { facts } = a;
    // 같은 그림을 보고 쓴 문장이 이어지면 한 묶음으로 두고, 읽어 내려가는 동안 그림이 묶음 위에 붙어 있게 한다
    const groups = [];
    for (const f of a.inferences) {
      const refs = [...new Set([...f.cites.map((c) => c.source.slice(0, c.source.lastIndexOf('/'))), ...f.refs])].filter((x) => seen.refs.has(tools.find(x)?.ref)).map(tools.find);
      const uniq = [...new Map(refs.map((h) => [h.ref, h])).values()];
      const figs = [...new Map(f.images.map((i) => `${tools.find(i.ref)?.ref} ${i.n}`).filter((k) => seen.images.has(k)).map((k) => [k, seen.images.get(k)])).values()];
      const key = figs.map((x) => x.url).join('|');
      if (!key || groups[groups.length - 1]?.key !== key) groups.push({ key, figs, rows: [] });
      groups[groups.length - 1].rows.push(`<p>${esc(f.text)}</p>${f.missing ? `<div class="ask-used">인용한 글에 없는 말이 있어 추론으로 옮겼습니다${f.missing.length ? `: ${f.missing.map((x) => `「${esc(x)}」`).join(' ')}` : ''}</div>` : ''}${uniq.length ? `<div class="ask-used">쓴 자료${uniq.map(openBtn).join('')}</div>` : ''}`);
    }
    // 같은 글을 근거로 든 문장은 한데 묶고 글은 1번만 놓는다
    const factGroups = new Map();
    for (const f of facts) {
      const key = f.cites.map((c) => `${c.source}[${c.start}:${c.end}]`).sort().join('|');
      if (!factGroups.has(key)) factGroups.set(key, { quotes: f.quotes, texts: [] });
      factGroups.get(key).texts.push(f.text);
    }
    const factHtml = (g) => `<li>${g.texts.map((t) => `<p>${esc(t)}</p>`).join('')}${g.quotes.map(quoteHtml).join('')}</li>`;
    const inferHtml = (g) => `<li>${g.figs.length ? `<div class="ask-figs">${g.figs.map(figHtml).join('')}</div>` : ''}${g.rows.join('')}</li>`;
    const notes = [];
    if (r.stop === 'max_tokens') notes.push('답이 길이 상한에 닿아 끝까지 나오지 않았습니다.');
    if (a.unchecked) notes.push('「구축된 자료」의 문장을 아래 글과 다시 견주지 못했습니다. 아래 글을 직접 견주어 보십시오.');
    if (r.capped) notes.push('도구 호출 상한에 닿아, 그때까지 연 자료로 답했습니다.');
    return `${notes.map((n) => `<p class="ask-note">${n}</p>`).join('')}
      <section class="ask-part ask-fact"><h3>구축된 자료</h3>${facts.length ? `<ul>${[...factGroups.values()].map(factHtml).join('')}</ul>` : `<p>${a.notFound ? NOT_FOUND : '자료의 글과 맞는 것으로 확인된 문장이 없습니다'}.</p>`}</section>
      <section class="ask-part ask-infer"><h3>클로드의 추론</h3>${groups.length ? `<ul>${groups.map(inferHtml).join('')}</ul>` : '<p>추론한 것이 없습니다.</p>'}</section>`;
  }

  async function ask(question, images, pass) {
    const seen = { refs: new Set(), images: new Map() };
    // 묻고 나면 묻는 칸을 접고 물음 1줄만 남긴다. 「다시 묻기」로 펼친다
    $('ask-q').textContent = question;
    $('ask-head').classList.remove('hidden');
    showForm(false);
    out.innerHTML = `<ol class="ask-log" id="ask-log"></ol><p class="ask-note" id="ask-wait">클로드가 자료를 찾고 있습니다.</p>`;
    const log = (t) => { const li = document.createElement('li'); li.textContent = t; $('ask-log').append(li); };
    let r = await post('/ask', { question, images }, pass);
    store.set(pass);
    showPass(false);
    while (r.calls) {
      const results = [];
      for (const call of r.calls) {
        try {
          const done = await run(call, seen);
          log(done.log);
          results.push({ id: call.id, blocks: done.blocks });
        } catch (e) {
          results.push({ id: call.id, error: String(e.message || e) });
        }
      }
      $('ask-wait').textContent = '클로드가 읽은 자료를 정리하고 있습니다.';
      r = await post('/tool', { id: r.id, results }, pass);
    }
    const a = r.stop === 'refusal' ? null : await divide(r, pass);
    const steps = $('ask-log').innerHTML;
    const n = $('ask-log').children.length;
    const body = r.stop === 'refusal' ? '<p>클로드가 이 물음에 답하기를 거절했습니다.</p>' : answerHtml(r, a, seen);
    out.innerHTML = `${body}<details class="more"><summary>클로드가 한 일 ${n}가지</summary><ol class="ask-log">${steps}</ol></details>`;
    out.scrollTop = 0;
  }

  $('btn-ask-again').addEventListener('click', () => { if (busy) return; showForm(true); $('ask-text').focus(); $('ask-text').select(); });
  $('ask-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    if (busy) return;
    const question = $('ask-text').value.trim();
    const pass = store.get() || $('ask-pass').value.trim();
    if (!question) { $('ask-text').focus(); return; }
    if (!pass) { showPass(true); $('ask-pass').focus(); return; }
    busy = true;
    $('btn-ask').disabled = true;
    try {
      await ask(question, $('ask-images').checked, pass);
    } catch (err) {
      if (err.status === 401) { store.set(''); showPass(true); $('ask-pass').value = ''; $('ask-pass').focus(); }
      const p = document.createElement('p');
      p.className = 'ask-error';
      p.textContent = err.message;
      $('ask-wait')?.remove();
      out.append(p);
      showForm(true);
    } finally {
      busy = false;
      $('btn-ask').disabled = false;
    }
  });
  // 물음 칸에서 엔터는 묻기, 시프트 엔터는 줄 바꾸기다. 한글을 조합하는 중의 엔터는 넘긴다
  $('ask-text').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask-form').requestSubmit(); }
  });
}
