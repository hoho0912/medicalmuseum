// 한 사람의 소개 머리(이름·원래 글자·생몰·직함·사진·「누구인가」)를 그린다.
// 인물 관계도(people.html)와 3D 뷰어(explore.js)가 이 함수와 이 모양만 쓴다. 글과 사진은 data/people_relations.json 한 곳에 있다.

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// 두 화면은 색 이름의 값과 기본 글자 크기가 달라서 여기서는 값을 그대로 적는다.
// 「Arial Unicode MS」는 앞의 두 서체에 없는 옛한글 홀소리(ᆡ 따위)를 그린다.
// 사진은 너비 132px까지만 그리고, 원본이 그보다 작으면 원본 크기로 둔다.
const CSS = `
.person-head { color: #f4efe3; font-family: "Pretendard", "Apple SD Gothic Neo", "Arial Unicode MS", sans-serif; font-size: 13px; line-height: 1.5; }
.person-head h2 { margin: 0; font-family: "AppleMyungjo", "Batang", "Noto Serif KR", Georgia, serif; font-size: 21px; font-weight: 600; line-height: 1.25; }
.person-head h2 span { font-size: 14px; color: #b9b2a1; margin-left: 6px; font-weight: 400; }
.person-meta { margin-top: 6px; color: #b9b2a1; font-size: 12px; line-height: 1.5; }
.person-meta b { color: #deb266; font-weight: 500; font-family: "SF Mono", "JetBrains Mono", Menlo, monospace; font-size: 11.5px; }
.person-photo { margin: 14px 0 0; display: flex; gap: 12px; align-items: flex-end; }
.person-photo img { flex: none; width: auto; max-width: 132px; height: auto; border: 1px solid rgba(214, 178, 114, 0.30); border-radius: 4px; filter: grayscale(1) contrast(1.05); }
.person-photo figcaption { min-width: 0; font-size: 11.5px; color: #b9b2a1; line-height: 1.6; overflow-wrap: anywhere; }
.person-photo figcaption span { display: block; margin-top: 4px; opacity: 0.8; }
.person-sec { margin-top: 18px; font-family: "AppleMyungjo", "Batang", "Noto Serif KR", Georgia, serif; color: #deb266; font-size: 13px; line-height: normal; border-bottom: 1px solid rgba(240, 234, 216, 0.12); padding-bottom: 5px; }
.person-intro { margin: 10px 0 0; line-height: 1.8; }
.person-note { margin: 8px 0 0; color: #b9b2a1; font-size: 11.5px; line-height: 1.6; }
`;
if (typeof document !== 'undefined') {
  const style = document.createElement('style');
  style.textContent = CSS;
  document.head.appendChild(style);
}

// cite: 근거 열쇠 목록을 받아 번호를 돌려주는 함수. 넘기지 않으면 번호를 붙이지 않는다.
export function personHeadHtml(p, cite = () => '') {
  return `<div class="person-head">
      <h2>${esc(p.name)}${p.hanja ? `<span>${esc(p.hanja)}</span>` : ''}</h2>
      <div class="person-meta">${p.life ? `<b>${esc(p.life)}</b> · ` : ''}${esc(p.role)}</div>
      ${p.photo ? `<figure class="person-photo"><img src="${esc(p.photo.src)}" alt="${esc(p.name)}의 사진"><figcaption>${esc(p.photo.caption)}<span>${esc(p.photo.credit)}</span></figcaption></figure>` : ''}
      ${p.intro ? `<div class="person-sec">누구인가</div><p class="person-intro">${esc(p.intro[0])}${cite(p.intro[1])}</p>` : ''}
    </div>`;
}

// 그 사람의 소개·약력·관계가 근거로 든 이야기·기록(c:)과 주제 연구 보고서(r:)의 id. 나온 차례대로, 겹치지 않게.
// 근거로 들지는 않았지만 그 사람이 나오는 이야기·기록(mentions)은 근거로 든 것 뒤에 붙는다.
export function personRefs(p, links) {
  const keys = new Set([
    ...(p.intro?.[1] || []),
    ...(p.facts || []).flatMap((f) => f[1] || []),
    ...(links || []).filter((l) => l.a === p.id || l.b === p.id).flatMap((l) => l.src || []),
    ...(p.mentions || []).map((id) => `c:${id}`),
  ]);
  const pick = (kind) => [...keys].filter((k) => k.startsWith(kind)).map((k) => k.slice(2));
  return { contents: pick('c:'), reports: pick('r:') };
}
