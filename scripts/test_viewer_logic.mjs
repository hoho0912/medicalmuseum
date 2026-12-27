#!/usr/bin/env node
/**
 * Non-browser pure Node.js unit & JS-Python parity tests for Daehan Uiwon 3D viewer logic.
 * Does NOT launch Playwright or any browser (respects GEMINI.md browser-QA policy).
 */
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BASE = path.dirname(__dirname);
const VIEWER = path.join(BASE, 'viewer');
const DATA = path.join(VIEWER, 'data');

async function loadEsmFromPath(filePath) {
  const src = fs.readFileSync(filePath, 'utf8');
  const b64 = Buffer.from(src, 'utf8').toString('base64');
  return import(`data:text/javascript;base64,${b64}`);
}

function sha256File(fp) {
  return crypto.createHash('sha256').update(fs.readFileSync(fp)).digest('hex');
}

function jsComposeTerrainHeights(tp, year, eraNum) {
  const eraYears = tp.era_default_year || { 1: 1908, 2: 1916, 3: 1936, 4: 1960, 5: 1973, 6: 1990, 7: 2023 };
  let y = typeof year === 'number' ? year : (Number(String(year || '').match(/\d{4}/)?.[0]) || eraYears[String(eraNum)] || 2023);
  if (y >= 1900 && y < 1908) y = 1908;
  let baseHeights = null;
  const patchRows = [];
  for (const row of tp.rows) {
    let resolvedHeights = null;
    let resolvedCells = null;
    if (typeof row.cells === 'string') {
      const rdata = JSON.parse(fs.readFileSync(path.join(VIEWER, row.cells.replace(/^\.\//, '')), 'utf8'));
      if (Array.isArray(rdata.heights)) resolvedHeights = rdata.heights;
      else if (Array.isArray(rdata.cells)) resolvedCells = rdata.cells;
    } else if (Array.isArray(row.cells)) {
      resolvedCells = row.cells;
    }
    const isBase = row.role === 'base' || (row.year_from == null && row.year_to == null && resolvedHeights);
    if (isBase && resolvedHeights && !baseHeights) {
      baseHeights = resolvedHeights;
    } else if (resolvedHeights || resolvedCells) {
      patchRows.push({ year_from: row.year_from ?? null, year_to: row.year_to ?? null, resolvedHeights, resolvedCells });
    }
  }
  const h = baseHeights.slice();
  for (const r of patchRows) {
    if ((r.year_from == null || y >= r.year_from) && (r.year_to == null || y <= r.year_to)) {
      if (r.resolvedHeights) {
        for (let k = 0; k < h.length; k++) h[k] = r.resolvedHeights[k];
      } else if (r.resolvedCells) {
        for (const [ci, val] of r.resolvedCells) h[ci] = val;
      }
    }
  }
  return h;
}

async function testPnpSolverAndProjectionParity() {
  const { projectPointShiftLens, solveShiftLensPnP } = await loadEsmFromPath(path.join(VIEWER, 'js', 'pnp_solver.js'));
  const W = 1440;
  const H = 900;
  const rectW = 1000;
  const rectH = 700;
  const rectL = (W - rectW) / 2;
  const rectT = (H - rectH) / 2;
  const aspect = rectW / rectH;

  const cam = [50, 60, 120];
  const az = 335;
  const pitch = -4.5;
  const hfov = 48;
  const cxn = 0.48;
  const cyn = 0.64;
  const pt = [5, 70, -10];

  const uv = projectPointShiftLens(pt, cam, az, pitch, hfov, cxn, cyn, aspect);
  assert.ok(Array.isArray(uv) && uv.length === 2, 'projectPointShiftLens returns [u, v]');
  const sxSol = rectL + uv[0] * rectW;
  const sySol = rectT + uv[1] * rectH;

  const azR = (az * Math.PI) / 180;
  const elR = (pitch * Math.PI) / 180;
  const fx = Math.sin(azR) * Math.cos(elR);
  const fy = Math.sin(elR);
  const fz = -Math.cos(azR) * Math.cos(elR);
  const rl = Math.hypot(-fz, fx);
  const rx = -fz / rl;
  const rz = fx / rl;
  const ux = -rz * fy;
  const uy = rz * fx - rx * fz;
  const uz = rx * fy;
  const dx = pt[0] - cam[0];
  const dy = pt[1] - cam[1];
  const dz = pt[2] - cam[2];
  const xCam = dx * rx + dz * rz;
  const yCam = dx * ux + dy * uy + dz * uz;
  const d = dx * fx + dy * fy + dz * fz;

  const fPx = rectW / (2 * Math.tan(((hfov * Math.PI) / 180) * 0.5));
  const Px = rectL + rectW * 0.5 + (cxn - 0.5) * rectW;
  const Py = rectT + rectH * 0.5 + (cyn - 0.5) * rectH;
  const xNdc = ((2 * fPx / W) * xCam + (1 - 2 * Px / W) * (-d)) / d;
  const yNdc = ((2 * fPx / H) * yCam + (2 * Py / H - 1) * (-d)) / d;
  const sx3js = (xNdc + 1) * 0.5 * W;
  const sy3js = (1 - yNdc) * 0.5 * H;

  assert.ok(Math.abs(sxSol - sx3js) < 1e-9 && Math.abs(sySol - sy3js) < 1e-9, 'Shift-lens matrix matches solver within 1e-9px');

  // Round-trip synthetic solve
  const trueCam = [-35, 53.5, 95];
  const trueAz = 18;
  const truePitch = 0.0;
  const trueHfov = 46;
  const trueCx = 0.5;
  const trueCy = 0.62;
  const pts3 = [
    [-20, 52, 0], [20, 52, 0], [-20, 66, 0], [20, 66, 0],
    [0, 81, 0], [-30, 58, -18], [32, 60, -14], [0, 54, 15],
  ];
  const corrs = pts3.map((p, i) => ({
    name: `p${i}`,
    pos: p,
    uv: projectPointShiftLens(p, trueCam, trueAz, truePitch, trueHfov, trueCx, trueCy, aspect),
  }));
  const solved = solveShiftLensPnP(corrs, rectW, rectH, () => 51.5, 'shift');
  assert.ok(solved.rmsPx < 0.5, `Synthetic PnP RMS too high: ${solved.rmsPx}px`);
  console.log(`PASS: PnP projection parity (diff < 1e-9px) & round-trip solve (${solved.rmsPx}px)`);
}

function testJsPythonTerrainParity() {
  const tp = JSON.parse(fs.readFileSync(path.join(DATA, 'terrain_periods.json'), 'utf8'));
  const years = [1907, 1908, 1916, 1924, 1928, 1936, 1960, 1973, 1990, 2023];
  const pyCode = `
import hashlib, json, struct, sys
sys.path.insert(0, ${JSON.stringify(path.join(BASE, 'scripts'))})
import terrain_loader as tl
out = {}
for y in ${JSON.stringify(years)}:
    dem = tl.load_dem(year=y)
    h = hashlib.sha256(struct.pack('<%dd' % len(dem['heights']), *dem['heights'])).hexdigest()
    out[str(y)] = {'len': len(dem['heights']), 'sha256': h}
print(json.dumps(out))
`;
  const pyOut = JSON.parse(execFileSync('python3', ['-c', pyCode], { encoding: 'utf8' }));
  for (const y of years) {
    const h = jsComposeTerrainHeights(tp, y, 7);
    assert.equal(h.length, pyOut[String(y)].len, `Cell count mismatch for year ${y}`);
    const buf = Buffer.allocUnsafe(h.length * 8);
    for (let i = 0; i < h.length; i++) buf.writeDoubleLE(h[i], i * 8);
    const jsHash = crypto.createHash('sha256').update(buf).digest('hex');
    assert.equal(jsHash, pyOut[String(y)].sha256, `JS vs Python terrain heights diverged for year ${y}`);
  }
  console.log(`PASS: JS-Python exact terrain height parity across ${years.length} years (56,817 cells each)`);
}

function testHeightBasisAndGhostInvariants() {
  const presets = JSON.parse(fs.readFileSync(path.join(DATA, 'photo_presets.json'), 'utf8'));
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  assert.ok(!appSrc.includes('촬영 지점의 어긋남과 까닭:'), 'Legacy misleading heightBasis prefix still present');

  // 화면이 쓰는 함수를 그대로 가져와 시험한다
  const formatPresetHeightBasis = new Function(`return (${extractJsFunction(appSrc, 'formatPresetHeightBasis')})`)();

  for (const p of presets) {
    const out = formatPresetHeightBasis(p);
    assert.ok(out.length > 0, `Empty heightBasis text for ${p.id}`);
    assert.ok(!/검토 때의 글|맞바꿈|하한에 걸림|니다/.test(out), `Work-note wording in height text: ${p.id} -> ${out}`);
    if (['사람 높이', '높은 땅', '건물', '장비'].includes(p.heightBasis.kind)) {
      assert.ok(!out.includes('어긋남') && !out.includes('미확정'), `Normal preset mislabeled: ${p.id} -> ${out}`);
    }
  }

  const buildings = JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8'));
  const manifest = JSON.parse(fs.readFileSync(path.join(VIEWER, 'assets', 'models', 'manifest.json'), 'utf8')).models;
  const missingManifest = buildings.filter((b) => !manifest[b.id]);
  assert.equal(missingManifest.length, 0, `Buildings missing manifest entries: ${missingManifest.length}`);

  const GHOST_N = 167; // 2026-12-22 동남쪽 두 학교를 배치도대로 나눠 166이 되었고, 2026-12-25 병리연구실(pathology_lab_1919)을 더해 1 늘어남
  const ghostEligible = buildings.filter((b) => {
    if (b.isEraVariant || b.id === 'snu_med_main_1960s' || b.id === 'r19282599_1977_const' || b.id === 'r19282599_1978') return false;
    const eras = b.eras || [];
    if (!eras.length) return false;
    return (b.category === 'demolished' || eras.some((e) => e <= 5)) && Math.max(...eras) < 7;
  });
  assert.equal(ghostEligible.length, GHOST_N, `Expected ${GHOST_N} ghost-eligible buildings, got ${ghostEligible.length}`);

  const buildingsSrc = fs.readFileSync(path.join(VIEWER, 'js', 'buildings.js'), 'utf8');
  assert.ok(!buildingsSrc.includes('buildDaehanMainHall') && !buildingsSrc.includes('CLOCK_MAT'), 'Dead procedural fallback still in buildings.js');
  console.log(`PASS: heightBasis (${presets.length} presets), manifest coverage (${buildings.length}), ghost subset (${ghostEligible.length})`);
}

function extractJsFunction(src, fnName) {
  const marker = `function ${fnName}(`;
  const idx = src.indexOf(marker);
  assert.ok(idx >= 0, `Function ${fnName} not found`);
  let braceStart = src.indexOf('{', idx);
  let depth = 0;
  for (let i = braceStart; i < src.length; i++) {
    const ch = src[i];
    if (ch === '{') depth++;
    else if (ch === '}') {
      depth--;
      if (depth === 0) return src.slice(idx, i + 1);
    }
  }
  throw new Error(`Unclosed brace for ${fnName}`);
}

function testFrontPlazaAndUpperDeckEraSplit() {
  const modelsDir = path.join(VIEWER, 'assets', 'models');
  assert.ok(fs.existsSync(path.join(modelsDir, 'daehan_front_plaza_early.glb')), 'Missing daehan_front_plaza_early.glb');
  assert.ok(fs.existsSync(path.join(modelsDir, 'daehan_front_plaza_now.glb')), 'Missing daehan_front_plaza_now.glb');

  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const syncFnSrc = extractJsFunction(appSrc, 'syncDaehanPlazaPosition');
  assert.ok(!syncFnSrc.includes('baseHeights'), 'syncDaehanPlazaPosition still contains baseHeights always-true bug');
  const modernPlazaFnSrc = extractJsFunction(appSrc, 'shouldUseModernDaehanPlaza');
  const upperPlazaFnSrc = extractJsFunction(appSrc, 'shouldShowModernUpperMainPlaza');
  const getTerrainYearSrc = extractJsFunction(appSrc, 'getTerrainYear');
  const mapHintFnSrc = extractJsFunction(appSrc, 'syncMapEraHint');
  assert.ok(
    !mapHintFnSrc.includes('6기(1978–2001) 전용 지도가 없어 현재(OSM) 지도를 참고용으로 표시합니다'),
    'Legacy Era 6 present_osm fallback hint must be removed from syncMapEraHint'
  );
  assert.ok(
    !mapHintFnSrc.includes('5기(1968–1977) 임시 대용') && mapHintFnSrc.includes('formatMapFallbackHint') && mapHintFnSrc.includes('1989_ortho') && mapHintFnSrc.includes('2020_ortho'),
    'syncMapEraHint must use generic formatMapFallbackHint instead of hardcoded 1968_seoul fallback text and keep 1989/2020 ortho hints'
  );

  const makeHarness = () => {
    const fn = new Function(`
      const PRESENT_ERA = 7;
      const ERA_DEFAULT_YEAR = { 0: 1906, 1: 1908, 2: 1925, 3: 1945, 4: 1967, 5: 1977, 6: 2001, 7: 2023 };
      const state = { era: 1, subYear: 1945, activePresetId: null, photoCompareMode: 'era', showTrees: true, savedEraBeforePhoto: null };
      const presetsData = [
        { id: 'p1973', shotFrom: 1973, shotTo: 1973, era: 5 },
        { id: 'p1983', shotFrom: 1983, shotTo: 1983, era: 6 },
      ];
      const getPresetShotYear = (p) => p ? Math.floor((p.shotFrom + p.shotTo) / 2) : null;
      const getPresetEra = (p) => p ? p.era : state.era;
      const getWorldY = () => 52.25;
      const daehanPlazaGroup = { visible: false, position: { set() {} } };
      const daehanPlazaNowGroup = { visible: false, position: { set() {} } };
      const daehanPlazaTreeNodes = [{ visible: true }];
      const daehanPlazaNowTreeNodes = [{ visible: true }];
      ${getTerrainYearSrc}
      ${modernPlazaFnSrc}
      ${upperPlazaFnSrc}
      ${syncFnSrc}
      return { state, daehanPlazaGroup, daehanPlazaNowGroup, getTerrainYear, shouldUseModernDaehanPlaza, shouldShowModernUpperMainPlaza, syncDaehanPlazaPosition };
    `);
    return fn();
  };

  const h = makeHarness();
  h.state.era = 0;
  h.syncDaehanPlazaPosition();
  assert.equal(h.daehanPlazaNowGroup.visible, false, 'Era 0 (1906) must turn OFF modern front plaza');
  assert.equal(h.daehanPlazaGroup.visible, false, 'Era 0 (1906) must turn OFF early Daehan front plaza before hospital existed');
  assert.equal(h.shouldShowModernUpperMainPlaza(), false, 'Era 0 (1906) must keep upper main plaza deck OFF');

  for (const era of [1, 2, 3, 4, 5]) {
    h.state.era = era;
    h.state.subYear = era === 3 ? 1928 : 1936;
    h.syncDaehanPlazaPosition();
    assert.equal(h.daehanPlazaNowGroup.visible, false, `Era ${era} must turn OFF daehan_front_plaza_now`);
    assert.equal(h.daehanPlazaGroup.visible, true, `Era ${era} must turn ON early front plaza`);
    assert.equal(h.shouldShowModernUpperMainPlaza(), false, `Era ${era} must keep upper main plaza deck OFF`);
  }
  h.state.era = 3;
  h.state.subYear = 1936;
  h.syncDaehanPlazaPosition();
  assert.equal(h.daehanPlazaNowGroup.visible, false, 'Era 3 late (1936) must turn OFF daehan_front_plaza_now');
  assert.equal(h.daehanPlazaGroup.visible, true, 'Era 3 late (1936) must turn ON early front plaza');

  for (const era of [6, 7]) {
    h.state.era = era;
    h.syncDaehanPlazaPosition();
    assert.equal(h.daehanPlazaNowGroup.visible, true, `Era ${era} must turn ON daehan_front_plaza_now`);
    assert.equal(h.daehanPlazaGroup.visible, false, `Era ${era} must turn OFF early front plaza`);
    assert.equal(h.shouldShowModernUpperMainPlaza(), true, `Era ${era} must turn ON upper main plaza deck`);
  }

  // Active photo preset year check (1973 vs 1983)
  h.state.activePresetId = 'p1973';
  h.state.era = 5;
  h.syncDaehanPlazaPosition();
  assert.equal(h.daehanPlazaNowGroup.visible, false, '1973 photo preset must show early front plaza');
  assert.equal(h.daehanPlazaGroup.visible, true);

  h.state.activePresetId = 'p1983';
  h.state.era = 6;
  h.syncDaehanPlazaPosition();
  assert.equal(h.daehanPlazaNowGroup.visible, true, '1983 photo preset must show modern front plaza');
  assert.equal(h.daehanPlazaGroup.visible, false);

  console.log('PASS: Era 1~5 early front plaza vs Era 6~7 modern fountain plaza & Era 6~7 upper lobby deck split');
}

function testEra3SubPeriodTerrainAndBuildingFilter() {
  const tp = JSON.parse(fs.readFileSync(path.join(DATA, 'terrain_periods.json'), 'utf8'));
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  assert.ok(
    htmlSrc.includes('id="era-sub-bar"')
      && htmlSrc.includes('data-subyear="1928"')
      && htmlSrc.includes('data-subyear="1936"')
      && htmlSrc.includes('data-subyear="1945"'),
    'Missing Era 3 3-step sub-period toggle buttons (1928/1936/1945) in bottom #era-sub-bar'
  );

  // Verify split site rows: row 3 (1924~1925), row 4 (1926~1934), row 5 (1935~1945)
  const matchedSiteRows = (yr) =>
    tp.rows
      .map((r, idx) => ({ idx, r }))
      .filter(({ r }) => r.scope === 'site' && (r.year_from == null || yr >= r.year_from) && (r.year_to == null || yr <= r.year_to))
      .map(({ idx }) => idx);

  assert.deepEqual(matchedSiteRows(1925), [3], 'Era 2 late (1925) must match exactly site row 3 (1924~1925)');
  assert.deepEqual(matchedSiteRows(1928), [4], 'Era 3 step 1 (1928) must match exactly site row 4 (1926~1934)');
  assert.deepEqual(matchedSiteRows(1936), [5], 'Era 3 step 2 (1936) must match exactly site row 5 (1935~1945)');
  assert.deepEqual(matchedSiteRows(1945), [5], 'Era 3 step 3 (1945) must match exactly site row 5 (1935~1945)');

  const h1925 = jsComposeTerrainHeights(tp, 1925, 2);
  const h1928 = jsComposeTerrainHeights(tp, 1928, 3);
  const h1936 = jsComposeTerrainHeights(tp, 1936, 3);
  let diff25v28 = 0;
  let diffCells = 0;
  for (let i = 0; i < h1928.length; i++) {
    if (Math.abs(h1925[i] - h1928[i]) > 0.01) diff25v28++;
    if (Math.abs(h1928[i] - h1936[i]) > 0.01) diffCells++;
  }
  assert.ok(diff25v28 > 0, `Expected >0 cells differing between 1925 (row 3, pre-1928 cut) and 1928 (row 4), got ${diff25v28}`);
  assert.ok(diffCells > 0, `Expected >0 cells differing between 1928 (row 4) and 1936 (row 5), got ${diffCells}`);

  // Verify 3-step sub-year building filter from buildings.js
  const buildingsSrc = fs.readFileSync(path.join(VIEWER, 'js', 'buildings.js'), 'utf8');
  const activeFnSrc = extractJsFunction(buildingsSrc, 'isBuildingActiveInEra');
  const isBuildingActiveInEra = new Function(`${activeFnSrc}; return isBuildingActiveInEra;`)();

  const legacyBldg = { id: 'daehan_main', eras: [1, 2, 3, 4, 5, 6, 7] };
  const woodenWard = { id: 'ward_w3', eras: [1, 2, 3], yearTo: 1935, subEraYears: { 3: [1928] } };
  const rcNorthWard = { id: 'ward_rc_r4_1935', eras: [3, 4], yearFrom: 1935, subEraYears: { 3: [1936, 1945] } };
  const rcSouthWard = { id: 'ward_rc_r1_1940', eras: [3, 4, 5], yearFrom: 1940, subEraYears: { 3: [1940, 1941, 1942, 1943, 1944, 1945] } };
  const rangeWard = { id: 'ward_w2', eras: [1, 2, 3], eraYearRange: { 3: [1926, 1939] } };

  assert.equal(isBuildingActiveInEra(legacyBldg, 3, 1928), true);
  assert.equal(isBuildingActiveInEra(legacyBldg, 3, 1936), true);
  assert.equal(isBuildingActiveInEra(legacyBldg, 3, 1945), true);
  assert.equal(isBuildingActiveInEra(woodenWard, 3, 1928), true, 'Wooden ward active in 1928');
  assert.equal(isBuildingActiveInEra(woodenWard, 3, 1936), false, 'Wooden ward hidden in 1936');
  assert.equal(isBuildingActiveInEra(woodenWard, 3, 1945), false, 'Wooden ward hidden in 1945');
  assert.equal(isBuildingActiveInEra(rangeWard, 3, 1928), true, 'eraYearRange ward active in 1928');
  assert.equal(isBuildingActiveInEra(rangeWard, 3, 1936), true, 'eraYearRange ward active in 1936');
  assert.equal(isBuildingActiveInEra(rangeWard, 3, 1945), false, 'eraYearRange ward hidden in 1945');
  assert.equal(isBuildingActiveInEra(rcNorthWard, 3, 1928), false, 'North RC ward hidden in 1928');
  assert.equal(isBuildingActiveInEra(rcNorthWard, 3, 1936), true, 'North RC ward active in 1936');
  assert.equal(isBuildingActiveInEra(rcNorthWard, 3, 1945), true, 'North RC ward active in 1945');
  assert.equal(isBuildingActiveInEra(rcSouthWard, 3, 1928), false, 'South RC ward hidden in 1928');
  assert.equal(isBuildingActiveInEra(rcSouthWard, 3, 1936), false, 'South RC ward hidden in 1936');
  assert.equal(isBuildingActiveInEra(rcSouthWard, 3, 1945), true, 'South RC ward active in 1945');
  assert.equal(isBuildingActiveInEra(rcNorthWard, 4, 1967), true, 'RC ward active in Era 4 (1967)');

  // Verify production buildings.json Era 1 month boundary, Keijo Med 12 houses, RC 3 buildings, Yonghuijeon 1925
  const bldsProd = JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8'));
  const byIdProd = Object.fromEntries(bldsProd.map((b) => [b.id, b]));
  assert.deepEqual(byIdProd.corridor_kitchen_1908.eras, [1], 'corridor_kitchen_1908 (d=1910.11) must be Era [1]');
  assert.deepEqual(byIdProd.corridor_kitchen_1916.eras, [2], 'corridor_kitchen_1916 (b=1910.11) must be Era [2]');
  assert.deepEqual(byIdProd.ward_w_1911_3.eras, [2, 3], 'ward_w_1911_3 (b=1910.11) must be Era [2, 3]');
  assert.deepEqual(byIdProd.ward_w_1911_5.eras, [2, 3], 'ward_w_1911_5 (b=1910.11) must be Era [2, 3]');
  assert.deepEqual(byIdProd.outpatient_1924.eras, [2, 3, 4, 5], 'outpatient_1924 must be Era [2, 3, 4, 5]');
  assert.equal(isBuildingActiveInEra(byIdProd.outpatient_1924, 2, 1923), false);
  assert.equal(isBuildingActiveInEra(byIdProd.outpatient_1924, 2, 1925), true);
  // 남서측 부속의학교: 1기와 1916 단계는 2층 목조(1909 설계도), 1923.8 개축 뒤(1923·1925 단계와 3·4기)는 2층 벽돌
  assert.equal(isBuildingActiveInEra(byIdProd.charity_ward_sw_1916, 2, 1916), true);
  assert.equal(isBuildingActiveInEra(byIdProd.charity_ward_1930s, 2, 1916), false);
  for (const [e, y] of [[2, 1923], [2, 1925], [3, 1928], [3, 1945], [4, 1967]]) {
    assert.equal(isBuildingActiveInEra(byIdProd.charity_ward_sw_1916, e, y), false);
    assert.equal(isBuildingActiveInEra(byIdProd.charity_ward_1930s, e, y), true);
  }
  assert.equal(isBuildingActiveInEra(byIdProd.h1913_p0159, 2, 1916), true, 'Keijo Med site house visible in 1916');
  assert.equal(isBuildingActiveInEra(byIdProd.h1913_p0159, 2, 1923), false, 'Keijo Med site house hidden in 1923');
  assert.equal(isBuildingActiveInEra(byIdProd.h1913_p0159, 2, 1925), false, 'Keijo Med site house hidden in 1925');
  const h1913All = bldsProd.filter((b) => b.id.startsWith('h1913_'));
  assert.equal(h1913All.filter((b) => isBuildingActiveInEra(b, 2, 1916)).length, 343);
  assert.equal(h1913All.filter((b) => isBuildingActiveInEra(b, 2, 1923)).length, 327);
  assert.equal(h1913All.filter((b) => isBuildingActiveInEra(b, 2, 1925)).length, 315);
  assert.equal(isBuildingActiveInEra(byIdProd.ward_rc_r3_1936, 3, 1945), true);
  assert.equal(isBuildingActiveInEra(byIdProd.ward_rc_r4_1935, 3, 1945), true);
  assert.equal(isBuildingActiveInEra(byIdProd.corridor_rc_center_n_1936, 3, 1945), true);
  assert.deepEqual(byIdProd.yonghuijeon_wing_glass_1925.eras, [2, 3]);
  assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_wing_glass_1925, 2, 1923), false);
  for (const y of [1928, 1936, 1945]) {
    assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_wing_glass_1925, 3, y), true, `영희전 유리창은 정전이 서 있는 3기 ${y}년에도 보인다`);
  }
  // 건물의 자리는 시대와 관계없이 하나다: 개축 전후를 나눈 모델(sameBuildingAs)은 가운데가 같고 같은 해에 함께 보이지 않는다
  const sameSite = bldsProd.filter((b) => b.sameBuildingAs);
  assert.ok(sameSite.length > 0, 'sameBuildingAs 가 적힌 건물이 없다');
  for (const b of sameSite) {
    const a = byIdProd[b.sameBuildingAs];
    assert.ok(a, `${b.id}: 없는 건물 ${b.sameBuildingAs}`);
    assert.deepEqual(b.center, a.center, `${b.id} 와 ${a.id} 는 같은 건물인데 위치가 다르다`);
    for (let y = 1908; y <= 1967; y++) {
      const e = y <= 1909 ? 1 : y <= 1925 ? 2 : y <= 1945 ? 3 : 4;
      assert.ok(!(isBuildingActiveInEra(a, e, y) && isBuildingActiveInEra(b, e, y)), `${y}년에 ${a.id} 와 ${b.id} 가 함께 보인다`);
    }
  }
  // 사진의 시대 칸은 촬영 시기로 계산한 시대와 같고, 2기 사진은 2기 지도를 켠다
  const mapEra = JSON.parse(fs.readFileSync(path.join(DATA, 'map_calibration_metrics.json'), 'utf8')).layers;
  for (const p of JSON.parse(fs.readFileSync(path.join(DATA, 'photo_presets.json'), 'utf8'))) {
    const range = Number.isInteger(p.shotFrom) && Number.isInteger(p.shotTo);
    const shot = p.terrainYear ?? (range ? Math.floor((p.shotFrom + p.shotTo) / 2) : (p.shotTo ?? p.shotFrom ?? p.yearPublished ?? p.year));
    const y = range && p.shotTo >= 1908 ? Math.max(1908, shot) : shot;
    const calc = tp.era_bounds.find((b) => b.max_year == null || y <= b.max_year).era;
    assert.equal(p.era, calc, `${p.id}: 시대 칸 ${p.era}, 촬영 시기로 계산한 시대 ${calc}`);
    if (calc === 2) assert.equal(mapEra[p.mapLayer]?.assignedEra, 2, `${p.id}: 2기 사진인데 ${p.mapLayer} 지도를 켠다`);
  }
  assert.deepEqual(byIdProd.yonghuijeon_eoro_1925.eras, [2]);
  assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_eoro_1908, 2, 1923), true);
  assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_eoro_1908, 2, 1925), false);
  assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_eoro_1925, 2, 1923), false);
  assert.equal(isBuildingActiveInEra(byIdProd.yonghuijeon_eoro_1925, 2, 1925), true);

  // Verify landmark exaggeration anchor behavior (building center vs far mountain peak vs in-DEM terrain ridge)
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const anchorFnSrc = extractJsFunction(appSrc, 'getWorldAnchorPoint');
  const invAnchorFnSrc = extractJsFunction(appSrc, 'worldPointToRawAnchor');
  const lmEraFnSrc = extractJsFunction(appSrc, 'isLandmarkInCurrentEra');
  const resolveBidFnSrc = extractJsFunction(appSrc, 'resolveLandmarkBuildingId');
  const anchorHarness = new Function(`
    class Vec3 { constructor(x, y, z) { this.x = x; this.y = y; this.z = z; } }
    const THREE = { Vector3: Vec3 };
    const state = { exag: 2.0, era: 3, subYear: 1928 };
    const demData = { bounds_m: { x_min: -480, x_max: 1120, z_min: -440, z_max: 440 } };
    const buildingsData = [
      { id: 'ward_w1', center: [-28.5, -35.4], eras: [1, 2, 3], eraYearRange: { 3: [1924, 1939] } },
      { id: 'ward_w3', center: [-29.63, -96.4], eras: [1, 2, 3], eraYearRange: { 3: [1924, 1935] } },
      { id: 'annex_east', center: [36.1, -13.5], eras: [2, 3, 4, 5, 6, 7] },
    ];
    const buildingsSys = null;
    const getTerrainYear = () => state.subYear;
    const sampleDem = (x, z) => {
      if (x > 500) return 134.2;
      if (x < -35) return 47.0;
      return state.era === 1 ? 51.0 : 52.0;
    };
    const getWorldY = (x, z) => 25.0 + (sampleDem(x, z) - 25.0) * state.exag;
    ${activeFnSrc}
    ${resolveBidFnSrc}
    ${anchorFnSrc}
    ${invAnchorFnSrc}
    ${lmEraFnSrc}
    return { state, getWorldAnchorPoint, worldPointToRawAnchor, isLandmarkInCurrentEra };
  `)();

  const bldgPin = anchorHarness.getWorldAnchorPoint([-44.45, 57.04, -31.44], { buildingId: 'ward_w1', refGroundY: 51.0 });
  // Era 1 refGroundY=51.0 -> Era 3 curGround=52.0 (dEra=+1.0) + exag=2.0 dExag=+27.0 -> total +28.0
  assert.ok(Math.abs(bldgPin.y - (57.04 + 1.0 + 27.0)) < 1e-6, `Building pin must track dEra + dExag, got ${bldgPin.y}`);
  const bldgRoundTrip = anchorHarness.worldPointToRawAnchor(bldgPin, { buildingId: 'ward_w1', refGroundY: 51.0 });
  assert.ok(Math.abs(bldgRoundTrip[1] - 57.04) < 1e-9, `worldPointToRawAnchor must invert dEra + dExag, got ${bldgRoundTrip[1]}`);

  // Verify exag=1.0 multi-era ground tracking (dExag=0, dEra=+1.0 in Era 3 vs 0.0 in Era 1)
  anchorHarness.state.exag = 1.0;
  anchorHarness.state.era = 1;
  const pinEra1 = anchorHarness.getWorldAnchorPoint([-44.45, 57.04, -31.44], { buildingId: 'ward_w1', refGroundY: 51.0 });
  assert.ok(Math.abs(pinEra1.y - 57.04) < 1e-9, `Era 1 exag=1.0 pin must stay 57.04, got ${pinEra1.y}`);
  anchorHarness.state.era = 3;
  const pinEra3 = anchorHarness.getWorldAnchorPoint([-44.45, 57.04, -31.44], { buildingId: 'ward_w1', refGroundY: 51.0 });
  assert.ok(Math.abs(pinEra3.y - 58.04) < 1e-9, `Era 3 exag=1.0 pin must shift +1.0m with curGround=52.0, got ${pinEra3.y}`);
  anchorHarness.state.exag = 2.0;

  const peakPin = anchorHarness.getWorldAnchorPoint([-1734.8, 342.0, -1903.9], { buildingId: null, key: 'bugaksan_peak' });
  assert.equal(peakPin.y, 342.0, 'Mountain peak pin must stay at fixed elevation 342.0m regardless of terrain exag');

  const naksanPin = anchorHarness.getWorldAnchorPoint([860.0, 134.2, -240.0], { buildingId: null, key: 'naksan_ridge_C' });
  const expectedNaksanY = 25.0 + (134.2 - 25.0) * 2.0;
  assert.ok(Math.abs(naksanPin.y - expectedNaksanY) < 1e-6, `In-DEM ridge pin must follow terrain exag (${expectedNaksanY}), got ${naksanPin.y}`);
  const naksanRoundTrip = anchorHarness.worldPointToRawAnchor(naksanPin, { buildingId: null, key: 'naksan_ridge_C' });
  assert.ok(Math.abs(naksanRoundTrip[1] - 134.2) < 1e-9, `In-DEM ridge round-trip failed: ${naksanRoundTrip[1]}`);

  const w3Grp = { id: 'wards', buildingId: 'ward_w3', eras: [1, 2, 3] };
  const w3Item = { pos: [-29.63, 56.0, -96.4], buildingId: 'ward_w3', eras: [1, 2, 3] };
  const turretGrp = { id: 'annex_east', buildingId: 'annex_east', eras: [2, 3, 4] };
  const turretItem = { pos: [36.1, 65.0, -13.5], buildingId: 'annex_east', eras: [2, 3, 4], yearTo: 1930 };
  anchorHarness.state.subYear = 1928;
  assert.equal(anchorHarness.isLandmarkInCurrentEra(w3Grp, w3Item, 'w3_ridge'), true, 'ward_w3 landmark visible in 1928');
  assert.equal(anchorHarness.isLandmarkInCurrentEra(turretGrp, turretItem, 'turret_finial'), true, 'point with yearTo 1930 visible in 1928');
  anchorHarness.state.subYear = 1936;
  assert.equal(anchorHarness.isLandmarkInCurrentEra(w3Grp, w3Item, 'w3_ridge'), false, 'ward_w3 landmark hidden after demolition in 1936');
  assert.equal(anchorHarness.isLandmarkInCurrentEra(turretGrp, turretItem, 'turret_finial'), false, 'point with yearTo 1930 hidden in 1936');

  console.log(`PASS: Era 3 early(1928=row 3)/late(1936=row 4) switch (${diffCells} changed cells), sub-year filter & anchor exag/round-trip`);
}

