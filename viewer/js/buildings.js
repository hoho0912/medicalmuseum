import * as THREE from 'three';
import { CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';

const _WEBGL_FILTERS = {
  9728: THREE.NearestFilter,
  9729: THREE.LinearFilter,
  9984: THREE.NearestMipmapNearestFilter,
  9985: THREE.LinearMipmapNearestFilter,
  9986: THREE.NearestMipmapLinearFilter,
  9987: THREE.LinearMipmapLinearFilter,
};

const _WEBGL_WRAPPINGS = {
  33071: THREE.ClampToEdgeWrapping,
  33648: THREE.MirroredRepeatWrapping,
  10497: THREE.RepeatWrapping,
};

// 지도 위 건물 이름표는 「한글(한문)」으로만 쓴다. 이전한 해, 칸수, 철거 같은 설명은 건물 정보 칸에만 둔다.
// 건물 이름 글에 한문이 없거나 일부만 적힌 궁궐·영희전·종묘 전각의 한문 이름
const PALACE_LABEL_HANJA = {
  '홍화문': '弘化門', '명정문': '明政門', '명정전': '明政殿', '문정전': '文政殿', '숭문당': '崇文堂', '빈양문': '賓陽門',
  '창경궁 함인정': '昌慶宮 涵仁亭', '환경전': '歡慶殿', '경춘전': '景春殿', '통명전': '通明殿', '양화당': '養和堂', '영춘헌': '迎春軒',
  '선인문': '宣仁門', '월근문': '月覲門', '북십자각': '北十字閣', '남십자각': '南十字閣',
  '창경궁 명정전 일곽': '昌慶宮 明政殿 一郭', '창경궁 문정전 일곽': '昌慶宮 文政殿 一郭', '창경궁 전각': '昌慶宮 殿閣',
  '취운정': '翠雲亭', '연희당': '延禧堂', '여휘당': '麗暉堂', '통화당': '通和堂', '건극당': '建極堂', '덕응방': '德應房', '통화문': '通化門', '한정당': '閒靜堂', '석복헌': '錫福軒', '수강재': '壽康齋',
  '정전': '正殿', '전사청': '典祀廳',
  '영희전 정전 일곽': '永禧殿 正殿 一郭', '영희전 예재실·복도각': '永禧殿 睿齋室·複道閣', '영희전 전사청': '永禧殿 典祀廳',
  '영희전 수복청·향대청·전감청': '永禧殿 守僕廳·香大廳·殿監廳', '영희전 외삼문': '永禧殿 外三門', '영희전 일첨문': '永禧殿 日瞻門',
  '영희전 중삼문·제관방·동행각': '永禧殿 中三門·祭官房·東行閣',
  '함춘문': '含春門', '서울 경모궁지 신문 · 함춘문': '景慕宮址 神門·含春門',
};

export function buildingLabelText(b, era = null) {
  const full = (era === null ? null : b.eraNames?.[`era${era}`]) || b.name;
  if (b.category !== 'palace') return full.split(' (')[0];
  const ko = full.split('(')[0].trim();
  const inParen = (full.match(/\(([^)]*)\)/)?.[1] || '').split(' · ')[0].trim();
  const hanja = PALACE_LABEL_HANJA[ko] || (/^[\u4E00-\u9FFF\uF900-\uFAFF·\s]+$/.test(inParen) ? inParen : '');
  return hanja ? `${ko}(${hanja})` : ko;
}

const _sharedExternalTexturePromises = new Map();
const _sharedUrlGltfPromises = new Map();
const _glbLoadFailures = new Map();
let _sharedDracoLoader = null;
let _sharedGltfLoader = null;

function resolveExternalImageUrl(uri, basePath = '') {
  const baseHref = typeof window !== 'undefined' && window.location?.href
    ? window.location.href
    : 'http://127.0.0.1/';
  const dirUrl = new URL(basePath || './', baseHref);
  return new URL(uri, dirUrl).href;
}

class SharedExternalTextureCachePlugin {
  constructor(parser) {
    this.parser = parser;
    this.name = 'DAU_SHARED_EXTERNAL_TEXTURE_CACHE';
  }

