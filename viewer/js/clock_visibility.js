import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

export const ZONE_KEY_BY_CODE = [
  'occ',   // 0: 지형 차폐
  'occ',   // 1: 건물·탑체·성곽 차폐
  'north', // 2: 북측 시계 미설치 사각 (기하)
  'sil',   // 3: 탑체 실루엣만 (실효 <5')
  'theo',  // 4: 이론 상한 (실효 5'~10')
  'disc',  // 5: 원형 인지 계산 구역 (실효 10', 판독 외)
  'read',  // 6: 시각 개략 판독 (실효 0.5')
  'read',  // 7: 시각 정밀 판독 (실효 1.0')
];

export const SUB_LABEL_BY_CODE = [
  '지형 차폐',
  '건물·탑체·성곽 차폐',
  '북측 시계 미설치 사각',
  '④ 탑체 실루엣만 (실효 859m 밖)',
  '③ 이론 상한 (실효 5′~10′)',
  '② 원형 인지 계산 구역 (실효 10′)',
  '① 시각 개략 판독 (실효 103~206m)',
  '① 시각 정밀 판독 (실효 ≤103m)',
];

export function decodeVisibilityRle(rle, totalCells) {
  const out = new Uint8Array(totalCells);
  if (!Array.isArray(rle)) return out;
  let ptr = 0;
  for (let i = 0; i + 1 < rle.length; i += 2) {
    const val = rle[i] & 0xff;
    const count = rle[i + 1] | 0;
    const end = Math.min(totalCells, ptr + count);
    out.fill(val, ptr, end);
    ptr = end;
    if (ptr >= totalCells) break;
  }
  return out;
}

export function zoneKeyFromCode(code) {
  return ZONE_KEY_BY_CODE[code] || 'occ';
}

export function bearingKoFromTower(dx, dz) {
  // +X = 동, +Z = 남, -X = 서, -Z = 북
  const deg = ((Math.atan2(dx, -dz) * 180) / Math.PI + 360) % 360;
  const dirs = ['북', '북동', '동', '남동', '남', '남서', '서', '북서'];
  return dirs[Math.round(deg / 45) % 8];
}

export function sampleVisibilityAtWorld(grid, data, worldX, worldZ) {
  if (!grid || !data?.grid || !data?.tower) return null;
  const g = data.grid;
  if (worldX < g.xMin || worldX >= g.xMax || worldZ < g.zMin || worldZ >= g.zMax) return null;
  const ix = Math.floor((worldX - g.xMin) / g.resM);
  const iz = Math.floor((worldZ - g.zMin) / g.resM);
  if (ix < 0 || ix >= g.w || iz < 0 || iz >= g.h) return null;
  const code = grid[iz * g.w + ix];
  const zoneKey = zoneKeyFromCode(code);
  const dx = worldX - data.tower.x;
  const dz = worldZ - data.tower.z;
  const distM = Math.hypot(dx, dz);
  const dirKo = distM < 8 ? '시계탑 직하' : `${bearingKoFromTower(dx, dz)}쪽`;
  return {
    code,
    zoneKey,
    subLabel: SUB_LABEL_BY_CODE[code] || '',
    distM,
    dirKo,
  };
}

