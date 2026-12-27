import * as THREE from 'three';

function makeTex(w, h, drawFn, isData = false) {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  drawFn(ctx, w, h);
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.anisotropy = 8;
  if (!isData) tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

/**
 * High-resolution architectural PBR material library.
 * NOTE: Every building wall geometry uses normalized world-meter UV mapping
 * (u = meters / tileW, v = meters / tileH) so textures NEVER stretch or smear into stripes.
 * Each texture below specifies its physical real-world tile size in meters (tileW, tileH).
 */
export function createBuildingMaterials() {
  // 1. Neo-Renaissance Crimson Brick + Classical Arched Limestone Windows (tile = 12m wide × 10m tall = 2 floors)
  const heritageColor = makeTex(1024, 512, (ctx, w, h) => {
    // Rich warm terracotta red brick base
    ctx.fillStyle = '#a84f3d';
    ctx.fillRect(0, 0, w, h);
    // Subtle brick courses with natural tone variation
    const rows = 44;
    const rh = h / rows;
    for (let r = 0; r < rows; r++) {
      const y = r * rh;
      ctx.fillStyle = r % 2 === 0 ? 'rgba(65, 22, 14, 0.14)' : 'rgba(220, 145, 110, 0.08)';
      ctx.fillRect(0, y, w, 1.5);
      const off = (r % 2) * 18;
      for (let x = off; x < w; x += 36) {
        if ((r * 7 + x) % 5 === 0) {
          ctx.fillStyle = 'rgba(72, 24, 15, 0.16)';
          ctx.fillRect(x, y, 34, rh - 1.5);
        }
        ctx.fillStyle = 'rgba(225, 212, 195, 0.12)';
        ctx.fillRect(x, y, 1.5, rh);
      }
    }

    // White granite architectural stringcourses (cornice top, mid belt course, rusticated plinth bottom)
    const drawStoneBand = (y, bh, rusticated = false) => {
      ctx.fillStyle = '#ddd6c7';
      ctx.fillRect(0, y, w, bh);
      ctx.fillStyle = 'rgba(70, 62, 50, 0.28)';
      ctx.fillRect(0, y + bh - 3, w, 3);
      ctx.fillStyle = 'rgba(255, 252, 242, 0.45)';
      ctx.fillRect(0, y, w, 2);
      if (rusticated) {
        ctx.strokeStyle = 'rgba(95, 86, 74, 0.35)';
        ctx.lineWidth = 2;
        for (let bx = 0; bx < w; bx += 64) {
          ctx.strokeRect(bx, y + 2, 64, bh * 0.5);
          ctx.strokeRect(bx + 32, y + bh * 0.5, 64, bh * 0.5 - 2);
        }
      }
    };
    drawStoneBand(0, 26, false);          // top eave frieze/cornice
    drawStoneBand(h * 0.48, 22, false);   // 1F-2F stone belt course
    drawStoneBand(h - 62, 62, true);      // rusticated granite base plinth

    // 4 Classical window bays per 12m (3.0m bay spacing, matching report3!)
    const bays = 4;
    const bw = w / bays;
    for (let i = 0; i < bays; i++) {
      const cx = i * bw + bw * 0.5;
      // Subtle brick pilaster shadow between bays
      ctx.fillStyle = 'rgba(42, 16, 12, 0.14)';
      ctx.fillRect(i * bw, 26, 8, h - 88);

      // Upper floor (2F) arched window with granite keystone & sill
      const uy = 54, uw = 104, uh = 152;
      ctx.fillStyle = '#e6dfd0';
      ctx.beginPath();
      ctx.arc(cx, uy + uw * 0.5, uw * 0.5 + 10, Math.PI, 0);
      ctx.lineTo(cx + uw * 0.5 + 10, uy + uh);
      ctx.lineTo(cx - uw * 0.5 - 10, uy + uh);
      ctx.closePath();
      ctx.fill();
      // Keystone accent
      ctx.fillStyle = '#f2ece0';
      ctx.fillRect(cx - 10, uy - 12, 20, 24);
      // Recessed dark window glass + subtle sky reflection gradient
      const grad2 = ctx.createLinearGradient(cx, uy, cx, uy + uh);
      grad2.addColorStop(0, '#1e2c35');
      grad2.addColorStop(0.55, '#2b404c');
      grad2.addColorStop(1, '#1a242b');
      ctx.fillStyle = grad2;
      ctx.beginPath();
      ctx.arc(cx, uy + uw * 0.5, uw * 0.46, Math.PI, 0);
      ctx.lineTo(cx + uw * 0.46, uy + uh - 6);
      ctx.lineTo(cx - uw * 0.46, uy + uh - 6);
      ctx.closePath();
      ctx.fill();
      // Crisp white wooden sash muntins
      ctx.fillStyle = '#ece6d8';
      ctx.fillRect(cx - 3, uy + 4, 6, uh - 10);
      ctx.fillRect(cx - uw * 0.46, uy + uw * 0.5, uw * 0.92, 5);
      ctx.fillRect(cx - uw * 0.46, uy + uh * 0.65, uw * 0.92, 4);
      // Protruding granite window sill
      ctx.fillStyle = '#ede7da';
      ctx.fillRect(cx - uw * 0.5 - 16, uy + uh - 2, uw + 32, 12);
      ctx.fillStyle = 'rgba(40, 20, 15, 0.35)';
      ctx.fillRect(cx - uw * 0.5 - 16, uy + uh + 10, uw + 32, 6);

      // Lower floor (1F) tall segmental-arch window
      const ly = h * 0.54, lw = 104, lh = 152;
      ctx.fillStyle = '#e5ded0';
      ctx.fillRect(cx - lw * 0.5 - 10, ly - 8, lw + 20, lh + 10);
      ctx.fillStyle = grad2;
      ctx.fillRect(cx - lw * 0.45, ly + 4, lw * 0.9, lh - 8);
      ctx.fillStyle = '#ece6d8';
      ctx.fillRect(cx - 3, ly + 4, 6, lh - 8);
      ctx.fillRect(cx - lw * 0.45, ly + lh * 0.42, lw * 0.9, 5);
      ctx.fillRect(cx - lw * 0.45, ly + lh * 0.72, lw * 0.9, 4);
      ctx.fillStyle = '#ede7da';
      ctx.fillRect(cx - lw * 0.5 - 16, ly + lh, lw + 32, 12);
    }
  });

  const heritageBump = makeTex(512, 256, (ctx, w, h) => {
    ctx.fillStyle = '#808080';
    ctx.fillRect(0, 0, w, h);
    ctx.fillStyle = '#c8c8c8';
    ctx.fillRect(0, 0, w, 14);
    ctx.fillRect(0, h * 0.48, w, 12);
    ctx.fillRect(0, h - 32, w, 32);
    const bw = w / 4;
    for (let i = 0; i < 4; i++) {
      const cx = i * bw + bw * 0.5;
      ctx.fillStyle = '#202020';
      ctx.fillRect(cx - 24, 28, 48, 72);
      ctx.fillRect(cx - 24, h * 0.55, 48, 72);
    }
  }, true);

  // 2. Single-Story Colonial Brick Ward / Annex Facade (tile = 12m × 6.2m = 1 high floor)
  const wardBrickTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#b45c47';
    ctx.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 12) {
      ctx.fillStyle = 'rgba(65, 22, 14, 0.14)';
      ctx.fillRect(0, y, w, 2);
    }
    // White wooden eave frieze & granite base
    ctx.fillStyle = '#e3dccd';
    ctx.fillRect(0, 0, w, 34);
    ctx.fillStyle = '#d3cbbd';
    ctx.fillRect(0, h - 82, w, 82);
    ctx.fillStyle = 'rgba(60, 50, 42, 0.35)';
    ctx.fillRect(0, h - 84, w, 4);
    // 4 tall wood-framed hospital ward windows
    const bw = w / 4;
    for (let i = 0; i < 4; i++) {
      const cx = i * bw + bw * 0.5;
      ctx.fillStyle = '#e9e3d5';
      ctx.fillRect(cx - 56, 86, 112, 260);
      ctx.fillStyle = '#24353f';
      ctx.fillRect(cx - 46, 98, 92, 236);
      // 6-pane colonial sash bars
      ctx.fillStyle = '#ece6d8';
      ctx.fillRect(cx - 3, 98, 6, 236);
      ctx.fillRect(cx - 46, 174, 92, 6);
      ctx.fillRect(cx - 46, 254, 92, 5);
      // Stone lintel & sill
      ctx.fillStyle = '#dfd8c8';
      ctx.fillRect(cx - 64, 72, 128, 16);
      ctx.fillRect(cx - 64, 344, 128, 16);
    }
  });

  // 3. Keijo Imperial Univ. 1926 Scratch-Tile Pilaster Facade (의과대학행정관 / 예술가의 집)
  // tile = 14m × 12m = 3 stories
  const tileUnivTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#8b7359';
    ctx.fillRect(0, 0, w, h);
    // Scratch-tile vertical texture grain
    for (let x = 0; x < w; x += 6) {
      ctx.fillStyle = x % 12 === 0 ? 'rgba(35, 25, 18, 0.12)' : 'rgba(235, 220, 195, 0.06)';
      ctx.fillRect(x, 0, 2, h);
    }
    ctx.fillStyle = '#d3c8b6';
    ctx.fillRect(0, 0, w, 24);
    ctx.fillRect(0, h - 42, w, 42);
    const floors = 3;
    const fh = (h - 66) / floors;
    const bays = 5;
    const bw = w / bays;
    for (let i = 0; i < bays; i++) {
      // Rhythmic vertical brick/stone pilasters spanning full height
      ctx.fillStyle = '#9c8367';
      ctx.fillRect(i * bw, 24, 24, h - 66);
      ctx.fillStyle = 'rgba(30, 22, 16, 0.25)';
      ctx.fillRect(i * bw + 24, 24, 6, h - 66);
      for (let f = 0; f < floors; f++) {
        const fy = 24 + f * fh;
        const wx = i * bw + 38;
        const ww = bw - 54;
        const wh = fh * 0.66;
        ctx.fillStyle = '#d9cfc0';
        ctx.fillRect(wx - 4, fy + 16, ww + 8, wh + 8);
        ctx.fillStyle = '#243139';
        ctx.fillRect(wx, fy + 20, ww, wh);
        ctx.fillStyle = '#cfc6b5';
        ctx.fillRect(wx + ww * 0.33, fy + 20, 3, wh);
        ctx.fillRect(wx + ww * 0.66, fy + 20, 3, wh);
        ctx.fillRect(wx, fy + 20 + wh * 0.5, ww, 4);
      }
    }
  });

  // 4. White Timber Clapboard Neo-Classical Facade (구 공업전습소 본관, 1908)
  const whiteTimberTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#dde0e2';
    ctx.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 10) {
      ctx.fillStyle = 'rgba(110, 118, 126, 0.22)';
      ctx.fillRect(0, y, w, 2);
    }
    ctx.fillStyle = '#c4c9cc';
    ctx.fillRect(0, h - 46, w, 46);
    ctx.fillRect(0, h * 0.5, w, 14);
    const bw = w / 4;
    for (let i = 0; i < 4; i++) {
      const cx = i * bw + bw * 0.5;
      for (const wy of [44, h * 0.56]) {
        ctx.fillStyle = '#f3f5f6';
        ctx.fillRect(cx - 48, wy - 6, 96, 166);
        ctx.fillStyle = '#2f4350';
        ctx.fillRect(cx - 40, wy + 2, 80, 150);
        ctx.fillStyle = '#eef1f2';
        ctx.fillRect(cx - 2, wy + 2, 4, 150);
        ctx.fillRect(cx - 40, wy + 52, 80, 4);
        ctx.fillRect(cx - 40, wy + 102, 80, 4);
      }
    }
  });

  // 5. Modern Hospital Precast + Glazing Curtain Wall (tile = 16m × 13.2m = 4 floors @ 3.3m/floor)
  const modernHospitalTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#cbd4d6';
    ctx.fillRect(0, 0, w, h);
    const floors = 4;
    const fh = h / floors;
    for (let f = 0; f < floors; f++) {
      const fy = f * fh;
      // Precast concrete spandrel panel
      ctx.fillStyle = '#d3dbdc';
      ctx.fillRect(0, fy, w, fh * 0.44);
      ctx.fillStyle = 'rgba(65, 78, 84, 0.16)';
      ctx.fillRect(0, fy + fh * 0.41, w, 4);
      // Continuous reflective blue-slate ribbon glass
      const g = ctx.createLinearGradient(0, fy + fh * 0.44, 0, fy + fh);
      g.addColorStop(0, '#233b48');
      g.addColorStop(0.5, '#355666');
      g.addColorStop(1, '#1e323d');
      ctx.fillStyle = g;
      ctx.fillRect(0, fy + fh * 0.44, w, fh * 0.54);
      // Vertical aluminum mullions every 2m (8 bays / 16m)
      for (let x = 0; x < w; x += 128) {
        ctx.fillStyle = '#b4c0c2';
        ctx.fillRect(x, fy, 10, fh);
        ctx.fillStyle = 'rgba(205, 224, 232, 0.35)';
        ctx.fillRect(x + 64, fy + fh * 0.44, 4, fh * 0.54);
      }
    }
  });

  // 6. Modern Dark Glass Hospital (암병원 / 치과병원 / 의학연구혁신센터)
  const darkModernTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#5c6a68';
    ctx.fillRect(0, 0, w, h);
    const floors = 4;
    const fh = h / floors;
    for (let f = 0; f < floors; f++) {
      const fy = f * fh;
      ctx.fillStyle = '#6c7974';
      ctx.fillRect(0, fy, w, fh * 0.34);
      ctx.fillStyle = '#253740';
      ctx.fillRect(0, fy + fh * 0.34, w, fh * 0.64);
      for (let x = 0; x < w; x += 96) {
        ctx.fillStyle = '#7b8783';
        ctx.fillRect(x, fy, 8, fh);
        ctx.fillStyle = 'rgba(180, 210, 218, 0.16)';
        ctx.fillRect(x + 12, fy + fh * 0.38, 28, fh * 0.56);
      }
    }
  });

  // 7. Joseon Palace Timber Pillars + White Plaster + Changhoji Lattice (tile = 12m × 5.5m)
  const palaceTex = makeTex(1024, 512, (ctx, w, h) => {
    ctx.fillStyle = '#e3dac6';
    ctx.fillRect(0, 0, w, h);
    // Granite stylobate base (기단)
    ctx.fillStyle = '#b8b1a2';
    ctx.fillRect(0, h - 108, w, 108);
    ctx.strokeStyle = 'rgba(65, 58, 48, 0.35)';
    ctx.lineWidth = 3;
    for (let x = 0; x < w; x += 85) {
      ctx.strokeRect(x, h - 106, 85, 52);
      ctx.strokeRect(x + 42, h - 54, 85, 52);
    }
    // Dancheong upper lintel band (창방/평방)
    ctx.fillStyle = '#3a624b';
    ctx.fillRect(0, 0, w, 42);
    ctx.fillStyle = '#8b3526';
    ctx.fillRect(0, 42, w, 24);
    // Crimson round pillars (주기둥) & lattice wooden doors (분합문)
    const bays = 4;
    const bw = w / bays;
    for (let i = 0; i < bays; i++) {
      const bx = i * bw;
      ctx.fillStyle = '#823426';
      ctx.fillRect(bx, 42, 34, h - 150);
      ctx.fillStyle = 'rgba(30, 10, 6, 0.25)';
      ctx.fillRect(bx + 26, 42, 8, h - 150);
      // Center lattice door panel
      const dx = bx + 54, dw = bw - 74, dy = 110, dh = h - 224;
      ctx.fillStyle = '#5a3d28';
      ctx.fillRect(dx, dy, dw, dh);
      ctx.fillStyle = '#efe7d5';
      ctx.fillRect(dx + 10, dy + 10, dw - 20, dh * 0.65);
      // Grid muntins (띠살문)
      ctx.fillStyle = '#5a3d28';
      for (let gx = dx + 10; gx <= dx + dw - 10; gx += 26) ctx.fillRect(gx, dy + 10, 3, dh * 0.65);
      for (let gy = dy + 10; gy <= dy + 10 + dh * 0.65; gy += 28) ctx.fillRect(dx + 10, gy, dw - 20, 3);
    }
  });

  // 8. Urban Context Warm Plaster + Subtle Window Grid (tile = 12m × 10m = 3 floors)
  const contextTex = makeTex(512, 512, (ctx, w, h) => {
    ctx.fillStyle = '#cec8bc';
    ctx.fillRect(0, 0, w, h);
    const floors = 3;
    const fh = h / floors;
    for (let f = 0; f < floors; f++) {
      const fy = f * fh;
      ctx.fillStyle = 'rgba(70, 66, 58, 0.14)';
      ctx.fillRect(0, fy, w, 5);
      for (let c = 0; c < 4; c++) {
        ctx.fillStyle = '#57646c';
        ctx.fillRect(c * 128 + 24, fy + 44, 78, fh * 0.52);
        ctx.fillStyle = 'rgba(230, 232, 226, 0.35)';
        ctx.fillRect(c * 128 + 62, fy + 44, 3, fh * 0.52);
      }
    }
  });

  // 9. Slate / Standing-Seam Copper-Gray Roof Texture
  const roofSlateTex = makeTex(512, 512, (ctx, w, h) => {
    ctx.fillStyle = '#3f454c';
    ctx.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 20) {
      ctx.fillStyle = y % 40 === 0 ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.16)';
      ctx.fillRect(0, y, w, 4);
      const off = (y / 20) % 2 === 0 ? 0 : 18;
      ctx.fillStyle = 'rgba(0,0,0,0.22)';
      for (let x = off; x < w; x += 36) ctx.fillRect(x, y, 2, 20);
    }
  });

  // 10. Korean Traditional Matte Clay Giwa Roof Tile Texture (무광 토기 기와골)
  const giwaTex = makeTex(512, 512, (ctx, w, h) => {
    ctx.fillStyle = '#3b3c3f';
    ctx.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 18) {
      const g = ctx.createLinearGradient(x, 0, x + 18, 0);
      g.addColorStop(0, '#2c2d30');
      g.addColorStop(0.5, '#46474a');
      g.addColorStop(1, '#2b2c2e');
      ctx.fillStyle = g;
      ctx.fillRect(x, 0, 18, h);
    }
    for (let y = 0; y < h; y += 28) {
      ctx.fillStyle = 'rgba(20, 20, 22, 0.28)';
      ctx.fillRect(0, y, w, 3);
    }
  });

  // 11. Naksan City Wall Granite Masonry
  const graniteWallTex = makeTex(512, 256, (ctx, w, h) => {
    ctx.fillStyle = '#9e978a';
    ctx.fillRect(0, 0, w, h);
    ctx.strokeStyle = 'rgba(55, 50, 42, 0.45)';
    ctx.lineWidth = 3;
    for (let r = 0; r < 6; r++) {
      const y = r * (h / 6);
      const off = (r % 2) * 32;
      for (let x = -32 + off; x < w; x += 64) {
        ctx.fillStyle = (r + x) % 3 === 0 ? '#a8a193' : '#948d80';
        ctx.fillRect(x + 2, y + 2, 60, h / 6 - 4);
        ctx.strokeRect(x, y, 64, h / 6);
      }
    }
  });
  graniteWallTex.repeat.set(8, 1);

  return {
    heritageWall: new THREE.MeshStandardMaterial({
      map: heritageColor,
      bumpMap: heritageBump,
      bumpScale: 0.14,
      roughness: 0.72,
      metalness: 0.04,
    }),
    wardBrick: new THREE.MeshStandardMaterial({
      map: wardBrickTex,
      roughness: 0.76,
      metalness: 0.04,
    }),
    tileUniv: new THREE.MeshStandardMaterial({
      map: tileUnivTex,
      roughness: 0.74,
      metalness: 0.05,
    }),
    whiteTimber: new THREE.MeshStandardMaterial({
      map: whiteTimberTex,
      roughness: 0.68,
      metalness: 0.03,
    }),
    modernHospital: new THREE.MeshStandardMaterial({
      map: modernHospitalTex,
      roughness: 0.42,
      metalness: 0.18,
    }),
    darkModern: new THREE.MeshStandardMaterial({
      map: darkModernTex,
      roughness: 0.36,
      metalness: 0.24,
    }),
    palaceWall: new THREE.MeshStandardMaterial({
      map: palaceTex,
      roughness: 0.80,
      metalness: 0.02,
    }),
    contextWall: new THREE.MeshStandardMaterial({
      map: contextTex,
      roughness: 0.84,
      metalness: 0.04,
    }),
    roofSlate: new THREE.MeshStandardMaterial({
      map: roofSlateTex,
      roughness: 0.58,
      metalness: 0.14,
      side: THREE.DoubleSide,
    }),
    giwaRoof: new THREE.MeshStandardMaterial({
      map: giwaTex,
      roughness: 0.94,
      metalness: 0.0,
      envMapIntensity: 0.08,
      side: THREE.DoubleSide,
    }),
    flatRoof: new THREE.MeshStandardMaterial({
      color: '#737678',
      roughness: 0.90,
      metalness: 0.04,
    }),
    granite: new THREE.MeshStandardMaterial({
      map: graniteWallTex,
      roughness: 0.86,
      metalness: 0.03,
    }),
    copperDome: new THREE.MeshStandardMaterial({
      color: '#46685d',
      roughness: 0.34,
      metalness: 0.48,
    }),
    limestoneTrim: new THREE.MeshStandardMaterial({
      color: '#e6dfd1',
      roughness: 0.68,
      metalness: 0.02,
    }),
    darkMetal: new THREE.MeshStandardMaterial({
      color: '#2c3236',
      roughness: 0.45,
      metalness: 0.55,
    }),
    woodCrimson: new THREE.MeshStandardMaterial({
      color: '#7d3326',
      roughness: 0.78,
      metalness: 0.02,
    }),
    brickPlain: new THREE.MeshStandardMaterial({
      color: '#a94f3d',
      roughness: 0.78,
      metalness: 0.03,
    }),
  };
}