  loadTexture(textureIndex) {
    const parser = this.parser;
    const json = parser.json;
    const textureDef = json.textures?.[textureIndex];
    if (!textureDef || textureDef.source === undefined) return null;
    if (
      textureDef.extensions &&
      (textureDef.extensions.KHR_texture_basisu ||
        textureDef.extensions.EXT_texture_webp ||
        textureDef.extensions.EXT_texture_avif)
    ) {
      return null;
    }

    const sourceIndex = textureDef.source;
    const sourceDef = json.images?.[sourceIndex];
    if (!sourceDef || typeof sourceDef.uri !== 'string' || !sourceDef.uri || sourceDef.uri.startsWith('data:')) {
      return null;
    }

    const resolvedHref = resolveExternalImageUrl(sourceDef.uri, parser.options?.path || '');
    const samplers = json.samplers || [];
    const sampler = textureDef.sampler !== undefined ? (samplers[textureDef.sampler] || {}) : {};
    const wrapS = _WEBGL_WRAPPINGS[sampler.wrapS] || THREE.RepeatWrapping;
    const wrapT = _WEBGL_WRAPPINGS[sampler.wrapT] || THREE.RepeatWrapping;
    const magFilter = _WEBGL_FILTERS[sampler.magFilter] || THREE.LinearFilter;
    const minFilter = _WEBGL_FILTERS[sampler.minFilter] || THREE.LinearMipmapLinearFilter;

    // Inspect material references in this glTF so sRGB vs Linear never collide on a shared THREE.Texture
    let needsSrgb = false;
    let needsLinear = false;
    for (const mat of (json.materials || [])) {
      const pbr = mat.pbrMetallicRoughness;
      if (pbr?.baseColorTexture?.index === textureIndex) needsSrgb = true;
      if (mat.emissiveTexture?.index === textureIndex) needsSrgb = true;
      if (mat.extensions?.KHR_materials_sheen?.sheenColorTexture?.index === textureIndex) needsSrgb = true;
      if (mat.extensions?.KHR_materials_specular?.specularColorTexture?.index === textureIndex) needsSrgb = true;
      if (pbr?.metallicRoughnessTexture?.index === textureIndex) needsLinear = true;
      if (mat.normalTexture?.index === textureIndex) needsLinear = true;
      if (mat.occlusionTexture?.index === textureIndex) needsLinear = true;
    }
    if (needsSrgb && needsLinear) {
      return null;
    }
    const csTag = needsSrgb ? 'srgb' : 'linear';
    const cacheKey = `${resolvedHref}|w:${wrapS},${wrapT}|f:${magFilter},${minFilter}|cs:${csTag}`;

    if (!_sharedExternalTexturePromises.has(cacheKey)) {
      let imgLoader = parser.textureLoader;
      if (parser.options?.manager) {
        const handler = parser.options.manager.getHandler(sourceDef.uri);
        if (handler !== null) imgLoader = handler;
      }
      const texPromise = new Promise((resolve, reject) => {
        const onLoad = (loaded) => {
          const tex = imgLoader.isImageBitmapLoader ? new THREE.Texture(loaded) : loaded;
          tex.flipY = false;
          tex.wrapS = wrapS;
          tex.wrapT = wrapT;
          tex.magFilter = magFilter;
          tex.minFilter = minFilter;
          tex.generateMipmaps = !tex.isCompressedTexture && minFilter !== THREE.NearestFilter && minFilter !== THREE.LinearFilter;
          tex.anisotropy = 8;
          tex.colorSpace = needsSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
          tex.name = textureDef.name || sourceDef.name || sourceDef.uri;
          tex.userData.mimeType = sourceDef.mimeType || (/\.(jpe?g)($|\?)/i.test(sourceDef.uri) ? 'image/jpeg' : 'image/png');
          tex.needsUpdate = true;
          resolve(tex);
        };
        imgLoader.load(resolvedHref, onLoad, undefined, reject);
      }).catch((err) => {
        _sharedExternalTexturePromises.delete(cacheKey);
        console.warn('[SharedTextureCache] Failed to load external texture:', resolvedHref, err?.message || err);
        return null;
      });
      _sharedExternalTexturePromises.set(cacheKey, texPromise);
    }

    return _sharedExternalTexturePromises.get(cacheKey).then((tex) => {
      if (tex) parser.associations.set(tex, { textures: textureIndex });
      return tex;
    });
  }
}