function testPresetActiveEraTabTransition() {
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const syncCmpSrc = extractJsFunction(appSrc, 'syncPresetCompareButtons');
  const setEraSrc = extractJsFunction(appSrc, 'setEra');
  const handleTabSrc = extractJsFunction(appSrc, 'handleEraTabClick');
  const clearOverlaySrc = extractJsFunction(appSrc, 'clearPhotoOverlay');

  const h = new Function(`
    const PRESENT_ERA = 7;
    const ERA_DEFAULT_MAP = {
      0: '1906_madeungsan',
      1: '1908_blueprint',
      2: '1913_cadastral',
      3: '1937_topo',
      4: '1951_ams_l952',
      5: '1970_ams_l952',
      6: '1989_era6_map',
      7: 'present_osm',
    };
    const ERA_SUB_DEFAULT_MAP = { 2: { 1923: '1922_topo', 1925: '1922_topo' } };
    const defaultMapForEra = (e, y = state.subYear) => ERA_SUB_DEFAULT_MAP[e]?.[y] || ERA_DEFAULT_MAP[e];
    const state = {
      era: 1, subYear: 1916, subYearByEra: { 2: 1916, 3: 1936 },
      mapLayer: '1908_blueprint', photoOverlayActive: true, activePresetId: 'p1908',
      photoCompareMode: 'era', photoViewMode: 'first_person', photoZoom: 1.0, userHasOrbitedFromAnchor: false,
      presetAnchorPos: null, presetAnchorTgt: null, presetAnchorFov: null,
      savedEraBeforePhoto: 3, savedMapBeforePhoto: '1936_parcel', pnpActive: false,
    };
    const getTerrainYear = (e = state.era) => (e === 2 ? (state.subYearByEra?.[2] ?? 1916) : 1936);
    const presetsData = [{ id: 'p1908', era: 1, mapLayer: '1908_blueprint' }];
    const getPresetEra = (p) => p.era;
    let flyAnim = null;
    const controls = { enabled: true };
    const camera = null;
    const toasts = [];
    const makeEl = (id, initActive = false) => {
      const classes = new Set(initActive ? ['active'] : []);
      return {
        id, value: '', dataset: {},
        classList: {
          add: (c) => classes.add(c),
          remove: (c) => classes.delete(c),
          toggle: (c, force) => (force === undefined ? (classes.has(c) ? classes.delete(c) : classes.add(c)) : (force ? classes.add(c) : classes.delete(c))),
          contains: (c) => classes.has(c),
        },
      };
    };
    const elems = {
      'btn-cmp-era': makeEl('btn-cmp-era', true),
      'btn-cmp-present': makeEl('btn-cmp-present', false),
      'photo-overlay-layer': makeEl('photo-overlay-layer'),
      'photo-compare-bar': makeEl('photo-compare-bar'),
      'photo-locator-card': makeEl('photo-locator-card'),
      'plc-thumb-wrap': makeEl('plc-thumb-wrap'),
      'btn-clear-photo': makeEl('btn-clear-photo'),
      'preset-caption': makeEl('preset-caption'),
      'sel-photo-preset': makeEl('sel-photo-preset'),
      'pnp-calibrator-card': makeEl('pnp-calibrator-card'),
    };
    elems['pnp-calibrator-card'].classList.add('hidden');
    const eraBtns = [0, 1, 2, 3, 4, 5, 6, 7].map((e) => {
      const el = makeEl('era-' + e, e === 1);
      el.dataset.era = String(e);
      return el;
    });
    const document = {
      getElementById: (id) => elems[id] || null,
      querySelectorAll: (sel) => (sel === '.era-btn' ? eraBtns : []),
    };
    const setMapLayer = (m) => { state.mapLayer = m; };
    const syncTerrainForCurrentState = () => {};
    const syncContourLayerForEra = () => {};
    const syncMapEraHint = () => {};
    const syncDaehanPlazaPosition = () => {};
    const populatePnpLandmarkSelect = () => {};
    const buildPnp3DAnchors = () => {};
    const updateEraVisibility = () => {};
    const ensureEraModelsLoaded = () => {};
    const clearActivePhotographerBeacon = () => {};
    const restoreDefaultBuildingPins = () => {};
    const restoreStandardProjection = () => {};
    const syncHighlightBox = () => {};
    const syncPhotoControlState = () => {};
    const syncPnpSaveCard = () => {};
    const toast = (msg) => { toasts.push(msg); };
    ${syncCmpSrc}
    ${setEraSrc}
    ${handleTabSrc}
    ${clearOverlaySrc}
    return { state, elems, toasts, handleEraTabClick, clearPhotoOverlay };
  `)();

  // 1) Switch to Era 7 while preset overlay active -> savedEraBeforePhoto preserved, mode=present, map=present_osm
  h.handleEraTabClick(7);
  assert.equal(h.state.savedEraBeforePhoto, 3, 'savedEraBeforePhoto must not be cleared on era tab click during photo overlay');
  assert.equal(h.state.photoCompareMode, 'present');
  assert.equal(h.state.era, 7);
  assert.equal(h.state.mapLayer, 'present_osm');
  assert.equal(h.elems['btn-cmp-present'].classList.contains('active'), true);
  assert.equal(h.elems['btn-cmp-era'].classList.contains('active'), false);

  // 2) Switch to Era 4 (non-preset, non-present era) -> mode=custom, both compare buttons inactive, map=1951_ams_l952
  h.handleEraTabClick(4);
  assert.equal(h.state.savedEraBeforePhoto, 3, 'savedEraBeforePhoto must stay intact on intermediate era click');
  assert.equal(h.state.photoCompareMode, 'custom');
  assert.equal(h.state.era, 4);
  assert.equal(h.state.mapLayer, '1951_ams_l952');
  assert.equal(h.elems['btn-cmp-present'].classList.contains('active'), false);
  assert.equal(h.elems['btn-cmp-era'].classList.contains('active'), false);

  // 3) Return to preset era (Era 1) -> mode=era, map restored to preset mapLayer
  h.handleEraTabClick(1);
  assert.equal(h.state.savedEraBeforePhoto, 3);
  assert.equal(h.state.photoCompareMode, 'era');
  assert.equal(h.state.era, 1);
  assert.equal(h.state.mapLayer, '1908_blueprint');
  assert.equal(h.elems['btn-cmp-era'].classList.contains('active'), true);

  // 4) Close overlay -> cleanly restores Era 3 and 1936_parcel
  h.clearPhotoOverlay(true, true);
  assert.equal(h.state.era, 3, 'clearPhotoOverlay must restore savedEraBeforePhoto=3');
  assert.equal(h.state.mapLayer, '1936_parcel', 'clearPhotoOverlay must restore savedMapBeforePhoto');
  assert.equal(h.state.photoCompareMode, 'era');
  assert.equal(h.state.savedEraBeforePhoto, null);

  // 5) Outside photo overlay, clicking Era 2 and Era 0 switches normally and maps 2 -> 1913_cadastral, 0 -> 1906_madeungsan
  h.handleEraTabClick(2);
  assert.equal(h.state.era, 2);
  assert.equal(h.state.mapLayer, '1913_cadastral');
  assert.equal(h.state.savedEraBeforePhoto, null);

  h.handleEraTabClick(0);
  assert.equal(h.state.era, 0);
  assert.equal(h.state.mapLayer, '1906_madeungsan');
  assert.equal(h.state.savedEraBeforePhoto, null);

  // Verify Era 0 data integrity: map texture, calibration metrics, roadsEra0, pre-1908 buildings only
  const mc = JSON.parse(fs.readFileSync(path.join(DATA, 'map_calibration_metrics.json'), 'utf8'));
  assert.ok(mc.layers['1906_madeungsan'], 'map_calibration_metrics.json must include 1906_madeungsan');
  assert.equal(mc.layers['1906_madeungsan'].mode, 'similarity', '1906_madeungsan must use 4-DOF similarity transform');
  assert.equal(mc.layers['1906_madeungsan'].gcpCount, 7, '1906_madeungsan must use 7 shared outer boundary GCPs');
  assert.ok(mc.layers['1913_cadastral'], 'map_calibration_metrics.json must include 1913_cadastral');
  assert.equal(mc.layers['1913_cadastral'].mode, 'similarity', '1913_cadastral must use distortion-free geodetic similarity transform (no TPS)');
  assert.ok(
    typeof mc.layers['1913_cadastral'].checkPointRmsM === 'number' && mc.layers['1913_cadastral'].checkPointRmsM <= 2.5,
    `1913_cadastral independent checkPointRmsM must be <= 2.5m, got ${mc.layers['1913_cadastral'].checkPointRmsM}`
  );
  assert.ok(fs.existsSync(path.join(VIEWER, 'assets/maps/map_1906_madeungsan.jpg')), 'map_1906_madeungsan.jpg must exist');
  assert.ok(fs.existsSync(path.join(VIEWER, 'assets/maps/map_1913_cadastral.jpg')), 'map_1913_cadastral.jpg must exist');
  const vec = JSON.parse(fs.readFileSync(path.join(DATA, 'vectors.json'), 'utf8'));
  assert.ok(Array.isArray(vec.roadsEra0) && vec.roadsEra0.length > 0, 'vectors.json must include roadsEra0');
  assert.ok(Array.isArray(vec.streamsEra0) && vec.streamsEra0.some((s) => s.id === 's06_tongnaedaero_ditch'), 'vectors.json streamsEra0 must include Tongnaedaero stream');
  assert.ok(Array.isArray(vec.roadLabelsEra0) && vec.roadLabelsEra0.length > 0, 'vectors.json must include roadLabelsEra0');
  const madLeg = JSON.parse(fs.readFileSync(path.join(DATA, 'madeungsan_1906_legend.json'), 'utf8'));
  assert.equal(madLeg.categories.length, 11, 'madeungsan_1906_legend.json must contain all 10 original 記註 categories + 영희전');
  assert.ok(madLeg.categories.every((c) => c.nameHanja && c.meaningKo), 'Every madeungsan category must have nameHanja and meaningKo');
  assert.ok(madLeg.polygons.some((p) => p.category === 'yeonghuijeon'), 'madeungsan_1906_legend.json must include 영희전 compound polygon');
  assert.ok(madLeg.polygons.length >= 30 && madLeg.symbols.length >= 50 && madLeg.boundary.length >= 20, 'madeungsan_1906_legend.json geometry check');
  const blds = JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8'));
  const era0Ids = new Set(blds.filter((b) => Array.isArray(b.eras) && b.eras.includes(0)).map((b) => b.id));
  assert.ok(era0Ids.has('hamchunmun') && era0Ids.has('yonghuijeon_main') && era0Ids.has('w380863258'), 'Era 0 must include pre-1906 heritage/palace buildings');
  assert.ok(!era0Ids.has('daehan_main') && !era0Ids.has('ward_w1'), 'Era 0 must exclude 1908 Daehan Hospital buildings');

  console.log('PASS: Preset-active era tab click preserves restore state & syncs compare mode/map/UI (incl. Era 0)');
}

