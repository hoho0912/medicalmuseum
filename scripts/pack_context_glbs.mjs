#!/usr/bin/env node
/**
 * scripts/pack_context_glbs.mjs
 *
 * 주변 마을(category == "context") 개별 GLB 5,060개를 6개 시대 조합별 공간 청크 번들
 * `context_pack_<eraKey>_<idx>.glb` 15개 파일로 통합 패킹하고,
 * 중복 머티리얼·액세서를 정리(dedup)한 뒤 Draco 메시 압축(KHR_draco_mesh_compression)을 적용합니다.
 * 이후 15개 청크 GLB를 재파싱해 5,060개 bid 노드와 메시(primitives > 0) 존재를 전수 검증한 뒤에만
 * 기존 5,060개 개별 context .glb 파일을 삭제하고 viewer/assets/models/manifest.json을 갱신합니다.
 */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const ROOT_DIR = path.resolve(__dirname, '..');
const VIEWER_DIR = path.join(ROOT_DIR, 'viewer');
const MODELS_DIR = path.join(VIEWER_DIR, 'assets', 'models');
const BUILDINGS_PATH = path.join(VIEWER_DIR, 'data', 'buildings.json');
const MANIFEST_PATH = path.join(MODELS_DIR, 'manifest.json');

const GLTF_TOOLS_DIR =
  process.env.GLTF_TOOLS_DIR ||
  '/Users/hosan_korea/Library/Application Support/orca/agy-sessions/c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/scratch/gltf-tools';
const REPORT_OUT_PATH =
  process.env.W2_REPORT_PATH ||
  '/Users/hosan_korea/Library/Application Support/orca/agy-sessions/c2cf262ee9889abce494598de4549ccc/brain/cacd68e4-8386-4921-947c-71ee58692390/scratch/w2_report.json';

const requireFromTools = createRequire(path.join(GLTF_TOOLS_DIR, 'package.json'));
const { Document, NodeIO, PropertyType } = requireFromTools('@gltf-transform/core');
const { ALL_EXTENSIONS, KHRDracoMeshCompression } = requireFromTools('@gltf-transform/extensions');
const { mergeDocuments, dedup, prune, unpartition, draco } = requireFromTools('@gltf-transform/functions');
const draco3d = requireFromTools('draco3dgltf');

const TARGET_VERSION = '2026-12-12-v1025';

const ERA_CHUNK_SPECS = [
  { key: '6,7', tag: 'e67', chunks: 8, expectedCount: 3214 },
  { key: '4,5', tag: 'e45', chunks: 3, expectedCount: 1100 },
  { key: '7', tag: 'e7', chunks: 1, expectedCount: 234 },
  { key: '4', tag: 'e4', chunks: 1, expectedCount: 190 },
  { key: '5', tag: 'e5', chunks: 1, expectedCount: 190 },
  { key: '6', tag: 'e6', chunks: 1, expectedCount: 132 },
];