export function paintVisibilityImageData(pixels, cw, ch, grid, gw, gh, hiddenZones) {
  const hidden = hiddenZones || new Set();
  const visByCode = new Uint8Array(8);
  for (let c = 0; c < 8; c++) {
    visByCode[c] = hidden.has(ZONE_KEY_BY_CODE[c]) ? 0 : 1;
  }
  const at = (ix, iy) => {
    if (ix < 0 || ix >= gw || iy < 0 || iy >= gh) return -1;
    return grid[iy * gw + ix];
  };
  const scaleX = Math.max(1, Math.round(cw / gw));
  const scaleY = Math.max(1, Math.round(ch / gh));

  for (let iy = 0; iy < gh; iy++) {
    const rowOff = iy * gw;
    for (let ix = 0; ix < gw; ix++) {
      const c = grid[rowOff + ix];
      const x0 = ix * scaleX;
      const y0 = iy * scaleY;
      if (!visByCode[c]) {
        for (let dy = 0; dy < scaleY; dy++) {
          let p = ((y0 + dy) * cw + x0) * 4;
          for (let dx = 0; dx < scaleX; dx++) {
            pixels[p] = 0;
            pixels[p + 1] = 0;
            pixels[p + 2] = 0;
            pixels[p + 3] = 0;
            p += 4;
          }
        }
        continue;
      }

      const nbL = at(ix - 1, iy);
      const nbR = at(ix + 1, iy);
      const nbU = at(ix, iy - 1);
      const nbD = at(ix, iy + 1);

      const isReadEdge = (c >= 6) && (
        (nbL !== -1 && nbL < 6) || (nbR !== -1 && nbR < 6) ||
        (nbU !== -1 && nbU < 6) || (nbD !== -1 && nbD < 6)
      );
      const isPrecEdge = (c === 7) && (
        (nbL !== -1 && nbL < 7) || (nbR !== -1 && nbR < 7) ||
        (nbU !== -1 && nbU < 7) || (nbD !== -1 && nbD < 7)
      );
      const isDiscEdge = (c >= 5) && (
        (nbL !== -1 && nbL < 5) || (nbR !== -1 && nbR < 5) ||
        (nbU !== -1 && nbU < 5) || (nbD !== -1 && nbD < 5)
      );
      const isTheoEdge = (c >= 4) && (
        (nbL !== -1 && nbL < 4) || (nbR !== -1 && nbR < 4) ||
        (nbU !== -1 && nbU < 4) || (nbD !== -1 && nbD < 4)
      );
      const isNorthEdge = (c === 2) && (
        (nbL !== -1 && nbL !== 2) || (nbR !== -1 && nbR !== 2) ||
        (nbU !== -1 && nbU !== 2) || (nbD !== -1 && nbD !== 2)
      );

      for (let dy = 0; dy < scaleY; dy++) {
        const py = y0 + dy;
        let p = (py * cw + x0) * 4;
        for (let dx = 0; dx < scaleX; dx++) {
          const px = x0 + dx;
          let r = 0;
          let g = 0;
          let b = 0;
          let a = 0;

          if (c === 7) {
            r = 205; g = 42; b = 34; a = 152;
          } else if (c === 6) {
            r = 238; g = 146; b = 36; a = 148;
          } else if (c === 5) {
            r = 34; g = 126; b = 174; a = 104;
          } else if (c === 4) {
            // 이론 상한(5'~10')은 다른 구역보다 옅은 색으로 칠함
            r = 115; g = 152; b = 192; a = 42;
          } else if (c === 3) {
            r = 182; g = 122; b = 176; a = 104;
          } else if (c === 2) {
            if (((px + py) % 7 === 0) || (((px - py) % 7 + 7) % 7 === 0)) {
              r = 152; g = 106; b = 50; a = 188;
            } else {
              r = 120; g = 88; b = 52; a = 92;
            }
          } else if (c === 1) {
            if ((px + py) % 6 === 0) {
              r = 24; g = 28; b = 36; a = 182;
            } else {
              r = 36; g = 40; b = 48; a = 126;
            }
          } else {
            if ((px + py) % 8 === 0) {
              r = 30; g = 36; b = 44; a = 174;
            } else {
              r = 44; g = 50; b = 58; a = 130;
            }
          }

          if (isReadEdge) {
            if (dx === 0 || dy === 0) {
              r = 255; g = 255; b = 255; a = 245;
            } else {
              r = 185; g = 28; b = 28; a = 255;
            }
          } else if (isPrecEdge) {
            r = 153; g = 27; b = 27; a = 225;
          } else if (isDiscEdge) {
            if (dx === 0 || dy === 0) {
              r = 255; g = 255; b = 255; a = 238;
            } else {
              r = 3; g = 105; b = 161; a = 250;
            }
          } else if (isNorthEdge) {
            r = 245; g = 194; b = 66; a = 235;
          } else if (isTheoEdge && ((px + py) % 6 < 3)) {
            r = 71; g = 108; b = 166; a = 175;
          }

          pixels[p] = r;
          pixels[p + 1] = g;
          pixels[p + 2] = b;
          pixels[p + 3] = a;
          p += 4;
        }
      }
    }
  }
}

function appendDrapedArcRibbon(cx, cz, radius, a0, a1, width, getWorldY, yOff, bounds, outPos) {
  const arcLen = Math.abs(a1 - a0) * radius;
  const steps = Math.max(2, Math.ceil(arcLen / 3.0));
  const halfW = width * 0.5;
  const pts = [];
  for (let i = 0; i <= steps; i++) {
    const a = a0 + ((a1 - a0) * i) / steps;
    const x = cx + Math.cos(a) * radius;
    const z = cz + Math.sin(a) * radius;
    if (x < bounds.xMin + 2 || x > bounds.xMax - 2 || z < bounds.zMin + 2 || z > bounds.zMax - 2) {
      return;
    }
    const nx = Math.cos(a);
    const nz = Math.sin(a);
    const lx = x + nx * halfW;
    const lz = z + nz * halfW;
    const rx = x - nx * halfW;
    const rz = z - nz * halfW;
    pts.push([
      lx, getWorldY(lx, lz) + yOff, lz,
      rx, getWorldY(rx, rz) + yOff, rz,
    ]);
  }
  for (let i = 0; i + 1 < pts.length; i++) {
    const p = pts[i];
    const q = pts[i + 1];
    outPos.push(
      p[0], p[1], p[2], p[3], p[4], p[5], q[0], q[1], q[2],
      q[0], q[1], q[2], p[3], p[4], p[5], q[3], q[4], q[5]
    );
  }
}