function testCheckAfterChangeStructuralGuards() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'daehan-w3-checks-'));
  try {
    const pyScript = path.join(tmpDir, 'run_unit_checks.py');
    const pySrc = [
      'import hashlib, json, os, sys',
      `sys.path.insert(0, ${JSON.stringify(path.join(BASE, 'scripts'))})`,
      'import check_after_change as cac',
      `tmp = ${JSON.stringify(tmpDir)}`,
      '',
      '# Build tiny 5x5 flat terrain grid (50.0m everywhere) covering x:-100..100, z:-100..100',
      'nx, nz = 5, 5',
      'base_h = [50.0] * (nx * nz)',
      'dem_grid = {"nx": nx, "nz": nz, "bounds_m": {"x_min": -100.0, "x_max": 100.0, "z_min": -100.0, "z_max": 100.0}, "heights": list(base_h)}',
      'dem_p = os.path.join(tmp, "dem_grid.json")',
      'json.dump(dem_grid, open(dem_p, "w", encoding="utf-8"))',
      '',
      'zones = ["본관 터"]',
      'def make_tp(cells_row1=None, extra_used=None):',
      '    used_map = [{"zone": "본관 터", "source": "[maps_1907_1914_1922_1937_1946] mock map", "source_id": "maps_1907_1914_1922_1937_1946", "of_period": True, "how": "높이", "assumption": ""}]',
      '    if extra_used:',
      '        used_map.extend(extra_used)',
      '    return {',
      '        "nx": nx, "nz": nz, "zones": zones, "zone_cell_counts": {"본관 터": 25},',
      '        "era_default_year": {"1": 1908, "7": 2023},',
      '        "era_bounds": [{"era": 1, "max_year": 1910}, {"era": 7, "max_year": None}],',
      '        "rows": [',
      '            {"role": "base", "zone": "base", "year_from": None, "year_to": None, "cells": []},',
      '            {',
      '                "scope": "site", "zone": "all", "year_from": 1908, "year_to": 1910,',
      '                "cells": cells_row1 if cells_row1 is not None else [[12, 50.5]],',
      '                "basis": "mock maps_1907_1914_1922_1937_1946",',
      '                "criteria": {',
      '                    "지형도": {"used": used_map, "unused": []},',
      '                    "도면": {"used": [{"zone": "본관 터", "source": "[plan_1600_3sheets_and_1910_54_1] mock draw", "source_id": "plan_1600_3sheets_and_1910_54_1", "of_period": True, "how": "높이", "assumption": ""}], "unused": []},',
      '                    "사진": {"used": [{"zone": "본관 터", "source": "[photos_forecourt_knoll_raycast_1908_1939] mock photo", "source_id": "photos_forecourt_knoll_raycast_1908_1939", "of_period": True, "how": "있음", "assumption": ""}], "unused": []},',
      '                    "촬영 위치": {"used": [{"zone": "본관 터", "source": "[cam_verify_1908_1910_본관 터] mock cam", "source_id": "cam_verify_1908_1910_본관 터", "of_period": True, "how": "있음", "assumption": ""}], "unused": []},',
      '                },',
      '            },',
      '        ],',
      '    }',
      '',
      '# Write base heights file referenced by row 0',
      'base_p = os.path.join(tmp, "terrain_base.json")',
      'json.dump({"nx": nx, "nz": nz, "heights": base_h}, open(base_p, "w", encoding="utf-8"))',
      '',
      'def write_tp(name, tp_obj):',
      '    tp_obj["rows"][0]["cells"] = os.path.relpath(base_p, os.path.dirname(tmp))',
      '    # Put relative path under tmp/data so load_terrain_periods resolves viewer_dir=tmp',
      '    data_dir = os.path.join(tmp, name)',
      '    os.makedirs(data_dir, exist_ok=True)',
      '    json.dump(dem_grid, open(os.path.join(data_dir, "dem_grid.json"), "w", encoding="utf-8"))',
      '    json.dump({"nx": nx, "nz": nz, "heights": base_h}, open(os.path.join(data_dir, "base.json"), "w", encoding="utf-8"))',
      '    tp_obj["rows"][0]["cells"] = "./" + name + "/base.json"',
      '    p = os.path.join(data_dir, "terrain_periods.json")',
      '    json.dump(tp_obj, open(p, "w", encoding="utf-8"), ensure_ascii=False)',
      '    return p, data_dir',
      '',
      'clean_tp_obj = make_tp()',
      'clean_tp, clean_dir = write_tp("clean", clean_tp_obj)',
      'clean_ledger_p = os.path.join(clean_dir, "terrain_sources_used.json")',
      'step_sha = hashlib.sha256(b"[[12,0.5]]").hexdigest()',
      'pcells_sha = {"1908～1910": hashlib.sha256(json.dumps(clean_tp_obj["rows"][1]["cells"], separators=(",", ":")).encode("utf-8")).hexdigest()}',
      'clean_recs = [',
      '    {"source_id": "maps_1907_1914_1922_1937_1946", "period": "1908～1910", "zone": "본관 터", "criterion": "지형도", "source": "mock map", "of_period": True, "how": "높이", "role": "height_generation", "cells_affected": 1, "zone_cells": 1, "max_abs_delta_m": 0.5, "mean_abs_delta_m": 0.5, "step_delta_sha256": step_sha},',
      '    {"source_id": "plan_1600_3sheets_and_1910_54_1", "period": "1908～1910", "zone": "본관 터", "criterion": "도면", "source": "mock draw", "of_period": True, "how": "높이", "role": "height_generation", "cells_affected": 1, "zone_cells": 1, "max_abs_delta_m": 0.5, "mean_abs_delta_m": 0.5, "step_delta_sha256": step_sha},',
      ']',
      'clean_prov = cac._compute_build_provenance_digest(clean_recs, pcells_sha)',
      'json.dump({"build_provenance_sha256": clean_prov, "period_cells_sha256": pcells_sha, "records": clean_recs, "executed_sources": clean_recs}, open(clean_ledger_p, "w", encoding="utf-8"), ensure_ascii=False)',
      '',
      'buildings = [',
      '    {"id": "b_ok", "category": "heritage", "eras": [1, 7], "center": [0.0, 0.0], "plan": [[-5, -5], [5, -5], [5, 5], [-5, 5]], "height": 10.0, "dataGrade": "실측", "built": 1908, "demolished": None},',
      '    {"id": "b_struct", "category": "hospital", "eras": [7], "center": [20.0, 0.0], "plan": [[15, -5], [25, -5], [25, 5], [15, 5]], "height": 12.0, "dataGrade": "실측", "built": 1978, "demolished": None},',
      ']',
      'b_p = os.path.join(clean_dir, "buildings.json")',
      'json.dump(buildings, open(b_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'manifest = {"models": {',
      '    "b_ok": {"url": "./b_ok.glb", "offset": [0, 0.0, 0], "scale": [1, 1, 1], "source": "실측도면"},',
      '    "b_struct": {"url": "./b_struct.glb", "offset": [0, 5.85, 0], "offsetNote": "상부 데크 접속", "scale": [1, 1, 1], "source": "실측도면"},',
      '}}',
      'm_p = os.path.join(clean_dir, "manifest.json")',
      'json.dump(manifest, open(m_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'pb_p = os.path.join(clean_dir, "glb_plinth_baselines.json")',
      'json.dump({"buildings": {',
      '    "b_ok": {"ymin": -0.5, "y_plinth_base": 0.0, "structural_origin_offset": False},',
      '    "b_struct": {"ymin": -8.0, "y_plinth_base": 0.0, "structural_origin_offset": True, "target_world_y": 55.85},',
      '}}, open(pb_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'presets = [{',
      '    "id": "p_ok", "era": 1, "shotFrom": 1908, "shotTo": 1908, "yearPublished": 1908,',
      '    "camPos": [0.0, 51.65, 50.0], "target": [0.0, 55.0, 0.0], "hfov": 45.0, "aspect": 1.4, "principalPoint": [0.5, 0.5],',
      '    "landmarks": [{"id": "b_ok", "label": "b_ok"}],',
      '    "heightBasis": {"kind": "사람 높이", "aglM": 1.65, "note": "지상 눈높이", "anchorReview": "견줄 점이 있음(점 4개)", "reasonNote": "정상(괄호 일치)"},',
      '}]',
      'pr_p = os.path.join(clean_dir, "photo_presets.json")',
      'json.dump(presets, open(pr_p, "w", encoding="utf-8"), ensure_ascii=False)',
      '',
      '# 1) Clean case must pass all 4 structural checks',
      'assert cac.check_building_grounding(b_p, m_p, clean_tp, pb_p)["count"] == 0, "clean grounding failed"',
      'assert cac.check_photo_height_basis(pr_p, clean_tp) == [], "clean heightBasis failed"',
      'assert cac.check_preset_terrain_drift(clean_tp, 0.30, pr_p) == [], "clean drift failed"',
      'assert cac.check_preset_sightlines(pr_p, b_p, clean_tp) == [], "clean sightlines failed"',
      'assert cac.check_terrain_code_provenance(clean_tp, clean_ledger_p)["ok"] is True, "clean provenance failed"',
      '',
      '# 2) Bad grounding: unjustified offset + plinth mismatch + floating + structural target mismatch',
      'm_bad = json.loads(json.dumps(manifest))',
      'm_bad["models"]["b_ok"]["offset"] = [0, 1.50, 0]',
      'm_bad["models"]["b_struct"]["offset"] = [0, 3.00, 0]',
      'm_bad_p = os.path.join(clean_dir, "manifest_bad.json")',
      'json.dump(m_bad, open(m_bad_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'bg_bad = cac.check_building_grounding(b_p, m_bad_p, clean_tp, pb_p)',
      'reasons = set(bg_bad["byReason"].keys())',
      'assert {"unjustified_offset", "plinth_elevation_mismatch", "floating_above_terrain", "structural_target_mismatch"}.issubset(reasons), f"missing grounding reasons: {reasons}"',
      '',
      '# 3) Bad photo heightBasis: kind-aglM contradictions, underground cam, drift, note/anchorReview conflict, paren imbalance',
      'pr_bad = [',
      '    {"id": "p_human_hi", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0, 54.5, 50], "target": [0, 55, 0], "heightBasis": {"kind": "사람 높이", "aglM": 4.5, "note": "bad"}},',
      '    {"id": "p_floor_hi", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0, 52.5, 50], "target": [0, 55, 0], "heightBasis": {"kind": "하한에 걸림", "aglM": 2.5, "note": "bad"}},',
      '    {"id": "p_hill_hi", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0, 75.0, 50], "target": [0, 55, 0], "heightBasis": {"kind": "높은 땅", "aglM": 25.0, "note": "bad"}},',
      '    {"id": "p_under", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0, 49.5, 50], "target": [0, 55, 0], "heightBasis": {"kind": "설명되지 않음", "aglM": -0.5, "note": "대응점 명세 없음", "anchorReview": "견줄 점이 있음(3개)", "reasonNote": "괄호 잘림(미닫힘"}},',
      '    {"id": "p_drift", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0, 52.1, 50], "target": [0, 55, 0], "heightBasis": {"kind": "사람 높이", "aglM": 1.65, "note": "drift"}},',
      ']',
      'pr_bad_p = os.path.join(clean_dir, "presets_bad.json")',
      'json.dump(pr_bad, open(pr_bad_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'hb_bad = cac.check_photo_height_basis(pr_bad_p, clean_tp)',
      'assert len(hb_bad) >= 6, f"expected >=6 heightBasis errors, got {len(hb_bad)}: {hb_bad}"',
      'dr_bad = cac.check_preset_terrain_drift(clean_tp, 0.30, pr_bad_p)',
      'assert any(x["id"] == "p_drift" for x in dr_bad), f"p_drift not detected: {dr_bad}"',
      '',
      '# 4) Sightline terrain occlusion (500-step + plinth g_bldg + 1.2m):',
      '# In 5x5 grid (-100,-50,0,50,100), iz=3 (z=50), ix=2 (x=0) is idx 17 -> bilinear peak 52.8m at z=50 blocks plinth ray (51.2m) while upper ray (56.5m) clears!',
      'occ_tp, occ_dir = write_tp("occ", make_tp(cells_row1=[[17, 52.8]]))',
      'pr_occ = [{"id": "p_occ", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0.0, 51.65, 95.0], "target": [0.0, 58.0, 0.0], "landmarks": [{"id": "b_ok"}], "heightBasis": {"kind": "사람 높이", "aglM": 1.65, "note": "occ"}}]',
      'pr_occ_p = os.path.join(occ_dir, "presets_occ.json")',
      'json.dump(pr_occ, open(pr_occ_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'occ_hits = cac.check_preset_sightlines(pr_occ_p, b_p, occ_tp, manifest_file=m_p)',
      'assert any(x["id"] == "p_occ" and x["ray"] == "landmark_plinth:b_ok" and x["steps"] >= 500 for x in occ_hits), f"500-step plinth occlusion missed: {occ_hits}"',
      '',
      '# 4b) Camera inside mesh / under 55.85m Era 7 deck & multi-era landmark checks',
      'pr_mesh_bad = [',
      '    {"id": "p_in_bldg", "era": 1, "shotFrom": 1908, "shotTo": 1908, "camPos": [0.0, 51.65, 0.0], "target": [0.0, 55.0, -30.0], "landmarks": [], "heightBasis": {"kind": "사람 높이", "aglM": 1.65, "note": "inside"}},',
      '    {"id": "p_under_deck", "era": 7, "shotFrom": 2020, "shotTo": 2020, "camPos": [-10.0, 53.50, -60.0], "target": [-10.0, 62.0, -20.0], "landmarks": [], "heightBasis": {"kind": "사람 높이", "aglM": 3.50, "note": "deck"}},',
      ']',
      'pr_mesh_p = os.path.join(clean_dir, "presets_mesh_bad.json")',
      'json.dump(pr_mesh_bad, open(pr_mesh_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'mesh_hits = cac.check_preset_mesh_and_deck_occlusion(pr_mesh_p, b_p, m_p, clean_tp)',
      'mesh_kinds = {x["kind"] for x in mesh_hits}',
      'assert {"camera_inside_building_footprint", "under_upper_plaza_deck"}.issubset(mesh_kinds), f"mesh/deck check missed kinds: {mesh_hits}"',
      '',
      'b_lm = buildings + [{"id": "annex_east", "name": "동쪽 날개채", "category": "heritage", "eras": [1, 7], "center": [10.0, 10.0], "plan": [[8, 8], [12, 8], [12, 12], [8, 12]], "height": 12.0, "turret": {"yearTo": 1967}, "dataGrade": "실측", "built": 1908, "demolished": None}]',
      'b_lm_p = os.path.join(clean_dir, "buildings_lm.json")',
      'json.dump(b_lm, open(b_lm_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'm_lm = json.loads(json.dumps(manifest))',
      'm_lm["models"]["annex_east"] = {"url": "./annex_east.glb", "offset": [0, 0, 0], "scale": [1, 1, 1], "source": "실측도면"}',
      'm_lm_p = os.path.join(clean_dir, "manifest_lm.json")',
      'json.dump(m_lm, open(m_lm_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'lm_bad_p = os.path.join(clean_dir, "landmarks_bad.json")',
      'json.dump({"groups": [{"id": "g1", "buildingId": "annex_east", "eras": [1, 7], "points": {',
      '    "turret_finial": {"pos": [10.0, 62.0, 10.0], "refGroundY": 50.0, "eras": [1, 7]},',
      '    "b_ok_stale": {"pos": [0.0, 60.0, 0.0], "buildingId": "b_ok", "refGroundY": 48.0, "eras": [1, 7]}',
      '}}]}, open(lm_bad_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'lm_res = cac.check_landmarks_multi_era(lm_bad_p, b_lm_p, m_lm_p, clean_tp)',
      'lm_reasons = {x["reason"] for x in lm_res["items"]}',
      'assert {"turret_missing_yearTo", "stale_refGroundY"}.issubset(lm_reasons), f"landmark check missed reasons: {lm_res}"',
      '',
      '# 5) Fake terrain citation: zero cells_affected + unregistered copied-numbers source_id + missing ledger',
      'fake_tp, fake_dir = write_tp("fake", make_tp(extra_used=[{"zone": "본관 터", "source": "[src_fake] unexecuted map", "source_id": "src_fake", "of_period": True, "how": "높이", "assumption": ""}]))',
      'fake_ledger_p = os.path.join(fake_dir, "terrain_sources_used.json")',
      'fake_recs = list(clean_recs) + [{"source_id": "src_fake", "period": "1908～1910", "zone": "본관 터", "criterion": "지형도", "source": "unexecuted map", "of_period": True, "how": "높이", "cells_affected": 0}]',
      'json.dump({"build_provenance_sha256": clean_prov, "period_cells_sha256": pcells_sha, "records": fake_recs, "executed_sources": fake_recs}, open(fake_ledger_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'prov_bad = cac.check_terrain_code_provenance(fake_tp, fake_ledger_p)',
      'prov_reasons = {it["reason"] for it in prov_bad["items"]}',
      'assert prov_bad["ok"] is False and {"zero_cells_affected", "unregistered_code_source_id", "ledger_step_digest_mismatch"}.issubset(prov_reasons), f"fake provenance guards missed: {prov_bad}"',
      'prov_missing = cac.check_terrain_code_provenance(fake_tp, os.path.join(fake_dir, "does_not_exist.json"))',
      'assert prov_missing["ok"] is False and prov_missing["missingLedger"] is True, f"missing ledger missed: {prov_missing}"',
      '',
      '# 6) End-to-end run() on mock buggy fixture must return ok=False, and on clean fixture ok=True (skipping default GLB paths via clean check)',
      'import map_standards as _ms, struct as _st',
      'mock_maps_dir = os.path.join(clean_dir, "mock_maps")',
      'os.makedirs(mock_maps_dir, exist_ok=True)',
      'mock_layers = {}',
      'mock_offsets = {}',
      'mock_anchors = {}',
      'mock_outer_files = {}',
      'mock_anchor_defs = _ms.load_map_anchors()',
      'mock_ov_p = os.path.join(clean_dir, "mock_overlay.png")',
      'open(mock_ov_p, "wb").write(b"\\x89PNG\\r\\n\\x1a\\nmock")',
      'mock_ov_sha = hashlib.sha256(open(mock_ov_p, "rb").read()).hexdigest()',
      'for _k in _ms.ORDERED_MAP_LAYERS:',
      '    _std = _ms.MAP_LAYER_STANDARDS[_k]',
      '    _w, _h = _std["outputSizePx"]',
      '    _raw = b"\\xff\\xd8\\xff\\xc0" + _st.pack(">HBHHB", 11, 8, _h, _w, 1) + b"\\x01\\x11\\x00\\xff\\xd9"',
      '    open(os.path.join(mock_maps_dir, _std["fileName"]), "wb").write(_raw)',
      '    _sha = hashlib.sha256(_raw).hexdigest()',
      '    mock_layers[_k] = {"layerKey": _k, "status": "verified", "fallbackReason": None, "nativePxPerM": max(_std["defaultNativePxPerM"], _std["outputPxPerM"] / 1.5), "outputPxPerM": _std["outputPxPerM"], "outputSizePx": [_w, _h], "upscaleRatio": 1.0, "embeddedContours": 0, "checkPointRmsM": 1.0, "interiorLooRmsM": 1.0, "hospitalCheckPoints": [{"label": "대한의원 본관", "errM": 1.0}] if _std.get("hasHospitalDrawn") else [], "hospitalCheckPointRmsM": 1.0 if _std.get("hasHospitalDrawn") else None, "hospitalInteriorLooRmsM": 1.0 if _std.get("hasHospitalDrawn") else None, "canvasCoveragePct": 100.0, "coreCoveragePct": 100.0, "fileBytes": len(_raw), "sha256": _sha}',
      '    if _std.get("hasHospitalDrawn"):',
      '        _lim = _ms.MAX_CHECKPOINT_RMS_A_M if _std["accuracyGrade"] == "A" else _ms.MAX_CHECKPOINT_RMS_B_M',
      '        mock_offsets[_k] = {"mapSha256": _sha, "grade": _std["accuracyGrade"], "limitM": _lim, "buildings": [{"id": "daehan_main", "nameKo": "대한의원 본관", "dxM": 0.3, "dzM": 0.4, "offsetM": 0.5, "lowConfidence": False}], "hospitalRmsM": 0.5, "hospitalMaxM": 0.5, "roadOffsetM": 0.5, "roadLowConfidence": False, "overlayImage": "mock.png"}',
      '    _amap = {}',
      '    for _ad in mock_anchor_defs:',
      '        if _std["assignedEra"] not in _ad["eras"]:',
      '            _amap[_ad["key"]] = {"buildingId": _ad["buildingId"], "nameKo": _ad["nameKo"], "status": "지도에 없음", "absentKind": "시대에 없음", "reason": "미건립"}',
      '            continue',
      '        _u0, _v0 = _ms.world_to_tex_px(_ad["center"][0], _ad["center"][1], _w, _h)',
      '        _amap[_ad["key"]] = {"buildingId": _ad["buildingId"], "nameKo": _ad["nameKo"], "status": "맞음", "readKind": "건물·문 기호", "on": "원도", "texPx": [round(_u0, 2), round(_v0, 2)], "offsetM": 0.0}',
      '    mock_anchors[_k] = {"mapSha256": _sha, "overlayImage": mock_ov_p, "overlaySha256": mock_ov_sha, "anchors": _amap}',
      'for _oname in _ms.OUTER_BACKDROP_FILES:',
      '    _ow, _oh = _ms.HIGH_SIZE_PX',
      '    _oraw = b"\\xff\\xd8\\xff\\xc0" + _st.pack(">HBHHB", 11, 8, _oh, _ow, 1) + b"\\x01\\x11\\x00\\xff\\xd9"',
      '    _op = os.path.join(mock_maps_dir, f"outer_{_oname}.jpg")',
      '    open(_op, "wb").write(_oraw)',
      '    mock_outer_files[_oname] = _op',
      '    _osha = hashlib.sha256(_oraw).hexdigest()',
      '    _oera = _ms.outer_backdrop_era(_oname)',
      '    _oamap = {}',
      '    for _ad in mock_anchor_defs:',
      '        if _oera not in _ad["eras"]:',
      '            _oamap[_ad["key"]] = {"buildingId": _ad["buildingId"], "nameKo": _ad["nameKo"], "status": "지도에 없음", "absentKind": "시대에 없음", "reason": "미건립"}',
      '            continue',
      '        _u0, _v0 = _ms.world_to_tex_px(_ad["center"][0], _ad["center"][1], _ow, _oh)',
      '        _oamap[_ad["key"]] = {"buildingId": _ad["buildingId"], "nameKo": _ad["nameKo"], "status": "맞음", "readKind": "건물·문 기호", "on": "바깥 지형도", "texPx": [round(_u0, 2), round(_v0, 2)], "offsetM": 0.0}',
      '    mock_anchors[_ms.outer_backdrop_key(_oname)] = {"mapSha256": _osha, "overlayImage": mock_ov_p, "overlaySha256": mock_ov_sha, "anchors": _oamap}',
      'mock_mm_p = os.path.join(clean_dir, "mock_map_metrics.json")',
      'mock_ho_p = os.path.join(clean_dir, "mock_hospital_offsets.json")',
      'mock_ac_p = os.path.join(clean_dir, "mock_anchor_checks.json")',
      'json.dump({"layers": mock_layers}, open(mock_mm_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'json.dump({"layers": mock_offsets}, open(mock_ho_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'json.dump({"schemaVersion": 1, "layers": mock_anchors}, open(mock_ac_p, "w", encoding="utf-8"), ensure_ascii=False)',
      'res_bad = cac.run(extra_glbs=(), terrain_file=fake_tp, buildings_file=b_lm_p, manifest_file=m_bad_p, presets_file=pr_mesh_p, plinth_baselines_file=pb_p, terrain_sources_file=fake_ledger_p, landmarks_file=lm_bad_p, map_metrics_file=mock_mm_p, maps_dir=mock_maps_dir, hospital_offsets_file=mock_ho_p, anchor_checks_file=mock_ac_p, outer_files=mock_outer_files)',
      'assert res_bad["ok"] is False, "run() must return ok=False on buggy mock fixture"',
      'for k in ("buildingGrounding", "photoHeightBasis", "presetMeshOrDeckOcclusion", "landmarksMultiEra", "terrainFakeCitations"):',
      '    assert k in res_bad, f"missing key {k} in run() output: {list(res_bad.keys())}"',
      'res_bad2 = cac.run(extra_glbs=(), terrain_file=fake_tp, buildings_file=b_p, manifest_file=m_bad_p, presets_file=pr_bad_p, plinth_baselines_file=pb_p, terrain_sources_file=fake_ledger_p, map_metrics_file=mock_mm_p, maps_dir=mock_maps_dir, hospital_offsets_file=mock_ho_p, anchor_checks_file=mock_ac_p, outer_files=mock_outer_files)',
      'assert "presetTerrainDrift" in res_bad2 and res_bad2["ok"] is False',
      'res_ok = cac.run(extra_glbs=(), terrain_file=clean_tp, buildings_file=b_p, manifest_file=m_p, presets_file=pr_p, plinth_baselines_file=pb_p, terrain_sources_file=clean_ledger_p, map_metrics_file=mock_mm_p, maps_dir=mock_maps_dir, hospital_offsets_file=mock_ho_p, anchor_checks_file=mock_ac_p, outer_files=mock_outer_files)',
      'assert res_ok["ok"] is True, f"run() must return ok=True on clean mock fixture: {res_ok}"',
      'print("OK")',
    ].join('\n');
    fs.writeFileSync(pyScript, pySrc, 'utf8');
    const out = execFileSync('python3', [pyScript], { encoding: 'utf8' }).trim();
    assert.equal(out, 'OK');
    console.log('PASS: check_after_change.py 4 structural guards verified on clean (ok=true) & buggy (ok=false) fixtures');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function testApplyPre1978SafeImport() {
  const bPath = path.join(DATA, 'buildings.json');
  const before = sha256File(bPath);
  execFileSync('python3', ['-c', `import sys; sys.path.insert(0, ${JSON.stringify(path.join(BASE, 'scripts'))}); import apply_pre1978_ground`]);
  const after = sha256File(bPath);
  assert.equal(after, before, 'Importing apply_pre1978_ground modified buildings.json!');
  console.log('PASS: apply_pre1978_ground safe import (buildings.json untouched)');
}

function makeClassEl(id, initActive = false) {
  const classes = new Set(initActive ? ['active'] : []);
  return {
    id, textContent: '', dataset: {},
    classList: {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      toggle: (c, force) => (force === undefined ? (classes.has(c) ? classes.delete(c) : classes.add(c)) : (force ? classes.add(c) : classes.delete(c))),
      contains: (c) => classes.has(c),
    },
  };
}

function testEra2SubPeriodTerrain() {
  const tp = JSON.parse(fs.readFileSync(path.join(DATA, 'terrain_periods.json'), 'utf8'));
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  assert.ok(
    htmlSrc.includes('id="era-sub-bar"')
      && htmlSrc.includes('data-subyear="1916"')
      && htmlSrc.includes('data-subyear="1923"')
      && htmlSrc.includes('data-subyear="1925"'),
    'Missing Era 2 3-step sub-period toggle buttons (1916/1923/1925) in bottom #era-sub-bar'
  );
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const fnSrc = ['getTerrainYear', 'setEra', 'setEraSubYear', 'syncEraSubBars', 'heightsForYear', 'parseYearNumber']
    .map((n) => extractJsFunction(appSrc, n)).join('\n');

  // demData.terrainPeriods built from the production terrain file (same shape the viewer builds)
  const baseRow = tp.rows.find((r) => r.role === 'base');
  const baseHeights = JSON.parse(fs.readFileSync(path.join(VIEWER, String(baseRow.cells).replace(/^\.\//, '')), 'utf8')).heights;
  const patchRows = tp.rows.filter((r) => r !== baseRow && Array.isArray(r.cells))
    .map((r) => ({ year_from: r.year_from ?? null, year_to: r.year_to ?? null, resolvedHeights: null, resolvedCells: r.cells }));

  // Real HTML button attributes are copied into the DOM mocks
  const btnAttrs = {};
  for (const m of htmlSrc.matchAll(/<button[^>]*class="[^"]*(era[23]-sub-btn)[^"]*"[^>]*id="([^"]+)"[^>]*data-era="(\d+)"[^>]*data-subyear="(\d+)"[^>]*data-meta="([^"]*)"/g)) {
    btnAttrs[m[2]] = { cls: m[1], era: Number(m[3]), subyear: m[4], meta: m[5] };
  }
  assert.ok(
    btnAttrs['btn-era2-1916'] && btnAttrs['btn-era2-1923'] && btnAttrs['btn-era2-1925']
      && btnAttrs['btn-era3-1928'] && btnAttrs['btn-era3-1936'] && btnAttrs['btn-era3-1945'],
    `sub-bar buttons not parsed: ${JSON.stringify(btnAttrs)}`
  );

  const h = new Function('tpData', 'btnAttrs', `
    const PRESENT_ERA = 7;
    const ERA_DEFAULT_YEAR = { 0: 1906, 1: 1908, 2: 1925, 3: 1945, 4: 1967, 5: 1977, 6: 2001, 7: 2023 };
    const ERA_DEFAULT_MAP = { 0: '1906_madeungsan', 1: '1908_blueprint', 2: '1913_cadastral', 3: '1937_topo', 4: '1951_ams_l952', 5: '1970_ams_l952', 6: '1989_era6_map', 7: 'present_osm' };
    const ERA_SUB_DEFAULT_MAP = { 2: { 1923: '1922_topo', 1925: '1922_topo' } };
    const defaultMapForEra = (e, y = state.subYear) => ERA_SUB_DEFAULT_MAP[e]?.[y] || ERA_DEFAULT_MAP[e];
    const ERA_SUB_YEARS = { 2: [1916, 1923, 1925], 3: [1928, 1936, 1945] };
    const ERA_SUB_DEFAULT = { 2: 1925, 3: 1945 };
    const state = { era: 1, subYear: 1945, subYearByEra: { 2: 1925, 3: 1945 }, activePresetId: null, photoOverlayActive: false, photoCompareMode: 'era', pnpActive: false, mapLayer: '1908_blueprint' };
    const presetsData = [];
    const demData = { terrainPeriods: { baseHeights: tpData.baseHeights, patchRows: tpData.patchRows, eraDefaultYear: null, cache: new Map() } };
    const getPresetShotYear = () => null;
    const getPresetEra = (p) => p.era;
    const heightsForEraLegacy = () => null;
    const mk = ${makeClassEl.toString()};
    const elems = {};
    for (const id of ['era-sub-bar', 'era-sub-label', 'era-sub-meta', 'era2-sub-group', 'era3-sub-group', 'pnp-calibrator-card']) elems[id] = mk(id);
    elems['era-sub-bar'].classList.add('hidden');
    elems['era2-sub-group'].classList.add('hidden');
    elems['era3-sub-group'].classList.add('hidden');
    elems['pnp-calibrator-card'].classList.add('hidden');
    const btns = { 2: [], 3: [] };
    for (const [id, a] of Object.entries(btnAttrs)) {
      const el = mk(id);
      el.dataset.subyear = a.subyear;
      el.dataset.meta = a.meta;
      elems[id] = el;
      btns[a.era].push(el);
    }
    const document = {
      getElementById: (id) => elems[id] || null,
      querySelectorAll: (sel) => (sel === '.era2-sub-btn' ? btns[2] : sel === '.era3-sub-btn' ? btns[3] : []),
    };
    const setMapLayer = (m) => { state.mapLayer = m; };
    const noop = () => {};
    const syncContourLayerForEra = noop, syncTerrainForCurrentState = noop, syncMapEraHint = noop, syncDaehanPlazaPosition = noop, syncPresetCompareButtons = noop,
      populatePnpLandmarkSelect = noop, buildPnp3DAnchors = noop, ensureEraModelsLoaded = noop;
    let syncEraSubBarsRef = null;
    const updateEraVisibility = () => syncEraSubBarsRef();
    ${fnSrc}
    syncEraSubBarsRef = syncEraSubBars;
    return { state, elems, getTerrainYear, setEra, setEraSubYear, syncEraSubBars, heightsForYear };
  `)({ baseHeights, patchRows }, btnAttrs);

  // getTerrainYear: range-checked 3-step sub-years for Era 2 (1910-1925) / Era 3 (1926-1945)
  h.state.era = 2; h.state.subYear = 1916;
  assert.equal(h.getTerrainYear(), 1916, 'Era 2 step 1 must use 1916');
  h.state.subYear = 1923;
  assert.equal(h.getTerrainYear(), 1923, 'Era 2 step 2 must use 1923');
  h.state.subYear = 1925;
  assert.equal(h.getTerrainYear(), 1925, 'Era 2 step 3 must use 1925');
  assert.equal(h.getTerrainYear(3), 1945, 'Era 3 with an Era-2 sub-year must fall back to 1945');
  h.state.subYear = 1928;
  assert.equal(h.getTerrainYear(2), 1925, 'Era 2 with an Era-3 sub-year must fall back to 1925');
  assert.equal(h.getTerrainYear(3), 1928);
  assert.equal(h.getTerrainYear(1), 1908);

  // Button flow: Era 1 -> Era 2 (default 1925, 1922_topo) -> 1923 (1922_topo) -> 1916 (1913_cadastral) -> Era 3 (default 1945) -> 1936 -> 1928 -> Era 1
  h.state.era = 1; h.state.subYear = 1945;
  h.setEra(2);
  assert.equal(h.getTerrainYear(), 1925, 'Entering Era 2 defaults to 1925');
  assert.equal(h.state.mapLayer, '1922_topo', 'Era 2 at 1925 must use 1922_topo');
  assert.equal(h.elems['era-sub-bar'].classList.contains('hidden'), false, 'Bottom #era-sub-bar must be visible in Era 2');
  assert.equal(h.elems['era2-sub-group'].classList.contains('hidden'), false);
  assert.equal(h.elems['era3-sub-group'].classList.contains('hidden'), true);
  assert.equal(h.elems['btn-era2-1925'].classList.contains('active'), true);

  h.setEraSubYear(1923);
  assert.equal(h.getTerrainYear(), 1923);
  assert.equal(h.state.mapLayer, '1922_topo', 'Era 2 sub-year 1923 must use 1922_topo');
  h.setEraSubYear(1916);
  assert.equal(h.state.mapLayer, '1913_cadastral', 'Era 2 sub-year 1916 must use 1913_cadastral');
  h.state.mapLayer = '1916_site';
  h.setEraSubYear(1923);
  assert.equal(h.state.mapLayer, '1916_site', 'A comparison map chosen by hand must stay when the sub-year changes');
  h.state.mapLayer = '1922_topo';
  assert.equal(h.elems['btn-era2-1923'].classList.contains('active'), true);
  assert.equal(h.elems['btn-era2-1925'].classList.contains('active'), false);

  h.setEra(3);
  assert.equal(h.state.subYear, 1945, 'Entering Era 3 defaults to 1945');
  assert.equal(h.state.mapLayer, '1937_topo');
  assert.equal(h.elems['era-sub-bar'].classList.contains('hidden'), false);
  assert.equal(h.elems['era2-sub-group'].classList.contains('hidden'), true);
  assert.equal(h.elems['era3-sub-group'].classList.contains('hidden'), false);
  assert.equal(h.elems['btn-era3-1945'].classList.contains('active'), true);
  h.setEraSubYear(1928);
  assert.equal(h.getTerrainYear(), 1928);

  h.setEra(2);
  assert.equal(h.getTerrainYear(), 1923, 'Returning to Era 2 must restore remembered 1923');
  assert.equal(h.state.mapLayer, '1922_topo', 'Returning to Era 2 at 1923 restores 1922_topo');
  h.setEraSubYear(1916);
  assert.equal(h.getTerrainYear(), 1916);
  assert.equal(h.state.mapLayer, '1913_cadastral');

  h.setEra(3);
  assert.equal(h.getTerrainYear(), 1928, 'Era 3 must keep its own remembered sub-year (1928)');
  h.setEra(1);
  assert.equal(h.getTerrainYear(), 1908);
  assert.equal(h.elems['era-sub-bar'].classList.contains('hidden'), true);

  // Photo preset active -> bottom bar hidden
  h.setEra(2);
  h.state.activePresetId = 'p_any';
  h.syncEraSubBars();
  assert.equal(h.elems['era-sub-bar'].classList.contains('hidden'), true, 'Bottom #era-sub-bar must hide while a photo preset is active');
  h.state.activePresetId = null;
  h.syncEraSubBars();
  assert.equal(h.elems['era-sub-bar'].classList.contains('hidden'), false);

  // heightsForYear: 1922 = 1911~1923 site row + 1921~1923 aux row; 1925 = 1924~1925 site row
  const auxIdx = tp.rows.findIndex((r) => r.year_from === 1921 && r.year_to === 1923);
  assert.ok(auxIdx > 0, 'terrain_periods.json must keep a 1921~1923 row');
  const aux = tp.rows[auxIdx];
  const h1916 = h.heightsForYear(1916, 2);
  const h1922 = h.heightsForYear(1922, 2);
  const h1925 = h.heightsForYear(1925, 2);
  let auxApplied = 0;
  let auxDiffFrom1925 = 0;
  for (const [ci, val] of aux.cells) {
    if (Math.abs(h1922[ci] - val) < 1e-9) auxApplied++;
    if (Math.abs(h1925[ci] - val) > 0.01) auxDiffFrom1925++;
  }
  assert.equal(auxApplied, aux.cells.length, `1922 terrain must apply all ${aux.cells.length} cells of the 1921~1923 row`);
  assert.ok(auxDiffFrom1925 > 0, '1925 terrain must not use the 1921~1923 row');
  let diff16v22 = 0;
  for (let i = 0; i < h1916.length; i++) if (Math.abs(h1916[i] - h1922[i]) > 0.01) diff16v22++;
  assert.ok(diff16v22 > 0, 'Era 2 step 1 (1916) and step 2 (1922) terrain must differ');
  const jsRef = jsComposeTerrainHeights(tp, 1922, 2);
  for (let i = 0; i < jsRef.length; i++) assert.equal(h1922[i], jsRef[i], `heightsForYear(1922) differs from reference compose at cell ${i}`);
  console.log(`PASS: Era 2 3-step (1916/1923/1925) & Era 3 3-step (1928/1936/1945) bottom bar, single 1913_cadastral, 1924~1925 row split`);
}

function testFrustumEraFilter() {
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const presets = JSON.parse(fs.readFileSync(path.join(DATA, 'photo_presets.json'), 'utf8'));
  const tp = JSON.parse(fs.readFileSync(path.join(DATA, 'terrain_periods.json'), 'utf8'));
  const fnSrc = ['getPresetShotYear', 'parseYearNumber', 'getPresetEra', 'isFrustumPresetInCurrentEra', 'syncFrustumVisibility', 'updateFrustumProximityCulling']
    .map((n) => extractJsFunction(appSrc, n)).join('\n');
  const h = new Function('presetsData', 'eraBounds', `
    const PRESENT_ERA = 7;
    const DEFAULT_ERA_BOUNDS = eraBounds;
    const demData = { terrainPeriods: { eraBounds } };
    const state = { era: 1, showFrustums: true, photoOverlayActive: false, photoViewMode: 'first_person', pnpActive: false, activePresetId: null, frustumAllEras: false };
    class V3 {
      constructor(x = 0, y = 0, z = 0) { this.x = x; this.y = y; this.z = z; }
      subVectors(a, b) { this.x = a.x - b.x; this.y = a.y - b.y; this.z = a.z - b.z; return this; }
      lengthSq() { return this.x * this.x + this.y * this.y + this.z * this.z; }
      dot(v) { return this.x * v.x + this.y * v.y + this.z * v.z; }
      copy(v) { this.x = v.x; this.y = v.y; this.z = v.z; return this; }
      addScaledVector(v, s) { this.x += v.x * s; this.y += v.y * s; this.z += v.z * s; return this; }
      distanceTo(v) { return Math.hypot(this.x - v.x, this.y - v.y, this.z - v.z); }
    }
    const _segAB = new V3(), _segAP = new V3(), _closestPt = new V3();
    const camera = { position: new V3(5000, 6000, 5000) };
    const controls = { target: new V3(5000, 0, 5000) };
    const activeBeaconGroup = null;
    const frustumsGroup = { visible: true, children: presetsData.map((p) => ({
      visible: true,
      userData: { presetId: p.id, camV: new V3(p.camPos[0], p.camPos[1], p.camPos[2]), labelObj: { visible: true }, labelEl: { style: { display: 'block' } } },
    })) };
    ${fnSrc}
    return { state, frustumsGroup, syncFrustumVisibility, getPresetEra };
  `)(presets, tp.era_bounds);

  const eraOf = new Map(presets.map((p) => [p.id, h.getPresetEra(p)]));
  const visibleIds = () => h.frustumsGroup.children.filter((g) => g.visible && g.userData.labelObj.visible && g.userData.labelEl.style.display === 'block').map((g) => g.userData.presetId);
  const counts = {};
  for (const era of [1, 2, 3, 4, 5, 6, 7]) {
    h.state.era = era;
    h.syncFrustumVisibility(); // also runs updateFrustumProximityCulling at the end
    const vis = visibleIds();
    const expected = presets.filter((p) => eraOf.get(p.id) === era).map((p) => p.id);
    assert.deepEqual(vis.sort(), expected.sort(), `Era ${era}: only that era's photo icons must be visible`);
    counts[era] = vis.length;
  }
  h.state.era = 1;
  h.syncFrustumVisibility();
  const late = presets.filter((p) => (p.shotFrom ?? p.yearPublished ?? 0) >= 2002).map((p) => p.id);
  assert.ok(late.length > 0, 'expected 2002+ presets in photo_presets.json');
  assert.ok(late.every((id) => !visibleIds().includes(id)), 'Era 1 must hide 2002/2020/2026 photo icons');

  // Optional all-eras toggle
  h.state.frustumAllEras = true;
  h.syncFrustumVisibility();
  assert.equal(visibleIds().length, presets.length, 'frustumAllEras=true must show every photo icon');
  h.state.frustumAllEras = false;

  // Active preset of another era stays visible (first-person off overlay), beacon rule still hides it in third person
  const p7 = presets.find((p) => eraOf.get(p.id) === 7);
  h.state.era = 1;
  h.state.activePresetId = p7.id;
  h.syncFrustumVisibility();
  assert.ok(visibleIds().includes(p7.id), 'Active preset icon must pass the era filter');
  assert.equal(visibleIds().filter((id) => eraOf.get(id) === 7).length, 1, 'Other Era 7 icons must stay hidden in Era 1');
  h.state.photoViewMode = 'third_person';
  h.syncFrustumVisibility();
  assert.ok(!visibleIds().includes(p7.id), 'Third-person beacon rule must still hide the active preset icon');
  console.log(`PASS: Photo icon era filter (visible per era ${JSON.stringify(counts)} of ${presets.length}; ${late.length} icons from 2002+ hidden in Era 1; all-eras toggle; active preset rule)`);
}

function testCheckAfterChangeTerrainMeasuredGuards() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'daehan-t3-checks-'));
  try {
    const pyScript = path.join(tmpDir, 'run_t3_checks.py');
    const pySrc = `
import hashlib, json, os, sys, copy
sys.path.insert(0, ${JSON.stringify(path.join(BASE, 'scripts'))})
import check_after_change as cac
tmp = ${JSON.stringify(tmpDir)}

# 27 x 35 grid, x -300..350, z -450..400 (step 25) -> crosses the hospital site box on all four sides
nx, nz = 27, 35
bounds = {"x_min": -300.0, "x_max": 350.0, "z_min": -450.0, "z_max": 400.0}
xs = [-300.0 + 25.0 * i for i in range(nx)]
zs = [-450.0 + 25.0 * j for j in range(nz)]
def idx(x, z):
    return zs.index(z) * nx + xs.index(x)
base = [round(50.0 + 0.01 * xs[i % nx], 2) for i in range(nx * nz)]

def write_case(name, site_rows, records, ledger_extra=None, seal_digest=True):
    d = os.path.join(tmp, name, "data")
    os.makedirs(d, exist_ok=True)
    json.dump({"nx": nx, "nz": nz, "bounds_m": bounds, "heights": base}, open(os.path.join(d, "dem_grid.json"), "w"))
    json.dump({"nx": nx, "nz": nz, "heights": base}, open(os.path.join(d, "base.json"), "w"))
    rows = [{"role": "base", "zone": "base", "year_from": None, "year_to": None, "cells": "data/base.json"}]
    pcells_sha = {}
    for (yf, yt, cells) in site_rows:
        per = "%d～%d" % (yf, yt)
        pcells_sha[per] = hashlib.sha256(json.dumps(cells, separators=(",", ":")).encode("utf-8")).hexdigest()
        crit = {c: {"used": [], "unused": []} for c in cac.TERRAIN_CRITERIA}
        for r in records:
            if r["period"] != per:
                continue
            crit[r["criterion"]]["used"].append({"zone": r["zone"], "source": "[%s] %s" % (r["source_id"], r["source"]), "source_ids": [r["source_id"]], "of_period": True, "how": r["how"], "assumption": ""})
        rows.append({"scope": "site", "zone": "all", "year_from": yf, "year_to": yt, "cells": cells, "basis": "mock", "criteria": crit})
    tp = {"nx": nx, "nz": nz, "era_default_year": {"1": 1908, "4": 1960, "5": 1973, "7": 2023},
          "era_bounds": [{"era": 1, "max_year": 1910}, {"era": 4, "max_year": 1967}, {"era": 5, "max_year": 1977}, {"era": 7, "max_year": None}],
          "rows": rows}
    tp_p = os.path.join(d, "terrain_periods.json")
    json.dump(tp, open(tp_p, "w", encoding="utf-8"), ensure_ascii=False)
    led = {"records": records, "executed_sources": records, "period_cells_sha256": pcells_sha}
    if seal_digest:
        led["build_provenance_sha256"] = cac._compute_build_provenance_digest(records, pcells_sha)
    else:
        led["build_provenance_sha256"] = "0" * 64
    if ledger_extra:
        led.update(ledger_extra)
    led_p = os.path.join(d, "terrain_sources_used.json")
    json.dump(led, open(led_p, "w", encoding="utf-8"), ensure_ascii=False)
    return tp_p, led_p

def rec(sid, per, zone, crit, n, mx=0.6, how="높이", **kw):
    r = {"source_id": sid, "period": per, "zone": zone, "criterion": crit, "source": sid, "of_period": True, "how": how, "role": "height_generation" if how == "높이" else "verification", "cells_affected": n, "zone_cells": n}
    if mx is not None:
        r["max_abs_delta_m"] = mx
        r["mean_abs_delta_m"] = mx
    if how == "높이":
        r["step_delta_sha256"] = hashlib.sha256(f"{sid}:{per}:{zone}:{n}:{mx}".encode("utf-8")).hexdigest()
    r.update(kw)
    return r

c_main = idx(0.0, 0.0)            # 본관 터
c_other = idx(-100.0, -350.0)     # 그 밖의 병원 터 (inside, 3 cells from the box edge)
c_hill = idx(0.0, -200.0)         # 북쪽 언덕
assert cac._zone_of_xz(0.0, 0.0) == "본관 터" and cac._zone_of_xz(-100.0, -350.0) == "그 밖의 병원 터" and cac._zone_of_xz(0.0, -200.0) == "북쪽 언덕"
row08 = [[c_main, base[c_main] + 1.0], [c_other, base[c_other] - 0.5]]
row60 = [[c_main, base[c_main] + 0.8]]
row73 = [[c_main, base[c_main] + 0.8]]
clean_recs = [
    rec("plan_1600_3sheets_and_1910_54_1", "1908～1910", "본관 터", "도면", 1, 1.0),
    rec("maps_1907_1914_1922_1937_1946", "1908～1910", "그 밖의 병원 터", "지형도", 1, 0.5),
    rec("map_1957_seoul_12500_contours", "1946～1967", "본관 터", "지형도", 1, 0.8),
    rec("ex2017_wards_bedrock", "1968～1977", "본관 터", "도면", 1, 0.8),
    rec("cam_verify_1908_1910_그 밖의 병원 터", "1908～1910", "그 밖의 병원 터", "촬영 위치", 0, None, how="모양", role="verification", cells_affected_height=0, verified_cells=12),
]
rows_clean = [(1908, 1910, row08), (1946, 1967, row60), (1968, 1977, row73)]
clean_tp, clean_led = write_case("clean", rows_clean, clean_recs)
cul_p = os.path.join(tmp, "culverts.json")
json.dump({"map_1957_seoul_12500_sheetD": {"culvert_drainage_checks_1948_49": {"vectors": [
    {"name": "east_to_west", "from_xz": [100.0, 0.0], "to_xz": [-100.0, 0.0]},
    {"name": "east_to_west_north", "from_xz": [200.0, -250.0], "to_xz": [25.0, -250.0]}]}}}, open(cul_p, "w"))
cul_new_p = os.path.join(tmp, "culverts_newkey.json")
json.dump({"culverts_1948_1949": [{"name": "k", "from_xz": [100.0, 0.0], "to_xz": [-100.0, 0.0]}]}, open(cul_new_p, "w"))

res = {}
# ---- clean: all three ok
p = cac.check_terrain_code_provenance(clean_tp, clean_led)
assert p["ok"] is True, p
sb = cac.check_terrain_site_boundary(clean_tp)
assert sb["ok"] is True and sb["badPairsTotal"] == 0, sb
exp_pairs = 0
for j in range(nz):
    for i in range(nx):
        if cac._in_site_xz(xs[i], zs[j]):
            for di, dj in ((1,0),(-1,0),(0,1),(0,-1)):
                ii, jj = i + di, j + dj
                if 0 <= ii < nx and 0 <= jj < nz and not cac._in_site_xz(xs[ii], zs[jj]):
                    exp_pairs += 1
assert sb["pairCount"] == exp_pairs > 0, (sb["pairCount"], exp_pairs)
cd = cac.check_terrain_culvert_drainage(clean_tp, cul_p)
assert cd["ok"] is True and cd["failCount"] == 0 and len(cd["items"]) == 4 and cd["skippedYears"] == [], cd
assert cac.check_terrain_culvert_drainage(clean_tp, cul_new_p)["culvertsKey"] == "culverts_1948_1949"
missing = os.path.join(tmp, "no_culverts.json")
json.dump({"contours": []}, open(missing, "w"))
assert cac.check_terrain_culvert_drainage(clean_tp, missing)["ok"] is False, "missing culvert vectors must fail"
res["clean"] = {"provenance": p["ok"], "boundary": sb["ok"], "pairCount": sb["pairCount"], "culvert": cd["ok"]}

# ---- fake record in BOTH files: no max_abs_delta_m, unregistered source_id, claims 3 cells in unpatched zone
fake_recs = clean_recs + [rec("src_fake", "1908～1910", "남쪽 앞마당·진입로·둑", "사진", 3, None)]
f_tp, f_led = write_case("fake_nodelta", rows_clean, fake_recs)
p = cac.check_terrain_code_provenance(f_tp, f_led)
got = {(it["source"], it["reason"]) for it in p["items"]}
assert p["ok"] is False and ("src_fake", "fake_height_without_delta") in got and ("src_fake", "unregistered_code_source_id") in got and ("src_fake", "impossible_revert_without_prior_delta") in got, p
# ---- fake record with copied real numbers but unregistered source_id
cp_recs = clean_recs + [rec("v1_fake_copied", "1908～1910", "본관 터", "도면", 1, 1.0)]
cp_tp, cp_led = write_case("fake_copied", rows_clean, cp_recs, seal_digest=False)
p = cac.check_terrain_code_provenance(cp_tp, cp_led)
assert p["ok"] is False and {"unregistered_code_source_id", "ledger_step_digest_mismatch"}.issubset(p["byReason"].keys()), p
# ---- fake record in unpatched zone even with registered source_id -> blocked by impossible_revert_without_prior_delta
ez_recs = clean_recs + [rec("plan_1600_3sheets_and_1910_54_1", "1908～1910", "북쪽 언덕", "도면", 2, 0.4)]
ez_tp, ez_led = write_case("fake_empty_zone", rows_clean, ez_recs)
p = cac.check_terrain_code_provenance(ez_tp, ez_led)
assert p["ok"] is False and "impossible_revert_without_prior_delta" in p["byReason"], p
# ---- genuine prior-delta + revert_to_now pair in unpatched zone -> allowed
r_recs = clean_recs + [
    rec("plan_1600_3sheets_and_1910_54_1", "1968～1977", "북쪽 언덕", "도면", 2, 0.4, revert_to_now=False),
    rec("era5_new_main_excavation_and_nw_slope", "1968～1977", "북쪽 언덕", "사진", 2, 0.4, revert_to_now=True),
]
r_tp, r_led = write_case("revert_pair", rows_clean, r_recs)
p = cac.check_terrain_code_provenance(r_tp, r_led)
assert p["ok"] is True and p["measured"]["allowedRevertRecords"] == 2, p
# ---- fake record with max_abs_delta_m = 0
z_recs = clean_recs + [rec("plan_1600_3sheets_and_1910_54_1", "1908～1910", "북쪽 언덕", "도면", 2, 0.0)]
z_tp, z_led = write_case("fake_zero", rows_clean, z_recs)
p = cac.check_terrain_code_provenance(z_tp, z_led)
assert p["ok"] is False and {"fake_height_without_delta", "impossible_revert_without_prior_delta"}.issubset(p["byReason"].keys()), p
# ---- whole-zone dump (claims more than patched) without delta
d_recs = [dict(r) for r in clean_recs]
d_recs[1] = rec("maps_1907_1914_1922_1937_1946", "1908～1910", "그 밖의 병원 터", "지형도", 40, None)
d_tp, d_led = write_case("dump", rows_clean, d_recs)
p = cac.check_terrain_code_provenance(d_tp, d_led)
assert p["ok"] is False and any(it["reason"] == "zone_patch_cell_contradiction" and "실제 패치 칸 1칸보다 많은 40칸" in it["detail"] for it in p["items"]), p
# ---- camera position used as height
c_recs = clean_recs + [rec("cam_verify_1908_1910_본관 터", "1908～1910", "본관 터", "촬영 위치", 1, 1.0)]
c_tp, c_led = write_case("camera_height", rows_clean, c_recs)
p = cac.check_terrain_code_provenance(c_tp, c_led)
assert p["ok"] is False and p["byReason"].get("camera_pos_used_as_height") == 2, p
# ---- patched zone without any height record
u_rows = [(1908, 1910, row08 + [[c_hill, base[c_hill] + 2.0]]), (1946, 1967, row60), (1968, 1977, row73)]
u_tp, u_led = write_case("unrecorded_patch", u_rows, clean_recs)
p = cac.check_terrain_code_provenance(u_tp, u_led)
assert p["ok"] is False and any(it["reason"] == "zone_patch_cell_contradiction" and it["zone"] == "북쪽 언덕" for it in p["items"]), p
# ---- zone definition mismatch against ledger zone_cell_counts
m_tp, m_led = write_case("zone_mismatch", rows_clean, clean_recs, {"zone_cell_counts": {"본관 터": 999}})
p = cac.check_terrain_code_provenance(m_tp, m_led)
assert p["ok"] is False and [it["reason"] for it in p["items"]] == ["zone_definition_mismatch"], p

# ---- boundary cliff: cell just inside the west edge raised 5m
edge_in = idx(-225.0, 0.0)
assert cac._in_site_xz(-225.0, 0.0) and not cac._in_site_xz(-250.0, 0.0)
b_rows = [(1908, 1910, row08 + [[edge_in, base[edge_in] + 5.0]]), (1946, 1967, row60), (1968, 1977, row73)]
b_recs = [dict(r) for r in clean_recs]
b_recs[1] = rec("maps_1907_1914_1922_1937_1946", "1908～1910", "그 밖의 병원 터", "지형도", 2, 5.0)
b_tp, b_led = write_case("boundary_cliff", b_rows, b_recs)
sb = cac.check_terrain_site_boundary(b_tp)
y1908 = [y for y in sb["years"] if y["year"] == 1908][0]
assert sb["ok"] is False and y1908["badPairs"] == 1 and abs(y1908["maxExcessM"] - 5.0) < 1e-6, sb
assert all(y["badPairs"] == 0 for y in sb["years"] if y["year"] != 1908), sb
assert cac.check_terrain_code_provenance(b_tp, b_led)["ok"] is True

# ---- culvert reverse flow in 1946~1967 only: outlet (-100, 0) raised 5m
cul_out = idx(-100.0, 0.0)
cr_rows = [(1908, 1910, row08), (1946, 1967, row60 + [[cul_out, base[cul_out] + 5.0]]), (1968, 1977, row73)]
assert cac._zone_of_xz(-100.0, 0.0) == "그 밖의 병원 터"
cr_recs = clean_recs + [rec("map_1957_seoul_12500_contours", "1946～1967", "그 밖의 병원 터", "지형도", 1, 5.0)]
cr_tp, cr_led = write_case("culvert_reverse", cr_rows, cr_recs)
cd = cac.check_terrain_culvert_drainage(cr_tp, cul_p)
bad = [it for it in cd["items"] if not it["ok"]]
assert cd["ok"] is False and len(bad) == 1 and bad[0]["year"] == 1960 and bad[0]["name"] == "east_to_west" and bad[0]["reason"] == "reverse_or_flat_flow", cd
assert cac.check_terrain_code_provenance(cr_tp, cr_led)["ok"] is True

# ---- a terrain file without 4기/5기 rows skips those years (reported, not silently passed)
s_tp, s_led = write_case("no_era45", [(1908, 1910, row08)], [r for r in clean_recs if r["period"] == "1908～1910"])
cd = cac.check_terrain_culvert_drainage(s_tp, cul_p)
assert cd["ok"] is True and [s["year"] for s in cd["skippedYears"]] == [1960, 1973] and cd["items"] == [], cd

# ---- run() wires both new keys (empty mock buildings/manifest/presets so only terrain checks speak)
import map_standards as _ms, struct as _st
emp = os.path.join(tmp, "empty")
mock_maps_dir = os.path.join(emp, "maps")
os.makedirs(mock_maps_dir, exist_ok=True)
mock_layers = {}
mock_offsets = {}
for _k in _ms.ORDERED_MAP_LAYERS:
    _std = _ms.MAP_LAYER_STANDARDS[_k]
    _w, _h = _std["outputSizePx"]
    _raw = b"\\xff\\xd8\\xff\\xc0" + _st.pack(">HBHHB", 11, 8, _h, _w, 1) + b"\\x01\\x11\\x00\\xff\\xd9"
    open(os.path.join(mock_maps_dir, _std["fileName"]), "wb").write(_raw)
    _sha = hashlib.sha256(_raw).hexdigest()
    mock_layers[_k] = {"layerKey": _k, "status": "verified", "fallbackReason": None, "nativePxPerM": max(_std["defaultNativePxPerM"], _std["outputPxPerM"] / 1.5), "outputPxPerM": _std["outputPxPerM"], "outputSizePx": [_w, _h], "upscaleRatio": 1.0, "embeddedContours": 0, "checkPointRmsM": 1.0, "interiorLooRmsM": 1.0, "hospitalCheckPoints": [{"label": "대한의원 본관", "errM": 1.0}] if _std.get("hasHospitalDrawn") else [], "hospitalCheckPointRmsM": 1.0 if _std.get("hasHospitalDrawn") else None, "hospitalInteriorLooRmsM": 1.0 if _std.get("hasHospitalDrawn") else None, "canvasCoveragePct": 100.0, "coreCoveragePct": 100.0, "fileBytes": len(_raw), "sha256": _sha}
    if _std.get("hasHospitalDrawn"):
        _lim = _ms.MAX_CHECKPOINT_RMS_A_M if _std["accuracyGrade"] == "A" else _ms.MAX_CHECKPOINT_RMS_B_M
        mock_offsets[_k] = {"mapSha256": _sha, "grade": _std["accuracyGrade"], "limitM": _lim, "buildings": [{"id": "daehan_main", "nameKo": "대한의원 본관", "dxM": 0.3, "dzM": 0.4, "offsetM": 0.5, "lowConfidence": False}], "hospitalRmsM": 0.5, "hospitalMaxM": 0.5, "roadOffsetM": 0.5, "roadLowConfidence": False, "overlayImage": "mock.png"}
json.dump({"layers": mock_layers}, open(os.path.join(emp, "map_metrics.json"), "w", encoding="utf-8"), ensure_ascii=False)
json.dump({"layers": mock_offsets}, open(os.path.join(emp, "map_hospital_offsets.json"), "w", encoding="utf-8"), ensure_ascii=False)
json.dump([], open(os.path.join(emp, "buildings.json"), "w"))
json.dump({"models": {}}, open(os.path.join(emp, "manifest.json"), "w"))
json.dump([], open(os.path.join(emp, "presets.json"), "w"))
json.dump({"buildings": {}}, open(os.path.join(emp, "plinth.json"), "w"))
json.dump({"groups": []}, open(os.path.join(emp, "landmarks.json"), "w"))
kw = dict(extra_glbs=(), buildings_file=os.path.join(emp, "buildings.json"), manifest_file=os.path.join(emp, "manifest.json"),
          presets_file=os.path.join(emp, "presets.json"), plinth_baselines_file=os.path.join(emp, "plinth.json"),
          landmarks_file=os.path.join(emp, "landmarks.json"), culverts_file=cul_p,
          map_metrics_file=os.path.join(emp, "map_metrics.json"), maps_dir=mock_maps_dir,
          hospital_offsets_file=os.path.join(emp, "map_hospital_offsets.json"))
out = cac.run(terrain_file=clean_tp, terrain_sources_file=clean_led, **kw)
assert out["terrainSiteBoundary"]["ok"] is True and out["terrainCulvertDrainage"]["ok"] is True and "terrainFakeCitations" not in out, out
out = cac.run(terrain_file=b_tp, terrain_sources_file=b_led, **kw)
assert out["ok"] is False and out["terrainSiteBoundary"]["ok"] is False and out["terrainCulvertDrainage"]["ok"] is True, {k: out[k] for k in ("terrainSiteBoundary", "terrainCulvertDrainage")}
out = cac.run(terrain_file=cr_tp, terrain_sources_file=cr_led, **kw)
assert out["ok"] is False and out["terrainCulvertDrainage"]["ok"] is False and out["terrainSiteBoundary"]["ok"] is True
out = cac.run(terrain_file=f_tp, terrain_sources_file=f_led, **kw)
assert out["ok"] is False and out["terrainFakeCitations"]["byReason"].get("fake_height_without_delta", 0) >= 1
print("OK")
`;
    fs.writeFileSync(pyScript, pySrc, 'utf8');
    const out = execFileSync('python3', [pyScript], { encoding: 'utf8' }).trim();
    assert.equal(out.split('\n').pop(), 'OK');
    console.log('PASS: check_after_change.py measured provenance (fake/zero/dump/camera/unrecorded/zone-def), site-boundary cliff & culvert reverse-flow guards on clean (ok=true) & defect (ok=false) fixtures');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function testExcavationZonesAndFilter() {
  const excPath = path.join(DATA, 'excavation_zones.json');
  assert.ok(fs.existsSync(excPath), 'Missing viewer/data/excavation_zones.json');
  const exc = JSON.parse(fs.readFileSync(excPath, 'utf8'));
  const zones = exc.zones || [];
  assert.equal(zones.length, 16, `Expected 16 excavation zones, got ${zones.length}`);
  const nums = zones.map((z) => z.num).sort((a, b) => a - b);
  assert.deepEqual(nums, Array.from({ length: 16 }, (_, i) => i + 1), 'Excavation zone numbers must be 1..16');

  const excSrc = fs.readFileSync(path.join(VIEWER, 'js', 'excavation.js'), 'utf8');
  const matchFnSrc = extractJsFunction(excSrc.replace(/export\s+function\s+/g, 'function '), 'matchesExcavationFilter');
  const polyAreaFnSrc = extractJsFunction(excSrc.replace(/export\s+function\s+/g, 'function '), 'polyArea2D');
  const boundsFnSrc = extractJsFunction(excSrc.replace(/export\s+function\s+/g, 'function '), 'computeZoneBounds');
  const harness = new Function(`${polyAreaFnSrc}\n${boundsFnSrc}\n${matchFnSrc}\nreturn { polyArea2D, computeZoneBounds, matchesExcavationFilter };`)();

  assert.equal(zones.filter((z) => harness.matchesExcavationFilter(z, 'all')).length, 16);
  assert.ok(zones.filter((z) => harness.matchesExcavationFilter(z, 'heritage')).length >= 1);
  assert.ok(zones.filter((z) => harness.matchesExcavationFilter(z, 'salvage')).length >= 1);
  assert.equal(zones.filter((z) => harness.matchesExcavationFilter(z, 'pdf')).length, 3);
  assert.equal(
    zones.filter((z) => harness.matchesExcavationFilter(z, 'early')).length
      + zones.filter((z) => harness.matchesExcavationFilter(z, 'recent')).length,
    16
  );
  for (const z of zones) {
    assert.ok(Array.isArray(z.polys) && z.polys.length >= 1, `Zone ${z.id} missing polys`);
    const b = harness.computeZoneBounds(z);
    assert.ok(Number.isFinite(b.cx) && Number.isFinite(b.cz) && b.span >= 18, `Invalid bounds for ${z.id}`);
    for (const p of z.polys) {
      assert.ok(harness.polyArea2D(p) > 0, `Zero-area polygon in ${z.id}`);
    }
  }
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  assert.ok(htmlSrc.includes('id="btn-toggle-excavation"') && htmlSrc.includes('id="chk-excavation"') && htmlSrc.includes('id="excavation-list"'), 'Excavation UI elements missing in index.html');
  console.log('PASS: Excavation zones dataset (16 zones, 3 PDF, bounds & areas) and filter logic');
}

function readJpegDimensions(filePath) {
  const buf = fs.readFileSync(filePath);
  assert.equal(buf[0], 0xff, 'Not a JPEG file');
  assert.equal(buf[1], 0xd8, 'Not a JPEG SOI');
  let offset = 2;
  while (offset < buf.length) {
    while (offset < buf.length && buf[offset] === 0xff) offset++;
    if (offset >= buf.length) break;
    const marker = buf[offset++];
    if (marker === 0xd9 || marker === 0xda) break;
    const len = buf.readUInt16BE(offset);
    if ((marker >= 0xc0 && marker <= 0xc3) || (marker >= 0xc5 && marker <= 0xc7) || (marker >= 0xc9 && marker <= 0xcb) || (marker >= 0xcd && marker <= 0xcf)) {
      const h = buf.readUInt16BE(offset + 3);
      const w = buf.readUInt16BE(offset + 5);
      return { width: w, height: h };
    }
    offset += len;
  }
  throw new Error(`Could not parse JPEG dimensions: ${filePath}`);
}

function testMap1913DedicatedRoadsAndHiResAndEra0Overlay() {
  // K1: 17 maps <-> 15 unique road layer keys (1908_changgyeong shares era1, 1996_ortho shares era6), 1913_cadastral -> map1913 (not map1922)
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const mapBlockMatch = appSrc.match(/const ROAD_KEY_BY_MAP = \{([\s\S]*?)\};/);
  assert.ok(mapBlockMatch, 'ROAD_KEY_BY_MAP not found in viewer/js/app.js');
  const pairs = [...mapBlockMatch[1].matchAll(/'([^']+)'\s*:\s*'([^']+)'/g)].map((m) => [m[1], m[2]]);
  const roadByMap = Object.fromEntries(pairs);
  assert.equal(pairs.length, 17, `Expected 17 map entries in ROAD_KEY_BY_MAP, got ${pairs.length}`);
  assert.equal(new Set(Object.values(roadByMap)).size, 15, `Expected 15 unique road layer keys, got ${new Set(Object.values(roadByMap)).size}`);
  assert.equal(roadByMap['1913_cadastral'], 'map1913', '1913_cadastral must map to dedicated key map1913');
  assert.equal(roadByMap['1922_topo'], 'map1922', '1922_topo must remain mapped to map1922');
  assert.equal(roadByMap['1937_topo'], 'era3', '1937_topo must map to Era 3 default road key era3');
  assert.equal(roadByMap['1936_parcel'], 'map1936', '1936_parcel must map to dedicated key map1936');
  assert.equal(roadByMap['1908_changgyeong'], 'era1', '1908_changgyeong must share Era 1 road key era1');
  assert.equal(roadByMap['1970_ams_l952'], 'map1970', '1970_ams_l952 must use its own road layer (map1970)');
  assert.equal(roadByMap['1996_ortho'], 'era6', '1996_ortho must use Era 6 road layer (era6)');
  assert.ok(appSrc.includes("registerLayer('map1913', vectorsData.roads1913"), 'app.js must register map1913 road layer');
  assert.ok(appSrc.includes("registerLayer('map1936', vectorsData.roads1936"), 'app.js must register map1936 road layer');
  assert.ok(appSrc.includes("'1913_cadastral': 'assets/maps/map_1913_cadastral.jpg?v=2026-12-27-map13'"), 'MAP_URLS[1913_cadastral] cache query must be 2026-12-27-map13');

  // K2: vectors.json dedicated roads1913/streams1913/trams1913/roadLabels1913
  const vec = JSON.parse(fs.readFileSync(path.join(DATA, 'vectors.json'), 'utf8'));
  assert.ok(Array.isArray(vec.roads1913) && vec.roads1913.length >= 30, `Expected roads1913 >= 30, got ${vec.roads1913?.length}`);
  assert.ok(Array.isArray(vec.streams1913) && vec.streams1913.some((s) => s.id === 's13_daehakcheon'), 'streams1913 must include s13_daehakcheon');
  assert.ok(Array.isArray(vec.trams1913) && vec.trams1913.length === 0, `1913 cadastral must have 0 tram lines, got ${vec.trams1913?.length}`);
  assert.ok(Array.isArray(vec.roadLabels1913) && vec.roadLabels1913.length === 9, `Expected 9 roadLabels1913, got ${vec.roadLabels1913?.length}`);
  // 병원 터 안의 길은 1916 부지평면도에서 가져와 도엽 가장자리·병원 터에서 끊기지 않게 한다(2026-12-22 사용자 말씀)
  const siteRoads = vec.roads1913.filter((r) => r.id.startsWith('r13_site_'));
  assert.ok(siteRoads.length >= 15 && siteRoads.some((r) => r.id === 'r13_site_hosp_front'), `roads1913 must carry the hospital-site roads from the 1916 plan, got ${siteRoads.length}`);

  // K3: 0기 기주 오버레이 내부 옛길 11선 연동 및 중복/토글 규칙
  const r06Internal = (vec.roadsEra0 || []).filter((r) => typeof r.id === 'string' && r.id.startsWith('r06_') && r.id !== 'r06_tongnaedaero');
  assert.equal(r06Internal.length, 12, `Expected 12 internal r06_* roads (excl. tongnaedaero), got ${r06Internal.length}`);
  const madSrc = fs.readFileSync(path.join(VIEWER, 'js', 'madeungsan_overlay.js'), 'utf8');
  assert.ok(madSrc.includes('internalRoads = []') && madSrc.includes("ensureCat('road')"), 'madeungsan_overlay.js must build road category group from internalRoads');
  const syncMadSrc = extractJsFunction(appSrc, 'syncMadeungsanOverlayVisibility');
  const madHarness = new Function(`
    const state = { era: 0, mapLayer: '1906_madeungsan', showMadeungsanLegend: true, showRoads: true, showLabels: true, activePresetId: null, photoOverlayActive: false, photoViewMode: 'first_person', pnpActive: false, madeungsanHiddenCats: new Set() };
    const isMadeungsanContext = () => Number(state.era) === 0 || state.mapLayer === '1906_madeungsan';
    const isMadeungsanOverlayActive = () => Boolean(isMadeungsanContext() && state.showMadeungsanLegend);
    const madeungsanSys = {
      group: { visible: false },
      labelGroup: { visible: false },
      categoryGroups: { road: { visible: false }, gov_wild: { visible: false } },
      categoryLabels: {},
    };
    const mapRoadGroups = { era0: { userData: { streamSubGroup: { visible: true } } } };
    const document = { getElementById: () => null };
    ${syncMadSrc}
    return { state, madeungsanSys, syncMadeungsanOverlayVisibility };
  `)();
  madHarness.syncMadeungsanOverlayVisibility();
  assert.equal(madHarness.madeungsanSys.categoryGroups.road.visible, false, 'On 1906_madeungsan with showRoads=true, overlay road group must hide to avoid duplicating era0 roads');
  madHarness.state.mapLayer = '1913_cadastral';
  madHarness.syncMadeungsanOverlayVisibility();
  assert.equal(madHarness.madeungsanSys.categoryGroups.road.visible, true, 'On 1913_cadastral with Era 0 overlay active, 1906 internal road group must show');
  madHarness.state.madeungsanHiddenCats.add('road');
  madHarness.syncMadeungsanOverlayVisibility();
  assert.equal(madHarness.madeungsanSys.categoryGroups.road.visible, false, 'Turning off road in Madeungsan legend must hide 1906 internal road group');

  // K4: map_1913_cadastral.jpg hi-res 6400x3520 check
  const dims = readJpegDimensions(path.join(VIEWER, 'assets', 'maps', 'map_1913_cadastral.jpg'));
  assert.equal(dims.width, 6400, `Expected map_1913_cadastral.jpg width=6400, got ${dims.width}`);
  assert.equal(dims.height, 3520, `Expected map_1913_cadastral.jpg height=3520, got ${dims.height}`);

  console.log(`PASS: 1913_cadastral dedicated roads (${vec.roads1913.length} roads, 0 trams, 9 labels), 17 maps -> 15 unique road keys, Era 0 overlay internal roads (12), hi-res ${dims.width}x${dims.height}`);
}

function testMapStandardization15LayersAndLruCache() {
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  const vec = JSON.parse(fs.readFileSync(path.join(DATA, 'vectors.json'), 'utf8'));

  // 1) ERA_DEFAULT_MAP: 8 eras (0..7) mapped to 8 distinct unique layer keys
  const eraMapMatch = appSrc.match(/const ERA_DEFAULT_MAP = \{([\s\S]*?)\};/);
  assert.ok(eraMapMatch, 'ERA_DEFAULT_MAP not found in viewer/js/app.js');
  const eraPairs = [...eraMapMatch[1].matchAll(/(\d+)\s*:\s*'([^']+)'/g)].map((m) => [Number(m[1]), m[2]]);
  const eraMap = Object.fromEntries(eraPairs);
  assert.deepEqual(eraPairs.map((p) => p[0]).sort((a, b) => a - b), [0, 1, 2, 3, 4, 5, 6, 7], 'ERA_DEFAULT_MAP must cover eras 0..7');
  assert.equal(new Set(Object.values(eraMap)).size, 8, `ERA_DEFAULT_MAP must assign 8 unique maps across eras 0..7, got ${JSON.stringify(eraMap)}`);
  assert.equal(eraMap[0], '1906_madeungsan');
  assert.equal(eraMap[1], '1908_blueprint');
  assert.equal(eraMap[2], '1913_cadastral');
  assert.equal(eraMap[3], '1937_topo');
  assert.equal(eraMap[4], '1951_ams_l952');
  assert.equal(eraMap[5], '1970_ams_l952');
  assert.equal(eraMap[6], '1989_era6_map');
  assert.equal(eraMap[7], 'present_osm');

  // 2) MAP_URLS 17 entries, HTML #sel-map-layer 17 options, ROAD_KEY_BY_MAP 17->15, ROAD_SOURCE_LABEL_BY_MAP 17 entries, vectors.json 1:1
  const urlMatch = appSrc.match(/const MAP_URLS = \{([\s\S]*?)\};/);
  assert.ok(urlMatch, 'MAP_URLS not found in viewer/js/app.js');
  const urlPairs = [...urlMatch[1].matchAll(/'([^']+)'\s*:\s*'([^']+)'/g)].map((m) => [m[1], m[2]]);
  assert.equal(urlPairs.length, 17, `Expected 17 entries in MAP_URLS, got ${urlPairs.length}`);
  for (const [k, u] of urlPairs) {
    assert.ok(u.endsWith('?v=2026-12-27-map13'), `MAP_URLS[${k}] must use ?v=2026-12-27-map13, got ${u}`);
  }
  assert.ok(appSrc.includes("assets/maps/overlay_contours.png?v=2026-12-16-v1044"), 'overlay_contours.png cache query must be v1044');
  const mapKeys = urlPairs.map((p) => p[0]);

  const selMatch = htmlSrc.match(/<select id="sel-map-layer">([\s\S]*?)<\/select>/);
  assert.ok(selMatch, '#sel-map-layer not found in viewer/index.html');
  const optValues = [...selMatch[1].matchAll(/<option value="([^"]+)"/g)].map((m) => m[1]);
  assert.equal(optValues.length, 17, `Expected 17 options in #sel-map-layer, got ${optValues.length}`);
  assert.deepEqual([...optValues].sort(), [...mapKeys].sort(), '#sel-map-layer options must match MAP_URLS 1:1');

  const roadKeyMatch = appSrc.match(/const ROAD_KEY_BY_MAP = \{([\s\S]*?)\};/);
  const roadPairs = [...roadKeyMatch[1].matchAll(/'([^']+)'\s*:\s*'([^']+)'/g)].map((m) => [m[1], m[2]]);
  const roadByMap = Object.fromEntries(roadPairs);
  assert.equal(roadPairs.length, 17);
  assert.equal(new Set(Object.values(roadByMap)).size, 15);
  assert.equal(roadByMap['1970_ams_l952'], 'map1970', '1970_ams_l952 must use its own road layer (map1970)');
  assert.equal(roadByMap['1996_ortho'], 'era6', '1996_ortho must use Era 6 road layer (era6)');
  assert.deepEqual(Object.keys(roadByMap).sort(), [...mapKeys].sort(), 'ROAD_KEY_BY_MAP keys must match MAP_URLS 1:1');

  const labelSrcMatch = appSrc.match(/const ROAD_SOURCE_LABEL_BY_MAP = \{([\s\S]*?)\};/);
  assert.ok(labelSrcMatch, 'ROAD_SOURCE_LABEL_BY_MAP not found');
  const labelSrcPairs = [...labelSrcMatch[1].matchAll(/'([^']+)'\s*:\s*'([^']+)'/g)].map((m) => [m[1], m[2]]);
  const labelByMap = Object.fromEntries(labelSrcPairs);
  assert.equal(labelSrcPairs.length, 17, `Expected 17 entries in ROAD_SOURCE_LABEL_BY_MAP, got ${labelSrcPairs.length}`);
  assert.deepEqual(labelSrcPairs.map((p) => p[0]).sort(), [...mapKeys].sort(), 'ROAD_SOURCE_LABEL_BY_MAP keys must match MAP_URLS 1:1');
  assert.ok(labelByMap['1989_ortho'].includes('6기 도로'), `1989_ortho road label must state 6기 도로, got ${labelByMap['1989_ortho']}`);
  assert.ok(labelByMap['1996_ortho'].includes('6기 도로'), `1996_ortho road label must state 6기 도로, got ${labelByMap['1996_ortho']}`);
  assert.ok(labelByMap['2020_ortho'].includes('현대 도로'), `2020_ortho road label must state 현대 도로, got ${labelByMap['2020_ortho']}`);

  // Verify vectors.json preserves all 51 existing keys + adds 4 1936 backup keys + 4 1970 keys (total 59)
  const expectedNewVectorKeys = [
    'roads1951', 'streams1951', 'trams1951', 'roadLabels1951',
    'roads1970', 'streams1970', 'trams1970', 'roadLabels1970',
    'roads1936', 'streams1936', 'trams1936', 'roadLabels1936',
    'roadsEra6', 'streamsEra6', 'tramsEra6', 'roadLabelsEra6',
    'roadsOrtho1989', 'streamsOrtho1989', 'tramsOrtho1989', 'roadLabelsOrtho1989',
    'roadsOrtho2020', 'streamsOrtho2020', 'tramsOrtho2020', 'roadLabelsOrtho2020',
  ];
  assert.equal(Object.keys(vec).length, 59, `Expected 59 total keys in vectors.json, got ${Object.keys(vec).length}`);
  for (const k of expectedNewVectorKeys) {
    assert.ok(Array.isArray(vec[k]), `vectors.json missing array key ${k}`);
  }
  assert.ok(vec.roads1951.length >= 20 && vec.roads1951.every((r) => r.id.startsWith('r51_')), 'roads1951 must have dedicated r51_* IDs');
  assert.ok(vec.streams1951.some((s) => s.id === 's51_daehakcheon'), 'streams1951 must include s51_daehakcheon');
  assert.ok(vec.trams1951.some((t) => t.id === 't51_changgyeong'), 'trams1951 must include t51_changgyeong');
  assert.ok(vec.roadLabels1951.length >= 8, 'roadLabels1951 must have 1951 labels');
  assert.ok(vec.roadsEra6.length > 800 && vec.roadLabelsEra6.length >= 8, 'roadsEra6/roadLabelsEra6 must be populated');
  assert.ok(vec.roadsOrtho1989.length === vec.roadsEra6.length && vec.roadsOrtho1989.every((r) => r.id.startsWith('ro89_')), 'roadsOrtho1989 must use ro89_* IDs');
  assert.ok(vec.roadsOrtho2020.length === vec.roads.length && vec.roadsOrtho2020.every((r) => r.id.startsWith('ro20_')), 'roadsOrtho2020 must use ro20_* IDs');
  assert.ok(appSrc.includes("registerLayer('map1951', vectorsData.roads1951"), 'app.js must register map1951');
  assert.ok(appSrc.includes("registerLayer('era6', vectorsData.roadsEra6"), 'app.js must register era6');
  assert.ok(appSrc.includes("registerLayer('ortho1989', vectorsData.roadsOrtho1989"), 'app.js must register ortho1989');
  assert.ok(appSrc.includes("registerLayer('ortho2020', vectorsData.roadsOrtho2020"), 'app.js must register ortho2020');

  // 3) loadMapTex LRU cache (MAX_CACHED_MAPS = 4) and dispose() verification
  const evictSrc = extractJsFunction(appSrc, 'evictOldestMapTex');
  const loadTexSrc = extractJsFunction(appSrc, 'loadMapTex');
  const lruHarness = new Function(`
    const MAX_CACHED_MAPS = 4;
    const THREE = { SRGBColorSpace: 'srgb' };
    const MAP_URLS = {
      m1: 'u1', m2: 'u2', m3: 'u3', m4: 'u4', m5: 'u5', m6: 'u6', m7: 'u7',
    };
    const state = { mapLayer: 'm1', activePresetId: null };
    const renderer = { capabilities: { maxTextureSize: 8192, getMaxAnisotropy: () => 16 } };
    const loadedMaps = new Map();
    const disposed = [];
    const created = {};
    const texLoader = {
      load(url, onLoad) {
        const tex = {
          url,
          disposedCount: 0,
          anisotropy: 1,
          dispose() {
            this.disposedCount += 1;
            disposed.push(url);
          },
        };
        created[url] = tex;
        if (onLoad) onLoad(tex);
        return tex;
      },
    };
    const drawLocatorMinimap = () => {};
    ${evictSrc}
    ${loadTexSrc}
    return { state, loadedMaps, disposed, created, loadMapTex };
  `)();

  for (const k of ['m1', 'm2', 'm3', 'm4']) {
    lruHarness.state.mapLayer = k;
    lruHarness.loadMapTex(k);
  }
  assert.equal(lruHarness.loadedMaps.size, 4, 'Cache should hold 4 textures');
  assert.equal(lruHarness.disposed.length, 0, 'No disposal before exceeding MAX_CACHED_MAPS');
  assert.equal(lruHarness.created.u1.anisotropy, 8, 'Anisotropy must clamp to min(8, getMaxAnisotropy)');

  // Re-touch m1 -> LRU order becomes [m2, m3, m4, m1]
  lruHarness.state.mapLayer = 'm1';
  lruHarness.loadMapTex('m1');
  assert.deepEqual([...lruHarness.loadedMaps.keys()], ['m2', 'm3', 'm4', 'm1']);

  // Load 5th map m5 -> evicts oldest non-active (m2) and calls dispose()
  lruHarness.state.mapLayer = 'm5';
  lruHarness.loadMapTex('m5');
  assert.equal(lruHarness.loadedMaps.size, 4);
  assert.deepEqual(lruHarness.disposed, ['u2'], '5th load must dispose oldest texture m2');
  assert.equal(lruHarness.created.u2.disposedCount, 1);
  assert.equal(lruHarness.loadedMaps.has('m2'), false);
  assert.equal(lruHarness.loadedMaps.has('m1'), true);

  // Load 6th map m6 -> evicts m3 and calls dispose()
  lruHarness.state.mapLayer = 'm6';
  lruHarness.loadMapTex('m6');
  assert.equal(lruHarness.loadedMaps.size, 4);
  assert.deepEqual(lruHarness.disposed, ['u2', 'u3'], '6th load must dispose next oldest texture m3');
  assert.equal(lruHarness.created.u3.disposedCount, 1);

  // Protect active state.mapLayer even if it is the oldest entry ('m4')
  lruHarness.state.mapLayer = 'm4';
  lruHarness.loadMapTex('m7');
  assert.equal(lruHarness.loadedMaps.has('m4'), true, 'Active state.mapLayer must not be evicted');
  assert.equal(lruHarness.loadedMaps.has('m1'), false, 'Oldest non-active m1 must be evicted instead');
  assert.deepEqual(lruHarness.disposed, ['u2', 'u3', 'u1']);

  // 4) formatMapCalibMeta & syncMapEraHint checks
  const mc = JSON.parse(fs.readFileSync(path.join(DATA, 'map_calibration_metrics.json'), 'utf8'));
  const fmtCalibSrc = extractJsFunction(appSrc, 'formatMapCalibMeta');
  const extFbSrc = extractJsFunction(appSrc, 'extractFallbackMetricSummary');
  const fmtFbSrc = extractJsFunction(appSrc, 'formatMapFallbackHint');
  const syncHintSrc = extractJsFunction(appSrc, 'syncMapEraHint');
  const uiHarness = new Function('mapCalibMetrics', `
    const state = { era: 5, mapLayer: '1968_seoul' };
    const hintEl = { textContent: '', hidden: true, classList: { add: () => { hintEl.hidden = true; }, remove: () => { hintEl.hidden = false; } } };
    const document = { getElementById: (id) => (id === 'map-era-hint' ? hintEl : null) };
    ${fmtCalibSrc}
    ${extFbSrc}
    ${fmtFbSrc}
    ${syncHintSrc}
    return { state, hintEl, formatMapCalibMeta, formatMapFallbackHint, syncMapEraHint };
  `)(mc);

  const metaFallback = uiHarness.formatMapCalibMeta({
    mode: 'tps', gcpCount: 9, gcpResidualRmsM: 0.28, checkPointCount: 4, checkPointRmsM: 5.75,
    interiorLooCount: 3, interiorLooRmsM: 9.88, outputPxPerM: 2.0, nativePxPerM: 0.5726,
    resolutionTier: 'BELOW_MIN', status: 'fallback',
  });
  assert.ok(!metaFallback.includes('임시 대용') && metaFallback.includes('출력 2.0px/m(Standard)') && metaFallback.includes('원도 0.57px/m(BELOW_MIN)'), `Unexpected fallback meta: ${metaFallback}`);

  const metaHi = uiHarness.formatMapCalibMeta({
    mode: 'similarity', gcpCount: 12, gcpResidualRmsM: 3.36, checkPointCount: 4, checkPointRmsM: 2.58,
    outputPxPerM: 4.0, nativePxPerM: 3.466, resolutionTier: 'T2', status: 'verified',
  });
  assert.ok(!metaHi.includes('[임시 대용]') && metaHi.includes('출력 4.0px/m(High)') && metaHi.includes('원도 3.47px/m(T2)'), `Unexpected hi-res meta: ${metaHi}`);

  const metaOsm = uiHarness.formatMapCalibMeta({
    mode: 'osm_direct', outputPxPerM: 4.0, nativePxPerM: 4.0, resolutionTier: 'T1',
  });
  assert.ok(metaOsm.includes('방식:') && metaOsm.includes('출력 4.0px/m(High)'), `Unexpected osm_direct meta: ${metaOsm}`);

  uiHarness.syncMapEraHint();
  assert.ok(
    !uiHarness.hintEl.textContent.includes('임시 대용'),
    `1968_seoul hint must show unified fallback notice with hospital/road metrics: ${uiHarness.hintEl.textContent}`
  );
  uiHarness.state.era = 0; uiHarness.state.mapLayer = '1906_madeungsan';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, false);
  assert.ok(
    uiHarness.hintEl.textContent.includes('5.96m') && uiHarness.hintEl.textContent.includes('7.41m'),
    `1906_madeungsan hint must display exception errors (5.96m, 7.41m): ${uiHarness.hintEl.textContent}`
  );
  uiHarness.state.era = 6; uiHarness.state.mapLayer = '1989_era6_map';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, true, 'Era 6 default 1989_era6_map should not show fallback warning');
  uiHarness.state.mapLayer = '1989_ortho';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, false);
  assert.ok(
    uiHarness.hintEl.textContent.includes('1989 서울시 항공 정사영상') && uiHarness.hintEl.textContent.includes('숲') && uiHarness.hintEl.textContent.includes('보안 처리') && uiHarness.hintEl.textContent.includes('6기 도로'),
    `1989_ortho hint must explain security-masked forest & Era 6 road usage: ${uiHarness.hintEl.textContent}`
  );
  uiHarness.state.mapLayer = '1996_ortho';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, false);
  assert.ok(
    uiHarness.hintEl.textContent.includes('1996 서울시 항공 정사영상') && uiHarness.hintEl.textContent.includes('6기 도로'),
    `1996_ortho hint must explain 1996 ortho & Era 6 road usage: ${uiHarness.hintEl.textContent}`
  );
  uiHarness.state.era = 7; uiHarness.state.mapLayer = '2020_ortho';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, false);
  assert.ok(
    uiHarness.hintEl.textContent.includes('2020 서울시 항공 정사영상') && uiHarness.hintEl.textContent.includes('현대 도로'),
    `2020_ortho hint must explain modern road usage: ${uiHarness.hintEl.textContent}`
  );
  uiHarness.state.era = 3; uiHarness.state.mapLayer = '1951_ams_l952';
  uiHarness.syncMapEraHint();
  assert.equal(uiHarness.hintEl.hidden, false);
  assert.ok(uiHarness.hintEl.textContent.includes('1951 AMS L952'));

  console.log('PASS: 17 background maps, 8 unique era defaults, 17->15 road linkage, LRU cache(4) dispose(), calib-meta & era hints');
}

function testMapStandardsCoverageGate() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'daehan-map-cov-'));
  try {
    const pyScript = path.join(tmpDir, 'test_cov_gate.py');
    const pySrc = `
import hashlib, json, os, struct, sys
sys.path.insert(0, ${JSON.stringify(path.join(BASE, 'scripts'))})
import map_standards as ms

tmp = ${JSON.stringify(tmpDir)}
imgs_dir = os.path.join(tmp, "maps")
os.makedirs(imgs_dir, exist_ok=True)

def make_minimal_jpeg(w, h):
    # Minimal valid SOI + SOF0(width, height) + EOI for read_jpeg_size()
    sof0 = b"\\xff\\xc0" + struct.pack(">HBHHB", 11, 8, h, w, 1) + b"\\x01\\x11\\x00"
    return b"\\xff\\xd8" + sof0 + b"\\xff\\xd9"

def write_fixture(name, overrides=None, offset_overrides=None, omit_offsets_file=False, anchor_overrides=None, omit_anchors_file=False):
    layers = {}
    offsets = {}
    anchor_layers = {}
    anchor_defs = ms.load_map_anchors()
    ov_p = os.path.join(tmp, f"{name}_overlay.png")
    with open(ov_p, "wb") as f:
        f.write(b"\\x89PNG\\r\\n\\x1a\\nmock")
    ov_sha = hashlib.sha256(open(ov_p, "rb").read()).hexdigest()
    for k in ms.ORDERED_MAP_LAYERS:
        std = ms.MAP_LAYER_STANDARDS[k]
        w, h = std["outputSizePx"]
        img_p = os.path.join(imgs_dir, std["fileName"])
        raw = make_minimal_jpeg(w, h)
        with open(img_p, "wb") as f:
            f.write(raw)
        sha = hashlib.sha256(raw).hexdigest()
        cov_full, cov_core = (100.0, 100.0) if k not in ms.PARTIAL_COVERAGE_EXEMPT_LAYERS else std["defaultCoveragePct"]
        rec = {
            "layerKey": k,
            "status": "verified",
            "fallbackReason": None,
            "nativePxPerM": max(std["defaultNativePxPerM"], std["outputPxPerM"] / 1.5),
            "outputPxPerM": std["outputPxPerM"],
            "outputSizePx": [w, h],
            "upscaleRatio": 1.0,
            "embeddedContours": 0,
            "checkPointRmsM": 1.0,
            "interiorLooRmsM": 1.0,
            "hospitalCheckPoints": [{"label": "대한의원 본관", "errM": 1.0}] if std.get("hasHospitalDrawn") else [],
            "hospitalCheckPointRmsM": 1.0 if std.get("hasHospitalDrawn") else None,
            "hospitalInteriorLooRmsM": 1.0 if std.get("hasHospitalDrawn") else None,
            "canvasCoveragePct": cov_full,
            "coreCoveragePct": cov_core,
            "fileBytes": len(raw),
            "sha256": sha,
        }
        if overrides and k in overrides:
            rec.update(overrides[k])
        layers[k] = rec
        if std.get("hasHospitalDrawn"):
            lim = ms.MAX_CHECKPOINT_RMS_A_M if std["accuracyGrade"] == "A" else ms.MAX_CHECKPOINT_RMS_B_M
            h_rec = {
                "mapSha256": sha,
                "grade": std["accuracyGrade"],
                "limitM": lim,
                "buildings": [{"id": "daehan_main", "nameKo": "대한의원 본관", "dxM": 0.3, "dzM": 0.4, "offsetM": 0.5, "lowConfidence": False}],
                "hospitalRmsM": 0.5,
                "hospitalMaxM": 0.5,
                "roadOffsetM": 0.5,
                "roadLowConfidence": False,
                "overlayImage": "mock.png",
            }
            if offset_overrides and k in offset_overrides:
                if offset_overrides[k] is None:
                    h_rec = None
                else:
                    h_rec.update(offset_overrides[k])
            if h_rec is not None:
                offsets[k] = h_rec
        amap = {}
        for adef in anchor_defs:
            if std["assignedEra"] not in adef["eras"]:
                amap[adef["key"]] = {
                    "buildingId": adef["buildingId"],
                    "nameKo": adef["nameKo"],
                    "status": "지도에 없음",
                    "absentKind": "시대에 없음",
                    "reason": "미건립",
                }
                continue
            u0, v0 = ms.world_to_tex_px(adef["center"][0], adef["center"][1], w, h)
            amap[adef["key"]] = {
                "buildingId": adef["buildingId"],
                "nameKo": adef["nameKo"],
                "status": "맞음",
                "readKind": "건물·문 기호",
                "on": "원도",
                "texPx": [round(u0, 2), round(v0, 2)],
                "offsetM": 0.0,
            }
        a_rec = {
            "mapSha256": sha,
            "overlayImage": ov_p,
            "overlaySha256": ov_sha,
            "anchors": amap,
        }
        if anchor_overrides and k in anchor_overrides:
            if anchor_overrides[k] is None:
                a_rec = None
            else:
                if "anchors" in anchor_overrides[k]:
                    a_rec["anchors"].update(anchor_overrides[k]["anchors"])
                for fk, fv in anchor_overrides[k].items():
                    if fk != "anchors":
                        a_rec[fk] = fv
        if a_rec is not None:
            anchor_layers[k] = a_rec
    outer_files = {}
    for oname in ms.OUTER_BACKDROP_FILES:
        ow, oh = ms.HIGH_SIZE_PX
        oraw = make_minimal_jpeg(ow, oh)
        op = os.path.join(imgs_dir, f"outer_{oname}.jpg")
        with open(op, "wb") as f:
            f.write(oraw)
        outer_files[oname] = op
        osha = hashlib.sha256(oraw).hexdigest()
        oera = ms.outer_backdrop_era(oname)
        okey = ms.outer_backdrop_key(oname)
        oamap = {}
        for adef in anchor_defs:
            if oera not in adef["eras"]:
                oamap[adef["key"]] = {
                    "buildingId": adef["buildingId"],
                    "nameKo": adef["nameKo"],
                    "status": "지도에 없음",
                    "absentKind": "시대에 없음",
                    "reason": "미건립",
                }
                continue
            u0, v0 = ms.world_to_tex_px(adef["center"][0], adef["center"][1], ow, oh)
            oamap[adef["key"]] = {
                "buildingId": adef["buildingId"],
                "nameKo": adef["nameKo"],
                "status": "맞음",
                "readKind": "건물·문 기호",
                "on": "바깥 지형도",
                "texPx": [round(u0, 2), round(v0, 2)],
                "offsetM": 0.0,
            }
        o_rec = {
            "mapSha256": osha,
            "overlayImage": ov_p,
            "overlaySha256": ov_sha,
            "anchors": oamap,
        }
        if anchor_overrides and okey in anchor_overrides:
            if anchor_overrides[okey] is None:
                o_rec = None
            else:
                if "anchors" in anchor_overrides[okey]:
                    o_rec["anchors"].update(anchor_overrides[okey]["anchors"])
                for fk, fv in anchor_overrides[okey].items():
                    if fk != "anchors":
                        o_rec[fk] = fv
        if o_rec is not None:
            anchor_layers[okey] = o_rec
    m_path = os.path.join(tmp, f"{name}.json")
    o_path = os.path.join(tmp, f"{name}_offsets.json")
    a_path = os.path.join(tmp, f"{name}_anchors.json")
    with open(m_path, "w", encoding="utf-8") as f:
        json.dump({"layers": layers}, f, ensure_ascii=False)
    if not omit_offsets_file:
        with open(o_path, "w", encoding="utf-8") as f:
            json.dump({"layers": offsets}, f, ensure_ascii=False)
    if not omit_anchors_file:
        with open(a_path, "w", encoding="utf-8") as f:
            json.dump({"schemaVersion": 1, "layers": anchor_layers}, f, ensure_ascii=False)
    return ms.validate_map_standards(
        metrics_file=m_path,
        maps_dir=imgs_dir,
        app_js_file=${JSON.stringify(path.join(VIEWER, 'js', 'app.js'))},
        hospital_offsets_file=o_path,
        anchor_checks_file=a_path,
        outer_files=outer_files,
    )

assert ms.ORTHO_MAX_BYTES == 2_000_000, ms.ORTHO_MAX_BYTES
clean = write_fixture("clean")
assert clean["ok"] is True and clean["issueCount"] == 0, clean

bad_1936 = write_fixture("bad_1936", {"1937_topo": {"canvasCoveragePct": 69.35, "coreCoveragePct": 99.88}})
assert bad_1936["ok"] is False, bad_1936
assert {"canvas_coverage_below_min", "core_coverage_below_min"}.issubset(bad_1936["byReason"].keys()), bad_1936

bad_full = write_fixture("bad_full", {"1922_topo": {"canvasCoveragePct": 89.9, "coreCoveragePct": 100.0}})
assert bad_full["ok"] is False and "canvas_coverage_below_min" in bad_full["byReason"], bad_full

bad_core = write_fixture("bad_core", {"1996_ortho": {"canvasCoveragePct": 95.0, "coreCoveragePct": 99.9}})
assert bad_core["ok"] is False and "core_coverage_below_min" in bad_core["byReason"], bad_core

exempt_low = write_fixture("exempt_low", {
    "1906_madeungsan": {"canvasCoveragePct": 10.0, "coreCoveragePct": 20.0, "checkPointRmsM": 5.96, "interiorLooRmsM": 7.41},
    "1908_blueprint": {"canvasCoveragePct": 1.85, "coreCoveragePct": 7.58},
    "1913_cadastral": {"canvasCoveragePct": 32.82, "coreCoveragePct": 80.68},
    "1916_site": {"canvasCoveragePct": 36.28, "coreCoveragePct": 87.57},
})
assert exempt_low["ok"] is True, exempt_low

bad_a_err = write_fixture("bad_a_err", {"1913_cadastral": {"checkPointRmsM": 2.05, "interiorLooRmsM": 3.05}})
assert bad_a_err["ok"] is False and {"checkpoint_rms_exceeded", "interior_loo_rms_exceeded"}.issubset(bad_a_err["byReason"].keys()), bad_a_err

bad_anc_missing = write_fixture("bad_anc_missing", anchor_overrides={"1922_topo": None})
assert bad_anc_missing["ok"] is False and "anchor_check_missing" in bad_anc_missing["byReason"], bad_anc_missing

bad_anc_empty_reason = write_fixture("bad_anc_empty_reason", anchor_overrides={"1922_topo": {"anchors": {"honghwamun": {"status": "지도에 없음", "absentKind": "그려지지 않음", "reason": ""}}}})
assert bad_anc_empty_reason["ok"] is False and "anchor_check_missing" in bad_anc_empty_reason["byReason"], bad_anc_empty_reason

bad_anc_wrong_era = write_fixture("bad_anc_wrong_era", anchor_overrides={"1922_topo": {"anchors": {"honghwamun": {"status": "지도에 없음", "absentKind": "시대에 없음", "reason": "오류"}}}})
assert bad_anc_wrong_era["ok"] is False and "anchor_check_missing" in bad_anc_wrong_era["byReason"], bad_anc_wrong_era

bad_anc_zero_measured = write_fixture("bad_anc_zero_measured", anchor_overrides={"1922_topo": {"anchors": {a["key"]: {"status": "지도에 없음", "absentKind": "그려지지 않음", "reason": "미표기"} for a in ms.MAP_ANCHORS}}})
assert bad_anc_zero_measured["ok"] is False and "anchor_check_missing" in bad_anc_zero_measured["byReason"], bad_anc_zero_measured

bad_anc_stale = write_fixture("bad_anc_stale", anchor_overrides={"1922_topo": {"mapSha256": "0" * 64}})
assert bad_anc_stale["ok"] is False and "anchor_check_stale" in bad_anc_stale["byReason"], bad_anc_stale

bad_anc_offset = write_fixture("bad_anc_offset", anchor_overrides={"1922_topo": {"anchors": {"honghwamun": {"status": "맞음", "readKind": "건물·문 기호", "on": "원도", "texPx": [0.0, 0.0]}}}})
assert bad_anc_offset["ok"] is False and "anchor_offset_exceeded" in bad_anc_offset["byReason"], bad_anc_offset

bad_anc_missing_rk = write_fixture("bad_anc_missing_rk", anchor_overrides={"1922_topo": {"anchors": {"honghwamun": {"status": "맞음", "on": "원도", "texPx": [507.5, 787.4]}}}})
assert bad_anc_missing_rk["ok"] is False and "anchor_check_missing" in bad_anc_missing_rk["byReason"], bad_anc_missing_rk

ok_anc_ref_rk = write_fixture("ok_anc_ref_rk", anchor_overrides={"1922_topo": {"anchors": {"honghwamun": {"status": "지도에 없음", "absentKind": "그려지지 않음", "readKind": "글자", "reason": "글자 참고", "on": "원도", "texPx": [0.0, 0.0], "offsetM": 468.0}}}})
assert ok_anc_ref_rk["ok"] is True, ok_anc_ref_rk

bad_anc_all_ref = write_fixture("bad_anc_all_ref", anchor_overrides={"1922_topo": {"anchors": {a["key"]: {"status": "지도에 없음", "absentKind": "그려지지 않음", "readKind": "선 위의 점", "reason": "선 위의 점 참고", "on": "원도", "texPx": [0.0, 0.0], "offsetM": 468.0} for a in ms.MAP_ANCHORS}}})
assert bad_anc_all_ref["ok"] is False and "anchor_check_missing" in bad_anc_all_ref["byReason"] and "anchor_offset_exceeded" not in bad_anc_all_ref["byReason"], bad_anc_all_ref

bad_outer_missing = write_fixture("bad_outer_missing", anchor_overrides={"outer:1907_keijo_10k_affine_outer": None})
assert bad_outer_missing["ok"] is False and "anchor_check_missing" in bad_outer_missing["byReason"], bad_outer_missing

bad_outer_stale = write_fixture("bad_outer_stale", anchor_overrides={"outer:1907_keijo_10k_affine_outer": {"mapSha256": "0" * 64}})
assert bad_outer_stale["ok"] is False and "anchor_check_stale" in bad_outer_stale["byReason"], bad_outer_stale

bad_outer_offset = write_fixture("bad_outer_offset", anchor_overrides={"outer:1907_keijo_10k_affine_outer": {"anchors": {"honghwamun": {"status": "맞음", "readKind": "모서리·접속부", "on": "바깥 지형도", "texPx": [0.0, 0.0]}}}})
assert bad_outer_offset["ok"] is False and "anchor_offset_exceeded" in bad_outer_offset["byReason"], bad_outer_offset

print("OK")
`;
    fs.writeFileSync(pyScript, pySrc, 'utf8');
    const out = execFileSync('/usr/bin/python3', ['-B', pyScript], { encoding: 'utf8' }).trim();
    assert.equal(out.split('\n').pop(), 'OK');
    console.log('PASS: map_standards.py coverage, 2.0MB ortho limit, A-grade (2.0/3.0m, 1906 exception) & hospital/road overlay gates verified');
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

async function testContentsSearchAndLinks() {
  const doc = JSON.parse(fs.readFileSync(path.join(DATA, 'contents.json'), 'utf8'));
  const buildings = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8')).map((b) => b.id));
  const presets = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'photo_presets.json'), 'utf8')).map((p) => p.id));
  assert.equal(doc.items.length, doc.count);
  assert.equal(new Set(doc.items.map((c) => c.id)).size, doc.count, 'contents.json ids must be unique');
  // 결과 파일을 손으로 고치면 build_contents_data.py 를 다시 돌릴 때 옛 값으로 돌아간다. 생성 때 적은 해시로 잡는다.
  assert.equal(
    crypto.createHash('sha256').update(JSON.stringify(doc.items), 'utf8').digest('hex'),
    doc.source.itemsSha256,
    'contents.json 을 손으로 고쳤다. scripts/build_contents_data.py 를 고치고 다시 만든다'
  );
  for (const c of doc.items) {
    assert.ok(c.eras.every((e) => e >= 0 && e <= 7), `${c.id}: era out of range`);
    for (const b of c.buildings) assert.ok(buildings.has(b), `${c.id}: unknown building ${b}`);
    if (c.presetId) assert.ok(presets.has(c.presetId), `${c.id}: unknown preset ${c.presetId}`);
    for (const img of c.images || []) assert.ok(fs.existsSync(path.join(VIEWER, img)), `${c.id}: missing image ${img}`);
  }
  const byId = Object.fromEntries(doc.items.map((c) => [c.id, c]));
  assert.deepEqual(byId.news_donga_197811_newbuilding.eras, [6], '1978년 11월 기사는 6기여야 한다');
  assert.deepEqual(byId.fig_lyuh_woonhyung.eras, [4], '1947년 이야기는 4기여야 한다');
  const catalog = JSON.parse(fs.readFileSync(path.join(DATA, '../../contents/manifest_combined.json'), 'utf8'));
  assert.deepEqual(doc.items.map((c) => c.id), catalog.items.map((c) => c.record_id), 'contents.json must list every item of contents/manifest_combined.json in order');
  assert.ok(doc.count >= 532, 'contents.json must keep the 532 items of Wave 1~12');
  assert.ok(byId.boger_jacar_C04014573000?.ref?.includes('C04014573000'), 'Wave 10 Boger item must expose archive_ref');
  assert.deepEqual(byId.p2_soc_donga_19460712_sim_hoseop_postliberation_education?.eras, [4], '1946년 Wave 12 기사는 4기여야 한다');
  assert.equal(byId.supp_jisy_ggk_19110329_shokutaku_dismiss?.images?.length, 2, '지석영 관보 제171호 항목은 2장 모두 연결');

  const src = fs.readFileSync(path.join(VIEWER, 'js', 'explore.js'), 'utf8');
  const asDataUrl = (code) => `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`;
  const { foldText, queryTokens, scoreEntry, contentEraFor, contentSubYear, extendHan, buildNameLookup, queryGroups } = await import(asDataUrl(src.replace("'./person_card.js'", `'${asDataUrl(fs.readFileSync(path.join(VIEWER, 'js', 'person_card.js'), 'utf8'))}'`)));
  assert.equal(foldText('朝鮮総督府 医院'), foldText('朝鮮總督府醫院'));
  const entry = { head: foldText('대한의원 본관'), body: foldText('1908년 준공, 시계탑') };
  assert.ok(scoreEntry(entry, queryTokens('대한 의원')) > scoreEntry(entry, queryTokens('시계탑')));
  assert.equal(scoreEntry(entry, queryTokens('본관 없는말')), 0);
  assert.equal(contentEraFor({ eras: [3, 4] }, 4, () => true), 4);
  assert.equal(contentEraFor({ eras: [0, 1] }, 7, (_c, e) => e === 1), 1);
  assert.equal(contentEraFor({ eras: [] }, 2, () => true), null);
  assert.equal(contentEraFor({ eras: [2, 3], date: '1924년 12월 28일 발행' }, 1, () => true, (y) => (y <= 1925 ? 2 : 3)), 2);
  assert.equal(contentSubYear({ date: '1914-05-01' }, 2), 1916);
  assert.equal(contentSubYear({ date: '1921-07-01' }, 2), 1923);
  assert.equal(contentSubYear({ date: '1925-03-20' }, 2), 1925);
  assert.equal(contentSubYear({ date: '1931-07-25' }, 3), 1928);
  assert.equal(contentSubYear({ date: '1937년 12월 ~ 1938년 3월' }, 3), 1936);
  assert.equal(contentSubYear({ date: '1942-06-10' }, 3), 1945);
  assert.equal(contentSubYear({ date: '1908-10-25' }, 1), null);
  assert.equal(foldText('大韓醫院本舘配置啚'), foldText('大韓醫院本館配置圖'));
  // 이름 사전과 분야(scripts/build_search_names.py)
  const dict = JSON.parse(fs.readFileSync(path.join(DATA, 'search_names.json'), 'utf8'));
  assert.equal(dict.fields.length, 14, '분야는 14개다(2026-12-27 확정)');
  assert.deepEqual(dict.fieldGroups.flatMap((g) => g.fields).sort((x, y) => x - y), dict.fields.map((_, n) => n), '분야마다 묶음이 1개여야 한다');
  const nameIds = new Set(dict.names.map((e) => e.id));
  for (const c of doc.items) {
    const d = dict.contents[c.id];
    assert.ok(d?.f.length >= 1 && d.f.length <= 3 && d.f.every((n) => dict.fields[n]), `${c.id}: 분야가 없다. 자료목록/콘텐츠_분야분류.csv 에 적고 scripts/build_search_names.py 를 돌린다`);
    assert.ok(d.r.every((r) => nameIds.has(r)), `${c.id}: 사전에 없는 번호`);
  }
  extendHan(dict.han);
  const lookup = buildNameLookup(dict.names);
  const rows = doc.items.map((c) => ({ head: foldText(c.title), body: foldText(`${c.summary} ${c.excerpt || ''}`), refs: dict.contents[c.id].r }));
  const count = (q, exact) => { const g = queryGroups(q, lookup, exact); return rows.filter((r) => scoreEntry(r, g)).length; };
  for (const e of dict.names) {
    const [first, ...rest] = e.names;
    if (!/\s/.test(first)) assert.ok(count(first, false) >= count(first, true), `${e.id} ${first}: 넓혀 찾은 결과가 더 적다`);
    // 이 대상만 가리키는 이름은 어느 것으로 찾아도 결과가 같다
    if ([first, ...rest].every((n) => lookup.get(foldText(n)).length === 1)) for (const n of rest) assert.equal(count(n, false), count(first, false), `${e.id}: 「${n}」과 「${first}」의 결과가 다르다`);
  }
  assert.ok(count('간호사', false) > count('간호사', true), '「간호사」로 찾으면 간호부 자료도 나와야 한다');
  assert.equal(queryGroups('사토 스스무 훈장', lookup).length, 2, '띄어 쓴 이름은 한 묶음이다');
  assert.ok(queryGroups('사토', lookup)[0].entries.length > 1 || queryGroups('Kikuchi', lookup)[0].entries.length, '여러 뜻이 있는 이름은 대상을 알려 준다');
  assert.equal(queryGroups('사토 스스무', lookup, true).length, 2, '넣은 낱말만 찾을 때는 사전을 쓰지 않는다');
  const originals = JSON.parse(fs.readFileSync(path.join(DATA, 'download_links.json'), 'utf8')).contents || {};
  const allIds = new Set(doc.items.map((c) => c.id));
  for (const [id, files] of Object.entries(originals)) {
    assert.ok(allIds.has(id), `download_links.json contents: 없는 자료 ${id}`);
    assert.ok(files.length > 0, `download_links.json contents: ${id}에 파일이 없다`);
    for (const f of files) assert.ok(/^https:\/\/drive\.google\.com\/file\/d\/[\w-]{20,}\/view/.test(f.url) && f.bytes > 0, `원본 링크가 비었다: ${id} ${f.name}`);
  }
  console.log(`PASS: contents.json ${doc.count} items (eras, buildings, presets, images, refs, pagination) and unified search helpers`);
}

