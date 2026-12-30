#!/usr/bin/env node
/**
 * blender/arch_model_1908_wide/build_wide_meshes.mjs
 *
 * blender/arch_model_1908_wide/data/*.json + 기존 1기 역사 건축 GLB 32종(영희전·창경궁·종묘·구 공업전습소)을
 * 정밀 삼각화(THREE.ShapeUtils.triangulateShape + @gltf-transform/core)해
 * 블렌더(Z-up, forward=Y)에서 바로 불러올 수 있는 Wavefront .obj 레이어 파일들로 생성한다.
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT = path.resolve(__dirname, '../..');
const DATA = path.join(__dirname, 'data');
const OUT = path.join(__dirname, 'meshes');
fs.mkdirSync(OUT, { recursive: true });

const requireViewer = createRequire(path.join(ROOT, 'viewer/package.json'));
const THREE = await import(path.join(ROOT, 'viewer/vendor/three/build/three.module.js'));
const { NodeIO } = requireViewer('@gltf-transform/core');
const { ALL_EXTENSIONS } = requireViewer('@gltf-transform/extensions');
const draco3d = requireViewer('draco3dgltf');

class ObjBuilder {
  constructor(name) {
    this.name = name;
    this.verts = [];
    this.faces = [];
  }
  v(x, y, z) {
    this.verts.push([x, y, z]);
    return this.verts.length; // 1-indexed
  }
  tri(a, b, c) {
    this.faces.push([a, b, c]);
  }
  quad(a, b, c, d) {
    this.faces.push([a, b, c], [a, c, d]);
  }
  addPrismWithHoles(ext, holes, zBot, zTop) {
    if (!ext || ext.length < 3) return;
    const toVec2 = (ring) => ring.map(([x, y]) => new THREE.Vector2(x, y));
    // Ensure outer is CCW and holes are CW for ShapeUtils
    const area = (r) => {
      let s = 0;
      for (let i = 0; i < r.length; i++) {
        const [x0, y0] = r[i], [x1, y1] = r[(i + 1) % r.length];
        s += x0 * y1 - x1 * y0;
      }
      return s * 0.5;
    };
    const outer = area(ext) >= 0 ? ext : [...ext].reverse();
    const cleanHoles = (holes || [])
      .filter((h) => h && h.length >= 3 && Math.abs(area(h)) > 0.5)
      .map((h) => (area(h) <= 0 ? h : [...h].reverse()));

    const allPts = [...outer, ...cleanHoles.flat()];
    let tris;
    try {
      tris = THREE.ShapeUtils.triangulateShape(toVec2(outer), cleanHoles.map(toVec2));
    } catch {
      return;
    }
    if (!tris || !tris.length) return;

    const topIdx = allPts.map(([x, y]) => this.v(x, y, zTop));
    const botIdx = allPts.map(([x, y]) => this.v(x, y, zBot));
    // Top cap (+Z) & bottom cap (-Z)
    for (const [i0, i1, i2] of tris) {
      this.tri(topIdx[i0], topIdx[i1], topIdx[i2]);
      this.tri(botIdx[i0], botIdx[i2], botIdx[i1]);
    }
    // Side walls for outer ring (CCW -> outward) and holes (CW -> inward toward hole = outward from solid)
    let offset = 0;
    for (const ring of [outer, ...cleanHoles]) {
      const n = ring.length;
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n;
        const a = offset + i, b = offset + j;
        this.quad(botIdx[a], botIdx[b], topIdx[b], topIdx[a]);
      }
      offset += n;
    }
  }
  addWallStrip(pts3d, width, height, sink = 3.0) {
    const hw = width * 0.5;
    for (let i = 0; i < pts3d.length - 1; i++) {
      const a = pts3d[i], b = pts3d[i + 1];
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const ll = Math.hypot(dx, dy);
      if (ll < 0.15) continue;
      const nx = (-dy / ll) * hw, ny = (dx / ll) * hw;
      const ex = (dx / ll) * (hw * 0.65), ey = (dy / ll) * (hw * 0.65);
      const ax0 = a[0] - ex, ay0 = a[1] - ey;
      const bx0 = b[0] + ex, by0 = b[1] + ey;
      const zBot = Math.min(a[2], b[2]) - sink;
      const zaTop = a[2] + height, zbTop = b[2] + height;
      const v0 = this.v(ax0 + nx, ay0 + ny, zBot);
      const v1 = this.v(ax0 - nx, ay0 - ny, zBot);
      const v2 = this.v(bx0 - nx, by0 - ny, zBot);
      const v3 = this.v(bx0 + nx, by0 + ny, zBot);
      const v4 = this.v(ax0 + nx, ay0 + ny, zaTop);
      const v5 = this.v(ax0 - nx, ay0 - ny, zaTop);
      const v6 = this.v(bx0 - nx, by0 - ny, zbTop);
      const v7 = this.v(bx0 + nx, by0 + ny, zbTop);
      this.quad(v0, v1, v2, v3); // bottom
      this.quad(v7, v6, v5, v4); // top
      this.quad(v0, v4, v5, v1); // start
      this.quad(v1, v5, v6, v2); // right
      this.quad(v2, v6, v7, v3); // end
      this.quad(v3, v7, v4, v0); // left
    }
  }
  addKoreanRoof(cx, cy, ux, uy, vx, vy, halfLen, halfWid, zEave, roofH, overhang = 1.1) {
    const hl = halfLen + overhang;
    const hw = halfWid + overhang;
    const ridgeHl = Math.max(0.4, hl - hw * 0.72);
    const zTop = zEave + roofH;
    const zBot = zEave - 0.35;
    const pt = (u, w, z) => this.v(cx + ux * u + vx * w, cy + uy * u + vy * w, z);
    const b0 = pt(-hl, -hw, zBot), b1 = pt(hl, -hw, zBot), b2 = pt(hl, hw, zBot), b3 = pt(-hl, hw, zBot);
    const e0 = pt(-hl, -hw, zEave), e1 = pt(hl, -hw, zEave), e2 = pt(hl, hw, zEave), e3 = pt(-hl, hw, zEave);
    const r0 = pt(-ridgeHl, 0, zTop), r1 = pt(ridgeHl, 0, zTop);
    this.quad(b3, b2, b1, b0);
    this.quad(b0, b1, e1, e0);
    this.quad(b1, b2, e2, e1);
    this.quad(b2, b3, e3, e2);
    this.quad(b3, b0, e0, e3);
    this.quad(e0, e1, r1, r0);
    this.quad(e2, e3, r0, r1);
    this.tri(e1, e2, r1);
    this.tri(e3, e0, r0);
  }
  addOctaSphere(cx, cy, cz, r) {
    const t = this.v(cx, cy, cz + r), b = this.v(cx, cy, cz - r);
    const e = this.v(cx + r, cy, cz), w = this.v(cx - r, cy, cz);
    const n = this.v(cx, cy + r, cz), s = this.v(cx, cy - r, cz);
    this.tri(s, e, t); this.tri(e, n, t); this.tri(n, w, t); this.tri(w, s, t);
    this.tri(e, s, b); this.tri(n, e, b); this.tri(w, n, b); this.tri(s, w, b);
  }
  save(filename) {
    const outPath = path.join(OUT, filename);
    const lines = [`o ${this.name}`];
    for (const [x, y, z] of this.verts) {
      lines.push(`v ${x.toFixed(3)} ${y.toFixed(3)} ${z.toFixed(3)}`);
    }
    for (const [a, b, c] of this.faces) {
      lines.push(`f ${a} ${b} ${c}`);
    }
    fs.writeFileSync(outPath, lines.join('\n') + '\n');
    console.log(`  Wrote ${filename}: ${this.verts.length} verts, ${this.faces.length} tris`);
  }
}

function computeObb(ring) {
  let bestArea = Infinity, best = null;
  for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length];
    const ex = b[0] - a[0], ey = b[1] - a[1];
    const el = Math.hypot(ex, ey);
    if (el < 1e-4) continue;
    const ux = ex / el, uy = ey / el;
    const vx = -uy, vy = ux;
    let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
    for (const p of ring) {
      const u = p[0] * ux + p[1] * uy;
      const v = p[0] * vx + p[1] * vy;
      if (u < u0) u0 = u; if (u > u1) u1 = u;
      if (v < v0) v0 = v; if (v > v1) v1 = v;
    }
    const area = (u1 - u0) * (v1 - v0);
    if (area < bestArea) {
      bestArea = area;
      best = { ux, uy, vx, vy, u0, u1, v0, v1 };
    }
  }
  if (!best) return { cx: 0, cy: 0, ux: 1, uy: 0, vx: 0, vy: 1, hl: 5, hw: 5 };
  let { ux, uy, vx, vy, u0, u1, v0, v1 } = best;
  const cx = ux * (u0 + u1) * 0.5 + vx * (v0 + v1) * 0.5;
  const cy = uy * (u0 + u1) * 0.5 + vy * (v0 + v1) * 0.5;
  let du = u1 - u0, dv = v1 - v0;
  if (dv > du) {
    const nux = vx, nuy = vy;
    vx = -nuy; vy = nux;
    ux = nux; uy = nuy;
    const tmp = du; du = dv; dv = tmp;
  }
  return { cx, cy, ux, uy, vx, vy, hl: du * 0.5, hw: dv * 0.5 };
}

// ── 1) 2.0m Stacked Contour Boards
console.log('1) Building 2.0m contour boards...');
const boardsData = JSON.parse(fs.readFileSync(path.join(DATA, 'boards_wide_1908.json'), 'utf8'));
const obBoards = new ObjBuilder('WideBoards_2m');
for (const b of boardsData.boards) {
  const zBot = b.z_mid - b.extrude;
  const zTop = b.z_mid + b.extrude;
  for (const poly of b.polys) {
    obBoards.addPrismWithHoles(poly.ext, poly.holes, zBot, zTop);
  }
}
obBoards.save('wide_boards_2m.obj');

// ── 2) Roads Fill, Ink Edges, and Jongno Dual Tram Rails
console.log('2) Building roads and Jongno tram rails...');
const roadsData = JSON.parse(fs.readFileSync(path.join(DATA, 'roads_wide_1908.json'), 'utf8'));
const obRoadFill = new ObjBuilder('WideRoads_Fill');
const obRoadEdge = new ObjBuilder('WideRoads_Edge');
for (const rb of roadsData) {
  for (const p of rb.fill_polys || []) obRoadFill.addPrismWithHoles(p.ext, p.holes, rb.z_top - 0.02, rb.z_top + 0.09);
  for (const p of rb.edge_polys || []) obRoadEdge.addPrismWithHoles(p.ext, p.holes, rb.z_top, rb.z_top + 0.14);
}
obRoadFill.save('wide_roads_fill.obj');
obRoadEdge.save('wide_roads_edge.obj');

const tramData = JSON.parse(fs.readFileSync(path.join(DATA, 'tram_and_lamps_wide_1908.json'), 'utf8'));
const obRails = new ObjBuilder('Jongno_TramRails_1908');
const tpts = tramData.tram_path;
for (const offS of [-2.0, 2.0]) {
  const shifted = tpts.map((p, i) => {
    const a = tpts[Math.max(0, i - 1)], b = tpts[Math.min(tpts.length - 1, i + 1)];
    const dx = b[0] - a[0], dy = b[1] - a[1], ll = Math.hypot(dx, dy) || 1;
    return [p[0] + (-dy / ll) * offS, p[1] + (dx / ll) * offS, p[2] + 0.08];
  });
  obRails.addWallStrip(shifted, 0.55, 0.14, 0.05);
}
obRails.save('wide_tram_rails.obj');

// ── 3) Waterways & Palace Ponds
console.log('3) Building waterways & ponds...');
const waterData = JSON.parse(fs.readFileSync(path.join(DATA, 'water_wide_1908.json'), 'utf8'));
const obWater = new ObjBuilder('WideWater_1908');
for (const wb of waterData) {
  for (const p of wb.polys || []) obWater.addPrismWithHoles(p.ext, p.holes, wb.z_top - 0.02, wb.z_top + 0.07);
}
obWater.save('wide_water.obj');

// ── 4) Hanyangdoseong Fortress Wall & Palace Walls
console.log('4) Building Hanyangdoseong & palace walls...');
const wallsData = JSON.parse(fs.readFileSync(path.join(DATA, 'walls_wide_1908.json'), 'utf8'));
const obFort = new ObjBuilder('Hanyangdoseong_Wall');
const obPWall = new ObjBuilder('PalaceWalls_Body');
const obPCop = new ObjBuilder('PalaceWalls_Coping');
for (const w of wallsData) {
  if (w.kind === 'fortress') {
    obFort.addWallStrip(w.pts, w.width, w.height, 4.0);
  } else {
    obPWall.addWallStrip(w.pts, w.width, w.height, 3.0);
    const topPts = w.pts.map(([x, y, z]) => [x, y, z + w.height]);
    obPCop.addWallStrip(topPts, w.width + 0.75, 0.7, 0.15);
  }
}
obFort.save('wide_fortress_wall.obj');
obPWall.save('wide_palace_walls_body.obj');
obPCop.save('wide_palace_walls_coping.obj');

// ── 5) Procedural Palace / Shrine / Gate Masses (Changdeokgung, Jongmyo, Sungkyunkwan, Hyehwamun, Heunginjimun)
console.log('5) Building procedural palaces, shrines & city gates...');
const lmData = JSON.parse(fs.readFileSync(path.join(DATA, 'landmarks_wide_1908.json'), 'utf8'));
const obPalW = new ObjBuilder('PalaceMass_Walls');
const obPalR = new ObjBuilder('PalaceMass_Roofs');
const obGateS = new ObjBuilder('CityGates_Stone');
for (const pm of lmData.palace_masses) {
  const { ring, z_base: zb, wall_h: wh, roof_h: rh, zone, name: nm, major } = pm;
  const { cx, cy, ux, uy, vx, vy, hl, hw } = computeObb(ring);
  if (zone === 'hyehwamun' || zone === 'heunginjimun') {
    const baseH = zone === 'heunginjimun' ? 5.0 : 4.2;
    obGateS.addPrismWithHoles(ring, [], zb - 3.5, zb + baseH);
    const pavRing = ring.map(([x, y]) => [cx + (x - cx) * 0.82, cy + (y - cy) * 0.82]);
    obPalW.addPrismWithHoles(pavRing, [], zb + baseH, zb + wh);
    if (zone === 'heunginjimun') {
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.90, hw * 0.90, zb + baseH + 2.2, rh * 0.48, 1.8);
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.66, hw * 0.66, zb + wh, rh * 0.68, 1.6);
    } else {
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.88, hw * 0.88, zb + wh, rh, 1.7);
    }
  } else {
    obPalW.addPrismWithHoles(ring, [], zb - 3.0, zb + wh);
    if (nm.includes('인정전') || nm.includes('돈화문')) {
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.96, hw * 0.96, zb + wh * 0.58, rh * 0.45, 1.6);
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.72, hw * 0.72, zb + wh, rh * 0.68, 1.5);
    } else {
      obPalR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl, hw, zb + wh, rh, major ? 1.4 : 0.85);
    }
  }
}
obPalW.save('wide_palaces_walls.obj');
obPalR.save('wide_palaces_roofs.obj');
obGateS.save('wide_citygates_stone.obj');

// ── 6) Bake Existing Historic GLBs (keep lightweight architectural GLBs <= 45k tris; build crisp pitched-roof masses for heavy >45k photogrammetry scans!)
console.log('6) Baking existing historic landmarks (lightweight GLBs + crisp masses for heavy scans)...');
const bldsAll = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(ROOT, 'viewer/data/buildings.json'), 'utf8')).map((b) => [b.id, b]));
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({
    'draco3d.decoder': await draco3d.createDecoderModule(),
    'draco3d.encoder': await draco3d.createEncoderModule(),
  });

const obGlbW = new ObjBuilder('HistGLB_Walls');
const obGlbR = new ObjBuilder('HistGLB_Roofs');
const obGlbS = new ObjBuilder('HistGLB_Stone');
const ROOF_KW = ['roof', 'tile', 'slate', '기와', '지붕', 'metal', 'eave', 'dark', 'charcoal', 'black', 'ridge'];
const STONE_KW = ['stone', 'plinth', 'base', 'granite', '기단', '석', 'foundation', 'wall_s', 'step', 'stair'];

function mat4Mul(a, b) {
  const out = new Float64Array(16);
  for (let c = 0; c < 4; c++) {
    for (let r = 0; r < 4; r++) {
      out[c * 4 + r] =
        a[0 * 4 + r] * b[c * 4 + 0] +
        a[1 * 4 + r] * b[c * 4 + 1] +
        a[2 * 4 + r] * b[c * 4 + 2] +
        a[3 * 4 + r] * b[c * 4 + 3];
    }
  }
  return out;
}
function nodeLocalMat(node) {
  return Float64Array.from(node.getMatrix());
}

let glbCount = 0, massCount = 0;
for (const item of lmData.existing_glbs) {
  if (!fs.existsSync(item.glb)) continue;
  let doc;
  try {
    doc = await io.read(item.glb);
  } catch (err) {
    console.warn('  Skip GLB:', item.id, err.message);
    continue;
  }
  let totalTris = 0;
  for (const m of doc.getRoot().listMeshes()) {
    for (const p of m.listPrimitives()) {
      totalTris += (p.getIndices()?.getCount() || p.getAttribute('POSITION')?.getCount() || 0) / 3;
    }
  }
  // Heavy scans (>45k tris) -> crisp matching Korean palace architectural model mass from exact buildings.json plan!
  if (totalTris > 45000 && bldsAll[item.id]?.plan?.length >= 3) {
    massCount++;
    const b = bldsAll[item.id];
    const ring = b.plan.map(([x, z]) => [x, -z]);
    const zb = item.loc[2];
    const totalH = Math.max(4.5, b.height || 7.0);
    const wh = totalH * 0.56;
    const rh = totalH * 0.52;
    const { cx, cy, ux, uy, vx, vy, hl, hw } = computeObb(ring);
    obGlbW.addPrismWithHoles(ring, [], zb - 2.8, zb + wh);
    if (item.name.includes('홍화문') || item.name.includes('통명전')) {
      obGlbR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.96, hw * 0.96, zb + wh * 0.62, rh * 0.45, 1.5);
      obGlbR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl * 0.72, hw * 0.72, zb + wh, rh * 0.68, 1.4);
    } else {
      obGlbR.addKoreanRoof(cx, cy, ux, uy, vx, vy, hl, hw, zb + wh, rh, 1.3);
    }
    continue;
  }

  glbCount++;
  const [tx, tyB, tzB] = item.loc; // Blender (X, Y_north, Z_up)
  const rotY = item.rot || 0;
  const [sx, sy, sz] = item.scale || [1, 1, 1];
  const cr = Math.cos(rotY), sr = Math.sin(rotY);

  const toBlender = (gx, gy, gz) => {
    const lx = gx * sx, ly = gy * sy, lz = gz * sz;
    const rx = lx * cr + lz * sr;
    const rz = -lx * sr + lz * cr;
    return [tx + rx, tyB - rz, tzB + ly];
  };

  function walkNode(node, parentMat) {
    const worldMat = parentMat ? mat4Mul(parentMat, nodeLocalMat(node)) : nodeLocalMat(node);
    const mesh = node.getMesh();
    if (mesh) {
      for (const prim of mesh.listPrimitives()) {
        const pos = prim.getAttribute('POSITION');
        if (!pos) continue;
        const mat = prim.getMaterial();
        const mname = ((mat?.getName() || '') + ' ' + (node.getName() || '') + ' ' + (mesh.getName() || '')).toLowerCase();
        let target = obGlbW;
        if (ROOF_KW.some((k) => mname.includes(k))) {
          target = obGlbR;
        } else if (STONE_KW.some((k) => mname.includes(k))) {
          target = obGlbS;
        } else if (mat) {
          const cf = mat.getBaseColorFactor();
          const lum = 0.299 * cf[0] + 0.587 * cf[1] + 0.114 * cf[2];
          if (lum < 0.24) target = obGlbR;
        }
        const vCount = pos.getCount();
        const vMap = new Array(vCount);
        const pTmp = [0, 0, 0];
        for (let i = 0; i < vCount; i++) {
          pos.getElement(i, pTmp);
          const x = worldMat[0] * pTmp[0] + worldMat[4] * pTmp[1] + worldMat[8] * pTmp[2] + worldMat[12];
          const y = worldMat[1] * pTmp[0] + worldMat[5] * pTmp[1] + worldMat[9] * pTmp[2] + worldMat[13];
          const z = worldMat[2] * pTmp[0] + worldMat[6] * pTmp[1] + worldMat[10] * pTmp[2] + worldMat[14];
          const [bx, by, bz] = toBlender(x, y, z);
          vMap[i] = target.v(bx, by, bz);
        }
        const idxAcc = prim.getIndices();
        if (idxAcc) {
          const ic = idxAcc.getCount();
          for (let i = 0; i + 2 < ic; i += 3) {
            target.tri(vMap[idxAcc.getScalar(i)], vMap[idxAcc.getScalar(i + 1)], vMap[idxAcc.getScalar(i + 2)]);
          }
        } else {
          for (let i = 0; i + 2 < vCount; i += 3) {
            target.tri(vMap[i], vMap[i + 1], vMap[i + 2]);
          }
        }
      }
    }
    for (const ch of node.listChildren()) walkNode(ch, worldMat);
  }
  for (const scene of doc.getRoot().listScenes()) {
    for (const rootNode of scene.listChildren()) walkNode(rootNode, null);
  }
}
console.log(`  Baked ${glbCount} lightweight GLBs + ${massCount} clean architectural masses.`);
obGlbW.save('wide_hist_glb_walls.obj');
obGlbR.save('wide_hist_glb_roofs.obj');
obGlbS.save('wide_hist_glb_stone.obj');

// ── 7) Low-Density White Urban Context Blocks
console.log('7) Building low-density white urban context blocks...');
const urbanData = JSON.parse(fs.readFileSync(path.join(DATA, 'urban_blocks_wide_1908.json'), 'utf8'));
const obUrban = new ObjBuilder('UrbanMass_White');
for (const ub of urbanData) {
  obUrban.addPrismWithHoles(ub.ring, [], ub.z_base - 3.0, ub.z_base + ub.height);
}
obUrban.save('wide_urban_white.obj');

// ── 8) Night Street Lamps & Gate Lanterns
console.log('8) Building night street lamps & historic gate lanterns...');
const obLamps = new ObjBuilder('Night_StreetLamps');
for (const [lx, ly, lz, pwr] of tramData.street_lamps) {
  obLamps.addOctaSphere(lx, ly, lz, pwr >= 0.9 ? 1.55 : 1.25);
}
obLamps.save('wide_night_lamps.obj');

const obGatesGlow = new ObjBuilder('Night_LandmarkGlow');
const gateSpots = tramData.landmark_glows || [
  [-795.0, -64.8, 49.0, 3.2],    // 돈화문
  [-693.3, 113.7, 56.0, 3.8],    // 인정전
  [-226.2, 46.3, 48.0, 2.8],     // 홍화문
  [-358.2, 36.5, 53.0, 3.2],     // 명정전
  [-436.0, -393.7, 47.0, 3.2],   // 종묘 정전
  [82.4, 227.8, 49.0, 2.5],      // 영희전 함춘문
  [-267.4, 781.7, 57.0, 3.0],    // 성균관 대성전
  [433.1, 1055.6, 70.0, 3.4],    // 혜화문
  [948.0, -813.0, 36.0, 3.8],    // 흥인지문
];
for (const [gx, gy, gz, gr] of gateSpots) obGatesGlow.addOctaSphere(gx, gy, gz, gr);
obGatesGlow.save('wide_night_gates.obj');

console.log('DONE! All Wavefront OBJ meshes saved to:', OUT);
