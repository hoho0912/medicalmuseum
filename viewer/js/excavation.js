import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

const MAX_EDGE_M = 6.0;
const MAX_SUBDIV_DEPTH = 6;
const OUTLINE_STEP_M = 2.5;

export function polyArea2D(pts) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x1, z1] = pts[i];
    const [x2, z2] = pts[(i + 1) % pts.length];
    a += x1 * z2 - x2 * z1;
  }
  return Math.abs(a) * 0.5;
}

export function computeZoneBounds(zone) {
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  for (const poly of (zone.polys || [])) {
    for (const [x, z] of poly) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (z < minZ) minZ = z;
      if (z > maxZ) maxZ = z;
    }
  }
  if (!Number.isFinite(minX)) {
    return { minX: 0, maxX: 0, minZ: 0, maxZ: 0, cx: 0, cz: 0, span: 40 };
  }
  const cx = (minX + maxX) * 0.5;
  const cz = (minZ + maxZ) * 0.5;
  const span = Math.max(maxX - minX, maxZ - minZ, 18);
  return { minX, maxX, minZ, maxZ, cx, cz, span };
}

export function matchesExcavationFilter(zone, filterKey) {
  if (!zone) return false;
  if (!filterKey || filterKey === 'all') return true;
  if (filterKey === 'heritage') return zone.kind === 'heritage';
  if (filterKey === 'salvage') return zone.kind === 'salvage';
  if (filterKey === 'pdf') return Boolean(zone.pdf);
  if (filterKey === 'early') return zone.eraGroup === 'early';
  if (filterKey === 'recent') return zone.eraGroup === 'recent';
  return true;
}

function subdivideTriangle(a, b, c, outTris, depth = 0) {
  const dab = Math.hypot(b[0] - a[0], b[1] - a[1]);
  const dbc = Math.hypot(c[0] - b[0], c[1] - b[1]);
  const dca = Math.hypot(a[0] - c[0], a[1] - c[1]);
  const maxD = Math.max(dab, dbc, dca);
  if (depth >= MAX_SUBDIV_DEPTH || maxD <= MAX_EDGE_M) {
    outTris.push([a, b, c]);
    return;
  }
  if (dab >= dbc && dab >= dca) {
    const m = [(a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5];
    subdivideTriangle(a, m, c, outTris, depth + 1);
    subdivideTriangle(m, b, c, outTris, depth + 1);
  } else if (dbc >= dab && dbc >= dca) {
    const m = [(b[0] + c[0]) * 0.5, (b[1] + c[1]) * 0.5];
    subdivideTriangle(a, b, m, outTris, depth + 1);
    subdivideTriangle(a, m, c, outTris, depth + 1);
  } else {
    const m = [(c[0] + a[0]) * 0.5, (c[1] + a[1]) * 0.5];
    subdivideTriangle(a, b, m, outTris, depth + 1);
    subdivideTriangle(m, b, c, outTris, depth + 1);
  }
}

function buildTerrainDrapedPolygonGeometry(pts, getWorldY, yOffset) {
  if (!pts || pts.length < 3) return null;
  const contour = pts.map(([x, z]) => new THREE.Vector2(x, z));
  const faces = THREE.ShapeUtils.triangulateShape(contour, []);
  if (!faces || !faces.length) return null;

  const tris = [];
  for (const [i0, i1, i2] of faces) {
    subdivideTriangle(pts[i0], pts[i1], pts[i2], tris, 0);
  }

  const positions = new Float32Array(tris.length * 9);
  let ptr = 0;
  for (const [p0, p1, p2] of tris) {
    // Ensure upward-facing (+Y) winding in XZ plane: (p1-p0) x (p2-p0) has negative 2D cross in (x, z) for +Y
    const cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]);
    const vA = p0;
    const vB = cross < 0 ? p1 : p2;
    const vC = cross < 0 ? p2 : p1;

    positions[ptr++] = vA[0];
    positions[ptr++] = getWorldY(vA[0], vA[1]) + yOffset;
    positions[ptr++] = vA[1];

    positions[ptr++] = vB[0];
    positions[ptr++] = getWorldY(vB[0], vB[1]) + yOffset;
    positions[ptr++] = vB[1];

    positions[ptr++] = vC[0];
    positions[ptr++] = getWorldY(vC[0], vC[1]) + yOffset;
    positions[ptr++] = vC[1];
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geom.computeVertexNormals();
  return geom;
}

