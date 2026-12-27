#!/usr/bin/env node
/**
 * 원거리 원근 시점(거리 1350m 이상)에서 WebGL Z-fighting(깊이 버퍼 충돌 깜빡임)을 자동 검출한다.
 *
 * 2가지 검사를 함께 수행한다:
 *   1) 깊이 위상 섭동(depthPhaseDiffPx): 카메라 위치·주시점·화각은 0.000px 그대로 두고
 *      (near, far)만 미세 변경(×1.05, ×1.02)한 연속 2프레임 비교.
 *      투영 화면 좌표(X, Y)는 비트 단위로 동일하므로 일반 윤곽선·서브픽셀 모아레는 0px이고,
 *      깊이 버퍼 정밀도 부족이나 공면 겹침(Z-fighting)이 있는 픽셀만 반응한다.
 *   2) 미세 시점 이동 패치 깜빡임(patchDiffPx): 카메라를 시선 방향으로 0.05m 이동한 2프레임에서
 *      1px 윤곽선 앨리어싱을 제외한 3×3 연속 면(옥상·벽체 내부) 뒤집힘 픽셀을 센다.
 *
 * 쓰는 법:
 *   node scripts/qa_zfighting.mjs
 *   node scripts/qa_zfighting.mjs --save-dir /tmp/zf_qa --max-depth-px 15 --max-patch-px 25
 */
import { createRequire } from 'module';
import fs from 'fs';
import path from 'path';

const require = createRequire(import.meta.url);
const { chromium } = require('/opt/homebrew/lib/node_modules/playwright');

const argv = process.argv.slice(2);
function getArg(name, defVal) {
  const i = argv.indexOf(name);
  return i >= 0 && i + 1 < argv.length ? argv[i + 1] : defVal;
}

const URL = getArg('--url', 'http://127.0.0.1:8765/viewer/');
const SAVE_DIR = getArg('--save-dir', '');
const MAX_DEPTH_PX = Number(getArg('--max-depth-px', '15'));
const MAX_PATCH_PX = Number(getArg('--max-patch-px', '25'));
const RGB_THRESH = Number(getArg('--rgb-thresh', '45'));

if (SAVE_DIR) fs.mkdirSync(SAVE_DIR, { recursive: true });

const CASES = [
  {
    name: 'era6_far1357',
    era: 6,
    pos: [-105.9, 1382.8, 401.5],
    tgt: [-62.1, 60.0, -42.6],
    fov: 38,
    roi: { x: 560, y: 120, w: 620, h: 520 },
  },
  {
    name: 'era7_far1357',
    era: 7,
    pos: [-105.9, 1382.8, 401.5],
    tgt: [-62.1, 60.0, -42.6],
    fov: 38,
    roi: { x: 560, y: 120, w: 620, h: 520 },
  },
  {
    name: 'era6_oblique1050',
    era: 6,
    pos: [85.0, 680.0, 740.0],
    tgt: [15.0, 60.0, -100.0],
    fov: 38,
    roi: { x: 420, y: 120, w: 760, h: 540 },
  },
  {
    name: 'era5_far1357',
    era: 5,
    pos: [-105.9, 1382.8, 401.5],
    tgt: [-62.1, 60.0, -42.6],
    fov: 38,
    roi: { x: 560, y: 120, w: 620, h: 520 },
  },
];

const browser = await chromium.launch({
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  headless: true,
  args: ['--use-gl=angle', '--use-angle=metal', '--enable-webgl', '--ignore-gpu-blocklist', '--window-size=1600,900'],
});

const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
const pageErrors = [];
page.on('pageerror', (e) => pageErrors.push(String(e)));

await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
await page.waitForFunction(() => Boolean(window.__APP__ && window.__APP__.buildingsSys), null, { timeout: 60000 });
await page.waitForTimeout(1600);

await page.evaluate(() => {
  const app = window.__APP__;
  app.clearPhotoOverlay?.(true);
  for (const id of ['chk-labels', 'chk-frustums', 'chk-ghost']) {
    const el = document.getElementById(id);
    if (el && el.checked) {
      el.checked = false;
      el.dispatchEvent(new Event('change'));
    }
  }
  for (const sel of ['#panel-left', '#panel-right', '#topbar', '#bottom-hud', '#loading-overlay']) {
    const el = document.querySelector(sel);
    if (el) el.style.display = 'none';
  }
  app.controls.enableDamping = false;
});

async function compareFrames(bufA, bufB, w, h, rgbThresh) {
  return page.evaluate(async ({ b64A, b64B, w, h, rgbThresh }) => {
    async function loadPixels(b64) {
      const img = new Image();
      img.src = 'data:image/png;base64,' + b64;
      await img.decode();
      const c = document.createElement('canvas');
      c.width = w; c.height = h;
      const ctx = c.getContext('2d');
      ctx.drawImage(img, 0, 0);
      return ctx.getImageData(0, 0, w, h).data;
    }
    const pA = await loadPixels(b64A);
    const pB = await loadPixels(b64B);
    const mask = new Uint8Array(w * h);
    let diffPx = 0;
    let strongDiffPx = 0;
    let maxL1 = 0;
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const idx = y * w + x;
        const o = idx * 4;
        const l1 = Math.abs(pA[o] - pB[o]) + Math.abs(pA[o + 1] - pB[o + 1]) + Math.abs(pA[o + 2] - pB[o + 2]);
        if (l1 > rgbThresh) {
          diffPx += 1;
          mask[idx] = 1;
        }
        if (l1 > rgbThresh * 2) strongDiffPx += 1;
        if (l1 > maxL1) maxL1 = l1;
      }
    }
    // 3x3 interior patch count: pixel + at least 6 of its 8 neighbors also flipped (excludes 1px edge aliasing)
    let patchPx = 0;
    for (let y = 1; y < h - 1; y++) {
      for (let x = 1; x < w - 1; x++) {
        const idx = y * w + x;
        if (!mask[idx]) continue;
        let nb = 0;
        for (let dy = -1; dy <= 1; dy++) {
          for (let dx = -1; dx <= 1; dx++) {
            if (dx === 0 && dy === 0) continue;
            nb += mask[(y + dy) * w + (x + dx)];
          }
        }
        if (nb >= 6) patchPx += 1;
      }
    }
    return { totalPx: w * h, diffPx, strongDiffPx, patchPx, maxL1 };
  }, {
    b64A: bufA.toString('base64'),
    b64B: bufB.toString('base64'),
    w,
    h,
    rgbThresh,
  });
}