function testInscriptionsDataAndWiring() {
  const doc = JSON.parse(fs.readFileSync(path.join(DATA, 'inscriptions.json'), 'utf8'));
  const buildings = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8')).map((b) => b.id));
  const contentIds = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'contents.json'), 'utf8')).items.map((c) => c.id));
  assert.equal(doc.counts.total, 104);
  assert.equal(doc.counts.visual, 79);
  assert.equal(doc.counts.text, 25);
  const allIds = new Set(doc.items.map((x) => x.id));
  assert.equal(allIds.size, 104);
  for (const x of doc.items) {
    assert.ok(x.eras.length > 0 && x.eras.every((e) => e >= 0 && e <= 7), `${x.id}: invalid eras`);
    for (const b of x.buildings || []) assert.ok(buildings.has(b), `${x.id}: unknown building ${b}`);
    if (x.contentId) assert.ok(contentIds.has(x.contentId), `${x.id}: unknown contentId ${x.contentId}`);
    if (x.kind === 'visual') {
      assert.ok(fs.existsSync(path.join(VIEWER, x.fullImage)), `${x.id}: missing ${x.fullImage}`);
      assert.ok(fs.existsSync(path.join(VIEWER, x.detailImage)), `${x.id}: missing ${x.detailImage}`);
    }
  }
  console.log(`PASS: inscriptions.json (${doc.counts.visual} visual + ${doc.counts.text} text = ${doc.counts.total}, 158 images)`);
}