export function createSharedGltfLoader() {
  if (_sharedGltfLoader) return _sharedGltfLoader;
  if (!_sharedDracoLoader) {
    _sharedDracoLoader = new DRACOLoader();
    _sharedDracoLoader.setDecoderPath('./vendor/three/examples/jsm/libs/draco/gltf/');
  }
  const loader = new GLTFLoader();
  loader.setDRACOLoader(_sharedDracoLoader);
  loader.register((parser) => new SharedExternalTextureCachePlugin(parser));
  _sharedGltfLoader = loader;
  return _sharedGltfLoader;
}

export function getSharedLoaderStats() {
  return {
    cachedExternalTextures: _sharedExternalTexturePromises.size,
    cachedGlbUrls: _sharedUrlGltfPromises.size,
    failedGlbCount: _glbLoadFailures.size,
  };
}

export function getGlbLoadFailures() {
  return Array.from(_glbLoadFailures.values());
}

const MAX_CONCURRENT_GLB_LOADS = 6;
let _activeGlbLoads = 0;
const _glbLoadQueue = [];

function enqueueGlbLoad(fn) {
  return new Promise((resolve, reject) => {
    const run = () => {
      _activeGlbLoads += 1;
      fn().then(resolve, reject).finally(() => {
        _activeGlbLoads -= 1;
        if (_glbLoadQueue.length > 0) _glbLoadQueue.shift()();
      });
    };
    if (_activeGlbLoads < MAX_CONCURRENT_GLB_LOADS) run();
    else _glbLoadQueue.push(run);
  });
}

function formatManifestModelUrl(meta) {
  if (!meta?.url) return '';
  return meta.version
    ? `${meta.url}${meta.url.includes('?') ? '&' : '?'}v=${encodeURIComponent(meta.version)}`
    : meta.url;
}

async function fetchAndParseGlbWithRetry(loader, url, retries = 3) {
  let lastErr;
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      // 1차 시도에서 실패(이전 404 캐시 포함)하면 재시도 시 브라우저 캐시를 우회해 서버에서 다시 받는다
      const res = await fetch(url, attempt > 0 ? { cache: 'reload' } : undefined);
      if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
      const buf = await res.arrayBuffer();
      const qIdx = url.indexOf('?');
      const cleanUrl = qIdx >= 0 ? url.slice(0, qIdx) : url;
      const basePath = cleanUrl.includes('/') ? cleanUrl.slice(0, cleanUrl.lastIndexOf('/') + 1) : '';
      return await loader.parseAsync(buf, basePath);
    } catch (err) {
      lastErr = err;
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, 90 * (attempt + 1)));
      }
    }
  }
  throw lastErr;
}

function getOrLoadParsedBundle(loader, cacheBustUrl) {
  if (!_sharedUrlGltfPromises.has(cacheBustUrl)) {
    const p = enqueueGlbLoad(() => fetchAndParseGlbWithRetry(loader, cacheBustUrl)).then((gltf) => {
      const nodeIndexMap = new Map();
      gltf.scene.traverse((obj) => {
        if (obj.name && !nodeIndexMap.has(obj.name)) {
          nodeIndexMap.set(obj.name, obj);
        }
        if (obj.userData?.name && !nodeIndexMap.has(obj.userData.name)) {
          nodeIndexMap.set(obj.userData.name, obj);
        }
        if (obj.isMesh) {
          obj.castShadow = true;
          obj.receiveShadow = true;
          const matsArr = Array.isArray(obj.material) ? obj.material : [obj.material];
          for (const m of matsArr) {
            if (!m) continue;
            if ('envMapIntensity' in m) {
              const isReflective = (m.metalness ?? 0) > 0.12 || (m.roughness ?? 1) < 0.35;
              m.envMapIntensity = isReflective ? 0.45 : 0.10;
            }
            if (m.map) m.map.anisotropy = 8;
            if (m.normalMap) m.normalMap.anisotropy = 8;
          }
        }
      });
      return { scene: gltf.scene, nodeIndexMap };
    }).catch((err) => {
      _sharedUrlGltfPromises.delete(cacheBustUrl);
      throw err;
    });
    _sharedUrlGltfPromises.set(cacheBustUrl, p);
  }
  return _sharedUrlGltfPromises.get(cacheBustUrl);
}