function sampleClosedLoopPoints(pts, getWorldY, yOffset, stepM = OUTLINE_STEP_M) {
  const out = [];
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const a = pts[i];
    const b = pts[(i + 1) % n];
    const dist = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const steps = Math.max(1, Math.ceil(dist / stepM));
    for (let s = 0; s < steps; s++) {
      const t = s / steps;
      const x = a[0] + (b[0] - a[0]) * t;
      const z = a[1] + (b[1] - a[1]) * t;
      out.push(new THREE.Vector3(x, getWorldY(x, z) + yOffset, z));
    }
  }
  if (out.length) out.push(out[0].clone());
  return out;
}

function buildTerrainDrapedBorderRibbon(pts, getWorldY, yOffset, halfWidthM = 0.55) {
  const loop = sampleClosedLoopPoints(pts, getWorldY, yOffset, OUTLINE_STEP_M);
  if (loop.length < 3) return null;
  const pos = [];
  for (let i = 0; i < loop.length - 1; i++) {
    const p0 = loop[i];
    const p1 = loop[i + 1];
    const dx = p1.x - p0.x;
    const dz = p1.z - p0.z;
    const len = Math.hypot(dx, dz);
    if (len < 1e-4) continue;
    const nx = (-dz / len) * halfWidthM;
    const nz = (dx / len) * halfWidthM;

    const aL = [p0.x + nx, getWorldY(p0.x + nx, p0.z + nz) + yOffset, p0.z + nz];
    const aR = [p0.x - nx, getWorldY(p0.x - nx, p0.z - nz) + yOffset, p0.z - nz];
    const bL = [p1.x + nx, getWorldY(p1.x + nx, p1.z + nz) + yOffset, p1.z + nz];
    const bR = [p1.x - nx, getWorldY(p1.x - nx, p1.z - nz) + yOffset, p1.z - nz];

    pos.push(...aL, ...bL, ...bR);
    pos.push(...aL, ...bR, ...aR);
  }
  if (!pos.length) return null;
  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geom.computeVertexNormals();
  return geom;
}

