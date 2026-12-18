// 건물을 골랐을 때 어느 쪽에서 볼지 정한다.
// 1) 그 건물이 나온 옛 사진이 있으면 사진을 찍은 쪽에서 본다(지금 시대의 사진이 먼저).
// 2) 없으면 건물 윤곽의 긴 변 가운데 앞이 트인 쪽을 정면으로 본다. 트인 정도가 비슷하면 남쪽을 고른다.
// 좌표는 [x, z]이고 +z가 남쪽이다.

const unit = (v) => {
  const len = Math.hypot(v[0], v[1]);
  return len > 1e-6 ? [v[0] / len, v[1] / len] : null;
};

// 윤곽의 긴 방향 축과 그 축에 직각인 축, 그리고 두 축 방향의 절반 길이
export function planAxes(plan) {
  const n = plan.length;
  const mx = plan.reduce((s, p) => s + p[0], 0) / n;
  const mz = plan.reduce((s, p) => s + p[1], 0) / n;
  let sxx = 0, szz = 0, sxz = 0;
  for (const [x, z] of plan) {
    sxx += (x - mx) ** 2;
    szz += (z - mz) ** 2;
    sxz += (x - mx) * (z - mz);
  }
  const angle = 0.5 * Math.atan2(2 * sxz, sxx - szz);
  const long = [Math.cos(angle), Math.sin(angle)];
  const short = [-long[1], long[0]];
  const half = (axis) => Math.max(...plan.map(([x, z]) => Math.abs((x - mx) * axis[0] + (z - mz) * axis[1])));
  return { center: [mx, mz], long, short, halfLong: half(long), halfShort: half(short) };
}

// 그 방향으로 건물 벽에서부터 몇 m까지 다른 건물이 없는지(최대 80m)
export function clearance(center, dir, startDist, others) {
  for (let t = 10; t <= 80; t += 10) {
    const px = center[0] + dir[0] * (startDist + t);
    const pz = center[1] + dir[1] * (startDist + t);
    for (const o of others) {
      const r = Math.sqrt(o.area || 100) / 2 + 6;
      if (Math.hypot(o.center[0] - px, o.center[1] - pz) < r) return t - 10;
    }
  }
  return 80;
}

// 사진기들이 있는 쪽: 다른 사진기 방향들과 가장 가까운 방향 하나를 고른다(사방에서 찍힌 건물도 한쪽이 정해진다)
export function photoDirection(center, cameras) {
  const dirs = cameras.map((c) => unit([c[0] - center[0], c[1] - center[1]])).filter(Boolean);
  if (!dirs.length) return null;
  let best = dirs[0];
  let bestSum = -Infinity;
  for (const d of dirs) {
    const sum = dirs.reduce((s, e) => s + d[0] * e[0] + d[1] * e[1], 0);
    if (sum > bestSum) { bestSum = sum; best = d; }
  }
  return best;
}

export function frontDirection(b, others) {
  const ax = planAxes(b.plan);
  const candidates = [
    { dir: ax.short, start: ax.halfShort, weight: 1 },
    { dir: [-ax.short[0], -ax.short[1]], start: ax.halfShort, weight: 1 },
    { dir: ax.long, start: ax.halfLong, weight: 0.55 },
    { dir: [-ax.long[0], -ax.long[1]], start: ax.halfLong, weight: 0.55 },
  ];
  // 거의 정사각형이면 네 변을 같게 본다
  if (ax.halfShort > ax.halfLong * 0.8) candidates.forEach((c) => { c.weight = 1; });
  let best = null;
  for (const c of candidates) {
    const score = clearance(ax.center, c.dir, c.start, others) * c.weight + 8 * c.dir[1];
    if (!best || score > best.score) best = { ...c, score };
  }
  return best.dir;
}

// 사진기에서 건물까지의 시선을 다른 건물이 가리는지(다른 건물은 원기둥으로 어림한다)
export function sightBlocked(eye, eyeY, target, targetY, others) {
  const dx = target[0] - eye[0];
  const dz = target[1] - eye[1];
  const len2 = dx * dx + dz * dz;
  for (const o of others) {
    const t = Math.max(0, Math.min(1, ((o.center[0] - eye[0]) * dx + (o.center[1] - eye[1]) * dz) / len2));
    if (t > 0.9) continue;
    const r = Math.sqrt(o.area || 100) / 2;
    if (Math.hypot(eye[0] + dx * t - o.center[0], eye[1] + dz * t - o.center[1]) > r) continue;
    if ((o.groundY || 0) + o.height > eyeY + (targetY - eyeY) * t) return true;
  }
  return false;
}

// 돌려주는 값: 사진기 위치와 바라볼 곳(높이는 땅에서부터의 높이), 방향을 무엇으로 정했는지
export function buildingViewpoint(b, others, cameras) {
  const ax = planAxes(b.plan);
  const fromPhoto = photoDirection(ax.center, cameras);
  const dir = fromPhoto || frontDirection(b, others);
  const dist = Math.min(260, Math.max(45, (ax.halfLong + ax.halfShort) * 1.5 + b.height * 1.6));
  const base = b.groundY || 0;
  const targetAboveGround = b.height * 0.45;
  // 정면에서 조금 비켜서 봐야 옆면도 함께 보인다. 다른 건물이 가리면 반대쪽으로 비켜 보고, 그래도 가리면 더 높이 올라간다.
  let pick = null;
  for (const lift of [1, 1.8, 3]) {
    for (const deg of [18, -18, 0, 40, -40]) {
      const turn = (deg * Math.PI) / 180;
      const view = [dir[0] * Math.cos(turn) - dir[1] * Math.sin(turn), dir[0] * Math.sin(turn) + dir[1] * Math.cos(turn)];
      const position = [ax.center[0] + view[0] * dist, ax.center[1] + view[1] * dist];
      const eyeAboveGround = (b.height * 0.6 + dist * 0.3) * lift;
      const cand = { position, eyeAboveGround };
      if (!pick) pick = cand;
      if (!sightBlocked(position, base + eyeAboveGround, ax.center, base + targetAboveGround, others)) {
        return { basis: fromPhoto ? 'photo' : 'plan', dir, ...cand, target: ax.center, targetAboveGround };
      }
      pick = cand;
    }
  }
  return { basis: fromPhoto ? 'photo' : 'plan', dir, ...pick, target: ax.center, targetAboveGround };
}
