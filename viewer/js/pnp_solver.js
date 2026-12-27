/**
 * Browser-Side Exact Shift-Lens / Tilted PnP Solver & Interactive Photo-3D Matcher.
 * Matches Three.js camera.lookAt(target) + applyCalibratedPhotoProjection() 1-to-1 in < 80ms.
 */

const WINDS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];

export function projectPointShiftLens(pt3d, camPos, azDeg, pitchDeg, hfovDeg, cxNorm, cyNorm, aspect) {
  const az = (azDeg * Math.PI) / 180;
  const el = (pitchDeg * Math.PI) / 180;
  const cp = Math.cos(el);
  const fx = Math.sin(az) * cp;
  const fy = Math.sin(el);
  const fz = -Math.cos(az) * cp;

  const rl = Math.hypot(-fz, fx);
  if (rl < 1e-8) return null;
  const rx = -fz / rl, ry = 0, rz = fx / rl;
  const ux = ry * fz - rz * fy;
  const uy = rz * fx - rx * fz;
  const uz = rx * fy - ry * fx;

  const dx = pt3d[0] - camPos[0];
  const dy = pt3d[1] - camPos[1];
  const dz = pt3d[2] - camPos[2];

  const xCam = dx * rx + dy * ry + dz * rz;
  const yCam = dx * ux + dy * uy + dz * uz;
  const d = dx * fx + dy * fy + dz * fz;
  if (d <= 0.4) return null;

  const fu = 1.0 / (2.0 * Math.tan(((hfovDeg * Math.PI) / 180) * 0.5));
  const fv = fu * aspect;
  return [cxNorm + fu * (xCam / d), cyNorm - fv * (yCam / d)];
}

function solveLinear8x8(A, b) {
  const n = b.length;
  const M = A.map((row, i) => [...row, b[i]]);
  for (let col = 0; col < n; col++) {
    let maxRow = col;
    let maxVal = Math.abs(M[col][col]);
    for (let r = col + 1; r < n; r++) {
      const v = Math.abs(M[r][col]);
      if (v > maxVal) {
        maxVal = v;
        maxRow = r;
      }
    }
    if (maxVal < 1e-12) return null;
    if (maxRow !== col) {
      const tmp = M[col];
      M[col] = M[maxRow];
      M[maxRow] = tmp;
    }
    const piv = M[col][col];
    for (let r = col + 1; r < n; r++) {
      const factor = M[r][col] / piv;
      for (let c = col; c <= n; c++) {
        M[r][c] -= factor * M[col][c];
      }
    }
  }
  const x = new Array(n).fill(0);
  for (let i = n - 1; i >= 0; i--) {
    let sum = M[i][n];
    for (let j = i + 1; j < n; j++) sum -= M[i][j] * x[j];
    x[i] = sum / M[i][i];
  }
  return x;
}

/**
 * Multi-start Damped Levenberg-Marquardt PnP solver in pure JS.
 * @param {Array<{name:string, pos:[number,number,number], uv:[number,number], weight?:number}>} correspondences
 * @param {number} imgW
 * @param {number} imgH
 * @param {(x:number, z:number) => number} sampleDemFn
 * @param {'shift'|'free'|'modern'} mode
 */