export async function loadBuildingModelsForIds(manifest, targetIds = null, existingCache = null, onProgress = null) {
  const cache = existingCache || new Map();
  const modelsObj = manifest?.models || {};
  const idFilter = targetIds ? (targetIds instanceof Set ? targetIds : new Set(targetIds)) : null;
  const entries = [];

  for (const [bid, meta] of Object.entries(modelsObj)) {
    if (idFilter && !idFilter.has(bid)) continue;
    if (cache.has(bid) || !meta?.url) continue;
    entries.push([bid, meta]);
  }
  if (!entries.length) {
    if (onProgress) onProgress(0, 0);
    return cache;
  }

  const loader = createSharedGltfLoader();
  const batchNewUrls = new Set();
  for (const [, meta] of entries) {
    const cb = formatManifestModelUrl(meta);
    if (cb && !_sharedUrlGltfPromises.has(cb)) {
      batchNewUrls.add(cb);
    }
  }
  const totalUnique = batchNewUrls.size;
  let loadedUnique = 0;
  if (onProgress) onProgress(0, totalUnique);

  const trackedUrlPromises = new Map();
  for (const cb of batchNewUrls) {
    const p = getOrLoadParsedBundle(loader, cb).then((bundle) => {
      loadedUnique += 1;
      if (onProgress) onProgress(loadedUnique, totalUnique);
      return bundle;
    }).catch((err) => {
      loadedUnique += 1;
      if (onProgress) onProgress(loadedUnique, totalUnique);
      throw err;
    });
    trackedUrlPromises.set(cb, p);
  }

  await Promise.all(
    entries.map(async ([bid, meta]) => {
      const cb = formatManifestModelUrl(meta);
      if (!cb) return;
      try {
        const bundle = await (trackedUrlPromises.get(cb) || getOrLoadParsedBundle(loader, cb));
        let targetScene = bundle.scene;
        if (meta.nodeName) {
          const matchedNode = bundle.nodeIndexMap.get(meta.nodeName);
          if (!matchedNode) {
            const msg = `nodeName "${meta.nodeName}" 누락 (${meta.url})`;
            _glbLoadFailures.set(bid, { id: bid, url: meta.url, nodeName: meta.nodeName, reason: msg });
            console.warn(`[GLB pack] ${bid}: ${msg}`);
            return;
          }
          targetScene = matchedNode;
        }
        _glbLoadFailures.delete(bid);
        cache.set(bid, { scene: targetScene, meta });
      } catch (err) {
        const msg = err?.message || String(err);
        _glbLoadFailures.set(bid, { id: bid, url: meta.url, nodeName: meta.nodeName || null, reason: msg });
        console.warn(`[GLB load] ${bid} (${meta.url}) 로드 실패:`, msg);
      }
    })
  );

  return cache;
}

export async function preloadBuildingModels(manifest, onProgress = null, filterIds = null) {
  return loadBuildingModelsForIds(manifest, filterIds, new Map(), onProgress);
}

function makeFootprintExtrude(pts, height) {
  const shape = new THREE.Shape();
  pts.forEach((p, idx) => {
    const sx = p[0];
    const sy = -p[1];
    if (idx === 0) shape.moveTo(sx, sy);
    else shape.lineTo(sx, sy);
  });
  shape.closePath();
  const geom = new THREE.ExtrudeGeometry(shape, {
    depth: Math.max(0.4, height),
    bevelEnabled: false,
    curveSegments: 4,
  });
  geom.rotateX(-Math.PI / 2);
  return geom;
}

const SHARED_WF_MAT = new THREE.LineBasicMaterial({
  color: 0xffd56b,
  transparent: true,
  opacity: 0.78,
});

const SHARED_GHOST_MAT = new THREE.MeshBasicMaterial({
  color: 0x98c2e6,
  transparent: true,
  opacity: 0.20,
  depthWrite: false,
});