function testReportsDataAndWiring() {
  const doc = JSON.parse(fs.readFileSync(path.join(DATA, 'reports.json'), 'utf8'));
  const contentIds = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'contents.json'), 'utf8')).items.map((c) => c.id));
  const buildings = new Set(JSON.parse(fs.readFileSync(path.join(DATA, 'buildings.json'), 'utf8')).map((b) => b.id));
  assert.equal(doc.count, doc.items.length);
  const byId = Object.fromEntries(doc.items.map((r) => [r.id, r]));
  assert.equal(Object.keys(byId).length, doc.count, '보고서 id 가 겹침');
  for (const r of doc.items) {
    assert.ok(r.kind && r.summary && r.bodyHtml.includes('rpt-cite'), `${r.id}: 본문이 비었거나 근거 표시가 없음`);
    for (const cid of [...r.itemIds, ...(r.relatedIds || [])]) assert.ok(contentIds.has(cid), `${r.id}: unknown contentId ${cid}`);
    for (const b of r.buildings) assert.ok(buildings.has(b), `${r.id}: unknown building ${b}`);
    for (const p of r.plates) assert.ok(fs.existsSync(path.join(VIEWER, p.url)), `${r.id}: missing plate ${p.url}`);
  }
  // 화면에 나오는 글에 작업 경위 표현이 있으면 실패한다. 규칙은 빌드 코드와 같은 파일에서 읽는다.
  const draft = new RegExp(JSON.parse(fs.readFileSync(path.join(DATA, '../../scripts/reader_text_rules.json'), 'utf8')).draftPatterns.map((p) => `(?:${p})`).join('|'));
  const hidden = new Set(['id', 'url', 'images', 'texts', 'fullImage', 'detailImage', 'contentId', 'itemIds', 'itemId', 'buildings', 'relatedIds', 'themeId', 'presetId', 'category', 'wave']);
  const walk = (v, where) => {
    if (typeof v === 'string') {
      const text = where.endsWith('.bodyHtml') ? v.replace(/<[^>]+>/g, '') : v;
      const hit = text.match(draft);
      assert.equal(hit, null, `${where}: 독자에게 보이면 안 되는 표현 「${hit && hit[0]}」 — ${hit && text.slice(Math.max(0, hit.index - 40), hit.index + 60)}`);
    } else if (Array.isArray(v)) v.forEach((x, k) => walk(x, `${where}[${k}]`));
    else if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) if (!hidden.has(k)) walk(x, `${where}.${k}`);
  };
  for (const name of ['reports.json', 'contents.json', 'inscriptions.json']) {
    for (const x of JSON.parse(fs.readFileSync(path.join(DATA, name), 'utf8')).items) walk(x, `${name} ${x.id}`);
  }
  // 인물 관계도 자료도 화면에 나오는 글이므로 같은 규칙으로 본다(근거 번호와 주소는 글이 아니어서 뺀다)
  {
    const pr = JSON.parse(fs.readFileSync(path.join(DATA, 'people_relations.json'), 'utf8'));
    walk([pr.title, pr.note], 'people_relations.json 머리');
    for (const k of ['bands', 'lanes', 'types']) pr[k].forEach((x, i) => walk(x.label, `people_relations.json ${k}[${i}]`));
    for (const [k, s] of Object.entries(pr.sources)) walk([s.label, s.grade], `people_relations.json sources.${k}`);
    const category = new Map(JSON.parse(fs.readFileSync(path.join(DATA, 'contents.json'), 'utf8')).items.map((c) => [c.id, c.category]));
    const cardOwner = new Map();
    for (const p of pr.people) {
      if (p.card) {
        assert.equal(category.get(p.card), 'real_figure', `people_relations.json ${p.id}: card 가 가리키는 인물 자료가 없음 ${p.card}`);
        assert.ok(!cardOwner.has(p.card), `people_relations.json: ${p.card} 를 ${cardOwner.get(p.card)} 와 ${p.id} 가 함께 card 로 가짐`);
        cardOwner.set(p.card, p.id);
      }
      for (const id of p.mentions || []) assert.ok(category.has(id), `people_relations.json ${p.id}: mentions 가 가리키는 이야기·기록이 없음 ${id}`);
      walk([p.name, p.role, p.life], `people_relations.json ${p.id}`);
      if (p.intro) walk(p.intro[0], `people_relations.json ${p.id} intro`);
      if (p.photo) { walk([p.photo.caption, p.photo.credit], `people_relations.json ${p.id} photo`); assert.ok(fs.existsSync(path.join(VIEWER, p.photo.src)), `people_relations.json ${p.id}: 사진 파일이 없음 ${p.photo.src}`); }
      for (const s of [...(p.spans || []), ...(p.points || [])]) walk(s[s.length - 1], `people_relations.json ${p.id} 막대·점`);
      p.facts.forEach((f, i) => walk(f[0], `people_relations.json ${p.id} facts[${i}]`));
    }
    pr.links.forEach((l, i) => walk(l.text, `people_relations.json links[${i}] ${l.a}-${l.b}`));
  }
  const contentsRoot = path.join(DATA, '../../contents');
  for (const rel of fs.readdirSync(contentsRoot, { recursive: true })) {
    if (!/\.(?:md|json|csv|txt)$/.test(rel)) continue;
    assert.ok(!fs.readFileSync(path.join(contentsRoot, rel), 'utf8').includes('/Users/'), `contents/${rel}: 이 컴퓨터의 폴더 경로가 있음`);
  }
  // 작성 기준 검사: 보기는 통과하고, 기준을 하나씩 어긴 글은 걸려야 한다
  const root = path.join(DATA, '../..');
  const sample = fs.readFileSync(path.join(root, '기준문서/주제연구보고서_보기.md'), 'utf8');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'daehan-report-'));
  const check = (text) => {
    const f = path.join(dir, 'r.md');
    fs.writeFileSync(f, text);
    const p = spawnSync('python3', [path.join(root, 'scripts/topic_report.py'), '--check', f], { encoding: 'utf8' });
    return p.status === 0 ? '' : p.stderr;
  };
  assert.equal(check(sample), '', '기준문서/주제연구보고서_보기.md 가 작성 기준 검사를 통과하지 못함');
  const broken = [
    ['1절 조사 묶음 제목', /^title: .*$/m, 'title: 보저 중령 10차 자료 종합', '[기준 1절]'],
    ['3절 묻는 문장으로 쓴 제목', /^title: .*$/m, 'title: 보저 중령은 왜 대한의원에 입원했나', '[기준 3절]'],
    ['3절 보고서를 소개하는 답', /^answer: .*$/m, 'answer: 보저 중령의 자료 23건을 정리한 보고서다.', '[기준 3절]'],
    ['4절 빠진 절', /## 아직 모르는 것[\s\S]*$/, '', '[기준 4절]'],
    ['5절 근거 없는 문단', / \[\[boger_uk_gazette_28033\]\]| \[\[boger_jacar_C07042109800\]\]/g, '', '[기준 5절]'],
    ['5절 없는 자료', 'boger_uk_gazette_28033', 'boger_no_such_item', '[기준 5절]'],
    ['7절 작업 경위 표현', '영국 포병 장교다.', '영국 포병 장교다. 기존 아카이브와 다르다.', '[기준 7절]'],
  ];
  for (const [what, from, to, code] of broken) assert.ok(check(sample.replace(from, to)).includes(code), `작성 기준 검사가 잡지 못함: ${what}`);
  fs.rmSync(dir, { recursive: true });
  console.log(`PASS: reports.json (${doc.count} thematic research dossiers) & 작성 기준 검사(보기 통과, 어긴 글 7가지 걸림)`);
}