const results = [];

for (const tc of CASES) {
  const dx = tc.tgt[0] - tc.pos[0];
  const dy = tc.tgt[1] - tc.pos[1];
  const dz = tc.tgt[2] - tc.pos[2];
  const dist = Math.hypot(dx, dy, dz);
  const ux = dx / dist, uy = dy / dist, uz = dz / dist;

  // Frame A: base camera
  const camInfoA = await page.evaluate(async ({ era, pos, tgt, fov }) => {
    const app = window.__APP__;
    app.state.customOrthoLocked = false;
    app.setEra(era);
    await app.ensureEraModelsLoaded?.(era);
    app.camera.fov = fov;
    app.camera.position.set(pos[0], pos[1], pos[2]);
    app.controls.target.set(tgt[0], tgt[1], tgt[2]);
    app.controls.update();
    app.camera.updateProjectionMatrix();
    app.camera.updateMatrixWorld(true);
    return {
      near: app.camera.near,
      far: app.camera.far,
      logDepth: Boolean(app.renderer?.capabilities?.logarithmicDepthBuffer),
    };
  }, tc);
  await page.evaluate((e) => window.__APP__.ensureEraModelsLoaded?.(e), tc.era);
  await page.waitForTimeout(380);
  // Read actual settled near/far after animate() adaptive update
  const settled = await page.evaluate(() => {
    const app = window.__APP__;
    return { near: app.camera.near, far: app.camera.far, logDepth: Boolean(app.renderer?.capabilities?.logarithmicDepthBuffer) };
  });
  const bufA = await page.screenshot({ clip: { x: tc.roi.x, y: tc.roi.y, width: tc.roi.w, height: tc.roi.h } });

  // Frame B1: pure depth-phase perturbation (lock ortho-flag temporarily so animate() doesn't reset near)
  await page.evaluate(({ near, far }) => {
    const app = window.__APP__;
    app.state.customOrthoLocked = true;
    app.camera.near = near * 1.05;
    app.camera.far = far * 1.02;
    app.camera.updateProjectionMatrix();
  }, settled);
  await page.waitForTimeout(220);
  const bufB1 = await page.screenshot({ clip: { x: tc.roi.x, y: tc.roi.y, width: tc.roi.w, height: tc.roi.h } });

  // Frame B2: tiny 0.05m ray nudge with restored (near, far)
  const posB2 = [tc.pos[0] + ux * 0.05, tc.pos[1] + uy * 0.05, tc.pos[2] + uz * 0.05];
  await page.evaluate(({ pos, tgt, near, far }) => {
    const app = window.__APP__;
    app.state.customOrthoLocked = false;
    app.camera.near = near;
    app.camera.far = far;
    app.camera.position.set(pos[0], pos[1], pos[2]);
    app.controls.target.set(tgt[0], tgt[1], tgt[2]);
    app.controls.update();
    app.camera.updateProjectionMatrix();
    app.camera.updateMatrixWorld(true);
  }, { pos: posB2, tgt: tc.tgt, near: settled.near, far: settled.far });
  await page.waitForTimeout(220);
  const bufB2 = await page.screenshot({ clip: { x: tc.roi.x, y: tc.roi.y, width: tc.roi.w, height: tc.roi.h } });

  const depthPhase = await compareFrames(bufA, bufB1, tc.roi.w, tc.roi.h, RGB_THRESH);
  const rayNudge = await compareFrames(bufA, bufB2, tc.roi.w, tc.roi.h, RGB_THRESH);

  if (SAVE_DIR) {
    fs.writeFileSync(path.join(SAVE_DIR, `${tc.name}_A.png`), bufA);
    fs.writeFileSync(path.join(SAVE_DIR, `${tc.name}_B1_depthPhase.png`), bufB1);
    fs.writeFileSync(path.join(SAVE_DIR, `${tc.name}_B2_rayNudge.png`), bufB2);
  }

  const ok = depthPhase.diffPx <= MAX_DEPTH_PX && rayNudge.patchPx <= MAX_PATCH_PX;
  results.push({
    name: tc.name,
    era: tc.era,
    distM: Math.round(dist * 10) / 10,
    near: settled.near,
    far: settled.far,
    logDepth: settled.logDepth,
    depthPhaseDiffPx: depthPhase.diffPx,
    depthPhaseMaxL1: depthPhase.maxL1,
    rayNudgePatchPx: rayNudge.patchPx,
    rayNudgeRawEdgePx: rayNudge.diffPx,
    ok,
  });
}

const allOk = pageErrors.length === 0 && results.every((r) => r.ok);
console.log(JSON.stringify({
  zfightCheck: allOk ? 'OK' : 'FAIL',
  maxDepthPxAllowed: MAX_DEPTH_PX,
  maxPatchPxAllowed: MAX_PATCH_PX,
  rgbThresh: RGB_THRESH,
  pageErrors,
  cases: results,
}, null, 2));

setTimeout(() => process.exit(allOk ? 0 : 1), 800);
await browser.close();
process.exit(allOk ? 0 : 1);
