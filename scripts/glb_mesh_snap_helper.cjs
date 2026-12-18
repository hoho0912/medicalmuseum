const fs = require("fs");
const path = require("path");

function requireGltfDep(modName) {
  try {
    return require(modName);
  } catch (err) {
    if (!err || err.code !== "MODULE_NOT_FOUND") throw err;
  }
  const rootDir = path.resolve(__dirname, "..");
  const candidates = [
    path.join(rootDir, "node_modules"),
    path.join(rootDir, "viewer", "node_modules"),
    "/Users/hosan_korea/Library/Application Support/orca/agy-sessions/c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/scratch/gltf-tools/node_modules",
  ];
  const sessionsRoot = path.join(
    process.env.HOME || "/Users/hosan_korea",
    "Library/Application Support/orca/agy-sessions"
  );
  if (fs.existsSync(sessionsRoot)) {
    for (const sess of fs.readdirSync(sessionsRoot)) {
      const brainDir = path.join(sessionsRoot, sess, "brain");
      if (!fs.existsSync(brainDir)) continue;
      for (const conv of fs.readdirSync(brainDir)) {
        const nm = path.join(brainDir, conv, "scratch", "gltf-tools", "node_modules");
        if (!candidates.includes(nm)) candidates.push(nm);
      }
    }
  }
  for (const base of candidates) {
    const target = path.join(base, modName);
    if (fs.existsSync(target)) {
      return require(target);
    }
  }
  return require(modName);
}

const { NodeIO } = requireGltfDep("@gltf-transform/core");
const { ALL_EXTENSIONS } = requireGltfDep("@gltf-transform/extensions");
const draco3d = requireGltfDep("draco3dgltf");

function matMul(A, B) {
  const C = new Array(16).fill(0);
  for (let c = 0; c < 4; c++)
    for (let r = 0; r < 4; r++) {
      let s = 0;
      for (let k = 0; k < 4; k++) s += A[k * 4 + r] * B[c * 4 + k];
      C[c * 4 + r] = s;
    }
  return C;
}

function quatToMat(q, t, s) {
  const [x, y, z, w] = q || [0, 0, 0, 1];
  const [tx, ty, tz] = t || [0, 0, 0];
  const [sx, sy, sz] = s || [1, 1, 1];
  const x2 = x + x, y2 = y + y, z2 = z + z;
  const xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2;
  const wx = w * x2, wy = w * y2, wz = w * z2;
  return [
    (1 - (yy + zz)) * sx, (xy + wz) * sx, (xz - wy) * sx, 0,
    (xy - wz) * sy, (1 - (xx + zz)) * sy, (yz + wx) * sy, 0,
    (xz + wy) * sz, (yz - wx) * sz, (1 - (xx + yy)) * sz, 0,
    tx, ty, tz, 1,
  ];
}

function nodeLocalMat(n) {
  const m = n.getMatrix();
  return (m && m.length === 16) ? Array.from(m) : quatToMat(n.getRotation(), n.getTranslation(), n.getScale());
}

function getWorldMatrix(n) {
  let mat = nodeLocalMat(n);
  let p = n.getParentNode ? n.getParentNode() : null;
  while (p) { mat = matMul(nodeLocalMat(p), mat); p = p.getParentNode ? p.getParentNode() : null; }
  return mat;
}

