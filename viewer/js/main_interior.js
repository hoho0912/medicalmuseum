import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';

// 1기(1908) 대한의원 본관 1·2층 건축 단면 절개(Cutaway) 내부 뷰어 모듈
// 좌표 규약: 데이터 로컬 (x=동, y=북, z=높이) -> Three.js 로컬 (x, z, -y)

const EXPLODE_LIFT_M = 5.4;

const SHARED_TEX_BASE = './assets/textures/';
const BRICK_TILE_M = 1.35;       // build_daehan_main.py Daehan_02_Main_Walls_Windows 실측 타일 스케일
const PLINTH_BRICK_TILE_M = 1.25;
const GRANITE_TILE_M = 1.80;
const PLASTER_TILE_M = 2.00;

function loadSharedPbrTexture(loader, filename, isColor = true) {
  const tex = loader.load(`${SHARED_TEX_BASE}${filename}`);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.colorSpace = isColor ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.anisotropy = 8;
  return tex;
}

function makeCanvasTexture(width, height, drawFn, repeatX = 1, repeatY = 1) {
  const c = document.createElement('canvas');
  c.width = width;
  c.height = height;
  const ctx = c.getContext('2d');
  drawFn(ctx, width, height);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(repeatX, repeatY);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 8;
  return tex;
}

