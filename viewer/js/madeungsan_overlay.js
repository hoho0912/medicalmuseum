import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

function cleanRing(pts) {
  if (!Array.isArray(pts)) return [];
  const out = [];
  for (const p of pts) {
    if (!Array.isArray(p) || p.length < 2) continue;
    const prev = out[out.length - 1];
    if (!prev || Math.hypot(p[0] - prev[0], p[1] - prev[1]) > 1e-4) {
      out.push([Number(p[0]), Number(p[1])]);
    }
  }
  if (out.length >= 2) {
    const first = out[0];
    const last = out[out.length - 1];
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) <= 1e-4) {
      out.pop();
    }
  }
  return out;
}

function subdivideTriangleToPos(a, b, c, maxEdge, depth, getWorldY, yOff, outPos) {
  const lab = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const lbc = Math.hypot(c[0] - b[0], c[1] - b[1]);
  const lca = Math.hypot(a[0] - c[0], a[1] - c[1]);
  const longest = Math.max(lab, lbc, lca);
  if (longest <= maxEdge || depth >= 7) {
    outPos.push(
      a[0], getWorldY(a[0], a[1]) + yOff, a[1],
      b[0], getWorldY(b[0], b[1]) + yOff, b[1],
      c[0], getWorldY(c[0], c[1]) + yOff, c[1]
    );
    return;
  }
  // 1-to-4 midpoint subdivision shrinks every edge by 2x per level (depth 7 = 128x), guaranteeing <= 2.8m triangles even on 250m steep-hill polygons
  const mab = [(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5];
  const mbc = [(b[0] + c[0]) * 0.5, (b[1] + c[1]) * 0.5];
  const mca = [(c[0] + a[0]) * 0.5, (c[1] + a[1]) * 0.5];
  subdivideTriangleToPos(a, mab, mca, maxEdge, depth + 1, getWorldY, yOff, outPos);
  subdivideTriangleToPos(mab, b, mbc, maxEdge, depth + 1, getWorldY, yOff, outPos);
  subdivideTriangleToPos(mca, mbc, c, maxEdge, depth + 1, getWorldY, yOff, outPos);
  subdivideTriangleToPos(mab, mbc, mca, maxEdge, depth + 1, getWorldY, yOff, outPos);
}

/**
 * Exact Earcut polygon triangulation + longest-edge midpoint subdivision draped on 3D DEM.
 * Produces razor-sharp exact boundaries (zero voxel stair-stepping) while curving cleanly over terrain.
 */
function buildExactDrapedFillMesh(poly, holes, getWorldY, yOff, colorHex, opacity, renderOrder = 4) {
  const outer = cleanRing(poly);
  if (outer.length < 3) return null;
  const cleanHoles = (holes || []).map(cleanRing).filter((h) => h.length >= 3);

  const contourVec = outer.map(([x, z]) => new THREE.Vector2(x, z));
  const holeVecs = cleanHoles.map((h) => h.map(([x, z]) => new THREE.Vector2(x, z)));
  const faces = THREE.ShapeUtils.triangulateShape(contourVec, holeVecs);
  if (!faces || !faces.length) return null;

  const allPts = [...outer, ...cleanHoles.flat()];
  const pos = [];
  for (const [i0, i1, i2] of faces) {
    const a = allPts[i0];
    const b = allPts[i1];
    const c = allPts[i2];
    if (!a || !b || !c) continue;
    subdivideTriangleToPos(a, b, c, 2.8, 0, getWorldY, yOff, pos);
  }
  if (!pos.length) return null;

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshBasicMaterial({
    color: colorHex,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -6,
    polygonOffsetUnits: -6,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = renderOrder;
  return mesh;
}

function appendRibbonStrip(pts, width, getWorldY, yOff, outPos, { closed = false, roundCaps = false } = {}) {
  const src = closed ? [...pts, pts[0]] : pts;
  if (!src || src.length < 2) return;

  const dense = [[src[0][0], src[0][1]]];
  for (let i = 0; i < src.length - 1; i++) {
    const [ax, az] = src[i];
    const [bx, bz] = src[i + 1];
    const dist = Math.hypot(bx - ax, bz - az);
    if (dist < 0.05) continue;
    const steps = Math.max(1, Math.ceil(dist / 2.0));
    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      dense.push([ax + (bx - ax) * t, az + (bz - az) * t]);
    }
  }
  if (dense.length < 2) return;

  const halfW = width * 0.5;
  const n = dense.length;
  const leftPts = [];
  const rightPts = [];

  for (let i = 0; i < n; i++) {
    const [cx, cz] = dense[i];
    let t1x = 0, t1z = 0, has1 = false;
    let t2x = 0, t2z = 0, has2 = false;

    const prevIdx = i > 0 ? i - 1 : (closed ? n - 2 : -1);
    const nextIdx = i < n - 1 ? i + 1 : (closed ? 1 : -1);

    if (prevIdx >= 0) {
      const dx = cx - dense[prevIdx][0];
      const dz = cz - dense[prevIdx][1];
      const l = Math.hypot(dx, dz);
      if (l > 1e-6) { t1x = dx / l; t1z = dz / l; has1 = true; }
    }
    if (nextIdx >= 0) {
      const dx = dense[nextIdx][0] - cx;
      const dz = dense[nextIdx][1] - cz;
      const l = Math.hypot(dx, dz);
      if (l > 1e-6) { t2x = dx / l; t2z = dz / l; has2 = true; }
    }

    let nx = 0, nz = 1, scale = 1.0;
    if (has1 && has2) {
      const n1x = -t1z, n1z = t1x;
      const n2x = -t2z, n2z = t2x;
      const mx = n1x + n2x;
      const mz = n1z + n2z;
      const ml = Math.hypot(mx, mz);
      if (ml > 1e-5) {
        nx = mx / ml;
        nz = mz / ml;
        const cosHalf = Math.max(0.5, nx * n1x + nz * n1z);
        scale = Math.min(1.42, 1.0 / cosHalf);
      } else {
        nx = n1x; nz = n1z;
      }
    } else if (has1) {
      nx = -t1z; nz = t1x;
    } else if (has2) {
      nx = -t2z; nz = t2x;
    }

    const lx = cx + nx * halfW * scale;
    const lz = cz + nz * halfW * scale;
    const rx = cx - nx * halfW * scale;
    const rz = cz - nz * halfW * scale;
    leftPts.push([lx, getWorldY(lx, lz) + yOff, lz]);
    rightPts.push([rx, getWorldY(rx, rz) + yOff, rz]);
  }

  for (let i = 0; i < n - 1; i++) {
    const aL = leftPts[i], aR = rightPts[i];
    const bL = leftPts[i + 1], bR = rightPts[i + 1];
    outPos.push(
      aL[0], aL[1], aL[2], aR[0], aR[1], aR[2], bL[0], bL[1], bL[2],
      bL[0], bL[1], bL[2], aR[0], aR[1], aR[2], bR[0], bR[1], bR[2]
    );
  }

  if (roundCaps && !closed && n >= 2) {
    const addCap = (center, dirX, dirZ) => {
      const baseAng = Math.atan2(dirZ, dirX);
      const cy = getWorldY(center[0], center[1]) + yOff;
      const segs = 6;
      for (let s = 0; s < segs; s++) {
        const a0 = baseAng - Math.PI * 0.5 + (Math.PI * s) / segs;
        const a1 = baseAng - Math.PI * 0.5 + (Math.PI * (s + 1)) / segs;
        const p0x = center[0] + Math.cos(a0) * halfW;
        const p0z = center[1] + Math.sin(a0) * halfW;
        const p1x = center[0] + Math.cos(a1) * halfW;
        const p1z = center[1] + Math.sin(a1) * halfW;
        outPos.push(
          center[0], cy, center[1],
          p0x, getWorldY(p0x, p0z) + yOff, p0z,
          p1x, getWorldY(p1x, p1z) + yOff, p1z
        );
      }
    };
    const dx0 = dense[0][0] - dense[1][0], dz0 = dense[0][1] - dense[1][1];
    const l0 = Math.hypot(dx0, dz0) || 1;
    addCap(dense[0], dx0 / l0, dz0 / l0);
    const dx1 = dense[n - 1][0] - dense[n - 2][0], dz1 = dense[n - 1][1] - dense[n - 2][1];
    const l1 = Math.hypot(dx1, dz1) || 1;
    addCap(dense[n - 1], dx1 / l1, dz1 / l1);
  }
}

function buildDrapedRibbonMesh(pts, width, getWorldY, yOff, colorHex, {
  closed = false,
  dashed = false,
  dashLen = 5.4,
  gapLen = 2.8,
  roundCaps = false,
  opacity = 0.92,
  renderOrder = 7,
} = {}) {
  const ring = closed ? cleanRing(pts) : pts;
  if (!Array.isArray(ring) || ring.length < 2) return null;
  const pos = [];

  if (!dashed) {
    appendRibbonStrip(ring, width, getWorldY, yOff, pos, { closed, roundCaps });
  } else {
    const src = closed ? [...ring, ring[0]] : ring;
    const cum = [0];
    for (let i = 1; i < src.length; i++) {
      cum.push(cum[i - 1] + Math.hypot(src[i][0] - src[i - 1][0], src[i][1] - src[i - 1][1]));
    }
    const totalLen = cum[cum.length - 1];
    if (totalLen < 0.1) return null;
    const sampleAt = (dist) => {
      const d = Math.max(0, Math.min(totalLen, dist));
      let lo = 0, hi = cum.length - 1;
      while (lo + 1 < hi) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] <= d) lo = mid; else hi = mid;
      }
      const span = Math.max(1e-6, cum[hi] - cum[lo]);
      const t = (d - cum[lo]) / span;
      return [
        src[lo][0] + (src[hi][0] - src[lo][0]) * t,
        src[lo][1] + (src[hi][1] - src[lo][1]) * t,
      ];
    };
    const period = dashLen + gapLen;
    for (let s = 0; s < totalLen; s += period) {
      const e = Math.min(totalLen, s + dashLen);
      if (e - s < 0.4) continue;
      const segPts = [sampleAt(s)];
      // Include intermediate vertices falling inside this dash so corners stay crisp
      for (let vi = 1; vi < src.length - 1; vi++) {
        if (cum[vi] > s + 0.15 && cum[vi] < e - 0.15) segPts.push(src[vi]);
      }
      segPts.push(sampleAt(e));
      appendRibbonStrip(segPts, width, getWorldY, yOff, pos, { closed: false, roundCaps: false });
    }
  }

  if (!pos.length) return null;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshBasicMaterial({
    color: colorHex,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = renderOrder;
  return mesh;
}

/**
 * Exact ray-polygon clipped dashed furrow / slope-hachure ribbons (anti-aliased WebGL meshes, zero 1px lines).
 */
function buildDrapedFurrowDashes(poly, holes, getWorldY, yOff, colorHex, {
  spacing = 6.0,
  dashLen = 3.4,
  gapLen = 3.0,
  angleRad = 0.12,
  width = 0.24,
  opacity = 0.56,
  renderOrder = 6,
} = {}) {
  const outer = cleanRing(poly);
  if (outer.length < 3) return null;
  const allRings = [outer, ...(holes || []).map(cleanRing).filter((h) => h.length >= 3)];

  const ca = Math.cos(angleRad);
  const sa = Math.sin(angleRad);
  // Rotate all vertices into (u, v) scanline frame where scanlines are constant v
  const rotRings = allRings.map((ring) => ring.map(([x, z]) => [x * ca + z * sa, -x * sa + z * ca]));
  let vMin = Infinity, vMax = -Infinity;
  for (const [u, v] of rotRings[0]) {
    if (v < vMin) vMin = v;
    if (v > vMax) vMax = v;
  }

  const pos = [];
  const margin = 1.4;
  const period = dashLen + gapLen;
  let rowIdx = 0;

  for (let v = vMin + spacing * 0.5; v <= vMax - spacing * 0.25; v += spacing, rowIdx++) {
    const xs = [];
    for (const ring of rotRings) {
      const m = ring.length;
      for (let i = 0; i < m; i++) {
        const [u1, v1] = ring[i];
        const [u2, v2] = ring[(i + 1) % m];
        if ((v1 <= v && v2 > v) || (v2 <= v && v1 > v)) {
          const t = (v - v1) / (v2 - v1);
          xs.push(u1 + t * (u2 - u1));
        }
      }
    }
    xs.sort((a, b) => a - b);
    const stagger = (rowIdx % 2) * (period * 0.45);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      const uStart = xs[k] + margin;
      const uEnd = xs[k + 1] - margin;
      if (uEnd - uStart < 1.2) continue;
      let u = uStart + (stagger % period);
      if (u > uStart + dashLen) u -= period;
      for (; u < uEnd; u += period) {
        const a = Math.max(uStart, u);
        const b = Math.min(uEnd, u + dashLen);
        if (b - a < 0.7) continue;
        const ax = a * ca - v * sa, az = a * sa + v * ca;
        const bx = b * ca - v * sa, bz = b * sa + v * ca;
        appendRibbonStrip([[ax, az], [bx, bz]], width, getWorldY, yOff, pos, { closed: false });
      }
    }
  }

  if (!pos.length) return null;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshBasicMaterial({
    color: colorHex,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = renderOrder;
  return mesh;
}

function buildDrapedDisc(cx, cz, radius, segs, getWorldY, yOff, colorHex, opacity, renderOrder = 6) {
  const pos = [];
  const cy = getWorldY(cx, cz) + yOff;
  for (let i = 0; i < segs; i++) {
    const a0 = (Math.PI * 2 * i) / segs;
    const a1 = (Math.PI * 2 * (i + 1)) / segs;
    const x0 = cx + Math.cos(a0) * radius;
    const z0 = cz + Math.sin(a0) * radius;
    const x1 = cx + Math.cos(a1) * radius;
    const z1 = cz + Math.sin(a1) * radius;
    pos.push(
      cx, cy, cz,
      x0, getWorldY(x0, z0) + yOff, z0,
      x1, getWorldY(x1, z1) + yOff, z1
    );
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshBasicMaterial({
    color: colorHex,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -4,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.renderOrder = renderOrder;
  return mesh;
}

function formatCatDisplay(cat) {
  if (!cat) return '';
  if (cat.meaningKo) return `${cat.nameKo}(${cat.nameHanja}, ${cat.meaningKo})`;
  return `${cat.nameKo}(${cat.nameHanja})`;
}

export function buildMadeungsanOverlay(legendData, getWorldY, internalRoads = []) {
  const group = new THREE.Group();
  const labelGroup = new THREE.Group();
  const categoryGroups = {};
  const categoryLabels = {};

  if (!legendData) {
    return { group, labelGroup, categoryGroups, categoryLabels };
  }

  const catByKey = new Map((legendData.categories || []).map((c) => [c.key, c]));
  const ensureCat = (key) => {
    if (!categoryGroups[key]) {
      const g = new THREE.Group();
      g.name = `madeungsan_cat_${key}`;
      group.add(g);
      categoryGroups[key] = g;
    }
    if (!categoryLabels[key]) {
      categoryLabels[key] = [];
    }
    return categoryGroups[key];
  };

  const addTag = (category, text, pos, tooltip) => {
    if (!text || !Array.isArray(pos)) return;
    ensureCat(category);
    const el = document.createElement('div');
    el.className = `label-3d madeungsan-tag madeungsan-cat-${category}`;
    el.textContent = text;
    if (tooltip) el.title = tooltip;
    const obj = new CSS2DObject(el);
    const [lx, lz] = pos;
    obj.position.set(lx, getWorldY(lx, lz) + 2.8, lz);
    obj.userData = { category };
    labelGroup.add(obj);
    categoryLabels[category].push(obj);
  };

  // Layering heights cleanly above DEM contour curvature (0.24m) and below Era 0 lifted roads (0.60~0.64m)
  const yOffByCat = {
    yeonghuijeon: 0.42,
    gov_wild: 0.44,
    grass: 0.45,
    priv_field: 0.47,
    slope: 0.49,
    priv_lot: 0.51,
    gov_lot: 0.53,
  };
  const orderByCat = {
    yeonghuijeon: 4,
    gov_wild: 4,
    grass: 4,
    priv_field: 5,
    slope: 5,
    priv_lot: 6,
    gov_lot: 6,
  };

  for (const poly of (legendData.polygons || [])) {
    const cat = catByKey.get(poly.category);
    if (!cat) continue;
    const catGrp = ensureCat(poly.category);
    const yOff = yOffByCat[poly.category] ?? 0.26;
    const fill = buildExactDrapedFillMesh(
      poly.pts,
      poly.holes || [],
      getWorldY,
      yOff,
      new THREE.Color(cat.color).getHex(),
      cat.opacity ?? 0.34,
      orderByCat[poly.category] ?? 5
    );
    if (fill) catGrp.add(fill);

    if (poly.category === 'priv_field') {
      const dashes = buildDrapedFurrowDashes(poly.pts, poly.holes || [], getWorldY, yOff + 0.04, 0xb53f52, {
        spacing: 4.8,
        dashLen: 2.8,
        gapLen: 2.5,
        angleRad: 0.14,
        width: 0.22,
        opacity: 0.56,
        renderOrder: 6,
      });
      if (dashes) catGrp.add(dashes);
    } else if (poly.category === 'slope') {
      const hachure = buildDrapedFurrowDashes(poly.pts, poly.holes || [], getWorldY, yOff + 0.04, 0x3b3a38, {
        spacing: 4.5,
        dashLen: 4.6,
        gapLen: 1.8,
        angleRad: 1.15,
        width: 0.24,
        opacity: 0.52,
        renderOrder: 6,
      });
      if (hachure) catGrp.add(hachure);
    }

    const outline = buildDrapedRibbonMesh(poly.pts, 0.36, getWorldY, yOff + 0.07, new THREE.Color(cat.stroke).getHex(), {
      closed: true,
      opacity: 0.88,
      renderOrder: 7,
    });
    if (outline) catGrp.add(outline);

    for (const hRing of (poly.holes || [])) {
      const hOut = buildDrapedRibbonMesh(hRing, 0.32, getWorldY, yOff + 0.07, new THREE.Color(cat.stroke).getHex(), {
        closed: true,
        opacity: 0.82,
        renderOrder: 7,
      });
      if (hOut) catGrp.add(hOut);
    }

    if (poly.label && Array.isArray(poly.labelPos)) {
      addTag(
        poly.category,
        poly.label,
        poly.labelPos,
        `${formatCatDisplay(cat)} — ${poly.name} (${poly.source || legendData.source})`
      );
    }
  }

  // 책응소(관유택지) 내부 건물 배치선
  if (Array.isArray(legendData.govLotPlanLines)) {
    const glGrp = ensureCat('gov_lot');
    for (const ln of legendData.govLotPlanLines) {
      const m = buildDrapedRibbonMesh(ln, 1.5, getWorldY, 0.57, 0x3f5878, {
        closed: false,
        opacity: 0.58,
        renderOrder: 7,
      });
      if (m) glGrp.add(m);
    }
  }

  // 1906 측량 경계 내부 옛길(r06_* 내부 소로 12선) — 타 지도 중첩 비교 시 구획 사이 빈 띠 해소
  if (Array.isArray(internalRoads) && internalRoads.length) {
    const rdGrp = ensureCat('road');
    for (const r of internalRoads) {
      if (!Array.isArray(r?.pts) || r.pts.length < 2) continue;
      const isService = r.kind === 'service' || r.kind === 'residential';
      const rw = Number(r.width) || 3.4;
      const yOff = isService ? 0.62 : 0.60;
      const col = 0x465062; // app.js의 ROAD_FILL_COLOR와 같은 색
      const edge = buildDrapedRibbonMesh(r.pts, rw + 1.6, getWorldY, yOff - 0.12, 0xffffff, {
        closed: false,
        roundCaps: true,
        opacity: 0.92,
        renderOrder: 6,
      });
      if (edge) rdGrp.add(edge);
      const m = buildDrapedRibbonMesh(r.pts, rw, getWorldY, yOff, col, {
        closed: false,
        roundCaps: true,
        opacity: 0.92,
        renderOrder: 7,
      });
      if (m) rdGrp.add(m);
    }
  }

  // 천수(川水, 개울·하천) — 선명한 청색 곡선 리본 + 제방 테두리 (범례 개별 토글 연동)
  if (Array.isArray(legendData.streams) && legendData.streams.length) {
    const stGrp = ensureCat('stream');
    for (const st of legendData.streams) {
      const sw = Number(st.width) || 2.6;
      const bank = buildDrapedRibbonMesh(st.pts, sw + 1.3, getWorldY, 0.66, 0x186396, {
        closed: false,
        roundCaps: true,
        opacity: 0.82,
        renderOrder: 8,
      });
      const water = buildDrapedRibbonMesh(st.pts, sw, getWorldY, 0.69, 0x35a2e6, {
        closed: false,
        roundCaps: true,
        opacity: 0.94,
        renderOrder: 9,
      });
      if (bank) stGrp.add(bank);
      if (water) stGrp.add(water);
    }
    if (legendData.streamLabel) {
      const stCat = catByKey.get('stream');
      addTag('stream', legendData.streamLabel.text, legendData.streamLabel.pos, `${formatCatDisplay(stCat)} (${legendData.source})`);
    }
  }

  // 관·민지 전부 붉은 파선 외곽 경계선 (안티앨리어싱 적용 3D 리본 파선)
  if (Array.isArray(legendData.boundary) && legendData.boundary.length >= 3) {
    const bGrp = ensureCat('boundary');
    const bLine = buildDrapedRibbonMesh(legendData.boundary, 1.35, getWorldY, 0.72, 0xdc2436, {
      closed: true,
      dashed: true,
      dashLen: 5.5,
      gapLen: 3.0,
      opacity: 0.96,
      renderOrder: 10,
    });
    if (bLine) bGrp.add(bLine);
    if (legendData.boundaryLabel) {
      const bCat = catByKey.get('boundary');
      addTag('boundary', legendData.boundaryLabel.text, legendData.boundaryLabel.pos, `${formatCatDisplay(bCat)} (${legendData.source})`);
    }
  }

  // 송림(松林, 소나무 숲) · 초지(草地, 풀밭) 원도 먹선 위치 전용 기호 (도로·천수 침범 없음)
  const pineTrunkGeo = new THREE.CylinderGeometry(0.18, 0.30, 1.7, 10);
  const pineTrunkMat = new THREE.MeshStandardMaterial({ color: 0x5c4330, roughness: 0.92, metalness: 0.0 });
  const pineCrownGeo = new THREE.SphereGeometry(1.0, 14, 10);
  const pineCrownDarkMat = new THREE.MeshStandardMaterial({ color: 0x225a2e, roughness: 0.86, metalness: 0.0 });
  const pineCrownLightMat = new THREE.MeshStandardMaterial({ color: 0x31763d, roughness: 0.84, metalness: 0.0 });
  const pineRingGeo = new THREE.RingGeometry(2.05, 2.45, 24);
  pineRingGeo.rotateX(-Math.PI / 2);
  const pineRingMat = new THREE.MeshBasicMaterial({ color: 0x164220, side: THREE.DoubleSide, transparent: true, opacity: 0.72, depthWrite: false });

  const grassBladeGeo = new THREE.PlaneGeometry(0.52, 1.05);
  const grassMatA = new THREE.MeshBasicMaterial({ color: 0x5d9c2a, side: THREE.DoubleSide });
  const grassMatB = new THREE.MeshBasicMaterial({ color: 0x89c445, side: THREE.DoubleSide });
  const grassRingGeo = new THREE.RingGeometry(1.45, 1.82, 18);
  grassRingGeo.rotateX(-Math.PI / 2);
  const grassRingMat = new THREE.MeshBasicMaterial({ color: 0x426d1c, side: THREE.DoubleSide, transparent: true, opacity: 0.72, depthWrite: false });

  if (legendData.grassLabel) {
    const gCat = catByKey.get('grass');
    addTag('grass', legendData.grassLabel.text, legendData.grassLabel.pos, `${formatCatDisplay(gCat)} (${legendData.source})`);
  }

  for (const sym of (legendData.symbols || [])) {
    const [sx, sz] = sym.pos;
    const sy = getWorldY(sx, sz);
    if (sym.kind === 'pine') {
      const pGrp = ensureCat('pine');
      // 지형 밀착 송림 음영 원반 + 외곽 링 (위에서 내려다볼 때 원도 송림 기호와 동일하게 인지)
      const disc = buildDrapedDisc(sx, sz, 3.1, 20, getWorldY, 0.56, 0x256634, 0.26, 6);
      pGrp.add(disc);
      const ring = new THREE.Mesh(pineRingGeo, pineRingMat);
      ring.position.set(sx, sy + 0.59, sz);
      ring.renderOrder = 7;
      pGrp.add(ring);

      const pine = new THREE.Group();
      const trunk = new THREE.Mesh(pineTrunkGeo, pineTrunkMat);
      trunk.position.y = 0.85;
      pine.add(trunk);

      const tier1 = new THREE.Mesh(pineCrownGeo, pineCrownDarkMat);
      tier1.scale.set(1.95, 1.05, 1.95);
      tier1.position.y = 2.05;
      pine.add(tier1);

      const tier2 = new THREE.Mesh(pineCrownGeo, pineCrownLightMat);
      tier2.scale.set(1.38, 0.90, 1.38);
      tier2.position.set(0.22, 2.85, -0.15);
      pine.add(tier2);

      pine.position.set(sx, sy + 0.50, sz);
      pGrp.add(pine);
    } else if (sym.kind === 'grass') {
      const gGrp = ensureCat('grass');
      const pad = buildDrapedDisc(sx, sz, 1.85, 16, getWorldY, 0.56, 0x88c244, 0.44, 6);
      gGrp.add(pad);
      const gRing = new THREE.Mesh(grassRingGeo, grassRingMat);
      gRing.position.set(sx, sy + 0.58, sz);
      gRing.renderOrder = 7;
      gGrp.add(gRing);

      // 3갈래 풀잎 다발 기호 (원도 草地 기호 형상 반영)
      const tuft = new THREE.Group();
      const bladeSpecs = [
        { rx: 0.25, ry: 0.0, rz: 0.36, x: -0.35, z: 0.0, mat: grassMatA },
        { rx: -0.18, ry: 0.6, rz: 0.0, x: 0.0, z: 0.05, mat: grassMatB },
        { rx: 0.22, ry: -0.4, rz: -0.36, x: 0.35, z: -0.04, mat: grassMatA },
      ];
      for (const bs of bladeSpecs) {
        const b = new THREE.Mesh(grassBladeGeo, bs.mat);
        b.position.set(bs.x, 0.52, bs.z);
        b.rotation.set(bs.rx, bs.ry, bs.rz);
        b.renderOrder = 8;
        tuft.add(b);
      }
      tuft.position.set(sx, sy + 0.54, sz);
      gGrp.add(tuft);
    }
  }

  return { group, labelGroup, categoryGroups, categoryLabels };
}