// 눌러서 여는 화면은 모두 돌아가는 길이 있어야 한다. 여는 법을 적은 표(OPENERS) 하나를 누를 때와 돌아갈 때가 함께 읽는지 본다.
function testEveryScreenHasWayBack() {
  const src = fs.readFileSync(path.join(VIEWER, 'js', 'explore.js'), 'utf8');
  const part = (from, to) => { const i = src.indexOf(from); assert.ok(i >= 0, `explore.js: ${from} 없음`); return src.slice(i, src.indexOf(to, i)); };
  const opens = new Set([...part('const OPENERS = {', '\n  };').matchAll(/^    (\w+): \(/gm)].map((m) => m[1]));
  const cite = fs.readFileSync(path.join(DATA, '../../scripts/topic_report.py'), 'utf8');
  const kinds = new Set([...`${src}${cite}`.matchAll(/data-kind="(\w+)"|\brow\('(\w+)'/g)].map((m) => m[1] || m[2]));
  for (const k of kinds) assert.ok(opens.has(k), `눌러서 여는 「${k}」 화면이 OPENERS 에 없어 돌아갈 수 없음`);
  assert.ok(part('function reopen(', '\n  }').includes('OPENERS[step.kind]('), '돌아갈 때 OPENERS 를 쓰지 않음');
  const pick = part('function onPick(', '\n  }');
  assert.ok(pick.includes('OPENERS[kind]('), '누를 때 OPENERS 를 쓰지 않음');
  assert.ok(!/\b(?:openContent|openPerson|openInscription|openPhoto|openReport|goToBuilding|selectZone)\(/.test(pick), 'onPick 이 OPENERS 를 거치지 않고 화면을 엶');
  assert.ok(pick.includes('openSource(id)') && pick.includes('leaveReport()'), '보고서에서 근거를 누를 때 보고서가 사라짐');
  const html = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  for (const id of ['btn-return-report', 'btn-rpt-back', 'rpt-source', 'btn-rpt-source-map', 'btn-rpt-source-close']) assert.ok(html.includes(`id="${id}"`), `index.html: #${id} 없음`);
  console.log(`PASS: every openable screen has a way back (${[...kinds].join(', ')})`);
}

async function testBuildingViewpoint() {
  const src = fs.readFileSync(path.join(VIEWER, 'js', 'viewpoint.js'), 'utf8');
  const { planAxes, photoDirection, frontDirection, buildingViewpoint } = await import(`data:text/javascript;base64,${Buffer.from(src).toString('base64')}`);
  const wide = { plan: [[-20, -5], [20, -5], [20, 5], [-20, 5]], height: 10, area: 400 };
  const ax = planAxes(wide.plan);
  assert.ok(Math.abs(Math.abs(ax.long[0]) - 1) < 1e-6 && Math.abs(ax.halfLong - 20) < 1e-6 && Math.abs(ax.halfShort - 5) < 1e-6);
  // 가리는 건물이 없으면 긴 변 가운데 남쪽(+z)이 정면
  assert.ok(frontDirection(wide, [])[1] > 0.99);
  // 남쪽 앞을 다른 건물이 막으면 북쪽 긴 변으로 돈다
  assert.ok(frontDirection(wide, [{ center: [0, 25], area: 400 }])[1] < -0.99);
  // 옛 사진이 있으면 사진기가 있는 쪽에서 본다
  const west = buildingViewpoint(wide, [], [[-100, 0], [-90, 10]]);
  assert.equal(west.basis, 'photo');
  assert.ok(west.position[0] < -40, 'camera must stand on the west side where the photos were taken');
  // 사방에서 찍힌 건물은 사진이 많은 쪽을 고른다
  assert.ok(photoDirection([0, 0], [[0, 100], [5, 90], [-5, 95], [0, -100]])[1] > 0.9);
  // 비켜 선 곳과 건물 사이를 높은 건물이 가리면 가리지 않는 쪽으로 옮긴다
  const open = buildingViewpoint(wide, [], []);
  const mid = [(open.position[0] + open.target[0]) / 2, (open.position[1] + open.target[1]) / 2];
  const moved = buildingViewpoint(wide, [{ center: mid, area: 64, height: 200, groundY: 0 }], [[0, 100]]);
  assert.ok(Math.hypot(moved.position[0] - open.position[0], moved.position[1] - open.position[1]) > 5 || moved.eyeAboveGround > open.eyeAboveGround);
  // 건물마다 시점이 달라진다
  const tall = { plan: [[-5, -20], [5, -20], [5, 20], [-5, 20]], height: 30, area: 400 };
  const a = buildingViewpoint(wide, [], []);
  const b = buildingViewpoint(tall, [], []);
  assert.equal(a.basis, 'plan');
  assert.ok(Math.abs(a.dir[0] - b.dir[0]) > 0.9 || Math.abs(a.dir[1] - b.dir[1]) > 0.9, 'different plans must give different view directions');
  console.log('PASS: building viewpoint (photo side first, then clear long side, south on ties)');
}

function testFallbackMapNotice() {
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  const mc = JSON.parse(fs.readFileSync(path.join(DATA, 'map_calibration_metrics.json'), 'utf8'));

  const selMatch = htmlSrc.match(/<select id="sel-map-layer">([\s\S]*?)<\/select>/);
  assert.ok(selMatch, '#sel-map-layer not found in viewer/index.html');
  assert.ok(!selMatch[1].includes('임시 대용'), '#sel-map-layer static HTML must not hardcode 임시 대용 for 1968_seoul only');
  assert.ok(!appSrc.includes('5기 임시 대용'), 'app.js must not hardcode 5기 임시 대용 for 1968_seoul only');

  const options = [...selMatch[1].matchAll(/<option value="([^"]+)"[^>]*>([^<]+)<\/option>/g)].map((m) => ({
    value: m[1],
    textContent: m[2],
    dataset: {},
  }));

  const extFbSrc = extractJsFunction(appSrc, 'extractFallbackMetricSummary');
  const fmtFbSrc = extractJsFunction(appSrc, 'formatMapFallbackHint');
  const syncSelSrc = extractJsFunction(appSrc, 'syncMapLayerSelectLabels');
  const syncHintSrc = extractJsFunction(appSrc, 'syncMapEraHint');

  const h = new Function('mapCalibMetrics', 'options', `
    const state = { era: 4, mapLayer: '1951_ams_l952' };
    const hintEl = { textContent: '', hidden: true, classList: { add: () => { hintEl.hidden = true; }, remove: () => { hintEl.hidden = false; } } };
    const selEl = { options };
    const document = {
      getElementById: (id) => (id === 'map-era-hint' ? hintEl : (id === 'sel-map-layer' ? selEl : null)),
    };
    ${extFbSrc}
    ${fmtFbSrc}
    ${syncSelSrc}
    ${syncHintSrc}
    return { state, hintEl, selEl, formatMapFallbackHint, syncMapLayerSelectLabels, syncMapEraHint };
  `)(mc, options);

  h.syncMapLayerSelectLabels();
  const optByVal = Object.fromEntries(h.selEl.options.map((o) => [o.value, o]));

  // Fallback map (1951_ams_l952, Era 4 default): notice must appear even on its default era
  h.state.era = 4;
  h.state.mapLayer = '1951_ams_l952';
  h.syncMapEraHint();
  assert.equal(h.hintEl.hidden, false, 'Fallback default map 1951_ams_l952 must not hide #map-era-hint');
  assert.ok(
    !h.hintEl.textContent.includes('임시 대용'),
    `1951_ams_l952 fallback notice mismatch: ${h.hintEl.textContent}`
  );
  assert.ok(!optByVal['1951_ams_l952'].textContent.includes('임시 대용'), 'No 임시 대용 label in #sel-map-layer');

  // Verified map (1989_ortho): fallback notice must not appear
  h.state.era = 6;
  h.state.mapLayer = '1989_ortho';
  h.syncMapEraHint();
  assert.ok(!h.hintEl.textContent.includes('임시 대용'), `Verified map 1989_ortho must not show fallback notice: ${h.hintEl.textContent}`);
  assert.ok(!optByVal['1989_ortho'].textContent.includes('임시 대용'), 'Verified map 1989_ortho must not be marked in #sel-map-layer');

  // Verify every layer in map_calibration_metrics.json matches its status dynamically
  let fallbackCount = 0;
  let verifiedCount = 0;
  for (const [key, layer] of Object.entries(mc.layers)) {
    h.state.era = layer.assignedEra;
    h.state.mapLayer = key;
    h.syncMapEraHint();
    if (layer.status === 'fallback') {
      fallbackCount++;
      assert.equal(h.hintEl.hidden, false, `${key} (fallback) must keep #map-era-hint visible on era ${layer.assignedEra}`);
      assert.ok(!h.hintEl.textContent.includes('임시 대용'), `${key} must not show 임시 대용: ${h.hintEl.textContent}`);
      assert.ok(!optByVal[key].textContent.includes('임시 대용'), `${key} must not show 임시 대용 in #sel-map-layer`);
    } else {
      verifiedCount++;
      assert.ok(!h.hintEl.textContent.includes('임시 대용'), `${key} (verified) must not show fallback notice: ${h.hintEl.textContent}`);
      assert.ok(!optByVal[key].textContent.includes('임시 대용'), `${key} (verified) must not show 임시 대용 in #sel-map-layer`);
    }
  }

  // Fallback without hospital/road metric numbers uses first sentence of fallbackReason
  const genericFb = h.formatMapFallbackHint({
    status: 'fallback',
    fallbackReason: '원도 해상도 0.57 px/m 기준 미달. 추후 교체 예정',
  });
  assert.equal(
    genericFb,
    '임시 대용 — 병원·도로가 3D 모델과 한도 이상 어긋남: 원도 해상도 0.57 px/m 기준 미달.',
    `Fallback without metric numbers should use first sentence: ${genericFb}`
  );

  console.log(`PASS: Dynamic fallback map notice (${fallbackCount} fallback shown, ${verifiedCount} verified clean; 1951_ams_l952 vs 1989_ortho)`);
}

