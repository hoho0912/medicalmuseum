// 첫 페이지의 사람과 인력거. 모형 위의 길을 오가며, 낮에는 해의 방향으로 그림자를 드리우고 밤에는 초롱을 든다.
// intro.js 가 첫 그림을 그린 뒤에 불러온다. 그림 파일은 쓰지 않고 브라우저에서 그린다.
// 길 좌표는 [동쪽 m, 북쪽 m, 높이 m] — 정문~본관 진입로와 창경궁 앞 큰길은 viewer/data/vectors.json 의 1기 길이다.
window.introWalkers = (gl) => {
  const PATHS = {"road":[[-173.0,-120.5,38.8],[-168.9,-119.9,38.8],[-164.8,-119.4,38.8],[-160.7,-118.7,39.97],[-156.7,-117.8,40.01],[-152.7,-116.5,40.01],[-148.8,-115.3,40.01],[-144.8,-114.1,40.01],[-140.8,-113.0,40.8],[-136.9,-111.7,41.22],[-133.0,-110.4,41.22],[-129.0,-109.0,41.22],[-125.1,-107.7,41.8],[-121.2,-106.5,42.43],[-117.2,-105.2,42.43],[-113.2,-104.1,43.64],[-109.2,-103.0,43.64],[-105.3,-101.8,44.86],[-101.3,-100.6,44.86],[-97.4,-99.4,44.86],[-93.4,-98.0,44.86],[-89.5,-96.6,44.86],[-85.7,-95.1,45.88],[-81.8,-93.6,46.07],[-78.0,-91.9,46.07],[-74.3,-90.2,46.09],[-70.5,-88.4,47.28],[-66.8,-86.6,47.28],[-63.2,-84.6,47.28],[-59.5,-82.6,47.28],[-56.0,-80.5,47.88],[-52.4,-78.4,48.49],[-48.9,-76.2,48.49],[-45.5,-73.9,48.49],[-42.1,-71.5,48.49],[-38.7,-69.1,48.49],[-35.5,-66.5,48.49],[-32.3,-63.9,48.49],[-29.1,-61.2,48.49],[-26.1,-58.4,48.49],[-23.1,-55.5,48.81],[-20.2,-52.6,49.7],[-17.4,-49.5,49.7],[-14.6,-46.4,49.7],[-11.9,-43.3,49.81],[-9.3,-40.1,50.92],[-6.6,-36.9,50.92],[-4.1,-33.7,50.92],[-1.5,-30.4,50.92],[1.0,-27.1,51.37],[3.4,-23.8,52.13],[4.7,-19.9,52.13],[3.5,-16.1,52.13],[1.1,-12.7,52.13]],"street":[[-187.5,-12.0,41.22],[-187.1,-16.1,41.22],[-186.6,-20.3,41.22],[-186.2,-24.4,41.22],[-185.8,-28.6,41.22],[-185.3,-32.7,41.22],[-184.9,-36.9,41.22],[-184.3,-41.0,41.22],[-183.8,-45.1,41.22],[-183.2,-49.2,41.22],[-182.6,-53.4,41.22],[-181.9,-57.5,41.22],[-181.3,-61.6,41.22],[-180.6,-65.7,41.22],[-179.8,-69.8,41.22],[-179.1,-73.9,41.22],[-178.3,-78.0,41.22],[-177.6,-82.1,41.22],[-176.8,-86.2,41.22],[-176.1,-90.3,41.22],[-175.4,-94.4,40.01],[-174.7,-98.5,40.01],[-174.0,-102.6,40.01],[-173.3,-106.7,40.01],[-172.6,-110.8,40.01],[-171.8,-114.9,40.01],[-170.9,-119.0,38.8],[-170.0,-123.1,38.8],[-169.1,-127.1,38.8],[-168.1,-131.2,38.8],[-167.2,-135.2,38.8],[-166.3,-139.3,38.8],[-165.4,-143.4,38.8],[-164.5,-147.5,37.58],[-163.7,-151.5,37.58],[-162.8,-155.6,37.58],[-162.0,-159.7,37.58],[-161.2,-163.8,38.8],[-160.4,-167.9,38.8],[-159.7,-172.0,37.83],[-158.9,-176.1,37.58],[-158.2,-180.2,37.58],[-157.5,-184.3,37.58],[-156.9,-188.4,37.58],[-156.2,-192.5,37.58],[-155.6,-196.6,37.58]],"school":[[-108.0,-102.7,43.64],[-114.2,-101.4,43.64],[-118.7,-97.1,42.43],[-121.2,-91.3,43.64]],"ward":[[-24.0,-2.0,52.13],[-27.2,1.6,52.13],[-30.5,5.2,52.13],[-33.9,8.6,52.13],[-37.3,12.0,52.13],[-40.9,15.3,52.13],[-44.2,18.8,52.13],[-47.2,22.6,52.13],[-49.7,26.7,52.13],[-52.0,31.0,52.13]],"yard":[[-18.0,-16.0,52.13],[-13.6,-15.1,52.13],[-9.2,-14.1,52.13],[-4.7,-13.6,52.13],[-0.2,-13.4,52.13],[4.2,-13.6,52.13],[8.7,-14.1,52.13],[13.2,-14.9,52.13],[17.5,-15.9,52.13],[21.9,-17.0,52.13]]};
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t;
  const VP = [[1.952747, -1.060684, 0, 37.248947], [.815646, 1.501625, 3.561912, -69.867966], [.430345, .792276, -.432552, 513.359802]];
  const EYE = [-232, -392, 238], SIZE = 1.62;      // 건축모형의 사람처럼 조금 크게 만든다

  // ── 사람 그림(작은 칸 64×80, 인력거 160×112)을 캔버스에 그려 둔다
  const cv = document.createElement('canvas'); cv.width = 1024; cv.height = 512;
  const g = cv.getContext('2d'), cells = {};
  const ell = (x, y, a, b, c) => { g.fillStyle = c; g.beginPath(); g.ellipse(x, y, a, b, 0, 0, 7); g.fill(); };
  const poly = (c, ...p) => { g.fillStyle = c; g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.closePath(); g.fill(); };
  const limb = (c, w, ...p) => { g.strokeStyle = c; g.lineWidth = w; g.lineCap = 'round'; g.lineJoin = 'round'; g.beginPath(); p.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke(); };
  const SKIN = '#c79a78', INK = '#1d1b1c';
  function person(kind, step) {                     // 발은 (32,76), 키는 약 66칸
    const s = [0, 1, 0, -1][step], o = s * 7, arm = -s * 6;
    if (kind === 'gat' || kind === 'jade') {        // 두루마기에 갓
      const coat = kind === 'jade' ? '#b7cbbf' : '#f3efe4', dark = kind === 'jade' ? '#8fa79a' : '#cfc8b8';
      limb('#ddd7c8', 5, [31, 60], [30 + o, 74]); limb('#c9c2b2', 5, [33, 60], [34 - o, 74]);
      poly(coat, [26, 27], [38, 27], [45, 66], [19, 66]); poly(dark, [33, 27], [38, 27], [45, 66], [35, 66]);
      limb(coat, 6, [27, 30], [24 + arm, 47]); limb(dark, 6, [37, 30], [40 - arm, 47]);
      ell(32, 20, 5, 6, SKIN); ell(32, 15, 13, 3.6, INK); poly(INK, [27, 15], [28, 5], [36, 5], [37, 15]);
    } else if (kind === 'chima' || kind === 'rose') { // 저고리와 치마
      const skirt = kind === 'rose' ? '#a8565a' : '#3f5877', shade = kind === 'rose' ? '#84434a' : '#2f435e';
      poly(skirt, [27, 36], [37, 36], [47 + s, 74], [17 + s, 74]); poly(shade, [33, 36], [37, 36], [47 + s, 74], [36 + s, 74]);
      poly('#f5f0e2', [25, 26], [39, 26], [38, 38], [26, 38]); limb('#f5f0e2', 6, [27, 29], [24 + arm * .5, 42]); limb('#d8d0be', 6, [37, 29], [40 - arm * .5, 42]);
      ell(32, 19, 5, 6, SKIN); ell(32, 16, 5.6, 5, INK); ell(30, 21, 3, 3, INK);
    } else if (kind === 'jige') {                   // 지게를 진 사람
      limb('#e4decf', 6, [31, 50], [30 + o, 74]); limb('#cdc6b5', 6, [33, 50], [34 - o, 74]);
      poly('#efe9da', [26, 28], [38, 28], [39, 54], [25, 54]); limb('#d9d2c1', 6, [36, 31], [41 - arm, 46]);
      ell(33, 20, 5, 6, SKIN); ell(33, 16, 6, 4, '#e9e3d4');
      limb('#6b4a2c', 3, [22, 22], [25, 60]); poly('#8a6a3e', [8, 14], [25, 10], [27, 40], [12, 44]); limb('#5d4526', 2, [9, 22], [26, 19]); limb('#5d4526', 2, [10, 33], [27, 30]);
    } else if (kind === 'nurse') {                  // 흰 옷에 흰 모자를 쓴 간호부
      poly('#fbf9f2', [27, 27], [37, 27], [44 + s, 72], [20 + s, 72]); poly('#d5d6d6', [33, 27], [37, 27], [44 + s, 72], [35 + s, 72]);
      limb('#fbf9f2', 6, [27, 30], [25 + arm * .6, 45]); ell(32, 19, 5, 6, SKIN); ell(32, 16, 5.6, 4.4, INK); ell(32, 12, 6, 3.4, '#ffffff');
    } else {                                        // 양복에 중절모
      limb('#2b2d33', 6, [31, 48], [30 + o, 74]); limb('#212329', 6, [33, 48], [34 - o, 74]);
      poly('#3a3d46', [25, 27], [39, 27], [40, 54], [24, 54]); limb('#3a3d46', 6, [27, 30], [24 + arm, 47]); limb('#2b2d33', 6, [37, 30], [40 - arm, 47]);
      ell(32, 20, 5, 6, SKIN); ell(32, 15, 9, 2.6, '#26241f'); poly('#26241f', [27, 15], [28, 8], [36, 8], [37, 15]);
    }
  }
  function rickshaw(step) {                         // 오른쪽으로 간다. 바퀴의 땅은 y=104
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
  {
    let x = 0, y = 0;
    const put = (name, w, h, n, draw) => { cells[name] = []; for (let i = 0; i < n; i++) { if (x + w > 1024) { x = 0; y += h + 4; } g.save(); g.beginPath(); g.rect(x, y, w, h); g.clip(); g.translate(x, y); draw(i); g.restore(); cells[name].push([x / 1024, y / 512, (x + w) / 1024, (y + h) / 512]); x += w + 4; } };
    for (const k of ['gat', 'jade', 'chima', 'rose', 'jige', 'nurse', 'suit']) put(k, 64, 80, 4, (i) => person(k, i));
    x = 0; y += 84;
    put('cart', 160, 112, 4, rickshaw);
    put('umb', 96, 48, 1, () => { ell(48, 24, 44, 19, '#a8783c'); ell(46, 21, 38, 14, '#c39450'); for (let i = 0; i < 12; i++) limb('#7c5526', 1.4, [48, 21], [48 + 43 * Math.cos(i * .5236), 24 + 18 * Math.sin(i * .5236)]); ell(48, 20, 5, 3, '#4d3216'); });
  }

  // ── 사람마다의 길과 걸음
  let seed = 7; const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
  for (const k in PATHS) { const p = PATHS[k]; let d = 0; p.d = p.map((q, i) => (d += i ? Math.hypot(q[0] - p[i - 1][0], q[1] - p[i - 1][1]) : 0)); p.len = d; }
  const along = (p, s) => { let i = 1; while (i < p.length - 1 && p.d[i] < s) i++; const t = (s - p.d[i - 1]) / (p.d[i] - p.d[i - 1] || 1), a = p[i - 1], b = p[i], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t), (b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
  const crowd = [];
  const add = (kind, path, speed, spread, still) => crowd.push({ kind, path: PATHS[path], s: rnd(), dir: rnd() < .5 ? 1 : -1, speed: speed * (.85 + rnd() * .3), off: (rnd() - .5) * 2 * spread, ph: rnd() * 9, still, lamp: rnd() < .75, rank: rnd() });
  const FOLK = ['gat', 'gat', 'chima', 'gat', 'jige', 'rose', 'jade', 'suit', 'gat', 'chima'];
  for (let i = 0; i < 20; i++) add(FOLK[i % 10], 'road', 1.5, 2.4);
  for (let i = 0; i < 20; i++) add(FOLK[(i * 3 + 1) % 10], 'street', 1.5, 5.5);
  for (let i = 0; i < 4; i++) add('cart', 'road', 3.1, 1.3);
  for (let i = 0; i < 4; i++) add('cart', 'street', 3.3, 4);
  for (let i = 0; i < 4; i++) add(['gat', 'suit', 'jade', 'gat'][i], 'school', 1.2, 1.4);
  for (let i = 0; i < 3; i++) add('nurse', 'ward', 1.4, 1.2);
  for (let i = 0; i < 9; i++) add(FOLK[(i * 7 + 2) % 10], 'yard', .9, 3, i % 3 !== 0);

  // ── WebGL
  const VS = '#version 300 es\nin vec2 p;in vec2 t;in vec4 c;out vec2 vt;out vec4 vc;void main(){vt=t;vc=c;gl_Position=vec4(p,0.,1.);}';
  const FS = `#version 300 es
precision highp float; in vec2 vt; in vec4 vc; out vec4 o; uniform sampler2D tA; uniform int uMode; uniform vec3 uRatio;
void main(){
  if(uMode==0){ float a=1.-smoothstep(.45,1.,abs(vt.y)); a*=smoothstep(0.,.04,vt.x)*(1.-smoothstep(.82,1.,vt.x))*mix(1.,.55,vt.x)*vc.a; o=vec4(mix(vec3(1.),uRatio,a),1.); }
  else if(uMode==1){ vec4 s=texture(tA,vt,-.6); if(s.a<.02) discard; vec3 k=pow(s.rgb/s.a,vec3(2.2))*vc.rgb; o=vec4(pow(1.-exp(-1.62*k),vec3(1./2.2)),1.)*s.a*vc.a; }
  else { float r=length(vt); o=vec4(vc.rgb*(exp(-r*r*5.)-.0067)*step(r,1.)*vc.a,0.); }
}`;
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const prog = gl.createProgram(); gl.attachShader(prog, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FS)); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(prog));
  const uMode = gl.getUniformLocation(prog, 'uMode'), uRatio = gl.getUniformLocation(prog, 'uRatio');
  const vao = gl.createVertexArray(), vbo = gl.createBuffer();
  gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  [['p', 2, 0], ['t', 2, 8], ['c', 4, 16]].forEach(([n, k, off]) => { const a = gl.getAttribLocation(prog, n); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, k, gl.FLOAT, false, 32, off); });
  gl.bindVertexArray(null);
  const atlas = gl.createTexture(); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, atlas);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);

  // v: intro.js 가 그 순간의 화면 자리(k, zoom, focus, tilt)와 빛(amb, sun, az, el, lamp, busy, rain, fog)을 넘긴다
  return function draw(v, dt, T) {
    const at = (x, y, z) => {                       // 모형의 좌표 → 화면 좌표(-1~1)
      const w = VP[2][0] * x + VP[2][1] * y + VP[2][2] * z + VP[2][3];
      const far = (Math.hypot(x - EYE[0], y - EYE[1], z - EYE[2]) - 300) / 500;
      const u = (VP[0][0] * x + VP[0][1] * y + VP[0][2] * z + VP[0][3]) / w * .5 + .5 - v.tilt[0] * (far - .35);
      const n = .5 - (VP[1][0] * x + VP[1][1] * y + VP[1][2] * z + VP[1][3]) / w * .5 - v.tilt[1] * (far - .35);
      const q = [(u - v.focus[0] * (1 - v.k[0] / v.zoom)) * v.zoom / v.k[0], (n - v.focus[1] * (1 - v.k[1] / v.zoom)) * v.zoom / v.k[1]];
      return [q[0] * 2 - 1, 1 - q[1] * 2, far];
    };
    const shade = [], body = [], glow = [];
    const quad = (list, a, b, c, d, ta, tb, tc, td, col) => { for (const [p, t] of [[a, ta], [b, tb], [c, tc], [a, ta], [c, tc], [d, td]]) list.push(p[0], p[1], t[0], t[1], ...col); };
    const az = v.az * Math.PI / 180, long = 1 / Math.tan(Math.max(v.el, 9) * Math.PI / 180), sx = -Math.sin(az), sy = -Math.cos(az);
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
      const mist = 1 - v.fog * clamp(foot[2] * .95 + .12), alpha = a * mist;
      if (v.shadow > .02) {                         // 해의 반대쪽으로 눕는 그림자
        const L = h * long * .92, hw = (cart ? 1.0 : .30) * SIZE, px = -sy * hw, py = sx * hw, mid = cart ? .2 : 0, bx = x + dx * mid, by = y + dy * mid;
        quad(shade, at(bx + px, by + py, z), at(bx - px, by - py, z), at(bx + sx * L - px, by + sy * L - py, z), at(bx + sx * L + px, by + sy * L + py, z), [0, 1], [0, -1], [1, -1], [1, 1], [1, 1, 1, v.shadow * alpha]);
      }
      const lamp = v.lamp * (cart || m.lamp ? 1 : .15), warm = lamp * .20;
      const col = [0, 1, 2].map((i) => v.amb[i] * .80 + v.sun[i] * .52 + warm * [1, .56, .25][i]);
      quad(body, [foot[0] - wide / 2, top[1]], [foot[0] + wide / 2, top[1]], [foot[0] + wide / 2, base], [foot[0] - wide / 2, base], [u0, v0], [u1, v0], [u1, v1], [u0, v1], [...col, alpha]);
      if (v.rain > .2 && !cart && m.rank * 7 % 1 < .8) {     // 비가 오면 기름종이 우산을 쓴다
        const c = cells.umb[0], uy = top[1] - tall * .02, uw = wide * .86, uh = uw * .5 * v.W / v.H;
        quad(body, [foot[0] - uw, uy + uh], [foot[0] + uw, uy + uh], [foot[0] + uw, uy - uh], [foot[0] - uw, uy - uh], [c[0], c[1]], [c[2], c[1]], [c[2], c[3]], [c[0], c[3]], [...col, alpha]);
      }
      if (lamp > .2) {                              // 초롱: 손에 든 불빛과 땅에 번지는 빛
        const sway = m.still ? 0 : Math.sin(T * m.speed * 3 + m.ph) * .12, fx = x + dx * (cart ? 2.4 : .75) + dy * .3, fy = y + dy * (cart ? 2.4 : .75) - dx * .3, k = lamp * alpha * (1 + .07 * Math.sin(T * 5 + m.ph * 9));
        const R = 5.2, G = (u, w) => at(fx + u * R, fy + w * R, z);
        quad(glow, G(-1, -1), G(1, -1), G(1, 1), G(-1, 1), [-1, -1], [1, -1], [1, 1], [-1, 1], [1, .58, .25, .36 * k]);
        const c = at(fx, fy, z + 1.15 * SIZE + sway), r = tall * .24, rw = r * v.H / v.W;
        quad(glow, [c[0] - rw, c[1] - r], [c[0] + rw, c[1] - r], [c[0] + rw, c[1] + r], [c[0] - rw, c[1] + r], [-1, -1], [1, -1], [1, 1], [-1, 1], [1.5, 1.08, .58, k]);
      }
    }
    gl.useProgram(prog); gl.bindVertexArray(vao); gl.bindBuffer(gl.ARRAY_BUFFER, vbo); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, atlas);
    gl.enable(gl.BLEND); gl.uniform3fv(uRatio, v.ratio);
    [[shade, gl.DST_COLOR, gl.ZERO], [body, gl.ONE, gl.ONE_MINUS_SRC_ALPHA], [glow, gl.ONE, gl.ONE]].forEach(([list, a, b], i) => {
      if (!list.length) return;
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(list), gl.STREAM_DRAW); gl.blendFunc(a, b); gl.uniform1i(uMode, i); gl.drawArrays(gl.TRIANGLES, 0, list.length / 8);
    });
    gl.disable(gl.BLEND); gl.bindVertexArray(null);
  };
};