function closestOnTri(p, a, b, c) {
  const ab = [b[0]-a[0], b[1]-a[1], b[2]-a[2]], ac = [c[0]-a[0], c[1]-a[1], c[2]-a[2]];
  const ap = [p[0]-a[0], p[1]-a[1], p[2]-a[2]];
  const d1 = ab[0]*ap[0]+ab[1]*ap[1]+ab[2]*ap[2], d2 = ac[0]*ap[0]+ac[1]*ap[1]+ac[2]*ap[2];
  if (d1 <= 0 && d2 <= 0) return a;
  const bp = [p[0]-b[0], p[1]-b[1], p[2]-b[2]];
  const d3 = ab[0]*bp[0]+ab[1]*bp[1]+ab[2]*bp[2], d4 = ac[0]*bp[0]+ac[1]*bp[1]+ac[2]*bp[2];
  if (d3 >= 0 && d4 <= d3) return b;
  const vc = d1*d4 - d3*d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1/(d1-d3); return [a[0]+v*ab[0], a[1]+v*ab[1], a[2]+v*ab[2]]; }
  const cp = [p[0]-c[0], p[1]-c[1], p[2]-c[2]];
  const d5 = ab[0]*cp[0]+ab[1]*cp[1]+ab[2]*cp[2], d6 = ac[0]*cp[0]+ac[1]*cp[1]+ac[2]*cp[2];
  if (d6 >= 0 && d5 <= d6) return c;
  const vb = d5*d2 - d1*d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2/(d2-d6); return [a[0]+w*ac[0], a[1]+w*ac[1], a[2]+w*ac[2]]; }
  const va = d3*d6 - d5*d4;
  if (va <= 0 && (d4-d3) >= 0 && (d5-d6) >= 0) {
    const w = (d4-d3)/((d4-d3)+(d5-d6));
    return [b[0]+w*(c[0]-b[0]), b[1]+w*(c[1]-b[1]), b[2]+w*(c[2]-b[2])];
  }
  const den = 1.0/(va+vb+vc), v = vb*den, w = vc*den;
  return [a[0]+ab[0]*v+ac[0]*w, a[1]+ab[1]*v+ac[1]*w, a[2]+ab[2]*v+ac[2]*w];
}

(async () => {
  const cfg = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
  const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
    "draco3d.decoder": await draco3d.createDecoderModule(),
  });
  const cache = {};
  for (const [rel, abs] of Object.entries(cfg.glbs)) {
    const doc = await io.read(abs);
    const root = doc.getRoot();
    const entries = [];
    for (const node of root.listNodes()) {
      const mesh = node.getMesh();
      if (mesh) entries.push({ name: node.getName() || "", mesh, wm: getWorldMatrix(node) });
    }
    if (!entries.length)
      for (const mesh of root.listMeshes()) entries.push({ name: mesh.getName() || "", mesh, wm: [1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1] });
    const buildVariant = (hideTurret) => {
      const pts = [], tris = [];
      for (const { name, mesh, wm } of entries) {
        if (hideTurret && name.includes("OctagonalTurret")) continue;
        for (const prim of mesh.listPrimitives()) {
          const posAcc = prim.getAttribute("POSITION");
          if (!posAcc) continue;
          const n = posAcc.getCount(), base = pts.length, v = [0, 0, 0];
          for (let i = 0; i < n; i++) {
            posAcc.getElement(i, v);
            pts.push([
              wm[0]*v[0]+wm[4]*v[1]+wm[8]*v[2]+wm[12],
              wm[1]*v[0]+wm[5]*v[1]+wm[9]*v[2]+wm[13],
              wm[2]*v[0]+wm[6]*v[1]+wm[10]*v[2]+wm[14],
            ]);
          }
          const idx = prim.getIndices();
          const tc = idx ? Math.floor(idx.getCount()/3) : Math.floor(n/3);
          for (let t = 0; t < tc; t++) {
            tris.push([
              base + (idx ? idx.getScalar(t*3) : t*3),
              base + (idx ? idx.getScalar(t*3+1) : t*3+1),
              base + (idx ? idx.getScalar(t*3+2) : t*3+2),
            ]);
          }
        }
      }
      return { pts, tris };
    };
    cache[rel] = buildVariant(false);
    if (entries.some((e) => e.name.includes("OctagonalTurret"))) {
      cache[rel + "#no_turret"] = buildVariant(true);
    }
  }
  const out = {};
  for (const q of cfg.queries) {
    const key = (q.hideTurret && cache[q.rel + "#no_turret"]) ? (q.rel + "#no_turret") : q.rel;
    const g = cache[key], lp = q.local;
    let bVD = Infinity, bV = lp;
    for (const v of g.pts) {
      const d = Math.hypot(v[0]-lp[0], v[1]-lp[1], v[2]-lp[2]);
      if (d < bVD) { bVD = d; bV = v; }
    }
    let bSD = Infinity, bS = lp;
    for (const [i0, i1, i2] of g.tris) {
      const cp = closestOnTri(lp, g.pts[i0], g.pts[i1], g.pts[i2]);
      const d = Math.hypot(cp[0]-lp[0], cp[1]-lp[1], cp[2]-lp[2]);
      if (d < bSD) { bSD = d; bS = cp; }
    }
    out[q.key] = { nearestVert: bV, vertDist: bVD, nearestSurf: bS, surfDist: bSD };
  }
  fs.writeFileSync(cfg.outPath, JSON.stringify(out));
})();