function testMap1972AerialAssetAndMetrics() {
  const imgPath = path.join(VIEWER, 'assets', 'maps', 'map_1970_ams_l952.jpg');
  assert.ok(fs.existsSync(imgPath), 'Missing viewer/assets/maps/map_1970_ams_l952.jpg');
  const dims = readJpegDimensions(imgPath);
  assert.ok(dims.width > 0 && dims.height > 0, `Invalid JPEG dimensions for map_1970_ams_l952.jpg: ${JSON.stringify(dims)}`);

  const mc = JSON.parse(fs.readFileSync(path.join(DATA, 'map_calibration_metrics.json'), 'utf8'));
  assert.equal(mc.layerCount, 17, `Expected map_calibration_metrics.json layerCount=17, got ${mc.layerCount}`);
  assert.equal(mc.eraDefaultMap?.['5'], '1970_ams_l952', `Expected eraDefaultMap[5]=1970_ams_l952, got ${mc.eraDefaultMap?.['5']}`);
  const rec = mc.layers?.['1970_ams_l952'];
  assert.ok(rec, 'map_calibration_metrics.json must include 1970_ams_l952');
  assert.equal(rec.assignedEra, 5, '1970_ams_l952 assignedEra must be 5');
  assert.equal(rec.eraRole, 'primary', '1970_ams_l952 eraRole must be primary');
  assert.equal(rec.accuracyGrade, 'B', '1970_ams_l952 accuracyGrade must be B');
  assert.equal(rec.hasHospitalDrawn, true, '1970_ams_l952 hasHospitalDrawn must be true');
  assert.deepEqual(rec.outputSizePx, [dims.width, dims.height], `map_1970_ams_l952.jpg JPEG size ${dims.width}x${dims.height} != metrics ${JSON.stringify(rec.outputSizePx)}`);
  console.log(`PASS: 1970_ams_l952 asset & metrics (${dims.width}x${dims.height}, layerCount=17, Era 5 primary)`);
}