function createInteriorMaterials() {
  // 1908년 촬영사진(사진 7.1~7.3, 212쪽 장랑하·교실)의 짙은 니스 칠 미송 마루 톤
  const texWood = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#825b3a';
    ctx.fillRect(0, 0, w, h);
    const planks = 10;
    const ph = h / planks;
    for (let i = 0; i < planks; i++) {
      const shade = ((i * 37) % 17) - 8;
      ctx.fillStyle = `rgb(${132 + shade}, ${93 + Math.round(shade * 0.75)}, ${60 + Math.round(shade * 0.55)})`;
      ctx.fillRect(0, i * ph + 0.8, w, ph - 1.2);
      ctx.fillStyle = 'rgba(62, 38, 20, 0.14)';
      ctx.fillRect(0, i * ph + ph * 0.32, w, 1.5);
      ctx.fillRect(0, i * ph + ph * 0.68, w, 1.2);
      ctx.fillStyle = 'rgba(46, 28, 14, 0.44)';
      ctx.fillRect(0, i * ph, w, 1.1);
      const sx = ((i * 97 + 43) % (w - 20)) + 10;
      ctx.fillRect(sx, i * ph, 1.0, ph);
    }
  }, 1, 1);

  // 1908년 사진 7.6 수술실의 밝은 대리석 바닥 (부드러운 석재 결 + 옅은 줄눈)
  const texMarble = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#eae8e2';
    ctx.fillRect(0, 0, w, h);
    const n = 4;
    const s = w / n;
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        const d = ((r * 7 + c * 13) % 7) - 3;
        ctx.fillStyle = `rgb(${236 + d}, ${234 + d}, ${228 + d})`;
        ctx.fillRect(c * s + 0.5, r * s + 0.5, s - 1, s - 1);
      }
    }
    ctx.strokeStyle = 'rgba(155, 160, 165, 0.22)';
    ctx.lineWidth = 1.6;
    for (let k = 0; k < 6; k++) {
      ctx.beginPath();
      ctx.moveTo(0, k * 46 + 8);
      ctx.bezierCurveTo(w * 0.32, k * 42 + 28, w * 0.68, k * 44 - 10, w, k * 46 + 18);
      ctx.stroke();
    }
    ctx.strokeStyle = 'rgba(155, 158, 160, 0.24)';
    ctx.lineWidth = 0.9;
    for (let i = 0; i <= n; i++) {
      ctx.beginPath(); ctx.moveTo(i * s, 0); ctx.lineTo(i * s, h); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(0, i * s); ctx.lineTo(w, i * s); ctx.stroke();
    }
  }, 1, 1);

  // 현관 직교 격자(본36·37988·A-007) — 1909년 시멘트 기록에 맞춘 절제된 석재/시멘트 톤
  const texTileCement = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#c8c4bc';
    ctx.fillRect(0, 0, w, h);
    const n = 8;
    const s = w / n;
    for (let r = 0; r < n; r++) {
      for (let c = 0; c < n; c++) {
        ctx.fillStyle = (r + c) % 2 === 0 ? '#d8d4cb' : '#b7b3aa';
        ctx.fillRect(c * s + 0.6, r * s + 0.6, s - 1.2, s - 1.2);
      }
    }
  }, 1, 1);

  // 포치 45도 마름모 격자(본11 nak_0000037121.jpg)
  const texTileDiag = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#cbc7be';
    ctx.fillRect(0, 0, w, h);
    ctx.save();
    ctx.translate(w * 0.5, h * 0.5);
    ctx.rotate(Math.PI / 4);
    const s = 32;
    for (let r = -8; r <= 8; r++) {
      for (let c = -8; c <= 8; c++) {
        ctx.fillStyle = (r + c) % 2 === 0 ? '#dbd7ce' : '#b4b0a7';
        ctx.fillRect(c * s, r * s, s - 0.9, s - 0.9);
      }
    }
    ctx.restore();
  }, 1, 1);

  // 1908년 사진 7.5 외과실의 차분한 회색 시멘트 바닥
  const texCement = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#a9aba5';
    ctx.fillRect(0, 0, w, h);
    for (let i = 0; i < 480; i++) {
      const x = (i * 73) % w;
      const y = (i * 137) % h;
      ctx.fillStyle = i % 2 === 0 ? 'rgba(255,255,255,0.05)' : 'rgba(50,52,50,0.06)';
      ctx.fillRect(x, y, 4, 4);
    }
    ctx.strokeStyle = 'rgba(84, 86, 82, 0.22)';
    ctx.lineWidth = 1;
    ctx.strokeRect(0.5, 0.5, w - 1, h - 1);
  }, 1, 1);

  // 1908년 사진 7.11(응접실)·7.12(원장실) 대형 무늬 양탄자(카펫 러그)
  const texRug = makeCanvasTexture(256, 256, (ctx, w, h) => {
    ctx.fillStyle = '#7b342b';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = '#c8a56a';
    ctx.lineWidth = 10;
    ctx.strokeRect(12, 12, w - 24, h - 24);
    ctx.strokeStyle = '#38221e';
    ctx.lineWidth = 4;
    ctx.strokeRect(24, 24, w - 48, h - 48);
    ctx.fillStyle = '#8b4136';
    ctx.fillRect(28, 28, w - 56, h - 56);
    // 1908년 사진에 보이는 식물·당초 문양 실루엣
    ctx.fillStyle = 'rgba(218, 192, 140, 0.34)';
    for (let r = 0; r < 4; r++) {
      for (let c = 0; c < 4; c++) {
        const cx = 56 + c * 48;
        const cy = 56 + r * 48;
        ctx.beginPath();
        ctx.ellipse(cx, cy, 14, 8, Math.PI / 4, 0, Math.PI * 2);
        ctx.fill();
        ctx.beginPath();
        ctx.ellipse(cx, cy, 14, 8, -Math.PI / 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    ctx.strokeStyle = 'rgba(225, 200, 148, 0.55)';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(w * 0.5, h * 0.5, 42, 30, 0, 0, Math.PI * 2);
    ctx.stroke();
  }, 1, 1);

  // 실내 벽면 높이비(0=바닥..1=절개상단) 매핑용 1908년 고증 벽면 텍스처 생성기
  // (Canvas y=0이 상단 V=1, y=H가 바닥 V=0)
  function makeWallFinishTexture(mode) {
    const tex = makeCanvasTexture(256, 256, (ctx, w, h) => {
      // 기본 상부: 30mm 회반죽 바름벽 (report3 134쪽)
      ctx.fillStyle = '#eee9de';
      ctx.fillRect(0, 0, w, h);
      for (let i = 0; i < 240; i++) {
        ctx.fillStyle = i % 2 === 0 ? 'rgba(255,255,255,0.08)' : 'rgba(130,122,108,0.05)';
        ctx.fillRect((i * 59) % w, (i * 113) % h, 6, 4);
      }
      if (mode === 'clinic1f') {
        // 1층 진료실·복도(사진 7.1~7.5, 7.8): 하부 목조 걸레받이(약 0.30m / 2.73m = 11%)
        const dadoH = Math.round(h * 0.12);
        ctx.fillStyle = '#5a3d27';
        ctx.fillRect(0, h - dadoH, w, dadoH);
        ctx.fillStyle = '#3d2818';
        ctx.fillRect(0, h - dadoH, w, 4);
        ctx.fillStyle = '#745136';
        ctx.fillRect(0, h - dadoH + 4, w, 3);
      } else if (mode === 'surgery1f') {
        // 1층 수술실(사진 7.6): 하부 1.50m(약 55%) 유광 위생 벽면 + 수평 경계 몰딩
        const dadoH = Math.round(h * 0.55);
        ctx.fillStyle = '#dde0dc';
        ctx.fillRect(0, h - dadoH, w, dadoH);
        ctx.strokeStyle = 'rgba(145, 152, 150, 0.25)';
        ctx.lineWidth = 1;
        for (let x = 0; x <= w; x += 32) {
          ctx.beginPath(); ctx.moveTo(x, h - dadoH); ctx.lineTo(x, h); ctx.stroke();
        }
        for (let y = h - dadoH; y <= h; y += 24) {
          ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
        }
        ctx.fillStyle = '#b9beb8';
        ctx.fillRect(0, h - dadoH - 3, w, 5);
      } else if (mode === 'wainscot840' || mode === 'wainscot1060' || mode === 'wainscot1500' || mode === 'reception1500') {
        // 2층·부속의학교 목조 징두리판벽(840mm=32%, 1,060mm[3.5척]=38%, 1,500mm=57%)
        const ratio = mode === 'wainscot840' ? 0.32 : mode === 'wainscot1060' ? 0.38 : 0.57;
        const dadoH = Math.round(h * ratio);
        if (mode === 'reception1500') {
          // 사진 7.11 응접실 상부: 어두운 다마스크/꽃무늬 벽지
          const upperH = h - dadoH;
          ctx.fillStyle = '#6f6659';
          ctx.fillRect(0, 0, w, upperH);
          ctx.fillStyle = 'rgba(218, 206, 182, 0.28)';
          for (let r = 0; r < 5; r++) {
            for (let c = 0; c < 6; c++) {
              const cx = (c + (r % 2) * 0.5) * 44;
              const cy = r * 26 + 10;
              if (cy < upperH - 4) {
                ctx.beginPath();
                ctx.arc(cx, cy, 8, 0, Math.PI * 2);
                ctx.fill();
                ctx.fillRect(cx - 2, cy - 12, 4, 24);
              }
            }
          }
        }
        // 반턱쪽매 세로 목조 징두리판벽(사진 6.11·7.11·7.12·7.13)
        ctx.fillStyle = '#63432a';
        ctx.fillRect(0, h - dadoH, w, dadoH);
        const cols = 12;
        const cw = w / cols;
        for (let c = 0; c < cols; c++) {
          const sh = ((c * 17) % 13) - 6;
          ctx.fillStyle = `rgb(${102 + sh}, ${69 + Math.round(sh * 0.7)}, ${43 + Math.round(sh * 0.5)})`;
          ctx.fillRect(c * cw + 1.5, h - dadoH + 10, cw - 3, dadoH - 22);
          ctx.fillStyle = 'rgba(38, 23, 12, 0.45)';
          ctx.fillRect(c * cw, h - dadoH + 8, 1.5, dadoH - 18);
        }
        // 상부 두겁대 몰딩 + 하부 걸레받이
        ctx.fillStyle = '#472e1b';
        ctx.fillRect(0, h - dadoH, w, 9);
        ctx.fillStyle = '#7d5638';
        ctx.fillRect(0, h - dadoH + 2, w, 3);
        ctx.fillStyle = '#452d1b';
        ctx.fillRect(0, h - 12, w, 12);
      }
    }, 1, 1);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.ClampToEdgeWrapping;
    return tex;
  }

  const texWallClinic1F = makeWallFinishTexture('clinic1f');
  const texWallSurgery1F = makeWallFinishTexture('surgery1f');
  const texWallWain840 = makeWallFinishTexture('wainscot840');
  const texWallWain1060 = makeWallFinishTexture('wainscot1060');
  const texWallWain1500 = makeWallFinishTexture('wainscot1500');
  const texWallRecept1500 = makeWallFinishTexture('reception1500');

  // daehan_main.glb 외관 모델과 100% 동일한 공용 PBR 텍스처(적벽돌·기단벽돌·화강석·회벽)를 그대로 사용한다
  const texLoader = new THREE.TextureLoader();
  const texRedBrickAlbedo = loadSharedPbrTexture(texLoader, 'red_brick_albedo_994e1057.png', true);
  const texRedBrickNormal = loadSharedPbrTexture(texLoader, 'red_brick_normal_894d751c.png', false);
  const texRedBrickRough = loadSharedPbrTexture(texLoader, 'red_brick_roughness_aeffdb24.png', false);

  const texPlinthAlbedo = loadSharedPbrTexture(texLoader, 'plinth_brick_albedo_a2fec08d.png', true);
  const texPlinthNormal = loadSharedPbrTexture(texLoader, 'plinth_brick_normal_26f9b8d1.png', false);
  const texPlinthRough = loadSharedPbrTexture(texLoader, 'plinth_brick_roughness_02b76d0d.png', false);

  const texGraniteAlbedo = loadSharedPbrTexture(texLoader, 'granite_albedo_9506af8a.png', true);
  const texGraniteNormal = loadSharedPbrTexture(texLoader, 'granite_normal_75b53482.png', false);
  const texGraniteRough = loadSharedPbrTexture(texLoader, 'granite_roughness_4d3e4f5a.png', false);

  const texPlasterAlbedo = loadSharedPbrTexture(texLoader, 'white_plaster_albedo_b80ac023.png', true);
  const texPlasterNormal = loadSharedPbrTexture(texLoader, 'white_plaster_normal_f71c8806.png', false);

  const mats = {
    cutCap: new THREE.MeshStandardMaterial({ color: 0x24282d, roughness: 0.78, metalness: 0.05 }),
    cutCapPart: new THREE.MeshStandardMaterial({ color: 0x3b414a, roughness: 0.78, metalness: 0.04 }),
    plaster: new THREE.MeshStandardMaterial({
      map: texPlasterAlbedo,
      normalMap: texPlasterNormal,
      normalScale: new THREE.Vector2(0.35, 0.35),
      roughness: 0.72,
      metalness: 0.0,
    }),
    partitionSide: new THREE.MeshStandardMaterial({ color: 0xe8e1d2, roughness: 0.86, metalness: 0.0 }),
    brickExt: new THREE.MeshStandardMaterial({
      map: texRedBrickAlbedo,
      normalMap: texRedBrickNormal,
      normalScale: new THREE.Vector2(0.95, 0.95),
      roughnessMap: texRedBrickRough,
      roughness: 1.0,
      metalness: 0.0,
    }),
    whiteExt: new THREE.MeshStandardMaterial({
      map: texPlasterAlbedo,
      normalMap: texPlasterNormal,
      normalScale: new THREE.Vector2(0.45, 0.45),
      roughness: 0.72,
      metalness: 0.0,
    }),
    clapboardTrim: new THREE.MeshStandardMaterial({ color: 0xc2cad6, roughness: 0.52, metalness: 0.0 }),
    windowSashLight: new THREE.MeshStandardMaterial({ color: 0xe8e5db, roughness: 0.48, metalness: 0.0 }),
    blackboard: new THREE.MeshStandardMaterial({ color: 0x202d25, roughness: 0.88, metalness: 0.02 }),
    goldTrim: new THREE.MeshStandardMaterial({ color: 0xc8a458, roughness: 0.38, metalness: 0.35 }),
    plinthBrick: new THREE.MeshStandardMaterial({
      map: texPlinthAlbedo,
      normalMap: texPlinthNormal,
      normalScale: new THREE.Vector2(1.0, 1.0),
      roughnessMap: texPlinthRough,
      roughness: 1.0,
      metalness: 0.0,
    }),
    granite: new THREE.MeshStandardMaterial({
      map: texGraniteAlbedo,
      normalMap: texGraniteNormal,
      normalScale: new THREE.Vector2(0.65, 0.65),
      roughnessMap: texGraniteRough,
      roughness: 1.0,
      metalness: 0.0,
    }),
    graniteDark: new THREE.MeshStandardMaterial({
      color: 0x76726b,
      normalMap: texGraniteNormal,
      normalScale: new THREE.Vector2(0.70, 0.70),
      roughness: 0.88,
      metalness: 0.0,
    }),
    windowGlass: new THREE.MeshStandardMaterial({
      color: 0xaad0e6,
      roughness: 0.18,
      metalness: 0.12,
      transparent: true,
      opacity: 0.42,
      depthWrite: false,
    }),
    woodFrame: new THREE.MeshStandardMaterial({ color: 0x61442c, roughness: 0.74, metalness: 0.0 }),
    woodStair: new THREE.MeshStandardMaterial({ color: 0x7c5737, roughness: 0.70, metalness: 0.0 }),
    woodLight: new THREE.MeshStandardMaterial({ color: 0xb78e5f, roughness: 0.74, metalness: 0.0 }),
    furnWhite: new THREE.MeshStandardMaterial({ color: 0xf4f3ef, roughness: 0.40, metalness: 0.05 }),
    furnMetal: new THREE.MeshStandardMaterial({ color: 0xb6bec4, roughness: 0.30, metalness: 0.68 }),
    furnDark: new THREE.MeshStandardMaterial({ color: 0x4b3320, roughness: 0.66, metalness: 0.0 }),
    furnCloth: new THREE.MeshStandardMaterial({ color: 0xe6ece9, roughness: 0.85, metalness: 0.0 }),
    furnDrape: new THREE.MeshStandardMaterial({ color: 0x8c775c, roughness: 0.86, metalness: 0.0 }),
    furnUpholster: new THREE.MeshStandardMaterial({ color: 0x7b3b30, roughness: 0.82, metalness: 0.0 }),
    furnRug: new THREE.MeshStandardMaterial({ map: texRug, roughness: 0.92, metalness: 0.0 }),
    wallStyles: {
      clinic1f: new THREE.MeshStandardMaterial({ map: texWallClinic1F, roughness: 0.84, metalness: 0.0 }),
      surgery1f: new THREE.MeshStandardMaterial({ map: texWallSurgery1F, roughness: 0.68, metalness: 0.02 }),
      wainscot840: new THREE.MeshStandardMaterial({ map: texWallWain840, roughness: 0.78, metalness: 0.0 }),
      wainscot1060: new THREE.MeshStandardMaterial({ map: texWallWain1060, roughness: 0.78, metalness: 0.0 }),
      wainscot1500: new THREE.MeshStandardMaterial({ map: texWallWain1500, roughness: 0.76, metalness: 0.0 }),
      reception1500: new THREE.MeshStandardMaterial({ map: texWallRecept1500, roughness: 0.82, metalness: 0.0 }),
    },
    shellGlass: new THREE.MeshStandardMaterial({ color: 0x35485a, roughness: 0.30, metalness: 0.12 }),
    slabUnderside: new THREE.MeshStandardMaterial({ color: 0x36393f, roughness: 0.88, metalness: 0.0 }),
    highlightFill: new THREE.MeshBasicMaterial({
      color: 0xf0b24a,
      transparent: true,
      opacity: 0.28,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    hoverFill: new THREE.MeshBasicMaterial({
      color: 0xf6cf7c,
      transparent: true,
      opacity: 0.18,
      depthWrite: false,
      side: THREE.DoubleSide,
    }),
    highlightLine: new THREE.LineBasicMaterial({ color: 0xf6be52, transparent: true, opacity: 0.95 }),
    guideLine: new THREE.LineDashedMaterial({ color: 0xd9a85b, dashSize: 0.45, gapSize: 0.30, transparent: true, opacity: 0.65 }),
    textures: {
      texWood, texMarble, texTileCement, texTileDiag, texCement, texRug,
      texWallClinic1F, texWallSurgery1F, texWallWain840, texWallWain1060, texWallWain1500, texWallRecept1500,
      texRedBrickAlbedo, texRedBrickNormal, texRedBrickRough,
      texPlinthAlbedo, texPlinthNormal, texPlinthRough,
      texGraniteAlbedo, texGraniteNormal, texGraniteRough,
      texPlasterAlbedo, texPlasterNormal,
    },
  };

  mats.floorFor = (finish, w, d) => {
    const baseTex = finish === 'marble'
      ? texMarble
      : finish === 'tile_diag'
        ? texTileDiag
        : finish === 'tile_cement'
          ? texTileCement
          : finish === 'cement'
            ? texCement
            : texWood;
    const cloned = baseTex.clone();
    cloned.needsUpdate = true;
    const tileM = finish === 'tile_diag' ? 2.4 : finish === 'tile_cement' ? 2.2 : finish === 'marble' ? 2.4 : 3.2;
    cloned.repeat.set(Math.max(1, w / tileM), Math.max(1, d / tileM));
    return new THREE.MeshStandardMaterial({ map: cloned, roughness: finish === 'marble' ? 0.48 : 0.76, metalness: 0.0 });
  };

  return mats;
}

// CAD 로컬 박스 (x0..x1, y0..y1 [북=+Y], z0..z1 [높이]) -> Three.js Mesh
// tileM을 주면 건물 로컬 실좌표(m) 기준 UV로 투영해 크기와 상관없이 텍스처 비율을 일정하게 유지한다.
function addCadBox(parent, x0, x1, y0, y1, z0, z1, material, castShadow = true, tileM = null) {
  const sx = Math.abs(x1 - x0);
  const sy = Math.abs(z1 - z0);
  const sz = Math.abs(y1 - y0);
  if (sx < 0.005 || sy < 0.005 || sz < 0.005) return null;
  const cx = (x0 + x1) * 0.5;
  const cyThree = (z0 + z1) * 0.5;
  const czThree = -((y0 + y1) * 0.5);
  const geom = new THREE.BoxGeometry(sx, sy, sz);
  if (tileM && tileM > 0) {
    applyWorldBoxUV(geom, cx, cyThree, czThree, tileM);
  }
  const mesh = new THREE.Mesh(geom, material);
  mesh.position.set(cx, cyThree, czThree);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = true;
  parent.add(mesh);
  return mesh;
}

// 건물 로컬 실좌표(wx, wy, wz)로 BoxGeometry UV를 투영해 창하부·기둥·모서리 벽돌 줄눈을 빈틈없이 맞춘다
function applyWorldBoxUV(geom, cx, cyThree, czThree, tileM = 1.55) {
  const pos = geom.attributes.position;
  const nor = geom.attributes.normal;
  const uv = geom.attributes.uv;
  if (!pos || !nor || !uv) return;
  const inv = 1.0 / tileM;
  for (let i = 0; i < pos.count; i++) {
    const wx = pos.getX(i) + cx;
    const wy = pos.getY(i) + cyThree;
    const wz = pos.getZ(i) + czThree;
    const ax = Math.abs(nor.getX(i));
    const ay = Math.abs(nor.getY(i));
    const az = Math.abs(nor.getZ(i));
    if (ay >= ax && ay >= az) {
      uv.setXY(i, wx * inv, wz * inv);
    } else if (az >= ax) {
      uv.setXY(i, wx * inv, wy * inv);
    } else {
      uv.setXY(i, wz * inv, wy * inv);
    }
  }
  uv.needsUpdate = true;
}

// 건물 로컬 실좌표(wx, wy, wz)로 BoxGeometry UV를 투영한다.
// vRange([floorZ, cutTopZ])를 지정한 면은 0..1 높이비(징두리판벽·위생하벽·상부 벽지)로 매핑한다.
function applyWallBoxUV(geom, cx, cyThree, czThree, tileM, faceIsExt, floorZ, cutH) {
  const pos = geom.attributes.position;
  const nor = geom.attributes.normal;
  const uv = geom.attributes.uv;
  if (!pos || !nor || !uv) return;
  const invExt = 1.0 / tileM;
  const invInU = 1.0 / 2.4;
  // BoxGeometry 6면(각 4정점): 0:+X, 1:-X, 2:+Y, 3:-Y, 4:+Z, 5:-Z
  for (let f = 0; f < 6; f++) {
    const isExt = Boolean(faceIsExt && faceIsExt[f]);
    const isTopBot = f === 2 || f === 3;
    for (let k = 0; k < 4; k++) {
      const i = f * 4 + k;
      const wx = pos.getX(i) + cx;
      const wy = pos.getY(i) + cyThree;
      const wz = pos.getZ(i) + czThree;
      const ax = Math.abs(nor.getX(i));
      const az = Math.abs(nor.getZ(i));
      if (isTopBot) {
        uv.setXY(i, wx * invExt, wz * invExt);
      } else if (isExt) {
        uv.setXY(i, (az >= ax ? wx : wz) * invExt, wy * invExt);
      } else {
        // 실내 벽면: 수평은 2.4m 반복, 수직은 바닥(floorZ)->절개상단(floorZ+cutH) 0..1 비율
        const vNorm = Math.max(0.002, Math.min(0.998, (wy - floorZ) / Math.max(0.2, cutH)));
        uv.setXY(i, (az >= ax ? wx : wz) * invInU, vNorm);
      }
    }
  }
  uv.needsUpdate = true;
}

// 절개 벽 세그먼트 1조각 생성 (윗면은 짙은 단면 절개 색, 외벽 바깥면·모서리는 외관 GLB와 동일 재질, 내측은 고증 벽면 마감)
function addWallPiece(parent, ax, ay, ux, uy, d0, d1, t, z0, z1, kind, isTopCut, mats, extFaces = '', floorZ = 0.816, cutH = 2.734, inStyle = null, inStyleNeg = null, extStyle = 'red_brick') {
  const len = d1 - d0;
  const h = z1 - z0;
  if (len < 0.015 || h < 0.015) return;
  const mid = (d0 + d1) * 0.5;
  const cx = ax + ux * mid;
  const cy = ay + uy * mid;
  const isHorizontal = Math.abs(ux) > Math.abs(uy); // 동서 벽
  const sx = isHorizontal ? len : t;
  const sz = isHorizontal ? t : len;
  const cyThree = (z0 + z1) * 0.5;
  const czThree = -cy;
  const geom = new THREE.BoxGeometry(sx, h, sz);

  // BoxGeometry 6면 순서: 0:+X(동), 1:-X(서), 2:+Y(상), 3:-Y(하), 4:+Z(남), 5:-Z(북)
  const topMat = isTopCut ? (kind === 'partition' ? mats.cutCapPart : mats.cutCap) : mats.plaster;
  const sideBase = kind === 'partition' ? mats.partitionSide : mats.plaster;
  const posMat = (inStyle && mats.wallStyles?.[inStyle]) || sideBase;
  const negMat = (inStyleNeg && mats.wallStyles?.[inStyleNeg]) || posMat;

  let matArr;
  let faceIsExt = [false, false, true, true, false, false];
  const extTileM = extStyle === 'white_plaster' ? PLASTER_TILE_M : BRICK_TILE_M;
  if (kind === 'exterior') {
    const extM = extStyle === 'white_plaster' ? mats.whiteExt : mats.brickExt;
    const faces = extFaces || '';
    const isEast = faces.includes('E');
    const isWest = faces.includes('W');
    const isSouth = faces.includes('S');
    const isNorth = faces.includes('N');
    faceIsExt = [isEast, isWest, true, true, isSouth, isNorth];
    const mEast = isEast ? extM : (isHorizontal ? sideBase : posMat);
    const mWest = isWest ? extM : (isHorizontal ? sideBase : negMat);
    const mSouth = isSouth ? extM : (isHorizontal ? negMat : sideBase);
    const mNorth = isNorth ? extM : (isHorizontal ? posMat : sideBase);
    matArr = [mEast, mWest, topMat, mats.slabUnderside, mSouth, mNorth];
  } else if (isHorizontal) {
    // 동서 내벽: 북면(-Z_three) = posMat, 남면(+Z_three) = negMat
    matArr = [sideBase, sideBase, topMat, mats.slabUnderside, negMat, posMat];
  } else {
    // 남북 내벽: 동면(+X) = posMat, 서면(-X) = negMat
    matArr = [posMat, negMat, topMat, mats.slabUnderside, sideBase, sideBase];
  }
  applyWallBoxUV(geom, cx, cyThree, czThree, extTileM, faceIsExt, floorZ, cutH);

  const mesh = new THREE.Mesh(geom, matArr);
  mesh.position.set(cx, cyThree, czThree);
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  parent.add(mesh);
}

function buildWallWithOpenings(parent, w, floorZ, cutH, mats, extBaseZ = floorZ, extStyle = 'red_brick') {
  const dx = w.x1 - w.x0;
  const dy = w.y1 - w.y0;
  const totalLen = Math.hypot(dx, dy);
  if (totalLen < 0.02) return;
  const ux = dx / totalLen;
  const uy = dy / totalLen;
  const isHorizontal = Math.abs(ux) > Math.abs(uy);
  const topZ = floorZ + cutH;
  const baseZ = w.kind === 'exterior' ? extBaseZ : floorZ;
  const extFaces = w.extFaces || w.extSide || '';
  const inStyle = w.inStyle || null;
  const inStyleNeg = w.inStyleNeg || null;
  const startD = -(w.startPad || 0);
  const endD = totalLen + (w.endPad || 0);
  const winFrameMat = extStyle === 'white_plaster' ? mats.windowSashLight : mats.woodFrame;
  const winSillMat = extStyle === 'white_plaster' ? mats.clapboardTrim : mats.granite;

  // 개구부를 거리순 정렬 (d0/d1은 항상 중심선 기준)
  const ops = [...(w.openings || [])].sort((a, b) => a.d0 - b.d0);
  let cursor = startD;

  for (const op of ops) {
    const d0 = Math.max(cursor, Math.min(endD, op.d0));
    const d1 = Math.max(d0, Math.min(endD, op.d1));
    if (d0 - cursor > 0.015) {
      addWallPiece(parent, w.x0, w.y0, ux, uy, cursor, d0, w.t, baseZ, topZ, w.kind, true, mats, extFaces, floorZ, cutH, inStyle, inStyleNeg, extStyle);
    }
    const opLen = d1 - d0;
    if (opLen > 0.015) {
      const sillZ = floorZ + Math.max(0, Math.min(cutH, op.sill ?? 0));
      const headZ = floorZ + Math.max(0, Math.min(cutH, op.head ?? cutH));
      // 창턱·수납대 하부 벽체 (외벽은 기단 물끊기 extBaseZ부터 올라와 빈틈 없음)
      if (sillZ - baseZ > 0.03) {
        addWallPiece(parent, w.x0, w.y0, ux, uy, d0, d1, w.t, baseZ, sillZ, w.kind, op.type === 'counter', mats, extFaces, floorZ, cutH, inStyle, inStyleNeg, extStyle);
      }
      // 문·창 상부 인방 벽체 (절개면보다 충분히 낮을 때만)
      if (topZ - headZ > 0.06) {
        addWallPiece(parent, w.x0, w.y0, ux, uy, d0, d1, w.t, headZ, topZ, w.kind, true, mats, extFaces, floorZ, cutH, inStyle, inStyleNeg, extStyle);
      }
      const mid = (d0 + d1) * 0.5;
      const cx = w.x0 + ux * mid;
      const cy = w.y0 + uy * mid;
      const winH = Math.max(0.1, headZ - sillZ);

      if (op.type === 'window') {
        const sillW = isHorizontal ? opLen + 0.12 : w.t + 0.10;
        const sillD = isHorizontal ? w.t + 0.10 : opLen + 0.12;
        const sillMesh = new THREE.Mesh(new THREE.BoxGeometry(sillW, 0.09, sillD), winSillMat);
        sillMesh.position.set(cx, sillZ + 0.04, -cy);
        parent.add(sillMesh);

        const glassW = isHorizontal ? opLen - 0.08 : 0.04;
        const glassD = isHorizontal ? 0.04 : opLen - 0.08;
        const glassMesh = new THREE.Mesh(new THREE.BoxGeometry(glassW, winH - 0.08, glassD), mats.windowGlass);
        glassMesh.position.set(cx, (sillZ + headZ) * 0.5, -cy);
        parent.add(glassMesh);

        for (const endPos of [d0 + 0.04, d1 - 0.04]) {
          const jx = w.x0 + ux * endPos;
          const jy = w.y0 + uy * endPos;
          const jm = new THREE.Mesh(new THREE.BoxGeometry(isHorizontal ? 0.08 : 0.14, winH, isHorizontal ? 0.14 : 0.08), winFrameMat);
          jm.position.set(jx, (sillZ + headZ) * 0.5, -jy);
          parent.add(jm);
        }
        const barW = isHorizontal ? opLen : 0.08;
        const barD = isHorizontal ? 0.08 : opLen;
        const midBar = new THREE.Mesh(new THREE.BoxGeometry(barW, 0.06, barD), winFrameMat);
        midBar.position.set(cx, sillZ + winH * 0.52, -cy);
        parent.add(midBar);
      } else if (op.type === 'door') {
        for (const endPos of [d0 + 0.04, d1 - 0.04]) {
          const jx = w.x0 + ux * endPos;
          const jy = w.y0 + uy * endPos;
          const jm = new THREE.Mesh(
            new THREE.BoxGeometry(isHorizontal ? 0.09 : w.t + 0.02, winH, isHorizontal ? w.t + 0.02 : 0.09),
            mats.woodFrame
          );
          jm.position.set(jx, (sillZ + headZ) * 0.5, -jy);
          parent.add(jm);
        }
        const thr = new THREE.Mesh(
          new THREE.BoxGeometry(isHorizontal ? opLen : w.t, 0.03, isHorizontal ? w.t : opLen),
          mats.woodFrame
        );
        thr.position.set(cx, floorZ + 0.025, -cy);
        parent.add(thr);
      } else if (op.type === 'counter') {
        const cnt = new THREE.Mesh(
          new THREE.BoxGeometry(isHorizontal ? opLen + 0.06 : w.t + 0.22, 0.08, isHorizontal ? w.t + 0.22 : opLen + 0.06),
          mats.woodStair
        );
        cnt.position.set(cx, sillZ + 0.04, -cy);
        parent.add(cnt);
      }
    }
    cursor = d1;
  }

  if (endD - cursor > 0.015) {
    addWallPiece(parent, w.x0, w.y0, ux, uy, cursor, endD, w.t, baseZ, topZ, w.kind, true, mats, extFaces, floorZ, cutH, inStyle, inStyleNeg, extStyle);
  }
}

function buildStaircase(parent, st, mats) {
  const g = new THREE.Group();
  const { x0, x1, y0, y1, z0, z1, side, mode } = st;
  const midX = (x0 + x1) * 0.5;

  // A-007 정합: 바깥쪽(서측은 서편, 동측은 동편)으로 1층 복도(y1)에서 남측 계단참(y0) 방향으로 올라간다
  const outerX0 = side === 'west' ? x0 : midX + 0.05;
  const outerX1 = side === 'west' ? midX - 0.05 : x1;
  const innerX0 = side === 'west' ? midX + 0.05 : x0;
  const innerX1 = side === 'west' ? x1 : midX - 0.05;

  if (mode === 'med_lower1f') {
    // 1909 부속의학교 1층 계단(nak_0000021689·21692): 바깥쪽에서 남(y0)->북(y1)으로 올라 북측 중간 계단참 연결
    const steps = 12;
    const runY1 = y1 - 0.95;
    const stepDy = (runY1 - y0) / steps;
    const stepDz = (z1 - z0) / steps;
    for (let i = 0; i < steps; i++) {
      const sy0 = y0 + i * stepDy;
      const sy1 = sy0 + stepDy + 0.012;
      const sz1 = z0 + (i + 1) * stepDz;
      addCadBox(g, outerX0, outerX1, sy0, sy1, z0, sz1, mats.woodStair, true);
    }
    addCadBox(g, x0, x1, runY1, y1, z1 - 0.22, z1, mats.woodStair, true);
    addCadBox(g, midX - 0.05, midX + 0.05, y0, runY1, z0, Math.min(z1, z0 + 1.05), mats.woodFrame, true);
  } else if (mode === 'med_upper2f') {
    // 1909 부속의학교 2층 계단(nak_0000021689 상계): 북측 중간 계단참에서 안쪽으로 2층 복도·강당 옆으로 안착
    const steps = 11;
    const landY0 = y1 - 1.05;
    addCadBox(g, x0, x1, landY0, y1, z0, z0 + 0.20, mats.woodStair, true);
    const runY0 = y0 + 0.45;
    const stepDy = (landY0 - runY0) / steps;
    const stepDz = (z1 - z0) / steps;
    for (let i = 0; i < steps; i++) {
      const sy1 = landY0 - i * stepDy;
      const sy0 = sy1 - stepDy - 0.012;
      const sz1 = z0 + (i + 1) * stepDz;
      addCadBox(g, innerX0, innerX1, sy0, sy1, Math.max(z0, sz1 - 0.30), sz1, mats.woodStair, true);
    }
    addCadBox(g, midX - 0.05, midX + 0.05, runY0, landY0, z0 + 0.20, z1 + 0.90, mats.woodFrame, false);
  } else if (mode === 'lower1f') {
    // 1층 절개(+3.55m): 바깥쪽 하부 계단이 복도(y1)에서 남측 중간 계단참(y0)까지 오르고,
    // 안쪽 하부에는 계단 하부 공간 마감(118 창고/수위실과 이어지는 목조 난간·측판)을 둔다.
    const steps = 11;
    const stepDy = (y1 - y0) / steps;
    const stepDz = (z1 - z0) / steps;
    for (let i = 0; i < steps; i++) {
      const sy1 = y1 - i * stepDy;
      const sy0 = sy1 - stepDy - 0.012;
      const sz1 = z0 + (i + 1) * stepDz;
      addCadBox(g, outerX0, outerX1, sy0, sy1, z0, sz1, mats.woodStair, true);
    }
    // 중앙 목조 난간벽 (복도에서 남측 간막이까지)
    addCadBox(g, midX - 0.05, midX + 0.05, y0, y1, z0, Math.min(z1, z0 + 1.05), mats.woodFrame, true);
    // 안쪽 공간(상부 계단 하부) 바닥·받침
    addCadBox(g, innerX0, innerX1, y0, y0 + 0.55, z0, z1 - 0.12, mats.partitionSide, true);
  } else {
    // 2층 절개: 남측 중간 계단참(y0..y0+1.15)에서 안쪽 상부 계단이 북측 2층 복도(y1)로 올라와 안착
    const runY0 = y0 + 1.15;
    addCadBox(g, x0, x1, y0, runY0, z0, z0 + 0.22, mats.woodStair, true);
    const steps = 10;
    const stepDy = (y1 - runY0) / steps;
    const stepDz = (z1 - z0) / steps;
    for (let i = 0; i < steps; i++) {
      const sy0 = runY0 + i * stepDy;
      const sy1 = sy0 + stepDy + 0.012;
      const sz1 = z0 + (i + 1) * stepDz;
      addCadBox(g, innerX0, innerX1, sy0, sy1, Math.max(z0, sz1 - 0.32), sz1, mats.woodStair, true);
    }
    addCadBox(g, midX - 0.05, midX + 0.05, runY0, y1, z0 + 0.20, z1 + 0.90, mats.woodFrame, false);
  }
  parent.add(g);
}

function buildFurnitureItem(parent, item, floorZ, mats) {
  const { kind, x, y, w, d } = item;
  const g = new THREE.Group();
  g.position.set(x, floorZ, -y);
  if (item.rot) g.rotation.y = item.rot;

  const box = (bx, by, bz, bw, bh, bd, mat) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(bw, bh, bd), mat);
    m.position.set(bx, by, bz);
    m.castShadow = true;
    m.receiveShadow = true;
    g.add(m);
  };

  if (kind === 'rug') {
    // 1908년 사진 7.11(응접실)·7.12(원장실) 대형 무늬 양탄자
    box(0, 0.012, 0, w, 0.014, d, mats.furnRug);
  } else if (kind === 'op_table') {
    // 수술대 (사진 7.6 수술실·7.8 부인과 흰 법랑 상판 + 금속 다리)
    box(0, 0.42, 0, w * 0.42, 0.72, d * 0.55, mats.furnMetal);
    box(0, 0.84, 0, w, 0.14, d, mats.furnWhite);
    box(-w * 0.36, 0.93, 0, 0.42, 0.06, d * 0.88, mats.furnCloth);
  } else if (kind === 'glass_trolley') {
    // 사진 7.6·7.8 유리 상판 흰 법랑 기구 이동대
    for (const sx of [-w * 0.44, w * 0.44]) {
      for (const sz of [-d * 0.42, d * 0.42]) box(sx, 0.42, sz, 0.04, 0.82, 0.04, mats.furnWhite);
    }
    box(0, 0.82, 0, w, 0.04, d, mats.furnWhite);
    box(0, 0.34, 0, w * 0.92, 0.03, d * 0.90, mats.furnWhite);
    box(0, 0.88, 0, w * 0.65, 0.06, d * 0.55, mats.furnMetal);
  } else if (kind === 'sterilizer_stand') {
    // 사진 7.6 수술실 금속 소독통·대야 스탠드
    box(0, 0.44, 0, 0.08, 0.86, 0.08, mats.furnMetal);
    box(0, 0.04, 0, w * 0.72, 0.04, d * 0.72, mats.furnMetal);
    box(0, 0.92, 0, w * 0.68, 0.24, d * 0.68, mats.furnMetal);
  } else if (kind === 'basin_rack') {
    // 사진 7.5 외과실 남창 앞 3연 소독·세면 대야 스탠드
    box(0, 0.42, 0, w, 0.06, 0.06, mats.furnMetal);
    for (const ox of [-w * 0.35, 0, w * 0.35]) {
      box(ox, 0.42, 0, 0.05, 0.82, 0.05, mats.furnMetal);
      box(ox, 0.86, 0, 0.38, 0.14, 0.38, mats.furnWhite);
    }
  } else if (kind === 'washbasin') {
    // 사진 7.1·7.5·7.6·7.8 벽부착 도기 세면대
    box(0, 0.42, 0, 0.10, 0.80, 0.10, mats.furnMetal);
    box(0, 0.84, 0, w, 0.14, d, mats.furnWhite);
    box(0, 1.04, -d * 0.38, w * 0.90, 0.28, 0.06, mats.furnWhite);
  } else if (kind === 'ent_table') {
    // 사진 7.2 이비인후과·7.4 안과 시약병·진료기구 얹은 처치 테이블
    box(0, 0.74, 0, w, 0.08, d, mats.furnDark);
    for (const sx of [-w * 0.44, w * 0.44]) {
      for (const sz of [-d * 0.42, d * 0.42]) box(sx, 0.37, sz, 0.07, 0.74, 0.07, mats.furnDark);
    }
    box(-w * 0.20, 0.88, 0, w * 0.42, 0.20, d * 0.45, mats.furnWhite);
    box(w * 0.24, 0.90, 0, 0.22, 0.24, 0.22, mats.furnMetal);
  } else if (kind === 'round_stool') {
    // 사진 7.2·7.3·7.4 원형 회전 진료/실험 의자
    box(0, 0.24, 0, 0.08, 0.46, 0.08, mats.furnDark);
    box(0, 0.04, 0, w * 0.85, 0.05, d * 0.85, mats.furnDark);
    box(0, 0.49, 0, w, 0.06, d, mats.woodStair);
  } else if (kind === 'swivel_chair') {
    // 사진 7.1 내과·7.12 원장실 팔걸이 목조 회전의자
    box(0, 0.24, 0, 0.12, 0.44, 0.12, mats.furnDark);
    box(0, 0.46, 0, w, 0.08, d, mats.furnDark);
    box(0, 0.74, -d * 0.42, w, 0.48, 0.09, mats.furnDark);
    box(-w * 0.46, 0.64, 0, 0.08, 0.26, d * 0.84, mats.furnDark);
    box(w * 0.46, 0.64, 0, 0.08, 0.26, d * 0.84, mats.furnDark);
  } else if (kind === 'med_scale') {
    // 사진 7.1 내과 신장·체중계
    box(0, 0.06, 0, w, 0.12, d, mats.furnDark);
    box(0, 0.72, -d * 0.35, 0.12, 1.32, 0.12, mats.furnDark);
    box(0, 1.24, -d * 0.18, 0.44, 0.08, 0.20, mats.furnMetal);
  } else if (kind === 'rolltop_desk') {
    // 사진 7.12 원장실 대형 서랍형 롤탑 집무 책상
    box(0, 0.76, 0, w, 0.08, d, mats.furnDark);
    box(0, 0.38, -d * 0.34, w * 0.90, 0.74, d * 0.30, mats.furnDark);
    box(0, 0.38, d * 0.34, w * 0.90, 0.74, d * 0.30, mats.furnDark);
    box(w * 0.24, 1.04, 0, w * 0.46, 0.50, d * 0.96, mats.furnDark);
  } else if (kind === 'draped_table') {
    // 사진 7.11 응접실·7.12 원장실·7.13 의국 식탁보 덮은 탁자
    box(0, 0.75, 0, w, 0.06, d, mats.furnDrape);
    box(0, 0.56, 0, w - 0.02, 0.38, d - 0.02, mats.furnDrape);
    for (const sx of [-w * 0.40, w * 0.40]) {
      for (const sz of [-d * 0.40, d * 0.40]) box(sx, 0.22, sz, 0.08, 0.44, 0.08, mats.furnDark);
    }
  } else if (kind === 'upholstered_chair') {
    // 사진 7.11 응접실·7.12 원장실 천 장식 목조 의자
    box(0, 0.24, 0, w, 0.44, d, mats.furnDark);
    box(0, 0.48, 0, w * 0.88, 0.06, d * 0.86, mats.furnUpholster);
    box(0, 0.78, -d * 0.42, w * 0.92, 0.54, 0.08, mats.furnDark);
    box(0, 0.78, -d * 0.38, w * 0.76, 0.36, 0.05, mats.furnUpholster);
  } else if (kind === 'sofa') {
    // 사진 7.11 응접실 긴 소파
    box(0, 0.24, 0, w, 0.42, d, mats.furnDark);
    box(0, 0.47, 0.04, w * 0.94, 0.10, d * 0.82, mats.furnUpholster);
    box(0, 0.76, -d * 0.40, w, 0.52, 0.14, mats.furnUpholster);
    box(-w * 0.47, 0.56, 0, 0.10, 0.32, d, mats.furnDark);
    box(w * 0.47, 0.56, 0, 0.10, 0.32, d, mats.furnDark);
  } else if (kind === 'glass_cabinet') {
    // 사진 7.3 시험실·7.5 외과·7.8 부인과·7.13 의국 대형 유리문 목조 기구장·책장
    box(0, 0.98, 0, w, 1.96, d, mats.furnDark);
    box(0, 1.32, d * 0.50 + 0.01, w * 0.86, 1.05, 0.02, mats.windowGlass);
    box(0, 0.44, d * 0.50 + 0.01, w * 0.86, 0.68, 0.02, mats.woodStair);
  } else if (kind === 'tray_stand') {
    box(0, 0.40, 0, 0.12, 0.80, 0.12, mats.furnMetal);
    box(0, 0.82, 0, w, 0.06, d, mats.furnWhite);
  } else if (kind === 'exam_bed') {
    box(0, 0.34, 0, w, 0.52, d, mats.furnDark);
    box(0, 0.65, 0, w - 0.06, 0.12, d - 0.06, mats.furnCloth);
    box(-w * 0.36, 0.75, 0, 0.34, 0.09, d * 0.76, mats.furnWhite);
  } else if (kind === 'desk' || kind === 'exec_desk') {
    box(0, 0.74, 0, w, 0.08, d, mats.furnDark);
    box(-w * 0.38, 0.36, 0, 0.32, 0.72, d * 0.86, mats.furnDark);
    box(w * 0.38, 0.36, 0, 0.32, 0.72, d * 0.86, mats.furnDark);
    box(0, 0.24, -d * 0.85, 0.48, 0.44, 0.48, mats.woodStair);
    box(0, 0.62, -d * 1.04, 0.48, 0.42, 0.08, mats.furnDark);
  } else if (kind === 'conf_table') {
    box(0, 0.74, 0, w, 0.08, d, mats.furnDark);
    box(-w * 0.36, 0.36, 0, 0.14, 0.72, d * 0.72, mats.furnDark);
    box(w * 0.36, 0.36, 0, 0.14, 0.72, d * 0.72, mats.furnDark);
    const cnt = Math.max(2, Math.floor(w / 0.85));
    for (let i = 0; i < cnt; i++) {
      const cx = -w * 0.36 + (cnt > 1 ? (i / (cnt - 1)) * w * 0.72 : 0);
      box(cx, 0.24, d * 0.68, 0.42, 0.44, 0.42, mats.woodStair);
      box(cx, 0.24, -d * 0.68, 0.42, 0.44, 0.42, mats.woodStair);
    }
  } else if (kind === 'lab_bench') {
    // 사진 7.3 시험실: 짙은 목조 하부장 + 상부 시약 선반
    box(0, 0.44, 0, w, 0.84, d, mats.furnDark);
    box(0, 0.88, 0, w + 0.06, 0.07, d + 0.06, mats.woodStair);
    box(0, 1.20, 0, w * 0.86, 0.56, 0.20, mats.furnDark);
    box(0, 1.22, 0.12, w * 0.78, 0.18, 0.08, mats.furnWhite);
  } else if (kind === 'bench') {
    box(0, 0.24, 0, w, 0.42, d, mats.woodStair);
    box(0, 0.60, -d * 0.42, w, 0.40, 0.09, mats.furnDark);
  } else if (kind === 'cabinet') {
    box(0, 0.90, 0, w, 1.80, d, mats.furnDark);
    box(0, 0.92, d * 0.50 + 0.01, w * 0.88, 1.56, 0.02, mats.woodStair);
  } else if (kind === 'chair') {
    box(0, 0.24, 0, w, 0.44, d, mats.woodStair);
    box(0, 0.62, -d * 0.42, w, 0.42, 0.08, mats.furnDark);
  } else if (kind === 'lectern') {
    box(0, 0.12, 0, w + 0.45, 0.24, d + 0.60, mats.woodStair);
    box(0, 0.68, 0, w, 0.96, d * 0.68, mats.furnDark);
  } else if (kind === 'class_row') {
    // 부록 212쪽 교실 사진: 짙은 목조 2인 책걸상 열
    box(0, 0.72, 0, w * 0.62, 0.07, d, mats.furnDark);
    box(0, 0.36, 0, w * 0.56, 0.68, d * 0.92, mats.furnDark);
    box(w * 0.58, 0.24, 0, 0.32, 0.44, d * 0.94, mats.woodStair);
  } else if (kind === 'school_bench') {
    // 1913년 부속의학강습소 교실 도판: 목조 장책상 + 등받이 장의자 1조
    box(-w * 0.14, 0.72, 0, w * 0.48, 0.06, d, mats.furnDark);
    box(-w * 0.14, 0.36, -d * 0.44, w * 0.42, 0.70, 0.07, mats.furnDark);
    box(-w * 0.14, 0.36, d * 0.44, w * 0.42, 0.70, 0.07, mats.furnDark);
    box(w * 0.28, 0.44, 0, w * 0.34, 0.05, d, mats.woodStair);
    box(w * 0.42, 0.66, 0, 0.06, 0.40, d, mats.furnDark);
    box(w * 0.28, 0.22, -d * 0.44, w * 0.32, 0.44, 0.06, mats.furnDark);
    box(w * 0.28, 0.22, d * 0.44, w * 0.32, 0.44, 0.06, mats.furnDark);
  } else if (kind === 'dais') {
    // 1909 원도(21689·21692·22734) 강당·교실 목조 강단(講壇/敎壇)
    box(0, 0.14, 0, w, 0.28, d, mats.woodStair);
    box(0, 0.07, d * 0.5 + 0.18, w * 0.78, 0.14, 0.36, mats.furnDark);
    box(0, 0.07, -d * 0.5 - 0.18, w * 0.78, 0.14, 0.36, mats.furnDark);
  } else if (kind === 'shrine') {
    // 1910 원도 nak_0000022734 2층 강당 서벽 어진영안치소(御眞影安置所)
    box(0, 1.82, 0, w, 0.92, d, mats.furnDark);
    box(w * 0.5 + 0.01, 1.82, 0, 0.04, 0.76, d * 0.86, mats.woodStair);
    box(0, 2.34, 0, w + 0.08, 0.14, d + 0.22, mats.goldTrim);
    box(0, 1.32, 0, w + 0.08, 0.10, d + 0.18, mats.furnDark);
  } else if (kind === 'blackboard') {
    // 1910 원도 nak_0000022734 교실 상하개폐 흑판(上卸黑板)
    box(0, 1.72, 0, w, 1.24, d, mats.woodFrame);
    box(0, 1.72, 0, w + 0.02, 1.08, d - 0.16, mats.blackboard);
    box(0, 1.08, 0, w + 0.12, 0.07, d + 0.12, mats.woodStair);
  } else if (kind === 'counter') {
    // 1층 수부(受付) 접수 카운터
    box(0, 0.48, 0, w, 0.94, d, mats.furnDark);
    box(0, 0.98, 0, w + 0.08, 0.07, d + 0.08, mats.woodStair);
  } else if (kind === 'table') {
    // 준비실·기계실·학생공실 목조 작업·열람 탁자
    box(0, 0.74, 0, w, 0.07, d, mats.woodStair);
    for (const sx of [-w * 0.44, w * 0.44]) {
      for (const sz of [-d * 0.42, d * 0.42]) box(sx, 0.37, sz, 0.08, 0.74, 0.08, mats.furnDark);
    }
  }

  parent.add(g);
}

// 2층 절개 보기 예비 1층 외관 (daehan_main.glb 실물 클리핑을 못 쓸 때만 쓰는 예비 본체 — 동일한 적벽돌·기단·화강석 PBR과 1.35m UV 사용)
function buildFirstFloorExteriorShell(footprint, mats) {
  const g = new THREE.Group();
  g.name = 'MainInterior_1F_ExteriorShell';

  for (const [x0, x1, y0, y1] of footprint.sections) {
    // 화강석 기초 + 암적색 기단(0..0.82) + 화강석 물끊기(0.78..0.98)
    addCadBox(g, x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, -0.50, 0.82, mats.plinthBrick, true, PLINTH_BRICK_TILE_M);
    addCadBox(g, x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, 0.78, 0.98, mats.granite, true, GRANITE_TILE_M);
    // 1층 적벽돌 본체 (0.98 .. 5.66 — 외관 GLB와 동일한 1.35m 월드 스케일)
    addCadBox(g, x0, x1, y0, y1, 0.98, 5.66, mats.brickExt, true, BRICK_TILE_M);
    // 2층 화강석 돌림띠 (5.64 .. 6.06)
    addCadBox(g, x0 - 0.14, x1 + 0.14, y0 - 0.14, y1 + 0.14, 5.64, 6.06, mats.granite, true, GRANITE_TILE_M);
  }

  // 남측 1층 현관 포치 (기둥 4본 + 상부 발코니 슬래브)
  const [px0, px1, py0, py1] = footprint.porch;
  addCadBox(g, px0 - 0.15, px1 + 0.15, py0 - 0.15, py1, -0.30, 0.82, mats.graniteDark, true, GRANITE_TILE_M);
  for (const [cx, cy] of [[px0 + 0.35, py0 + 0.35], [px1 - 0.35, py0 + 0.35], [px0 + 0.35, py1 - 0.35], [px1 - 0.35, py1 - 0.35]]) {
    addCadBox(g, cx - 0.34, cx + 0.34, cy - 0.34, cy + 0.34, 0.82, 5.66, mats.granite, true, GRANITE_TILE_M);
  }
  addCadBox(g, px0 - 0.10, px1 + 0.10, py0 - 0.10, py1, 5.60, 6.10, mats.granite, true, GRANITE_TILE_M);

  // 남측 1층 대표 창호 음영 띠
  for (const wx of [-21.0, -19.0, -17.0, -13.8, -11.8, -9.8, -7.8, 7.8, 9.8, 11.8, 13.8, 17.0, 19.0, 21.0]) {
    const wy = Math.abs(wx) > 15.2 ? -7.56 : -5.74;
    addCadBox(g, wx - 0.56, wx + 0.56, wy - 0.06, wy + 0.04, 1.80, 4.45, mats.shellGlass, false);
    addCadBox(g, wx - 0.64, wx + 0.64, wy - 0.10, wy + 0.04, 1.66, 1.82, mats.granite, false, GRANITE_TILE_M);
  }
  return g;
}

// 1층 절개 시 하부 화강석 기단 + 남측 현관 포치 계단·기둥
// 중요: 기단 물끊기 상단(+0.76m)은 1층 실내 바닥(+0.83m)보다 7cm 아래에 두고,
// 1층 외벽은 +0.76m부터 바로 올려 기단 위 빈틈과 바닥 가림을 동시에 없앤다.
function buildPlinthAndPorch(footprint, mats) {
  const g = new THREE.Group();
  g.name = 'MainInterior_PlinthAndPorch';
  for (const [x0, x1, y0, y1] of footprint.sections) {
    addCadBox(g, x0 - 0.20, x1 + 0.20, y0 - 0.20, y1 + 0.20, -1.20, 0.02, mats.graniteDark, false, GRANITE_TILE_M);
    addCadBox(g, x0 - 0.12, x1 + 0.12, y0 - 0.12, y1 + 0.12, 0.00, 0.62, mats.plinthBrick, true, PLINTH_BRICK_TILE_M);
    addCadBox(g, x0 - 0.17, x1 + 0.17, y0 - 0.17, y1 + 0.17, 0.62, 0.76, mats.granite, true, GRANITE_TILE_M);
  }
  // 남측 현관 포치 바닥 (A-007 원도 45도 마름모 격자 타일, +0.72m) · 기둥 4본(본관 외벽 -7.12 바깥 밀착)
  const [px0, px1, py0, py1] = footprint.porch;
  addCadBox(g, px0 - 0.10, px1 + 0.10, py0 - 0.10, py1, -0.45, 0.66, mats.graniteDark, true, GRANITE_TILE_M);
  const porchFloorMat = mats.floorFor('tile_diag', px1 - px0, py1 - py0);
  addCadBox(g, px0, px1, py0, py1, 0.66, 0.72, porchFloorMat, false);
  // 포치(+0.72m)에서 1층 중앙 현관(+0.83m)으로 오르는 화강석 문턱 1단
  addCadBox(g, -1.35, 1.35, py1 - 0.28, py1 + 0.02, 0.72, 0.81, mats.granite, false, GRANITE_TILE_M);
  // 포치 화강석 절개 기둥: 전면 2본(정사각 기둥) + 후면 2본(본관 남벽 -7.12 바깥에 밀착한 붙임기둥)
  const pierCutTop = 3.55;
  for (const [cx, cy, dy] of [
    [px0 + 0.32, py0 + 0.32, 0.64],
    [px1 - 0.32, py0 + 0.32, 0.64],
    [px0 + 0.32, py1 - 0.28, 0.56],
    [px1 - 0.32, py1 - 0.28, 0.56],
  ]) {
    // 하부 화강석 주초 받침(0.72..1.24) + 절개 기둥 몸통(1.24..3.55)
    addCadBox(g, cx - 0.35, cx + 0.35, cy - dy * 0.5 - 0.03, cy + dy * 0.5 + 0.03, 0.72, 1.24, mats.granite, true, GRANITE_TILE_M);
    const shaftH = pierCutTop - 1.24;
    const pGeom = new THREE.BoxGeometry(0.62, shaftH, dy);
    applyWorldBoxUV(pGeom, cx, 1.24 + shaftH * 0.5, -cy, GRANITE_TILE_M);
    const pier = new THREE.Mesh(
      pGeom,
      [mats.granite, mats.granite, mats.cutCap, mats.graniteDark, mats.granite, mats.granite]
    );
    pier.position.set(cx, 1.24 + shaftH * 0.5, -cy);
    pier.castShadow = true;
    pier.receiveShadow = true;
    g.add(pier);
  }
  // 남측 포치 돌계단 2단: 1기 3D 도로(r08_hosp_porch) 상면 +0.40m보다 8cm 이상 높은 +0.60m / +0.48m로 마감해
  // 도로 면과의 깜박임(Z-fighting)·파묻힘을 없앤다.
  for (const [i, zTop] of [[0, 0.60], [1, 0.48]]) {
    const sy0 = py0 - 0.34 * (i + 1);
    const sy1 = py0 - 0.34 * i;
    addCadBox(g, -1.92 - i * 0.06, 1.92 + i * 0.06, sy0, sy1, -0.35, zTop, mats.granite, true, GRANITE_TILE_M);
  }
  return g;
}

// 2층 남측 발코니 바닥·난간 (예비 1층 껍데기 모드 전용 — 실물 daehan_main.glb 클리핑 시에는 실제 포치 발코니 사용)
function buildSecondFloorBalcony(footprint, floorZ, mats) {
  const g = new THREE.Group();
  g.name = 'MainInterior_2F_Balcony';
  const [px0, px1, py0, py1] = footprint.porch;
  addCadBox(g, px0 - 0.08, px1 + 0.08, py0 - 0.08, py1, floorZ - 0.22, floorZ + 0.02, mats.granite, true, GRANITE_TILE_M);
  addCadBox(g, px0, px1, py0, py0 + 0.24, floorZ + 0.02, floorZ + 0.96, mats.granite, true, GRANITE_TILE_M);
  addCadBox(g, px0, px0 + 0.24, py0, py1, floorZ + 0.02, floorZ + 0.96, mats.granite, true, GRANITE_TILE_M);
  addCadBox(g, px1 - 0.24, px1, py0, py1, floorZ + 0.02, floorZ + 0.96, mats.granite, true, GRANITE_TILE_M);
  return g;
}

// 1909 대한의원 부속의학교 1층 화강석 기단·정면 포치·북측 후문 계단 (daehan_med_school_1909.glb Mat_Granite 일치)
function buildMedSchoolPlinthAndPorch(footprint, data, mats) {
  const g = new THREE.Group();
  g.name = 'MedSchoolInterior_PlinthAndPorch';
  const botZ = data.plinthBottomZ ?? -2.30;
  const topZ = data.plinthTopZ ?? 0.68;
  for (const [x0, x1, y0, y1] of footprint.sections) {
    addCadBox(g, x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, botZ, topZ, mats.granite, true, GRANITE_TILE_M);
  }
  if (footprint.porch) {
    const [px0, px1, py0, py1] = footprint.porch;
    addCadBox(g, px0 - 0.12, px1 + 0.12, py0 - 0.12, py1, botZ, 0.64, mats.granite, true, GRANITE_TILE_M);
    const pMat = mats.floorFor('tile_cement', px1 - px0, py1 - py0);
    addCadBox(g, px0, px1, py0, py1, 0.64, 0.72, pMat, false);
    // 정면 2본 목조 현관 기둥 (nak_0000023243.jpg, 1층 절개 높이 +3.55m로 절개)
    const pierTop = 3.55;
    for (const [cx, cy] of [[px0 + 0.28, py0 + 0.28], [px1 - 0.28, py0 + 0.28]]) {
      addCadBox(g, cx - 0.26, cx + 0.26, cy - 0.26, cy + 0.26, 0.72, 1.12, mats.granite, true, GRANITE_TILE_M);
      const sh = pierTop - 1.12;
      const pGeom = new THREE.BoxGeometry(0.42, sh, 0.42);
      const pier = new THREE.Mesh(
        pGeom,
        [mats.clapboardTrim, mats.clapboardTrim, mats.cutCap, mats.graniteDark, mats.clapboardTrim, mats.clapboardTrim]
      );
      pier.position.set(cx, 1.12 + sh * 0.5, -cy);
      pier.castShadow = true;
      pier.receiveShadow = true;
      g.add(pier);
    }
    // 현관 3단 화강석 계단
    for (let i = 0; i < 3; i++) {
      const sy0 = py0 - 0.34 * (i + 1);
      const sy1 = py0 - 0.34 * i;
      addCadBox(g, -1.75 - i * 0.05, 1.75 + i * 0.05, sy0, sy1, botZ, 0.62 - i * 0.18, mats.granite, true, GRANITE_TILE_M);
    }
  }
  if (footprint.rearSteps) {
    const [rx0, rx1, ry0, ry1] = footprint.rearSteps;
    for (let i = 0; i < 3; i++) {
      const sy0 = ry0 + 0.35 * i;
      const sy1 = ry0 + 0.35 * (i + 1);
      addCadBox(g, rx0, rx1, sy0, sy1, botZ, 0.62 - i * 0.18, mats.granite, true, GRANITE_TILE_M);
    }
  }
  return g;
}

// 1909 부속의학교 2층 절개 보기 예비 1층 외관 (daehan_med_school_1909.glb 실물 클리핑 불가 시 예비)
function buildMedSchoolFirstFloorShell(footprint, data, mats) {
  const g = new THREE.Group();
  g.name = 'MedSchoolInterior_1F_ExteriorShell';
  const botZ = data.plinthBottomZ ?? -2.30;
  const topZ = data.clip2FY ?? 5.15;
  for (const [x0, x1, y0, y1] of footprint.sections) {
    addCadBox(g, x0 - 0.16, x1 + 0.16, y0 - 0.16, y1 + 0.16, botZ, 0.72, mats.granite, true, GRANITE_TILE_M);
    addCadBox(g, x0, x1, y0, y1, 0.72, topZ - 0.12, mats.whiteExt, true, PLASTER_TILE_M);
    addCadBox(g, x0 - 0.08, x1 + 0.08, y0 - 0.08, y1 + 0.08, topZ - 0.12, topZ, mats.clapboardTrim, true);
  }
  return g;
}

export function buildMainInteriorSystem(data, groundY, onSelectRoom = null) {
  if (!data || !Array.isArray(data.floors) || data.floors.length < 2) return null;

  const mats = createInteriorMaterials();
  const extStyle = data.exteriorStyle || 'red_brick';
  const isMedSchool = data.porchStyle === 'med_school';
  const root = new THREE.Group();
  root.name = isMedSchool ? 'DaehanMedSchoolInteriorCutaway' : 'DaehanMainInteriorCutaway';
  const tf = data.transform || {};
  root.position.set(
    tf.originX ?? 0.90,
    (groundY ?? tf.groundYDefault ?? 52.25) + (tf.offsetY ?? 0),
    tf.originZ ?? -4.65
  );
  root.rotation.y = tf.rotationY ?? 0.0079;
  root.visible = false;

  const plinthGroup = isMedSchool
    ? buildMedSchoolPlinthAndPorch(data.footprint, data, mats)
    : buildPlinthAndPorch(data.footprint, mats);
  root.add(plinthGroup);

  const shell1FGroup = isMedSchool
    ? buildMedSchoolFirstFloorShell(data.footprint, data, mats)
    : buildFirstFloorExteriorShell(data.footprint, mats);
  shell1FGroup.visible = false;
  root.add(shell1FGroup);

  // 분해 보기용 4모서리 수직 정렬 점선 (건물 외곽 범위에 자동 맞춤)
  const guideGroup = new THREE.Group();
  guideGroup.name = 'MainInterior_ExplodeGuides';
  guideGroup.visible = false;
  let gMinX = Infinity, gMaxX = -Infinity, gMinY = Infinity, gMaxY = -Infinity;
  for (const [sx0, sx1, sy0, sy1] of (data.footprint?.sections || [])) {
    if (sx0 < gMinX) gMinX = sx0;
    if (sx1 > gMaxX) gMaxX = sx1;
    if (sy0 < gMinY) gMinY = sy0;
    if (sy1 > gMaxY) gMaxY = sy1;
  }
  const f1Meta = data.floors.find((f) => f.floor === 1);
  const f2Meta = data.floors.find((f) => f.floor === 2);
  const gZ0 = (f1Meta?.floorZ ?? 0.82) + (f1Meta?.cutHeight ?? 2.73);
  const gZ1 = (f2Meta?.floorZ ?? 6.10) + EXPLODE_LIFT_M;
  for (const [gx, gy] of [[gMinX - 0.30, gMinY - 0.25], [gMaxX + 0.30, gMinY - 0.25], [gMaxX + 0.30, gMaxY + 0.25], [gMinX - 0.30, gMaxY + 0.25]]) {
    const geom = new THREE.BufferGeometry().setFromPoints([
      new THREE.Vector3(gx, gZ0, -gy),
      new THREE.Vector3(gx, gZ1, -gy),
    ]);
    const line = new THREE.Line(geom, mats.guideLine);
    line.computeLineDistances();
    guideGroup.add(line);
  }
  root.add(guideGroup);

  const floorGroups = new Map();
  const furnitureGroups = new Map();
  const labelGroups = new Map();
  const roomEntries = new Map();
  const pickables = [];
  let balcony2FGroup = null;

  for (const fl of data.floors) {
    const fg = new THREE.Group();
    fg.name = `MainInterior_Floor${fl.floor}`;
    const furnG = new THREE.Group();
    furnG.name = `MainInterior_Furniture_F${fl.floor}`;
    const lblG = new THREE.Group();
    lblG.name = `MainInterior_Labels_F${fl.floor}`;

    // 2층 슬래브 하판(외벽 내측으로 inset해 1층 돌림띠와 Z-fighting 방지) + 예비 발코니(본관 전용)
    if (fl.floor === 2) {
      for (const [x0, x1, y0, y1] of data.footprint.sections) {
        addCadBox(fg, x0 + 0.25, x1 - 0.25, y0 + 0.25, y1 - 0.25, fl.floorZ - 0.26, fl.floorZ - 0.04, mats.slabUnderside, true);
      }
      if (!isMedSchool) {
        balcony2FGroup = buildSecondFloorBalcony(data.footprint, fl.floorZ, mats);
        fg.add(balcony2FGroup);
      }
    }

    // 실별 바닥판 + 클릭·하이라이트 메시 + 이름표 + 집기
    for (const room of fl.rooms) {
      const catColor = data.categories?.[room.category]?.color || '#d49a52';
      const rects = [room.rect, ...(room.extraRects || [])];
      const hlMeshes = [];
      const hovMeshes = [];
      const borderLines = [];

      for (const [rx0, ry0, rx1, ry1] of rects) {
        const w = Math.abs(rx1 - rx0);
        const d = Math.abs(ry1 - ry0);
        const fMat = mats.floorFor(room.finish, w, d);
        const fMesh = addCadBox(fg, rx0, rx1, ry0, ry1, fl.floorZ - 0.045, fl.floorZ + 0.015, fMat, false);
        if (fMesh) {
          fMesh.userData.interiorRoomId = room.id;
          pickables.push(fMesh);
        }

        // 선택·호버 오버레이
        const planeGeom = new THREE.PlaneGeometry(Math.max(0.1, w - 0.16), Math.max(0.1, d - 0.16));
        planeGeom.rotateX(-Math.PI / 2);
        const cx = (rx0 + rx1) * 0.5;
        const cz = -((ry0 + ry1) * 0.5);

        const hl = new THREE.Mesh(planeGeom, mats.highlightFill);
        hl.position.set(cx, fl.floorZ + 0.035, cz);
        hl.visible = false;
        fg.add(hl);
        hlMeshes.push(hl);

        const hv = new THREE.Mesh(planeGeom, mats.hoverFill);
        hv.position.set(cx, fl.floorZ + 0.03, cz);
        hv.visible = false;
        fg.add(hv);
        hovMeshes.push(hv);

        const p0 = new THREE.Vector3(rx0 + 0.14, fl.floorZ + 0.05, -(ry0 + 0.14));
        const p1 = new THREE.Vector3(rx1 - 0.14, fl.floorZ + 0.05, -(ry0 + 0.14));
        const p2 = new THREE.Vector3(rx1 - 0.14, fl.floorZ + 0.05, -(ry1 - 0.14));
        const p3 = new THREE.Vector3(rx0 + 0.14, fl.floorZ + 0.05, -(ry1 - 0.14));
        const bGeom = new THREE.BufferGeometry().setFromPoints([p0, p1, p2, p3, p0]);
        const bLine = new THREE.Line(bGeom, mats.highlightLine);
        bLine.visible = false;
        fg.add(bLine);
        borderLines.push(bLine);
      }

      // 가구·집기 실루엣 (토글 가능)
      for (const fi of (room.furniture || [])) {
        buildFurnitureItem(furnG, fi, fl.floorZ + 0.01, mats);
      }

      // CSS2D 실 이름표
      const div = document.createElement('div');
      div.className = 'label-3d main-int-room-tag';
      div.style.borderLeftColor = catColor;
      div.textContent = room.shortLabel || room.nameKo;
      const hanjaTag = room.nameHanja ? `(${room.nameHanja})` : '';
      div.title = `${room.floor}층 ${room.nameKo}${hanjaTag} — 클릭하여 상세 보기`;
      div.style.pointerEvents = 'auto';
      div.style.cursor = 'pointer';
      div.addEventListener('click', (e) => {
        e.stopPropagation();
        if (onSelectRoom) onSelectRoom(room.id);
      });
      const lblObj = new CSS2DObject(div);
      lblObj.position.set(room.labelPos[0], fl.floorZ + 1.25, -room.labelPos[1]);
      lblG.add(lblObj);

      roomEntries.set(room.id, { room, floor: fl.floor, hlMeshes, hovMeshes, borderLines, lblObj, div });
    }

    // 벽체 및 개구부 (1층 외벽은 기단 물끊기부터, 2층 외벽은 1층 클리핑 상단부터 올려 빈틈 제거)
    const extBaseZ = fl.floor === 1 ? (data.plinthTopZ ?? 0.76) : (data.clip2FY ?? 6.06);
    for (const w of fl.walls) {
      buildWallWithOpenings(fg, w, fl.floorZ, fl.cutHeight, mats, extBaseZ, extStyle);
    }

    // 원형 기둥 (1층 약수납대기실)
    for (const col of (fl.columns || [])) {
      const cGeom = new THREE.CylinderGeometry(col.r, col.r, col.h, 16);
      const cMesh = new THREE.Mesh(cGeom, [mats.woodStair, mats.cutCap, mats.woodStair]);
      cMesh.position.set(col.x, fl.floorZ + col.h * 0.5, -col.y);
      cMesh.castShadow = true;
      cMesh.receiveShadow = true;
      fg.add(cMesh);
    }

    // 목조 계단실
    for (const st of (fl.stairs || [])) {
      buildStaircase(fg, st, mats);
    }

    fg.add(furnG);
    fg.add(lblG);
    root.add(fg);

    floorGroups.set(fl.floor, fg);
    furnitureGroups.set(fl.floor, furnG);
    labelGroups.set(fl.floor, lblG);
  }

  let currentMode = '1f'; // '1f' | '2f' | 'split'
  let visible = false;
  let showLabels = true;
  let showFurniture = true;
  let useReal1FShell = false;
  let selectedId = null;
  let hoveredId = null;

  function syncLabels() {
    for (const [flNum, lg] of labelGroups.entries()) {
      const fg = floorGroups.get(flNum);
      const flActive = visible && Boolean(fg?.visible);
      lg.visible = flActive && showLabels;
      for (const ch of lg.children) {
        ch.visible = flActive && showLabels;
        if (ch.element) {
          ch.element.style.display = (flActive && showLabels) ? 'block' : 'none';
        }
      }
    }
  }

  function syncSelectionVisuals() {
    for (const [rid, entry] of roomEntries.entries()) {
      const isSel = rid === selectedId;
      const isHov = rid === hoveredId && !isSel;
      for (const m of entry.hlMeshes) m.visible = isSel;
      for (const l of entry.borderLines) l.visible = isSel;
      for (const m of entry.hovMeshes) m.visible = isHov;
      entry.div.classList.toggle('active', isSel);
    }
  }

  function applyState() {
    root.visible = visible;
    const f1 = floorGroups.get(1);
    const f2 = floorGroups.get(2);
    if (!visible) {
      syncLabels();
      return;
    }
    if (currentMode === '1f') {
      plinthGroup.visible = true;
      shell1FGroup.visible = false;
      if (balcony2FGroup) balcony2FGroup.visible = false;
      guideGroup.visible = false;
      if (f1) { f1.visible = true; f1.position.y = 0; }
      if (f2) { f2.visible = false; f2.position.y = 0; }
    } else if (currentMode === '2f') {
      plinthGroup.visible = false;
      shell1FGroup.visible = !useReal1FShell;
      if (balcony2FGroup) balcony2FGroup.visible = !useReal1FShell;
      guideGroup.visible = false;
      if (f1) { f1.visible = false; f1.position.y = 0; }
      if (f2) { f2.visible = true; f2.position.y = 0; }
    } else {
      // 'split': 1·2층 분해 동시 보기
      plinthGroup.visible = true;
      shell1FGroup.visible = false;
      if (balcony2FGroup) balcony2FGroup.visible = true;
      guideGroup.visible = true;
      if (f1) { f1.visible = true; f1.position.y = 0; }
      if (f2) { f2.visible = true; f2.position.y = EXPLODE_LIFT_M; }
    }
    for (const fg of furnitureGroups.values()) fg.visible = showFurniture;
    syncLabels();
    syncSelectionVisuals();
  }

  function setState({ show, mode, labels, furniture, useReal1FShell: real1F } = {}) {
    if (show !== undefined) visible = Boolean(show);
    if (mode !== undefined && (mode === '1f' || mode === '2f' || mode === 'split')) currentMode = mode;
    if (labels !== undefined) showLabels = Boolean(labels);
    if (furniture !== undefined) showFurniture = Boolean(furniture);
    if (real1F !== undefined) useReal1FShell = Boolean(real1F);
    applyState();
  }

  function setSelectedRoom(rid) {
    selectedId = rid && roomEntries.has(rid) ? rid : null;
    syncSelectionVisuals();
  }

  function setHoveredRoom(rid) {
    const next = rid && roomEntries.has(rid) ? rid : null;
    if (next === hoveredId) return false;
    hoveredId = next;
    syncSelectionVisuals();
    return true;
  }

  function getActivePickables() {
    if (!visible) return [];
    return pickables.filter((m) => {
      let cur = m;
      while (cur) {
        if (!cur.visible) return false;
        cur = cur.parent;
      }
      return true;
    });
  }

  function getRoom(rid) {
    return roomEntries.get(rid)?.room || null;
  }

  function getRoomWorldCenter(rid) {
    const entry = roomEntries.get(rid);
    if (!entry) return null;
    const fg = floorGroups.get(entry.floor);
    const fl = data.floors.find((f) => f.floor === entry.floor);
    const yLocal = (fl?.floorZ ?? 0.82) + 1.0;
    const v = new THREE.Vector3(entry.room.labelPos[0], yLocal, -entry.room.labelPos[1]);
    root.updateMatrixWorld(true);
    return fg ? v.applyMatrix4(fg.matrixWorld) : v.applyMatrix4(root.matrixWorld);
  }

  function dispose() {
    root.traverse((obj) => {
      if (obj.element && obj.element.parentNode) obj.element.parentNode.removeChild(obj.element);
      if (obj.geometry) obj.geometry.dispose();
      if (obj.material) {
        const arr = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of arr) {
          if (m.map && !Object.values(mats.textures).includes(m.map)) m.map.dispose();
          m.dispose();
        }
      }
    });
    for (const tex of Object.values(mats.textures)) tex.dispose();
  }

  applyState();

  return {
    root,
    setState,
    setSelectedRoom,
    setHoveredRoom,
    getActivePickables,
    getRoom,
    getRoomWorldCenter,
    dispose,
  };
}
