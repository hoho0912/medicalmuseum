// 첫 페이지의 움직임 요소.
// - 근경(closeup): 대한의원 구내·정문·창경궁 앞 큰길의 사람과 인력거(그림자·초롱·기름종이 우산).
// - 광역(wide): 1908년 한성전기 종로 전차(동서 복선 운행·그림자·야간 전조등 및 객실 불빛)와
//   창경궁 앞 큰길·대학천변 옛길의 야간 등불 행렬.
window.introWalkers = (gl) => {
  const PATHS = {"road":[[-175.5,-120.0,39.4],[-171.4,-119.7,39.4],[-167.2,-119.3,39.4],[-163.1,-118.9,39.4],[-159.0,-118.6,39.4],[-154.5,-117.1,40.01],[-150.0,-115.6,40.01],[-145.0,-114.2,40.61],[-140.0,-112.8,40.61],[-136.0,-111.4,41.22],[-132.0,-110.0,41.22],[-127.9,-108.7,41.83],[-123.9,-107.3,42.43],[-119.9,-105.9,42.43],[-115.8,-104.8,43.04],[-111.8,-103.7,43.64],[-107.8,-102.6,44.25],[-103.8,-101.5,45.46],[-99.7,-100.4,45.46],[-95.7,-98.9,46.07],[-91.7,-97.4,45.46],[-87.6,-95.9,45.46],[-83.6,-94.4,45.46],[-79.6,-92.9,46.07],[-75.5,-90.9,46.67],[-71.5,-88.9,46.67],[-67.5,-86.9,47.28],[-63.4,-84.9,47.28],[-59.4,-82.9,47.89],[-56.0,-80.7,48.49],[-52.7,-78.6,47.89],[-49.3,-76.4,48.49],[-45.9,-74.3,48.49],[-42.6,-72.1,48.49],[-39.2,-70.0,48.49],[-36.0,-67.2,48.49],[-32.8,-64.4,48.49],[-29.5,-61.6,48.49],[-26.3,-58.8,49.1],[-23.1,-56.0,49.1],[-20.1,-52.6,49.7],[-17.0,-49.2,49.7],[-14.0,-45.8,50.31],[-11.0,-42.4,50.92],[-8.4,-39.2,50.92],[-5.9,-36.0,51.52],[-3.4,-32.9,51.52],[-0.9,-29.7,51.52],[1.5,-26.4,52.13],[3.8,-23.2,52.13],[6.2,-19.9,52.13],[3.6,-16.3,52.13],[1.0,-12.7,52.13]],"street":[[-183.5,-50.0,41.22],[-182.7,-54.2,41.22],[-182.0,-58.4,41.22],[-181.2,-62.5,41.22],[-180.4,-66.7,41.22],[-179.6,-70.9,41.22],[-178.9,-75.1,41.22],[-178.1,-79.3,41.22],[-177.3,-83.5,41.22],[-176.5,-87.6,41.22],[-175.8,-91.8,41.22],[-175.0,-96.0,40.61],[-174.4,-99.8,40.61],[-173.8,-103.6,40.01],[-173.2,-107.4,40.01],[-172.6,-111.2,40.01],[-172.0,-115.0,39.4],[-171.0,-119.2,39.4],[-170.0,-123.3,39.4],[-169.0,-127.5,39.4],[-168.0,-131.7,39.4],[-167.0,-135.8,39.4],[-166.0,-140.0,38.8],[-165.2,-144.0,38.19],[-164.4,-148.0,38.19],[-163.6,-152.0,38.19],[-162.8,-156.0,38.19],[-161.9,-160.0,38.19],[-161.1,-164.0,38.19],[-160.3,-168.0,38.8],[-159.5,-172.0,38.19]],"res":[[-114.4,-102.5,43.64],[-111.6,-106.3,43.64],[-108.8,-110.1,44.25],[-106.0,-113.9,44.25],[-103.2,-117.7,44.25],[-100.4,-121.4,44.25],[-97.6,-125.2,44.25],[-94.8,-129.0,44.25],[-92.0,-132.8,44.25],[-89.5,-137.0,44.86],[-87.0,-141.3,44.86],[-84.5,-145.6,45.46],[-83.7,-149.5,46.07],[-82.9,-153.5,46.07],[-82.1,-157.5,45.46],[-81.2,-161.4,45.46],[-79.9,-166.2,46.07],[-78.6,-170.9,46.07],[-77.2,-175.7,45.46],[-72.7,-174.5,46.67],[-68.1,-173.3,47.28],[-63.6,-172.1,47.28],[-59.0,-170.6,47.28],[-54.4,-169.1,47.89],[-49.8,-167.7,47.89],[-45.2,-166.2,47.89],[-40.6,-164.7,47.89],[-35.9,-163.6,47.89],[-31.2,-162.5,48.49],[-26.5,-161.4,49.1],[-21.8,-160.3,48.49]],"school":[[-108.0,-102.7,44.25],[-114.2,-101.4,43.64],[-118.7,-97.1,43.04],[-121.2,-91.3,43.04]],"ward":[[-24.0,-2.0,52.13],[-27.3,1.5,52.13],[-30.6,5.1,52.13],[-33.9,8.6,52.13],[-37.3,12.0,52.13],[-40.8,15.4,52.13],[-44.2,18.8,52.13],[-46.8,22.9,52.13],[-49.4,26.9,52.13],[-52.0,31.0,52.13]],"yard":[[-18.0,-16.0,52.13],[-13.6,-15.2,52.13],[-9.1,-14.4,52.13],[-4.7,-13.6,52.13],[-0.2,-13.8,52.13],[4.2,-13.9,52.13],[8.7,-14.1,52.13],[13.1,-15.1,52.13],[17.5,-16.0,52.13],[21.9,-17.0,52.13]]};
  const TRAM_PATH = [[-1088.2,-891.3,4.3],[-1043.4,-889.6,4.32],[-996.0,-888.3,4.31],[-948.6,-886.9,4.41],[-901.9,-883.9,4.47],[-854.5,-884.0,4.6],[-806.9,-883.2,4.73],[-760.5,-887.0,4.89],[-713.2,-885.7,4.97],[-665.6,-886.4,5.02],[-618.8,-883.5,5.46],[-571.3,-882.4,5.53],[-524.0,-880.7,5.9],[-476.9,-878.7,6.04],[-430.3,-875.4,6.26],[-383.9,-871.5,6.33],[-336.9,-869.1,6.24],[-289.1,-868.6,5.93],[-243.0,-864.3,5.6],[-196.8,-860.0,5.07],[-149.7,-857.8,4.29],[-103.0,-854.9,3.4],[-56.9,-850.2,2.5],[-11.2,-844.7,1.66],[34.6,-839.5,0.98],[81.0,-835.6,0.67],[126.8,-830.5,1.1],[172.8,-825.6,2.39],[219.9,-823.5,3.26],[267.1,-821.6,3.42],[315.0,-821.6,3.07],[363.0,-821.6,2.59],[411.0,-821.6,2.22],[458.0,-819.4,2.1],[505.3,-817.6,2.22],[553.0,-818.3,2.53],[598.6,-814.3,3.1],[644.1,-811.3,3.83],[690.5,-807.5,4.78],[736.8,-807.9,5.75],[784.7,-807.9,6.88],[827.7,-808.8,7.81],[862.1,-812.6,8.05],[907.6,-810.1,8.12],[935.3,-778.2,9.68],[966.5,-746.8,9.57],[1011.3,-739.1,8.33],[1056.7,-732.8,7.56],[1102.6,-727.7,7.08],[1114.0,-726.4,6.99]];
  const WIDE_AVENUE = [[-105,-830,4.58],[-108,-700,6.21],[-112,-600,6.58],[-130,-450,8.65],[-155,-330,8.39],[-165,-220,8.25],[-180,-100,8.34],[-200,30,8.08],[-212,150,8.03],[-205,270,9.27],[-185,330,11.51],[-140,400,11.66],[-95,450,10.0],[0,510,8.79],[100,550,7.91],[200,585,8.95],[300,605,7.06],[420,690,7.85],[475,800,10.26],[470,900,11.84],[430,1000,15.73],[433,1030,17.01]];

  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t;
  const SIZE = 1.60;

  // ── 스프라이트 아틀라스(사람·인력거·우산 + 1908년 한성전기 종로 전차)
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 512;
  const g = cv.getContext('2d'), cells = {};
  const ell = (x, y, a, b, c) => { g.fillStyle = c; g.beginPath(); g.ellipse(x, y, a, b, 0, 0, 7); g.fill(); };
  const poly = (c, ...p) => { g.fillStyle = c; g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill(); };
  const limb = (c, w, ...p) => { g.strokeStyle = c; g.lineWidth = w; g.lineCap = 'round'; g.lineJoin = 'round'; g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
  const SKIN = '#c79a78', INK = '#1d1b1c';
  function person(kind, step) {
    const s = [0, 1, 0, -1][step], o = s * 7, arm = -s * 6;
    if (kind === 'gat' || kind === 'jade') {
      const coat = kind === 'jade' ? '#b7cbbf' : '#f3efe4', dark = kind === 'jade' ? '#8fa79a' : '#cfc8b8';
      limb('#ddd7c8', 5, [31, 60], [30 + o, 74]); limb('#c9c2b2', 5, [33, 60], [34 - o, 74]);
      poly(coat, [26, 27], [38, 27], [45, 66], [19, 66]); poly(dark, [33, 27], [38, 27], [45, 66], [35, 66]);
      limb(coat, 6, [27, 30], [24 + arm, 47]); limb(dark, 6, [37, 30], [40 - arm, 47]);
      ell(32, 20, 5, 6, SKIN); ell(32, 15, 13, 3.6, INK); poly(INK, [27, 15], [28, 5], [36, 5], [37, 15]);
    } else if (kind === 'chima' || kind === 'rose') {
      const skirt = kind === 'rose' ? '#a8565a' : '#3f5877', shade = kind === 'rose' ? '#84434a' : '#2f435e';
      poly(skirt, [27, 36], [37, 36], [47 + s, 74], [17 + s, 74]); poly(shade, [33, 36], [37, 36], [47 + s, 74], [36 + s, 74]);
      poly('#f5f0e2', [25, 26], [39, 26], [38, 38], [26, 38]); limb('#f5f0e2', 6, [27, 29], [24 + arm * .5, 42]); limb('#d8d0be', 6, [37, 29], [40 - arm * .5, 42]);
      ell(32, 19, 5, 6, SKIN); ell(32, 16, 5.6, 5, INK); ell(30, 21, 3, 3, INK);
    } else if (kind === 'jige') {
      limb('#e4decf', 6, [31, 50], [30 + o, 74]); limb('#cdc6b5', 6, [33, 50], [34 - o, 74]);
      poly('#efe9da', [26, 28], [38, 28], [39, 54], [25, 54]); limb('#d9d2c1', 6, [36, 31], [41 - arm, 46]);
      ell(33, 20, 5, 6, SKIN); ell(33, 16, 6, 4, '#e9e3d4');
      limb('#6b4a2c', 3, [22, 22], [25, 60]); poly('#8a6a3e', [8, 14], [25, 10], [27, 40], [12, 44]); limb('#5d4526', 2, [9, 22], [26, 19]); limb('#5d4526', 2, [10, 33], [27, 30]);
    } else if (kind === 'nurse') {
      poly('#fbf9f2', [27, 27], [37, 27], [44 + s, 72], [20 + s, 72]); poly('#d5d6d6', [33, 27], [37, 27], [44 + s, 72], [35 + s, 72]);
      limb('#fbf9f2', 6, [27, 30], [25 + arm * .6, 45]); ell(32, 19, 5, 6, SKIN); ell(32, 16, 5.6, 4.4, INK); ell(32, 12, 6, 3.4, '#ffffff');
    } else {
      limb('#2b2d33', 6, [31, 48], [30 + o, 74]); limb('#212329', 6, [33, 48], [34 - o, 74]);
      poly('#3a3d46', [25, 27], [39, 27], [40, 54], [24, 54]); limb('#3a3d46', 6, [27, 30], [24 + arm, 47]); limb('#2b2d33', 6, [37, 30], [40 - arm, 47]);
      ell(32, 20, 5, 6, SKIN); ell(32, 15, 9, 2.6, '#26241f'); poly('#26241f', [27, 15], [28, 8], [36, 8], [37, 15]);
    }
  }
  function rickshaw(step) {
    const s = [0, 1, 0, -1][step];
    limb('#3a2a20', 4, [58, 72], [124, 66]);
    poly('#5b2a22', [28, 54], [66, 54], [62, 78], [36, 78]);
    poly('#e9e3d3', [42, 40], [56, 40], [64, 60], [44, 62]); ell(50, 33, 5, 6, SKIN); ell(50, 28, 11, 3, INK); poly(INK, [46, 28], [47, 20], [54, 20], [55, 28]);
    g.fillStyle = '#1f1c1b'; g.beginPath(); g.moveTo(24, 58); g.quadraticCurveTo(16, 10, 56, 10); g.lineTo(68, 20); g.quadraticCurveTo(40, 20, 36, 58); g.fill();
    g.strokeStyle = '#231a16'; g.lineWidth = 4; g.beginPath(); g.arc(46, 82, 22, 0, 7); g.stroke();
    g.lineWidth = 1.6; for (let i = 0; i < 5; i++) { const a = i * .628 + step * .16; g.beginPath(); g.moveTo(46 - 21 * Math.cos(a), 82 - 21 * Math.sin(a)); g.lineTo(46 + 21 * Math.cos(a), 82 + 21 * Math.sin(a)); g.stroke(); }
    limb('#d8c9ae', 6, [118, 74], [117 + s * 11, 102]); limb('#bcae95', 6, [120, 74], [121 - s * 11, 102]);
    poly('#2f4258', [112, 48], [126, 48], [125, 78], [111, 78]); limb('#2f4258', 6, [122, 52], [124, 66]); ell(121, 40, 5, 6, SKIN);
    poly('#c8ad74', [106, 38], [121, 28], [136, 38]);
  }
  function streetcar() {
    // 1908년 한성전기 단차 목조 전차(180×96) — 붉은 갈색 차체 + 크림 상부 + 어두운 지붕 + 트롤리 폴
    limb('#2e2a26', 2.4, [88, 28], [52, 6]);
    poly('#2a292b', [26, 76], [154, 76], [150, 86], [30, 86]);           // 하부 대차
    ell(50, 86, 8, 7, '#1d1b1a'); ell(130, 86, 8, 7, '#1d1b1a');          // 차륜
    poly('#7e3622', [18, 52], [162, 52], [160, 78], [20, 78]);           // 목조 하부 차체
    poly('#efe7d4', [22, 34], [158, 34], [160, 52], [20, 52]);           // 창틀 상부
    for (let i = 0; i < 6; i++) {
      const wx = 30 + i * 21;
      poly('#3b4652', [wx, 38], [wx + 15, 38], [wx + 15, 50], [wx, 50]); // 객실 창
    }
    poly('#46423d', [16, 28], [164, 28], [160, 35], [20, 35]);           // 주 지붕
    poly('#625b52', [36, 20], [144, 20], [148, 28], [32, 28]);           // 채광 지붕(클레어스토리)
  }
  {
    let x = 0, y = 0;
    const put = (name, w, h, n, draw) => { cells[name] = []; for (let i = 0; i < n; i++) { if (x + w > 1024) { x = 0; y += h + 4; } g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.translate(x, y); draw(i); g.restore(); cells[name].push([x / 1024, y / 512, (x + w) / 1024, (y + h) / 512]); x += w + 4; } };
    for (const k of ['gat', 'jade', 'chima', 'rose', 'jige', 'nurse', 'suit']) put(k, 64, 80, 4, (i) => person(k, i));
    x = 0; y += 84;
    put('cart', 160, 112, 4, rickshaw);
    put('umb', 96, 48, 2, (idx) => {
      const base = idx === 0 ? '#7c6244' : '#4f4a45', hi = idx === 0 ? '#937654' : '#655f59', rib = idx === 0 ? '#55412b' : '#35312e';
      ell(48, 24, 42, 18, base); ell(46, 21, 35, 13, hi);
      for (let i = 0; i < 12; i++) limb(rib, 1.2, [48, 21], [48 + 41 * Math.cos(i * .5236), 24 + 17 * Math.sin(i * .5236)]);
      ell(48, 20, 4.5, 2.8, '#382a1e');
    });
    x = 0; y += 116;
    put('tram', 180, 96, 1, streetcar);
  }

  // ── 경로 거리 전처리
  const prepPath = (p) => { let d = 0; p.d = p.map((q, i) => (d += i ? Math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) : 0)); p.len = d; return p; };
  for (const k in PATHS) prepPath(PATHS[k]);
  prepPath(TRAM_PATH);
  prepPath(WIDE_AVENUE);
  const along = (p, s) => {
    let i = 1; while (i < p.length - 1 && p.d[i] < s) i++;
    const t = (s - p.d[i - 1]) / (p.d[i] - p.d[i - 1] || 1), a = p[i - 1], b = p[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t), (b[0] - a[0]) / l, (b[1] - a[1]) / l];
  };

  // ── 근경 보행자·인력거
  let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  const crowd = [];
  const add = (kind, path, speed, spread, still) => crowd.push({ kind, path: PATHS[path], s: rnd(), dir: rnd() < .5 ? 1 : -1, speed: speed * (.85 + rnd() * .3), off: (rnd() - .5) * 2 * spread, ph: rnd() * 9, still, lamp: rnd() < .75, rank: rnd(), umbIdx: rnd() < .55 ? 0 : 1 });
  const FOLK = ['gat', 'gat', 'chima', 'gat', 'jige', 'rose', 'jade', 'suit', 'gat', 'chima'];
  for (let i = 0; i < 18; i++) add(FOLK[i % 10], 'road', 1.5, 2.2);
  for (let i = 0; i < 16; i++) add(FOLK[(i * 3 + 1) % 10], 'street', 1.5, 4.8);
  for (let i = 0; i < 6; i++) add(FOLK[(i * 5 + 3) % 10], 'res', 1.25, 1.1);
  for (let i = 0; i < 4; i++) add('cart', 'road', 3.1, 1.2);
  for (let i = 0; i < 3; i++) add('cart', 'street', 3.3, 3.6);
  for (let i = 0; i < 4; i++) add(['gat', 'suit', 'jade', 'gat'][i], 'school', 1.2, 1.2);
  for (let i = 0; i < 3; i++) add('nurse', 'ward', 1.4, 1.2);
  for (let i = 0; i < 8; i++) add(FOLK[(i * 7 + 2) % 10], 'yard', .9, 2.8, i % 3 !== 0);

  // ── 광역 1908년 종로 전차 4대 (동행 2대 · 서행 2대, 복선 궤도 주행) + 창경궁 앞 큰길 야간 초롱 8점
  const trams = [
    { s: 0.14, dir: 1, speed: 24, trackOff: -2.0, ph: 0.4 },
    { s: 0.62, dir: 1, speed: 22, trackOff: -2.0, ph: 2.1 },
    { s: 0.36, dir: -1, speed: 23, trackOff: 2.0, ph: 4.0 },
    { s: 0.84, dir: -1, speed: 25, trackOff: 2.0, ph: 5.5 },
  ];
  const avenueWalkers = Array.from({ length: 8 }, (_, i) => ({
    s: (i + 0.3) / 8, dir: i % 2 === 0 ? 1 : -1, speed: 9 + (i % 3) * 2.5, off: (i % 2 ? 2.8 : -2.8), ph: i * 1.3,
  }));

  // ── WebGL (정점 레이아웃: p(2) + t(2) + c(4) + d(1) = 9 floats / 36 bytes)
  const VS = '#version 300 es\nin vec2 p;in vec2 t;in vec4 c;in float d;out vec2 vt;out vec4 vc;out float vd;void main(){vt=t;vc=c;vd=d;gl_Position=vec4(p,0.,1.);}';
  const FS = `#version 300 es
precision highp float;
in vec2 vt; in vec4 vc; in float vd; out vec4 o;
uniform sampler2D tA, tMask;
uniform int uMode;
uniform vec3 uRatio;
uniform vec2 uRes, uK, uFocus, uTilt;
uniform float uZoom;
void main(){
  vec2 q = vec2(gl_FragCoord.x / uRes.x, 1.0 - gl_FragCoord.y / uRes.y);
  vec2 uv = uFocus * (1.0 - uK / uZoom) + q * uK / uZoom;
  float md = texture(tMask, uv).b;
  uv += uTilt * (md - 0.35);
  float sceneD = texture(tMask, uv).b;
  float tol = (uMode == 0) ? 0.011 : 0.008;
  if (vd > sceneD + tol) discard;
  if (uMode == 0) {
    float a = 1. - smoothstep(.45, 1., abs(vt.y));
    a *= smoothstep(0., .04, vt.x) * (1. - smoothstep(.82, 1., vt.x)) * mix(1., .55, vt.x) * vc.a;
    o = vec4(mix(vec3(1.), uRatio, a), 1.);
  } else if (uMode == 1) {
    vec4 s = texture(tA, vt, -.6);
    if (s.a < .02) discard;
    vec3 k = pow(s.rgb / s.a, vec3(2.2)) * vc.rgb;
    o = vec4(pow(1. - exp(-1.62 * k), vec3(1. / 2.2)), 1.) * s.a * vc.a;
  } else {
    float r = length(vt);
    o = vec4(vc.rgb * (exp(-r * r * 5.) - .0067) * step(r, 1.) * vc.a, 0.);
  }
}`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  const U = {};
  for (const k of ['tA', 'tMask', 'uMode', 'uRatio', 'uRes', 'uK', 'uFocus', 'uTilt', 'uZoom']) U[k] = gl.getUniformLocation(prog, k);
  gl.useProgram(prog);
  gl.uniform1i(U.tA, 0);
  gl.uniform1i(U.tMask, 1);
  const vao = gl.createVertexArray(), vbo = gl.createBuffer();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  [['p', 2, 0], ['t', 2, 8], ['c', 4, 16], ['d', 1, 32]].forEach(([n, k, off]) => { const a = gl.getAttribLocation(prog, n); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, k, gl.FLOAT, false, 36, off); });
  gl.bindVertexArray(null);
  const atlas = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, atlas);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);

  return function draw(v, dt, T) {
    const VP = v.vp, EYE = v.eye, dNear = v.depthNear || 300, dSpan = v.depthSpan || 500;
    const at = (x, y, z) => {
      const w = VP[2][0] * x + VP[2][1] * y + VP[2][2] * z + VP[2][3];
      const far = ((v.view === 'wide' ? w : Math.hypot(x - EYE[0], y - EYE[1], z - EYE[2])) - dNear) / dSpan;
      const u = (VP[0][0] * x + VP[0][1] * y + VP[0][2] * z + VP[0][3]) / w * .5 + .5 - v.tilt[0] * (far - .35);
      const n = .5 - (VP[1][0] * x + VP[1][1] * y + VP[1][2] * z + VP[1][3]) / w * .5 - v.tilt[1] * (far - .35);
      const q = [(u - v.focus[0] * (1 - v.k[0] / v.zoom)) * v.zoom / v.k[0], (n - v.focus[1] * (1 - v.k[1] / v.zoom)) * v.zoom / v.k[1]];
      return [q[0] * 2 - 1, 1 - q[1] * 2, far];
    };
    const shade = [], body = [], glow = [];
    const quad = (list, a, b, c, d, ta, tb, tc, td, col, depth) => {
      for (const [p, t] of [[a, ta], [b, tb], [c, tc], [a, ta], [c, tc], [d, td]]) list.push(p[0], p[1], t[0], t[1], ...col, depth);
    };
    const az = v.az * Math.PI / 180, long = 1 / Math.tan(Math.max(v.el, 9) * Math.PI / 180), sx = -Math.sin(az), sy = -Math.cos(az);

    if (v.view === 'wide') {
      // ── 광역 시점: 1908년 한성전기 종로 전차 4대 + 창경궁 앞 큰길 야간 초롱 행렬
      const cell = cells.tram[0];
      for (const tr of trams) {
        tr.s += tr.dir * tr.speed * dt / TRAM_PATH.len;
        if (tr.s > 1) tr.s -= 1;
        else if (tr.s < 0) tr.s += 1;
        const [bx, by, bz, dx, dy] = along(TRAM_PATH, tr.s * TRAM_PATH.len);
        const x = bx - dy * tr.trackOff, y = by + dx * tr.trackOff, z = bz + 0.25;
        const ends = Math.min(tr.s, 1 - tr.s) * TRAM_PATH.len;
        const mist = 1 - v.fog * clamp(((Math.hypot(x - EYE[0], y - EYE[1], z - EYE[2]) - dNear) / dSpan) * .92);
        const alpha = clamp(ends / 55) * mist;
        if (alpha < .02) continue;

        // 건축모형 축척에서 전차가 또렷이 읽히도록 실물 대비 소폭 강조(높이 14m, 길이 ~26m 모형 미니어처 크기)
        const h = 15.0;
        const foot = at(x, y, z), top = at(x, y, z + h);
        const tall = top[1] - foot[1], wide = tall * v.H / v.W * (180 / 96), base = foot[1] - tall * .06;
        const right = at(x + dx * tr.dir, y + dy * tr.dir, z)[0] >= foot[0];
        const [u0, v0, u1, v1] = right ? cell : [cell[2], cell[1], cell[0], cell[3]];
        if (v.shadow > .02) {
          const L = h * long * .85, hw = 5.5, px = -sy * hw, py = sx * hw;
          const p0 = at(x + px, y + py, z), p1 = at(x - px, y - py, z);
          const p2 = at(x + sx * L - px, y + sy * L - py, z), p3 = at(x + sx * L + px, y + sy * L + py, z);
          quad(shade, p0, p1, p2, p3, [0, 1], [0, -1], [1, -1], [1, 1], [1, 1, 1, v.shadow * alpha], (p0[2] + p2[2]) * 0.5);
        }
        const warm = v.lamp * .42;
        const col = [0, 1, 2].map((i) => v.amb[i] * .88 + v.sun[i] * .58 + warm * [1.0, .62, .26][i]);
        quad(body, [foot[0] - wide / 2, top[1]], [foot[0] + wide / 2, top[1]], [foot[0] + wide / 2, base], [foot[0] - wide / 2, base], [u0, v0], [u1, v0], [u1, v1], [u0, v1], [...col, alpha], foot[2]);

        if (v.lamp > .15) {
          const k = v.lamp * alpha * (1 + .05 * Math.sin(T * 4.5 + tr.ph));
          // 객실 내부 따뜻한 호박빛 + 진행 방향 전조등 바닥 광원
          const R = 18.0, G = (u, w) => at(x + u * R, y + w * R, z + 0.5);
          quad(glow, G(-1, -1), G(1, -1), G(1, 1), G(-1, 1), [-1, -1], [1, -1], [1, 1], [-1, 1], [1.0, .64, .28, .45 * k], foot[2]);
          const hx = x + dx * tr.dir * 16.0, hy = y + dy * tr.dir * 16.0;
          const hc = at(hx, hy, z + 4.5), hr = tall * .42, hrw = hr * v.H / v.W;
          quad(glow, [hc[0] - hrw, hc[1] - hr], [hc[0] + hrw, hc[1] - hr], [hc[0] + hrw, hc[1] + hr], [hc[0] - hrw, hc[1] + hr], [-1, -1], [1, -1], [1, 1], [-1, 1], [1.55, 1.12, .62, .85 * k], hc[2]);
        }
      }
      // 야간 창경궁 앞 큰길·혜화문 방향 은은한 이동 초롱불
      if (v.lamp > .2) {
        for (const aw of avenueWalkers) {
          aw.s += aw.dir * aw.speed * dt / WIDE_AVENUE.len;
          if (aw.s > 1 || aw.s < 0) { aw.dir *= -1; aw.s = clamp(aw.s); }
          const [bx, by, bz, dx, dy] = along(WIDE_AVENUE, aw.s * WIDE_AVENUE.len);
          const x = bx - dy * aw.off, y = by + dx * aw.off, z = bz + 3.0;
          const c = at(x, y, z);
          const mist = 1 - v.fog * clamp(c[2] * .92);
          const k = v.lamp * v.busy * mist * (0.85 + .15 * Math.sin(T * 3.8 + aw.ph));
          const r = 0.0085, rw = r * v.H / v.W;
          quad(glow, [c[0] - rw, c[1] - r], [c[0] + rw, c[1] - r], [c[0] + rw, c[1] + r], [c[0] - rw, c[1] + r], [-1, -1], [1, -1], [1, 1], [-1, 1], [1.3, .82, .38, .65 * k], c[2]);
        }
      }
    } else {
      // ── 근경 시점: 대한의원 구내·정문·창경궁 앞 큰길 보행자 및 인력거
      const shown = [];
      for (const m of crowd) {
        if (!m.still) { m.s += m.dir * m.speed * dt / m.path.len; if (m.s > 1 || m.s < 0) { m.dir *= -1; m.s = clamp(m.s); } }
        const want = m.rank < v.busy * (m.kind === 'nurse' ? 1.2 : 1) ? 1 : 0; m.on = m.on == null ? want : m.on + (want - m.on) * Math.min(1, dt * .8);
        if (m.on < .02) continue;
        const [x, y, z, dx, dy] = along(m.path, m.s * m.path.len), ends = Math.min(m.s, 1 - m.s) * m.path.len;
        shown.push({ m, x: x - dy * m.off, y: y + dx * m.off, z, dx: dx * m.dir, dy: dy * m.dir, a: m.on * (m.still ? 1 : clamp(ends / 3)) });
      }
      shown.sort((a, b) => (b.x * .43 + b.y * .79) - (a.x * .43 + a.y * .79));
      for (const { m, x, y, z, dx, dy, a } of shown) {
        const cart = m.kind === 'cart', gait = m.still ? 0 : Math.floor((T * m.speed * 1.25 + m.ph) % 4), h = (cart ? 2.55 : 1.95) * SIZE;
        const foot = at(x, y, z), top = at(x, y, z + h), tall = top[1] - foot[1], wide = tall * v.H / v.W * (cart ? 160 / 112 : 64 / 80), base = foot[1] - tall * (cart ? .07 : .05);
        const right = at(x + dx, y + dy, z)[0] >= foot[0], cell = cells[m.kind][gait], [u0, v0, u1, v1] = right ? cell : [cell[2], cell[1], cell[0], cell[3]];
        const mist = 1 - v.fog * clamp(foot[2] * .95 + .04), alpha = a * mist;
        const depth = foot[2];
        if (v.shadow > .02) {
          const L = h * long * .92, hw = (cart ? 1.0 : .30) * SIZE, px = -sy * hw, py = sx * hw, mid = cart ? .2 : 0, bx = x + dx * mid, by = y + dy * mid;
          const p0 = at(bx + px, by + py, z), p1 = at(bx - px, by - py, z), p2 = at(bx + sx * L - px, by + sy * L - py, z), p3 = at(bx + sx * L + px, by + sy * L + py, z);
          quad(shade, p0, p1, p2, p3, [0, 1], [0, -1], [1, -1], [1, 1], [1, 1, 1, v.shadow * alpha], (p0[2] + p2[2]) * 0.5);
        }
        const lamp = v.lamp * (cart || m.lamp ? 1 : .15), warm = lamp * .20;
        const col = [0, 1, 2].map((i) => v.amb[i] * .80 + v.sun[i] * .52 + warm * [1, .56, .25][i]);
        quad(body, [foot[0] - wide / 2, top[1]], [foot[0] + wide / 2, top[1]], [foot[0] + wide / 2, base], [foot[0] - wide / 2, base], [u0, v0], [u1, v0], [u1, v1], [u0, v1], [...col, alpha], depth);
        if (v.rain > .2 && !cart && m.rank * 7 % 1 < .75) {
          const c = cells.umb[m.umbIdx], uy = top[1] - tall * .02, uw = wide * .72, uh = uw * .48 * v.W / v.H;
          quad(body, [foot[0] - uw, uy + uh], [foot[0] + uw, uy + uh], [foot[0] + uw, uy - uh], [foot[0] - uw, uy - uh], [c[0], c[1]], [c[2], c[1]], [c[2], c[3]], [c[0], c[3]], [...col, alpha], top[2]);
        }
        if (lamp > .2) {
          const sway = m.still ? 0 : Math.sin(T * m.speed * 3 + m.ph) * .12, fx = x + dx * (cart ? 2.4 : .75) + dy * .3, fy = y + dy * (cart ? 2.4 : .75) - dx * .3, k = lamp * alpha * (1 + .07 * Math.sin(T * 5 + m.ph * 9));
          const R = 5.2, G = (u, w) => at(fx + u * R, fy + w * R, z);
          quad(glow, G(-1, -1), G(1, -1), G(1, 1), G(-1, 1), [-1, -1], [1, -1], [1, 1], [-1, 1], [1, .58, .25, .36 * k], depth);
          const c = at(fx, fy, z + 1.15 * SIZE + sway), r = tall * .24, rw = r * v.H / v.W;
          quad(glow, [c[0] - rw, c[1] - r], [c[0] + rw, c[1] - r], [c[0] + rw, c[1] + r], [c[0] - rw, c[1] + r], [-1, -1], [1, -1], [1, 1], [-1, 1], [1.5, 1.08, .58, k], c[2]);
        }
      }
    }

    gl.useProgram(prog); gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, atlas);
    gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, v.maskTex);
    gl.uniform2f(U.uRes, v.W, v.H);
    gl.uniform2fv(U.uK, v.k);
    gl.uniform2fv(U.uFocus, v.focus);
    gl.uniform2fv(U.uTilt, v.tilt);
    gl.uniform1f(U.uZoom, v.zoom);
    gl.enable(gl.BLEND); gl.uniform3fv(U.uRatio, v.ratio);
    [[shade, gl.DST_COLOR, gl.ZERO], [body, gl.ONE, gl.ONE_MINUS_SRC_ALPHA], [glow, gl.ONE, gl.ONE]].forEach(([list, a, b], i) => {
      if (!list.length) return;
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(list), gl.STREAM_DRAW); gl.blendFunc(a, b); gl.uniform1i(U.uMode, i); gl.drawArrays(gl.TRIANGLES, 0, list.length / 9);
    });
    gl.disable(gl.BLEND); gl.bindVertexArray(null);
  };
};