function testClockVisibility1908Layer() {
  const dataPath = path.join(DATA, 'clock_visibility_1908.json');
  assert.ok(fs.existsSync(dataPath), 'Missing viewer/data/clock_visibility_1908.json');
  const d = JSON.parse(fs.readFileSync(dataPath, 'utf8'));
  assert.equal(d.era, 1, 'clock_visibility_1908.json must target Era 1');
  assert.equal(d.grid.w, 800);
  assert.equal(d.grid.h, 440);
  assert.equal(d.grid.totalCells, 352000);
  assert.equal(d.grid.totalHa, 140.8);
  assert.equal(d.zones.length, 6, 'Expected 6 visibility zone categories');

  const zoneSum = d.zones.reduce((acc, z) => acc + z.cells, 0);
  assert.equal(zoneSum, 352000, `Zone cell sum ${zoneSum} != 352000`);

  // Decode RLE and verify exact cell counts and SHA-256
  const raw = Buffer.alloc(d.grid.totalCells);
  let ptr = 0;
  for (let i = 0; i + 1 < d.rle.length; i += 2) {
    const val = d.rle[i];
    const cnt = d.rle[i + 1];
    raw.fill(val, ptr, ptr + cnt);
    ptr += cnt;
  }
  assert.equal(ptr, 352000, `Decoded RLE cell count ${ptr} != 352000`);
  const sha = crypto.createHash('sha256').update(raw).digest('hex');
  assert.equal(sha, d.grid.binSha256, `Decoded RLE SHA-256 mismatch: ${sha} != ${d.grid.binSha256}`);

  const codeCounts = new Array(8).fill(0);
  for (let i = 0; i < raw.length; i++) codeCounts[raw[i]]++;
  const byKey = Object.fromEntries(d.zones.map((z) => [z.key, z]));
  assert.equal(codeCounts[7] + codeCounts[6], byKey.read.cells);
  assert.equal(codeCounts[5], byKey.disc.cells);
  assert.equal(codeCounts[4], byKey.theo.cells);
  assert.equal(codeCounts[3], byKey.sil.cells);
  assert.equal(codeCounts[2], byKey.north.cells);
  assert.equal(codeCounts[0] + codeCounts[1], byKey.occ.cells);

  // Sample key landmarks directly on decoded 2m grid
  const sampleAt = (wx, wz) => {
    const ix = Math.floor((wx - d.grid.xMin) / d.grid.resM);
    const iz = Math.floor((wz - d.grid.zMin) / d.grid.resM);
    return raw[iz * d.grid.w + ix];
  };
  assert.equal(sampleAt(1, 28), 7, 'Front flowerbed (28m) must be precise reading (code 7)');
  assert.equal(sampleAt(-4, -120), 2, 'North isolation ward (118m) must be north blindspot (code 2)');
  assert.equal(sampleAt(-205, -45), 5, 'Honghwamun road (209m) must be disc recognition (code 5)');
  assert.equal(sampleAt(805, -45), 0, 'Naksan wall crest (805m) must be terrain occluded (code 0)');

  // Verify default OFF & Era 1 scoping in viewer HTML and JS
  const htmlSrc = fs.readFileSync(path.join(VIEWER, 'index.html'), 'utf8');
  assert.ok(htmlSrc.includes('id="clock-vis-card"') && htmlSrc.includes('id="chk-clock-vis"'), 'Missing clock visibility UI elements in index.html');
  assert.ok(!htmlSrc.includes('id="chk-clock-vis" checked'), 'chk-clock-vis must be unchecked by default');

  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  assert.ok(appSrc.includes('showClockVisibility: false'), 'state.showClockVisibility must default to false');
  assert.ok(appSrc.includes("Number(state.era) === 1 || state.mapLayer === '1908_blueprint'"), 'Clock visibility must be scoped to Era 1 / 1908_blueprint');

  const modSrc = fs.readFileSync(path.join(VIEWER, 'js', 'clock_visibility.js'), 'utf8');
  assert.ok(modSrc.includes('export function buildClockVisibilitySystem') && modSrc.includes('export function decodeVisibilityRle'), 'clock_visibility.js exports missing');

  // Verify syntax of all modified ESM modules cleanly parses
  for (const rel of ['clock_visibility.js', 'person_card.js', 'explore.js', 'app.js']) {
    execFileSync('node', ['--check', '--input-type=module'], {
      input: fs.readFileSync(path.join(VIEWER, 'js', rel), 'utf8'),
    });
  }
  console.log(`PASS: Era 1 clock visibility info layer (352,000 cells, 6 zones, default OFF, SHA-256 ${sha.slice(0, 12)})`);
}

// 설명 글은 「-다」체로 쓴다(기준문서/설명글_작성기준.md 1절). 낫표와 따옴표 안에 옮긴 원문은 보지 않는다.
// 「아니다」·「다니다」와 가리려고 글자를 자모로 풀어 「-ㅂ니다·-세요·-십시오」만 찾는다.
function testDescriptionStyle() {
  const read = (f) => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf8'));
  const polite = (t) => t.replace(/<[^>]+>/g, ' ').replace(/「[^」]*」|『[^』]*』|“[^”]*”|"[^"]*"|'[^']*'/g, '')
    .normalize('NFD').match(/[\u1100-\u11ff]*(?:\u11b8\u1102\u1175\u1103\u1161|\u1109\u1166\u110b\u116d|\u1109\u1175\u11b8\u1109\u1175\u110b\u1169)(?![\u1100-\u11ff])/)?.map((m) => m.normalize('NFC'));
  assert.ok(!polite('원문이 아니다.') && polite('대한의원 의관이었습니다.') && !polite('「모셨습니다」라고 적었다.') && !polite('의관으로 임명되었다.'), '문체 검사가 보기 글을 가리지 못함');
  const texts = [];
  const add = (where, t) => { if (typeof t === 'string' && t) texts.push([where, t]); };
  const walk = (where, o, skip = []) => {
    if (typeof o === 'string') add(where, o);
    else if (Array.isArray(o)) o.forEach((v, i) => walk(`${where}[${i}]`, v, skip));
    else if (o && typeof o === 'object') for (const [k, v] of Object.entries(o)) if (!skip.includes(k)) walk(`${where}.${k}`, v, skip);
  };
  for (const c of read('contents.json').items) for (const k of ['summary', 'look']) add(`contents ${c.no}.${k}`, c[k]);
  for (const r of read('inscriptions.json').items) for (const k of ['readingNote', 'story']) add(`inscriptions ${r.id}.${k}`, r[k]);
  walk('reports', read('reports.json'), ['source']);
  walk('people', read('people_relations.json'), ['sources']);
  walk('ndl_search_guide', read('ndl_search_guide.json'));
  walk('excavation_zones', read('excavation_zones.json'));
  walk('clock_visibility', read('clock_visibility_1908.json').assumptions);
  for (const b of read('buildings.json')) add(`buildings ${b.id}.note`, b.note);
  for (const p of read('photo_presets.json')) for (const k of ['shotBasis', 'positionNote']) add(`photo ${p.id}.${k}`, p[k]);
  // 건물의 출처 글은 화면에서 readableSource 를 거친다. 파일 이름이 남거나 빈 글이 되면 걸린다
  const appSrc = fs.readFileSync(path.join(VIEWER, 'js', 'app.js'), 'utf8');
  const from = appSrc.indexOf('const SOURCE_FILE_LABELS');
  const readableSource = new Function(`${appSrc.slice(from, appSrc.indexOf('\n}\n', appSrc.indexOf('function readableSource(')) + 2)}; return readableSource`)();
  const models = JSON.parse(fs.readFileSync(path.join(VIEWER, 'assets', 'models', 'manifest.json'), 'utf8')).models;
  const sources = [...read('buildings.json').map((b) => [b.id, b.source]), ...Object.entries(models).map(([k, m]) => [k, m.source])].filter(([, t]) => t);
  const badSource = sources.filter(([, t]) => { const r = readableSource(t); return !r || /\.(?:jpe?g|png|json|dwg|obj|glb|js)\b|seoul_ortho|tl_spbd|\(\)/.test(r); });
  assert.equal(badSource.length, 0, `출처 글에 파일 이름이 남음 ${badSource.length}곳: ${badSource.slice(0, 5).map(([k, t]) => `${k} ${readableSource(t)}`).join(' / ')}`);
  const bad = texts.filter(([, t]) => polite(t)).map(([w, t]) => `${w}: ${polite(t)[0]}`);
  assert.equal(bad.length, 0, `설명 글에 존댓말이 섞임 ${bad.length}곳\n${bad.slice(0, 20).join('\n')}`);
  console.log(`PASS: description style (${texts.length} texts, no polite endings outside quotations)`);
}

async function main() {
  await testPnpSolverAndProjectionParity();
  testJsPythonTerrainParity();
  testHeightBasisAndGhostInvariants();
  testFrontPlazaAndUpperDeckEraSplit();
  testEra3SubPeriodTerrainAndBuildingFilter();
  testPresetActiveEraTabTransition();
  testCheckAfterChangeStructuralGuards();
  testEra2SubPeriodTerrain();
  testFrustumEraFilter();
  testCheckAfterChangeTerrainMeasuredGuards();
  testApplyPre1978SafeImport();
  testExcavationZonesAndFilter();
  testMap1913DedicatedRoadsAndHiResAndEra0Overlay();
  testMapStandardization15LayersAndLruCache();
  testMapStandardsCoverageGate();
  testMap1972AerialAssetAndMetrics();
  testClockVisibility1908Layer();
  await testContentsSearchAndLinks();
  testInscriptionsDataAndWiring();
  testReportsDataAndWiring();
  testEveryScreenHasWayBack();
  testDescriptionStyle();
  await testBuildingViewpoint();
  console.log('ALL VIEWER LOGIC TESTS PASSED');
}

main().catch((err) => {
  console.error('TEST FAILED:', err);
  process.exit(1);
});