const SHARED_GHOST_EDGE_MAT = new THREE.LineBasicMaterial({
  color: 0xa6d4fa,
  transparent: true,
  opacity: 0.72,
});

export function isBuildingGhostEligible(b) {
  if (!b || b.isEraVariant || b.id === 'keijo_med_main_1926' || b.id === 'snu_med_main_1960s' || b.id === 'r19282599_1977_const' || b.id === 'r19282599_1978') {
    return false;
  }
  const eras = Array.isArray(b.eras) ? b.eras : [];
  if (!eras.length) return false;
  const isHistoric = b.category === 'demolished' || eras.some((e) => e <= 5);
  return isHistoric && Math.max(...eras) < 7;
}

/**
 * 시대(eraNum) 및 시대 내 세부 연도(activeYear: 예 3기 1928 / 1936 / 1945 또는 활성 사진 연도)에 따른 건물 표시 판정.
 * 세부 연도 필드(eraYearRange, subEraYears, yearFrom, yearTo)가 없는 기존 건물은 b.eras.includes(eraNum) 그대로 동작한다.
 */
export function isBuildingActiveInEra(b, eraNum, activeYear = null) {
  if (!b || !Array.isArray(b.eras) || !b.eras.includes(eraNum)) return false;
  if (activeYear == null || !Number.isFinite(activeYear)) return true;

  const eraKey = String(eraNum);
  if (b.eraYearRange && typeof b.eraYearRange === 'object') {
    const rng = b.eraYearRange[eraKey] ?? b.eraYearRange[eraNum];
    if (Array.isArray(rng)) {
      const [y0, y1] = rng;
      if (Number.isFinite(y0) && activeYear < y0) return false;
      if (Number.isFinite(y1) && activeYear > y1) return false;
    } else if (rng && typeof rng === 'object') {
      const y0 = rng.from ?? rng.yearFrom;
      const y1 = rng.to ?? rng.yearTo;
      if (Number.isFinite(y0) && activeYear < y0) return false;
      if (Number.isFinite(y1) && activeYear > y1) return false;
    }
  }

  if (b.subEraYears != null) {
    const list = Array.isArray(b.subEraYears)
      ? (eraNum === 3 ? b.subEraYears : null)
      : (b.subEraYears[eraKey] ?? b.subEraYears[eraNum] ?? null);
    if (Array.isArray(list) && list.length > 0) {
      const bucketYear = eraNum === 3 ? (activeYear <= 1934 ? 1928 : (activeYear <= 1938 ? 1936 : 1945)) : activeYear;
      if (!list.includes(activeYear) && !list.includes(bucketYear)) return false;
    }
  }

  if (Number.isFinite(b.yearFrom) && activeYear < b.yearFrom) return false;
  if (Number.isFinite(b.yearTo) && activeYear > b.yearTo) return false;

  return true;
}

function computePinHeights(b, gY, manifestMeta) {
  const offY = manifestMeta?.offset?.[1] || 0;
  const wallTopY = gY + offY + (manifestMeta?.pinHeight ?? b.height + 2.0);
  const defaultPinTopY = b.id === 'daehan_main' ? gY + 32.0 : wallTopY + 3.2;
  const photoPinTopY = b.id === 'daehan_main'
    ? gY + 15.8
    : gY + offY + Math.min(b.height * 0.85 + 1.2, 14.5);
  return { wallTopY, defaultPinTopY, photoPinTopY };
}

