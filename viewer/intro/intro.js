// 첫 페이지. 1908년 설립 시기 건축모형(광역 한성 동부, 1903년 「韓國京城全圖」의 등고선·길 ↔ 근경 대한의원 구내 2척 적층)을
// 빛의 방향별로 나눠 렌더링한 그림(하늘빛 1장, 해 5장, 창·가로 불빛 1장)으로
// 보는 사람의 PC 시각과 연건동의 지금 날씨에 맞춰 섞어 그린다.
// 시험용 주소: ?intro=1&view=wide&t=21:30&w=rain  (view: wide|closeup, w: clear cloudy overcast fog rain snow storm)
(() => {
  const root = document.documentElement;
  const el = document.getElementById('intro');
  if (!el || !root.classList.contains('intro-open')) return;

  const $ = (s) => el.querySelector(s);
  const query = new URLSearchParams(location.search);
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const step = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
  try { sessionStorage.setItem('introOpen', window.navigation?.currentEntry?.key || '1'); } catch (_) { /* 저장소를 막아 둔 브라우저 */ }

  // ── 광역(한성 동부) / 근경(대한의원 구내) 2시점 사양
  const VIEWS = {
    wide: {
      dir: './intro/wide/',
      ver: '20261231j',
      sub: '1908년에 본관을 준공한 대한의원을 멀리서 내려다본 건축모형이다. 땅과 길은 1903년 지도 「韓國京城全圖」를 따랐고, 집은 1912～13년 지적원도를 참고해 추정했다. 지금 시각과 연건동 날씨에 따라 빛이 바뀐다.',
      vp: [[2.613006, -0.849017, 0, -98.626806], [0.865736, 2.66446, 4.00107, 113.507248], [0.253132, 0.77906, -0.573576, 3759.340744]],
      eye: [-921.59, -2952.52, 2137.23],
      depthNear: 2400,
      depthSpan: 2900,
      groundZ: 11,
      cloudScale: 520,
      chimney: [-10, -10],
      focusDesk: [0.5, 0.5],
      focusMob: [0.487, 0.46],
      focusLeave: [0.487, 0.462],
      pins: [
        { id: 'daehan_main', label: '대한의원 본관', pos: [35, -70, 16.5], hero: true },
        { id: 'yonghuijeon_main', label: '영희전', pos: [22, 318, 37] },
        { id: 'w380863260', label: '창경궁', pos: [-345, 42, 31] },
        { id: 'w170403802', label: '종묘', pos: [-408, -388, 34] },
        { id: 'w776794476', label: '공업전습소', pos: [328, 2, 29] },
        { place: true, label: '창덕궁', pos: [-694, 112, 38] },
        { place: true, label: '종로 · 전차선', pos: [120, -830, 13] },
        { place: true, label: '성균관', pos: [-250, 800, 29.5] },
        { place: true, label: '혜화문', pos: [435, 1041, 41] },
        { place: true, label: '낙산 · 한양도성', pos: [880, 200, 118] },
      ],
    },
    closeup: {
      dir: './intro/',
      ver: '20261228b',
      sub: '1908년에 본관을 준공한 대한의원과 1909년에 지은 부속의학교의 건축모형이다. 지금 시각과 연건동 날씨에 따라 빛이 바뀐다.',
      vp: [[1.952747, -1.060684, 0, 37.248947], [0.815646, 1.501625, 3.561912, -69.867966], [0.430345, 0.792276, -0.432552, 513.359802]],
      eye: [-232, -392, 238],
      depthNear: 300,
      depthSpan: 500,
      groundZ: 46,
      cloudScale: 120,
      chimney: [0.3785, 0.317],
      focusDesk: [0.5, 0.55],
      focusMob: [0.43, 0.46],
      focusLeave: [0.536, 0.375],
      pins: [
        { id: 'daehan_main', label: '대한의원 본관', pos: [16, -2, 74] },
        { id: 'ward_w1', label: '입원 병동', pos: [-30, 62, 62] },
        { id: 'charity_ward_sw_1916', label: '부속의학교', pos: [-112, -76, 56] },
        { id: 'daehan_main_gate_1908', label: '대한의원 정문', pos: [-150, -106, 46] },
        { id: 'official_res_1', label: '관사 1～4호', pos: [-62, -162, 52] },
      ],
    },
  };
  let viewKey = query.get('view') === 'closeup' ? 'closeup' : 'wide';
  let V = VIEWS[viewKey];

  // ── 시각과 해의 위치
  const LAT = 37.5784 * Math.PI / 180, LON = 126.999;
  let previewMin = null;
  const qt = /^(\d{1,2}):(\d{2})$/.exec(query.get('t') || '');
  if (qt) previewMin = clamp(+qt[1] * 60 + +qt[2], 0, 1439);
  const minutesNow = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60; };
  const dayOfYear = () => { const d = new Date(); return Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - Date.UTC(d.getFullYear(), 0, 0)) / 864e5); };
  function sunAt(min) {
    const g = 2 * Math.PI / 365 * (dayOfYear() - 1 + (min / 60 - 12) / 24);
    const eq = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
    const dec = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
    const ha = ((min + eq + 4 * LON - 540) / 4 - 180) * Math.PI / 180;
    const sinE = Math.sin(LAT) * Math.sin(dec) + Math.cos(LAT) * Math.cos(dec) * Math.cos(ha);
    const az = Math.atan2(Math.sin(ha), Math.cos(ha) * Math.sin(LAT) - Math.tan(dec) * Math.cos(LAT)) * 180 / Math.PI + 180;
    return { el: Math.asin(sinE) * 180 / Math.PI, az };
  }

  // ── 해의 높이에 따른 빛의 색 [높이, 하늘빛, 햇빛]
  const LIGHT = [
    [-14, [.015, .021, .040], [0, 0, 0]],
    [-7, [.040, .052, .098], [0, 0, 0]],
    [-2, [.135, .145, .225], [.05, .022, .012]],
    [2, [.225, .225, .300], [.62, .30, .14]],
    [9, [.280, .305, .375], [.92, .62, .38]],
    [22, [.300, .335, .400], [.96, .86, .72]],
    [50, [.315, .345, .400], [.97, .94, .90]],
  ];
  function lightAt(e) {
    let i = 0; while (i < LIGHT.length - 2 && e > LIGHT[i + 1][0]) i++;
    const a = LIGHT[i], b = LIGHT[i + 1], t = clamp((e - a[0]) / (b[0] - a[0]));
    return { amb: a[1].map((v, k) => mix(v, b[1][k], t)), sun: a[2].map((v, k) => mix(v, b[2][k], t)) };
  }
  function litAt(min, e, dim) {
    const h = min / 60;
    const HOURS = [[0, .34], [1.5, .24], [4.5, .24], [6, .55], [7.5, .8], [12, .8], [21, 1.05], [22.5, .8], [24, .34]];
    let i = 0; while (i < HOURS.length - 2 && h > HOURS[i + 1][0]) i++;
    const a = HOURS[i], b = HOURS[i + 1];
    return mix(a[1], b[1], clamp((h - a[0]) / (b[0] - a[0]))) * Math.max(1 - step(-3, 4, e), dim * .55 * (1 - step(8, 20, e)));
  }

  // ── 날씨 (Open-Meteo + 방문자 직접 선택 전환)
  const PRESET = {
    clear: [0, 5], cloudy: [2, 55], overcast: [3, 100], fog: [45, 90], rain: [63, 100], snow: [73, 100], storm: [95, 100],
  };
  const NAMES = [[0, '맑음'], [1, '대체로 맑음'], [2, '구름 조금'], [3, '흐림'], [48, '안개'], [57, '이슬비'], [65, '비'], [67, '어는 비'], [77, '눈'], [82, '소나기'], [86, '소낙눈'], [99, '천둥과 비']];
  const liveWx = { code: 1, cloud: 15, temp: null, wind: 6, from: 290, known: false };
  const wx = { ...liveWx };
  let manualWx = null;
  const qwKey = query.get('w');
  if (qwKey && PRESET[qwKey]) {
    manualWx = qwKey;
    [wx.code, wx.cloud] = PRESET[qwKey];
    wx.known = true;
  }
  const URL_WX = 'https://api.open-meteo.com/v1/forecast?latitude=37.578&longitude=126.999&current=temperature_2m,weather_code,cloud_cover,wind_speed_10m,wind_direction_10m&timezone=Asia%2FSeoul';
  function syncWxButtons() {
    el.querySelectorAll('.intro-wx-btn').forEach((btn) => {
      const key = btn.dataset.w;
      const active = key === 'live' ? manualWx === null : manualWx === key;
      btn.setAttribute('aria-pressed', active ? 'true' : 'false');
    });
  }
  function setWeatherPreset(key) {
    if (key === 'live') {
      manualWx = null;
      Object.assign(wx, liveWx);
    } else if (PRESET[key]) {
      manualWx = key;
      wx.code = PRESET[key][0];
      wx.cloud = PRESET[key][1];
      wx.temp = null;
      wx.wind = key === 'storm' ? 18 : key === 'rain' ? 11 : key === 'snow' ? 8 : 6;
      wx.known = true;
    }
    syncWxButtons();
    aim();
    paintText();
  }
  function takeWeather(c) {
    Object.assign(liveWx, { code: c.weather_code, cloud: c.cloud_cover, temp: c.temperature_2m, wind: c.wind_speed_10m, from: c.wind_direction_10m, known: true });
    if (manualWx === null) {
      Object.assign(wx, liveWx);
      aim();
      paintText();
    }
  }
  async function loadWeather() {
    try {
      const old = JSON.parse(localStorage.getItem('introWeather') || 'null');
      if (old && Date.now() - old.at < 9e5) return takeWeather(old.current);
    } catch (_) { /* 저장된 값이 없으면 새로 받는다 */ }
    try {
      const r = await fetch(URL_WX, { signal: AbortSignal.timeout(5000), referrerPolicy: 'no-referrer' });
      if (!r.ok) return;
      const { current } = await r.json();
      if (!Number.isFinite(current?.weather_code)) return;
      try { localStorage.setItem('introWeather', JSON.stringify({ at: Date.now(), current })); } catch (_) { /* 저장하지 못해도 그린다 */ }
      takeWeather(current);
    } catch (_) { /* 인터넷이 없으면 맑은 날로 그린다 */ }
  }

  // ── 지금 목표로 하는 값(goal)과 화면의 값(cur)
  const goal = { amb: [0, 0, 0], sun: [0, 0, 0], lit: 0, cloud: 0, rain: 0, snow: 0, cover: 0, fog: 0, storm: 0, moon: 0 };
  let cur = null, sunPair = [2, 2, 0];
  const SUN_AZ = [88, 122, 180, 238, 272];
  function aim() {
    const min = previewMin ?? minutesNow(), s = sunAt(min), l = lightAt(s.el), c = wx.code;
    const cloud = clamp(wx.cloud / 100), dull = Math.pow(cloud, 1.6), wet = c >= 51;
    goal.snow = (c >= 71 && c <= 77) || c === 85 || c === 86 ? ({ 71: .45, 73: .75, 75: 1, 85: .6, 86: 1 }[c] || .4) : 0;
    goal.rain = wet && !goal.snow ? ({ 51: .25, 53: .35, 55: .5, 61: .45, 63: .7, 65: 1, 80: .55, 81: .8, 82: 1 }[c] || .7) : 0;
    goal.storm = c >= 95 ? 1 : 0;
    goal.fog = c === 45 || c === 48 ? 1 : (goal.snow ? .14 : goal.rain ? .22 : 0);
    goal.cover = goal.snow ? Math.max(.85, goal.snow) : 0;
    goal.cloud = cloud;
    const night = 1 - step(-9, -3, s.el), grey = l.amb.reduce((a, b) => a + b) / 3;
    const lift = 1 + dull * mix(1.05, .5, night) * (goal.rain ? .76 : 1);
    goal.amb = l.amb.map((v, k) => mix(v, grey * [.97, 1, 1.05][k], dull * .8) * lift);
    goal.moon = night * (1 - .8 * dull);
    goal.sun = l.sun.map((v, k) => v * (1 - .96 * dull) + [.020, .028, .048][k] * goal.moon);
    goal.lit = litAt(min, s.el, clamp(dull * .6 + goal.rain * .5 + goal.fog * .4));
    if (goal.moon > .02 && s.el < -5) sunPair = [1, 1, 0];
    else {
      let i = 0; while (i < 3 && s.az > SUN_AZ[i + 1]) i++;
      sunPair = [i, i + 1, clamp((s.az - SUN_AZ[i]) / (SUN_AZ[i + 1] - SUN_AZ[i]))];
      if (sunPair[2] < .04) sunPair = [i, i, 0]; else if (sunPair[2] > .96) sunPair = [i + 1, i + 1, 0];
    }
    const dull0 = goal.amb[1] * .55 + goal.sun[1] * .5;
    const dark = dull0 < .2;
    el.classList.toggle('is-dark', dark);
    // 글 뒤에 까는 색은 그때의 빛을 받은 모형의 색에서 만든다. 정해 둔 흰색을 깔면 새벽과 저녁에 얼룩처럼 보인다
    const lit = goal.amb.map((v, k) => 255 * Math.pow(clamp(1 - Math.exp(-2.2 * (v + goal.sun[k] * .7))), 1 / 2.2));
    const tint = lit.map((v) => Math.round(dark ? v * .45 : mix(v, 244, .2)));
    el.style.setProperty('--veil', `rgba(${tint}, .8)`);
    el.style.setProperty('--halo', `rgba(${tint}, .5)`);
    paintStill();
  }

  // ── 글자·시점·날씨 버튼
  const range = $('.intro-range'), live = $('.intro-live'), subEl = $('.intro-sub');
  function syncViewButtons() {
    el.querySelectorAll('.intro-view-btn').forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.dataset.view === viewKey ? 'true' : 'false');
    });
    if (subEl) subEl.textContent = V.sub;
  }
  function paintText() {
    const min = Math.floor(previewMin ?? minutesNow()), h = Math.floor(min / 60);
    const text = `${h < 12 ? '오전' : '오후'} ${h % 12 || 12}시${min % 60 ? ` ${min % 60}분` : ''}`;
    $('.intro-clock').textContent = text;
    range.setAttribute('aria-valuetext', text);
    if (previewMin == null) range.value = min;
    live.hidden = previewMin == null;
    if (wx.known) {
      const t = wx.temp == null ? '' : ` ${wx.temp < 0 ? '영하 ' : ''}${Math.abs(wx.temp).toFixed(0)}도`;
      $('.intro-weather').textContent = `연건동 ${NAMES.find(([k]) => wx.code <= k)?.[1] || ''}${t}`;
      $('.intro-credit').hidden = manualWx !== null;
    }
  }
  {
    const stops = [];
    for (let m = 0; m <= 1440; m += 60) {
      const l = lightAt(sunAt(m).el), c = l.amb.map((v, k) => Math.round(255 * Math.pow(clamp(1 - Math.exp(-2.2 * (v + l.sun[k] * .7))), 1 / 2.2)));
      stops.push(`rgb(${c}) ${(m / 14.4).toFixed(1)}%`);
    }
    range.style.setProperty('--day', `linear-gradient(90deg, ${stops})`);
  }
  range.value = Math.floor(previewMin ?? minutesNow());
  range.addEventListener('input', () => { previewMin = +range.value; aim(); paintText(); });
  live.addEventListener('click', () => { previewMin = null; aim(); paintText(); range.focus(); });
  el.querySelectorAll('.intro-wx-btn').forEach((btn) => {
    btn.addEventListener('click', () => setWeatherPreset(btn.dataset.w));
  });
  syncWxButtons();

  // ── 주요 건물 바로가기 핀 및 광역 지명 표기
  const pinWrap = $('.intro-pins');
  let pinEls = [];
  function buildPins() {
    if (!pinWrap) return;
    pinWrap.textContent = '';
    pinEls = [];
    for (const p of V.pins) {
      const node = document.createElement(p.place ? 'span' : 'button');
      node.className = 'intro-pin' + (p.hero ? ' is-hero' : '') + (p.place ? ' is-place' : '');
      if (!p.place) {
        node.type = 'button';
        node.dataset.bid = p.id;
        node.setAttribute('aria-label', `${p.label} 바로 보기`);
        node.innerHTML = `<span class="intro-pin-dot" aria-hidden="true"></span><span class="intro-pin-tag">${p.label}</span>`;
        node.addEventListener('click', () => enter(p.id));
      } else {
        node.innerHTML = `<span class="intro-pin-tag">${p.label}</span>`;
      }
      node.hidden = true; // 놓일 곳은 첫 그리기에서 정해진다(updatePins)
      pinWrap.append(node);
      pinEls.push({ p, btn: node });
    }
  }
  function updatePins(k, zoom, focus, tiltVec) {
    if (!pinEls.length) return;
    const VP = V.vp, EYE = V.eye;
    // 좁은 화면에서 이름표가 소개 글 위에 겹치지 않게, 글이 놓인 곳의 이름표는 감춘다
    const R = el.getBoundingClientRect(), T = subEl.getBoundingClientRect();
    for (const { p, btn } of pinEls) {
      const [x, y, z] = p.pos;
      const w = VP[2][0] * x + VP[2][1] * y + VP[2][2] * z + VP[2][3];
      const far = (Math.hypot(x - EYE[0], y - EYE[1], z - EYE[2]) - V.depthNear) / V.depthSpan;
      const u = (VP[0][0] * x + VP[0][1] * y + VP[0][2] * z + VP[0][3]) / w * .5 + .5 - tiltVec[0] * (far - .35);
      const n = .5 - (VP[1][0] * x + VP[1][1] * y + VP[1][2] * z + VP[1][3]) / w * .5 - tiltVec[1] * (far - .35);
      const qx = (u - focus[0] * (1 - k[0] / zoom)) * zoom / k[0];
      const qy = (n - focus[1] * (1 - k[1] / zoom)) * zoom / k[1];
      const px = qx * R.width, py = qy * R.height;
      const onText = px > T.left - R.left - 20 && px < T.right - R.left + 20 && py > T.top - R.top - 12 && py < T.bottom - R.top + 12;
      const vis = qx > .03 && qx < .97 && qy > .08 && qy < .88 && !onText;
      btn.hidden = !vis;
      if (vis) {
        btn.style.left = `${(qx * 100).toFixed(2)}%`;
        btn.style.top = `${(qy * 100).toFixed(2)}%`;
      }
    }
  }

  // ── 그리기(WebGL2). 쓸 수 없으면 그림 2장만 겹쳐 보인다
  const canvas = $('canvas');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, powerPreference: 'low-power' });
  const still = $('.intro-still.base'), stillLights = $('.intro-still.lights');
  function paintStill() {
    if (gl) return;
    still.style.backgroundImage = `url(${V.dir}${goal.sun[1] > .2 ? 'sun3' : 'amb'}.webp?v=${V.ver})`;
    still.style.filter = `brightness(${clamp(.12 + goal.amb[1] * 2.1, .12, 1.05).toFixed(2)})`;
    stillLights.style.backgroundImage = `url(${V.dir}lights.webp?v=${V.ver})`;
    stillLights.style.opacity = clamp(goal.lit).toFixed(2);
  }

  const VS = '#version 300 es\nin vec2 p;out vec2 v;void main(){v=p*.5+.5;gl_Position=vec4(p,0.,1.);}';
  const FS = `#version 300 es
precision highp float;
in vec2 v; out vec4 o;
uniform sampler2D tAmb,tSunA,tSunB,tLights,tMask;
uniform vec2 uRes,uFocus,uTilt,uChimney; uniform float uZoom,uT,uMix,uLit,uCloud,uRain,uSnow,uCover,uFog,uFlash,uAspect,uCloudScale;
uniform vec3 uAmb,uSun; uniform vec2 uWind,uDrift; uniform mat3 uGround;
float h1(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float s=0.,a=.5;for(int i=0;i<4;i++){s+=a*ns(p);p=p*2.03+17.1;a*=.5;}return s;}
vec3 lin(vec3 c){return pow(c,vec3(2.2));}
void main(){
  vec2 q=vec2(v.x,1.-v.y);
  float ra=uRes.x/uRes.y; vec2 k=ra>uAspect?vec2(1.,uAspect/ra):vec2(ra/uAspect,1.);
  vec2 uv=uFocus*(1.-k/uZoom)+q*k/uZoom;
  float d=texture(tMask,uv).b; uv+=uTilt*(d-.35);
  vec3 m=texture(tMask,uv).rgb;
  vec3 g=uGround*vec3(uv.x*2.-1.,1.-uv.y*2.,1.); vec2 w=g.xy/g.z;
  // 햇빛에 구름 그림자가 지나간다
  float cl=smoothstep(.62-.42*uCloud,.80-.30*uCloud,fb(w/uCloudScale+uDrift));
  float shade=1.-cl*.62*smoothstep(.08,.35,uCloud)*(1.-smoothstep(.85,1.,uCloud)*.6);
  vec3 sun=lin(mix(texture(tSunA,uv).rgb,texture(tSunB,uv).rgb,uMix))*uSun*shade;
  vec3 c=lin(texture(tAmb,uv).rgb)*uAmb+sun;
  // 광역의 하천: 푸른 면에서만 물결이 흐른다
  if(uChimney.x<0.){
    vec3 wa=texture(tAmb,uv).rgb; float wat=smoothstep(.035,.06,wa.b-wa.r);
    if(wat>.01){ vec2 f=vec2(dot(w,vec2(.94,.34)),dot(w,vec2(-.34,.94)));
      float rp=ns(vec2(f.x*.050-uT*.55,f.y*.30))*.6+ns(vec2(f.x*.115-uT*1.05,f.y*.55+4.))*.4;
      float hi=smoothstep(.56,.80,rp), dk=smoothstep(.50,.24,rp);
      c+=wat*(hi*(uAmb*.30+uSun*.34*shade)-dk*c*.24)*(1.-.6*uCover); }
  }
  // 비에 젖은 면은 어둡고, 눈은 지붕과 능선에 쌓인다
  c*=1.-.22*uRain;
  float keep=smoothstep(1.00-uCover,1.18-uCover,m.r*(.58+.58*ns(w*.18)));
  float lum=clamp(dot(c,vec3(.33))/max(dot(uAmb*.09+uSun*.05,vec3(.33)),1e-4),.58,1.);
  c=mix(c,(uAmb*.74+uSun*.48*shade)*mix(1.,lum,.45),keep*.84*step(.01,uCover));
  c+=uFlash*vec3(.55,.62,.8)*(.35+.65*lin(texture(tAmb,uv).rgb));
  // 창·가로 불빛 (시각에 따라 차례로 켜짐)
  float isWin=smoothstep(.05,.11,m.g), th=m.g;
  float on=mix(clamp(uLit,0.,1.),smoothstep(th-.02,th+.02,uLit),isWin);
  float flick=1.+.04*sin(uT*2.1+th*80.)*sin(uT*3.7+th*31.);
  vec3 li=lin(texture(tLights,uv).rgb)*3.2*on*flick;
  vec3 glow=lin(textureLod(tLights,uv,4.2).rgb)*.72+lin(textureLod(tLights,uv,6.2).rgb)*1.10;
  float haze=max(uFog,max(uRain,uSnow)*.45);
  c+=(li+glow*uLit*(.09+.68*haze))*(1.-keep*.25);
  if(uRain>.01){ vec3 r=vec3(0.); for(int i=1;i<5;i++) r+=lin(textureLod(tLights,uv-vec2((ns(w*1.7+uT*.6)-.5)*.004,.010*float(i)),2.).rgb)/float(i); c+=r*.18*uRain*uLit*(1.-isWin)*(1.-m.r); }
  // 근경 취사장 굴뚝 연기 (광역 시점에서는 uChimney < 0 으로 비활성화)
  if(uChimney.x>0.){
    vec2 s=(uv-uChimney)*vec2(uAspect,1.); float up=-s.y;
    float a=max(up,0.); float ax=uWind.x*(a*.6+a*a*4.); float wd=.0022+a*.20;
    float pl=exp(-pow((s.x-ax)/wd,2.))*smoothstep(0.,.006,up)*(1.-smoothstep(.05,.15,up));
    pl*=smoothstep(.25,.75,fb(vec2((s.x-ax)/wd*.8,up*46.-uT*.42)))*.62;
    c=mix(c,(uAmb+uSun*.55)*.92+vec3(.012,.008,.005)*uLit,pl);
  }
  // 안개는 멀수록 짙고 근경 등고선 음영은 살려 둔다
  float f=uFog*clamp(d*.92+.04+.28*(fb(vec2(uv.x*3.+uT*.012,uv.y*5.))-.5),0.,.84);
  c=mix(c,(uAmb*.86+uSun*.5)+glow*uLit*.45,f);
  // 내리는 눈과 비 (건축모형 축척에 맞춰 가늘고 미세하게)
  vec2 px=vec2(q.x*ra,q.y);
  if(uSnow>.01){ float sn=0.; for(int i=0;i<4;i++){ float z=float(i),sc=mix(52.,20.,z/3.); vec2 p=px*sc; p.y-=uT*(.95+z*.35); p.x-=uT*uWind.x*(1.0+z*.4)+sin(uT*.5+p.y*.6+z)*.30;
      vec2 id=floor(p),fp=fract(p)-.5; float r=h1(id+z*31.); vec2 of=vec2(h1(id+7.+z),h1(id+19.+z))-.5; float sz=mix(.032,.068,r)*(1.+z*.08);
      sn+=smoothstep(sz,sz*.35,length(fp-of*.72))*step(1.-uSnow*.55,r)*mix(.30,.62,z/3.); }
    c=mix(c,(uAmb*1.20+uSun*.68+.015)+glow*uLit*1.3,clamp(sn,0.,.72)); }
  if(uRain>.01){ float rn=0.; for(int i=0;i<3;i++){ float z=float(i),sc=mix(88.,42.,z/2.); vec2 p=px; p.x-=uWind.x*p.y*-.38+uWind.x*.08; p*=vec2(sc,sc*.06); float col=h1(vec2(floor(p.x),z)); p.y-=uT*(2.8+z*.55+col*.9); p.y+=col*9.;
      float r=h1(floor(p)+z*13.); vec2 fp=fract(p); rn+=smoothstep(.42,.0,abs(fp.x-.5)*8.5)*smoothstep(0.,.22,fp.y)*smoothstep(1.,.55,fp.y)*step(1.-uRain*.36,r); }
    c+=rn*(uAmb*.32+.008+glow*uLit*.65)*.38; }
  c=1.-exp(-1.62*c);
  c=pow(c,vec3(1./2.2));
  c+=(h1(gl_FragCoord.xy+fract(uT))-.5)/255.;
  o=vec4(c,1.);
}`;

  const tex = {}, ready = {};
  let U = null, main = null, mainVao = null, walkers = null, sky = { az: 180, el: 38 }, raf = 0, last = 0, t0 = performance.now(), open = true, leaveAt = 0, flash = 0, nextFlash = 3, drift = [0, 0], shown = [2, 2, 0];
  const tilt = [0, 0], tiltTo = [0, 0];
  // 뒤에서 3D 지도를 읽는 동안에는 그리기가 0.2～0.4초씩 멈춘다. 그때 시점이 움직이고 있으면 건너뛰어 보이므로, 0.5초 동안 멈춤이 없을 때까지 시점을 세워 둔다
  let steady = false, busyAt = 0, tiltFrom = null;
  const tkey = (vk, name) => `${vk}:${name}`;
  function load(vk, name) {
    const k = tkey(vk, name);
    if (tex[k]) return;
    const cfg = VIEWS[vk];
    const t = tex[k] = gl.createTexture(), im = new Image();
    im.decoding = 'async';
    im.onload = () => {
      if (!open) return;
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, im);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      ready[k] = true;
    };
    im.src = `${cfg.dir}${name}.webp?v=${cfg.ver}`;
  }
  const inv3 = ([a, b, c, d, e, f, g, h, i]) => {
    const A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, D = a * A + b * B + c * C;
    return [A, c * h - b * i, b * f - c * e, B, a * i - c * g, c * d - a * f, C, b * g - a * h, a * e - b * d].map((x) => x / D);
  };
  function syncViewUniforms() {
    if (!gl || !U) return;
    const z = V.groundZ, vp = V.vp;
    const M = [
      vp[0][0], vp[0][1], vp[0][2] * z + vp[0][3],
      vp[1][0], vp[1][1], vp[1][2] * z + vp[1][3],
      vp[2][0], vp[2][1], vp[2][2] * z + vp[2][3],
    ];
    gl.useProgram(main);
    gl.uniformMatrix3fv(U.uGround, true, inv3(M));
    gl.uniform2f(U.uChimney, V.chimney[0], V.chimney[1]);
    gl.uniform1f(U.uCloudScale, V.cloudScale);
  }
  function setView(vk) {
    if (!VIEWS[vk] || vk === viewKey) return;
    viewKey = vk;
    V = VIEWS[vk];
    syncViewButtons();
    buildPins();
    syncViewUniforms();
    if (gl) {
      load(viewKey, 'amb');
      load(viewKey, 'mask');
      load(viewKey, `sun${sunPair[0] + 1}`);
      load(viewKey, `sun${sunPair[1] + 1}`);
      if (goal.lit > .01) load(viewKey, 'lights');
    }
    paintStill();
  }
  el.querySelectorAll('.intro-view-btn').forEach((btn) => {
    btn.addEventListener('click', () => setView(btn.dataset.view));
  });
  syncViewButtons();
  buildPins();

  function setup() {
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const p = gl.createProgram();
    gl.attachShader(p, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    main = p; gl.useProgram(p);
    mainVao = gl.createVertexArray(); gl.bindVertexArray(mainVao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const a = gl.getAttribLocation(p, 'p'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
    U = new Proxy({}, { get: (o, k) => (k in o ? o[k] : (o[k] = gl.getUniformLocation(p, k))) });
    ['tAmb', 'tSunA', 'tSunB', 'tLights', 'tMask'].forEach((n, i) => gl.uniform1i(U[n], i));
    gl.uniform1f(U.uAspect, 16 / 9);
    syncViewUniforms();
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    load(viewKey, 'amb'); load(viewKey, 'mask');
  }
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (document.hidden || now - last < 30) return;
    if (!steady) { if (!cur || now - last > 100) busyAt = now; else steady = now - busyAt > 500; }
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    const vk = viewKey;
    load(vk, 'amb'); load(vk, 'mask');
    load(vk, `sun${sunPair[0] + 1}`); load(vk, `sun${sunPair[1] + 1}`);
    if (goal.lit > .01) load(vk, 'lights');
    if (!ready[tkey(vk, 'amb')] || !ready[tkey(vk, 'mask')] || (goal.lit > .3 && !ready[tkey(vk, 'lights')] && !cur)) return;
    const T = (now - t0) / 1000;
    if (!cur) { cur = structuredClone(goal); if (!calm) { cur.lit = 0; cur.cover = goal.cover * .45; } }
    const go = (k, sec) => { const f = calm ? 1 : 1 - Math.exp(-dt / sec); cur[k] = Array.isArray(cur[k]) ? cur[k].map((v, i) => mix(v, goal[k][i], f)) : mix(cur[k], goal[k], f); };
    const quick = (previewMin == null && manualWx == null) ? 1 : .35;
    go('amb', 1.2 * quick); go('sun', 1.2 * quick); go('lit', 2.4 * quick); go('cloud', 2 * quick); go('rain', 1.5 * quick); go('snow', 1.5 * quick); go('fog', 2 * quick); go('cover', (goal.cover > cur.cover ? 6 : 2.5) * quick);
    if (sunPair.slice(0, 2).every((i) => ready[tkey(vk, `sun${i + 1}`)])) shown = sunPair;
    const haveSun = shown.slice(0, 2).every((i) => ready[tkey(vk, `sun${i + 1}`)]);
    if (goal.storm && !calm) { nextFlash -= dt; if (nextFlash < 0) { flash = .55; nextFlash = 5 + Math.random() * 9; } }
    flash *= Math.exp(-dt * 7);
    const wr = (wx.from + 180) * Math.PI / 180, ws = clamp(wx.wind / 30, .05, 1.2), e = Math.sin(wr), n = Math.cos(wr);
    drift[0] -= e * dt * (.006 + ws * .02); drift[1] -= n * dt * (.006 + ws * .02);
    for (const i of [0, 1]) tilt[i] += (tiltTo[i] - tilt[i]) * Math.min(1, dt * 3);

    const dpr = Math.min(devicePixelRatio || 1, 1.5), cw = innerWidth, chh = innerHeight, sc = Math.min(1, 1920 / (cw * dpr));
    const W = Math.round(cw * dpr * sc), H = Math.round(chh * dpr * sc);
    if (canvas.width !== W || canvas.height !== H) { canvas.width = W; canvas.height = H; }
    gl.viewport(0, 0, W, H);
    gl.useProgram(main); gl.bindVertexArray(mainVao);
    const bind = (i, name) => {
      const k = tkey(vk, name);
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, tex[ready[k] ? k : tkey(vk, 'amb')]);
    };
    bind(0, 'amb'); bind(1, `sun${shown[0] + 1}`); bind(2, `sun${shown[1] + 1}`); bind(3, 'lights'); bind(4, 'mask');
    const leave = leaveAt ? step(0, 1, (now - leaveAt) / 900) : 0;
    gl.uniform2f(U.uRes, W, H);
    const fBase = W < H ? V.focusMob : V.focusDesk;
    const focus = [mix(fBase[0], V.focusLeave[0], leave), mix(fBase[1], V.focusLeave[1], leave)];
    const zoom = calm ? 1.02 : (W < H ? 1.01 : 1.025) + leave * .35;
    const tiltVec = [tilt[0] * .012, tilt[1] * .008];
    const ra = W / H, wide = 16 / 9, kVec = ra > wide ? [1, wide / ra] : [ra / wide, 1];
    gl.uniform2fv(U.uFocus, focus); gl.uniform1f(U.uZoom, zoom);
    gl.uniform2fv(U.uTilt, tiltVec);
    gl.uniform1f(U.uT, calm ? 0 : T);
    gl.uniform1f(U.uMix, shown[2]); gl.uniform1f(U.uLit, ready[tkey(vk, 'lights')] ? cur.lit : 0);
    gl.uniform1f(U.uCloud, cur.cloud); gl.uniform1f(U.uRain, cur.rain); gl.uniform1f(U.uSnow, cur.snow); gl.uniform1f(U.uCover, cur.cover); gl.uniform1f(U.uFog, cur.fog); gl.uniform1f(U.uFlash, flash);
    gl.uniform3fv(U.uAmb, cur.amb); gl.uniform3fv(U.uSun, haveSun ? cur.sun : [0, 0, 0]);
    gl.uniform2f(U.uWind, clamp((e * .78 - n * .45) * ws * 1.6, -1.2, 1.2), ws);
    gl.uniform2f(U.uDrift, drift[0], drift[1]);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    updatePins(kVec, zoom, focus, tiltVec);
    if (walkers) {
      const dull = Math.pow(cur.cloud, 1.6), EL = [11, 24, 38, 24, 11];
      const [a, b, t] = shown; sky = { az: mix(SUN_AZ[a], SUN_AZ[b], t), el: mix(EL[a], EL[b], t) };
      const bright = (x) => 1 - Math.exp(-1.62 * x), low = .76 * Math.sin(sky.el * Math.PI / 180), lit = cur.amb.map((x, i) => x * .72 + cur.sun[i] * low);
      const min = previewMin ?? minutesNow(), h = min / 60, HOURS = [[0, .10], [4.5, .06], [6.5, .45], [8.5, 1], [17.5, 1], [20, .62], [22.5, .25], [24, .10]];
      let i = 0; while (i < HOURS.length - 2 && h > HOURS[i + 1][0]) i++;
      const busy = mix(HOURS[i][1], HOURS[i + 1][1], clamp((h - HOURS[i][0]) / (HOURS[i + 1][0] - HOURS[i][0]))) * (1 - .45 * Math.max(cur.rain, cur.snow * .7)) * (goal.storm ? .5 : 1);
      walkers({
        view: vk, vp: V.vp, eye: V.eye, depthNear: V.depthNear, depthSpan: V.depthSpan,
        W, H, k: kVec, zoom, focus, tilt: tiltVec, maskTex: tex[tkey(vk, 'mask')],
        amb: cur.amb, sun: haveSun ? cur.sun : [0, 0, 0], az: sky.az, el: sky.el,
        shadow: clamp(1 - .9 * dull) * clamp(cur.sun[0] * 6 + goal.moon * .7),
        ratio: lit.map((x, j) => Math.pow(bright(cur.amb[j] * .66) / Math.max(bright(x), 1e-4), 1 / 2.2)),
        lamp: 1 - step(-3.5, 1.5, sunAt(min).el), busy, rain: cur.rain, fog: cur.fog, snow: cur.snow,
        hour: h, windX: e, windY: n, windK: ws,
      }, calm ? 0 : dt, calm ? 0 : T);
    } else if (!canvas.classList.contains('ready')) {
      const js = document.createElement('script'); js.src = './intro/walkers.js?v=20261231i';
      js.onload = () => { if (open) try { walkers = window.introWalkers(gl); } catch (err) { console.error('움직임 요소를 그리지 못했습니다', err); } };
      document.head.append(js);
    }
    canvas.classList.add('ready');
  }

  // ── 들어가기 (특정 건물 핀 클릭 시 해당 건물로 바로 이동)
  const outside = [...document.body.children].filter((x) => x !== el && x.tagName !== 'SCRIPT');
  function focusIn3D(bid) {
    if (!bid) return;
    let tries = 0;
    const go = () => {
      if (window.__APP__?.selectBuilding) {
        window.__APP__.selectBuilding(bid, true);
      } else if (++tries < 40) {
        setTimeout(go, 250);
      }
    };
    go();
  }
  // 「자료 목록 보기」: 3D 지도로 들어가면서 왼쪽 목록을 연다
  function openListIn3D() {
    let tries = 0;
    const go = () => {
      const btn = document.getElementById('btn-open-list');
      if (window.__APP__ && btn) { if (btn.getAttribute('aria-expanded') !== 'true') btn.click(); } else if (++tries < 40) setTimeout(go, 250);
    };
    go();
  }
  function enter(targetBid, withList = false) {
    if (leaveAt) return;
    leaveAt = performance.now();
    el.classList.add('leaving');
    outside.forEach((x) => { x.inert = false; });
    try { sessionStorage.removeItem('introOpen'); } catch (_) { /* 저장소를 막아 둔 브라우저 */ }
    setTimeout(() => {
      open = false; cancelAnimationFrame(raf); clearInterval(tick); clearInterval(tickWx);
      gl?.getExtension('WEBGL_lose_context')?.loseContext();
      root.classList.remove('intro-open'); el.remove();
      if (typeof targetBid === 'string' && targetBid) focusIn3D(targetBid);
      if (withList) openListIn3D();
    }, calm ? 0 : 950);
  }
  $('.intro-enter').addEventListener('click', () => enter());
  $('.intro-list').addEventListener('click', () => enter(null, true));
  el.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' || (ev.key === 'Enter' && ev.target === el)) enter(); ev.stopPropagation(); });
  if (!calm && matchMedia('(hover: hover)').matches) el.addEventListener('pointermove', (ev) => {
    if (!steady) return;
    const at = [ev.clientX / innerWidth, ev.clientY / innerHeight];
    tiltFrom ??= at; // 처음 마우스가 있던 곳을 기준으로 삼아, 조금 움직였을 때 시점이 한꺼번에 기울지 않게 한다
    for (const i of [0, 1]) tiltTo[i] = clamp(at[i] - tiltFrom[i], -.5, .5);
  });

  document.addEventListener('DOMContentLoaded', () => {
    if (!open || leaveAt) return;
    [...document.body.children].forEach((x) => { if (x !== el && x.tagName !== 'SCRIPT') { x.inert = true; outside.push(x); } });
    el.focus({ preventScroll: true });
  });
  // 판 번호는 3D 지도 화면의 #page-version 과 같은 자료, 같은 모양으로 적는다
  window.__early?.['./data/archive_version.json']?.then((r) => (r.ok ? r.clone().json() : null)).then((d) => {
    if (d?.edition) $('.intro-version').textContent = `${d.edition.split(' ')[0]} · ${String(d.releasedAt || '').slice(0, 16).replace('T', ' ')}`;
  }).catch(() => { /* 판 자료를 받지 못하면 비워 둔다 */ });
  aim(); paintText(); loadWeather();
  const tick = setInterval(() => { if (previewMin == null) aim(); paintText(); }, 10000);
  const tickWx = setInterval(loadWeather, 9e5);
  if (gl) { try { setup(); raf = requestAnimationFrame(frame); } catch (err) { console.error('첫 페이지를 그리지 못했습니다', err); } }
})();