export function buildExcavationSystem(excavationData, getWorldY, onBadgeClick) {
  const root = new THREE.Group();
  root.name = 'ExcavationZonesRoot';

  const zones = excavationData?.zones || [];
  // Draw largest polygons lower, smaller polygons slightly higher to avoid overlap occlusion
  const ordered = [...zones].sort((a, b) => {
    const areaA = Math.max(...(a.polys || [[]]).map(polyArea2D));
    const areaB = Math.max(...(b.polys || [[]]).map(polyArea2D));
    return areaB - areaA;
  });

  const items = [];
  const itemById = new Map();
  const clickableMeshes = [];

  ordered.forEach((zone, drawIdx) => {
    const group = new THREE.Group();
    group.name = `ExcavationZone_${zone.id}`;
    group.userData = { excavationId: zone.id, num: zone.num };

    const baseOffset = 0.30 + drawIdx * 0.024;
    const baseRenderOrder = 6 + drawIdx;
    const color = new THREE.Color(zone.color || '#d97706');
    const bounds = computeZoneBounds(zone);

    const fillMat = new THREE.MeshBasicMaterial({
      color,
      transparent: true,
      opacity: 0.34,
      side: THREE.DoubleSide,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    });

    const outlineMat = zone.pdf
      ? new THREE.LineBasicMaterial({
          color,
          transparent: true,
          opacity: 0.96,
          depthWrite: false,
        })
      : new THREE.LineDashedMaterial({
          color,
          dashSize: 2.6,
          gapSize: 1.5,
          transparent: true,
          opacity: 0.94,
          depthWrite: false,
        });

    const highlightRibbonMat = new THREE.MeshBasicMaterial({
      color: 0xffd87a,
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -4,
      polygonOffsetUnits: -4,
    });

    const fillMeshes = [];
    const outlineLines = [];
    const highlightMeshes = [];
    const subFillMats = [];

    for (const poly of (zone.polys || [])) {
      const fillGeom = buildTerrainDrapedPolygonGeometry(poly, getWorldY, baseOffset);
      if (fillGeom) {
        const mesh = new THREE.Mesh(fillGeom, fillMat);
        mesh.renderOrder = baseRenderOrder;
        mesh.userData = { excavationId: zone.id, isExcavationFill: true, drawIdx };
        group.add(mesh);
        fillMeshes.push(mesh);
        clickableMeshes.push(mesh);
      }

      const loopPts = sampleClosedLoopPoints(poly, getWorldY, baseOffset + 0.10);
      if (loopPts.length >= 2) {
        const lineGeom = new THREE.BufferGeometry().setFromPoints(loopPts);
        const line = new THREE.Line(lineGeom, outlineMat);
        if (!zone.pdf) line.computeLineDistances();
        line.renderOrder = baseRenderOrder + 20;
        group.add(line);
        outlineLines.push(line);
      }

      const hiGeom = buildTerrainDrapedBorderRibbon(poly, getWorldY, baseOffset + 0.16, 0.58);
      if (hiGeom) {
        const hiMesh = new THREE.Mesh(hiGeom, highlightRibbonMat);
        hiMesh.visible = false;
        hiMesh.renderOrder = baseRenderOrder + 35;
        group.add(hiMesh);
        highlightMeshes.push(hiMesh);
      }
    }

    // Real CAD / measured internal archaeological features (subPolys)
    for (const sp of (zone.subPolys || [])) {
      const spColor = new THREE.Color(sp.color || '#b45309');
      const spFillMat = new THREE.MeshBasicMaterial({
        color: spColor,
        transparent: true,
        opacity: 0.62,
        side: THREE.DoubleSide,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -3,
        polygonOffsetUnits: -3,
      });
      subFillMats.push(spFillMat);

      const spGeom = buildTerrainDrapedPolygonGeometry(sp.pts, getWorldY, baseOffset + 0.08);
      if (spGeom) {
        const spMesh = new THREE.Mesh(spGeom, spFillMat);
        spMesh.renderOrder = baseRenderOrder + 18;
        spMesh.userData = { excavationId: zone.id, isExcavationFill: true, drawIdx: drawIdx + 0.5 };
        group.add(spMesh);
        clickableMeshes.push(spMesh);
      }

      const spLoop = sampleClosedLoopPoints(sp.pts, getWorldY, baseOffset + 0.14, 1.5);
      if (spLoop.length >= 2) {
        const spLineGeom = new THREE.BufferGeometry().setFromPoints(spLoop);
        const spLineMat = new THREE.LineBasicMaterial({
          color: spColor,
          transparent: true,
          opacity: 0.98,
          depthWrite: false,
        });
        const spLine = new THREE.Line(spLineGeom, spLineMat);
        spLine.renderOrder = baseRenderOrder + 25;
        group.add(spLine);
      }
    }

    // 3D numbered badges (CSS2DObject)
    const badgeObjs = [];
    const badgeEls = [];
    (zone.badges || []).forEach(([bx, bz], bIdx) => {
      const div = document.createElement('div');
      div.className = `label-3d excavation-badge${bIdx > 0 ? ' secondary' : ''}`;
      div.textContent = String(zone.num);
      div.dataset.excavationId = zone.id;
      div.style.backgroundColor = zone.color || '#d97706';
      div.title = `[${zone.num}번 · ${zone.yearLabel}] ${zone.title} (${zone.area})`;
      div.addEventListener('click', (ev) => {
        ev.stopPropagation();
        if (onBadgeClick) onBadgeClick(zone.id);
      });

      const badgeObj = new CSS2DObject(div);
      badgeObj.position.set(bx, getWorldY(bx, bz) + 3.2, bz);
      badgeObj.visible = false;
      div.style.display = 'none';
      badgeObj.userData = { isExcavationBadge: true, excavationId: zone.id, bx, bz };
      group.add(badgeObj);
      badgeObjs.push(badgeObj);
      badgeEls.push(div);
    });

    root.add(group);
    const item = {
      zone,
      group,
      bounds,
      drawIdx,
      fillMat,
      outlineMat,
      subFillMats,
      fillMeshes,
      outlineLines,
      highlightMeshes,
      badgeObjs,
      badgeEls,
    };
    items.push(item);
    itemById.set(zone.id, item);
  });

  // Sort items back to chronological num order for convenience, while keeping drawIdx
  items.sort((a, b) => a.zone.num - b.zone.num);

  return {
    root,
    items,
    itemById,
    clickableMeshes,
  };
}