export function attachBuildingGlbToItem(item, cachedGlb, getWorldYFn) {
  if (!item || !cachedGlb?.scene) return false;
  const b = item.b;
  if (item.wallMesh && item.wallMesh.parent === item.group) {
    item.group.remove(item.wallMesh);
  }
  const gY = getWorldYFn(b.center[0], b.center[1]);
  const modelClone = cachedGlb.scene.clone(true);
  const off = cachedGlb.meta?.offset || [0, 0, 0];
  modelClone.position.set(b.center[0] + off[0], gY + off[1], b.center[1] + off[2]);
  if (cachedGlb.meta?.rotationY) {
    modelClone.rotation.y = cachedGlb.meta.rotationY;
  }
  if (cachedGlb.meta?.scale) {
    const sc = cachedGlb.meta.scale;
    modelClone.scale.set(sc[0], sc[1], sc[2]);
  }
  let turretNode = null;
  if (b.id === 'annex_east') {
    modelClone.traverse((node) => {
      if (node.name === 'AnnexEast_02_OctagonalTurret') {
        turretNode = node;
      }
    });
  }
  item.group.add(modelClone);
  item.wallMesh = modelClone;
  item.turretNode = turretNode;
  item.manifestMeta = cachedGlb.meta || item.manifestMeta;
  item.group.userData.hasGlb = true;
  item.group.userData.glbLoaded = true;
  item.group.userData.glbPending = false;
  return true;
}

export function attachLoadedModelsToScene(buildingsSys, glbCache, getWorldYFn, targetIds = null) {
  if (!buildingsSys?.meshItems || !glbCache) return [];
  const filterSet = targetIds ? (targetIds instanceof Set ? targetIds : new Set(targetIds)) : null;
  const attachedIds = [];
  const itemById = buildingsSys.itemById;

  if (filterSet && itemById) {
    for (const bid of filterSet) {
      const item = itemById.get(bid);
      if (!item || item.group.userData?.glbLoaded) continue;
      const cachedGlb = glbCache.get(bid);
      if (cachedGlb && attachBuildingGlbToItem(item, cachedGlb, getWorldYFn)) {
        attachedIds.push(bid);
      }
    }
    return attachedIds;
  }

  for (const item of buildingsSys.meshItems) {
    const bid = item.b.id;
    if (filterSet && !filterSet.has(bid)) continue;
    if (item.group.userData?.glbLoaded) continue;
    const cachedGlb = glbCache.get(bid);
    if (cachedGlb && attachBuildingGlbToItem(item, cachedGlb, getWorldYFn)) {
      attachedIds.push(bid);
    }
  }
  return attachedIds;
}

export function setBuildingsWireframeVisible(buildingsSys, visible, getWorldYFn) {
  if (!buildingsSys?.meshItems) return;
  for (const item of buildingsSys.meshItems) {
    if (!visible) {
      if (item.wireframeMesh) item.wireframeMesh.visible = false;
      continue;
    }
    if (!item.group.visible) {
      if (item.wireframeMesh) item.wireframeMesh.visible = false;
      continue;
    }
    if (!item.wireframeMesh) {
      const wfGeom = makeFootprintExtrude(item.b.plan, item.b.height);
      const wire = new THREE.LineSegments(new THREE.EdgesGeometry(wfGeom, 24), SHARED_WF_MAT);
      wfGeom.dispose();
      wire.position.y = getWorldYFn(item.b.center[0], item.b.center[1]);
      item.group.add(wire);
      item.wireframeMesh = wire;
      buildingsSys.wireframeMeshes.push(wire);
    }
    item.wireframeMesh.visible = true;
  }
}

export function updateBuildingsElevation(buildingsSys, getWorldYFn, glbCache = null, manifestModels = null) {
  if (!buildingsSys?.meshItems) return;
  for (const item of buildingsSys.meshItems) {
    const b = item.b;
    const gY = getWorldYFn(b.center[0], b.center[1]);
    const cachedGlb = glbCache?.get(b.id) || null;
    const manifestMeta = cachedGlb?.meta || manifestModels?.[b.id] || item.manifestMeta || null;
    const off = manifestMeta?.offset || [0, 0, 0];
    if (item.wallMesh) {
      item.wallMesh.position.set(b.center[0] + off[0], gY + off[1], b.center[1] + off[2]);
    }
    if (item.wireframeMesh) {
      item.wireframeMesh.position.y = gY;
    }
    if (item.ghostGroup) {
      item.ghostGroup.position.y = gY;
    }
    const { defaultPinTopY, photoPinTopY } = computePinHeights(b, gY, manifestMeta);
    item.defaultPinTopY = defaultPinTopY;
    item.photoPinTopY = photoPinTopY;
    if (item.labelObj) {
      item.labelObj.position.set(b.center[0], defaultPinTopY, b.center[1]);
    }
  }
}

