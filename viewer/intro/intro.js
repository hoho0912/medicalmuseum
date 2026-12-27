// 첫 페이지. 설립 시기 건축모형을 빛의 방향별로 나눠 렌더링한 그림(하늘빛 1장, 해 5장, 창 불빛 1장)을
// 보는 사람의 PC 시각과 연건동의 지금 날씨에 맞춰 섞어 그린다. 필요한 그림만 받는다.
// 시험용 주소: ?intro=1&t=21:30&w=rain  (w: clear cloudy overcast fog rain snow storm)
(() => {
  const root = document.documentElement;
  const el = document.getElementById('intro');
  if (!el || !root.classList.contains('intro-open')) return;

  const $ = (s) => el.querySelector(s);
  const DIR = './intro/';
  const query = new URLSearchParams(location.search);
  const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const mix = (a, b, t) => a + (b - a) * t;
  const step = (a, b, v) => { const t = clamp((v - a) / (b - a)); return t * t * (3 - 2 * t); };
  try { sessionStorage.setItem('introOpen', '1'); } catch (_) { /* 저장소를 막아 둔 브라우저 */ }

  // ── 시각과 해의 위치
  const LAT = 37.5784 * Math.PI / 180, LON = 126.999;
  let previewMin = null;                       // 시간 막대로 고른 시각(분). null 이면 지금
  const qt = /^(\d{1,2}):(\d{2})$/.exec(query.get('t') || '');
  if (qt) previewMin = clamp(+qt[1] * 60 + +qt[2], 0, 1439);
  const minutesNow = () => { const d = new Date(); return d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60; };
  const dayOfYear = () => { const d = new Date(); return Math.floor((Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) - Date.UTC(d.getFullYear(), 0, 0)) / 864e5); };
  function sunAt(min) {                        // PC 시계의 시각을 연건동의 시각으로 보고 해의 높이와 방위를 구한다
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
  // 불 켜진 창의 비율: 저녁에 켜지고 밤이 깊으면 대부분 꺼지며 새벽에 다시 켜진다
  function litAt(min, e, dim) {
    const h = min / 60;
    const HOURS = [[0, .34], [1.5, .24], [4.5, .24], [6, .55], [7.5, .8], [12, .8], [21, 1.05], [22.5, .8], [24, .34]];
    let i = 0; while (i < HOURS.length - 2 && h > HOURS[i + 1][0]) i++;
    const a = HOURS[i], b = HOURS[i + 1];
    return mix(a[1], b[1], clamp((h - a[0]) / (b[0] - a[0]))) * Math.max(1 - step(-3, 4, e), dim * .55 * (1 - step(8, 20, e)));
  }

  // ── 날씨 (Open-Meteo, 연건동 한 곳의 좌표만 보낸다)
  const PRESET = {
    clear: [0, 5], cloudy: [2, 55], overcast: [3, 100], fog: [45, 90], rain: [63, 100], snow: [73, 100], storm: [95, 100],
  };
  const NAMES = [[0, '맑음'], [1, '대체로 맑음'], [2, '구름 조금'], [3, '흐림'], [48, '안개'], [57, '이슬비'], [65, '비'], [67, '어는 비'], [77, '눈'], [82, '소나기'], [86, '소낙눈'], [99, '천둥과 비']];
  const wx = { code: 1, cloud: 15, temp: null, wind: 6, from: 290, known: false };
  const qw = PRESET[query.get('w')];
  if (qw) { [wx.code, wx.cloud] = qw; wx.known = true; }
  const URL_WX = 'https://api.open-meteo.com/v1/forecast?latitude=37.578&longitude=126.999&current=temperature_2m,weather_code,cloud_cover,wind_speed_10m,wind_direction_10m&timezone=Asia%2FSeoul';
  function takeWeather(c) {
    Object.assign(wx, { code: c.weather_code, cloud: c.cloud_cover, temp: c.temperature_2m, wind: c.wind_speed_10m, from: c.wind_direction_10m, known: true });
    aim(); paintText();
  }
  async function loadWeather() {
    if (qw) return;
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

  // ── 지금 목표로 하는 값(goal)과 화면의 값(cur). 바뀔 때 천천히 따라간다
  const goal = { amb: [0, 0, 0], sun: [0, 0, 0], lit: 0, cloud: 0, rain: 0, snow: 0, cover: 0, fog: 0, storm: 0, moon: 0 };
  let cur = null, sunPair = [2, 2, 0];
  const SUN_AZ = [88, 122, 180, 238, 272];
  function aim() {
    const min = previewMin ?? minutesNow(), s = sunAt(min), l = lightAt(s.el), c = wx.code;
    const cloud = clamp(wx.cloud / 100), dull = Math.pow(cloud, 1.6), wet = c >= 51;
    goal.snow = (c >= 71 && c <= 77) || c === 85 || c === 86 ? ({ 71: .45, 73: .75, 75: 1, 85: .6, 86: 1 }[c] || .4) : 0;
    goal.rain = wet && !goal.snow ? ({ 51: .25, 53: .35, 55: .5, 61: .45, 63: .7, 65: 1, 80: .55, 81: .8, 82: 1 }[c] || .7) : 0;
    goal.storm = c >= 95 ? 1 : 0;
    goal.fog = c === 45 || c === 48 ? 1 : (goal.snow ? .16 : goal.rain ? .3 : 0);
    goal.cover = goal.snow ? Math.max(.82, goal.snow) : 0;
    goal.cloud = cloud;
    const night = 1 - step(-9, -3, s.el), grey = l.amb.reduce((a, b) => a + b) / 3;
    const lift = 1 + dull * mix(1.05, .5, night) * (goal.rain ? .72 : 1);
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
    const dull0 = goal.amb[1] * .55 + goal.sun[1] * .5;       // 배경 밝기에 맞춰 글자색을 고른다
    el.classList.toggle('is-dark', dull0 < .2);
    paintStill();
  }

  // ── 글자
  const range = $('.intro-range'), live = $('.intro-live');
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
      $('.intro-credit').hidden = Boolean(qw);
    }
  }
  {
    const stops = [];                          // 막대의 색: 밤은 짙고 낮은 밝다
    for (let m = 0; m <= 1440; m += 60) {
      const l = lightAt(sunAt(m).el), c = l.amb.map((v, k) => Math.round(255 * Math.pow(clamp(1 - Math.exp(-2.2 * (v + l.sun[k] * .7))), 1 / 2.2)));
      stops.push(`rgb(${c}) ${(m / 14.4).toFixed(1)}%`);
    }
    range.style.setProperty('--day', `linear-gradient(90deg, ${stops})`);
  }
  range.value = Math.floor(previewMin ?? minutesNow());
  range.addEventListener('input', () => { previewMin = +range.value; aim(); paintText(); });
  live.addEventListener('click', () => { previewMin = null; aim(); paintText(); range.focus(); });

  // ── 그리기(WebGL2). 쓸 수 없으면 그림 2장만 겹쳐 보인다
  const canvas = $('canvas');
  const gl = canvas.getContext('webgl2', { alpha: false, antialias: false, powerPreference: 'low-power' });
  const still = $('.intro-still.base'), stillLights = $('.intro-still.lights');
  function paintStill() {
    if (gl) return;
    still.style.backgroundImage = `url(${DIR}${goal.sun[1] > .2 ? 'sun3' : 'amb'}.webp)`;
    still.style.filter = `brightness(${clamp(.12 + goal.amb[1] * 2.1, .12, 1.05).toFixed(2)})`;
    stillLights.style.backgroundImage = `url(${DIR}lights.webp)`;
    stillLights.style.opacity = clamp(goal.lit).toFixed(2);
  }

  const VS = '#version 300 es\nin vec2 p;out vec2 v;void main(){v=p*.5+.5;gl_Position=vec4(p,0.,1.);}';
  const FS = `#version 300 es
precision highp float;
in vec2 v; out vec4 o;
uniform sampler2D tAmb,tSunA,tSunB,tLights,tMask;
uniform vec2 uRes,uFocus,uTilt; uniform float uZoom,uT,uMix,uLit,uCloud,uRain,uSnow,uCover,uFog,uFlash,uAspect;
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
  float cl=smoothstep(.62-.42*uCloud,.80-.30*uCloud,fb(w/120.+uDrift));
  float shade=1.-cl*.62*smoothstep(.08,.35,uCloud)*(1.-smoothstep(.85,1.,uCloud)*.6);
  vec3 sun=lin(mix(texture(tSunA,uv).rgb,texture(tSunB,uv).rgb,uMix))*uSun*shade;
  vec3 c=lin(texture(tAmb,uv).rgb)*uAmb+sun;
  // 비에 젖은 면은 어둡고, 눈은 지붕에 쌓인다
  c*=1.-.24*uRain;
  float keep=smoothstep(1.02-uCover,1.22-uCover,m.r*(.55+.6*ns(w*.35)));
  float lum=clamp(dot(c,vec3(.33))/max(dot(uAmb*.09+uSun*.05,vec3(.33)),1e-4),.55,1.);
  c=mix(c,(uAmb*.66+uSun*.42*shade)*mix(1.,lum,.5),keep*.80*step(.01,uCover));
  c+=uFlash*vec3(.55,.62,.8)*(.35+.65*lin(texture(tAmb,uv).rgb));
  // 창마다 켜지는 때가 다르다
  float isWin=smoothstep(.05,.11,m.g), th=m.g;
  float on=mix(clamp(uLit,0.,1.),smoothstep(th-.02,th+.02,uLit),isWin);
  float flick=1.+.05*sin(uT*2.1+th*80.)*sin(uT*3.7+th*31.);
  vec3 li=lin(texture(tLights,uv).rgb)*3.6*on*flick;
  vec3 glow=lin(textureLod(tLights,uv,4.5).rgb)*.9+lin(textureLod(tLights,uv,6.5).rgb)*1.4;
  float haze=max(uFog,max(uRain,uSnow)*.5);
  c+=(li+glow*uLit*(.10+.75*haze))*(1.-keep*.25);
  if(uRain>.01){ vec3 r=vec3(0.); for(int i=1;i<5;i++) r+=lin(textureLod(tLights,uv-vec2((ns(w*1.7+uT*.6)-.5)*.004,.010*float(i)),2.).rgb)/float(i); c+=r*.20*uRain*uLit*(1.-isWin)*(1.-m.r); }
  // 취사장 굴뚝의 연기는 바람을 따라간다
  vec2 s=(uv-vec2(.3785,.317))*vec2(uAspect,1.); float up=-s.y+.0;
  float a=max(up,0.); float ax=uWind.x*(a*.6+a*a*4.); float wd=.0022+a*.20;
  float pl=exp(-pow((s.x-ax)/wd,2.))*smoothstep(0.,.006,up)*(1.-smoothstep(.05,.15,up));
  pl*=smoothstep(.25,.75,fb(vec2((s.x-ax)/wd*.8,up*46.-uT*.42)))*.62;
  c=mix(c,(uAmb+uSun*.55)*.92+vec3(.012,.008,.005)*uLit,pl);
  // 안개는 멀수록, 낮은 곳일수록 짙다
  float f=uFog*clamp(d*.95+.12+.35*(fb(vec2(uv.x*3.+uT*.012,uv.y*5.))-.5),0.,.9);
  c=mix(c,(uAmb*.86+uSun*.5)+glow*uLit*.5,f);
  // 내리는 눈과 비
  vec2 px=vec2(q.x*ra,q.y);
  if(uSnow>.01){ float sn=0.; for(int i=0;i<5;i++){ float z=float(i),sc=mix(34.,8.,z/4.); vec2 p=px*sc; p.y-=uT*(1.1+z*.42); p.x-=uT*uWind.x*(1.2+z*.5)+sin(uT*.5+p.y*.6+z)*.35;
      vec2 id=floor(p),fp=fract(p)-.5; float r=h1(id+z*31.); vec2 of=vec2(h1(id+7.+z),h1(id+19.+z))-.5; float sz=mix(.05,.11,r)*(1.+z*.12);
      sn+=smoothstep(sz,sz*.25,length(fp-of*.7))*step(1.-uSnow*.62,r)*mix(.38,.75,z/4.); }
    c=mix(c,(uAmb*1.25+uSun*.7+.018)+glow*uLit*1.6,clamp(sn,0.,.85)); }
  if(uRain>.01){ float rn=0.; for(int i=0;i<3;i++){ float z=float(i),sc=mix(70.,30.,z/2.); vec2 p=px; p.x-=uWind.x*p.y*-.35+uWind.x*.1; p*=vec2(sc,sc*.055); float col=h1(vec2(floor(p.x),z)); p.y-=uT*(2.6+z*.5+col*.9); p.y+=col*9.;
      float r=h1(floor(p)+z*13.); vec2 fp=fract(p); rn+=smoothstep(.5,.0,abs(fp.x-.5)*5.)*smoothstep(0.,.25,fp.y)*smoothstep(1.,.55,fp.y)*step(1.-uRain*.42,r); }
    c+=rn*(uAmb*.42+.010+glow*uLit*.8)*.75; }
  c=1.-exp(-1.62*c);
  c=pow(c,vec3(1./2.2));
  c+=(h1(gl_FragCoord.xy+fract(uT))-.5)/255.;
  o=vec4(c,1.);
}`;

  const tex = {}, ready = {};
  let U = null, main = null, mainVao = null, walkers = null, sky = { az: 180, el: 38 }, raf = 0, last = 0, t0 = performance.now(), open = true, leaveAt = 0, flash = 0, nextFlash = 3, drift = [0, 0], shown = [2, 2, 0];
  const tilt = [0, 0], tiltTo = [0, 0];
  function load(name) {
    if (tex[name]) return;
    const t = tex[name] = gl.createTexture(), im = new Image();
    im.decoding = 'async';
    im.onload = () => {
      if (!open) return;
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, im);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      ready[name] = true;
    };
    im.src = `${DIR}${name}.webp`;
  }
  const inv3 = ([a, b, c, d, e, f, g, h, i]) => {
    const A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, D = a * A + b * B + c * C;
    return [A, c * h - b * i, b * f - c * e, B, a * i - c * g, c * d - a * f, C, b * g - a * h, a * e - b * d].map((x) => x / D);
  };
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
    // 렌더링한 카메라에서 땅(높이 46m)의 좌표를 되짚는 행렬
    const z = 46, V = [1.952747, -1.060684, 37.248947, 0.815646, 1.501625, 3.561912 * z - 69.867966, 0.430345, 0.792276, -0.432552 * z + 513.359802];
    const G = inv3(V);
    gl.uniformMatrix3fv(U.uGround, true, G);
    gl.uniform1f(U.uAspect, 16 / 9);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    load('amb'); load('mask');
  }
  function frame(now) {
    raf = requestAnimationFrame(frame);
    if (document.hidden || now - last < 30) return;
    const dt = Math.min(.1, (now - last) / 1000); last = now;
    load(`sun${sunPair[0] + 1}`); load(`sun${sunPair[1] + 1}`);
    if (goal.lit > .01) load('lights');
    if (!ready.amb || !ready.mask || (goal.lit > .3 && !ready.lights && !cur)) return;
    const T = (now - t0) / 1000;
    if (!cur) { cur = structuredClone(goal); if (!calm) { cur.lit = 0; cur.cover = goal.cover * .45; } }
    const go = (k, sec) => { const f = calm ? 1 : 1 - Math.exp(-dt / sec); cur[k] = Array.isArray(cur[k]) ? cur[k].map((v, i) => mix(v, goal[k][i], f)) : mix(cur[k], goal[k], f); };
    const quick = previewMin == null ? 1 : .35;
    go('amb', 1.2 * quick); go('sun', 1.2 * quick); go('lit', 2.4 * quick); go('cloud', 2); go('rain', 1.5); go('snow', 1.5); go('fog', 2); go('cover', goal.cover > cur.cover ? 7 : 3);
    if (sunPair.slice(0, 2).every((i) => ready[`sun${i + 1}`])) shown = sunPair;
    const haveSun = shown.slice(0, 2).every((i) => ready[`sun${i + 1}`]);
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
    const bind = (i, name) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, tex[ready[name] ? name : 'amb']); };
    bind(0, 'amb'); bind(1, `sun${shown[0] + 1}`); bind(2, `sun${shown[1] + 1}`); bind(3, 'lights'); bind(4, 'mask');
    const leave = leaveAt ? step(0, 1, (now - leaveAt) / 900) : 0;
    gl.uniform2f(U.uRes, W, H);
    const focus = [W < H ? mix(.46, .536, leave) : mix(.5, .536, leave), mix(.55, .375, leave)], zoom = calm ? 1.02 : 1.025 + .05 * Math.exp(-T / 3.2) + leave * .35;
    gl.uniform2fv(U.uFocus, focus); gl.uniform1f(U.uZoom, zoom);
    gl.uniform2f(U.uTilt, tilt[0] * .012, tilt[1] * .008);
    gl.uniform1f(U.uT, calm ? 0 : T);
    gl.uniform1f(U.uMix, shown[2]); gl.uniform1f(U.uLit, ready.lights ? cur.lit : 0);
    gl.uniform1f(U.uCloud, cur.cloud); gl.uniform1f(U.uRain, cur.rain); gl.uniform1f(U.uSnow, cur.snow); gl.uniform1f(U.uCover, cur.cover); gl.uniform1f(U.uFog, cur.fog); gl.uniform1f(U.uFlash, flash);
    gl.uniform3fv(U.uAmb, cur.amb); gl.uniform3fv(U.uSun, haveSun ? cur.sun : [0, 0, 0]);
    gl.uniform2f(U.uWind, clamp((e * .78 - n * .45) * ws * 1.6, -1.2, 1.2), ws);
    gl.uniform2f(U.uDrift, drift[0], drift[1]);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (walkers) {
      const ra = W / H, wide = 16 / 9, dull = Math.pow(cur.cloud, 1.6), EL = [11, 24, 38, 24, 11];
      const [a, b, t] = shown; sky = { az: mix(SUN_AZ[a], SUN_AZ[b], t), el: mix(EL[a], EL[b], t) };
      const bright = (x) => 1 - Math.exp(-1.62 * x), low = .76 * Math.sin(sky.el * Math.PI / 180), lit = cur.amb.map((x, i) => x * .72 + cur.sun[i] * low);
      const min = previewMin ?? minutesNow(), h = min / 60, HOURS = [[0, .10], [4.5, .06], [6.5, .45], [8.5, 1], [17.5, 1], [20, .62], [22.5, .25], [24, .10]];
      let i = 0; while (i < HOURS.length - 2 && h > HOURS[i + 1][0]) i++;
      const busy = mix(HOURS[i][1], HOURS[i + 1][1], clamp((h - HOURS[i][0]) / (HOURS[i + 1][0] - HOURS[i][0]))) * (1 - .45 * Math.max(cur.rain, cur.snow * .7)) * (goal.storm ? .5 : 1);
      walkers({ W, H, k: ra > wide ? [1, wide / ra] : [ra / wide, 1], zoom, focus, tilt: [tilt[0] * .012, tilt[1] * .008], amb: cur.amb, sun: haveSun ? cur.sun : [0, 0, 0], az: sky.az, el: sky.el,
        shadow: clamp(1 - .9 * dull) * clamp(cur.sun[0] * 6 + goal.moon * .7), ratio: lit.map((x, j) => Math.pow(bright(cur.amb[j] * .66) / Math.max(bright(x), 1e-4), 1 / 2.2)),
        lamp: 1 - step(-3.5, 1.5, sunAt(min).el), busy, rain: cur.rain, fog: cur.fog }, calm ? 0 : dt, T);
    } else if (!canvas.classList.contains('ready')) {
      const js = document.createElement('script'); js.src = `${DIR}walkers.js`;
      js.onload = () => { if (open) try { walkers = window.introWalkers(gl); } catch (err) { console.error('사람을 그리지 못했습니다', err); } };
      document.head.append(js);
    }
    canvas.classList.add('ready');
  }

  // ── 들어가기
  const outside = [...document.body.children].filter((x) => x !== el && x.tagName !== 'SCRIPT');
  function enter() {
    if (leaveAt) return;
    leaveAt = performance.now();
    el.classList.add('leaving');
    outside.forEach((x) => { x.inert = false; });
    try { sessionStorage.removeItem('introOpen'); } catch (_) { /* 저장소를 막아 둔 브라우저 */ }
    setTimeout(() => {
      open = false; cancelAnimationFrame(raf); clearInterval(tick); clearInterval(tickWx);
      gl?.getExtension('WEBGL_lose_context')?.loseContext();
      root.classList.remove('intro-open'); el.remove();
    }, calm ? 0 : 950);
  }
  $('.intro-enter').addEventListener('click', enter);
  el.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' || (ev.key === 'Enter' && ev.target === el)) enter(); ev.stopPropagation(); });
  if (!calm && matchMedia('(hover: hover)').matches) el.addEventListener('pointermove', (ev) => { tiltTo[0] = ev.clientX / innerWidth - .5; tiltTo[1] = ev.clientY / innerHeight - .5; });

  document.addEventListener('DOMContentLoaded', () => {
    if (!open || leaveAt) return;
    [...document.body.children].forEach((x) => { if (x !== el && x.tagName !== 'SCRIPT') { x.inert = true; outside.push(x); } });
    el.focus({ preventScroll: true });
  });
  aim(); paintText(); loadWeather();
  const tick = setInterval(() => { if (previewMin == null) aim(); paintText(); }, 10000);
  const tickWx = setInterval(loadWeather, 9e5);
  if (gl) { try { setup(); raf = requestAnimationFrame(frame); } catch (err) { console.error('첫 페이지를 그리지 못했습니다', err); } }
})();