function buildDrapedRings(data, getWorldY) {
  const ringsGroup = new THREE.Group();
  ringsGroup.name = 'ClockVisibilityRings';
  const ringLabels = [];

  const bounds = data.grid;
  const cx = data.tower.x;
  const cz = data.tower.z;
  const yOff = 0.50;

  const ringSpec = {
    r1: { color: 0xffe4df, opacity: 0.84, width: 1.0, dashM: 6.0, gapM: 6.5, labelAngleDeg: 32 },
    r2: { color: 0xfff3d6, opacity: 0.88, width: 1.2, dashM: 7.0, gapM: 7.5, labelAngleDeg: 28 },
    d1: { color: 0xe2f3ff, opacity: 0.84, width: 1.5, dashM: 9.0, gapM: 9.5, labelAngleDeg: 24 },
    d2: { color: 0xd8e4f5, opacity: 0.68, width: 1.8, dashM: 12.0, gapM: 13.0, labelAngleDeg: 14 },
  };

  for (const ring of (data.rings || [])) {
    const spec = ringSpec[ring.kind] || ringSpec.d1;
    const pos = [];
    const r = ring.r;
    const stepRad = (spec.dashM + spec.gapM) / Math.max(r, 1);
    const dashRad = spec.dashM / Math.max(r, 1);
    for (let a = 0; a < Math.PI * 2; a += stepRad) {
      appendDrapedArcRibbon(cx, cz, r, a, Math.min(Math.PI * 2, a + dashRad), spec.width, getWorldY, yOff, bounds, pos);
    }
    if (pos.length) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
      geo.computeVertexNormals();
      const mat = new THREE.MeshBasicMaterial({
        color: spec.color,
        transparent: true,
        opacity: spec.opacity,
        side: THREE.DoubleSide,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -5,
        polygonOffsetUnits: -5,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.renderOrder = 7;
      ringsGroup.add(mesh);
    }

    // Distance label badge placed cleanly on the southeastern/eastern arc inside bounds
    const la = (spec.labelAngleDeg * Math.PI) / 180;
    const lx = cx + Math.cos(la) * r;
    const lz = cz + Math.sin(la) * r;
    if (lx > bounds.xMin + 24 && lx < bounds.xMax - 24 && lz > bounds.zMin + 24 && lz < bounds.zMax - 24) {
      const div = document.createElement('div');
      div.className = `label-3d clock-vis-ring-tag ring-${ring.kind}`;
      div.textContent = ring.label;
      div.title = `${ring.desc} (실효거리 기준선 · 직선 ${ring.label} 원)`;
      const obj = new CSS2DObject(div);
      obj.position.set(lx, getWorldY(lx, lz) + 3.0, lz);
      obj.visible = false;
      div.style.display = 'none';
      ringsGroup.add(obj);
      ringLabels.push(obj);
    }
  }

  // 3-face (E/S/W) indicator ring around the clock dial elevation (GL +22.10m, gap on North face)
  // After rotateX(-PI/2), theta=0 is +X(E), PI/2 is -Z(N), PI is -X(W), 3PI/2 is +Z(S).
  // Spanning [0.75*PI, 2.25*PI] covers NW -> W -> S -> E -> NE and leaves North open.
  const towerBaseY = getWorldY(cx, cz);
  const clockWorldY = towerBaseY + (data.tower.clockHeightModelGL || 22.1);
  const arcGeo = new THREE.RingGeometry(4.6, 5.4, 48, 1, Math.PI * 0.75, Math.PI * 1.5);
  arcGeo.rotateX(-Math.PI / 2);
  const arcMat = new THREE.MeshBasicMaterial({
    color: 0xffd166,
    transparent: true,
    opacity: 0.92,
    side: THREE.DoubleSide,
    depthWrite: false,
  });
  const arcMesh = new THREE.Mesh(arcGeo, arcMat);
  arcMesh.position.set(cx, clockWorldY, cz);
  arcMesh.renderOrder = 9;
  ringsGroup.add(arcMesh);

  // Subtle vertical beam from tower ground to clock level
  const beamGeo = new THREE.BufferGeometry().setFromPoints([
    new THREE.Vector3(cx, towerBaseY + 0.5, cz),
    new THREE.Vector3(cx, clockWorldY + 4.5, cz),
  ]);
  const beamMat = new THREE.LineBasicMaterial({
    color: 0xffd166,
    transparent: true,
    opacity: 0.65,
    depthWrite: false,
  });
  const beamLine = new THREE.Line(beamGeo, beamMat);
  beamLine.renderOrder = 8;
  ringsGroup.add(beamLine);

  return { ringsGroup, ringLabels };
}

export function buildClockVisibilitySystem(data, terrainGeom, getWorldY) {
  if (!data?.grid || !data?.rle || !terrainGeom) return null;

  const { w: gw, h: gh, totalCells } = data.grid;
  const grid = decodeVisibilityRle(data.rle, totalCells);
  const cw = gw * 2;
  const ch = gh * 2;

  const canvas = document.createElement('canvas');
  canvas.width = cw;
  canvas.height = ch;
  const ctx = canvas.getContext('2d');
  const imgData = ctx.createImageData(cw, ch);

  paintVisibilityImageData(imgData.data, cw, ch, grid, gw, gh, new Set());
  ctx.putImageData(imgData, 0, 0);

  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 8;
  texture.minFilter = THREE.LinearMipmapLinearFilter;
  texture.magFilter = THREE.LinearFilter;
  texture.needsUpdate = true;

  const material = new THREE.MeshBasicMaterial({
    map: texture,
    transparent: true,
    opacity: 0.82,
    depthWrite: false,
    polygonOffset: true,
    polygonOffsetFactor: -1,
    polygonOffsetUnits: -1,
  });

  const overlayMesh = new THREE.Mesh(terrainGeom, material);
  overlayMesh.name = 'ClockVisibility1908Overlay';
  overlayMesh.position.y = 0.30;
  overlayMesh.renderOrder = 1;

  const root = new THREE.Group();
  root.name = 'ClockVisibility1908Root';
  root.visible = false;
  root.add(overlayMesh);

  let builtRings = buildDrapedRings(data, getWorldY);
  root.add(builtRings.ringsGroup);

  function disposeRings() {
    if (!builtRings?.ringsGroup) return;
    for (const lbl of builtRings.ringLabels) {
      if (lbl.element?.parentNode) lbl.element.parentNode.removeChild(lbl.element);
    }
    builtRings.ringsGroup.traverse((o) => {
      if (o.geometry) o.geometry.dispose();
      if (o.material) {
        if (Array.isArray(o.material)) o.material.forEach((m) => m.dispose());
        else o.material.dispose();
      }
    });
    root.remove(builtRings.ringsGroup);
    builtRings = null;
  }

  return {
    root,
    overlayMesh,
    grid,
    data,
    get ringsGroup() {
      return builtRings?.ringsGroup || null;
    },
    get ringLabels() {
      return builtRings?.ringLabels || [];
    },
    updateZones(hiddenZones) {
      paintVisibilityImageData(imgData.data, cw, ch, grid, gw, gh, hiddenZones);
      ctx.putImageData(imgData, 0, 0);
      texture.needsUpdate = true;
    },
    setOpacity(alpha) {
      material.opacity = Math.max(0.15, Math.min(1.0, Number(alpha) || 0.82));
    },
    rebuildRings(nextGetWorldY) {
      const wasRingVis = builtRings?.ringsGroup?.visible ?? true;
      const wasLblVis = builtRings?.ringLabels?.[0]?.visible ?? false;
      disposeRings();
      builtRings = buildDrapedRings(data, nextGetWorldY);
      builtRings.ringsGroup.visible = wasRingVis;
      for (const lbl of builtRings.ringLabels) {
        lbl.visible = wasLblVis;
        if (lbl.element) lbl.element.style.display = wasLblVis ? 'block' : 'none';
      }
      root.add(builtRings.ringsGroup);
    },
    setVisibility(showLayer, showRings, showRingLabels) {
      root.visible = Boolean(showLayer);
      if (builtRings?.ringsGroup) {
        builtRings.ringsGroup.visible = Boolean(showLayer && showRings);
      }
      const lblOn = Boolean(showLayer && showRings && showRingLabels);
      for (const lbl of (builtRings?.ringLabels || [])) {
        lbl.visible = lblOn;
        if (lbl.element) lbl.element.style.display = lblOn ? 'block' : 'none';
      }
    },
    sampleAt(worldX, worldZ) {
      return sampleVisibilityAtWorld(grid, data, worldX, worldZ);
    },
    dispose() {
      disposeRings();
      material.dispose();
      texture.dispose();
    },
  };
}