function resolveViewerAsset(relUrl) {
  const clean = relUrl.split('?')[0].replace(/^\.\//, '');
  return path.join(VIEWER_DIR, clean);
}

/**
 * 공간 좌표(center[0], center[1]) 기준 k개 청크 균등 분할:
 * 4개 이상(8청크: 4x2 격자식 X→Z 재귀 이등분), 3청크(주축 X 정렬 후 Z 보조 정렬 3등분), 1청크(단일).
 */
function splitSpatialChunks(items, numChunks) {
  if (numChunks === 1) {
    const sorted = [...items].sort(
      (a, b) => a.center[0] - b.center[0] || a.center[1] - b.center[1] || a.id.localeCompare(b.id)
    );
    return [sorted];
  }

  if (numChunks === 8) {
    // X축 기준 4개 슬랩으로 균등 분할 후 각 슬랩을 Z축(center[1]) 기준 2등분 -> 8개 2D 공간 청크
    const byX = [...items].sort(
      (a, b) => a.center[0] - b.center[0] || a.center[1] - b.center[1] || a.id.localeCompare(b.id)
    );
    const out = [];
    for (let sx = 0; sx < 4; sx++) {
      const startX = Math.round((sx * byX.length) / 4);
      const endX = Math.round(((sx + 1) * byX.length) / 4);
      const slab = byX
        .slice(startX, endX)
        .sort((a, b) => a.center[1] - b.center[1] || a.center[0] - b.center[0] || a.id.localeCompare(b.id));
      const midZ = Math.round(slab.length / 2);
      out.push(slab.slice(0, midZ));
      out.push(slab.slice(midZ));
    }
    return out;
  }

  // 기본(예: 3청크): X축(center[0]) 주정렬 + Z축(center[1]) 보조정렬 균등 분할
  const sorted = [...items].sort(
    (a, b) => a.center[0] - b.center[0] || a.center[1] - b.center[1] || a.id.localeCompare(b.id)
  );
  const out = [];
  for (let i = 0; i < numChunks; i++) {
    const start = Math.round((i * sorted.length) / numChunks);
    const end = Math.round(((i + 1) * sorted.length) / numChunks);
    out.push(sorted.slice(start, end));
  }
  return out;
}

function isIdentityNode(node) {
  const t = node.getTranslation();
  const r = node.getRotation();
  const s = node.getScale();
  return (
    t[0] === 0 &&
    t[1] === 0 &&
    t[2] === 0 &&
    r[0] === 0 &&
    r[1] === 0 &&
    r[2] === 0 &&
    r[3] === 1 &&
    s[0] === 1 &&
    s[1] === 1 &&
    s[2] === 1
  );
}

async function main() {
  const t0 = Date.now();
  const buildings = JSON.parse(fs.readFileSync(BUILDINGS_PATH, 'utf8'));
  const manifestRaw = JSON.parse(fs.readFileSync(MANIFEST_PATH, 'utf8'));
  const models = manifestRaw.models || {};

  const contextBuildings = [];
  const nonContextBuildings = [];
  for (const b of buildings) {
    if (b.category === 'context') contextBuildings.push(b);
    else nonContextBuildings.push(b);
  }

  if (contextBuildings.length !== 5060) {
    throw new Error(`Expected 5060 context buildings, found ${contextBuildings.length}`);
  }

  // 비주변 건물 GLB 경로 집합 산출 및 겹침 검사
  const nonContextGlbPaths = new Set([path.join(MODELS_DIR, 'daehan_front_plaza.glb')]);
  for (const b of nonContextBuildings) {
    const meta = models[b.id];
    if (!meta || !meta.url) {
      throw new Error(`Non-context building ${b.id} missing manifest entry`);
    }
    nonContextGlbPaths.add(resolveViewerAsset(meta.url));
  }

  const contextOldGlbPaths = new Map(); // bid -> fullPath
  const uniqueOldContextPaths = new Set();
  for (const b of contextBuildings) {
    const meta = models[b.id];
    if (!meta || !meta.url) {
      throw new Error(`Context building ${b.id} missing manifest entry`);
    }
    const fullPath = resolveViewerAsset(meta.url);
    if (nonContextGlbPaths.has(fullPath)) {
      throw new Error(`ABORT: Context building ${b.id} shares GLB with non-context building: ${fullPath}`);
    }
    if (!fs.existsSync(fullPath)) {
      throw new Error(`Missing source context GLB on disk for ${b.id}: ${fullPath}`);
    }
    contextOldGlbPaths.set(b.id, fullPath);
    uniqueOldContextPaths.add(fullPath);
  }

  let beforeTotalBytes = 0;
  for (const p of uniqueOldContextPaths) {
    beforeTotalBytes += fs.statSync(p).size;
  }

  console.log(
    `[1/5] 대상 확인 완료: context=${contextBuildings.length}동, 고유 파일=${uniqueOldContextPaths.size}개, ` +
      `비주변 겹침=0건, 기존 총 용량=${(beforeTotalBytes / (1024 * 1024)).toFixed(2)} MiB (${beforeTotalBytes} bytes)`
  );

  // 시대 조합별 분류
  const byEraKey = new Map();
  for (const b of contextBuildings) {
    const key = [...b.eras].sort((x, y) => x - y).join(',');
    if (!byEraKey.has(key)) byEraKey.set(key, []);
    byEraKey.get(key).push(b);
  }

  const specKeys = new Set(ERA_CHUNK_SPECS.map((s) => s.key));
  for (const k of byEraKey.keys()) {
    if (!specKeys.has(k)) {
      throw new Error(`Unexpected era combination key in context buildings: ${k}`);
    }
  }

  const chunkPlan = [];
  for (const spec of ERA_CHUNK_SPECS) {
    const list = byEraKey.get(spec.key) || [];
    if (list.length !== spec.expectedCount) {
      throw new Error(`Era [${spec.key}] count mismatch: expected ${spec.expectedCount}, got ${list.length}`);
    }
    const slices = splitSpatialChunks(list, spec.chunks);
    slices.forEach((slice, idx) => {
      const idxStr = String(idx).padStart(2, '0');
      const fileName = `context_pack_${spec.tag}_${idxStr}.glb`;
      chunkPlan.push({
        eraKey: spec.key,
        tag: spec.tag,
        chunkIndex: idx,
        fileName,
        relUrl: `./assets/models/${fileName}`,
        outPath: path.join(MODELS_DIR, fileName),
        buildings: slice,
      });
    });
  }

  const plannedTotal = chunkPlan.reduce((acc, c) => acc + c.buildings.length, 0);
  if (chunkPlan.length !== 15 || plannedTotal !== 5060) {
    throw new Error(`Chunk plan mismatch: chunks=${chunkPlan.length}, buildings=${plannedTotal}`);
  }

  // Draco IO 초기화
  const decoderModule = await draco3d.createDecoderModule();
  const encoderModule = await draco3d.createEncoderModule();
  const io = new NodeIO()
    .registerExtensions(ALL_EXTENSIONS)
    .registerDependencies({
      'draco3d.decoder': decoderModule,
      'draco3d.encoder': encoderModule,
    });

  console.log(`[2/5] 15개 청크 패킹 + 머티리얼/액세서 dedup + Draco 압축 시작...`);
  const chunkStats = [];
  const bidToChunkUrl = new Map();

  for (const chunk of chunkPlan) {
    const mainDoc = new Document();
    const mainScene = mainDoc.createScene(`Scene_${chunk.tag}_${String(chunk.chunkIndex).padStart(2, '0')}`);
    mainDoc.getRoot().setDefaultScene(mainScene);

    for (const b of chunk.buildings) {
      const srcPath = contextOldGlbPaths.get(b.id);
      const subDoc = await io.read(srcPath);
      const subRoot = subDoc.getRoot();
      const subScene = subRoot.getDefaultScene() || subRoot.listScenes()[0];
      if (!subScene) {
        throw new Error(`No scene found in ${srcPath}`);
      }
      const children = subScene.listChildren();
      if (children.length === 0) {
        throw new Error(`Empty scene in ${srcPath}`);
      }

      // 단일 루트이고 단위 변환(identity)이면 루트 이름을 bid로 지정, 아니면 wrapper 노드(bid) 아래에 배치
      if (children.length === 1 && isIdentityNode(children[0]) && !children[0].getMesh()) {
        children[0].setName(b.id);
      } else {
        const wrapper = subDoc.createNode(b.id);
        for (const ch of children) {
          wrapper.addChild(ch);
        }
        subScene.addChild(wrapper);
      }

      mergeDocuments(mainDoc, subDoc);
      for (const sc of mainDoc.getRoot().listScenes()) {
        if (sc !== mainScene) {
          for (const ch of sc.listChildren()) {
            mainScene.addChild(ch);
          }
          sc.dispose();
        }
      }
      bidToChunkUrl.set(b.id, chunk.relUrl);
    }

    const matsBefore = mainDoc.getRoot().listMaterials().length;

    await mainDoc.transform(
      dedup({ propertyTypes: [PropertyType.MATERIAL, PropertyType.ACCESSOR, PropertyType.TEXTURE] }),
      prune(),
      unpartition(),
      draco({
        method: 'edgebreaker',
        quantizePosition: 14,
        quantizeNormal: 10,
        quantizeTexcoord: 12,
      })
    );

    // KHRDracoMeshCompression required=true 명시 보장
    const dracoExt = mainDoc.createExtension(KHRDracoMeshCompression);
    dracoExt.setRequired(true);

    const matsAfter = mainDoc.getRoot().listMaterials().length;
    const glbBytes = await io.writeBinary(mainDoc);
    fs.writeFileSync(chunk.outPath, Buffer.from(glbBytes));

    chunkStats.push({
      fileName: chunk.fileName,
      relUrl: chunk.relUrl,
      eraKey: chunk.eraKey,
      buildingCount: chunk.buildings.length,
      materialsBeforeDedup: matsBefore,
      materialsAfterDedup: matsAfter,
      bytes: glbBytes.byteLength,
      mib: Number((glbBytes.byteLength / (1024 * 1024)).toFixed(4)),
    });

    console.log(
      `  - ${chunk.fileName}: ${chunk.buildings.length}동, materials ${matsBefore}→${matsAfter}, ` +
        `${(glbBytes.byteLength / (1024 * 1024)).toFixed(3)} MiB (${glbBytes.byteLength} bytes)`
    );
  }

  // [3/5] 15개 청크 전수 재파싱 검증 (기존 파일 삭제 전 필수 게이트)
  console.log(`[3/5] 15개 청크 GLB 전수 재파싱 및 5,060개 bid 노드/메시 검증...`);
  const verifiedBids = new Set();
  const missingBids = [];
  const emptyMeshBids = [];
  const nonRequiredDracoChunks = [];
  let totalVerifiedPrimitives = 0;

  for (const chunk of chunkPlan) {
    if (!fs.existsSync(chunk.outPath)) {
      throw new Error(`Packed chunk missing on disk: ${chunk.outPath}`);
    }
    const verifyDoc = await io.read(chunk.outPath);
    const verifyRoot = verifyDoc.getRoot();
    const usedExts = verifyRoot.listExtensionsUsed().map((e) => e.extensionName);
    const reqExts = verifyRoot.listExtensionsRequired().map((e) => e.extensionName);
    if (!usedExts.includes('KHR_draco_mesh_compression') || !reqExts.includes('KHR_draco_mesh_compression')) {
      nonRequiredDracoChunks.push(chunk.fileName);
    }

    const scene = verifyRoot.getDefaultScene() || verifyRoot.listScenes()[0];
    const directChildren = scene.listChildren();
    if (directChildren.length !== chunk.buildings.length) {
      throw new Error(
        `Chunk ${chunk.fileName} direct children mismatch: expected ${chunk.buildings.length}, got ${directChildren.length}`
      );
    }

    const childMap = new Map();
    for (const node of directChildren) {
      const name = node.getName();
      if (childMap.has(name)) {
        throw new Error(`Duplicate root node name ${name} in ${chunk.fileName}`);
      }
      childMap.set(name, node);
    }

    for (const b of chunk.buildings) {
      const node = childMap.get(b.id);
      if (!node) {
        missingBids.push(b.id);
        continue;
      }
      let primCount = 0;
      node.traverse((n) => {
        const m = n.getMesh();
        if (m) primCount += m.listPrimitives().length;
      });
      if (primCount <= 0) {
        emptyMeshBids.push(b.id);
        continue;
      }
      totalVerifiedPrimitives += primCount;
      verifiedBids.add(b.id);
    }
  }

  if (
    verifiedBids.size !== 5060 ||
    missingBids.length > 0 ||
    emptyMeshBids.length > 0 ||
    nonRequiredDracoChunks.length > 0
  ) {
    throw new Error(
      `Verification failed! verified=${verifiedBids.size}, missing=${missingBids.length}, ` +
        `emptyMesh=${emptyMeshBids.length}, nonDraco=${nonRequiredDracoChunks.join(',')}`
    );
  }
  console.log(
    `  검증 통과: 15개 청크 내 5,060개 bid 루트 노드 100% 존재, 누락 0건, 빈 메시 0건 (총 primitives=${totalVerifiedPrimitives})`
  );

  // [4/5] manifest.json 갱신 (모든 5,306개 version -> 2026-12-12-v1025, context 5,060개 url + nodeName 갱신)
  console.log(`[4/5] manifest.json 갱신 및 기존 5,060개 개별 context GLB 정리...`);
  let updatedContextEntries = 0;
  let updatedTotalVersions = 0;

  for (const [bid, meta] of Object.entries(models)) {
    if (bidToChunkUrl.has(bid)) {
      const newUrl = bidToChunkUrl.get(bid);
      // 기존 offset, rotationY, pinHeight, source(및 기타 기존 키) 100% 보존하면서 url, version, nodeName 설정
      const nextMeta = {
        url: newUrl,
        nodeName: bid,
        version: TARGET_VERSION,
      };
      for (const [k, v] of Object.entries(meta)) {
        if (k === 'url' || k === 'version' || k === 'nodeName') continue;
        nextMeta[k] = v;
      }
      models[bid] = nextMeta;
      updatedContextEntries++;
      updatedTotalVersions++;
    } else {
      meta.version = TARGET_VERSION;
      updatedTotalVersions++;
    }
  }

  if (updatedContextEntries !== 5060 || updatedTotalVersions !== 5306) {
    throw new Error(
      `Manifest update count mismatch: context=${updatedContextEntries} (expected 5060), total=${updatedTotalVersions} (expected 5306)`
    );
  }

  fs.writeFileSync(MANIFEST_PATH, JSON.stringify(manifestRaw, null, 2) + '\n', 'utf8');

  // 기존 5,060개 개별 context .glb 삭제 (비주변 GLB 경로는 재차 보호 확인)
  let deletedCount = 0;
  const packedOutPaths = new Set(chunkPlan.map((c) => c.outPath));
  for (const oldPath of uniqueOldContextPaths) {
    if (nonContextGlbPaths.has(oldPath) || packedOutPaths.has(oldPath)) {
      throw new Error(`Safety check triggered before unlink: ${oldPath}`);
    }
    if (fs.existsSync(oldPath)) {
      fs.unlinkSync(oldPath);
      deletedCount++;
    }
  }

  // [5/5] 디스크 잔여/누락 파일 전수 대조
  const afterTotalBytes = chunkStats.reduce((acc, c) => acc + c.bytes, 0);
  const reductionBytes = beforeTotalBytes - afterTotalBytes;
  const reductionPct = Number(((reductionBytes / beforeTotalBytes) * 100).toFixed(2));

  const referencedGlbs = new Set(['daehan_front_plaza.glb']);
  const missingManifestFiles = [];
  for (const [bid, meta] of Object.entries(models)) {
    const full = resolveViewerAsset(meta.url);
    if (!fs.existsSync(full)) {
      missingManifestFiles.push({ bid, url: meta.url });
    }
    referencedGlbs.add(path.basename(full));
  }

  const diskGlbs = fs
    .readdirSync(MODELS_DIR)
    .filter((f) => f.endsWith('.glb'))
    .sort();
  const unreferencedDiskGlbs = diskGlbs.filter((f) => !referencedGlbs.has(f));

  if (missingManifestFiles.length > 0 || unreferencedDiskGlbs.length > 0) {
    throw new Error(
      `Disk consistency failed: missing=${JSON.stringify(missingManifestFiles)}, unreferenced=${JSON.stringify(unreferencedDiskGlbs)}`
    );
  }

  const elapsedSec = Number(((Date.now() - t0) / 1000).toFixed(2));
  const summary = {
    task: 'W2_context_glb_chunk_packing_and_draco',
    timestamp: new Date().toISOString(),
    elapsedSeconds: elapsedSec,
    targetVersion: TARGET_VERSION,
    counts: {
      totalBuildings: buildings.length,
      manifestEntriesUpdatedVersion: updatedTotalVersions,
      contextBuildingsPacked: updatedContextEntries,
      nonContextGlbFilesPreserved: nonContextGlbPaths.size,
      contextFilesBefore: uniqueOldContextPaths.size,
      contextFilesAfter: chunkStats.length,
      oldContextFilesDeleted: deletedCount,
      totalDiskGlbFilesAfter: diskGlbs.length,
      missingManifestFiles: missingManifestFiles.length,
      unreferencedDiskGlbs: unreferencedDiskGlbs.length,
    },
    verification: {
      verifiedBidNodes: verifiedBids.size,
      missingBidNodes: missingBids.length,
      emptyMeshBidNodes: emptyMeshBids.length,
      totalVerifiedPrimitives,
      allChunksDracoRequired: nonRequiredDracoChunks.length === 0,
    },
    sizes: {
      beforeBytes: beforeTotalBytes,
      beforeMiB: Number((beforeTotalBytes / (1024 * 1024)).toFixed(2)),
      afterBytes: afterTotalBytes,
      afterMiB: Number((afterTotalBytes / (1024 * 1024)).toFixed(2)),
      savedBytes: reductionBytes,
      savedMiB: Number((reductionBytes / (1024 * 1024)).toFixed(2)),
      reductionPercent: reductionPct,
    },
    chunks: chunkStats,
  };

  if (REPORT_OUT_PATH) {
    fs.mkdirSync(path.dirname(REPORT_OUT_PATH), { recursive: true });
    fs.writeFileSync(REPORT_OUT_PATH, JSON.stringify(summary, null, 2) + '\n', 'utf8');
  }

  console.log(
    `[5/5] 완료 (${elapsedSec}s): context GLB ${uniqueOldContextPaths.size}개 -> ${chunkStats.length}개, ` +
      `${summary.sizes.beforeMiB} MiB -> ${summary.sizes.afterMiB} MiB (-${summary.sizes.reductionPercent}%), ` +
      `디스크 총 GLB=${diskGlbs.length}개 (미참조 0건, 누락 0건)`
  );
}

main().catch((err) => {
  console.error('[pack_context_glbs] ERROR:', err);
  process.exit(1);
});