export function solveShiftLensPnP(correspondences, imgW, imgH, sampleDemFn, mode = 'shift', options = {}) {
  const t0 = performance.now();
  const aspect = imgW / imgH;
  const nPts = correspondences.length;
  if (nPts < 4) {
    throw new Error('최소 4쌍 이상의 사진-3D 대응점이 필요합니다.');
  }
  const disableHighAglPenalty = Boolean(options?.disableHighAglPenalty);

  let sxSum = 0, sySum = 0, szSum = 0;
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity, minZ = Infinity, maxZ = -Infinity;
  let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
  for (const c of correspondences) {
    const [px, py, pz] = c.pos;
    const [u, v] = c.uv;
    sxSum += px; sySum += py; szSum += pz;
    if (px < minX) minX = px; if (px > maxX) maxX = px;
    if (py < minY) minY = py; if (py > maxY) maxY = py;
    if (pz < minZ) minZ = pz; if (pz > maxZ) maxZ = pz;
    if (u < minU) minU = u; if (u > maxU) maxU = u;
    if (v < minV) minV = v; if (v > maxV) maxV = v;
  }
  const cxSubj = sxSum / nPts, cySubj = sySum / nPts, czSubj = szSum / nPts;
  const horizSpan = Math.hypot(maxX - minX, maxZ - minZ);
  const vertSpan = maxY - minY;
  const uvSpanW = Math.max(0, maxU - minU);
  const uvSpanH = Math.max(0, maxV - minV);
  const spanSubj = Math.max(25.0, Math.hypot(maxX - minX, maxY - minY, maxZ - minZ));

  const bounds = [
    [-520, 1080],
    disableHighAglPenalty ? [25, 1400] : [25, 220],
    [-450, 450],
    [-180, 540],
    mode === 'shift' ? [-2.2, 2.2] : [-38, 38],
    [16, 78],
    mode === 'modern' ? [0.40, 0.60] : [0.18, 0.82],
    mode === 'modern' ? [0.40, 0.60] : [0.22, 0.92],
  ];
  const clamp = (x) => x.map((v, i) => Math.max(bounds[i][0], Math.min(bounds[i][1], v)));

  function residuals(p) {
    const [Cx, Cy, Cz, az, pitch, hfov, cxn, cyn] = p;
    const res = [];
    for (const c of correspondences) {
      const pr = projectPointShiftLens(c.pos, [Cx, Cy, Cz], az, pitch, hfov, cxn, cyn, aspect);
      const w = c.weight ?? 1.0;
      if (!pr) {
        res.push(1200 * w, 1200 * w);
      } else {
        res.push((pr[0] - c.uv[0]) * imgW * w, (pr[1] - c.uv[1]) * imgH * w);
      }
    }
    const gy = sampleDemFn(Cx, Cz);
    const agl = Cy - gy;
    if (agl < 1.1) res.push((1.1 - agl) * 160);
    else if (!disableHighAglPenalty && agl > 45) res.push((agl - 45) * 40);
    else res.push(0);

    if (mode === 'shift') {
      res.push(pitch * 5.5, (cxn - 0.50) * 18, (cyn - 0.62) * 4);
    } else if (mode === 'modern') {
      res.push((cxn - 0.50) * 160, (cyn - 0.50) * 160, 0);
    } else {
      res.push((cxn - 0.50) * 20, (cyn - 0.55) * 16, pitch * 0.8);
    }
    return res;
  }

  const dotSq = (arr) => {
    let s = 0;
    for (let i = 0; i < arr.length; i++) s += arr[i] * arr[i];
    return s;
  };

  function lmRun(x0, nIter = 120) {
    let x = clamp(x0);
    let r = residuals(x);
    let cost = dotSq(r);
    let lam = 1e-2;
    const eps = 1e-5;
    const m = r.length;
    const k = x.length;

    for (let it = 0; it < nIter; it++) {
      const J = Array.from({ length: m }, () => new Array(k).fill(0));
      for (let j = 0; j < k; j++) {
        const xp = [...x];
        xp[j] += eps;
        const rp = residuals(xp);
        for (let i = 0; i < m; i++) J[i][j] = (rp[i] - r[i]) / eps;
      }
      const A = Array.from({ length: k }, (_, idx) => {
        const row = new Array(k).fill(0);
        row[idx] = lam;
        return row;
      });
      const g = new Array(k).fill(0);
      for (let i = 0; i < m; i++) {
        const ri = r[i];
        const Ji = J[i];
        for (let a = 0; a < k; a++) {
          g[a] += Ji[a] * ri;
          for (let b = a; b < k; b++) A[a][b] += Ji[a] * Ji[b];
        }
      }
      for (let a = 0; a < k; a++) {
        for (let b = 0; b < a; b++) A[a][b] = A[b][a];
      }
      const negG = g.map((v) => -v);
      const dx = solveLinear8x8(A, negG);
      if (!dx) break;
      const xn = clamp(x.map((v, j) => v + dx[j]));
      const rn = residuals(xn);
      const cn = dotSq(rn);
      if (cn < cost) {
        if (Math.abs(cost - cn) < 1e-6) {
          x = xn; r = rn; cost = cn;
          break;
        }
        x = xn; r = rn; cost = cn;
        lam = Math.max(1e-6, lam * 0.45);
      } else {
        lam = Math.min(1e6, lam * 5.0);
      }
    }
    return { x, cost };
  }

  const seeds = [];
  for (let deg = 0; deg < 360; deg += 45) {
    const rad = (deg * Math.PI) / 180;
    for (const [dMul, hf0] of [[1.55, 42], [2.8, 32]]) {
      const d = Math.max(42, spanSubj * dMul);
      const sx = cxSubj + Math.sin(rad) * d;
      const sz = czSubj + Math.cos(rad) * d;
      const sgy = sampleDemFn(sx, sz);
      const azTo = ((Math.atan2(cxSubj - sx, -(czSubj - sz)) * 180) / Math.PI + 360) % 360;
      seeds.push([sx, sgy + 2.6, sz, azTo, 0, hf0, 0.50, mode === 'modern' ? 0.50 : 0.65]);
    }
  }

  const quick = seeds.map((s) => lmRun(s, 30)).sort((a, b) => a.cost - b.cost);
  let best = quick[0];
  for (let i = 0; i < Math.min(3, quick.length); i++) {
    const polished = lmRun(quick[i].x, 180);
    if (polished.cost < best.cost) best = polished;
  }

  let [Cx, Cy, Cz, az, pitch, hfov, cxn, cyn] = best.x;
  az = ((az % 360) + 360) % 360;
  const groundY = sampleDemFn(Cx, Cz);
  const aglM = Cy - groundY;

  const fu = 1.0 / (2.0 * Math.tan(((hfov * Math.PI) / 180) * 0.5));
  const fv = fu * aspect;
  const vfov = (2.0 * Math.atan(0.5 / fv) * 180) / Math.PI;

  const distSubj = Math.max(25, Math.hypot(Cx - cxSubj, Cz - czSubj));
  const azR = (az * Math.PI) / 180;
  const elR = (pitch * Math.PI) / 180;
  const fx = Math.sin(azR) * Math.cos(elR);
  const fy = Math.sin(elR);
  const fz = -Math.cos(azR) * Math.cos(elR);
  const tx = Cx + fx * distSubj;
  const ty = Cy + fy * distSubj;
  const tz = Cz + fz * distSubj;

  let sumSq = 0;
  const pointErrors = correspondences.map((c) => {
    const pr = projectPointShiftLens(c.pos, [Cx, Cy, Cz], az, pitch, hfov, cxn, cyn, aspect);
    const up = pr ? pr[0] : -1;
    const vp = pr ? pr[1] : -1;
    const du = pr ? (up - c.uv[0]) * imgW : 999;
    const dv = pr ? (vp - c.uv[1]) * imgH : 999;
    const err = Math.hypot(du, dv);
    sumSq += du * du + dv * dv;
    return { name: c.name, obs: c.uv, pred: [up, vp], errPx: Number(err.toFixed(1)) };
  });

  const rmsPx = Math.sqrt(sumSq / nPts);
  const rmsPct = (rmsPx / Math.hypot(imgW, imgH)) * 100;
  const wind = WINDS[Math.round(az / 22.5) % 16];
  const warnings = [];
  if (nPts < 6) {
    warnings.push(`대응점이 ${nPts}쌍(6쌍 미만)으로 적어 오차(RMS) 표시를 그대로 믿기 어렵습니다 (6쌍 이상 권장).`);
  }
  if (horizSpan < 14.0 || vertSpan < 3.5 || (uvSpanW * uvSpanH) < 0.025) {
    warnings.push(`대응점이 좁은 범위(수평 ${horizSpan.toFixed(1)}m · 높이 ${vertSpan.toFixed(1)}m)에 몰려 있어 촬영 위치·화각 오차가 커질 수 있습니다.`);
  }

  return {
    camPos: [Number(Cx.toFixed(2)), Number(Cy.toFixed(2)), Number(Cz.toFixed(2))],
    target: [Number(tx.toFixed(2)), Number(ty.toFixed(2)), Number(tz.toFixed(2))],
    fov: Number(vfov.toFixed(2)),
    hfov: Number(hfov.toFixed(2)),
    principalPoint: [Number(cxn.toFixed(4)), Number(cyn.toFixed(4))],
    aspect: Number(aspect.toFixed(4)),
    azimuthDeg: Number(az.toFixed(2)),
    wind,
    pitchDeg: Number(pitch.toFixed(2)),
    groundY: Number(groundY.toFixed(2)),
    aglM: Number(aglM.toFixed(2)),
    subjectDistM: Number(distSubj.toFixed(1)),
    rmsPx: Number(rmsPx.toFixed(2)),
    rmsPct: Number(rmsPct.toFixed(2)),
    solveTimeMs: Number((performance.now() - t0).toFixed(1)),
    pointErrors,
    pointSpreadM: [Number(horizSpan.toFixed(1)), Number(vertSpan.toFixed(1))],
    warnings,
  };
}