export function buildAllBuildings(records, _mats, getWorldYFn, glbCache = new Map(), manifestModels = null) {
  const root = new THREE.Group();
  const meshItems = [];
  const wireframeMeshes = [];
  const itemById = new Map();

  for (const b of records) {
    const grp = new THREE.Group();
    const cachedGlb = glbCache?.get(b.id) || null;
    const manifestMeta = cachedGlb?.meta || manifestModels?.[b.id] || null;
    const hasGlb = Boolean(cachedGlb || manifestMeta);
    grp.userData = {
      buildingId: b.id,
      building: b,
      hasGlb,
      glbLoaded: Boolean(cachedGlb),
      glbPending: Boolean(!cachedGlb && manifestMeta),
    };

    const gY = getWorldYFn(b.center[0], b.center[1]);
    let wallMesh = null;
    let turretNode = null;

    if (cachedGlb) {
      const modelClone = cachedGlb.scene.clone(true);
      const off = cachedGlb.meta?.offset || [0, 0, 0];
      modelClone.position.set(b.center[0] + off[0], gY + off[1], b.center[1] + off[2]);
      if (cachedGlb.meta?.rotationY) {
        modelClone.rotation.y = cachedGlb.meta.rotationY;
      }
      if (cachedGlb.meta?.scale) {
        const sc = cachedGlb.meta.scale;
        modelClone.scale.set(sc[0], sc[1], sc[2]);
      }
      if (b.id === 'annex_east') {
        modelClone.traverse((node) => {
          if (node.name === 'AnnexEast_02_OctagonalTurret') {
            turretNode = node;
          }
        });
      }
      grp.add(modelClone);
      wallMesh = modelClone;
    } else if (!manifestMeta) {
      // 절차적 상자 대체 렌더링 금지 원칙: 매니페스트 누락 시 경고만 기록한다
      const msg = 'manifest.json 모델 항목 누락 (상자 대체 미생성)';
      _glbLoadFailures.set(b.id, { id: b.id, url: null, nodeName: null, reason: msg });
      console.warn(`[GLB manifest] ${b.id}: ${msg}`);
    }

    // 소실·철거 유령 윤곽은 실제 유령 표시 대상(114동)에만 생성하고 Y 이동으로 재사용한다
    let ghostGrp = null;
    if (isBuildingGhostEligible(b)) {
      const ghostGeom = makeFootprintExtrude(b.plan, b.height);
      const ghostMesh = new THREE.Mesh(ghostGeom, SHARED_GHOST_MAT);
      const ghostEdge = new THREE.LineSegments(
        new THREE.EdgesGeometry(ghostGeom, 20),
        SHARED_GHOST_EDGE_MAT
      );
      ghostGrp = new THREE.Group();
      ghostGrp.position.y = gY;
      ghostGrp.userData = { isGhost: true, buildingId: null };
      ghostGrp.add(ghostMesh, ghostEdge);
      ghostGrp.visible = false;
      root.add(ghostGrp);
    }

    const { defaultPinTopY, photoPinTopY } = computePinHeights(b, gY, manifestMeta);

    // Floating 3D label pin (genuinely named landmarks only)
    let labelObj = null;
    if (!b.name.startsWith('주변 건물') && b.category !== 'context' && !b.noLabel) {
      const div = document.createElement('div');
      div.className = `label-3d ${b.category}`;
      div.textContent = buildingLabelText(b);
      labelObj = new CSS2DObject(div);
      labelObj.position.set(b.center[0], defaultPinTopY, b.center[1]);
      grp.add(labelObj);
    }

    root.add(grp);
    const item = {
      b,
      group: grp,
      wallMesh,
      turretNode,
      manifestMeta,
      wireframeMesh: null,
      ghostGroup: ghostGrp,
      labelObj,
      pinEl: labelObj ? labelObj.element : null,
      defaultPinText: buildingLabelText(b),
      defaultPinClass: `label-3d ${b.category}`,
      defaultPinTopY,
      photoPinTopY,
    };
    meshItems.push(item);
    itemById.set(b.id, item);
  }

  return { root, meshItems, wireframeMeshes, itemById };
}
