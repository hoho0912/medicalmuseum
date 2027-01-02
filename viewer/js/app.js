import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createBuildingMaterials } from './materials.js';
import {
  attachLoadedModelsToScene,
  buildAllBuildings,
  buildingLabelText,
  createSharedGltfLoader,
  getGlbLoadFailures,
  getSharedLoaderStats,
  isBuildingActiveInEra,
  loadBuildingModelsForIds,
  setBuildingsWireframeVisible,
  updateBuildingsElevation,
} from './buildings.js';
import { solveShiftLensPnP } from './pnp_solver.js';
import { buildExcavationSystem, matchesExcavationFilter } from './excavation.js';
import { buildMadeungsanOverlay } from './madeungsan_overlay.js';
import { buildClockVisibilitySystem } from './clock_visibility.js';
import { buildMainInteriorSystem } from './main_interior.js';
import { createExplorer } from './explore.js';
import { wireAsk } from './ask.js';
import { buildingViewpoint } from './viewpoint.js';

const MAP_URLS = {
  '1906_madeungsan': 'assets/maps/map_1906_madeungsan.jpg?v=2026-12-29-outer1903',
  '1908_blueprint': 'assets/maps/map_1908_blueprint.jpg?v=2026-12-27-map13',
  '1908_changgyeong': 'assets/maps/map_1908_changgyeong.jpg?v=2026-12-27-map13',
  '1913_cadastral': 'assets/maps/map_1913_cadastral.jpg?v=2026-12-27-map13',
  '1916_site': 'assets/maps/map_1916_site.jpg?v=2026-12-27-map13',
  '1922_topo': 'assets/maps/map_1922_topo.jpg?v=2026-12-27-map13',
  '1937_topo': 'assets/maps/map_1937_topo.jpg?v=2026-12-27-map13',
  '1936_parcel': 'assets/maps/map_1936_parcel.jpg?v=2026-12-27-map13',
  '1946_ams': 'assets/maps/map_1946_ams.jpg?v=2026-12-27-map13',
  '1951_ams_l952': 'assets/maps/map_1951_ams_l952.jpg?v=2026-12-27-map13',
  '1968_seoul': 'assets/maps/map_1968_seoul.jpg?v=2026-12-27-map13',
  '1970_ams_l952': 'assets/maps/map_1970_ams_l952.jpg?v=2026-12-27-map13',
  '1989_era6_map': 'assets/maps/map_1989_era6_map.jpg?v=2026-12-27-map13',
  '1989_ortho': 'assets/maps/map_1989_ortho.jpg?v=2026-12-27-map13',
  '1996_ortho': 'assets/maps/map_1996_ortho.jpg?v=2026-12-27-map13',
  'present_osm': 'assets/maps/map_present_osm.jpg?v=2026-12-27-map13',
  '2020_ortho': 'assets/maps/map_2020_ortho.jpg?v=2026-12-27-map13',
};

const INITIAL_ERA = 1;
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

// 세부 시점마다 까는 기본 지도(없으면 ERA_DEFAULT_MAP). 1913 지적원도는 병원 터 안이 비어 있어 1910–16에만 쓰고, 그 뒤는 전체를 덮는 1922 경성도를 쓴다(2026-12-22 사용자 말씀).
const ERA_SUB_DEFAULT_MAP = {
  2: { 1923: '1922_topo', 1925: '1922_topo' },
};

function defaultMapForEra(eraNum, subYear = state.subYear) {
  return ERA_SUB_DEFAULT_MAP[eraNum]?.[subYear] || ERA_DEFAULT_MAP[eraNum];
}

const state = {
  era: INITIAL_ERA,
  // 지금 시대의 세부 연도: 2기(1910–1925) 1916(경성의전 이전) · 1923(경성의전 건립) · 1925(외래본관 완공 · 기본값),
  // 3기(1926–1945) 1928(목조 병동) · 1936(북측 RC 개축) · 1945(전 병동 개축 · 기본값). 시대 범위 밖 값이면 getTerrainYear 가 대표 연도를 쓴다.
  subYear: 1945,
  subYearByEra: { 2: 1925, 3: 1945 }, // 시대마다 마지막으로 고른 세부 연도
  frustumAllEras: false, // false: 지금 시대의 사진 아이콘만 보인다(켜진 사진은 예외)
  mapLayer: ERA_DEFAULT_MAP[INITIAL_ERA],
  exag: 1.0,
  contourAlpha: 0.35,
  roadAlpha: 0.5,
  showLabels: true,
  showRoads: true,
  showFrustums: false, // 첫 화면을 비워 두려고 끈 채로 시작한다(옛 사진 목록을 열면 켜진다)
  showGhost: true,
  showWalls: true,
  showTrees: true,
  showContext: true,
  wireframe: false,
  showExcavation: false,
  showExcavationBadges: true,
  excavationFilter: 'all',
  selectedExcavationId: null,
  showMadeungsanLegend: true,
  madeungsanHiddenCats: new Set(),
  showClockVisibility: false,
  clockVisOpacity: 0.82,
  showClockVisRings: true,
  clockVisHiddenZones: new Set(),
  showMainInterior: false,
  activeInteriorId: null, // null | 'daehan_main' | 'charity_ward_sw_1916'
  mainInteriorMode: '1f', // '1f' | '2f' | 'split'
  showMainIntLabels: true,
  showMainIntFurniture: true,
  selectedMainIntRoomId: null,
  leftIndexTab: 'all', // 'all' | 'buildings' | 'contents' | 'inscriptions' | 'photos' | 'excavation'
  searchScope: 'era', // 'era' (지금 시대) | 'all' (모든 시대)
  drawer: null, // 오른쪽 창: 'detail' | 'map' | 'photo' | 'help' | null
  selectedId: null,
  selectedContentId: null,
  selectedPersonId: null,
  selectedInscriptionId: null,
  searchQuery: '',
  catFilter: 'all',
  activePresetId: null,
  photoOverlayActive: false,
  photoViewMode: 'first_person', // 'first_person' | 'third_person'
  showPhotoCallouts: true,
  photoZoom: 1.0,
  photoAspect: 1.4324,
  userHasOrbitedFromAnchor: false,
  photoCompareMode: 'era', // 'era' (당시 사진 vs 당시 복원) | 'present' (당시 사진 vs 지금 모습)
  photoBlendMode: 'alpha',     // 'alpha' | 'wipe'
  photoLockOnMove: true,
  presetAnchorPos: null,
  presetAnchorTgt: null,
  presetAnchorFov: null,
  savedEraBeforePhoto: null,
  savedMapBeforePhoto: null,
  savedLabelsBeforePhoto: null,
  savedFrustumsBeforePhoto: null,
  pnpActive: false,
  pnpPhotoUrl: null,
  pnpPhotoName: '',
  pnpNaturalW: 1200,
  pnpNaturalH: 900,
  pnpPendingUV: null,
  pnpPairs: [],
  pnpLastSolved: null,
  pnpPhotoBlob: null,
  pnpEditingId: null,
  pnpView: { zoom: 1, panX: 0, panY: 0 },
};

let demData, buildingsData, vectorsData, presetsData;
let excavationData = null;
let downloadLinksData = null;
let excavationSys = null;
let contentsData = null;
let inscriptionsData = null;
let reportsData = null;
let explorer = null;
let madeungsanData = null;
let madeungsanSys = null;
let clockVisData = null;
let clockVisSys = null;
let mainInteriorData = null;
let mainInteriorSys = null;
let medSchoolInteriorData = null;
let medSchoolInteriorSys = null;
let landmarks3dData = null;
let archiveVersionData = null;
let mapCalibMetrics = null;
let pnpAnchorsGroup = null;
let modelsManifest = { models: {} };
let glbCache = new Map();
const _eraLoadPromises = new Map();
let _eraPillElement = null;
let scene, camera, renderer, labelRenderer, controls;
let terrainMesh, terrainGeom, contourMesh, skirtMesh;
let buildingsSys = null;
let wallsGroup, treesGroup, frustumsGroup, highlightBox;
let modernHospitalGroundsGroup = null;
let era7MainPlazaGroup = null;
let era6LobbyPodiumGroup = null;
// 지도별 정합 도로 그룹 (17종 배경지도 ↔ 17종 도로 키. 지도가 바뀌면 길도 그 지도의 것으로 바뀐다)
// 길은 지금 보는 지도의 것만 만든다(roadLayerSpecs 에 재료만 두고, 그 지도를 볼 때 ensureRoadLayer 가 만든다)
const roadLayerSpecs = {};
const mapRoadGroups = {};
const mapRoadLabelGroups = {};

const ROAD_KEY_BY_MAP = {
  '1906_madeungsan': 'era0',
  '1908_blueprint': 'era1',
  '1908_changgyeong': 'map1908cg',
  '1913_cadastral': 'map1913',
  '1916_site': 'era2',
  '1922_topo': 'map1922',
  '1937_topo': 'era3',
  '1936_parcel': 'map1936',
  '1946_ams': 'map1946',
  '1951_ams_l952': 'map1951',
  '1968_seoul': 'map1968',
  '1970_ams_l952': 'map1970',
  '1989_era6_map': 'era6',
  '1989_ortho': 'ortho1989',
  '1996_ortho': 'ortho1996',
  'present_osm': 'modern',
  '2020_ortho': 'ortho2020',
};

const ROAD_SOURCE_LABEL_BY_MAP = {
  '1906_madeungsan': '도로 기준: 1906 마등산실형도(1:1,200) · 바깥 1903 한국경성전도(1:10,000) (전차선 제외)',
  '1908_blueprint': '도로 기준: 1908 대한의원 배치도 원도(1:300) · 서측 창경궁 RD04548(1:2,000) · 바깥 1907 최신경성전도(1:10,000) (전차선 제외)',
  '1908_changgyeong': '도로 기준: 장서각 RD04548 창경궁급비원평면도(1908.4 · 1:2,000) · 바깥 1907 최신경성전도(1:10,000)',
  '1913_cadastral': '도로 기준: 1913 연건·원남·동숭 지적원도 12도엽(1:600 道 필지) · 바깥 1922 경성도. 병원 터 안은 이 지도에 길이 그려져 있지 않음',
  '1916_site': '도로 기준: 1916 총독부의원 부지평면도(1:1,200)',
  '1922_topo': '도로 기준: 1922 조선총독부 경성도 (1:10,000)',
  '1937_topo': '도로 기준: 1937 조선총독부 1:10,000 경성지형도 (스탠퍼드 외방도 其三·其一)',
  '1936_parcel': '도로 기준: 1936 대경성정도 제5·4·2호 (1:6,000)',
  '1946_ams': '도로 기준: 1946 미 육군지도국(AMS L951) 서울도 프린스턴판 (1:12,500)',
  '1951_ams_l952': '도로 기준: 1951 미 육군지도국(AMS L952) 서울북부도 (1:12,500 · 1947·1948·1950년 항공사진)',
  '1968_seoul': '도로 기준: 1968 최신서울특별시가도 (1:9,000)',
  '1970_ams_l952': '도로 기준: 1970 미 육군 측지사령부(L952) 서울 시가도 (1:20,000)',
  '1989_era6_map': '도로 기준: 1989–1996 6기 전용 도로망 (대학천 복개 완료 · 2004년 이후 신축 구역 제외)',
  '1989_ortho': '도로 기준: 현대 OSM 길 가운데 1989 정사영상에 보이는 길',
  '1996_ortho': '도로 기준: 현대 OSM 길 가운데 1996 정사영상에 보이는 길',
  'present_osm': '도로 기준: 2023 현대 OSM · 도로명주소',
  '2020_ortho': '도로 기준: 현대 OSM · 도로명주소의 길 가운데 2020 정사영상에 보이는 길',
};

// 동쪽 날개채 남동 팔각 탑: 지금까지 서 있는 것으로 보고 모든 시기에 보인다. 숨기는 끝 해는
// buildings.json 의 annex_east.turret.yearTo 에만 두며, 지금은 값이 없다(아래 eastTurretVisible).
// 근거: 2021년 보수공사 수리보고서의 준공도면 「대한의원 별관 정면도」(PDF 155쪽)와 국가유산청 3차원 실측(HS248)에 탑이 있다.
// 1972～1996년 항공사진에서 본 기록은 작업일지 2026-12-25에 있다. 「1930년대 사진에는 없어 1931년 뒤에는 숨긴다」던 앞 설명(2026-12-12)은 뺐다.
// 사진을 켰을 때 그 사진의 연도보다 늦게 모습을 갖춘 건물은 숨긴다(건물 id → 이 연도부터 보임).
// 공사 중 새 본관: 1968년 3월 기공, 1973년 외관 골조(buildings.json 그 항목의 note). 1968 정문 사진에는 고층부가 없다.
// 부속의원 수술실·외과처치병동(굴뚝 포함): 1924 유리원판·1926 연보·1928 『要覽』 사진에는 굴뚝과 건물이 없고 1936 대경성정도에는 있다 → 1929년 사진부터 보임(2026-12-13 조정 세션이 사진으로 확인).
const PRESET_YEAR_FROM = { r19282599_1977_const: 1973, keijo_hosp_surg_1930: 1929, charity_ward_sw_1916: 1909, west_clinic_s1_1916: 1909, charity_ward_corridor: 1909, west_clinic_w1_1916: 1909 };

const DEFAULT_ERA_BOUNDS = [
  { era: 0, max_year: 1907 },
  { era: 1, max_year: 1910 },
  { era: 2, max_year: 1925 },
  { era: 3, max_year: 1945 },
  { era: 4, max_year: 1967 },
  { era: 5, max_year: 1977 },
  { era: 6, max_year: 2001 },
  { era: 7, max_year: null },
];

function getPresetShotYear(p) {
  if (!p) return null;
  if (Number.isInteger(p.terrainYear)) return p.terrainYear;
  const f = Number.isInteger(p.shotFrom) ? p.shotFrom : null;
  const t = Number.isInteger(p.shotTo) ? p.shotTo : null;
  if (f !== null && t !== null) {
    const mid = Math.floor((f + t) / 2);
    return (t >= 1908 && mid < 1908) ? 1908 : mid;
  }
  if (t !== null) return t;
  if (f !== null) return f;
  if (Number.isInteger(p.yearPublished)) return p.yearPublished;
  return parseYearNumber(p.year);
}

function getPresetEra(p) {
  if (!p) return state.era;
  if (p.userSaved) return Number(p.era);
  const y = getPresetShotYear(p);
  if (y === null || !Number.isFinite(y)) return Number(p.era);
  const bounds = demData?.terrainPeriods?.eraBounds || DEFAULT_ERA_BOUNDS;
  for (const b of bounds) {
    if (b.max_year == null || y <= b.max_year) return Number(b.era);
  }
  return PRESENT_ERA;
}

function formatPresetShotRange(p) {
  if (!p) return '촬영 시기 모름';
  const f = Number.isInteger(p.shotFrom) ? p.shotFrom : null;
  const t = Number.isInteger(p.shotTo) ? p.shotTo : null;
  if (f !== null && t !== null) {
    if (f === t) return p.yearKind === '추정' ? `촬영 ${f} 추정` : `촬영 ${f}`;
    return `촬영 ${f}～${t} 추정`;
  }
  if (t !== null) return `촬영 ～${t} 추정`;
  if (f !== null) return `촬영 ${f}～ 추정`;
  return '촬영 시기 모름';
}

function formatPresetYearFull(p) {
  if (!p) return '';
  if (p.userSaved && p.shotFrom == null && p.shotTo == null && p.yearPublished == null) {
    return `${p.year}`;
  }
  const pub = Number.isInteger(p.yearPublished) ? p.yearPublished : null;
  const shot = formatPresetShotRange(p);
  if (pub !== null) return `수록 ${pub} · ${shot}`;
  if (shot === '촬영 시기 모름' && p.year) {
    const py = parseYearNumber(p.year);
    if (p.yearKind === '수록' && py !== null) return `수록 ${py} · 촬영 시기 모름`;
    return `${p.year} · 촬영 시기 모름`;
  }
  return shot;
}

// 앞선 땅과 사진기 값으로 적은 까닭은 지금 값의 설명이 아니므로 화면에 보이지 않는다
// 출처 글의 파일 이름과 작업 표시를 문헌·사진 이름으로 바꿔 보인다. 자료 파일의 글은 등급을 매기는 데 쓰므로 고치지 않는다.
const SOURCE_FILE_LABELS = [
  [/^(?:commons_1968_seoul|map_1968_seoul)/, '1968 서울특별시가도'],
  [/^(?:webzine201709_)?menu6-/, '서울대학교병원 웹진 2017년 9월호 사진'],
  [/^snuh_/, '서울대학교병원 누리집 사진'],
  [/배치도\.dwg$/, '사적 서울 대한의원 배치도'],
  [/daehan_1910\.jpg$|commons_1910_daehan/, '1910년 대한의원 사진'],
  [/daehan_2025\.jpg$/, '2025년 대한의원 사진'],
  [/user_tower_photo/, '시계탑 현장 사진'],
  [/keijo_univ|med_main|keijo_med/, '경성제국대학 의학부 사진'],
  [/^seoularchive_/, '1983년 본관 사진'],
  [/commons/, '위키미디어 공용 사진'],
  [/^dem_/, '지형 자료'],
];
function readableSource(text) {
  const file = String.raw`[\w가-힣./\-]+\.(?:jpe?g|png|json|dwg|obj|js)`;
  return String(text || '')
    .replace(/《대한의원본관 실측조사보고서》\(2002\)/g, 'report3')
    .replace(/\breport3\b/g, '《대한의원본관 실측조사보고서》(2002)')
    .replace(/ \+ (?:menu6-5\.jpg )?[^+(;]*높이 기준\([^;)]*; 바닥 윤곽 \w+\)/g, '. 층수는 추정')
    .replace(/ 개별 대조\(2020 \d+층 미존재 → \d+층 교체; 바닥 윤곽 \w+\)/g, '')
    .replace(/tile_map:tl_spbd_buld #\d+, /g, '').replace(/\(gro_flo_co\)/g, '')
    .replace(/(?:공식 )?tl_spbd_buld (#\d+)/g, '건물 자료 $1')
    .replace(/같은 모델 [\w]+\.glb(?:를)? ?/g, '같은 모델을 ').replace(/공용 모델 [\w]+\.glb/g, '공용 모델')
    .replace(/같은 모델을 (\d+동)에 공용/g, '같은 모델을 $1에 씀').replace(/같은 모델을 공용/g, '같은 모델을 씀')
    .replace(/, 20\d\d-\d\d-\d\d(?=[,)])/g, '').replace(/\(20\d\d-\d\d-\d\d, /g, '(')
    .replace(/, category=campus 분류/g, '').replace(/daehan_timelapse\.js \/ /g, '')
    .replace(/(p-\d+)\.png/g, '$1').replace(/·(\d+)\.png/g, '·$1')
    .replace(new RegExp(` ?\\((?:${file}|HS248_[^()]*\\.obj|seoul_ortho_[\\d/]+)\\)`, 'g'), '')
    .replace(/seoul_ortho_(\d{4})\/(\d{4})/g, '$1·$2 정사영상').replace(/seoul_ortho_(\d{4})/g, '$1 정사영상')
    .replace(new RegExp(file, 'g'), (m) => (SOURCE_FILE_LABELS.find(([rx]) => rx.test(m)) || [null, '사진'])[1])
    .replace(/(서울대학교병원 누리집 사진|위키미디어 공용 사진)[·,] ?\1/g, '$1')
    .replace(/\bphoto_\w+(?:·\w+)*/g, '').replace(/tl_spbd_buld/g, '서울시 건물 자료').replace(/ ?[\w]+\.glb/g, '')
    // 모형을 만들며 적은 말: 시대마다 나누어 쓰는 모형 표시, 재질을 가져온 파일, 높이 자료의 약자
    .replace(/ ?\((?:\d기(?:[·～]\d기)*) (?:공용|전용) 모델\)/g, '').replace(/, 재질은 \w+\.blend에서 Append/g, '').replace(/ ?\(cid=\d+\)/g, '')
    .replace(/매스/g, '모형').replace(/GBA LoD\d/g, 'GBA').replace(/GBA(?: LoD\d)? (\d[\d.]*m)/g, '높이 $1(Global Building Atlas)').replace(/GBA 높이/g, '높이는 Global Building Atlas').replace(/\bGBA\b/g, 'Global Building Atlas')
    .replace(/모형로/g, '모형으로').replace(/ \(공용 모델\)/g, '').replace(/(국가기록원(?: [^「」()·,]*)?「[^」]*」[^(]{0,8}\()nak_/g, '$1').replace(/(국가기록원 [^「」(),·]{1,12}\()nak_/g, '$1').replace(/국가기록원 (?:도면 )?nak_(\d+)/g, '국가기록원 $1').replace(/\bnak_(\d+)/g, '국가기록원 $1').replace(/국가기록원 nak_(?=\d{4}_)/g, '')
    .replace(/\(\)/g, '').replace(/ {2,}/g, ' ').trim();
}

function currentHeightReason(hb) {
  const r = (hb?.reason || '').trim();
  return /^\d{4}-\d\d-\d\d 검토 때의 글/.test(r) ? '' : r;
}

function formatPresetHeightBasis(p) {
  const hb = p?.heightBasis;
  if (!hb || !hb.kind || p.positionStatus === '촬영 자리 모름') return '';
  const aglVal = Number.isFinite(hb.aglM) ? `${hb.aglM >= 0 ? '+' : ''}${hb.aglM.toFixed(1)}m` : '';
  if (hb.kind === '설명되지 않음' || hb.kind === '하한에 걸림') {
    return `촬영 높이 미확정${aglVal ? ` (계산값 ${aglVal})` : ''}`;
  }
  const aglTxt = aglVal ? ` (${aglVal})` : '';
  return `촬영 높이: ${hb.kind}${aglTxt}`;
}

function isPresetYearPublishedDifferent(p) {
  if (!p) return false;
  const py = parseYearNumber(p.year);
  if (py === null) return false;
  const f = Number.isInteger(p.shotFrom) ? p.shotFrom : null;
  const t = Number.isInteger(p.shotTo) ? p.shotTo : null;
  if (p.yearKind === '수록') {
    if (f === null && t === null) return true;
    return f !== py || t !== py;
  }
  return false;
}

function formatPresetListPrefix(p) {
  if (!p) return '';
  return `[${formatPresetShortTag(p)}]`;
}

function formatPresetShortTag(p) {
  if (!p) return '';
  // 촬영한 해를 범위로만 아는 사진은 한 해로 적지 않고 범위로 적는다
  const f = Number.isInteger(p.shotFrom) ? p.shotFrom : null;
  const t = Number.isInteger(p.shotTo) ? p.shotTo : null;
  if (f !== null && t !== null && f !== t) return `촬영 ${f}～${t} 추정`;
  return isPresetYearPublishedDifferent(p) ? `수록 ${p.year}` : `${p.year}`;
}

// ---------- 「사진 비교」 창의 사진 고르기 ----------
const YEONGHUIJEON_PLATE = /^(?:\d{4} )?국립중앙박물관 유리건판\(건판 (\d+)\) — (.+)$/;

let photoPickerHtml = '';

function photoPickGroupOf(p) {
  return p.userSaved || p.id === 'preset_live_pnp' ? 'mine' : String(getPresetEra(p));
}

// 제목 앞의 해는 바로 아래 줄에 촬영·수록 시기로 적으므로 뺀다
function photoPickRow(p) {
  const plate = YEONGHUIJEON_PLATE.exec(p.title);
  const title = plate ? plate[2] : p.title.replace(/^\d{4}(?:～\d{4})?(?:년대|년경|경| 무렵)? /, '');
  const when = p.id === 'preset_live_pnp' ? '외부 사진' : formatPresetYearFull(p);
  const meta = [when, plate ? `건판 ${plate[1]}` : '', p.positionStatus || ''].filter(Boolean).join(' · ');
  const on = state.activePresetId === p.id;
  return `<button type="button" class="res-item photo-pick-item${on ? ' selected' : ''}" data-pick-photo="${escapeHtml(p.id)}"${on ? ' aria-current="true"' : ''} title="${escapeHtml(p.title)}"><img class="res-thumb" src="${escapeHtml(p.photoUrl)}" alt="" loading="lazy" /><span class="res-body"><span class="res-title">${escapeHtml(title)}</span><span class="res-meta">${escapeHtml(meta)}</span></span></button>`;
}

// 시대 단추에서 고른 시대의 사진만 찍은 차례로 보인다. 사진을 켜면 그 사진 1줄로 접는다
function syncPhotoPicker() {
  const box = document.getElementById('photo-picker');
  if (!box || !Array.isArray(presetsData)) return;
  const groups = new Map();
  for (const p of presetsData) {
    const key = photoPickGroupOf(p);
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p);
  }
  const keys = [...groups.keys()].sort((a, b) => (a === 'mine') - (b === 'mine') || Number(a) - Number(b));
  const active = presetsData.find((p) => p.id === state.activePresetId);
  let html = '';
  if (active) {
    html += photoPickRow(active)
      + `<button type="button" class="link-btn" data-pick-toggle aria-expanded="${Boolean(state.photoPickOpen)}">${state.photoPickOpen ? '사진 목록 접기' : '다른 사진 고르기'}</button>`;
  }
  if (!active || state.photoPickOpen) {
    const wanted = state.photoPickGroup ?? String(state.era);
    const cur = groups.has(wanted) ? wanted : keys[0];
    const eraYears = (k) => document.querySelector(`.era-btn[data-era="${k}"] .era-year`)?.textContent.split('·').pop().trim() || '';
    html += `<div class="photo-pick-eras" role="group" aria-label="사진의 시대">${keys.map((k) => {
      const n = groups.get(k).length;
      const [top, sub] = k === 'mine' ? ['내가 저장한', `사진 ${n}장`] : [`${k}기 <strong>${n}장</strong>`, escapeHtml(eraYears(k))];
      return `<button type="button" class="photo-pick-era${k === cur ? ' active' : ''}" data-pick-group="${k}" aria-pressed="${k === cur}"><span>${top}</span><span>${sub}</span></button>`;
    }).join('')}</div>`;
    const list = [...(groups.get(cur) || [])];
    if (cur !== 'mine') list.sort((a, b) => getPresetShotYear(a) - getPresetShotYear(b));
    const plates = list.filter((p) => YEONGHUIJEON_PLATE.test(p.title));
    const rest = list.filter((p) => !plates.includes(p));
    const part = (name, rows) => `<div class="group-head"><span>${name} <strong>${rows.length}장</strong></span></div>${rows.map(photoPickRow).join('')}`;
    html += `<div class="photo-pick-list" data-group="${cur}">${plates.length && rest.length
      ? part('병원', rest) + part('영희전 · 1925년 국립중앙박물관 유리건판', plates)
      : list.map(photoPickRow).join('')}</div>`;
  }
  if (photoPickerHtml === html) return;
  const old = box.querySelector('.photo-pick-list');
  const keep = old ? { group: old.dataset.group, top: old.scrollTop } : null;
  box.innerHTML = html;
  photoPickerHtml = html;
  const now = box.querySelector('.photo-pick-list');
  if (now && keep?.group === now.dataset.group) now.scrollTop = keep.top;
}

function formatPresetEraBtnYear(p) {
  if (!p) return '';
  const f = Number.isInteger(p.shotFrom) ? p.shotFrom : null;
  const t = Number.isInteger(p.shotTo) ? p.shotTo : null;
  if (f !== null && t !== null) return f === t ? `${f}` : `${f}～${t}`;
  if (t !== null) return `～${t}`;
  if (f !== null) return `${f}～`;
  if (Number.isInteger(p.yearPublished)) return `수록 ${p.yearPublished}`;
  return `${p.year}`;
}

function activePresetYear() {
  const p = state.activePresetId ? presetsData?.find((x) => x.id === state.activePresetId) : null;
  const y = getPresetShotYear(p);
  return y !== null ? y : NaN;
}

// 동쪽 날개채 팔각 탑이 보이는 끝 해는 buildings.json 의 annex_east.turret.yearTo 에만 있다. 값이 없으면 언제나 보인다.
function eastTurretVisible(b) {
  const yearTo = b?.turret?.yearTo;
  if (!Number.isFinite(yearTo)) return true;
  return getTerrainYear(state.era) <= yearTo;
}

function activeRoadLayerKey() {
  const key = ROAD_KEY_BY_MAP[state.mapLayer];
  if (key && roadLayerSpecs[key]) return key;
  if (state.era <= 3) return `era${state.era}`;
  if (state.era === 4) return roadLayerSpecs.map1951 ? 'map1951' : 'map1946';
  if (state.era === 5) return roadLayerSpecs.map1970 ? 'map1970' : 'map1968';
  if (state.era === 6) return roadLayerSpecs.era6 ? 'era6' : 'modern';
  return 'modern';
}
let mountainGroup = null;
let activeBeaconGroup = null;
let extraCalloutGroup = null;
let daehanPlazaGroup = null;
let daehanPlazaTreeNodes = [];
// 1~5기(<=1977)는 근대 원형 화단·진입 석축(daehan_front_plaza_early.glb), 6~7기(>=1978)는 현대 판석·2단 분수대(daehan_front_plaza_now.glb)를 쓴다
let daehanPlazaNowGroup = null;
let daehanPlazaNowTreeNodes = [];
let activeTerrainHeights = null;
let currentBuildingMats = null;
let activeUploadObjectUrl = null;
let _pnpOccSignature = '';
let texLoader = new THREE.TextureLoader();
const loadedMaps = new Map();

function escapeHtml(val) {
  return String(val ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function rememberUploadObjectUrl(file) {
  if (activeUploadObjectUrl) {
    try { URL.revokeObjectURL(activeUploadObjectUrl); } catch (_) {}
  }
  activeUploadObjectUrl = URL.createObjectURL(file);
  return activeUploadObjectUrl;
}

function setLoadingStatus(msg, isError = false) {
  const overlay = document.getElementById('loading-overlay');
  const box = document.getElementById('loading-box');
  if (!overlay || !box) return;
  overlay.classList.remove('hidden');
  box.classList.toggle('is-error', isError);
  if (isError) box.innerHTML = msg;
  else box.textContent = msg;
}

function hideLoadingOverlay() {
  document.getElementById('loading-overlay')?.classList.add('hidden');
}

function getOrCreateEraLoadingPill() {
  if (_eraPillElement && _eraPillElement.isConnected) return _eraPillElement;
  let el = document.getElementById('era-loading-pill');
  if (!el && document.body) {
    el = document.createElement('div');
    el.id = 'era-loading-pill';
    el.className = 'era-loading-pill hidden';
    el.setAttribute('aria-live', 'polite');
    document.body.appendChild(el);
  }
  _eraPillElement = el;
  return el;
}

function setEraLoadingPill(text, visible = true) {
  const el = getOrCreateEraLoadingPill();
  if (!el) return;
  if (!visible || !text) {
    el.classList.add('hidden');
    el.textContent = '';
    return;
  }
  el.textContent = text;
  el.classList.remove('hidden');
}

function ensureEraModelsLoaded(eraNum) {
  if (!buildingsData || !modelsManifest?.models) return Promise.resolve(0);
  const missingIds = [];
  for (const b of buildingsData) {
    if (b.eras.includes(eraNum) && modelsManifest.models[b.id] && !glbCache.has(b.id)) {
      missingIds.push(b.id);
    }
  }
  if (!missingIds.length) {
    if (buildingsSys) {
      const attached = attachLoadedModelsToScene(
        buildingsSys,
        glbCache,
        getWorldY,
        buildingsData.filter((b) => b.eras.includes(eraNum)).map((b) => b.id)
      );
      if (attached.length > 0) {
        _pnpOccSignature = '';
        updateEraVisibility();
      }
    }
    return Promise.resolve(0);
  }

  if (_eraLoadPromises.has(eraNum)) {
    return _eraLoadPromises.get(eraNum);
  }

  const p = (async () => {
    setEraLoadingPill(`${eraNum}기 3D 모델 불러오는 중...`);
    // 받은 모델부터 장면에 세운다. 다 받을 때까지 기다리면 그동안 지도에 건물이 하나도 없다.
    let attachedTotal = 0;
    let lastAttachMs = 0;
    let attachQueued = false;
    const attachArrived = () => {
      attachQueued = false;
      if (!buildingsSys) return;
      const attached = attachLoadedModelsToScene(buildingsSys, glbCache, getWorldY, missingIds);
      if (!attached.length) return;
      attachedTotal += attached.length;
      _pnpOccSignature = '';
      for (const bid of attached) {
        const item = buildingsSys.itemById?.get(bid) || buildingsSys.meshItems.find((m) => m.b.id === bid);
        if (item?.turretNode) {
          item.turretNode.visible = eastTurretVisible(item.b);
        }
      }
      if (state.era === eraNum) updateEraVisibility();
      if (state.selectedId && attached.includes(state.selectedId)) {
        syncHighlightBox();
      }
    };
    await loadBuildingModelsForIds(modelsManifest, missingIds, glbCache, (done, total) => {
      if (state.era === eraNum && total > 0) {
        setEraLoadingPill(`${eraNum}기 3D 모델 불러오는 중 (${done}/${total})`);
        const now = performance.now();
        if (!attachQueued && now - lastAttachMs > 400) {
          lastAttachMs = now;
          attachQueued = true;
          setTimeout(attachArrived, 0);
        }
      }
    });
    attachArrived();
    if (attachedTotal > 0 && state.era !== eraNum) updateEraVisibility();
    const attached = { length: attachedTotal };
    syncGlbLoadWarningUI();
    return attached.length;
  })().finally(() => {
    _eraLoadPromises.delete(eraNum);
    if (_eraLoadPromises.size === 0) {
      setEraLoadingPill('', false);
    }
  });

  _eraLoadPromises.set(eraNum, p);
  return p;
}

function getSafeCenterHorizontalBounds(vw) {
  if (document.body.classList.contains('pnp-stage-open')) {
    const stageRect = document.getElementById('pnp-calibrator-card')?.getBoundingClientRect();
    return { leftMin: stageRect ? Math.ceil(stageRect.right + 10) : 24, rightMax: vw - 24 };
  }
  if (document.body.classList.contains('panels-collapsed')) {
    return { leftMin: 24, rightMax: vw - 24 };
  }
  // 글 칸(목록·고른 자료·보고서)은 모두 왼쪽에, 설정 칸은 오른쪽에 있다. 보이는 칸의 끝을 지도의 끝으로 본다
  const shown = (id) => {
    const el = document.getElementById(id);
    return el && !el.classList.contains('collapsed') && !el.classList.contains('hidden') && getComputedStyle(el).visibility !== 'hidden' ? el.getBoundingClientRect() : null;
  };
  // 너비 1,000픽셀까지는 고른 자료가 오른쪽에 나오고 보고서는 화면을 덮는다
  const narrow = vw <= 1000;
  const lefts = (narrow ? ['panel-left'] : ['panel-left', 'panel-detail', 'report-reader']).map(shown).filter(Boolean).map((r) => r.right);
  const rRect = shown('panel-right') || (narrow ? shown('panel-detail') : null);
  const leftMin = lefts.length ? Math.ceil(Math.max(...lefts) + 10) : 24;
  const rightMax = rRect ? Math.floor(rRect.left - 12) : vw - 24;
  return { leftMin, rightMax };
}

function disposeCss2DGroup(group) {
  if (!group) return;
  group.traverse((o) => {
    if (o.isCSS2DObject && o.element && o.element.parentNode) {
      o.element.parentNode.removeChild(o.element);
    }
  });
}

let _sharedPalaceWallMats = null;
function getSharedPalaceWallMaterials() {
  if (_sharedPalaceWallMats) return _sharedPalaceWallMats;
  const maxAniso = renderer?.capabilities?.maxTextureSize
    ? Math.min(8, renderer.capabilities.getMaxAnisotropy?.() || 8)
    : 8;
  const loadTileTex = (url) => {
    const tex = texLoader.load(url);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.anisotropy = maxAniso;
    return tex;
  };
  const masonryTex = loadTileTex('assets/textures/wall_masonry_tex_3c794f74.png');
  const giwaTex = loadTileTex('assets/textures/giwa_scan_albedo_28980506.jpg'); // 명정전 실측 지붕을 편 무늬 1장 5.918 × 6.251 m
  giwaTex.repeat.set(1.5 / 5.918, 0.83 / 6.251);
  _sharedPalaceWallMats = {
    plinth: new THREE.MeshStandardMaterial({ color: 0xb2afa6, roughness: 0.90, metalness: 0.02 }),
    body: new THREE.MeshStandardMaterial({ map: masonryTex, color: 0xddd4c5, roughness: 0.88, metalness: 0.02 }),
    limeBand: new THREE.MeshStandardMaterial({ color: 0xebe5d9, roughness: 0.86, metalness: 0.0 }),
    eaveWood: new THREE.MeshStandardMaterial({ color: 0x3b2c22, roughness: 0.88, metalness: 0.02 }),
    roofGiwa: new THREE.MeshStandardMaterial({ map: giwaTex, color: 0xc7c7c7, roughness: 0.92, metalness: 0.0 }),
    ridgeGiwa: new THREE.MeshStandardMaterial({ color: 0x54554f, roughness: 0.92, metalness: 0.0 }),
  };
  return _sharedPalaceWallMats;
}

function getSharedBuildingMaterialSet() {
  const s = currentBuildingMats ? new Set(Object.values(currentBuildingMats)) : new Set();
  if (_sharedPalaceWallMats) {
    for (const m of Object.values(_sharedPalaceWallMats)) s.add(m);
  }
  return s.size > 0 ? s : null;
}

function disposeObject3D(group, skipMaterials = null) {
  if (!group) return;
  const disposedGeo = new Set();
  const disposedMat = new Set();
  group.traverse((o) => {
    if (o.geometry && typeof o.geometry.dispose === 'function' && !disposedGeo.has(o.geometry)) {
      o.geometry.dispose();
      disposedGeo.add(o.geometry);
    }
    if (o.material) {
      const mats = Array.isArray(o.material) ? o.material : [o.material];
      for (const m of mats) {
        if (!m || typeof m.dispose !== 'function' || disposedMat.has(m)) continue;
        if (skipMaterials && skipMaterials.has(m)) continue;
        m.dispose();
        disposedMat.add(m);
      }
    }
  });
}

function syncGlbLoadWarningUI() {
  const el = document.getElementById('glb-load-warning');
  if (!el) return;
  const failures = getGlbLoadFailures();
  if (!failures.length) {
    el.classList.add('hidden');
    el.textContent = '';
    return;
  }
  const sample = failures.slice(0, 3).map((f) => f.id).join(', ');
  const more = failures.length > 3 ? ` 외 ${failures.length - 3}건` : '';
  el.textContent = `⚠ 3D 모델 로드 누락 ${failures.length}건 (${sample}${more}) — 상자 대체 없이 비워 두었습니다.`;
  el.classList.remove('hidden');
}

function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.remove('hidden');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add('hidden'), 2600);
}

// 시대 단추를 눌렀을 때(사진을 켜지 않은 화면) 땅과 건물군을 고르는 대표 연도(각 기수 마지막 완공 기준)
const ERA_DEFAULT_YEAR = { 0: 1906, 1: 1908, 2: 1925, 3: 1945, 4: 1967, 5: 1977, 6: 2001, 7: 2023 };

function parseYearNumber(val) {
  if (val == null) return null;
  const m = String(val).match(/\d{4}/);
  return m ? Number(m[0]) : null;
}

function getTerrainYear(eraNum = state.era) {
  const e = Number(eraNum);
  if (state.activePresetId && presetsData) {
    if (state.photoCompareMode === 'present' && e === PRESENT_ERA) {
      return ERA_DEFAULT_YEAR[PRESENT_ERA];
    }
    const p = presetsData.find((x) => x.id === state.activePresetId);
    if (p && getPresetEra(p) === e) {
      const py = getPresetShotYear(p);
      if (py !== null) return py;
    }
  }
  // 2기·3기 세부 시점: state.subYear 가 그 시대 범위(2기 1910–1925, 3기 1926–1945) 안이면 그 연도를 쓴다
  if ((e === 2 || e === 3) && Number.isInteger(state.subYear)) {
    const lo = e === 2 ? 1910 : 1926;
    const hi = e === 2 ? 1925 : 1945;
    if (state.subYear >= lo && state.subYear <= hi) return state.subYear;
  }
  return ERA_DEFAULT_YEAR[e] ?? 2023;
}

function shouldUseModernDaehanPlaza(eraNum = state.era, activeYear = getTerrainYear(eraNum)) {
  if (Number.isFinite(activeYear)) return activeYear >= 1978;
  return Number(eraNum) >= 6;
}

function shouldShowModernUpperMainPlaza(eraNum = state.era, activeYear = getTerrainYear(eraNum)) {
  return Number(eraNum) === 6 || Number(eraNum) === 7 || (Number.isFinite(activeYear) && activeYear >= 1978);
}

function usesOldTerrain(eraNum) {
  return Boolean(demData && demData.heightsPre1978 && demData.pre1978Eras && demData.pre1978Eras.includes(Number(eraNum)));
}

// 대장(terrain_periods.json)을 읽지 못했을 때 쓰는 옛 갈래
function usesNowTerrain(eraNum) {
  return Boolean(demData && demData.heightsNow && demData.nowEras && demData.nowEras.includes(Number(eraNum)));
}

function heightsForYear(year, eraNum = state.era) {
  const tp = demData?.terrainPeriods;
  if (tp && tp.baseHeights) {
    const eraYears = tp.eraDefaultYear || ERA_DEFAULT_YEAR;
    let y = parseYearNumber(year) ?? eraYears[Number(eraNum)] ?? 2023;
    const y0 = y; // 1908년 땅으로 앞당기기 전의 연도. 1907년까지만 해당하는 행(0기의 건극당 마당)을 고를 때 쓴다
    if (y >= 1900 && y < 1908) y = 1908;
    const matched = [];
    for (let i = 0; i < tp.patchRows.length; i++) {
      const r = tp.patchRows[i];
      const t = r.year_to != null && r.year_to < 1908 ? y0 : y;
      if ((r.year_from == null || t >= r.year_from) && (r.year_to == null || t <= r.year_to)) {
        matched.push(i);
      }
    }
    const key = matched.join(',');
    if (tp.cache.has(key)) return tp.cache.get(key);
    const h = tp.baseHeights.slice();
    for (const idx of matched) {
      const r = tp.patchRows[idx];
      if (r.resolvedHeights) {
        for (let k = 0; k < h.length; k++) h[k] = r.resolvedHeights[k];
      } else if (r.resolvedCells) {
        for (const [ci, val] of r.resolvedCells) h[ci] = val;
      }
    }
    tp.cache.set(key, h);
    return h;
  }
  return heightsForEraLegacy(eraNum);
}

function heightsForEraLegacy(eraNum) {
  if (usesNowTerrain(eraNum)) return demData.heightsNow;
  if (usesOldTerrain(eraNum)) return demData.heightsPre1978;
  return demData?.heightsByEra?.[Number(eraNum)] || demData.heights;
}

// 연도별 땅 높이: 대장이 있으면 바탕(terrain_now_2023.json) + 기간에 드는 옛 땅 행, 없으면 이전 방식
function heightsForEra(eraNum, year = null) {
  if (demData?.terrainPeriods?.baseHeights) {
    const y = year != null ? year : (ERA_DEFAULT_YEAR[Number(eraNum)] ?? 2023);
    return heightsForYear(y, eraNum);
  }
  return heightsForEraLegacy(eraNum);
}

function heightsForCurrentState() {
  if (demData?.terrainPeriods?.baseHeights) {
    return heightsForYear(getTerrainYear(state.era), state.era);
  }
  return heightsForEraLegacy(state.era);
}

// 창경원 북쪽 땅(대온실이 있는 곳, z -560～-440). 높이는 장서각 RD04555 등고선, 그림은 켠 지도를 북쪽으로 이어 편 것이다.
let northMesh = null;
// 두 번 누르기·휠 조준·도는 중심이 보는 땅. 북쪽 땅이 보이는 시대에는 그 땅도 넣는다
const groundTargets = () => (northMesh?.visible ? [terrainMesh, northMesh.children[0]] : [terrainMesh]);
const northTex = new Map();
const NORTH_MAP_ALIAS = { '1916_site': '1922_topo', '1936_parcel': '1937_topo' };
function northGround() {
  return demData?.north && Number(state.era) >= 1 && state.mapLayer !== '1906_madeungsan' ? demData.north : null;
}

function sampleNorth(n, x, z) {
  const b = n.bounds_m;
  const fx = Math.min(n.nx - 1.0001, Math.max(0, (x - b.x_min) / n.step_m));
  const fz = Math.min(n.nz - 1.0001, Math.max(0, (z - b.z_min) / n.step_m));
  const ix = Math.floor(fx), iz = Math.floor(fz), tx = fx - ix, tz = fz - iz, h = n.heights, i = iz * n.nx + ix;
  return (h[i] * (1 - tx) + h[i + 1] * tx) * (1 - tz) + (h[i + n.nx] * (1 - tx) + h[i + n.nx + 1] * tx) * tz;
}

function syncNorthGround() {
  const n = demData?.north;
  if (!n || !scene) return;
  const b = n.bounds_m;
  if (!northMesh) {
    const w = b.x_max - b.x_min, d = b.z_max - b.z_min;
    const geo = new THREE.PlaneGeometry(w, d, n.nx - 1, n.nz - 1);
    geo.rotateX(-Math.PI / 2);
    geo.translate((b.x_min + b.x_max) / 2, 0, (b.z_min + b.z_max) / 2);
    northMesh = new THREE.Group();
    const top = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ roughness: 0.9, metalness: 0.02 }));
    top.receiveShadow = true;
    const side = new THREE.Mesh(new THREE.BoxGeometry(w, 14, d), skirtMesh.material);
    side.position.set((b.x_min + b.x_max) / 2, 15, (b.z_min + b.z_max) / 2);
    northMesh.add(top, side);
    scene.add(northMesh);
  }
  northMesh.visible = Boolean(northGround());
  if (!northMesh.visible) return;
  const top = northMesh.children[0];
  const pos = top.geometry.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), z = pos.getZ(i);
    pos.setY(i, z > b.z_max - 0.01 ? getWorldY(x, b.z_max) : 25.0 + (sampleNorth(n, x, z) - 25.0) * state.exag);
  }
  pos.needsUpdate = true;
  top.geometry.computeVertexNormals();
  top.geometry.computeBoundingSphere();
  top.geometry.computeBoundingBox();
  // 이어지는 줄의 빛을 원래 땅과 같게 한다
  const nn = top.geometry.attributes.normal, tn = terrainGeom.attributes.normal, D = demData, B0 = D.bounds_m;
  const st = (B0.x_max - B0.x_min) / (D.nx - 1);
  for (let i = 0; i < pos.count; i++) {
    if (pos.getZ(i) <= b.z_max - 0.01) continue;
    const f = Math.min(D.nx - 1.0001, Math.max(0, (pos.getX(i) - B0.x_min) / st)), k = Math.floor(f), t = f - k;
    const v = new THREE.Vector3(tn.getX(k) * (1 - t) + tn.getX(k + 1) * t, tn.getY(k) * (1 - t) + tn.getY(k + 1) * t, tn.getZ(k) * (1 - t) + tn.getZ(k + 1) * t).normalize();
    nn.setXYZ(i, v.x, v.y, v.z);
  }
  nn.needsUpdate = true;
  const key = NORTH_MAP_ALIAS[state.mapLayer] || state.mapLayer;
  if (!northTex.has(key)) {
    const t = texLoader.load(`assets/maps/north/${key}.jpg?v=2027-01-01-2`);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    northTex.set(key, t);
  }
  if (top.material.map !== northTex.get(key)) {
    top.material.map = northTex.get(key);
    top.material.needsUpdate = true;
  }
}

function sampleDem(x, z) {
  const { x_min, x_max, z_min, z_max } = demData.bounds_m;
  const { nx, nz } = demData;
  if (z < z_min) {
    const n = northGround();
    if (n && x >= n.bounds_m.x_min && x <= n.bounds_m.x_max) return sampleNorth(n, x, z);
  }
  const heights = heightsForCurrentState();
  const fx = Math.max(0, Math.min(nx - 1.0001, ((x - x_min) / (x_max - x_min)) * (nx - 1)));
  const fz = Math.max(0, Math.min(nz - 1.0001, ((z - z_min) / (z_max - z_min)) * (nz - 1)));
  const ix = Math.floor(fx), iz = Math.floor(fz);
  const tx = fx - ix, tz = fz - iz;
  const h00 = heights[iz * nx + ix];
  const h10 = heights[iz * nx + ix + 1];
  const h01 = heights[(iz + 1) * nx + ix];
  const h11 = heights[(iz + 1) * nx + ix + 1];
  return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz;
}

function getWorldY(x, z) {
  const raw = sampleDem(x, z);
  return 25.0 + (raw - 25.0) * state.exag;
}

function xzToLonLat(x, z) {
  const [ox, oy] = demData.origin_lonlat;
  const mPerLon = 111320 * Math.cos((oy * Math.PI) / 180);
  const mPerLat = 110940;
  return [ox + x / mPerLon, oy - z / mPerLat];
}

const MAX_CACHED_MAPS = 4;

function evictOldestMapTex(cacheMap, activeKey, maxSize = MAX_CACHED_MAPS) {
  const evicted = [];
  while (cacheMap.size > maxSize) {
    let victimKey = null;
    for (const k of cacheMap.keys()) {
      if (k !== activeKey) {
        victimKey = k;
        break;
      }
    }
    if (victimKey === null) break;
    const oldTex = cacheMap.get(victimKey);
    if (oldTex && typeof oldTex.dispose === 'function') {
      oldTex.dispose();
    }
    cacheMap.delete(victimKey);
    evicted.push(victimKey);
  }
  return evicted;
}

function loadMapTex(key) {
  if (loadedMaps.has(key)) {
    const existing = loadedMaps.get(key);
    loadedMaps.delete(key);
    loadedMaps.set(key, existing);
    return existing;
  }
  const maxAniso = renderer?.capabilities?.maxTextureSize
    ? Math.min(8, renderer.capabilities.getMaxAnisotropy?.() || 8)
    : 8;
  const p = texLoader.load(MAP_URLS[key], (t) => {
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = maxAniso;
    if (state.activePresetId) drawLocatorMinimap();
  });
  loadedMaps.set(key, p);
  evictOldestMapTex(loadedMaps, state.mapLayer, MAX_CACHED_MAPS);
  return p;
}

/**
 * Distant Seoul Mountain Horizon Backdrop (내사산 북악산 342m · 인왕산 338m + 원경 북한산 보현봉 714m · 문수봉 727m)
 * Coordinates converted directly from WGS84 peak positions relative to Daehan Uiwon origin (126.998964, 37.578438).
 */
function buildMountainBackdrop() {
  if (mountainGroup) scene.remove(mountainGroup);
  mountainGroup = new THREE.Group();

  function makeRidgeMesh(spine, frontSpread, backSpread, topRgb, baseRgb, baseY = 30.0) {
    const positions = [];
    const colors = [];
    const pushV = (x, y, z, rgb) => {
      positions.push(x, y, z);
      colors.push(rgb[0], rgb[1], rgb[2]);
    };
    const pushTri = (a, ca, b, cb, c, cc) => {
      pushV(a[0], a[1], a[2], ca);
      pushV(b[0], b[1], b[2], cb);
      pushV(c[0], c[1], c[2], cc);
    };

    for (let i = 0; i < spine.length - 1; i++) {
      const p0 = spine[i];
      const p1 = spine[i + 1];
      const dx = p1[0] - p0[0];
      const dz = p1[2] - p0[2];
      const len = Math.hypot(dx, dz) || 1;
      // Normal pointing roughly South-East toward campus (+Z/+X)
      let nx = -dz / len;
      let nz = dx / len;
      if (nx * 0.35 + nz * 0.93 < 0) {
        nx = -nx;
        nz = -nz;
      }
      const mid0 = [p0[0] + nx * frontSpread * 0.42, baseY + (p0[1] - baseY) * 0.44, p0[2] + nz * frontSpread * 0.42];
      const mid1 = [p1[0] + nx * frontSpread * 0.42, baseY + (p1[1] - baseY) * 0.44, p1[2] + nz * frontSpread * 0.42];
      const f0 = [p0[0] + nx * frontSpread, baseY, p0[2] + nz * frontSpread];
      const f1 = [p1[0] + nx * frontSpread, baseY, p1[2] + nz * frontSpread];
      const b0 = [p0[0] - nx * backSpread, baseY, p0[2] - nz * backSpread];
      const b1 = [p1[0] - nx * backSpread, baseY, p1[2] - nz * backSpread];

      const midRgb = [
        topRgb[0] * 0.52 + baseRgb[0] * 0.48,
        topRgb[1] * 0.52 + baseRgb[1] * 0.48,
        topRgb[2] * 0.52 + baseRgb[2] * 0.48,
      ];
      // Upper ridge face
      pushTri(p0, topRgb, mid0, midRgb, p1, topRgb);
      pushTri(p1, topRgb, mid0, midRgb, mid1, midRgb);
      // Lower skirt face fading smoothly into sky/horizon
      pushTri(mid0, midRgb, f0, baseRgb, mid1, midRgb);
      pushTri(mid1, midRgb, f0, baseRgb, f1, baseRgb);
      // Back slope
      pushTri(p0, topRgb, p1, topRgb, b0, baseRgb);
      pushTri(p1, topRgb, b1, baseRgb, b0, baseRgb);
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));
    geo.computeVertexNormals();
    const mat = new THREE.MeshBasicMaterial({
      vertexColors: true,
      fog: false,
      side: THREE.DoubleSide,
    });
    return new THREE.Mesh(geo, mat);
  }

  // 1. Far Bukhansan Skyline (족두리봉~향로봉~비봉~승가봉~문수봉 727m~보현봉 714m~형제봉 467m)
  const bukhansanSpine = [
    [-5500, 190, -3300],
    [-4955, 370, -3934], // 족두리봉
    [-4450, 430, -4450],
    [-3949, 535, -4921], // 향로봉
    [-3535, 560, -4888], // 비봉
    [-2926, 575, -5254], // 사모바위·승가봉
    [-2520, 645, -5450],
    [-2141, 727, -5631], // 문수봉 (727m)
    [-1760, 665, -5390],
    [-1400, 714, -5132], // 보현봉 (714m)
    [-1080, 555, -4650],
    [-817, 467, -4211],  // 형제봉 (467m)
    [-480, 320, -3550],
    [180, 210, -3150],
    [950, 130, -2950],
  ];
  mountainGroup.add(makeRidgeMesh(bukhansanSpine, 1150, 900, [0.73, 0.78, 0.82], [0.85, 0.88, 0.89], 35.0));

  // 2. Inner Seoul Ridge: Ansan (296m) -> Inwangsan (338m) -> Changuimun -> Bugaksan/Baegaksan (342m) -> Sukjeongmun (295m) -> Waryong/Seongbuk
  const bugakInwangSpine = [
    [-4950, 180, 780],
    [-4717, 296, 437],   // 안산 봉수대 (296m)
    [-4150, 142, -140],  // 무악재
    [-3880, 265, -440],
    [-3632, 338, -717],  // 인왕산 정상 (338m)
    [-3250, 278, -1010],
    [-2620, 168, -1430], // 창의문(자하문) 고개
    [-2180, 268, -1690],
    [-1920, 322, -1830],
    [-1735, 342, -1904], // 북악산(백악산) 정상 (342m)
    [-1540, 312, -1904],
    [-1320, 295, -1904], // 북악산 동능·숙정문 (295m)
    [-1040, 226, -1620],
    [-860, 205, -1480],  // 삼청공원·북악 동남능
    [-596, 175, -1482],  // 와룡공원·성균관 북능
    [-260, 152, -1720],
    [220, 128, -1920],
    [760, 115, -1850],
  ];
  mountainGroup.add(makeRidgeMesh(bugakInwangSpine, 720, 650, [0.64, 0.70, 0.75], [0.85, 0.87, 0.87], 32.0));

  scene.add(mountainGroup);
}

// 등고선 그림(overlay_contours.png)은 3～7기에만 얹는다. 0～2기는 지도에 인쇄된 등고선만 보인다(2026-12-30 사용자 지시).
function syncContourLayerForEra() {
  if (!contourMesh) return;
  contourMesh.visible = !(Number.isInteger(state.era) && state.era <= 2);
}

function buildTerrain() {
  const { x_min, x_max, z_min, z_max } = demData.bounds_m;
  const wM = x_max - x_min;
  const dM = z_max - z_min;
  const cx = (x_min + x_max) * 0.5;
  const cz = (z_min + z_max) * 0.5;

  terrainGeom = new THREE.PlaneGeometry(wM, dM, demData.nx - 1, demData.nz - 1);
  terrainGeom.rotateX(-Math.PI / 2);
  terrainGeom.translate(cx, 0, cz);

  const terrainMat = new THREE.MeshStandardMaterial({
    map: loadMapTex(state.mapLayer),
    roughness: 0.9,
    metalness: 0.02,
  });
  terrainMesh = new THREE.Mesh(terrainGeom, terrainMat);
  terrainMesh.receiveShadow = true;
  scene.add(terrainMesh);

  const cTex = texLoader.load('assets/maps/overlay_contours.png?v=2026-12-16-v1044');
  cTex.colorSpace = THREE.SRGBColorSpace;
  cTex.anisotropy = 8;
  const contourMat = new THREE.MeshBasicMaterial({
    map: cTex,
    transparent: true,
    opacity: state.contourAlpha,
    depthWrite: false,
  });
  contourMesh = new THREE.Mesh(terrainGeom, contourMat);
  contourMesh.position.y = 0.24;
  syncContourLayerForEra();
  scene.add(contourMesh);

  const skirtMat = new THREE.MeshStandardMaterial({ color: 0x3b352d, roughness: 0.95 });
  const skirtGeo = new THREE.BoxGeometry(wM, 14, dM);
  skirtMesh = new THREE.Mesh(skirtGeo, skirtMat);
  skirtMesh.position.set(cx, 15, cz);
  scene.add(skirtMesh);

  applyTerrainExaggeration();
}

function applyTerrainExaggeration() {
  activeTerrainHeights = heightsForCurrentState();
  const pos = terrainGeom.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    pos.setY(i, getWorldY(pos.getX(i), pos.getZ(i)));
  }
  pos.needsUpdate = true;
  terrainGeom.computeVertexNormals();
  syncNorthGround();
}

const ERA0_GUIDE_HTML = '<strong>0기 (～1907 대한의원 이전 · 마등산·함춘원):</strong> 광무 10년(1906) 7월 한성부 기수 김한표가 축척 1:1,200으로 측도한 《마등산실형도(馬登山實形圖)》(한국학중앙연구원 장서각 RD04549)에는 함춘원(含春苑)·마등산(馬登山)·책응소(策應所)와 관유 원야·민유 경지, 창경궁의 궁장, 영희전이 나온다. <span class="era-quote-cite">(원도에 등고선이 없어 3D 지형의 높이는 1908～1910년의 지형과 같다)</span>';

const ERA2_GUIDE_HTML = '<strong>2기 (1910–1925 조선총독부의원 · 경성의학전문학교):</strong> 「1910. 9. 29 대한의원은 총독부의원으로, 부속의학교는 총독부의원 의학강습소로 이관」 · 「1916. 4. 1 의학강습소가 경성의학 전문학교로 승격」 · 1917년 12월 총독부의원 마등산 동남 기슭에 교사 3동 준공 · 남서쪽 부속의학교 건물은 그 뒤 총독부의원 시료(무료) 외래 진료실로 쓰였다(총독부의원 제9회 연보 1쪽) · 「1923. 8. 시료 외래진료소 개축공사 완공」 · 「1924. 2. 보통 외래진료소 완공」 <span class="era-quote-cite">(《대한의원본관 실측조사보고서》 2002, 문화재청, 62쪽 · 『京城醫學專門學校一覽』 大正14年판 沿革略 6쪽)</span><br/>2기에 깔리는 지도는 1910～1916년이 1913 연건·원남·동숭 지적원도 12도엽, 1917～1925년이 1922 조선총독부 경성도다. 1926년 경성제국대학 의학부 출범부터는 3기다. 경성제국대학 의학부 부속의원 관제는 1928년 5월 28일 칙령 제96호로 정해져 6월 1일 시행되었다.';

const ERA4_GUIDE_HTML = '<strong>4기 (1946–1967 서울대 의대 부속병원):</strong> 「1946년 8월 22일 \'국립서울대학교 설립에 관한 법령\'에 의거하여 서울대학교 의학부와 경성의학전문학교가 통합, 국립서울대학교 의과대학이 출범하였다. 이에 따라 경성대학 의학부 부속병원(연건동)은 제1부속병원으로, 경성의학전문학교 부속병원은 제2부속병원으로 새로이 출범하였다.」 · 「종전 후 서울대학교 의과대학 및 부속병원은 미네소타 프로젝트, UNKRA, China Medical Board(미국 록펠러 재단) 등 선진국의 원조 및 기술지원과 내외의 학문적 열정을 바탕으로 눈부신 발전을 거듭하였다. 이후 6.25동란 시 피해를 입어 개수하였으나, 창호와 천장, 난간 등은 원래의 모습을 그대로 지니고 있어, 복구되면서 서울에서의 중추적 종합병원으로서의 기능을 하게 되었다.」 <span class="era-quote-cite">(《대한의원본관 실측조사보고서》 2002, 문화재청, 58쪽)</span> · 「건평6백여평의 4층콘크리트 본관을 짓게된것이다… 제2호관(학생관)을 가교사(음대가 쓰던)자리에다신축… 다시 제3관을신축… 서울대학교 생약연구소의 청사가 바로 잇대어지어져서」 <span class="era-quote-cite">(《경향신문》 1974.4.9 4면)</span>';

const ERA5_GUIDE_HTML = '<strong>5기 (1968–1977 새 본관 공사 · 구병동 존속):</strong> 「서울대학교 욋과대학부속병원 신축병동기공식이 16일 오후1시… 교수회관 앞뜰에서베풀어졌다.」 <span class="era-quote-cite">(《조선일보》 1968.3.17 7면)</span> · 「서울대학교치과대학과 부속병원은 5일 서울대종합개발10개년계획에따라 서울중구소공동구교사로부터 종로구연건동 서울의대구내에새로세워진 7층현대식건물로 이전,8일개원한다.」 <span class="era-quote-cite">(《경향신문》 1970.1.6 4면)</span> · 「서울대부속 醫學도서관(관장 金祐謙)이 16일 개관되었다. … 부채꼴 모양의 새로운 건축양식을띠고있다.」 <span class="era-quote-cite">(《경향신문》 1974.2.20 5면)</span> · 「정부에서는 1976년에 서울시 지방문화재로 대한의원 본관을 지정(서울시 지방문화재 사적 제248호)하여 보존하도록 조처하였고」 <span class="era-quote-cite">(《대한의원본관 실측조사보고서》 2002, 문화재청, 58쪽)</span> · 「지난74년에 완공할예정이던 서울대의대부속병원신축건물리 당초계획에서 3년이 지난 현재까지 70%전도밖에 진척되지않아 환자들에게 큰불편을주고있다.」 <span class="era-quote-cite">(《동아일보》 1977.6.16 6면)</span>';

const ERA6_GUIDE_HTML = '<strong>6기 (1978–2001 구 병동 철거와 새 본관):</strong> 「서울의 인구 증가에 따라 병실이 부족하여 구내에 증축이 계속되고 치과대학병원의 신축 등이 있었으나, 역시 태부족 현상을 극복할 수 없는 한계점에 이르러 1978년에 대한의원 본관 건물만 남기고, 여타의 건물들을 철거하고, 그 뒤편에 초현대식의 연건평 25,287평, 13층의 고층건물을 완성하니 이제 대한의원의 시대는 건물과 함께 종언을 고하게 되고, 신기원이 열리게 되었다. 현 서울대학교병원 본관 건물은 1968년 신축 기공식을 가진 후 10년 뒤인 1978년 7월 완공하였으며, 같은 시기 특수법인 서울대학교병원으로 거듭 태어났다.」 <span class="era-quote-cite">(《대한의원본관 실측조사보고서》 2002, 문화재청, 58쪽)</span><br/><strong>① 1978.9 구병동 철거 시작:</strong> 「6일 병원당국에 따르면 이날부터 현재 사용중인병동을 철거하게돼 앞으로 신병동이 완공,이전이끝날때까지는 현재 입원중인 환자이외에 새로 들어오는 환자는 받을수 없다는 것이다.」 <span class="era-quote-cite">(《경향신문》 1978.9.6 7면)</span><br/><strong>② 1979.2 구병동 철거(신문·웹진의 기록):</strong> 「서울대병원은 지난2월5일 신축병동으로 이사하면서 구병동의 시계탑건물만 남기고 모두 철거하기로 결정,2월중순부터 입원실 일부와 부속건물을 철거해왔는데 공사도중 진동으로 시계탑바로 아래벽에 폭2~5㎝ 길이3m가량 금이가」 <span class="era-quote-cite">(《동아일보》 1979.4.13 6면)</span> · 「1979년 2~3월경, ‘시계탑’은 비운을 맞게 되었다. 임상강의실(당시 주로 3학년 임상강의)을 중심으로 한 서쪽 날개채 부분이 해체되기에 이른 것이다.」 <span class="era-quote-cite">(김상태, 서울의대 웹진 《함춘인사이드》 제110호, 2018.1)</span><br/><strong>③ 서쪽 날개채 철거 — 1979.8.24 현상변경 · 공사 1980.5.8～5.28:</strong> 「1979년 8월 24일 구대한의원 본관의 서측 부속건물(56평)의 철거공사(현상변경-문일 1775-5049, 내역 : 공사비 284,821원, 시공자 공영토건 변강우, 기간 1980. 5. 8-5. 28)를 시작으로, 1980년 12월 3일에는 대한의원 본관(49,536평) 및 부속건물 개보수공사(현상변경-문일 1775-7854, 내역 : 공사비 129,206,000원, 시공자 공영토건 변강우, 기간 1981. 7. 1-12. 7)가 결정되어, 대한의원 본관을 실측조사하고 노후화된 건축, 설비, 전기 등의 보수를 실시하였다.」 <span class="era-quote-cite">(《대한의원본관 실측조사보고서》 2002, 문화재청, 67쪽)</span>';

const ERA6_DEMOLITION_QUOTE_LINE = '「서울의 인구 증가에 따라 병실이 부족하여 구내에 증축이 계속되고 치과대학병원의 신축 등이 있었으나, 역시 태부족 현상을 극복할 수 없는 한계점에 이르러 1978년에 대한의원 본관 건물만 남기고, 여타의 건물들을 철거하고, 그 뒤편에 초현대식의 연건평 25,287평, 13층의 고층건물을 완성하니」 (《대한의원본관 실측조사보고서》 2002, 58쪽) · ① 1978.9: 「6일 병원당국에 따르면 이날부터 현재 사용중인병동을 철거하게돼」 (《경향신문》 1978.9.6) · ② 1979.2～3: 「지난2월5일 신축병동으로 이사하면서 구병동의 시계탑건물만 남기고 모두 철거하기로 결정」 (《동아일보》 1979.4.13), 「임상강의실(당시 주로 3학년 임상강의)을 중심으로 한 서쪽 날개채 부분이 해체되기에 이른 것이다.」 (《함춘인사이드》 2018.1) · ③ 서쪽 날개채 철거 1979.8.24 현상변경·공사 1980.5.8～5.28: 「1979년 8월 24일 구대한의원 본관의 서측 부속건물(56평)의 철거공사(현상변경-문일 1775-5049, 내역 : 공사비 284,821원, 시공자 공영토건 변강우, 기간 1980. 5. 8-5. 28)」 (《대한의원본관 실측조사보고서》 2002, 67쪽)';

function getRoadWorldY(x, z) {
  const { x_min, x_max, z_min, z_max } = demData.bounds_m;
  const { nx, nz } = demData;
  const heights = heightsForCurrentState();
  const fx = Math.max(0, Math.min(nx - 1.0001, ((x - x_min) / (x_max - x_min)) * (nx - 1)));
  const fz = Math.max(0, Math.min(nz - 1.0001, ((z - z_min) / (z_max - z_min)) * (nz - 1)));
  const ix = Math.floor(fx), iz = Math.floor(fz);
  const tx = fx - ix, tz = fz - iz;
  const h00 = heights[iz * nx + ix];
  const h10 = heights[iz * nx + ix + 1];
  const h01 = heights[(iz + 1) * nx + ix];
  const h11 = heights[(iz + 1) * nx + ix + 1];
  const hBil = (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz;
  // PlaneGeometry triangle upper bound across both possible diagonal splits (prevents terrain ridges poking through wide roads on steep slopes)
  const hTriA = (tx + tz <= 1.0)
    ? h00 + tx * (h10 - h00) + tz * (h01 - h00)
    : h11 + (1 - tx) * (h01 - h11) + (1 - tz) * (h10 - h11);
  const hTriB = (tx >= tz)
    ? h00 + tx * (h10 - h00) + tz * (h11 - h10)
    : h00 + tz * (h01 - h00) + tx * (h11 - h01);
  const h = Math.max(hBil, hTriA, hTriB);
  return 25.0 + (h - 25.0) * state.exag;
}

// 넓은 길은 비탈에서 땅 삼각형의 모서리가 길 위로 솟으므로 둘레 0.8m 안의 가장 높은 땅을 따른다.
function getWideRoadWorldY(x, z) {
  return Math.max(
    getRoadWorldY(x, z),
    getRoadWorldY(x - 0.8, z), getRoadWorldY(x + 0.8, z),
    getRoadWorldY(x, z - 0.8), getRoadWorldY(x, z + 0.8)
  );
}

// widths 를 주면 점마다 폭이 다르다(지도에 그려진 길의 폭을 따른다). 없으면 width 로 같은 폭을 쓴다.
function pushRoadRibbonGeometry(pts, width, yOffset, outPos, isWide = width >= 4, widths = null) {
  const roadY = isWide ? getWideRoadWorldY : getRoadWorldY;
  if (!Array.isArray(pts) || pts.length < 2) return;
  const wAt = (i) => (widths ? widths[i] : width);
  const dense = [[pts[0][0], pts[0][1], wAt(0)]];
  for (let i = 0; i < pts.length - 1; i++) {
    const [x1, z1] = pts[i];
    const [x2, z2] = pts[i + 1];
    const dist = Math.hypot(x2 - x1, z2 - z1);
    if (dist < 0.15) continue;
    const steps = Math.max(1, Math.ceil(dist / 1.5));
    for (let s = 1; s <= steps; s++) {
      const t = s / steps;
      dense.push([x1 + (x2 - x1) * t, z1 + (z2 - z1) * t, wAt(i) + (wAt(i + 1) - wAt(i)) * t]);
    }
  }
  if (dense.length < 2) return;

  // Subdivide across road width as well (every ~1.4m, min 2 cross-strips) and apply clamped miter scaling so bends never pinch
  const crossSteps = Math.max(2, Math.ceil((widths ? Math.max(...widths) : width) / 1.4));
  const rings = [];
  for (let i = 0; i < dense.length; i++) {
    const [cx, cz, cw] = dense[i];
    let t1x = 0, t1z = 0, has1 = false;
    let t2x = 0, t2z = 0, has2 = false;
    if (i > 0) {
      const dx = cx - dense[i - 1][0];
      const dz = cz - dense[i - 1][1];
      const l = Math.hypot(dx, dz);
      if (l > 1e-6) { t1x = dx / l; t1z = dz / l; has1 = true; }
    }
    if (i < dense.length - 1) {
      const dx = dense[i + 1][0] - cx;
      const dz = dense[i + 1][1] - cz;
      const l = Math.hypot(dx, dz);
      if (l > 1e-6) { t2x = dx / l; t2z = dz / l; has2 = true; }
    }
    let nx = 0, nz = 1, miter = 1.0;
    if (has1 && has2) {
      const n1x = -t1z, n1z = t1x;
      const n2x = -t2z, n2z = t2x;
      const mx = n1x + n2x;
      const mz = n1z + n2z;
      const ml = Math.hypot(mx, mz);
      if (ml > 1e-5) {
        nx = mx / ml;
        nz = mz / ml;
        const cosHalf = Math.max(0.5, nx * n1x + nz * n1z);
        miter = Math.min(1.42, 1.0 / cosHalf);
      } else {
        nx = n1x; nz = n1z;
      }
    } else if (has1) {
      nx = -t1z; nz = t1x;
    } else if (has2) {
      nx = -t2z; nz = t2x;
    }
    const row = [];
    for (let c = 0; c <= crossSteps; c++) {
      const off = (0.5 - c / crossSteps) * cw * miter;
      const px = cx + nx * off;
      const pz = cz + nz * off;
      row.push([px, roadY(px, pz) + yOffset, pz]);
    }
    rings.push(row);
  }
  for (let i = 0; i < rings.length - 1; i++) {
    const rA = rings[i];
    const rB = rings[i + 1];
    for (let c = 0; c < crossSteps; c++) {
      const a0 = rA[c], a1 = rA[c + 1], b0 = rB[c], b1 = rB[c + 1];
      outPos.push(
        a0[0], a0[1], a0[2],
        a1[0], a1[1], a1[2],
        b0[0], b0[1], b0[2],
        b0[0], b0[1], b0[2],
        a1[0], a1[1], a1[2],
        b1[0], b1[1], b1[2]
      );
    }
  }
  // Smooth semicircular end caps for roads (width >= 1.5m) so T-junctions and dead ends fuse without flat rectangular notches
  if (width >= 1.5 && dense.length >= 2) {
    const addCap = (center, dirX, dirZ) => {
      const halfW = center[2] * 0.5;
      const baseAng = Math.atan2(dirZ, dirX);
      const cy = roadY(center[0], center[1]) + yOffset;
      const segs = 6;
      for (let s = 0; s < segs; s++) {
        const a0 = baseAng - Math.PI * 0.5 + (Math.PI * s) / segs;
        const a1 = baseAng - Math.PI * 0.5 + (Math.PI * (s + 1)) / segs;
        const p0x = center[0] + Math.cos(a0) * halfW;
        const p0z = center[1] + Math.sin(a0) * halfW;
        const p1x = center[0] + Math.cos(a1) * halfW;
        const p1z = center[1] + Math.sin(a1) * halfW;
        outPos.push(
          center[0], cy, center[1],
          p0x, roadY(p0x, p0z) + yOffset, p0z,
          p1x, roadY(p1x, p1z) + yOffset, p1z
        );
      }
    };
    const dx0 = dense[0][0] - dense[1][0], dz0 = dense[0][1] - dense[1][1];
    const l0 = Math.hypot(dx0, dz0) || 1;
    addCap(dense[0], dx0 / l0, dz0 / l0);
    const n = dense.length;
    const dx1 = dense[n - 1][0] - dense[n - 2][0], dz1 = dense[n - 1][1] - dense[n - 2][1];
    const l1 = Math.hypot(dx1, dz1) || 1;
    addCap(dense[n - 1], dx1 / l1, dz1 / l1);
  }
}

function makeMergedRoadMesh(posArr, colorHex, roughness, renderOrder, polyOffsetFactor) {
  if (!posArr.length) return null;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(posArr, 3));
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({
    color: colorHex,
    roughness,
    metalness: 0.04,
    side: THREE.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: polyOffsetFactor,
    polygonOffsetUnits: polyOffsetFactor,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.receiveShadow = true;
  mesh.renderOrder = renderOrder;
  return mesh;
}

// 지명·도로 이름표 화면 표기 기준 (이 상수와 formatRoadLabelText 한 곳만 고치면 한자만·한글만으로 전환 가능)
// 'ko_print': 한글 읽음(인쇄 한자) | 'ko_only': 한글만 | 'print_only': 원판 인쇄 표기만
const ROAD_LABEL_DISPLAY_MODE = 'ko_print';
const _ROAD_HANJA_RE = /[\u4E00-\u9FFF\u3400-\u4DBF\uF900-\uFAFF]/;
const _ROAD_LATIN_RE = /[A-Za-z\u00C0-\u024F\u1E00-\u1EFF]/;

function formatRoadLabelText(rl, mode = ROAD_LABEL_DISPLAY_MODE) {
  const ko = String(rl?.name_ko || rl?.name || '').trim();
  const printed = String(rl?.name_print || '').trim();
  if (mode === 'ko_only') return ko;
  if (mode === 'print_only') return printed || ko;
  if (printed && printed !== ko && _ROAD_HANJA_RE.test(printed) && !_ROAD_LATIN_RE.test(printed)) {
    // 한글 이름에 이미 괄호가 있으면(「태묘(종묘)」) 괄호를 겹치지 않고 한자를 그 안에 넣는다
    const m = ko.match(/^(.+?)\(([^()]+)\)$/);
    return m ? `${m[1]}(${printed}, ${m[2]})` : `${ko}(${printed})`;
  }
  return ko;
}

function formatRoadLabelTooltip(rl) {
  const parts = [];
  const note = String(rl?.note || '').trim();
  const printed = String(rl?.name_print || '').trim();
  const source = String(rl?.source || '').trim();
  if (note) parts.push(note);
  if (printed && printed !== rl?.name_ko && !_ROAD_HANJA_RE.test(printed)) {
    if (!source.includes(printed) && !note.includes(printed)) {
      parts.push(`지도 인쇄: ${printed}`);
    }
  }
  if (source) parts.push(source);
  return parts.join(' · ');
}

// 도로 표시: 지도 위에 길을 반투명한 색으로 칠해 어디가 길인지 알아보게 한다. 지도의 선과 글자가 비쳐 보인다.
// 폭에 따라 색을 나눈다(지도에 그려진 두 줄 사이의 폭, m). 지도 바탕·등고선·하천·시가지 색에 없는 남색에서 보라색 사이를 쓴다.
const ROAD_CLASSES = [
  { key: 'wide', minWidth: 12, color: 0x2f3fa8, alpha: 0.50 },
  { key: 'mid', minWidth: 5, color: 0x5a4bd0, alpha: 0.56 },
  { key: 'narrow', minWidth: 0, color: 0x9446c2, alpha: 0.60 },
];
const roadClassOf = (width) => ROAD_CLASSES.find((c) => width >= c.minWidth);
const ROAD_SWATCH_BG = `linear-gradient(90deg, ${ROAD_CLASSES.map((c) => `#${c.color.toString(16).padStart(6, '0')}`).join(', ')})`;
const roadClassMaterials = {};

function roadClassMaterial(cls, order) {
  if (!roadClassMaterials[cls.key]) {
    // 길끼리 겹치는 곳이 두 번 칠해져 짙어지지 않게, 한 화소는 한 번만 칠한다(스텐실)
    roadClassMaterials[cls.key] = new THREE.MeshBasicMaterial({
      color: cls.color, transparent: true, opacity: cls.alpha, depthWrite: false, side: THREE.DoubleSide, toneMapped: false,
      polygonOffset: true, polygonOffsetFactor: -2 - order, polygonOffsetUnits: -2 - order,
      stencilWrite: true, stencilRef: 1, stencilFunc: THREE.NotEqualStencilFunc, stencilZPass: THREE.ReplaceStencilOp,
    });
  }
  return roadClassMaterials[cls.key];
}

function syncRoadOpacity() {
  // 막대 50%가 기본 진하기다. 0%면 보이지 않고 100%면 거의 불투명하다.
  const t = state.roadAlpha;
  for (const cls of ROAD_CLASSES) {
    const m = roadClassMaterials[cls.key];
    if (m) m.opacity = t <= 0.5 ? cls.alpha * t * 2 : cls.alpha + (0.95 - cls.alpha) * (t - 0.5) * 2;
  }
}

// 꺾인 점을 둥글게 다듬는다. 지도에서 따라 그린 길(ws 있음)은 이미 다듬어져 있어 그대로 쓴다.
function roundRoadCorners(pts, reach) {
  if (pts.length < 3) return pts;
  const out = [pts[0]];
  for (let i = 1; i < pts.length - 1; i++) {
    const [ax, az] = pts[i - 1], [bx, bz] = pts[i], [cx, cz] = pts[i + 1];
    const la = Math.hypot(ax - bx, az - bz), lc = Math.hypot(cx - bx, cz - bz);
    const d = Math.min(reach, la * 0.45, lc * 0.45);
    if (d < 0.2) { out.push(pts[i]); continue; }
    const p = [bx + ((ax - bx) / la) * d, bz + ((az - bz) / la) * d];
    const q = [bx + ((cx - bx) / lc) * d, bz + ((cz - bz) / lc) * d];
    for (let k = 0; k <= 4; k++) {
      const t = k / 4, u = 1 - t;
      out.push([u * u * p[0] + 2 * u * t * bx + t * t * q[0], u * u * p[1] + 2 * u * t * bz + t * t * q[1]]);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}

function buildRoadLayerGroup(roadList, labelList, extraOpts = {}) {
  const rGroup = new THREE.Group();
  const lGroup = new THREE.Group();

  const classPos = Object.fromEntries(ROAD_CLASSES.map((c) => [c.key, []]));
  const streamBankPos = [];
  const streamWaterPos = [];
  const tramSleeperPos = [];
  const tramRailPos = [];

  const yLift = Number(extraOpts.yLift) || 0.0;
  for (const r of (roadList || [])) {
    if (!r.pts || r.pts.length < 2) continue;
    const w = Number(r.width) || 6.0;
    const traced = Array.isArray(r.ws) && r.ws.length === r.pts.length;
    const pts = traced ? r.pts : roundRoadCorners(r.pts, Math.max(3, w * 0.8));
    for (const c of splitRoadOutsideStone(pts, traced ? r.ws : null, extraOpts.paved, w)) pushRoadRibbonGeometry(c.pts, w, (w >= 5 ? 0.42 : 0.40) + yLift, classPos[roadClassOf(w).key], w >= 4, c.ws);
  }

  for (const st of (extraOpts.streams || [])) {
    if (!st.pts || st.pts.length < 2) continue;
    const sw = Number(st.width) || 6.5;
    pushRoadRibbonGeometry(st.pts, sw + 2.4, 0.43, streamBankPos);
    pushRoadRibbonGeometry(st.pts, sw, 0.46, streamWaterPos);
  }

  for (const tr of (extraOpts.trams || [])) {
    if (!tr.pts || tr.pts.length < 2) continue;
    pushRoadRibbonGeometry(tr.pts, 3.0, 0.47, tramSleeperPos, true);
    pushRoadRibbonGeometry(tr.pts, 1.45, 0.51, tramRailPos, true);
  }

  const roadMeshes = ROAD_CLASSES.map((cls, i) => {
    if (!classPos[cls.key].length) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(classPos[cls.key], 3));
    const mesh = new THREE.Mesh(geo, roadClassMaterial(cls, i));
    mesh.renderOrder = 2 + i;
    return mesh;
  });
  const mStreamBank = makeMergedRoadMesh(streamBankPos, 0x968f82, 0.92, 5, -5);
  const mStreamWater = makeMergedRoadMesh(streamWaterPos, 0x4c7e99, 0.38, 6, -6);
  const mTramSleeper = makeMergedRoadMesh(tramSleeperPos, 0x73695c, 0.90, 5, -5);
  const mTramRail = makeMergedRoadMesh(tramRailPos, 0x323538, 0.65, 6, -6);
  const roadSubGroup = new THREE.Group();
  roadSubGroup.name = 'roadSubGroup';
  const streamSubGroup = new THREE.Group();
  streamSubGroup.name = 'streamSubGroup';
  for (const m of [...roadMeshes, mTramSleeper, mTramRail]) {
    if (m) roadSubGroup.add(m);
  }
  for (const m of [mStreamBank, mStreamWater]) {
    if (m) streamSubGroup.add(m);
  }
  rGroup.add(roadSubGroup);
  rGroup.add(streamSubGroup);
  rGroup.userData = { roadSubGroup, streamSubGroup };

  for (const rl of (labelList || [])) {
    const [rx, rz] = rl.pos;
    const div = document.createElement('div');
    div.className = 'label-3d road-label';
    div.dataset.roadLabelId = rl.id || '';
    div.dataset.labelKind = rl.kind || 'major';
    const tip = formatRoadLabelTooltip(rl);
    if (tip) div.title = tip;
    div.textContent = formatRoadLabelText(rl);
    div.addEventListener('click', (e) => {
      e.stopPropagation();
    });
    div.addEventListener('dblclick', (e) => {
      e.stopPropagation();
    });
    const obj = new CSS2DObject(div);
    obj.position.set(rx, getWorldY(rx, rz) + 2.4, rz);
    obj.userData = { roadLabelId: rl.id, el: div };
    lGroup.add(obj);
  }
  return { rGroup, lGroup };
}

// 창경궁의 돌바닥: 홍화문에서 명정전 월대 앞까지 놓인 어도와 명정문 안쪽 마당의 박석.
//   0기      동궐도 — 마당 전체에 모양이 제각각인 박석, 가운데에 어도
//   1기~5기  1908년 평면도(RD04548)와 국립중앙박물관 유리건판 16518 — 어도만 남고 마당은 흙이다
//   6·7기    1986년에 복원한 네모난 박석과 어도(1989·1996·2020년 정사영상)
// 폭, 칸 나눔, 돌 줄의 간격은 카카오 위성지도(1화소 0.125m)에서 읽었다. 놓인 곳은 명정전 계단·명정문·홍화문의 가운데에 맞췄다
const PALACE_EODO_IN = { a: [-336.0, -38.67], b: [-287.6, -41.72] };
const PALACE_EODO_OUT = { a: [-277.2, -42.5], b: [-231.5, -46.95] };
const PALACE_BRIDGE_X = [-253.5, -243.2];                 // 옥천교 상판이 놓인 동서 범위
const PALACE_COURT = [[-349.2, -74.0], [-288.9, -78.0], [-287.2, -49.5], [-286.0, -34.0], [-284.5, -6.0], [-342.6, -2.2], [-344.9, -20.0], [-347.8, -58.0]];   // 0기 행각(동궐도형)의 안쪽 벽선
const PALACE_COURT_NOW = [[-349.3, -72.15], [-291.1, -76.35], [-289.3, -50.3], [-287.2, -49.5], [-286.0, -34.0], [-285.6, -30.0], [-286.0, -6.9], [-342.7, -3.05], [-344.1, -20.0], [-348.5, -58.0]];   // 6·7기 행각(지금 건물)의 기단선
const PALACE_PAVED_ROADS = ['era0', 'era6', 'ortho1989', 'ortho1996', 'ortho2020', 'modern'];   // 마당에 박석이 깔린 시기의 길 층
let palaceStoneGroup = null;
const palaceStoneTex = {};

function palaceEodoRect({ a, b }, t0, t1) {
  const l = Math.hypot(b[0] - a[0], b[1] - a[1]), n = [-(b[1] - a[1]) / l, (b[0] - a[0]) / l];
  return [[a, t0], [b, t0], [b, t1], [a, t1]].map(([p, t]) => [p[0] + n[0] * t, p[1] + n[1] * t]);
}

const ptInPoly = (p, x, z) => {
  let c = false;
  for (let i = 0, j = p.length - 1; i < p.length; j = i++) if ((p[i][1] > z) !== (p[j][1] > z) && x < ((p[j][0] - p[i][0]) * (z - p[i][1])) / (p[j][1] - p[i][1]) + p[i][0]) c = !c;
  return c;
};
const inPalaceCourt = (x, z) => ptInPoly(PALACE_COURT, x, z);

// 높이(lift)는 등고선 그림(땅 위 0.24m)보다 위다.
// 땅을 따라 까는 돌면. poly 는 볼록하거나 거의 볼록한 도형, dir 은 어도의 방향. 가장자리에는 땅으로 내려가는 옆면을 붙인다
function makeStoneSurface(poly, dir, lift, mat, tile, step = 1.2) {
  const d = dir, n = [-d[1], d[0]], S = (p) => p[0] * d[0] + p[1] * d[1], T = (p) => p[0] * n[0] + p[1] * n[1];
  const q = poly.map((p) => [S(p), T(p)]), s0 = Math.min(...q.map((p) => p[0])), s1 = Math.max(...q.map((p) => p[0]));
  const ns = Math.max(1, Math.ceil((s1 - s0) / step)), nt = Math.max(1, Math.ceil((Math.max(...q.map((p) => p[1])) - Math.min(...q.map((p) => p[1]))) / step));
  const pos = [], uv = [], idx = [];
  const put = (s, t, drop = 0) => {
    const x = s * d[0] + t * n[0], z = s * d[1] + t * n[1];
    pos.push(x, getWorldY(x, z) + lift - drop, z); uv.push(t / tile[0], s / tile[1]); return pos.length / 3 - 1;
  };
  const rows = [];
  for (let i = 0; i <= ns; i++) {
    const s = Math.min(s1 - 1e-4, Math.max(s0 + 1e-4, s0 + ((s1 - s0) * i) / ns)), hit = [];
    q.forEach((p, k) => { const r = q[(k + 1) % q.length]; if ((p[0] > s) !== (r[0] > s)) hit.push(p[1] + ((r[1] - p[1]) * (s - p[0])) / (r[0] - p[0])); });
    const t0 = Math.min(...hit), t1 = Math.max(...hit), row = [];
    for (let j = 0; j <= nt; j++) row.push(put(s, t0 + ((t1 - t0) * j) / nt));
    rows.push({ row, e0: put(s, t0), e1: put(s, t1), lo: put(s, t0, 0.6), hi: put(s, t1, 0.6) });
  }
  const quad = (a, b, c, e) => idx.push(a, b, c, a, c, e);
  for (let i = 0; i < ns; i++) {
    const A = rows[i], B = rows[i + 1];
    for (let j = 0; j < nt; j++) quad(A.row[j], A.row[j + 1], B.row[j + 1], B.row[j]);
    quad(A.lo, A.e0, B.e0, B.lo); quad(A.e1, A.hi, B.hi, B.e1);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx); geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, mat); mesh.receiveShadow = true; return mesh;
}

function rebuildPalaceStone() {
  if (palaceStoneGroup) { scene.remove(palaceStoneGroup); palaceStoneGroup.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); }); }
  palaceStoneGroup = new THREE.Group(); palaceStoneGroup.name = 'PalaceStone';
  const tex = (f) => palaceStoneTex[f] || (palaceStoneTex[f] = Object.assign(texLoader.load('./assets/textures/' + f), { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, colorSpace: THREE.SRGBColorSpace, anisotropy: 8 }));
  const M = (color, f) => new THREE.MeshStandardMaterial({ color, map: f ? tex(f) : null, roughness: 0.94, metalness: 0, side: THREE.DoubleSide });
  const ROW = 'granite_paving_b5a3eefe.jpg', WILD = 'stone_irregular_paving_6a689913.jpg';
  const grp = (eras) => { const g = new THREE.Group(); g.userData.eras = eras; palaceStoneGroup.add(g); return g; };
  const dirOf = ({ a, b }) => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
  const din = dirOf(PALACE_EODO_IN), dout = dirOf(PALACE_EODO_OUT);
  grp([0]).add(makeStoneSurface(PALACE_COURT, din, 0.27, M(0xffffff, WILD), [9.5, 9.5]));
  grp([6, 7]).add(makeStoneSurface(PALACE_COURT_NOW, din, 0.27, M(0xfffaf0, ROW), [8, 14.9]));
  // 어도는 세 칸이다. c: 가운데 칸 폭의 절반, k: 가운데 칸 옆 긴 돌의 폭, w: 전체 폭의 절반, e: 바깥 긴 돌의 폭
  const lanes = (g, line, dir, { c, k, w, e }, { mid, side, curb }, tile, only) => {
    const add = (t0, t1, lift, mat, tl) => g.add(makeStoneSurface(palaceEodoRect(line, t0, t1), dir, lift, mat, tl));
    add(-c, c, 0.33, mid, tile); for (const m of [-1, 1]) {
      const r = (a, b) => (m < 0 ? [-b, -a] : [a, b]);
      add(...r(c, c + k), 0.35, curb, [60, 21]);
      if (!only) { add(...r(c + k, w - e), 0.30, side, tile); add(...r(w - e, w), 0.32, curb, [60, 21]); }
    }
  };
  const gray = () => ({ mid: M(0xd3d8dc, ROW), side: M(0xc6ccd1, ROW), curb: M(0xe6dccb, ROW) }), wild = () => ({ mid: M(0xf2efe8, WILD), side: M(0xf2efe8, WILD), curb: M(0xe6dccb, ROW) });
  const IN = { c: 0.73, k: 0.34, w: 2.78, e: 0.3 }, OUT = { c: 1.03, k: 0.35, w: 3.25, e: 0.25 };
  lanes(grp([0, 1, 6, 7]), PALACE_EODO_IN, din, IN, gray(), [5, 10]);
  lanes(grp([2, 3, 4, 5]), PALACE_EODO_IN, din, IN, wild(), [3.6, 3.6], true);      // 유리건판에는 가운데 칸과 그 옆의 긴 돌만 드러나 있다
  const at = (x) => { const { a, b } = PALACE_EODO_OUT, t = (x - a[0]) / (b[0] - a[0]); return [x, a[1] + (b[1] - a[1]) * t]; };
  const all = grp([0, 1, 2, 3, 4, 5, 6, 7]), [x0, x1] = PALACE_BRIDGE_X;
  lanes(all, { a: PALACE_EODO_OUT.a, b: at(x0) }, dout, OUT, gray(), [5, 10]);
  lanes(all, { a: at(x0), b: at(x1) }, dout, { ...OUT, w: 3.0 }, { mid: M(0xe9dcc4, ROW), side: M(0xe9dcc4, ROW), curb: M(0xf3e6cf, ROW) }, [9, 14.4]);
  lanes(all, { a: at(x1), b: PALACE_EODO_OUT.b }, dout, OUT, gray(), [5, 10]);
  scene.add(palaceStoneGroup); syncPalaceStone();
}

function syncPalaceStone() {
  if (palaceStoneGroup) for (const g of palaceStoneGroup.children) g.visible = g.userData.eras.includes(Number(state.era));
  // 마당에 박석이 깔린 시기에는 그 마당에 나무가 없다(동궐도, 정사영상)
  for (const t of treesGroup?.children || []) if (inPalaceCourt(t.position.x, t.position.z)) t.userData.offCourt = [0, 6, 7].includes(Number(state.era));
}

// 돌이 깔린 곳에는 지도를 읽는 길 색을 칠하지 않는다. 길을 돌면 밖의 토막으로 나눈다
function splitRoadOutsideStone(pts, ws, paved, width) {
  const polys = [palaceEodoRect(PALACE_EODO_IN, -2.78, 2.78), palaceEodoRect(PALACE_EODO_OUT, -3.25, 3.25), palaceEodoRect({ a: PALACE_EODO_IN.b, b: PALACE_EODO_OUT.a }, -3.25, 3.25), ...(paved ? [PALACE_COURT] : [])];
  if (!pts.some(([x, z]) => x > -420 && x < -160 && z > -150 && z < 70) && pts.length > 2) return [{ pts, ws }];
  const near = [[0, 0], ...[0, 1, 2, 3, 4, 5, 6, 7].map((i) => [(Math.cos((i * Math.PI) / 4) * width) / 2, (Math.sin((i * Math.PI) / 4) * width) / 2])];      // 길의 폭이 돌에 걸리는 곳까지 뺀다
  const inside = (x, z) => polys.some((p) => near.some(([u, v]) => ptInPoly(p, x + u, z + v)));
  // 옛 지도의 어도는 맞춤 오차 때문에 몇 m 옆에 그려져 있다. 어도와 나란히 12m 안에 놓인 길은 같은 길이므로 뺀다
  const A = PALACE_EODO_IN.a, E = PALACE_EODO_OUT.b, al = Math.hypot(E[0] - A[0], E[1] - A[1]), ux = (E[0] - A[0]) / al, uz = (E[1] - A[1]) / al;
  const along = (x, z, i) => {
    const [ax, az] = pts[Math.max(0, i - 1)], [bx, bz] = pts[Math.max(1, i)], l = Math.hypot(bx - ax, bz - az) || 1, t = (x - A[0]) * ux + (z - A[1]) * uz;
    return Math.abs(((bx - ax) * ux + (bz - az) * uz) / l) > 0.94 && t > -15 && t < al + 11 && Math.abs((z - A[1]) * ux - (x - A[0]) * uz) < 12;
  };
  const out = []; let cur = null, cut = false, seg = 0;
  const push = (x, z, w) => { if (inside(x, z) || along(x, z, seg)) { cur = null; cut = true; } else { if (!cur) out.push(cur = { pts: [], ws: ws ? [] : null }); cur.pts.push([x, z]); if (ws) cur.ws.push(w); } };
  for (let i = 0; i < pts.length; i++) {
    seg = i; if (i) { const [ax, az] = pts[i - 1], [bx, bz] = pts[i], m = Math.ceil(Math.hypot(bx - ax, bz - az) / 0.5); for (let k = 1; k < m; k++) push(ax + ((bx - ax) * k) / m, az + ((bz - az) * k) / m, ws ? ws[i - 1] + ((ws[i] - ws[i - 1]) * k) / m : 0); }
    push(pts[i][0], pts[i][1], ws ? ws[i] : 0);
  }
  return cut ? out.filter((o) => o.pts.length > 1) : [{ pts, ws }];
}

function rebuildRoads() {
  for (const g of Object.values(mapRoadGroups)) {
    if (g) {
      scene.remove(g);
      disposeObject3D(g);
    }
  }
  for (const lg of Object.values(mapRoadLabelGroups)) {
    if (lg) {
      disposeCss2DGroup(lg);
      scene.remove(lg);
    }
  }
  for (const k of Object.keys(mapRoadGroups)) delete mapRoadGroups[k];
  for (const k of Object.keys(mapRoadLabelGroups)) delete mapRoadLabelGroups[k];

  const registerLayer = (key, roadsArr, labelsArr, opts = {}) => {
    roadLayerSpecs[key] = { roads: roadsArr || [], labels: labelsArr || [], opts };
  };

  registerLayer('modern', vectorsData?.roads, vectorsData?.roadLabels, {});

  registerLayer('map1968', vectorsData?.roads1968, vectorsData?.roadLabels1968, {
    streams: vectorsData?.streams1968 || [],
    trams: vectorsData?.tram1968 || [],
  });

  if (vectorsData?.roads1951?.length) {
    registerLayer('map1951', vectorsData.roads1951, vectorsData.roadLabels1951, {
      streams: vectorsData.streams1951 || [],
      trams: vectorsData.trams1951 || [],
    });
  }
  if (vectorsData?.roads1970?.length) {
    registerLayer('map1970', vectorsData.roads1970, vectorsData.roadLabels1970, {
      streams: vectorsData.streams1970 || [],
      trams: vectorsData.trams1970 || [],
    });
  }
  if (vectorsData?.roadsEra6?.length) {
    registerLayer('era6', vectorsData.roadsEra6, vectorsData.roadLabelsEra6, {
      streams: vectorsData.streamsEra6 || [],
      trams: vectorsData.tramsEra6 || [],
    });
  }
  if (vectorsData?.roadsOrtho1989?.length) {
    registerLayer('ortho1989', vectorsData.roadsOrtho1989, vectorsData.roadLabelsOrtho1989, {
      streams: vectorsData.streamsOrtho1989 || [],
      trams: vectorsData.tramsOrtho1989 || [],
    });
  }
  if (vectorsData?.roadsOrtho1996?.length) {
    registerLayer('ortho1996', vectorsData.roadsOrtho1996, vectorsData.roadLabelsOrtho1996, {
      streams: vectorsData.streamsOrtho1996 || [],
      trams: vectorsData.tramsOrtho1996 || [],
    });
  }
  if (vectorsData?.roads1908cg?.length) {
    registerLayer('map1908cg', vectorsData.roads1908cg, vectorsData.roadLabels1908cg, {
      streams: vectorsData.streams1908cg || [],
      trams: vectorsData.trams1908cg || [],
    });
  }
  if (vectorsData?.roadsOrtho2020?.length) {
    registerLayer('ortho2020', vectorsData.roadsOrtho2020, vectorsData.roadLabelsOrtho2020, {
      streams: vectorsData.streamsOrtho2020 || [],
      trams: vectorsData.tramsOrtho2020 || [],
    });
  }
  if (vectorsData?.roads1946?.length) {
    registerLayer('map1946', vectorsData.roads1946, vectorsData.roadLabels1946, {
      streams: vectorsData.streams1946 || [],
      trams: vectorsData.trams1946 || [],
    });
  }
  if (vectorsData?.roads1922?.length) {
    registerLayer('map1922', vectorsData.roads1922, vectorsData.roadLabels1922, {
      streams: vectorsData.streams1922 || [],
      trams: vectorsData.trams1922 || [],
    });
  }
  if (vectorsData?.roads1936?.length) {
    registerLayer('map1936', vectorsData.roads1936, vectorsData.roadLabels1936, {
      streams: vectorsData.streams1936 || [],
      trams: vectorsData.trams1936 || [],
    });
  }
  if (vectorsData?.roads1913?.length) {
    registerLayer('map1913', vectorsData.roads1913, vectorsData.roadLabels1913, {
      streams: vectorsData.streams1913 || [],
      trams: vectorsData.trams1913 || [],
    });
  }

  for (const n of [0, 1, 2, 3]) {
    registerLayer(
      `era${n}`,
      vectorsData?.[`roadsEra${n}`],
      vectorsData?.[`roadLabelsEra${n}`],
      {
        yLift: n === 0 ? 0.22 : 0.0,
        streams: vectorsData?.[`streamsEra${n}`] || [],
        trams: vectorsData?.[`tramsEra${n}`] || [],
      }
    );
  }

  syncRoadsVisibility();
}

function ensureRoadLayer(key) {
  const spec = roadLayerSpecs[key];
  if (!spec || mapRoadGroups[key]) return;
  const built = buildRoadLayerGroup(spec.roads, spec.labels, { ...spec.opts, paved: PALACE_PAVED_ROADS.includes(key) });
  mapRoadGroups[key] = built.rGroup;
  mapRoadLabelGroups[key] = built.lGroup;
  scene.add(built.rGroup);
  scene.add(built.lGroup);
  syncRoadOpacity();
}

function syncRoadsVisibility() {
  const curTerrainYr = getTerrainYear(state.era);
  const showModernGrounds = shouldShowModernUpperMainPlaza(state.era, curTerrainYr);
  const inEra7Deck = Number(state.era) === 7 || (Number.isFinite(curTerrainYr) && curTerrainYr >= 2004);
  if (modernHospitalGroundsGroup) modernHospitalGroundsGroup.visible = showModernGrounds;
  if (era7MainPlazaGroup) era7MainPlazaGroup.visible = showModernGrounds && inEra7Deck;
  if (era6LobbyPodiumGroup) era6LobbyPodiumGroup.visible = showModernGrounds && !inEra7Deck;

  const activeKey = activeRoadLayerKey();
  ensureRoadLayer(activeKey);
  const hasPreset = Boolean(state.activePresetId);
  const canShowPins = state.showLabels && !state.photoOverlayActive && !hasPreset && !state.pnpActive;

  const madOverlayActive = isMadeungsanOverlayActive() && !(state.photoOverlayActive && state.photoViewMode === 'first_person');
  for (const [key, rGroup] of Object.entries(mapRoadGroups)) {
    const isActiveLayer = key === activeKey;
    // 길의 색은 지도를 읽는 표시여서, 찍은 자리에서 사진과 겹쳐 볼 때는 땅에 칠하지 않는다
    const isVis = state.showRoads && isActiveLayer && !(state.photoOverlayActive && state.photoViewMode === 'first_person');
    if (rGroup) {
      rGroup.visible = isVis;
      const stSub = rGroup.userData?.streamSubGroup;
      if (stSub) {
        // 0기 마등산실형도 주기 오버레이가 켜져 있을 때는 오버레이의 고대비 천수 리본만 표시(중복·토글 불일치 방지)
        stSub.visible = !(key === 'era0' && madOverlayActive);
      }
    }
    const lg = mapRoadLabelGroups[key];
    if (lg) {
      // 도로·지명 이름표는 「건물·도로 이름표」(chk-labels)와 현재 지도 층만 따르며 「도로 색」(chk-roads)과 독립
      const showPins = (key === activeKey) && canShowPins;
      lg.visible = showPins;
      for (const c of lg.children) {
        c.visible = showPins;
        if (c.element) c.element.style.display = showPins ? 'block' : 'none';
      }
    }
  }

  document.getElementById('road-legend')?.classList.toggle('hidden', !state.showRoads);
  const roadMetaEl = document.getElementById('map-road-meta');
  if (roadMetaEl) {
    const label = ROAD_SOURCE_LABEL_BY_MAP[state.mapLayer] || '';
    roadMetaEl.textContent = state.showRoads ? label : `${label} (숨김)`;
  }
}

function rebuildWallsAndTrees(mats) {
  const sharedMats = getSharedBuildingMaterialSet();
  if (wallsGroup) {
    scene.remove(wallsGroup);
    disposeObject3D(wallsGroup, sharedMats);
  }
  if (treesGroup) {
    scene.remove(treesGroup);
    disposeObject3D(treesGroup, sharedMats);
  }
  if (modernHospitalGroundsGroup) {
    scene.remove(modernHospitalGroundsGroup);
    disposeObject3D(modernHospitalGroundsGroup, sharedMats);
  }
  if (era7MainPlazaGroup) {
    scene.remove(era7MainPlazaGroup);
    disposeObject3D(era7MainPlazaGroup, sharedMats);
  }
  if (era6LobbyPodiumGroup) {
    scene.remove(era6LobbyPodiumGroup);
    disposeObject3D(era6LobbyPodiumGroup, sharedMats);
  }
  wallsGroup = new THREE.Group();
  treesGroup = new THREE.Group();
  modernHospitalGroundsGroup = new THREE.Group();
  era7MainPlazaGroup = new THREE.Group();
  era6LobbyPodiumGroup = new THREE.Group();

  // Terrain-draped helper for paved plazas, parking lots & landscaped islands (eliminates bare contour ground in modern hospital views!)
  function makeDrapedPolyMesh(poly2d, yOff, colorHex, roughness = 0.88, renderOrder = 2, polyFactor = -2) {
    const xs = poly2d.map((p) => p[0]);
    const zs = poly2d.map((p) => p[1]);
    const x0 = Math.min(...xs), x1 = Math.max(...xs);
    const z0 = Math.min(...zs), z1 = Math.max(...zs);
    const step = 3.0;
    const nx = Math.max(2, Math.ceil((x1 - x0) / step));
    const nz = Math.max(2, Math.ceil((z1 - z0) / step));
    const ptIn = (px, pz) => {
      let ins = false;
      for (let i = 0, n = poly2d.length; i < n; i++) {
        const [ax, az] = poly2d[i];
        const [bx, bz] = poly2d[(i + 1) % n];
        if (((az > pz) !== (bz > pz)) && (px < ((bx - ax) * (pz - az)) / (bz - az + 1e-9) + ax)) ins = !ins;
      }
      return ins;
    };
    const pos = [];
    for (let ix = 0; ix < nx; ix++) {
      const xa = x0 + ((x1 - x0) * ix) / nx;
      const xb = x0 + ((x1 - x0) * (ix + 1)) / nx;
      const xm = (xa + xb) * 0.5;
      for (let iz = 0; iz < nz; iz++) {
        const za = z0 + ((z1 - z0) * iz) / nz;
        const zb = z0 + ((z1 - z0) * (iz + 1)) / nz;
        const zm = (za + zb) * 0.5;
        if (!ptIn(xm, zm) && !ptIn(xa, za) && !ptIn(xb, zb)) continue;
        const ya0 = getWorldY(xa, za) + yOff;
        const yb0 = getWorldY(xb, za) + yOff;
        const ya1 = getWorldY(xa, zb) + yOff;
        const yb1 = getWorldY(xb, zb) + yOff;
        pos.push(xa, ya0, za, xb, yb0, za, xa, ya1, zb, xa, ya1, zb, xb, yb0, za, xb, yb1, zb);
      }
    }
    return makeMergedRoadMesh(pos, colorHex, roughness, renderOrder, polyFactor);
  }

  // Modern SNUH (Era 6 & 7) paved plazas, parking lots, pedestrian islands, bus-stop island, and Daehan Uiwon north/east woods (verified on 2020 orthophoto & snuh_children.jpg / 2012 / 2014 photos!)
  const snuhPavedPolys = [
    // South & SE Main Plaza, ER rotary, and parking apron (covers bare contour ground between Main Hospital, ER, Children's Hospital, and Daehan Uiwon!)
    [[-68, -94], [102, -94], [108, -32], [86, 48], [-58, 48]],
  ];
  for (const pp of snuhPavedPolys) {
    const pm = makeDrapedPolyMesh(pp, 0.30, 0x7b7f84, 0.90, 1, -1);
    if (pm) modernHospitalGroundsGroup.add(pm);
  }
  // Surface parking lot bays north of Daehan Uiwon & west of ER rotary (x: -48..62, z: -72..-30)
  const parkingLotMesh = makeDrapedPolyMesh([[-46, -70], [60, -70], [62, -32], [-46, -32]], 0.34, 0x5c6066, 0.88, 2, -2);
  if (parkingLotMesh) modernHospitalGroundsGroup.add(parkingLotMesh);
  // White parking stall divider stripes across surface parking bays (visible in snuh_children.jpg & 2012 photo)
  const stallPos = [];
  for (let rowZ of [-63.0, -52.0, -41.0]) {
    pushRoadRibbonGeometry([[10.0, rowZ], [56.0, rowZ]], 0.22, 0.38, stallPos);
    for (let sx = 12.0; sx <= 56.0; sx += 2.8) {
      pushRoadRibbonGeometry([[sx, rowZ - 2.3], [sx, rowZ + 2.3]], 0.16, 0.38, stallPos);
    }
  }
  // Crosswalk across the main roadway between ER east curb (x=74.5) and Children's Hospital west curb (x=89.5, verified on 2006/2020 orthophoto & snuh_children.jpg)
  for (let cx = 74.8; cx <= 89.2; cx += 1.2) {
    const czBase = -76.5 + ((cx - 74.8) / 14.4) * 1.0;
    pushRoadRibbonGeometry([[cx, czBase - 1.8], [cx + 0.15, czBase + 2.0]], 0.58, 0.46, stallPos);
  }
  const mStalls = makeMergedRoadMesh(stallPos, 0xdfe2e4, 0.80, 5, -5);
  if (mStalls) modernHospitalGroundsGroup.add(mStalls);

  // Landscaped Green Traffic / Bus-Stop Island south of the crosswalk in front of ER & Children's Hospital rotary (2006/2020 ortho & snuh_children.jpg)
  const busIslandCurb = makeDrapedPolyMesh([[67.2, -69.5], [79.6, -69.2], [81.2, -54.5], [68.2, -55.2]], 0.44, 0xb8b5ad, 0.86, 5, -5);
  const busIslandLawn = makeDrapedPolyMesh([[68.6, -68.2], [78.2, -67.9], [79.6, -55.8], [69.6, -56.4]], 0.50, 0x496b42, 0.90, 6, -6);
  if (busIslandCurb) modernHospitalGroundsGroup.add(busIslandCurb);
  if (busIslandLawn) modernHospitalGroundsGroup.add(busIslandLawn);
  // Blue vertical directional hospital signpost on the planted rotary island (prominent blue sign in snuh_children.jpg & 2014 ER photo!)
  const signGy = getWorldY(73.5, -62.5);
  const blueSignMat = new THREE.MeshStandardMaterial({ color: 0x1a5b9c, roughness: 0.45 });
  const signPostMat = new THREE.MeshStandardMaterial({ color: 0xcfd4d8, roughness: 0.4, metalness: 0.4 });
  const blueSign = new THREE.Mesh(new THREE.BoxGeometry(1.45, 4.4, 0.28), blueSignMat);
  blueSign.position.set(73.5, signGy + 2.8, -62.5);
  blueSign.rotation.y = 0.32;
  const signFrame = new THREE.Mesh(new THREE.BoxGeometry(1.62, 4.6, 0.20), signPostMat);
  signFrame.position.copy(blueSign.position);
  signFrame.rotation.y = 0.32;
  modernHospitalGroundsGroup.add(signFrame, blueSign);

  // Green wooded park lawn belt wrapping north, east, and southeast of Daehan Uiwon clocktower building (x: -18..82, z: -32..46)
  const daehanWoodLawn = makeDrapedPolyMesh([[-16, -31], [66, -31], [82, 10], [76, 46], [-16, 46]], 0.36, 0x46633f, 0.92, 3, -3);
  if (daehanWoodLawn) modernHospitalGroundsGroup.add(daehanWoodLawn);

  // Era 6 & 7 (activeYear >= 1978) level South Plaza & Parking Apron in front of SNUH Main Hospital (r19282599_1978 / r19282599):
  // Covers both 6th-era straight south lobby podium (x: -54..+58, z: -93..-81.3) and 7th-era curved glass lobby,
  // reading live getWorldY(wx, wz) so it blends seamlessly into 6th-era surface parking (~51.85m) or 7th-era DEM without exposing the 7.77m basement plinth wall!
  {
    const Y_PLAZA = 25.0 + (55.85 - 25.0) * state.exag;
    const xMin = -78, xMax = 68, zMin = -96, zMax = 18;
    const step = 2.5;
    const nx = Math.ceil((xMax - xMin) / step);
    const nz = Math.ceil((zMax - zMin) / step);
    const smooth01 = (t) => {
      const c = Math.max(0, Math.min(1, t));
      return c * c * (3 - 2 * c);
    };
    // Smoothly exclude Daehan Uiwon main hall, its north wooded walkway (z >= -44 for x > -20), & east woods region
    const plazaWeight = (wx, wz) => {
      const sPark = smooth01((-20.0 - wx) / 14.0);
      const zSouthCore = -50.0 + sPark * 60.0;
      const zSouthFade = -42.5 + sPark * 60.5;
      const wN = smooth01((wz - (-95.5)) / 2.5);
      const wS = smooth01((zSouthFade - wz) / (zSouthFade - zSouthCore));
      const wW = smooth01((wx - (-77.0)) / 6.0);
      const eastAllow = smooth01((-44.0 - wz) / 10.0);
      const xEastCore = -28.0 + eastAllow * 86.5;
      const xEastFade = -20.0 + eastAllow * 87.5;
      const wE = smooth01((xEastFade - wx) / (xEastFade - xEastCore));
      return wN * wS * wW * wE;
    };
    const plazaYAt = (wx, wz) => {
      const g = getWorldY(wx, wz);
      const w = plazaWeight(wx, wz);
      if (w <= 0.001) return g;
      // Gentle grade: 55.85m at lobby/plaza front (z=-93..-30), dipping slightly to 55.45m near SW parking bay (z=0..10)
      const targetY = Y_PLAZA - Math.max(0, (wz + 30.0) * 0.01);
      const blended = g + (Math.max(g + 0.42, targetY) - g) * w;
      return blended;
    };
    const pPos = [];
    for (let ix = 0; ix < nx; ix++) {
      const xa = xMin + ((xMax - xMin) * ix) / nx;
      const xb = xMin + ((xMax - xMin) * (ix + 1)) / nx;
      const xm = 0.5 * (xa + xb);
      for (let iz = 0; iz < nz; iz++) {
        const za = zMin + ((zMax - zMin) * iz) / nz;
        const zb = zMin + ((zMax - zMin) * (iz + 1)) / nz;
        const zm = 0.5 * (za + zb);
        if (plazaWeight(xm, zm) <= 0.01 && plazaWeight(xa, za) <= 0.01 && plazaWeight(xb, zb) <= 0.01) continue;
        const ya0 = plazaYAt(xa, za), yb0 = plazaYAt(xb, za);
        const ya1 = plazaYAt(xa, zb), yb1 = plazaYAt(xb, zb);
        pPos.push(xa, ya0, za, xb, yb0, za, xa, ya1, zb, xa, ya1, zb, xb, yb0, za, xb, yb1, zb);
      }
    }
    const era7PlazaMesh = makeMergedRoadMesh(pPos, 0x62666c, 0.90, 4, -4);
    if (era7PlazaMesh) era7MainPlazaGroup.add(era7PlazaMesh);
    // Subtle parking bay lines on the level Era 6/7 south parking deck (x: -54..24, z: -72..-32)
    const e7Lines = [];
    const addFlatStripe = (ax, az, bx, bz, halfW) => {
      const dx = bx - ax, dz = bz - az;
      const len = Math.hypot(dx, dz);
      if (len < 0.05) return;
      const nxL = (-dz / len) * halfW, nzL = (dx / len) * halfW;
      const ya = plazaYAt(ax, az) + 0.035;
      const yb = plazaYAt(bx, bz) + 0.035;
      e7Lines.push(
        ax + nxL, ya, az + nzL, bx + nxL, yb, bz + nzL, ax - nxL, ya, az - nzL,
        ax - nxL, ya, az - nzL, bx + nxL, yb, bz + nzL, bx - nxL, yb, bz - nzL
      );
    };
    for (const rz of [-70.0, -60.0, -51.0]) {
      addFlatStripe(-46.0, rz, 24.0, rz, 0.09);
      for (let sx = -44.0; sx <= 24.0; sx += 3.0) {
        addFlatStripe(sx, rz - 2.3, sx, rz + 2.3, 0.07);
      }
    }
    const e7LineMesh = makeMergedRoadMesh(e7Lines, 0xd8dad6, 0.82, 5, -5);
    if (e7LineMesh) era7MainPlazaGroup.add(e7LineMesh);
    const curYrInit = getTerrainYear(state.era);
    const showGroundsInit = shouldShowModernUpperMainPlaza(state.era, curYrInit);
    const inEra7Init = Number(state.era) === 7 || (Number.isFinite(curYrInit) && curYrInit >= 2004);
    era7MainPlazaGroup.visible = showGroundsInit && inEra7Init;
    scene.add(era7MainPlazaGroup);

    // Era 6 (1978~2001): narrow south lobby podium apron (z=-96..-82.5) connecting SNUH 1978 straight lobby (55.85m, south facade z=-84.9..-81.7)
    // down to 2001 surface parking (~51.85m), keeping the entire surface parking lot (z >= -83.5, including #53 preset_2002_report_p012_d) open to the sky!
    const podiumWeight6 = (wx, wz) => {
      const wN = smooth01((wz - (-95.5)) / 2.0);
      const wS = smooth01((-82.5 - wz) / 3.5);
      const wW = smooth01((wx - (-66.0)) / 6.0);
      const wE = smooth01((64.0 - wx) / 6.0);
      return wN * wS * wW * wE;
    };
    const podiumY6 = (wx, wz) => {
      const g = getWorldY(wx, wz);
      const w = podiumWeight6(wx, wz);
      if (w <= 0.001) return g;
      return g + (Math.max(g + 0.42, Y_PLAZA) - g) * w;
    };
    const p6Pos = [];
    for (let ix = 0; ix < nx; ix++) {
      const xa = xMin + ((xMax - xMin) * ix) / nx;
      const xb = xMin + ((xMax - xMin) * (ix + 1)) / nx;
      const xm = 0.5 * (xa + xb);
      for (let iz = 0; iz < nz; iz++) {
        const za = zMin + ((zMax - zMin) * iz) / nz;
        const zb = zMin + ((zMax - zMin) * (iz + 1)) / nz;
        const zm = 0.5 * (za + zb);
        if (podiumWeight6(xm, zm) <= 0.01 && podiumWeight6(xa, za) <= 0.01 && podiumWeight6(xb, zb) <= 0.01) continue;
        const ya0 = podiumY6(xa, za), yb0 = podiumY6(xb, za);
        const ya1 = podiumY6(xa, zb), yb1 = podiumY6(xb, zb);
        p6Pos.push(xa, ya0, za, xb, yb0, za, xa, ya1, zb, xa, ya1, zb, xb, yb0, za, xb, yb1, zb);
      }
    }
    const era6PodiumMesh = makeMergedRoadMesh(p6Pos, 0x62666c, 0.90, 4, -4);
    if (era6PodiumMesh) era6LobbyPodiumGroup.add(era6PodiumMesh);
    era6LobbyPodiumGroup.visible = showGroundsInit && !inEra7Init;
    scene.add(era6LobbyPodiumGroup);
  }

  // Extrude heritage palace walls (Changgyeonggung / Jongmyo 5-tier stepped giwa wall) & Naksan Seoul City Wall along DEM terrain
  {
    const pwMats = getSharedPalaceWallMaterials();
    const buckets = {
      plinth: { pos: [], uv: [] },
      body: { pos: [], uv: [] },
      limeBand: { pos: [], uv: [] },
      eaveWood: { pos: [], uv: [] },
      roofGiwa: { pos: [], uv: [] },
      ridgeGiwa: { pos: [], uv: [] },
    };

    const pushQuad = (b, p0, p1, p2, p3, u0, v0, u1, v1) => {
      b.pos.push(
        p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], p2[0], p2[1], p2[2],
        p0[0], p0[1], p0[2], p2[0], p2[1], p2[2], p3[0], p3[1], p3[2]
      );
      b.uv.push(u0, v0, u1, v0, u1, v1, u0, v0, u1, v1, u0, v1);
    };
    const pushTri = (b, p0, p1, p2, u0, v0, u1, v1, u2, v2) => {
      b.pos.push(p0[0], p0[1], p0[2], p1[0], p1[1], p1[2], p2[0], p2[1], p2[2]);
      b.uv.push(u0, v0, u1, v1, u2, v2);
    };

    const addWallBox = (b, ax, az, bx, bz, rx, rz, hw, y0, y1, uScale, vTile = 1.0) => {
      const segLen = Math.hypot(bx - ax, bz - az);
      const u1 = uScale > 0 ? segLen / uScale : 1.0;
      const ap0 = [ax + rx * hw, y0, az + rz * hw];
      const bp0 = [bx + rx * hw, y0, bz + rz * hw];
      const bp1 = [bx + rx * hw, y1, bz + rz * hw];
      const ap1 = [ax + rx * hw, y1, az + rz * hw];
      const am0 = [ax - rx * hw, y0, az - rz * hw];
      const bm0 = [bx - rx * hw, y0, bz - rz * hw];
      const bm1 = [bx - rx * hw, y1, bz - rz * hw];
      const am1 = [ax - rx * hw, y1, az - rz * hw];
      // Front (+r) & back (-r) sides
      pushQuad(b, ap0, bp0, bp1, ap1, 0, 0, u1, vTile);
      pushQuad(b, bm0, am0, am1, bm1, 0, 0, u1, vTile);
      // Top (+Y) & bottom (-Y)
      pushQuad(b, ap1, bp1, bm1, am1, 0, 0, u1, 0.25);
      pushQuad(b, am0, bm0, bp0, ap0, 0, 0, u1, 0.25);
      // End caps B (+t) & A (-t)
      pushQuad(b, bp0, bm0, bm1, bp1, 0, 0, 0.25, vTile);
      pushQuad(b, am0, ap0, ap1, am1, 0, 0, 0.25, vTile);
    };

    const addGableCap = (b, ax, az, bx, bz, rx, rz, hw, yEave, yPeak, uScale) => {
      const segLen = Math.hypot(bx - ax, bz - az);
      const u1 = uScale > 0 ? segLen / uScale : 1.0;
      const ap = [ax + rx * hw, yEave, az + rz * hw];
      const bp = [bx + rx * hw, yEave, bz + rz * hw];
      const am = [ax - rx * hw, yEave, az - rz * hw];
      const bm = [bx - rx * hw, yEave, bz - rz * hw];
      const aTop = [ax, yPeak, az];
      const bTop = [bx, yPeak, bz];
      // Sloped tile planes (+r & -r)
      pushQuad(b, ap, bp, bTop, aTop, 0, 0, u1, 1.0);
      pushQuad(b, bm, am, aTop, bTop, 0, 0, u1, 1.0);
      // Eave soffit (-Y)
      pushQuad(b, am, bm, bp, ap, 0, 0, u1, 0.2);
      // Gable end triangles B (+t) & A (-t)
      pushTri(b, bp, bm, bTop, 0, 0, 0.4, 0, 0.2, 0.4);
      pushTri(b, am, ap, aTop, 0, 0, 0.4, 0, 0.2, 0.4);
    };

    for (const w of vectorsData.walls) {
      if (w.eras && !w.eras.includes(state.era)) continue; // 창경궁 남쪽 담: 0～2기는 1908년 경계, 3기부터 율곡로 옆의 지금 담
      const isCityWall = Boolean(
        w.cityWall ||
        (w.name && w.name.includes('도성')) ||
        (Array.isArray(w.pts) && w.pts.length > 0 && w.pts[0][0] > 400)
      );
      if (isCityWall) {
        const wallH = 5.2;
        const wallThk = 2.4;
        for (let i = 0; i < w.pts.length - 1; i++) {
          const [x1, z1] = w.pts[i];
          const [x2, z2] = w.pts[i + 1];
          const dx = x2 - x1, dz = z2 - z1;
          const len = Math.hypot(dx, dz);
          if (len < 1) continue;
          const midX = (x1 + x2) * 0.5, midZ = (z1 + z2) * 0.5;
          const midY = (getWorldY(x1, z1) + getWorldY(x2, z2)) * 0.5;
          const seg = new THREE.Mesh(new THREE.BoxGeometry(len + 0.6, wallH + 4, wallThk), mats.granite);
          seg.position.set(midX, midY + wallH * 0.5 - 2.0, midZ);
          seg.rotation.y = -Math.atan2(dz, dx);
          seg.castShadow = true;
          seg.receiveShadow = true;
          wallsGroup.add(seg);
        }
        continue;
      }

      // Traditional Korean palace wall (Changgyeonggung / Jongmyo): stepped 8m terrain-following bays
      // 1) granite plinth -> 2) stone/brick masonry body (wall_masonry_tex) -> 3) white lime frieze -> 4) dark eave timber -> 5) sloped giwa gable roof + ridge
      for (let i = 0; i < w.pts.length - 1; i++) {
        const [x1, z1] = w.pts[i];
        const [x2, z2] = w.pts[i + 1];
        const dx = x2 - x1, dz = z2 - z1;
        const totalLen = Math.hypot(dx, dz);
        if (totalLen < 0.8) continue;
        const tx = dx / totalLen, tz = dz / totalLen;
        const rx = -tz, rz = tx;
        const yEnd1 = getWorldY(x1, z1), yEnd2 = getWorldY(x2, z2);
        const nSub = Math.max(1, Math.round(totalLen / 7.5), Math.ceil(Math.abs(yEnd2 - yEnd1) / 0.55));
        const ext = 0.14;
        for (let s = 0; s < nSub; s++) {
          const t0 = s / nSub;
          const t1 = (s + 1) / nSub;
          const ax0 = x1 + dx * t0, az0 = z1 + dz * t0;
          const bx0 = x1 + dx * t1, bz0 = z1 + dz * t1;
          const yA = getWorldY(ax0, az0), yB = getWorldY(bx0, bz0);
          const gy = (yA + yB) * 0.5;
          const ax = ax0 - tx * ext, az = az0 - tz * ext;
          const bx = bx0 + tx * ext, bz = bz0 + tz * ext;
          // 1) Lower granite plinth (buried 3.2m into slope, exposed 0.85m, width 0.94m)
          addWallBox(buckets.plinth, ax, az, bx, bz, rx, rz, 0.47, gy - 3.2, gy + 0.85, 3.0, 1.0);
          // 2) Masonry stone/brick body (exposed +0.85..+2.80m, width 0.78m)
          addWallBox(buckets.body, ax, az, bx, bz, rx, rz, 0.39, gy + 0.85, gy + 2.80, 4.2, 1.0);
          // 3) Upper white lime plaster frieze (+2.80..+3.04m, width 0.82m)
          addWallBox(buckets.limeBand, ax, az, bx, bz, rx, rz, 0.41, gy + 2.80, gy + 3.04, 4.0, 1.0);
          // 4) Under-eave dark timber plate (+2.96..+3.08m, width 1.04m)
          addWallBox(buckets.eaveWood, ax, az, bx, bz, rx, rz, 0.52, gy + 2.96, gy + 3.08, 4.0, 1.0);
          // 5) Sloped giwa gable roof (+3.02 eave -> +3.48 peak, width 1.38m)
          const rAx = ax - tx * 0.06, rAz = az - tz * 0.06;
          const rBx = bx + tx * 0.06, rBz = bz + tz * 0.06;
          addGableCap(buckets.roofGiwa, rAx, rAz, rBx, rBz, rx, rz, 0.69, gy + 3.02, gy + 3.48, 1.5);
          // 6) Roof ridge cap (+3.44..+3.60m, width 0.24m)
          addWallBox(buckets.ridgeGiwa, rAx, rAz, rBx, rBz, rx, rz, 0.12, gy + 3.44, gy + 3.60, 2.0, 1.0);
        }
      }
    }

    for (const [k, b] of Object.entries(buckets)) {
      if (!b.pos.length) continue;
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', new THREE.Float32BufferAttribute(b.pos, 3));
      geo.setAttribute('uv', new THREE.Float32BufferAttribute(b.uv, 2));
      geo.computeVertexNormals();
      const mesh = new THREE.Mesh(geo, pwMats[k]);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      mesh.name = `PalaceWall_${k}`;
      wallsGroup.add(mesh);
    }
  }
  wallsGroup.visible = state.showWalls;
  scene.add(wallsGroup);

  // Organic multi-canopy broadleaf & Korean pine clusters (no toy cones!)
  const foliagePalette = [
    new THREE.MeshStandardMaterial({ color: 0x456642, roughness: 0.88 }),
    new THREE.MeshStandardMaterial({ color: 0x375439, roughness: 0.90 }),
    new THREE.MeshStandardMaterial({ color: 0x557548, roughness: 0.86 }),
  ];
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x544030, roughness: 0.92 });
  const canopyGeo = new THREE.DodecahedronGeometry(1.0, 1);

  const zones = [
    [-380, -240, -340, 140, 32, false], // Changgyeongwon woods (outside 1906 survey area)
    [-128, -50, -240, 62, 12, true],    // Hamchunwon west embankment slope (suppressed in Era 0 where surveyed pine/grass marks apply)
    [540, 960, -340, 320, 56, false],   // Naksan ridge hillside pines
    [-76, -24, 92, 136, 18, true],      // Hospital southwest main-gate landscaped slope trees (suppressed in Era 0)
  ];
  // Collect road segments to prevent decorative trees from ever spawning on top of roadways
  const guardRoads = [
    ...(vectorsData?.roadsEra0 || []),
    ...(vectorsData?.roadsEra1 || []),
    ...(vectorsData?.roadsEra2 || []),
    ...(vectorsData?.roads || []),
  ].filter((r) => Array.isArray(r?.pts) && r.pts.length >= 2);
  const ptSegDist = (px, pz, ax, az, bx, bz) => {
    const vx = bx - ax, vz = bz - az;
    const l2 = vx * vx + vz * vz;
    if (l2 < 1e-6) return Math.hypot(px - ax, pz - az);
    const t = Math.max(0, Math.min(1, ((px - ax) * vx + (pz - az) * vz) / l2));
    return Math.hypot(px - (ax + t * vx), pz - (az + t * vz));
  };
  const isOnAnyRoad = (px, pz) => {
    for (const r of guardRoads) {
      const pad = (Number(r.width) || 5.0) * 0.5 + 3.0;
      const pts = r.pts;
      for (let k = 0; k < pts.length - 1; k++) {
        const a = pts[k], b = pts[k + 1];
        if (Math.min(a[0], b[0]) - pad > px || Math.max(a[0], b[0]) + pad < px) continue;
        if (Math.min(a[1], b[1]) - pad > pz || Math.max(a[1], b[1]) + pad < pz) continue;
        if (ptSegDist(px, pz, a[0], a[1], b[0], b[1]) < pad) return true;
      }
    }
    return false;
  };
  // 장식 나무가 남서측 시료병실·복도·분병실과 창경궁 행각, 창경원 건물의 지붕과 철망을 뚫고 서지 않게 한다(나무 폭만큼 2.5m 여유)
  const wardPlans = (buildingsData || []).filter((b) => (/^(charity_ward|west_clinic|cgk_|cgw_)/.test(b.id) || b.category === 'palace') && b.plan?.length > 2).map((b) => b.plan);
  const onWardBuilding = (px, pz) => wardPlans.some((pl) => {
    let inside = false;
    for (let i = 0, j = pl.length - 1; i < pl.length; j = i++) {
      const [ax, az] = pl[i], [bx, bz] = pl[j];
      if (ptSegDist(px, pz, ax, az, bx, bz) < 2.5) return true;
      if ((az > pz) !== (bz > pz) && px < ((bx - ax) * (pz - az)) / (bz - az) + ax) inside = !inside;
    }
    return inside;
  });
  let seed = 1908;
  const rand = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  for (const [x0, x1, z0, z1, count, hideInMadeungsan] of zones) {
    for (let i = 0; i < count; i++) {
      const tx = x0 + rand() * (x1 - x0);
      const tz = z0 + rand() * (z1 - z0);
      const scale = 0.9 + rand() * 0.85;
      if (hideInMadeungsan && isOnAnyRoad(tx, tz)) continue;
      const ty = getWorldY(tx, tz);
      const tree = new THREE.Group();
      tree.userData = { hideInMadeungsan };
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.26 * scale, 0.42 * scale, 3.4 * scale, 6), trunkMat);
      trunk.position.y = 1.6 * scale;
      tree.add(trunk);
      const fMat = foliagePalette[i % foliagePalette.length];
      for (let k = 0; k < 3; k++) {
        const blob = new THREE.Mesh(canopyGeo, fMat);
        const br = (1.65 + (k === 0 ? 0.55 : rand() * 0.45)) * scale;
        blob.scale.set(br, br * 0.78, br);
        blob.position.set(
          k === 0 ? 0 : (rand() - 0.5) * 1.9 * scale,
          (3.4 + (k === 0 ? 0.9 : rand() * 0.9)) * scale,
          k === 0 ? 0 : (rand() - 0.5) * 1.9 * scale
        );
        blob.castShadow = true;
        blob.receiveShadow = true;
        tree.add(blob);
      }
      tree.position.set(tx, ty - 0.4, tz);
      if (!onWardBuilding(tx, tz)) treesGroup.add(tree);
    }
  }
  treesGroup.visible = state.showTrees;
  scene.add(treesGroup);

  // Dense mature broadleaf tree grove around Daehan Uiwon north/east slope & planted rotary island shrubs (visible in snuh_children.jpg & 2012 photo, active in Era 6 & 7)
  // Task P6 Item 6: continuous lush mature deciduous canopy (~8.5~12.5m tall, treetops stopping below v=0.34 so Dental Hospital, Samsung Cancer Research, and Daehan Uiwon roof stay cleanly visible)
  const modernTreeZones = [
    [-16, 66, -32, -10, 52],   // Wooded belt north of Daehan Uiwon & East Annex (behind surface parking lot in snuh_children.jpg)
    [44, 86, -18, 42, 56],     // Continuous green grove east/southeast of East Annex toward Dental Hospital (left-middle forest wall in snuh_children.jpg)
    [18, 56, 6, 36, 26],       // Mid-slope canopy east/south of Daehan Uiwon bridging toward Samsung Cancer Research Bldg sightline
  ];
  const modernTreesHolder = new THREE.Group();
  modernTreesHolder.name = 'ModernHospitalTrees';
  for (const [x0, x1, z0, z1, count] of modernTreeZones) {
    for (let i = 0; i < count; i++) {
      const tx = x0 + rand() * (x1 - x0);
      const tz = z0 + rand() * (z1 - z0);
      // Keep Daehan Uiwon & East Annex interior footprints clear
      if (tx > -23 && tx < 55 && tz > -13.5 && tz < 7.0) continue;
      // 본관 배면 가운데 잔디밭은 비운다: 2020 배면 사진(preset_2020_rear_north)에서 나무는 양옆에만 있고 가운데는 비어 있다(2026-12-13).
      if (tx > -14 && tx < 16 && tz > -40 && tz < -13.5) continue;
      const ty = getWorldY(tx, tz);
      const scale = 0.86 + rand() * 0.42; // 8.5~12.5m tall realistic mature broadleaf canopy
      const tree = new THREE.Group();
      const trunk = new THREE.Mesh(new THREE.CylinderGeometry(0.24 * scale, 0.38 * scale, 3.4 * scale, 6), trunkMat);
      trunk.position.y = 1.7 * scale;
      tree.add(trunk);
      const fMat = foliagePalette[i % foliagePalette.length];
      for (let k = 0; k < 4; k++) {
        const blob = new THREE.Mesh(canopyGeo, fMat);
        const br = (1.95 + (k === 0 ? 0.70 : rand() * 0.55)) * scale;
        blob.scale.set(br, br * 0.80, br);
        blob.position.set(
          k === 0 ? 0 : (rand() - 0.5) * 2.4 * scale,
          (3.6 + (k === 0 ? 0.95 : rand() * 0.95)) * scale,
          k === 0 ? 0 : (rand() - 0.5) * 2.4 * scale
        );
        blob.castShadow = true;
        blob.receiveShadow = true;
        tree.add(blob);
      }
      tree.position.set(tx, ty - 0.3, tz);
      modernTreesHolder.add(tree);
    }
  }
  // Low manicured shrubs on the rotary bus-stop island (snuh_children.jpg)
  for (const [sx, sz] of [[71.0, -66.5], [76.2, -65.8], [72.0, -58.5], [76.8, -58.0]]) {
    const sy = getWorldY(sx, sz);
    const bush = new THREE.Mesh(canopyGeo, foliagePalette[0]);
    bush.scale.set(1.45, 0.95, 1.45);
    bush.position.set(sx, sy + 1.05, sz);
    modernTreesHolder.add(bush);
  }
  modernTreesHolder.visible = state.showTrees;
  modernHospitalGroundsGroup.add(modernTreesHolder);
  modernHospitalGroundsGroup.visible = shouldShowModernUpperMainPlaza();
  scene.add(modernHospitalGroundsGroup);
}

function sampleDemWithHeights(heights, x, z) {
  const { x_min, x_max, z_min, z_max } = demData.bounds_m;
  const { nx, nz } = demData;
  const fx = Math.max(0, Math.min(nx - 1.0001, ((x - x_min) / (x_max - x_min)) * (nx - 1)));
  const fz = Math.max(0, Math.min(nz - 1.0001, ((z - z_min) / (z_max - z_min)) * (nz - 1)));
  const ix = Math.floor(fx), iz = Math.floor(fz);
  const tx = fx - ix, tz = fz - iz;
  const h00 = heights[iz * nx + ix];
  const h10 = heights[iz * nx + ix + 1];
  const h01 = heights[(iz + 1) * nx + ix];
  const h11 = heights[(iz + 1) * nx + ix + 1];
  return (h00 * (1 - tx) + h10 * tx) * (1 - tz) + (h01 * (1 - tx) + h11 * tx) * tz;
}

let _lastEarlyPlazaHeights = null;
let _lastEarlyPlazaExag = NaN;

function drapeEarlyPlazaToCurrentTerrain() {
  if (!daehanPlazaGroup || !demData?.bounds_m) return;
  const curHeights = heightsForCurrentState();
  if (_lastEarlyPlazaHeights === curHeights && _lastEarlyPlazaExag === state.exag) return;
  _lastEarlyPlazaHeights = curHeights;
  _lastEarlyPlazaExag = state.exag;

  const h16 = heightsForEra(2, 1916);
  const h36 = heightsForEra(3, 1936);
  const z0_16 = sampleDemWithHeights(h16, 0, 0);
  const z0_36 = sampleDemWithHeights(h36, 0, 0);
  const originWorldY = getWorldY(0, 0);

  daehanPlazaGroup.traverse((obj) => {
    if (!obj.isMesh || !obj.geometry?.attributes?.position) return;
    const pos = obj.geometry.attributes.position;
    let featOffsets = obj.geometry.userData?.earlyPlazaFeatureOffsets;
    if (!featOffsets || featOffsets.length !== pos.count) {
      featOffsets = new Float32Array(pos.count);
      for (let i = 0; i < pos.count; i++) {
        const vx = pos.getX(i);
        const vy = pos.getY(i);
        const vz = pos.getZ(i);
        const rel36 = sampleDemWithHeights(h36, vx, vz) - z0_36;
        const refRel = Math.hypot(vx - 0.9, vz - 26.0) <= 5.8
          ? Math.max(sampleDemWithHeights(h16, vx, vz) - z0_16, rel36)
          : rel36;
        featOffsets[i] = vy - refRel;
      }
      obj.geometry.userData.earlyPlazaFeatureOffsets = featOffsets;
    }
    for (let i = 0; i < pos.count; i++) {
      const vx = pos.getX(i);
      const vz = pos.getZ(i);
      pos.setY(i, (getWorldY(vx, vz) - originWorldY) + featOffsets[i]);
    }
    pos.needsUpdate = true;
    obj.geometry.computeBoundingSphere();
  });
}

function syncDaehanPlazaPosition() {
  const showAnyPlaza = Number(state.era) >= 1 && getTerrainYear(state.era) >= 1908;
  const wantNow = shouldUseModernDaehanPlaza();
  const useNow = wantNow ? Boolean(daehanPlazaNowGroup) : !daehanPlazaGroup;
  if (daehanPlazaGroup) {
    daehanPlazaGroup.position.set(0, getWorldY(0, 0), 0);
    daehanPlazaGroup.visible = showAnyPlaza && !useNow;
    if (showAnyPlaza && !useNow && typeof drapeEarlyPlazaToCurrentTerrain === 'function') {
      drapeEarlyPlazaToCurrentTerrain();
    }
  }
  if (daehanPlazaNowGroup) {
    daehanPlazaNowGroup.position.set(0, getWorldY(0, 0), 0);
    daehanPlazaNowGroup.visible = showAnyPlaza && useNow;
  }
  for (const n of daehanPlazaTreeNodes) n.visible = showAnyPlaza && state.showTrees;
  for (const n of daehanPlazaNowTreeNodes) n.visible = showAnyPlaza && state.showTrees;
}

async function loadDaehanFrontPlaza() {
  await Promise.all([
    loadDaehanFrontPlazaFile('./assets/models/daehan_front_plaza_now.glb?v=2026-12-14-f3', true),
    loadDaehanFrontPlazaFile('./assets/models/daehan_front_plaza_early.glb?v=2026-12-14-f3', false),
  ]);
  syncDaehanPlazaPosition();
}

async function loadDaehanFrontPlazaFile(url, isNow) {
  const loader = createSharedGltfLoader();
  try {
    const gltf = await loader.loadAsync(url);
    const group = gltf.scene;
    const treeNodes = [];
    if (isNow) { daehanPlazaNowGroup = group; daehanPlazaNowTreeNodes = treeNodes; }
    else { daehanPlazaGroup = group; daehanPlazaTreeNodes = treeNodes; }
    group.traverse((obj) => {
      if (obj.name && obj.name.includes('PineGrove')) {
        treeNodes.push(obj);
      }
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        const matsArr = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of matsArr) {
          if (!m) continue;
          if ('envMapIntensity' in m) {
            const isReflective = (m.metalness ?? 0) > 0.12 || (m.roughness ?? 1) < 0.25;
            m.envMapIntensity = isReflective ? 0.55 : 0.12;
          }
          if (m.map) m.map.anisotropy = 8;
          if (m.normalMap) m.normalMap.anisotropy = 8;
        }
      }
    });
    scene.add(group);
  } catch (err) {
    console.warn('[GLB] 앞마당 광장 모델 로드 실패:', url, err?.message || err);
  }
}

/**
 * Build 3D Camera Frustum Cones & Directional Sightlines for all historical photo presets.
 * FIXED GEOMETRY ORIENTATION:
 * ConeGeometry apex starts at (0, +len/2, 0), base at (0, -len/2, 0).
 * Translate (0, -len/2, 0) -> apex at (0,0,0), base at (0, -len, 0).
 * RotateX(-Math.PI/2) -> base moves to (0, 0, +len) (+Z), so mesh.lookAt(tgtV) points the open viewing
 * pyramid DIRECTLY TOWARD the photographed building!
 */
function buildFrustums() {
  if (frustumsGroup) {
    disposeCss2DGroup(frustumsGroup);
    scene.remove(frustumsGroup);
    disposeObject3D(frustumsGroup);
  }
  frustumsGroup = new THREE.Group();

  for (const p of presetsData) {
    if (p.positionStatus === '촬영 자리 모름') continue; // 찍은 곳을 모르는 사진은 지도에 촬영 표지를 두지 않는다
    const camV = new THREE.Vector3(
      p.camPos[0],
      getWorldY(p.camPos[0], p.camPos[2]) + (p.camPos[1] - sampleDem(p.camPos[0], p.camPos[2])),
      p.camPos[2]
    );
    const tgtV = new THREE.Vector3(
      p.target[0],
      getWorldY(p.target[0], p.target[2]) + (p.target[1] - sampleDem(p.target[0], p.target[2])),
      p.target[2]
    );

    const g = new THREE.Group();

    // Compact camera housing body oriented toward target (never blocks near-camera view)
    const camBody = new THREE.Mesh(
      new THREE.BoxGeometry(0.85, 0.58, 0.72),
      new THREE.MeshStandardMaterial({ color: 0xdca84e, roughness: 0.45, metalness: 0.35 })
    );
    camBody.position.copy(camV);
    camBody.lookAt(tgtV);
    g.add(camBody);

    // Viewing frustum pyramid opening TOWARD tgtV!
    const dir = new THREE.Vector3().subVectors(tgtV, camV);
    const len = Math.min(26, Math.max(12, dir.length() * 0.28));
    const halfSpread = Math.tan((p.fov * Math.PI) / 360) * len * 0.65;
    const coneGeo = new THREE.ConeGeometry(halfSpread, len, 4, 1, true);
    coneGeo.rotateY(Math.PI / 4);          // align square pyramid sides horizontally/vertically
    coneGeo.translate(0, -len * 0.5, 0);   // apex at origin (0,0,0), open mouth at y = -len
    coneGeo.rotateX(-Math.PI / 2);         // open mouth rotates to +Z -> lookAt(tgtV) aims mouth AT target!

    const cone = new THREE.Mesh(
      coneGeo,
      new THREE.MeshBasicMaterial({
        color: 0xf4c25e,
        transparent: true,
        opacity: 0.12,
        side: THREE.DoubleSide,
        depthWrite: false,
      })
    );
    cone.position.copy(camV);
    cone.lookAt(tgtV);
    g.add(cone);

    // Crisp brass wireframe frustum edges
    const frustEdge = new THREE.LineSegments(
      new THREE.EdgesGeometry(coneGeo, 15),
      new THREE.LineBasicMaterial({ color: 0xf6cf7a, transparent: true, opacity: 0.52 })
    );
    frustEdge.position.copy(camV);
    frustEdge.lookAt(tgtV);
    g.add(frustEdge);

    // Subtle sightline ray pointing toward photographed target
    const rayEnd = camV.clone().lerp(tgtV, 0.55);
    const rayGeo = new THREE.BufferGeometry().setFromPoints([camV, rayEnd]);
    const rayLine = new THREE.Line(
      rayGeo,
      new THREE.LineDashedMaterial({ color: 0xf6cf7a, dashSize: 2.2, gapSize: 1.5, transparent: true, opacity: 0.45 })
    );
    rayLine.computeLineDistances();
    g.add(rayLine);

    const lblEl = document.createElement('div');
    lblEl.className = 'label-3d camera-label';
    lblEl.textContent = `📷 ${formatPresetShortTag(p)}`;
    lblEl.title = `${p.title} (${formatPresetYearFull(p)}) — 클릭하여 당시/현재 3D 중첩 비교`;
    lblEl.addEventListener('click', (e) => {
      e.stopPropagation();
      activatePhotoPreset(p.id);
    });
    const cLbl = new CSS2DObject(lblEl);
    cLbl.position.copy(camV).add(new THREE.Vector3(0, 3.2, 0));
    g.add(cLbl);

    g.userData = { presetId: p.id, camV: camV.clone(), tgtV: tgtV.clone(), labelObj: cLbl, labelEl: lblEl };
    frustumsGroup.add(g);
  }
  syncFrustumVisibility();
  scene.add(frustumsGroup);
}

const _segAB = new THREE.Vector3();
const _segAP = new THREE.Vector3();
const _closestPt = new THREE.Vector3();

function updateFrustumProximityCulling() {
  if (!frustumsGroup || !frustumsGroup.visible || !camera || !controls) return;
  _segAB.subVectors(controls.target, camera.position);
  const segLenSq = Math.max(1e-4, _segAB.lengthSq());

  for (const g of frustumsGroup.children) {
    const hideBecauseActiveBeacon = Boolean(
      state.activePresetId && state.photoViewMode === 'third_person' && g.userData?.presetId === state.activePresetId
    );
    if (hideBecauseActiveBeacon || !isFrustumPresetInCurrentEra(g.userData?.presetId)) {
      g.visible = false;
      if (g.userData.labelObj) g.userData.labelObj.visible = false;
      if (g.userData.labelEl) g.userData.labelEl.style.display = 'none';
      continue;
    }
    const camV = g.userData?.camV;
    if (!camV) continue;
    const distToCam = camera.position.distanceTo(camV);
    _segAP.subVectors(camV, camera.position);
    const t = _segAP.dot(_segAB) / segLenSq;
    let blocksSightline = false;
    if (t > 0.0 && t < 0.92) {
      _closestPt.copy(camera.position).addScaledVector(_segAB, t);
      if (_closestPt.distanceTo(camV) < 9.0) blocksSightline = true;
    }
    const show = distToCam >= 30.0 && !blocksSightline;
    g.visible = show;
    if (g.userData.labelObj) g.userData.labelObj.visible = show;
    if (g.userData.labelEl) g.userData.labelEl.style.display = show ? 'block' : 'none';
  }
}

// 사진 아이콘(촬영 시야 콘)을 지금 시대 것만 보이게 한다. 2기·3기 세부 시기를 바꿔도 같은 시대 사진은 모두 보인다.
// 켜져 있는 사진은 시대와 상관없이 통과시키고(3인칭 비콘 규칙이 따로 숨긴다), 「모든 시대 촬영 시야 콘」을 켜면 모두 보인다.
function isFrustumPresetInCurrentEra(presetId) {
  if (state.frustumAllEras) return true;
  if (presetId && presetId === state.activePresetId) return true;
  const p = presetsData ? presetsData.find((x) => x.id === presetId) : null;
  if (!p) return false;
  return Number(getPresetEra(p)) === Number(state.era);
}

function syncFrustumVisibility() {
  if (!frustumsGroup) return;
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const visible = state.showFrustums && !inPhoto1P && !state.pnpActive;
  frustumsGroup.visible = visible;
  for (const g of frustumsGroup.children) {
    const hideBecauseActiveBeacon = state.activePresetId && state.photoViewMode === 'third_person' && g.userData?.presetId === state.activePresetId;
    const gVis = visible && !hideBecauseActiveBeacon && isFrustumPresetInCurrentEra(g.userData?.presetId);
    g.visible = gVis;
    if (g.userData?.labelObj) g.userData.labelObj.visible = gVis;
    if (g.userData?.labelEl) g.userData.labelEl.style.display = gVis ? 'block' : 'none';
  }
  if (activeBeaconGroup) {
    const showBeacon = Boolean(state.activePresetId && state.photoViewMode === 'third_person');
    activeBeaconGroup.visible = showBeacon;
    activeBeaconGroup.traverse((o) => {
      if (o.isCSS2DObject && o.element) {
        o.visible = showBeacon;
        o.element.style.display = showBeacon ? 'block' : 'none';
      }
    });
  }
  if (visible) updateFrustumProximityCulling();
}

function wasDemolishedBeforeEra(b, eraNum, activeYear = getTerrainYear(eraNum)) {
  // snu_med_main_1960s & keijo_med_main_1926 are pre-rooftop-extension states of today's Medical College Admin Building (keijo_med_main),
  // and r19282599_1977_const / r19282599_1978 are earlier construction/completion states of SNUH Main Building (r19282599) — NOT demolished buildings!
  if (b.isEraVariant || b.id === 'keijo_med_main_1926' || b.id === 'snu_med_main_1960s' || b.id === 'r19282599_1977_const' || b.id === 'r19282599_1978') {
    return false;
  }
  const isHistoric = b.category === 'demolished' || b.eras.includes(1) || b.eras.includes(2) || b.eras.includes(3) || b.eras.includes(4) || b.eras.includes(5);
  if (!isHistoric) return false;
  const maxEra = Math.max(...b.eras);
  if (!b.eras.includes(eraNum) && maxEra < eraNum) return true;
  if (b.eras.includes(eraNum) && maxEra === eraNum && Number.isFinite(activeYear) && !isBuildingActiveInEra(b, eraNum, activeYear)) {
    const rng = b.eraYearRange?.[String(eraNum)] ?? b.eraYearRange?.[eraNum];
    const rngTo = Array.isArray(rng) ? rng[1] : (rng?.to ?? rng?.yearTo);
    if ((Number.isFinite(b.yearTo) && activeYear > b.yearTo) || (Number.isFinite(rngTo) && activeYear > rngTo)) {
      return true;
    }
  }
  return false;
}

const _pinWorldV = new THREE.Vector3();
const _labelMeasureCache = new Map();
let _labelMeasureBoxEl = null;

function measureLabelHalfBox(text, isRoad) {
  const key = `${isRoad ? 'R' : 'B'}:${text}`;
  const cached = _labelMeasureCache.get(key);
  if (cached) return cached;
  if (!_labelMeasureBoxEl && document.body) {
    const el = document.createElement('div');
    el.style.position = 'fixed';
    el.style.left = '-9999px';
    el.style.top = '-9999px';
    el.style.visibility = 'hidden';
    el.style.pointerEvents = 'none';
    el.style.transform = 'none';
    document.body.appendChild(el);
    _labelMeasureBoxEl = el;
  }
  if (_labelMeasureBoxEl) {
    _labelMeasureBoxEl.className = isRoad ? 'label-3d road-label' : 'label-3d';
    _labelMeasureBoxEl.textContent = text;
    const r = _labelMeasureBoxEl.getBoundingClientRect();
    _labelMeasureBoxEl.className = '';
    if (r.width > 0 && r.height > 0) {
      const box = { hw: r.width * 0.5, hh: r.height * 0.5 };
      _labelMeasureCache.set(key, box);
      return box;
    }
  }
  const len = String(text || '').length;
  return { hw: Math.min(130, Math.max(24, len * 5.2 + 10)), hh: isRoad ? 11 : 10 };
}

const _CORE_LANDMARK_IDS = new Set([
  'daehan_main', 'annex_east', 'annex_west', 'keijo_med_main', 'keijo_med_main_1926', 'w750371347',
  'w776794476', 'hamchunmun', 'yonghuijeon_main', 'w380863258', 'w613371838', 'w613392455',
  'w788188054', 'w788188055', 'outpatient_1924', 'outpatient_rc_1932',
  'keijo_med_1916_old', 'nurses_dorm_1911', 'psych_ward_1913', 'keijo_psych_1927',
  'keijo_univ_law_lit', 'keijo_univ_science_hall', 'keijo_univ_east_lib',
  'keijo_univ_south_hall', 'keijo_med_north_lab', 'keijo_med_west_basic',
  'kth_main_h_west', 'central_lab_e', 'charity_ward_sw_1916', 'charity_ward_1930s',
  'west_clinic_w1_1916', 'official_res_1', 'official_res_2', 'official_res_3', 'official_res_4',
  'r19282599', 'w415939728', 'w380863263', 'w1027666925', 'w304259111', 'w613332355',
]);

function updateLabelPinDeclutter() {
  if (!buildingsSys || !camera) return;

  // When a photo preset is active, manage ONLY the curated numbered landmark callout badges!
  if (!state.pnpActive && state.activePresetId) {
    updatePhotoCalloutLayout();
    return;
  }

  let pnpPlaced = [];
  if (state.pnpActive) {
    pnpPlaced = updatePnpAnchorDeclutter() || [];
    if (!state.showLabels) return;
  }

  const showPins = state.showLabels && !state.photoOverlayActive;
  if (!showPins) return;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const { leftMin, rightMax } = getSafeCenterHorizontalBounds(vw);
  const topbarRect = document.querySelector('.topbar')?.getBoundingClientRect();
  const topMin = topbarRect ? Math.ceil(topbarRect.bottom + 6) : 84;
  const bottomMax = vh - 44;
  const candidates = [];
  const activeIntId = getActiveInteriorId();
  const hideIntPins = Boolean(activeIntId && !state.activePresetId && !state.pnpActive
    && !(state.photoOverlayActive && state.photoViewMode === 'first_person'));
  const hiddenPinSet = hideIntPins ? getHiddenLabelsForInterior(activeIntId) : null;

  for (const item of buildingsSys.meshItems) {
    if (!item.labelObj || !item.group.visible) continue;
    const b = item.b;
    if (hiddenPinSet && hiddenPinSet.has(b.id)) {
      item.labelObj.visible = false;
      if (item.pinEl) item.pinEl.style.display = 'none';
      continue;
    }
    const isSel = b.id === state.selectedId;
    const isCore = _CORE_LANDMARK_IDS.has(b.id) || b.category === 'heritage';
    const isMinor = !isCore && (b.id.startsWith('corridor_') || b.area < 135);

    item.labelObj.getWorldPosition(_pinWorldV);
    const dist = camera.position.distanceTo(_pinWorldV);
    if (!isSel && isMinor && dist > 290) {
      item.labelObj.visible = false;
      if (item.pinEl) item.pinEl.style.display = 'none';
      continue;
    }

    _pinWorldV.project(camera);
    if (_pinWorldV.z > 1.0 || _pinWorldV.z < -1.0) {
      item.labelObj.visible = false;
      if (item.pinEl) item.pinEl.style.display = 'none';
      continue;
    }

    const sx = (_pinWorldV.x * 0.5 + 0.5) * vw;
    const sy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
    const textLen = (item.pinEl?.textContent || b.name).length;
    // 「한글(한문)」으로 길어진 궁궐 이름표는 어림값이 실제보다 커서 옆 이름표를 밀어내므로 실제 크기를 쓴다
    const box = b.category === 'palace' ? measureLabelHalfBox(item.pinEl?.textContent || b.name, false) : null;
    const hw = box ? box.hw : Math.min(96, Math.max(30, textLen * 5.8 + 12));
    const hh = box ? box.hh + 1 : 12;
    if (sx - hw < leftMin || sx + hw > rightMax || sy - hh < topMin || sy + hh > bottomMax) {
      item.labelObj.visible = false;
      if (item.pinEl) item.pinEl.style.display = 'none';
      continue;
    }

    const score = (isSel ? 1e9 : 0) + (isCore ? 50000 : 0) + (b.category === 'palace' ? 12000 : 0) + (b.area || 0) - (isMinor ? 5000 : 0);
    candidates.push({ item, isSel, isCore, sx, sy, hw, hh, score });
  }

  // 건물 이름표를 먼저 배치하되, 촬영 위치 찾기 중에는 하늘색 기준점 핀(⊕)이 차지한 자리를 먼저 비워 둔다.
  candidates.sort((a, b) => b.score - a.score);
  const placed = pnpPlaced.map((p) => ({ ...p, realHw: p.hw + 4, realHh: p.hh + 3 }));
  for (const c of candidates) {
    let blocked = false;
    if (!c.isSel || state.pnpActive) {
      // 주요 건물끼리는 글자 수로 어림한 폭이 아니라 실제 이름표 폭으로 겹침을 본다(어림값이 넓어 겹치지 않는 이름표가 빠졌음).
      const cBox = c.isCore ? measureLabelHalfBox(c.item.pinEl?.textContent || c.item.b.name, false) : null;
      for (const p of placed) {
        const useReal = cBox && p.isCore;
        const minDx = useReal ? cBox.hw + p.realHw + 4 : c.hw + p.hw;
        const minDy = useReal ? cBox.hh + p.realHh + 2 : c.hh + p.hh;
        if (Math.abs(c.sx - p.sx) < minDx && Math.abs(c.sy - p.sy) < minDy) {
          blocked = true;
          break;
        }
      }
    }
    const vis = !blocked;
    c.item.labelObj.visible = vis;
    if (c.item.pinEl) c.item.pinEl.style.display = vis ? 'block' : 'none';
    if (vis) {
      const bBox = measureLabelHalfBox(c.item.pinEl?.textContent || c.item.b.name, false);
      placed.push({ ...c, realHw: bBox.hw, realHh: bBox.hh });
    }
  }

  if (state.pnpActive) return;

  const activeRoadLabelGrp = mapRoadLabelGroups[activeRoadLayerKey()] || null;
  if (activeRoadLabelGrp && activeRoadLabelGrp.visible) {
    for (const c of activeRoadLabelGrp.children) {
      c.getWorldPosition(_pinWorldV);
      _pinWorldV.project(camera);
      if (_pinWorldV.z < -1.0 || _pinWorldV.z > 1.0) {
        c.visible = false;
        if (c.element) c.element.style.display = 'none';
        continue;
      }
      const rsx = (_pinWorldV.x * 0.5 + 0.5) * vw;
      const rsy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
      // 도로·지명 이름표와 건물 이름표 간 충돌은 실제 렌더 폭·높이(측정 캐시) + 2px 여백으로 판정한다.
      const rBox = measureLabelHalfBox(c.element?.textContent || '', true);
      const rhw = rBox.hw;
      const rhh = rBox.hh;
      const inSafeBounds = rsx - rhw >= leftMin && rsx + rhw <= rightMax && rsy - rhh >= topMin && rsy + rhh <= bottomMax;
      let blocked = !inSafeBounds;
      if (!blocked) {
        for (const p of placed) {
          const phw = p.realHw ?? p.hw;
          const phh = p.realHh ?? p.hh;
          if (Math.abs(rsx - p.sx) < (rhw + phw + 2) && Math.abs(rsy - p.sy) < (rhh + phh + 2)) {
            blocked = true;
            break;
          }
        }
      }
      const vis = !blocked;
      c.visible = vis;
      if (c.element) c.element.style.display = vis ? 'block' : 'none';
      if (vis) placed.push({ sx: rsx, sy: rsy, hw: rhw, hh: rhh, realHw: rhw, realHh: rhh });
    }
  }
}

function syncExtraCallouts(p) {
  if (!extraCalloutGroup) {
    extraCalloutGroup = new THREE.Group();
    scene.add(extraCalloutGroup);
  }
  // Clear previous CSS2D DOM elements cleanly
  while (extraCalloutGroup.children.length) {
    const child = extraCalloutGroup.children[0];
    if (child.element && child.element.parentNode) {
      child.element.parentNode.removeChild(child.element);
    }
    extraCalloutGroup.remove(child);
  }
  if (!p || !Array.isArray(p.landmarks)) return;
  for (const lm of p.landmarks) {
    if (!lm.worldPos) continue;
    const div = document.createElement('div');
    div.className = 'label-3d photo-callout';
    div.textContent = lm.label;
    const obj = new CSS2DObject(div);
    obj.position.copy(getWorldAnchorPoint(lm.worldPos, lm.id ? { buildingId: lm.id } : null));
    obj.userData = { isExtraCallout: true, rawWorldPos: lm.worldPos };
    extraCalloutGroup.add(obj);
  }
}

function updatePhotoCalloutLayout() {
  const p = presetsData?.find((x) => x.id === state.activePresetId);
  if (!p || !state.showPhotoCallouts) {
    for (const item of buildingsSys.meshItems) {
      if (item.labelObj) {
        item.labelObj.visible = false;
        if (item.pinEl) item.pinEl.style.display = 'none';
      }
    }
    if (extraCalloutGroup) {
      for (const c of extraCalloutGroup.children) {
        c.visible = false;
        if (c.element) c.element.style.display = 'none';
      }
    }
    return;
  }

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const stageBox = document.getElementById('photo-stage-box');
  const in1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const rect = (in1P && stageBox) ? stageBox.getBoundingClientRect() : { left: 20, right: vw - 20, top: 70, bottom: vh - 20 };

  const lmMap = new Map();
  for (const lm of (p.landmarks || [])) {
    if (lm.id) lmMap.set(lm.id, lm);
  }

  const activeCallouts = [];
  for (const item of buildingsSys.meshItems) {
    if (!item.labelObj || !item.pinEl) continue;
    const lm = lmMap.get(item.b.id);
    if (!lm || !item.group.visible) {
      item.labelObj.visible = false;
      item.pinEl.style.display = 'none';
      continue;
    }
    item.pinEl.textContent = lm.label;
    item.pinEl.className = 'label-3d photo-callout';
    if (lm.pinOffset) {
      item.labelObj.position.set(
        item.b.center[0] + lm.pinOffset[0],
        getWorldY(item.b.center[0], item.b.center[1]) + lm.pinOffset[1],
        item.b.center[1] + lm.pinOffset[2]
      );
    } else {
      item.labelObj.position.set(item.b.center[0], in1P ? item.photoPinTopY : item.defaultPinTopY, item.b.center[1]);
    }

    item.labelObj.getWorldPosition(_pinWorldV);
    _pinWorldV.project(camera);
    if (_pinWorldV.z > 1.0 || _pinWorldV.z < -1.0) {
      item.labelObj.visible = false;
      item.pinEl.style.display = 'none';
      continue;
    }
    const sx = (_pinWorldV.x * 0.5 + 0.5) * vw;
    const sy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
    if (sx < rect.left + 12 || sx > rect.right - 12 || sy < rect.top + 12 || sy > rect.bottom - 12) {
      item.labelObj.visible = false;
      item.pinEl.style.display = 'none';
      continue;
    }
    item.labelObj.visible = true;
    item.pinEl.style.display = 'block';
    const hw = Math.max(46, lm.label.length * 6.4 + 14);
    activeCallouts.push({ el: item.pinEl, sx, sy, hw });
  }

  if (extraCalloutGroup) {
    for (const c of extraCalloutGroup.children) {
      c.getWorldPosition(_pinWorldV);
      _pinWorldV.project(camera);
      const sx = (_pinWorldV.x * 0.5 + 0.5) * vw;
      const sy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
      const ok = _pinWorldV.z >= -1.0 && _pinWorldV.z <= 1.0 && sx >= rect.left + 12 && sx <= rect.right - 12 && sy >= rect.top + 12 && sy <= rect.bottom - 12;
      c.visible = ok;
      if (c.element) {
        c.element.style.display = ok ? 'block' : 'none';
        if (ok) activeCallouts.push({ el: c.element, sx, sy, hw: Math.max(46, c.element.textContent.length * 6.4 + 14) });
      }
    }
  }

  // Nudge vertically if two landmark badges sit close together in screen space so they never collide!
  activeCallouts.sort((a, b) => a.sx - b.sx);
  const placed = [];
  for (const c of activeCallouts) {
    let dyShift = -6;
    for (const prev of placed) {
      if (Math.abs(c.sx - prev.sx) < (c.hw + prev.hw) && Math.abs((c.sy + dyShift) - (prev.sy + prev.dyShift)) < 25) {
        dyShift = (c.sy >= prev.sy) ? (prev.dyShift + 26) : (prev.dyShift - 26);
      }
    }
    c.dyShift = dyShift;
    c.el.style.marginTop = `${dyShift + 6}px`;
    placed.push(c);
  }
}

function restoreDefaultBuildingPins() {
  if (!buildingsSys) return;
  for (const item of buildingsSys.meshItems) {
    if (!item.labelObj || !item.pinEl) continue;
    item.pinEl.textContent = item.defaultPinText;
    item.pinEl.className = item.defaultPinClass;
    item.pinEl.style.marginTop = '0px';
    item.labelObj.position.set(item.b.center[0], item.defaultPinTopY, item.b.center[1]);
  }
  syncExtraCallouts(null);
}

// 2기·3기 하단 공용 세부 시점 막대: 시대마다 고를 수 있는 3단계 연도와 기본값(각 기수 마지막 완공 시점)
const ERA_SUB_YEARS = { 2: [1916, 1923, 1925], 3: [1928, 1936, 1945] };
const ERA_SUB_DEFAULT = { 2: 1925, 3: 1945 };

function syncEraSubBars() {
  const noPhoto = !state.photoOverlayActive && !state.activePresetId;
  const bar = document.getElementById('era-sub-bar');
  const activeSubEra = (state.era === 2 || state.era === 3) ? state.era : null;
  if (bar) {
    bar.classList.toggle('hidden', !(activeSubEra !== null && noPhoto));
  }
  const labelEl = document.getElementById('era-sub-label');
  if (labelEl && activeSubEra !== null) {
    labelEl.textContent = `${activeSubEra}기 세부 시점`;
  }
  let metaText = null;
  for (const e of [2, 3]) {
    const grp = document.getElementById(`era${e}-sub-group`);
    if (grp) grp.classList.toggle('hidden', activeSubEra !== e);
    const cur = state.era === e ? getTerrainYear(e) : (state.subYearByEra?.[e] ?? ERA_SUB_DEFAULT[e]);
    document.querySelectorAll(`.era${e}-sub-btn`).forEach((btn) => {
      const on = Number(btn.dataset.subyear) === cur;
      btn.classList.toggle('active', on);
      if (on && activeSubEra === e) metaText = btn.dataset.meta || `${cur}년`;
    });
  }
  const metaEl = document.getElementById('era-sub-meta');
  if (metaEl && activeSubEra !== null) {
    const cur = getTerrainYear(activeSubEra);
    metaEl.textContent = metaText || `${cur}년`;
  }
}

function setEraSubYear(subYear) {
  const y = Number(subYear);
  const targetEra = y >= 1910 && y <= 1925 ? 2 : 3;
  // 지금 깔린 지도가 그 시대의 기본 지도일 때만 새 시점의 기본 지도로 바꾼다(비교 지도를 골라 둔 화면은 그대로 둔다)
  const onDefaultMap = [ERA_DEFAULT_MAP[targetEra], ...Object.values(ERA_SUB_DEFAULT_MAP[targetEra] || {})].includes(state.mapLayer);
  state.subYear = ERA_SUB_YEARS[targetEra].includes(y) ? y : ERA_SUB_DEFAULT[targetEra];
  if (!state.subYearByEra) state.subYearByEra = {};
  state.subYearByEra[targetEra] = state.subYear;
  if (state.era !== targetEra) {
    setEra(targetEra);
    return;
  }
  if (onDefaultMap && !state.photoOverlayActive && !state.activePresetId && state.mapLayer !== defaultMapForEra(targetEra)) {
    setMapLayer(defaultMapForEra(targetEra));
  }
  syncEraSubBars();
  syncTerrainForCurrentState();
  syncDaehanPlazaPosition();
  const pnpCardOpen = !document.getElementById('pnp-calibrator-card')?.classList.contains('hidden');
  if (state.pnpActive || pnpCardOpen) {
    populatePnpLandmarkSelect();
    if (state.pnpActive) buildPnp3DAnchors();
  }
  updateEraVisibility();
  void ensureEraModelsLoaded(targetEra);
}

function updateEraVisibility() {
  syncEraSubBars();
  const curTerrainYr = getTerrainYear(state.era);
  const showModernUpper = shouldShowModernUpperMainPlaza(state.era, curTerrainYr);
  const inEra7Deck = Number(state.era) === 7 || (Number.isFinite(curTerrainYr) && curTerrainYr >= 2004);
  if (modernHospitalGroundsGroup) modernHospitalGroundsGroup.visible = showModernUpper;
  if (era7MainPlazaGroup) era7MainPlazaGroup.visible = showModernUpper && inEra7Deck;
  if (era6LobbyPodiumGroup) era6LobbyPodiumGroup.visible = showModernUpper && !inEra7Deck;
  syncDaehanPlazaPosition();
  syncPalaceStone();

  if (!buildingsSys) return;
  const hasPreset = Boolean(state.activePresetId);
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const showNormalPins = state.showLabels && !state.photoOverlayActive && !hasPreset;
  document.body.classList.toggle('pnp-picking-mode', Boolean(state.pnpActive));

  const presetYear = activePresetYear();
  const activeIntId = (!inPhoto1P && !hasPreset && !state.pnpActive) ? getActiveInteriorId() : null;
  const hideMainForInterior = activeIntId === 'daehan_main';
  const hideMedSchoolForInterior = activeIntId === 'charity_ward_sw_1916';
  const hiddenPinSet = activeIntId ? getHiddenLabelsForInterior(activeIntId) : null;
  let usingRealMain1FShell = false;
  let usingRealMedSchool1FShell = false;
  for (const item of buildingsSys.meshItems) {
    const shownBefore = PRESET_YEAR_FROM[item.b.id];
    const active = isBuildingActiveInEra(item.b, state.era, curTerrainYr) && (state.showContext || item.b.category !== 'context')
      && !(shownBefore && Number.isFinite(presetYear) && presetYear < shownBefore);
    if (item.b.id === 'daehan_main') {
      usingRealMain1FShell = syncDaehanMainExteriorForInterior(item, active, hideMainForInterior);
    } else if (item.b.id === 'charity_ward_sw_1916') {
      usingRealMedSchool1FShell = syncMedSchoolExteriorForInterior(item, active, hideMedSchoolForInterior);
    } else {
      item.group.visible = active;
    }
    if (item.pinEl && active) {
      const eraLabel = buildingLabelText(item.b, state.era);
      if (item.defaultPinText !== eraLabel) item.defaultPinText = eraLabel;
      if (!hasPreset) item.pinEl.textContent = eraLabel;
    }
    if (item.turretNode) {
      item.turretNode.visible = eastTurretVisible(item.b);
    }
    if (item.ghostGroup) {
      item.ghostGroup.visible = state.showGhost && wasDemolishedBeforeEra(item.b, state.era, curTerrainYr) && !inPhoto1P;
    }
    if (!hasPreset && item.labelObj) {
      const hidePinForInterior = Boolean(hiddenPinSet && hiddenPinSet.has(item.b.id));
      const showPin = active && showNormalPins && !hidePinForInterior;
      item.labelObj.visible = showPin;
      if (item.pinEl) item.pinEl.style.display = showPin ? 'block' : 'none';
    }
  }
  if (mainInteriorSys) {
    mainInteriorSys.setState({ useReal1FShell: usingRealMain1FShell });
  }
  if (medSchoolInteriorSys) {
    medSchoolInteriorSys.setState({ useReal1FShell: usingRealMedSchool1FShell });
  }
  if (state.wireframe) {
    setBuildingsWireframeVisible(buildingsSys, true, getWorldY);
  }
  const eraCtxNote = document.getElementById('era-context-note');
  const eraPrimaryQuote = document.getElementById('era-primary-quote');
  const eraCtxSub = document.getElementById('era-context-subnote');
  const hasPrimaryQuote = state.era === 0 || state.era === 2 || state.era === 4 || state.era === 5 || state.era === 6;
  const showSubNote = Boolean(state.showContext && state.era >= 4);
  if (eraPrimaryQuote) {
    if (state.era === 0) eraPrimaryQuote.innerHTML = ERA0_GUIDE_HTML;
    else if (state.era === 2) eraPrimaryQuote.innerHTML = ERA2_GUIDE_HTML;
    else if (state.era === 4) eraPrimaryQuote.innerHTML = ERA4_GUIDE_HTML;
    else if (state.era === 5) eraPrimaryQuote.innerHTML = ERA5_GUIDE_HTML;
    else if (state.era === 6) eraPrimaryQuote.innerHTML = ERA6_GUIDE_HTML;
    else eraPrimaryQuote.innerHTML = '';
    eraPrimaryQuote.classList.toggle('hidden', !hasPrimaryQuote);
  }
  if (eraCtxSub) {
    eraCtxSub.classList.toggle('hidden', !showSubNote);
    eraCtxSub.classList.toggle('standalone', showSubNote && !hasPrimaryQuote);
  }
  if (eraCtxNote) {
    eraCtxNote.classList.toggle('hidden', !(hasPrimaryQuote || showSubNote));
  }
  if (state.selectedId) {
    const selItem = buildingsSys.meshItems.find((m) => m.b.id === state.selectedId);
    if (!isBuildingVisibleInCurrentState(selItem)) {
      clearSelection(true);
    } else {
      syncHighlightBox();
    }
  }
  syncRoadsVisibility();
  if (hasPreset) {
    updatePhotoCalloutLayout();
  }
  syncFrustumVisibility();
  syncExcavationVisibility();
  syncMadeungsanOverlayVisibility();
  syncClockVisibility();
  syncMainInterior();
  if (labelRenderer) {
    const showExcBadges = Boolean(state.showExcavation && state.showExcavationBadges && !inPhoto1P && !state.pnpActive);
    const showMadTags = Boolean(isMadeungsanOverlayActive() && state.showLabels && !inPhoto1P && !state.pnpActive && !hasPreset);
    const showClockRingTags = Boolean(isClockVisibilityActive() && state.showClockVisRings && !inPhoto1P && !state.pnpActive && !hasPreset);
    const showMainIntTags = Boolean(isMainInteriorActive() && state.showMainIntLabels && !inPhoto1P && !state.pnpActive && !hasPreset);
    const wantDom = showNormalPins || showExcBadges || showMadTags || showClockRingTags || showMainIntTags || state.pnpActive || (hasPreset && (state.showPhotoCallouts || state.photoViewMode === 'third_person')) || (state.showFrustums && !inPhoto1P);
    labelRenderer.domElement.style.display = wantDom ? 'block' : 'none';
  }
  renderBuildingList();
  renderExcavationList();
  explorer?.renderSummary();
  explorer?.renderMapList();
}

const EMPTY_INSPECTOR_HTML = '<p class="empty-hint">지도의 건물이나 목록을 누르면 여기에 설명이 나옵니다.</p>';

function isBuildingVisibleInCurrentState(item) {
  return Boolean(item && (item.group.visible || item.ghostGroup?.visible));
}

function syncHighlightBox() {
  if (highlightBox) {
    scene.remove(highlightBox);
    disposeObject3D(highlightBox);
    highlightBox = null;
  }
  if (!state.selectedId || !buildingsSys) return;
  if (state.photoOverlayActive && state.photoViewMode === 'first_person') return;
  const item = buildingsSys.itemById?.get(state.selectedId) || buildingsSys.meshItems.find((m) => m.b.id === state.selectedId);
  if (!isBuildingVisibleInCurrentState(item)) return;
  const targetObj = item.group.visible ? (item.wallMesh || item.wireframeMesh || item.ghostGroup) : item.ghostGroup;
  if (!targetObj) return;
  const box = new THREE.Box3().setFromObject(targetObj);
  if (box.isEmpty()) return;
  highlightBox = new THREE.Box3Helper(box, 0xffd27d);
  scene.add(highlightBox);
}

// 건물 상세 배지 — 왼쪽 색 범례·체크 상자와 같은 이름
const CATEGORY_BADGE_KO = {
  heritage: '근대 문화유산',
  palace: '궁궐·사당',
  demolished: '소실·철거 건물',
  hospital: '병원 건물군',
  campus: '의대·간호대',
  context: '외곽 주변건물',
};

function resetInspectorHeader(title = '건물') {
  const h2 = document.getElementById('insp-title-heading');
  if (h2) h2.textContent = title;
  const badge = document.getElementById('insp-badge');
  if (badge) {
    badge.style.backgroundColor = '';
    badge.style.color = '';
    badge.style.borderColor = '';
  }
}

function clearSelection(skipListRender = false) {
  // 이야기·기록이나 표기·인장을 보는 중에 시대를 바꿔 건물이 사라지면 건물 표시만 지우고 읽던 글은 둔다
  const keepDetail = skipListRender && Boolean(state.selectedContentId || state.selectedPersonId || state.selectedInscriptionId || state.selectedNameId);
  state.selectedId = null;
  if (!keepDetail) {
    state.selectedContentId = null;
    state.selectedPersonId = null;
    state.selectedInscriptionId = null;
    state.selectedNameId = null;
  }
  state.selectedExcavationId = null;
  if (highlightBox) {
    scene.remove(highlightBox);
    disposeObject3D(highlightBox);
    highlightBox = null;
  }
  if (!keepDetail) {
    resetInspectorHeader('건물');
    const badge = document.getElementById('insp-badge');
    if (badge) badge.textContent = '미선택';
    const body = document.getElementById('inspector-body');
    if (body) body.innerHTML = EMPTY_INSPECTOR_HTML;
    if (state.detailOpen) explorer?.showDetail(false);
  }
  syncExcavationVisibility();
  if (!skipListRender) {
    renderBuildingList();
    renderExcavationList();
  }
}

// quiet: 상세 창을 열지 않고 고르기만 한다(옛 사진을 켤 때)
function selectBuilding(bid, fly = false, keepPhoto = false, quiet = false) {
  // Choosing another building manually exits photo comparison overlay unless keepPhoto is true
  if (!keepPhoto && (state.photoOverlayActive || state.activePresetId) && (fly || bid !== state.selectedId)) {
    // 사진에서 건물로 넘어갈 때는 사진을 열기 전의 시대로 되돌리지 않는다. 되돌리면 그 사진의 시대에만 있는 건물이 지도에서 사라진다
    clearPhotoOverlay(true, false);
  }
  state.selectedExcavationId = null;
  state.selectedContentId = null;
  state.selectedPersonId = null;
  state.selectedInscriptionId = null;
  state.selectedId = bid;
  const item = buildingsSys.meshItems.find((m) => m.b.id === bid);
  if (!item) return;
  const b = item.b;

  syncHighlightBox();
  syncExcavationVisibility();
  resetInspectorHeader('건물');

  document.getElementById('insp-badge').textContent = CATEGORY_BADGE_KO[b.category] || '건물';
  const eraLines = Object.entries(b.eraNames || {}).sort(([x], [y]) => x.localeCompare(y))
    .map(([k, v]) => `<div><strong>${escapeHtml(k.replace('era', ''))}기</strong>: ${escapeHtml(v)}</div>`)
    .join('');
  const gradeText = {
    '실측': '실측도면이나 3차원 실측 자료가 있다',
    '사진': '사진이 있다',
    '윤곽': '지도와 공간자료의 윤곽만 있고 겉모습은 추정이다',
    '추정': '모양과 크기가 추정이다',
    '가르지 못함': '자료 등급을 정하지 못했다',
  }[b.dataGrade] || '';
  const yearParts = [];
  if (b.builtText) yearParts.push(`준공 ${escapeHtml(b.builtText)}`);
  if (b.demolishedText) yearParts.push(`철거 ${escapeHtml(b.demolishedText)}`);
  const gradeHtml = `<div class="insp-grade"><span class="grade-badge grade-${escapeHtml(b.dataGrade || 'none')}">${escapeHtml(b.dataGrade || '등급 없음')}</span> <strong>자료 등급:</strong> ${escapeHtml(gradeText)}`
    + (yearParts.length
      ? `<br/><strong>연도:</strong> ${yearParts.join(' · ')} <span class="insp-year-src">(근거: ${escapeHtml(b.yearSource || '')})</span><br/><strong>나오는 시대:</strong> ${b.erasFrom === '연도' ? '연도에서 계산' : '지도와 사진으로 정함'}`
      : '<br/><strong>연도:</strong> 준공·철거 연도를 확인하지 못했다')
    + '</div>';
  // 1913 지적원도 추정 민가(h1913_)는 OSM 윤곽으로 만든 건물이 아니므로 이 안내를 붙이지 않는다
  const ctxHint = (b.category === 'context' && !String(b.id).startsWith('h1913_'))
    ? '<div class="map-era-hint">참고: 준공 연도 기록을 확인하지 못한 외곽 주변 건물은 OSM 평면과 위성 높이로 만든 참고 모형이다.</div>'
    : '';
  // 병원 밖 주변 건물에는 병동 철거 경위를 붙이지 않는다
  const demolishQuoteHtml = (b.category !== 'context' && b.category !== 'palace' && (b.eras.includes(3) || b.eras.includes(4) || b.eras.includes(5)) && !b.eras.includes(6))
    ? `<div class="insp-demolish-quote"><strong>구병동 철거 경위:</strong> ${escapeHtml(ERA6_DEMOLITION_QUOTE_LINE)}</div>`
    : '';
  const modelMeta = glbCache.get(b.id)?.meta || modelsManifest?.models?.[b.id] || null;
  const modelSrcHtml = modelMeta?.source
    ? `<strong>3D 모델의 근거:</strong> ${escapeHtml(readableSource(modelMeta.source))}<br/>`
    : '';
  const glbFail = getGlbLoadFailures().find((f) => f.id === b.id);
  const glbFailHtml = glbFail
    ? `<div class="pnp-bad-fit">⚠ 3D 모델 로드 실패: ${escapeHtml(glbFail.reason)}</div>`
    : '';
  const curTerrainY = sampleDem(b.center[0], b.center[1]);
  const offY = modelMeta?.offset?.[1] || 0;
  const placedBaseY = curTerrainY + offY;
  const offTag = Math.abs(offY) >= 0.05 ? ` · 오프셋 ${offY >= 0 ? '+' : ''}${offY.toFixed(2)}m` : '';
  const isMainIntOn = Boolean(state.showMainInterior && state.activeInteriorId !== 'charity_ward_sw_1916');
  const isMedIntOn = Boolean(state.showMainInterior && state.activeInteriorId === 'charity_ward_sw_1916');
  const clockVisActionHtml = (b.id === 'daehan_main' && isClockVisibilityContext() && (clockVisData || mainInteriorData))
    ? `<div class="clock-vis-insp-bar">
        ${clockVisData ? `<button type="button" class="chip-btn chip-btn-clock-vis${state.showClockVisibility ? ' active' : ''}" id="btn-insp-clock-vis">${state.showClockVisibility ? '시계탑 가시범위 끄기' : '시계탑 3면 가시범위 지도에 표시'}</button>` : ''}
        ${clockVisData ? `<button type="button" class="chip-btn" id="btn-insp-clock-vis-plan">위에서 전체 보기</button>` : ''}
        ${mainInteriorData ? `<button type="button" class="chip-btn chip-btn-clock-vis${isMainIntOn ? ' active' : ''}" id="btn-insp-main-int">${isMainIntOn ? '본관 내부 끄기' : '본관 1·2층 내부 보기'}</button>` : ''}
      </div>`
    : (b.id === 'charity_ward_sw_1916' && isMedSchoolInteriorContext())
      ? `<div class="clock-vis-insp-bar">
          <button type="button" class="chip-btn chip-btn-clock-vis${isMedIntOn ? ' active' : ''}" id="btn-insp-med-school-int">${isMedIntOn ? '부속의학교 내부 끄기' : '부속의학교 1·2층 내부 보기'}</button>
        </div>`
      : '';
  const terrainYr = getTerrainYear(state.era);
  document.getElementById('inspector-body').innerHTML = `
    <div class="insp-title">${escapeHtml(b.name)}</div>
    <div class="detail-date">${yearParts.length ? `${yearParts.join(' · ')} · ` : ''}높이 ${b.height}m${b.levels ? ` · ${escapeHtml(b.levels)}층` : ''}</div>
    ${glbFailHtml}
    ${clockVisActionHtml}
    <div class="insp-eras">${eraLines}</div>
    ${demolishQuoteHtml ? `<details class="more"><summary>구병동 철거 경위</summary>${demolishQuoteHtml}</details>` : ''}
    <details class="more" open><summary>연도와 모양의 근거</summary>
      ${gradeHtml}
      ${ctxHint}
      <div class="insp-src">${modelSrcHtml}${modelMeta?.source && readableSource(modelMeta.source) === readableSource(b.source) ? '' : `출처: ${escapeHtml(readableSource(b.source || 'OSM / 실측 아카이브'))}`}</div>
    </details>
    <details class="more"><summary>크기와 땅 높이</summary>
      ${b.note ? `<div>${escapeHtml(b.note)}</div>` : ''}
      <div class="insp-grid">
        <div>현재 지형(${terrainYr}년): ${curTerrainY.toFixed(2)}m</div>
        <div>화면 배치 표고: ${placedBaseY.toFixed(2)}m${offTag}</div>
        <div>자료에 적힌 땅 높이: ${b.groundY.toFixed(2)}m</div>
        <div>건물 꼭대기 높이: ${(placedBaseY + b.height).toFixed(1)}m</div>
        <div>건축 면적: ${b.area}㎡</div>
      </div>
    </details>
    ${explorer ? explorer.relatedHtml(b.id) : ''}`;
  if (b.id === 'daehan_main' && isClockVisibilityContext()) {
    document.getElementById('btn-insp-clock-vis')?.addEventListener('click', () => {
      setClockVisibilityVisible(!state.showClockVisibility);
    });
    document.getElementById('btn-insp-clock-vis-plan')?.addEventListener('click', () => {
      flyToClockVisibilityOverview();
    });
    document.getElementById('btn-insp-main-int')?.addEventListener('click', () => {
      setMainInteriorVisible(!(state.showMainInterior && state.activeInteriorId !== 'charity_ward_sw_1916'));
    });
  } else if (b.id === 'charity_ward_sw_1916' && isMedSchoolInteriorContext()) {
    document.getElementById('btn-insp-med-school-int')?.addEventListener('click', () => {
      setMedSchoolInteriorVisible(!(state.showMainInterior && state.activeInteriorId === 'charity_ward_sw_1916'));
    });
  }

  if (fly) {
    // 그 건물이 나온 옛 사진이 있으면 사진을 찍은 쪽에서, 없으면 앞이 트인 긴 변 쪽에서 본다
    const withB = presetsData.filter((p) => (p.landmarks || []).some((l) => l.id === bid));
    const sameEra = withB.filter((p) => getPresetEra(p) === state.era);
    const cams = (sameEra.length ? sameEra : withB).map((p) => [p.camPos[0], p.camPos[2]]);
    const others = buildingsSys.meshItems.filter((m) => m.group.visible && m.b.id !== bid).map((m) => m.b);
    const vp = buildingViewpoint(b, others, cams);
    const eyeGround = Math.max(getWorldY(vp.position[0], vp.position[1]), getWorldY(vp.target[0], vp.target[1]));
    flyCamera(
      new THREE.Vector3(vp.position[0], eyeGround + vp.eyeAboveGround, vp.position[1]),
      new THREE.Vector3(vp.target[0], getWorldY(vp.target[0], vp.target[1]) + vp.targetAboveGround, vp.target[1])
    );
  }
  if (!quiet) {
    explorer?.visit('building', bid);
    explorer?.openDrawer('detail');
  }
  renderBuildingList();
  renderExcavationList();
}

function isBuildingListedInEra(b) {
  const yr = getTerrainYear(state.era);
  return isBuildingActiveInEra(b, state.era, yr) || Boolean(state.showGhost && wasDemolishedBeforeEra(b, state.era, yr));
}

// 고른 건물이 지금 시대에 없으면 그 건물이 있는 가장 가까운 시대로 옮긴 뒤 고른다.
// 지금 시대의 목록에서 고른 것(stay)은 철거된 건물이어도 옮기지 않고 그 자리를 보인다
function goToBuilding(bid, stay = false) {
  const b = buildingsData.find((x) => x.id === bid);
  if (!b) return;
  // 「철거된 건물 자리 보기」가 켜져 있어도, 그 건물이 서 있는 때가 아니면 서 있는 시대와 세부 시점으로 옮긴다
  const standing = () => isBuildingActiveInEra(b, state.era, getTerrainYear(state.era));
  if (!standing() && b.eras.length && !(stay && isBuildingListedInEra(b))) {
    clearPhotoOverlay(true, false);
    if (!b.eras.includes(state.era)) {
      const next = b.eras.reduce((best, e) => (Math.abs(e - state.era) < Math.abs(best - state.era) ? e : best), b.eras[0]);
      setEra(next);
    }
    if (!standing()) {
      for (const y of ({ 2: [1916, 1923, 1925], 3: [1928, 1936, 1945] })[state.era] || []) {
        setEraSubYear(y);
        if (standing()) break;
      }
    }
    toast(`이 건물이 있는 ${state.era}기로 옮겼습니다.`);
  }
  selectBuilding(bid, true);
}

// 이야기·기록에 이어진 건물들이 한눈에 들어오게 옮긴다. 건물이 확인된 자료만 그 건물에 테두리를 두른다.
// 인물 칸도 이 함수로 옮긴다(personId 와 그 사람이 나오는 건물을 넘긴다).
function focusContent(c) {
  state.selectedExcavationId = null;
  state.selectedInscriptionId = null;
  state.selectedContentId = c.personId ? null : c.id;
  state.selectedPersonId = c.personId || null;
  const linked = c.buildings.map((id) => buildingsData.find((x) => x.id === id)).filter(Boolean);
  const now = linked.filter((b) => isBuildingListedInEra(b));
  const targets = now.length ? now : linked;
  state.selectedId = c.precision === 'building_exact' && now.length ? now[0].id : null;
  resetInspectorHeader('이야기·기록');
  syncHighlightBox();
  syncExcavationVisibility();
  if (!targets.length) return;
  const xs = targets.map((b) => b.center[0]);
  const zs = targets.map((b) => b.center[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
  const cz = (Math.min(...zs) + Math.max(...zs)) / 2;
  const span = Math.max(90, Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs)) * 1.5);
  const gy = getWorldY(cx, cz);
  flyCamera(new THREE.Vector3(cx - span * 0.52, gy + span * 0.5, cz + span * 0.78), new THREE.Vector3(cx, gy + 5, cz), 38, 700);
}

// 표기·인장에 이어진 건물들이 한눈에 들어오게 옮긴다.
function focusInscription(item) {
  state.selectedExcavationId = null;
  state.selectedContentId = null;
  state.selectedPersonId = null;
  state.selectedInscriptionId = item.id;
  const linked = (item.buildings || []).map((id) => buildingsData.find((x) => x.id === id)).filter(Boolean);
  const now = linked.filter((b) => isBuildingListedInEra(b));
  const targets = now.length ? now : linked;
  state.selectedId = item.precision === 'building_exact' && now.length ? now[0].id : null;
  resetInspectorHeader('표기·인장');
  syncHighlightBox();
  syncExcavationVisibility();
  if (!targets.length) return;
  const xs = targets.map((b) => b.center[0]);
  const zs = targets.map((b) => b.center[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
  const cz = (Math.min(...zs) + Math.max(...zs)) / 2;
  const span = Math.max(90, Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...zs) - Math.min(...zs)) * 1.5);
  const gy = getWorldY(cx, cz);
  flyCamera(new THREE.Vector3(cx - span * 0.52, gy + span * 0.5, cz + span * 0.78), new THREE.Vector3(cx, gy + 5, cz), 38, 700);
}

function isMadeungsanContext() {
  return Number(state.era) === 0 || state.mapLayer === '1906_madeungsan';
}

function isMadeungsanOverlayActive() {
  return Boolean(isMadeungsanContext() && state.showMadeungsanLegend);
}

function renderMadeungsanLegendCard() {
  const grid = document.getElementById('madeungsan-legend-grid');
  if (!grid || !madeungsanData?.categories) return;
  grid.innerHTML = '';
  let addedPlaceDivider = false;
  for (const cat of madeungsanData.categories) {
    if (cat.group === 'place' && !addedPlaceDivider) {
      const sep = document.createElement('div');
      sep.className = 'madeungsan-legend-sep';
      sep.textContent = '원도 기재 인접 구역';
      grid.appendChild(sep);
      addedPlaceDivider = true;
    }
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'madeungsan-chip';
    btn.dataset.madCat = cat.key;
    const paren = cat.meaningKo ? `${cat.nameHanja}, ${cat.meaningKo}` : cat.nameHanja;
    btn.title = `${cat.nameKo}(${paren}): ${cat.note}`;
    const isOff = state.madeungsanHiddenCats.has(cat.key);
    btn.classList.toggle('off', isOff);
    const swatch = cat.key === 'road' ? [ROAD_SWATCH_BG, 'transparent'] : [cat.color, cat.stroke];
    btn.innerHTML = `<span class="madeungsan-swatch kind-${cat.kind}" style="background:${swatch[0]};border-color:${swatch[1]}"></span><span class="madeungsan-chip-text"><strong>${escapeHtml(cat.nameKo)}</strong><span class="madeungsan-chip-hanja">(${escapeHtml(paren)})</span></span>`;
    btn.addEventListener('click', () => {
      if (state.madeungsanHiddenCats.has(cat.key)) state.madeungsanHiddenCats.delete(cat.key);
      else state.madeungsanHiddenCats.add(cat.key);
      if (cat.key === 'road') {
        state.showRoads = !state.madeungsanHiddenCats.has('road');
        const chkR = document.getElementById('chk-roads');
        if (chkR) chkR.checked = state.showRoads;
        syncRoadsVisibility();
      }
      renderMadeungsanLegendCard();
      syncMadeungsanOverlayVisibility();
    });
    grid.appendChild(btn);
  }
}

function rebuildMadeungsanOverlay() {
  if (!madeungsanData || !scene) return;
  if (madeungsanSys?.group) {
    disposeObject3D(madeungsanSys.group);
    scene.remove(madeungsanSys.group);
  }
  if (madeungsanSys?.labelGroup) {
    disposeCss2DGroup(madeungsanSys.labelGroup);
    scene.remove(madeungsanSys.labelGroup);
  }
  const internalRoads1906 = (vectorsData?.roadsEra0 || []).filter(
    (r) => typeof r?.id === 'string' && r.id.startsWith('r06_') && r.id !== 'r06_tongnaedaero'
  );
  madeungsanSys = buildMadeungsanOverlay(madeungsanData, getWorldY, internalRoads1906);
  scene.add(madeungsanSys.group);
  scene.add(madeungsanSys.labelGroup);
  renderMadeungsanLegendCard();
  syncMadeungsanOverlayVisibility();
}

function syncMadeungsanOverlayVisibility() {
  const inCtx = isMadeungsanContext();
  const wrap = document.getElementById('chk-madeungsan-wrap');
  const card = document.getElementById('madeungsan-legend-card');
  const chk = document.getElementById('chk-madeungsan-legend');
  if (wrap) wrap.classList.toggle('hidden', !inCtx);
  if (card) card.classList.toggle('hidden', !inCtx);
  if (chk) chk.checked = Boolean(state.showMadeungsanLegend);
  if (!madeungsanSys) return;

  const hasPreset = Boolean(state.activePresetId);
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const showOverlay = isMadeungsanOverlayActive() && !inPhoto1P;
  madeungsanSys.group.visible = showOverlay;
  const showTags = showOverlay && state.showLabels && !state.photoOverlayActive && !hasPreset && !state.pnpActive;
  madeungsanSys.labelGroup.visible = showTags;

  const era0RoadsAlreadyDrawn = state.mapLayer === '1906_madeungsan' && state.showRoads;
  for (const [key, grp] of Object.entries(madeungsanSys.categoryGroups || {})) {
    if (key === 'road') {
      grp.visible = showOverlay && !state.madeungsanHiddenCats.has('road') && !era0RoadsAlreadyDrawn;
    } else {
      grp.visible = showOverlay && !state.madeungsanHiddenCats.has(key);
    }
  }
  for (const [key, list] of Object.entries(madeungsanSys.categoryLabels || {})) {
    const catOn = showTags && !state.madeungsanHiddenCats.has(key);
    // 글자가 같은 이름표는 하나만 세운다(나머지는 색과 「지도 설정」의 색 안내로 안다)
    const seen = new Set();
    for (const obj of list) {
      const text = obj.element?.textContent || '';
      const vis = catOn && !seen.has(text);
      seen.add(text);
      obj.visible = vis;
      if (obj.element) obj.element.style.display = vis ? 'block' : 'none';
    }
  }
  // Keep era0 stream sub-layer synced with madeungsan overlay
  const era0Grp = mapRoadGroups['era0'];
  if (era0Grp?.userData?.streamSubGroup) {
    era0Grp.userData.streamSubGroup.visible = !showOverlay;
  }
}

function isClockVisibilityContext() {
  return Number(state.era) === 1 || state.mapLayer === '1908_blueprint';
}

function isClockVisibilityActive() {
  return Boolean(clockVisData && isClockVisibilityContext() && state.showClockVisibility);
}

function renderClockVisibilityCard() {
  if (!clockVisData) return;
  const titleEl = document.getElementById('clock-vis-title');
  const subEl = document.getElementById('clock-vis-sub');
  if (titleEl) titleEl.textContent = clockVisData.title || '1기(1908) 시계탑 3면 가시범위';
  if (subEl) subEl.textContent = clockVisData.subtitle || '';

  const listEl = document.getElementById('clock-vis-zones');
  if (listEl) {
    listEl.innerHTML = '';
    for (const z of (clockVisData.zones || [])) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'clock-vis-zone-btn';
      btn.dataset.clockZone = z.key;
      const isOff = state.clockVisHiddenZones.has(z.key);
      btn.classList.toggle('off', isOff);
      btn.setAttribute('aria-pressed', String(!isOff));
      btn.title = `${z.label} — ${z.note} (클릭 시 개별 켜기/끄기)`;

      let swatchClass = 'clock-vis-swatch';
      let swatchStyle = `background:${z.color};`;
      if (z.key === 'read') {
        swatchClass += ' split-read';
        swatchStyle = '';
      } else if (z.key === 'north') {
        swatchClass += ' hatch-north';
        swatchStyle = '';
      } else if (z.key === 'occ') {
        swatchClass += ' hatch-occ';
        swatchStyle = '';
      } else if (z.key === 'theo') {
        swatchStyle = 'background:rgba(115, 152, 192, 0.36);border-color:rgba(148, 178, 212, 0.72);';
      }

      btn.innerHTML = `
        <span class="${swatchClass}"${swatchStyle ? ` style="${swatchStyle}"` : ''} aria-hidden="true"></span>
        <span class="clock-vis-zone-body">
          <span class="clock-vis-zone-top">
            <span class="clock-vis-zone-name">${escapeHtml(z.label)}</span>
            <span class="clock-vis-zone-stat">${Number(z.ha).toFixed(2)} ha (${Number(z.pct).toFixed(1)}%)</span>
          </span>
          <span class="clock-vis-zone-meta">
            <span>${escapeHtml(z.range)}</span>
            <span class="clock-vis-basis">${escapeHtml(z.basis)}</span>
          </span>
        </span>
      `;
      btn.addEventListener('click', () => {
        if (state.clockVisHiddenZones.has(z.key)) state.clockVisHiddenZones.delete(z.key);
        else state.clockVisHiddenZones.add(z.key);
        clockVisSys?.updateZones(state.clockVisHiddenZones);
        renderClockVisibilityCard();
      });
      listEl.appendChild(btn);
    }
  }

  const notesEl = document.getElementById('clock-vis-notes');
  if (notesEl) {
    const aItems = (clockVisData.assumptions || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('');
    const sItems = (clockVisData.sources || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('');
    notesEl.innerHTML = `<h4>계산 조건 및 한계</h4><ul>${aItems}</ul><h4>원자료 출처</h4><ul>${sItems}</ul>`;
  }

  const sensEl = document.getElementById('clock-vis-sens');
  if (sensEl && Array.isArray(clockVisData.sensitivity)) {
    const rows = clockVisData.sensitivity.map((r) => `
      <tr>
        <td>${escapeHtml(r.label)}<div style="color:var(--ivory-dim);font-size:9.5px;">${escapeHtml(r.note)}</div></td>
        <td class="num">${Number(r.readHa).toFixed(2)} ha</td>
        <td class="num">${Number(r.cum10Ha).toFixed(2)} ha</td>
      </tr>
    `).join('');
    sensEl.innerHTML = `
      <table>
        <thead><tr><th>조건</th><th style="text-align:right">시각 판독</th><th style="text-align:right">10′ 누적</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    `;
  }
}

function rebuildClockVisibilityOverlay() {
  if (!clockVisData || !scene || !terrainGeom) return;
  if (clockVisSys) {
    scene.remove(clockVisSys.root);
    clockVisSys.dispose();
    clockVisSys = null;
  }
  clockVisSys = buildClockVisibilitySystem(clockVisData, terrainGeom, getWorldY);
  if (!clockVisSys) return;
  clockVisSys.setOpacity(state.clockVisOpacity);
  if (state.clockVisHiddenZones.size > 0) {
    clockVisSys.updateZones(state.clockVisHiddenZones);
  }
  scene.add(clockVisSys.root);
  renderClockVisibilityCard();
  syncClockVisibility();
}

function syncClockVisibility() {
  const inCtx = isClockVisibilityContext() && Boolean(clockVisData);
  const wrap = document.getElementById('chk-clock-vis-wrap');
  const chk = document.getElementById('chk-clock-vis');
  const card = document.getElementById('clock-vis-card');
  const rng = document.getElementById('rng-clock-vis-alpha');
  const val = document.getElementById('val-clock-vis-alpha');
  const chkRings = document.getElementById('chk-clock-vis-rings');
  if (wrap) wrap.classList.toggle('hidden', !inCtx);
  if (chk) chk.checked = Boolean(state.showClockVisibility);
  if (rng) rng.value = String(state.clockVisOpacity);
  if (val) val.textContent = `${Math.round(state.clockVisOpacity * 100)}%`;
  if (chkRings) chkRings.checked = Boolean(state.showClockVisRings);

  const hasPreset = Boolean(state.activePresetId);
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const showLayer = Boolean(inCtx && state.showClockVisibility && !inPhoto1P);
  const showCard = Boolean(showLayer && !state.photoOverlayActive && !hasPreset && !state.pnpActive);
  const showRingLabels = Boolean(showLayer && state.showClockVisRings && !state.photoOverlayActive && !hasPreset && !state.pnpActive);
  if (card) card.classList.toggle('hidden', !showCard);

  if (clockVisSys) {
    clockVisSys.setVisibility(showLayer, state.showClockVisRings, showRingLabels);
  }

  const inspBtn = document.getElementById('btn-insp-clock-vis');
  if (inspBtn) {
    inspBtn.classList.toggle('active', Boolean(state.showClockVisibility));
    inspBtn.textContent = state.showClockVisibility ? '시계탑 가시범위 끄기' : '시계탑 3면 가시범위 지도에 표시';
  }
}

function setClockVisibilityVisible(on) {
  state.showClockVisibility = Boolean(on);
  if (state.showClockVisibility) {
    if (state.showMainInterior) {
      state.showMainInterior = false;
      state.activeInteriorId = null;
    }
    if (!isClockVisibilityContext()) setEra(1);
  }
  syncClockVisibility();
  syncMainInterior();
  updateEraVisibility();
  explorer?.renderSummary?.();
}

function isMainInteriorContext() {
  return Number(state.era) === 1 || state.mapLayer === '1908_blueprint';
}

function isMedSchoolInteriorContext() {
  if (!medSchoolInteriorData) return false;
  const e = Number(state.era);
  if (e === 1 || state.mapLayer === '1908_blueprint') return true;
  if (e === 2) {
    const yr = getTerrainYear(2);
    return !Number.isFinite(yr) || yr <= (medSchoolInteriorData.maxYear ?? 1922);
  }
  return false;
}

function getActiveInteriorId() {
  if (!state.showMainInterior) return null;
  if (state.activeInteriorId === 'charity_ward_sw_1916') {
    return isMedSchoolInteriorContext() ? 'charity_ward_sw_1916' : null;
  }
  return (mainInteriorData && isMainInteriorContext()) ? 'daehan_main' : null;
}

function getInteriorDataById(id) {
  return id === 'charity_ward_sw_1916' ? medSchoolInteriorData : mainInteriorData;
}

function getInteriorSysById(id) {
  return id === 'charity_ward_sw_1916' ? medSchoolInteriorSys : mainInteriorSys;
}

function getHiddenLabelsForInterior(id) {
  const d = getInteriorDataById(id);
  if (Array.isArray(d?.hideLabels) && d.hideLabels.length) return new Set(d.hideLabels);
  return new Set(['daehan_main', 'daehan_main_side_ramps_1908']);
}

function isMainInteriorActive() {
  return Boolean(getActiveInteriorId());
}

function renderMainInteriorDetail(room) {
  const detailEl = document.getElementById('main-int-detail');
  if (!detailEl) return;
  const activeId = state.activeInteriorId === 'charity_ward_sw_1916' ? 'charity_ward_sw_1916' : 'daehan_main';
  const curData = getInteriorDataById(activeId);
  const yearTxt = activeId === 'charity_ward_sw_1916' ? '1909년' : '1908년';
  if (!room) {
    detailEl.textContent = `3D 방 바닥이나 아래 목록을 누르면 ${yearTxt} 방 이름·바닥 재료·쓰임이 나옵니다.`;
    return;
  }
  const catLabel = curData?.categories?.[room.category]?.label || '';
  const hanjaSuffix = room.nameHanja ? `(${escapeHtml(room.nameHanja)})` : '';
  const photoLabel = activeId === 'charity_ward_sw_1916' ? '당시 도판' : '1908 사진';
  const photoLine = room.photoRef ? `<br/>${photoLabel}: ${escapeHtml(room.photoRef)}` : '';
  const cmpLabel = activeId === 'charity_ward_sw_1916' ? '변천' : '2002년 실측';
  detailEl.innerHTML = `
    <div class="main-int-detail-head">
      <span class="main-int-detail-name">${escapeHtml(room.floor)}층 · ${escapeHtml(room.nameKo)}${hanjaSuffix}</span>
      <span class="main-int-detail-meta">${Number(room.areaM2).toFixed(1)}㎡ · ${escapeHtml(room.finishKo)}</span>
    </div>
    <div>${escapeHtml(room.role1908)}</div>
    <div class="main-int-detail-cmp">구분: ${escapeHtml(catLabel)} · ${cmpLabel}: ${escapeHtml(room.room2002)}<br/>근거: ${escapeHtml(room.basis)}${photoLine}</div>
  `;
}

function renderMainInteriorCard() {
  const activeId = state.activeInteriorId === 'charity_ward_sw_1916' ? 'charity_ward_sw_1916' : 'daehan_main';
  const curData = getInteriorDataById(activeId);
  const curSys = getInteriorSysById(activeId);
  if (!curData) return;
  const titleEl = document.getElementById('main-int-title');
  const subEl = document.getElementById('main-int-sub');
  if (titleEl) titleEl.textContent = curData.title || '1기(1908) 대한의원 본관 1·2층 내부';
  if (subEl) subEl.textContent = curData.subtitle || '';

  const tabLabels = curData.floorTabLabels || { '1f': '1층 (진료·외래)', '2f': '2층 (원장·교실)', 'split': '1·2층 분해' };
  document.querySelectorAll('#main-int-floors .main-int-tab').forEach((btn) => {
    const m = btn.dataset.intMode;
    if (tabLabels[m]) btn.textContent = tabLabels[m];
    const active = m === state.mainInteriorMode;
    btn.classList.toggle('active', active);
    btn.setAttribute('aria-selected', String(active));
  });

  const roomsEl = document.getElementById('main-int-rooms');
  if (roomsEl) {
    roomsEl.innerHTML = '';
    const activeFloors = state.mainInteriorMode === '1f'
      ? [1]
      : state.mainInteriorMode === '2f'
        ? [2]
        : [1, 2];
    const ZONE_KO = { south: '남측 전면', core: '중앙 현관·복도·계단', north: '북측 후면' };
    for (const flNum of activeFloors) {
      const fl = curData.floors.find((f) => f.floor === flNum);
      if (!fl) continue;
      for (const zKey of ['south', 'core', 'north']) {
        const zRooms = fl.rooms.filter((r) => r.zone === zKey);
        if (!zRooms.length) continue;
        const hdr = document.createElement('div');
        hdr.className = 'main-int-zone-hdr';
        hdr.textContent = `${flNum}층 · ${ZONE_KO[zKey] || zKey}`;
        roomsEl.appendChild(hdr);
        for (const r of zRooms) {
          const btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'main-int-room-btn';
          btn.dataset.intRoom = r.id;
          btn.classList.toggle('active', state.selectedMainIntRoomId === r.id);
          const color = curData.categories?.[r.category]?.color || '#d49a52';
          const hanjaSpan = r.nameHanja ? ` <span class="main-int-room-hanja">${escapeHtml(r.nameHanja)}</span>` : '';
          btn.innerHTML = `
            <span class="main-int-room-left">
              <span class="main-int-dot" style="background:${color};"></span>
              <span>${escapeHtml(r.nameKo)}${hanjaSpan}</span>
            </span>
            <span class="main-int-room-right">${Number(r.areaM2).toFixed(1)}㎡</span>
          `;
          btn.addEventListener('click', () => selectMainInteriorRoom(r.id, true));
          roomsEl.appendChild(btn);
        }
      }
    }
  }

  const selRoom = state.selectedMainIntRoomId ? curSys?.getRoom(state.selectedMainIntRoomId) : null;
  renderMainInteriorDetail(selRoom);

  const notesEl = document.getElementById('main-int-notes');
  if (notesEl) {
    const nItems = (curData.notes || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('');
    const sItems = (curData.sources || []).map((t) => `<li>${escapeHtml(t)}</li>`).join('');
    const hdrTxt = activeId === 'charity_ward_sw_1916' ? '복원 기준 및 원도·도판 근거' : '복원 기준 및 1908·2002 차이';
    notesEl.innerHTML = `<h4>${hdrTxt}</h4><ul>${nItems}</ul><h4>원자료 출처</h4><ul>${sItems}</ul>`;
  }
}

function rebuildMainInterior() {
  if (!scene) return;
  if (mainInteriorSys) {
    scene.remove(mainInteriorSys.root);
    mainInteriorSys.dispose();
    mainInteriorSys = null;
  }
  if (medSchoolInteriorSys) {
    scene.remove(medSchoolInteriorSys.root);
    medSchoolInteriorSys.dispose();
    medSchoolInteriorSys = null;
  }
  if (mainInteriorData) {
    const gy = getWorldY(0, 0);
    mainInteriorSys = buildMainInteriorSystem(mainInteriorData, gy, (rid) => {
      selectMainInteriorRoom(rid, false);
    });
    if (mainInteriorSys) scene.add(mainInteriorSys.root);
  }
  if (medSchoolInteriorData) {
    const tf = medSchoolInteriorData.transform || {};
    const gyMed = getWorldY(tf.originX ?? -123.89, tf.originZ ?? 79.81);
    medSchoolInteriorSys = buildMainInteriorSystem(medSchoolInteriorData, gyMed, (rid) => {
      selectMainInteriorRoom(rid, false);
    });
    if (medSchoolInteriorSys) scene.add(medSchoolInteriorSys.root);
  }
  renderMainInteriorCard();
  syncMainInterior();
}

// 2층 절개 보기에서는 실물 GLB의 1층 외벽·기단·정면 포치를 그대로 남겨 외관과 절개 사이 재질 이질감을 없앤다.
const _main2FClipPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 58.31);
const _medSchool2FClipPlane = new THREE.Plane(new THREE.Vector3(0, -1, 0), 48.74);
function setNodeClipPlanes(node, planes) {
  if (!node) return;
  node.traverse((ch) => {
    if (!ch.isMesh || !ch.material) return;
    if (!ch.userData._mainClipMatsCloned) {
      ch.material = Array.isArray(ch.material)
        ? ch.material.map((m) => m.clone())
        : ch.material.clone();
      ch.userData._mainClipMatsCloned = true;
    }
    const mats = Array.isArray(ch.material) ? ch.material : [ch.material];
    for (const m of mats) {
      m.clippingPlanes = planes;
      m.clipShadows = planes.length > 0;
    }
  });
}

function syncMedSchoolExteriorForInterior(item, active, hideForInterior) {
  if (!hideForInterior) {
    item.group.visible = active;
    setNodeClipPlanes(item.wallMesh, []);
    return false;
  }
  if (state.mainInteriorMode === '2f' && item.wallMesh) {
    item.group.visible = active;
    const tf = medSchoolInteriorData?.transform || {};
    const fallbackY = getWorldY(tf.originX ?? -123.89, tf.originZ ?? 79.81) + (tf.offsetY ?? 0.50);
    const baseY = Number.isFinite(item.wallMesh.position?.y) ? item.wallMesh.position.y : fallbackY;
    _medSchool2FClipPlane.constant = baseY + (medSchoolInteriorData?.clip2FY ?? 5.15);
    setNodeClipPlanes(item.wallMesh, [_medSchool2FClipPlane]);
    return true;
  }
  item.group.visible = false;
  setNodeClipPlanes(item.wallMesh, []);
  return false;
}

function syncDaehanMainExteriorForInterior(item, active, hideMainForInterior) {
  const nPlinth = item.group.getObjectByName('Daehan_01_Plinth_Foundation');
  const nWalls = item.group.getObjectByName('Daehan_02_Main_Walls_Windows');
  const nPorte = item.group.getObjectByName('Daehan_03_Porte_Cochere');
  const nRoofs = item.group.getObjectByName('Daehan_04_Roofs_Ventilators');
  const nTower = item.group.getObjectByName('Daehan_05_Clock_Tower');

  if (!hideMainForInterior) {
    item.group.visible = active;
    for (const n of [nPlinth, nWalls, nPorte, nRoofs, nTower]) {
      if (n) n.visible = true;
    }
    setNodeClipPlanes(nWalls, []);
    return false;
  }

  if (state.mainInteriorMode === '2f' && nWalls) {
    item.group.visible = active;
    if (nPlinth) nPlinth.visible = true;
    nWalls.visible = true;
    if (nPorte) nPorte.visible = true;
    if (nRoofs) nRoofs.visible = false;
    if (nTower) nTower.visible = false;
    const baseY = Number.isFinite(item.wallMesh?.position?.y) ? item.wallMesh.position.y : getWorldY(0, 0);
    _main2FClipPlane.constant = baseY + 6.06;
    setNodeClipPlanes(nWalls, [_main2FClipPlane]);
    return true;
  }

  // 1층 절개 및 1·2층 분해 보기에서는 외관 GLB 숨김
  item.group.visible = false;
  for (const n of [nPlinth, nWalls, nPorte, nRoofs, nTower]) {
    if (n) n.visible = true;
  }
  setNodeClipPlanes(nWalls, []);
  return false;
}

function syncMainInterior() {
  const inMainCtx = isMainInteriorContext() && Boolean(mainInteriorData);
  const wrap = document.getElementById('chk-main-interior-wrap');
  const chk = document.getElementById('chk-main-interior');
  const card = document.getElementById('main-interior-card');
  const chkLbl = document.getElementById('chk-main-int-labels');
  const chkFurn = document.getElementById('chk-main-int-furniture');
  if (wrap) wrap.classList.toggle('hidden', !inMainCtx);
  const isMainOn = Boolean(state.showMainInterior && state.activeInteriorId !== 'charity_ward_sw_1916');
  const isMedOn = Boolean(state.showMainInterior && state.activeInteriorId === 'charity_ward_sw_1916');
  if (chk) chk.checked = isMainOn;
  if (chkLbl) chkLbl.checked = Boolean(state.showMainIntLabels);
  if (chkFurn) chkFurn.checked = Boolean(state.showMainIntFurniture);

  const hasPreset = Boolean(state.activePresetId);
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const activeId = (!inPhoto1P && !hasPreset && !state.pnpActive) ? getActiveInteriorId() : null;
  const showCard = Boolean(activeId && !state.photoOverlayActive);
  if (card) card.classList.toggle('hidden', !showCard);

  if (mainInteriorSys) {
    const showMain = activeId === 'daehan_main';
    mainInteriorSys.setState({
      show: showMain,
      mode: state.mainInteriorMode,
      labels: Boolean(state.showMainIntLabels && showCard && showMain),
      furniture: Boolean(state.showMainIntFurniture),
    });
    mainInteriorSys.setSelectedRoom(showMain ? state.selectedMainIntRoomId : null);
  }
  if (medSchoolInteriorSys) {
    const showMed = activeId === 'charity_ward_sw_1916';
    medSchoolInteriorSys.setState({
      show: showMed,
      mode: state.mainInteriorMode,
      labels: Boolean(state.showMainIntLabels && showCard && showMed),
      furniture: Boolean(state.showMainIntFurniture),
    });
    medSchoolInteriorSys.setSelectedRoom(showMed ? state.selectedMainIntRoomId : null);
  }
  if (!activeId && renderer?.domElement) {
    renderer.domElement.style.cursor = '';
  }

  const inspBtn = document.getElementById('btn-insp-main-int');
  if (inspBtn) {
    inspBtn.classList.toggle('active', isMainOn);
    inspBtn.textContent = isMainOn ? '본관 내부 끄기' : '본관 1·2층 내부 보기';
  }
  const inspMedBtn = document.getElementById('btn-insp-med-school-int');
  if (inspMedBtn) {
    inspMedBtn.classList.toggle('active', isMedOn);
    inspMedBtn.textContent = isMedOn ? '부속의학교 내부 끄기' : '부속의학교 1·2층 내부 보기';
  }
}

function flyToMainInteriorView(kind = 'iso') {
  clearPhotoOverlay(true);
  const activeId = state.activeInteriorId === 'charity_ward_sw_1916' ? 'charity_ward_sw_1916' : 'daehan_main';
  if (activeId === 'charity_ward_sw_1916' && medSchoolInteriorData) {
    const tf = medSchoolInteriorData.transform || {};
    const ox = tf.originX ?? -123.89;
    const oz = tf.originZ ?? 79.81;
    const gy = getWorldY(ox, oz) + (tf.offsetY ?? 0.50);
    const rot = tf.rotationY ?? 0.2806;
    const c = Math.cos(rot), s = Math.sin(rot);
    const toWorld = (lx, ly, lz) => new THREE.Vector3(ox + lx * c + lz * s, gy + ly, oz - lx * s + lz * c);
    const yLift = state.mainInteriorMode === 'split' ? 6.2 : state.mainInteriorMode === '2f' ? 5.8 : 2.1;
    if (kind === 'plan') {
      const h = state.mainInteriorMode === 'split' ? 102 : 84;
      flyCamera(toWorld(-7.0, h, 3.0), toWorld(-7.0, yLift, 0.0), 38, 650);
    } else {
      const dist = state.mainInteriorMode === 'split' ? 1.24 : 1.0;
      flyCamera(toWorld(-18 * dist, 38 * dist, 52 * dist), toWorld(-5.5, yLift, 0.0), 35, 680);
    }
    return;
  }
  const gy = getWorldY(0, 0);
  const yLift = state.mainInteriorMode === 'split' ? 7.0 : state.mainInteriorMode === '2f' ? 6.5 : 2.2;
  if (kind === 'plan') {
    const h = state.mainInteriorMode === 'split' ? 88 : 70;
    flyCamera(
      new THREE.Vector3(-4.5, gy + h, -2.5),
      new THREE.Vector3(-4.5, gy + yLift, -4.65),
      38,
      650
    );
  } else {
    const dist = state.mainInteriorMode === 'split' ? 1.25 : 1.0;
    flyCamera(
      new THREE.Vector3(-22 * dist, gy + 34 * dist, 36 * dist),
      new THREE.Vector3(0.9, gy + yLift, -4.65),
      35,
      680
    );
  }
}

function setInteriorBuildingVisible(buildingId, on, fly = true) {
  const turningOn = Boolean(on);
  state.showMainInterior = turningOn;
  state.activeInteriorId = turningOn ? buildingId : null;
  state.selectedMainIntRoomId = null;
  if (turningOn) {
    if (state.showClockVisibility) state.showClockVisibility = false;
    if (buildingId === 'daehan_main' && !isMainInteriorContext()) setEra(1);
    else if (buildingId === 'charity_ward_sw_1916' && !isMedSchoolInteriorContext()) setEra(1);
    clearSelection(true);
    renderMainInteriorCard();
  }
  syncMainInterior();
  syncClockVisibility();
  updateEraVisibility();
  explorer?.renderSummary?.();
  if (turningOn && fly) {
    flyToMainInteriorView('iso');
  }
}

function setMainInteriorVisible(on, fly = true) {
  setInteriorBuildingVisible('daehan_main', on, fly);
}

function setMedSchoolInteriorVisible(on, fly = true) {
  setInteriorBuildingVisible('charity_ward_sw_1916', on, fly);
}

function setMainInteriorMode(mode) {
  if (mode !== '1f' && mode !== '2f' && mode !== 'split') return;
  state.mainInteriorMode = mode;
  const curSys = getInteriorSysById(getActiveInteriorId());
  if (state.selectedMainIntRoomId && curSys) {
    const r = curSys.getRoom(state.selectedMainIntRoomId);
    if (r && ((mode === '1f' && r.floor !== 1) || (mode === '2f' && r.floor !== 2))) {
      state.selectedMainIntRoomId = null;
    }
  }
  renderMainInteriorCard();
  syncMainInterior();
  updateEraVisibility();
}

function selectMainInteriorRoom(rid, fly = false) {
  const activeId = getActiveInteriorId();
  const curSys = getInteriorSysById(activeId);
  if (!curSys) return;
  const r = curSys.getRoom(rid);
  if (!r) return;
  state.selectedMainIntRoomId = rid;
  if (state.mainInteriorMode === '1f' && r.floor === 2) state.mainInteriorMode = '2f';
  else if (state.mainInteriorMode === '2f' && r.floor === 1) state.mainInteriorMode = '1f';
  curSys.setSelectedRoom(rid);
  renderMainInteriorCard();
  if (fly) {
    const pt = curSys.getRoomWorldCenter(rid);
    if (pt) {
      flyCamera(
        new THREE.Vector3(pt.x - 10, pt.y + 18, pt.z + 18),
        new THREE.Vector3(pt.x, pt.y, pt.z),
        34,
        550
      );
    }
  }
}

function flyToClockVisibilityOverview() {
  clearPhotoOverlay(true);
  if (!isClockVisibilityContext()) {
    setEra(1);
  }
  if (!state.showClockVisibility) {
    setClockVisibilityVisible(true);
  }
  const cx = 100;
  const cz = 0;
  const gy = getWorldY(cx, cz);
  flyCamera(
    new THREE.Vector3(cx, gy + 1500, cz + 48),
    new THREE.Vector3(cx, gy + 2, cz),
    42,
    700
  );
}

function rebuildExcavation() {
  if (!excavationData || !scene) return;
  if (excavationSys?.root) {
    disposeCss2DGroup(excavationSys.root);
    disposeObject3D(excavationSys.root);
    scene.remove(excavationSys.root);
  }
  excavationSys = buildExcavationSystem(excavationData, getWorldY, (zid) => {
    selectExcavationZone(zid, true);
  });
  scene.add(excavationSys.root);
  syncExcavationVisibility();
}

function updateExcavationBadgeBounds() {
  if (!excavationSys || !camera) return;
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const baseShow = Boolean(state.showExcavation && state.showExcavationBadges && !inPhoto1P && !state.pnpActive);
  if (!baseShow) {
    for (const it of excavationSys.items) {
      it.badgeObjs.forEach((bo, i) => {
        bo.visible = false;
        if (it.badgeEls[i]) it.badgeEls[i].style.display = 'none';
      });
    }
    return;
  }
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const { leftMin, rightMax } = getSafeCenterHorizontalBounds(vw);
  const topbarRect = document.querySelector('.topbar')?.getBoundingClientRect();
  let topMin = topbarRect ? Math.ceil(topbarRect.bottom + 4) : 82;
  for (const e of [2, 3]) {
    const subBar = document.getElementById(`era${e}-sub-bar`);
    if (subBar && !subBar.classList.contains('hidden')) {
      const sbRect = subBar.getBoundingClientRect();
      if (sbRect.bottom + 4 > topMin) topMin = Math.ceil(sbRect.bottom + 4);
    }
  }
  const bottomMax = vh - 42;

  for (const it of excavationSys.items) {
    const matched = it.group.visible;
    it.badgeObjs.forEach((bo, i) => {
      const el = it.badgeEls[i];
      if (!matched) {
        bo.visible = false;
        if (el) el.style.display = 'none';
        return;
      }
      bo.getWorldPosition(_pinWorldV);
      _pinWorldV.project(camera);
      if (_pinWorldV.z < -1.0 || _pinWorldV.z > 1.0) {
        bo.visible = false;
        if (el) el.style.display = 'none';
        return;
      }
      const sx = (_pinWorldV.x * 0.5 + 0.5) * vw;
      const sy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
      const inBounds = sx - 14 >= leftMin && sx + 14 <= rightMax && sy - 14 >= topMin && sy + 14 <= bottomMax;
      bo.visible = inBounds;
      if (el) el.style.display = inBounds ? 'flex' : 'none';
    });
  }
}

function syncExcavationVisibility() {
  const btnTop = document.getElementById('btn-toggle-excavation');
  if (btnTop) {
    btnTop.classList.toggle('active', Boolean(state.showExcavation));
    btnTop.textContent = state.showExcavation ? '발굴 구역 표시 끄기' : '발굴 구역을 지도에 표시';
  }
  const chkMain = document.getElementById('chk-excavation');
  if (chkMain) chkMain.checked = Boolean(state.showExcavation);
  const chkBadges = document.getElementById('chk-excavation-badges');
  if (chkBadges) chkBadges.checked = Boolean(state.showExcavationBadges);

  if (!excavationSys) return;
  const inPhoto1P = state.photoOverlayActive && state.photoViewMode === 'first_person';
  const layerVis = Boolean(state.showExcavation && !inPhoto1P);
  excavationSys.root.visible = layerVis;

  for (const it of excavationSys.items) {
    const matched = layerVis && matchesExcavationFilter(it.zone, state.excavationFilter);
    it.group.visible = matched;
    const isSel = matched && state.selectedExcavationId === it.zone.id;
    it.fillMat.opacity = isSel ? 0.56 : 0.34;
    it.subFillMats.forEach((m) => { m.opacity = isSel ? 0.80 : 0.62; });
    it.highlightMeshes.forEach((m) => { m.visible = isSel; });
    it.badgeEls.forEach((el) => { el.classList.toggle('selected', isSel); });
  }
  updateExcavationBadgeBounds();
}

function setExcavationVisible(flag) {
  state.showExcavation = Boolean(flag);
  if (!state.showExcavation && state.selectedExcavationId) {
    clearSelection(true);
  }
  updateEraVisibility();
}

function setExcavationFilter(filterKey) {
  state.excavationFilter = filterKey || 'all';
  document.querySelectorAll('.exc-filter-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.excFilter === state.excavationFilter);
  });
  if (state.selectedExcavationId && excavationData?.zones) {
    const cur = excavationData.zones.find((z) => z.id === state.selectedExcavationId);
    if (cur && !matchesExcavationFilter(cur, state.excavationFilter)) {
      clearSelection(true);
    }
  }
  syncExcavationVisibility();
  renderExcavationList();
}

function setLeftIndexTab(tab) {
  state.leftIndexTab = ['all', 'buildings', 'contents', 'inscriptions', 'photos', 'excavation'].includes(tab) ? tab : 'all';
  explorer?.onTab(state.leftIndexTab);
}

function renderExcavationList() {
  const listEl = document.getElementById('excavation-list');
  if (!listEl || !excavationData?.zones) return;
  const zones = excavationData.zones;
  const counts = {
    all: zones.length,
    heritage: zones.filter((z) => z.kind === 'heritage').length,
    salvage: zones.filter((z) => z.kind === 'salvage').length,
    pdf: zones.filter((z) => Boolean(z.pdf)).length,
    early: zones.filter((z) => z.eraGroup === 'early').length,
    recent: zones.filter((z) => z.eraGroup === 'recent').length,
  };
  const labelMap = {
    all: `전체 (${counts.all})`,
    heritage: `사적정비 (${counts.heritage})`,
    salvage: `구제발굴 (${counts.salvage})`,
    pdf: `보고서 원문 있음 (${counts.pdf})`,
    early: `04～14 (${counts.early})`,
    recent: `15～25 (${counts.recent})`,
  };
  document.querySelectorAll('.exc-filter-btn').forEach((btn) => {
    const fk = btn.dataset.excFilter;
    if (labelMap[fk]) btn.textContent = labelMap[fk];
    btn.classList.toggle('active', fk === state.excavationFilter);
  });

  const found = explorer ? new Set(explorer.findZones().map((z) => z.id)) : null;
  const filtered = zones.filter((z) => matchesExcavationFilter(z, state.excavationFilter) && (!found || found.has(z.id)));
  if (state.leftIndexTab === 'excavation') {
    const pill = document.getElementById('bldg-count-pill');
    if (pill) {
      pill.textContent = filtered.length === zones.length
        ? `${zones.length}구역`
        : `${filtered.length}/${zones.length}구역`;
    }
  }

  listEl.innerHTML = filtered.map((z) => `
    <button type="button" class="exc-item ${z.id === state.selectedExcavationId ? 'selected' : ''}" data-zid="${escapeHtml(z.id)}">
      <span class="exc-num-dot" style="background:${escapeHtml(z.color)}">${z.num}</span>
      <span class="exc-item-body">
        <div class="exc-item-title">${escapeHtml(z.yearLabel)} · ${escapeHtml(z.title)}</div>
        <div class="exc-item-meta">${escapeHtml(z.org)} · ${escapeHtml(z.area)}</div>
      </span>
      <span class="exc-pdf-tag ${z.pdf ? '' : 'no'}">${z.pdf ? '보고서 원문 있음' : '요약만 있음'}</span>
    </button>
  `).join('');

  listEl.querySelectorAll('.exc-item').forEach((el) => {
    el.addEventListener('click', () => selectExcavationZone(el.dataset.zid, true));
  });
}

// 보고서 원문 PDF는 저장소에 넣지 않고 구글 드라이브에 둔다. 링크는 data/download_links.json의 url 칸에서 읽고,
// url이 비어 있으면 파일 이름과 크기만 보인다(링크를 지어 넣지 않는다).
function renderReportFileRows(pdfFiles) {
  if (!Array.isArray(pdfFiles) || pdfFiles.length === 0) return '';
  const table = downloadLinksData?.files || {};
  const items = pdfFiles.map((key) => {
    const info = table[key] || {};
    // 단추에는 파일 이름이 아니라 보고서의 이름을 적는다(목록에 title 이 있으면 그것, 없으면 「보고서 PDF」)
    const name = info.title || 'PDF 열기';
    const size = Number.isFinite(info.bytes) ? ` (${(info.bytes / 1048576).toFixed(0)}MB)` : '';
    const url = typeof info.url === 'string' && /^https?:\/\//i.test(info.url) ? info.url : '';
    if (url) {
      return `<a href="${escapeHtml(url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(name)}</a>${escapeHtml(size)}`;
    }
    return `PDF${escapeHtml(size)} · 링크 없음`;
  });
  return `<dt>보고서 원문</dt><dd>${items.join('<br>')}</dd>`;
}

function selectExcavationZone(zid, fly = false, keepPhoto = false) {
  if (!excavationSys || !excavationData?.zones) return;
  const item = excavationSys.itemById.get(zid);
  if (!item) return;
  const z = item.zone;

  if (!keepPhoto && (state.photoOverlayActive || state.activePresetId)) {
    clearPhotoOverlay(true);
  }
  if (!state.showExcavation) {
    state.showExcavation = true;
  }
  if (!matchesExcavationFilter(z, state.excavationFilter)) {
    state.excavationFilter = 'all';
  }

  state.selectedId = null;
  if (highlightBox) {
    scene.remove(highlightBox);
    disposeObject3D(highlightBox);
    highlightBox = null;
  }
  state.selectedContentId = null;
  state.selectedPersonId = null;
  state.selectedInscriptionId = null;
  state.selectedExcavationId = z.id;

  const h2 = document.getElementById('insp-title-heading');
  if (h2) h2.textContent = '발굴조사';
  const badge = document.getElementById('insp-badge');
  if (badge) {
    badge.textContent = `발굴 #${z.num} · ${z.yearLabel}`;
    badge.style.backgroundColor = z.color;
    badge.style.color = '#ffffff';
    badge.style.borderColor = 'rgba(255,255,255,0.45)';
  }

  const subCount = (z.subPolys || []).length;
  const subNote = subCount > 0 ? ` · 실측 내부유구 ${subCount}구획 표시` : '';
  const body = document.getElementById('inspector-body');
  if (body) {
    body.innerHTML = `
      <div class="insp-title">${escapeHtml(z.title)}</div>
      <dl class="exc-insp-kv">
        <dt>조사기간</dt><dd>${escapeHtml(z.period)} (${escapeHtml(z.permit)})</dd>
        <dt>조사기관</dt><dd>${escapeHtml(z.org)}</dd>
        <dt>보고서명</dt><dd>${escapeHtml(z.report)}</dd>
        <dt>위치·면적</dt><dd>${escapeHtml(z.loc)} / ${escapeHtml(z.area)}</dd>
        <dt>도면근거</dt><dd>${escapeHtml(z.accuracy)}${escapeHtml(subNote)}</dd>
        <dt>이 글의 근거</dt><dd>${escapeHtml(z.status)}</dd>
        ${renderReportFileRows(z.pdfFiles)}
      </dl>
      <div class="exc-insp-findings">${escapeHtml(z.findings)}</div>
      <div class="exc-insp-actions">
        <button type="button" class="chip-btn exc-mini-btn" id="btn-exc-plan-focus">구역 수직 평면</button>
        <button type="button" class="chip-btn exc-mini-btn" id="btn-exc-cmp-era1">1기(1908) 대조</button>
        <button type="button" class="chip-btn exc-mini-btn" id="btn-exc-cmp-era7">7기(현재) 대조</button>
      </div>
      ${explorer ? explorer.zoneRelatedHtml(z.id) : ''}
    `;
    document.getElementById('btn-exc-plan-focus')?.addEventListener('click', () => {
      const b = item.bounds;
      const gy = getWorldY(b.cx, b.cz);
      const elev = Math.max(95, b.span * 2.15);
      flyCamera(new THREE.Vector3(b.cx, gy + elev, b.cz + 10), new THREE.Vector3(b.cx, gy + 2, b.cz), 38, 600);
    });
    document.getElementById('btn-exc-cmp-era1')?.addEventListener('click', () => {
      setEra(1);
      toast('1기(1908 대한의원) 건물 위로 발굴구역을 대조합니다.');
    });
    document.getElementById('btn-exc-cmp-era7')?.addEventListener('click', () => {
      setEra(7);
      toast('7기(현재 캠퍼스) 건물 위로 발굴구역을 대조합니다.');
    });
  }

  updateEraVisibility();
  explorer?.visit('zone', zid);
  explorer?.openDrawer('detail');

  if (fly) {
    const b = item.bounds;
    const gy = getWorldY(b.cx, b.cz);
    // 글 칸이 왼쪽에 모여 지도에 남는 너비가 좁아진 만큼 물러서서, 구역의 번호가 지도 밖으로 나가지 않게 한다
    const { leftMin, rightMax } = getSafeCenterHorizontalBounds(window.innerWidth);
    const back = Math.min(1.5, Math.max(1, (window.innerWidth - 640) / Math.max(200, rightMax - leftMin)));
    const dist = Math.max(72, b.span * 1.45) * back;
    flyCamera(
      new THREE.Vector3(b.cx - dist * 0.42, gy + dist * 0.92, b.cz + dist * 0.62),
      new THREE.Vector3(b.cx, gy + 2, b.cz),
      38,
      650
    );
  }
}

function flyToExcavationOverview(switchToEra7 = false) {
  clearPhotoOverlay(true);
  if (switchToEra7 && state.era !== 7) {
    setEra(7);
  }
  if (!state.showExcavation) {
    setExcavationVisible(true);
  }
  const gy = getWorldY(48, -62);
  flyCamera(
    new THREE.Vector3(48, gy + 890, -20),
    new THREE.Vector3(48, gy + 2, -62),
    44,
    700
  );
}

function renderBuildingList() {
  explorer?.render();
}

let flyAnim = null;
// 지도를 처음 열었을 때의 시점. 0기는 창경궁부터 영희전, 신작로까지 한눈에 드는 북쪽 조감
const HOME_VIEW = { pos: [-195, 190, 235], tgt: [35, 52, -25] };
const ERA_HOME_VIEW = { 0: { pos: [-229.7, 528.9, 833.0], tgt: [-41.8, 50.0, -25.4] } };
const homeViewForEra = (eraNum) => ERA_HOME_VIEW[eraNum] || HOME_VIEW;

function isAtHomeView(eraNum) {
  const v = homeViewForEra(eraNum);
  const pos = flyAnim ? flyAnim.toPos : camera.position;
  const tgt = flyAnim ? flyAnim.toTarget : controls.target;
  return pos.distanceTo(new THREE.Vector3(...v.pos)) < 2 && tgt.distanceTo(new THREE.Vector3(...v.tgt)) < 2;
}

function flyHomeView(eraNum = state.era) {
  const v = homeViewForEra(eraNum);
  flyCamera(new THREE.Vector3(...v.pos), new THREE.Vector3(...v.tgt), 38, 700);
}

function flyCamera(toPos, toTarget, toFov = null, durationMs = 700) {
  const fromPos = camera.position.clone();
  const fromTgt = controls.target.clone();
  const fromFov = camera.fov;
  const start = performance.now();
  flyAnim = { fromPos, toPos, fromTgt, toTarget, fromFov, toFov, start, durationMs };
}

function extractFallbackMetricSummary(fallbackReason) {
  const raw = String(fallbackReason || '').trim();
  if (!raw) return '';
  const overMatch = raw.match(/한도 초과\(([^)]+)\)\s*:\s*([^;]+?)(?:,\s*확인 파일|$)/);
  if (overMatch) {
    return `${overMatch[1]} 기준 · ${overMatch[2].trim()}`;
  }
  const directMatch = raw.match(/((?:병원|도로)\s*[0-9.]+m[^;]*?)(?:,\s*확인 파일|$)/);
  if (directMatch) {
    return directMatch[1].trim();
  }
  return raw.split(/(?:\.\s+|;\s*)/)[0].trim().replace(/\.$/, '');
}

function formatMapFallbackHint(m) {
  return '';
  const head = '';
  const detail = extractFallbackMetricSummary(m.fallbackReason);
  return detail ? `${head}: ${detail}.` : `${head}.`;
}

function syncMapLayerSelectLabels() {
  const sel = document.getElementById('sel-map-layer');
  if (!sel || !sel.options) return;
  const layers = mapCalibMetrics?.layers;
  for (const opt of Array.from(sel.options)) {
    if (!opt.dataset) opt.dataset = {};
    if (!opt.dataset.baseLabel) {
      opt.dataset.baseLabel = String(opt.textContent || '').replace(/^\[임시 대용\]\s*/, '');
    }
    const base = opt.dataset.baseLabel;
    const isFallback = layers?.[opt.value]?.status === 'fallback';
    opt.textContent = base;
  }
}

function syncMapEraHint() {
  const mapHint = document.getElementById('map-era-hint');
  if (!mapHint) return;
  const parts = [];
  const metric = mapCalibMetrics?.layers?.[state.mapLayer];
  const fallbackNote = formatMapFallbackHint(metric);
  if (fallbackNote) {
    parts.push(fallbackNote);
  }
  if (state.mapLayer === '1906_madeungsan') {
    const eraPrefix = state.era !== 0
      ? '1906 마등산실형도(장서각 RD04549)는 대한의원 창건 이전 0기에 깔리는 지도다. '
      : '1906 마등산실형도(장서각 RD04549): ';
    parts.push(`${eraPrefix}독립 검증점 오차 5.96m · 내부 LOO 7.41m.`);
  } else if (state.mapLayer === '1908_changgyeong') {
    parts.push('1908 창경궁급비원평면도(장서각 RD04548 · 융희 2년 4월 1:2,000 실측)는 0기와 1기에 창경궁을 볼 때 쓰는 지도다. 원도에 어원사무국 관내의 넓이와 동물원(動物園)·박물원(博物園)·식물원(植物園)의 평수가 적혀 있다.');
  } else if (state.mapLayer === '1937_topo') {
    parts.push('1937 조선총독부 1:10,000 경성지형도(스탠퍼드 외방도 京城其三·其一 2도엽 접합)는 3기(1926–1945)에 깔리는 지도다.');
  } else if (state.mapLayer === '1936_parcel') {
    parts.push('1936 대경성정도 제5호는 3기(1926–1945)의 지번을 볼 때 쓰는 지도다. 지번이 없는 큰 부지(대학병원·창경원·제국대학)의 건물 기호는 제 위치에서 벗어나 있다. 3기에 처음 깔리는 지도는 1937 조선총독부 1:10,000 경성지형도다.');
  } else if (state.mapLayer === '1989_ortho') {
    parts.push('1989 서울시 항공 정사영상(실측 2.11px/m · 0.47m/px)은 6기(1978–2001)에 쓰는 항공사진이며 6기 도로를 함께 표시한다. 연건동 동쪽 주택지와 KT 혜화전화국 일대의 숲은 보안 처리로 가린 것이다.');
  } else if (state.mapLayer === '1996_ortho') {
    parts.push('1996 서울시 항공 정사영상(실측 2.11px/m · 0.47m/px)은 6기(1978–2001)에 쓰는 항공사진이며 6기 도로를 함께 표시한다. 6기에 처음 깔리는 지도는 1989–1996 6기 전용 디지털 지도다.');
  } else if (state.mapLayer === '2020_ortho') {
    parts.push('2020 서울시 항공 정사영상(실측 4.23px/m · 0.24m/px)은 7기(2002–현재)에 쓰는 항공사진이며 현대 도로를 함께 표시한다. 7기에 처음 깔리는 지도는 2023 현대 디지털 지도다.');
  } else if (state.mapLayer === '1951_ams_l952' && state.era !== 4) {
    parts.push('1951 AMS L952 서울북부도(1947·1948·1950년 항공사진)는 해방 후 서울대 의대 부속병원 4기(1946–1967)에 깔리는 지도다.');
  } else if (state.mapLayer === '1946_ams') {
    parts.push('1946 AMS L951 프린스턴판은 1918–1937년 일본 육지측량부 지형도와 1945년 항공사진의 편집본이다. 1951 AMS L952와 견주는 4기(1946–1967)의 지도다.');
  }
  if (parts.length > 0) {
    mapHint.textContent = parts.join(' ');
    mapHint.classList.remove('hidden');
  } else {
    mapHint.textContent = '';
    mapHint.classList.add('hidden');
  }
}

function syncPresetCompareButtons() {
  const btnEra = document.getElementById('btn-cmp-era');
  const btnPres = document.getElementById('btn-cmp-present');
  if (!btnEra || !btnPres) return;
  const p = state.activePresetId ? presetsData?.find((x) => x.id === state.activePresetId) : null;
  if (!p) {
    btnPres.classList.toggle('active', state.photoCompareMode === 'present');
    btnEra.classList.toggle('active', state.photoCompareMode === 'era');
    return;
  }
  const targetEra = getPresetEra(p);
  const isPresentPreset = targetEra === PRESENT_ERA;
  const matchesPresent = state.era === PRESENT_ERA && (isPresentPreset || state.photoCompareMode === 'present');
  const matchesEra = !isPresentPreset && state.era === targetEra && state.photoCompareMode === 'era';
  btnPres.classList.toggle('active', matchesPresent);
  btnEra.classList.toggle('active', matchesEra);
}

function syncTerrainForCurrentState() {
  const nextHeights = heightsForCurrentState();
  if (nextHeights !== activeTerrainHeights && terrainGeom && currentBuildingMats) {
    rebuildSceneForExaggeration();
  }
}

function setEra(eraNum) {
  state.era = eraNum;
  // 2기·3기로 들어오면 세부 연도를 그 시대 범위에 맞춘다(범위 안이면 그대로, 밖이면 그 시대에서 마지막으로 고른 값 또는 기본값)
  if (eraNum === 2 || eraNum === 3) {
    const lo = eraNum === 2 ? 1910 : 1926;
    const hi = eraNum === 2 ? 1925 : 1945;
    if (!(Number.isInteger(state.subYear) && state.subYear >= lo && state.subYear <= hi)) {
      const remembered = state.subYearByEra ? state.subYearByEra[eraNum] : undefined;
      state.subYear = Number.isInteger(remembered) && remembered >= lo && remembered <= hi
        ? remembered
        : (eraNum === 2 ? 1925 : 1945);
    }
  }
  if (state.photoOverlayActive || state.activePresetId) {
    const ap = state.activePresetId ? presetsData?.find((x) => x.id === state.activePresetId) : null;
    const presetEra = ap ? getPresetEra(ap) : null;
    if (eraNum === PRESENT_ERA) {
      state.photoCompareMode = 'present';
    } else if (presetEra !== null && eraNum === presetEra) {
      state.photoCompareMode = 'era';
    } else if (presetEra !== null) {
      state.photoCompareMode = 'custom';
    }
  }
  syncContourLayerForEra();
  // 연도·시대가 바뀌어 땅 높이가 달라질 때만 땅·건물·나무·길을 다시 놓는다
  syncTerrainForCurrentState();
  document.querySelectorAll('.era-btn').forEach((b) => {
    b.classList.toggle('active', Number(b.dataset.era) === eraNum);
  });
  if (!state.photoOverlayActive && !state.activePresetId && defaultMapForEra(eraNum)) {
    setMapLayer(defaultMapForEra(eraNum));
  }
  syncMapEraHint();
  syncDaehanPlazaPosition();
  syncPresetCompareButtons();
  syncPhotoPicker();
  const pnpCardOpen = !document.getElementById('pnp-calibrator-card')?.classList.contains('hidden');
  if (state.pnpActive || pnpCardOpen) {
    populatePnpLandmarkSelect();
    if (state.pnpActive) buildPnp3DAnchors();
  }
  updateEraVisibility();
  void ensureEraModelsLoaded(eraNum);
}

function handleEraTabClick(eraNum) {
  const targetEra = Number(eraNum);
  state.photoPickGroup = null;
  const inPhotoCompare = Boolean(state.photoOverlayActive || state.activePresetId);
  if (inPhotoCompare) {
    const ap = state.activePresetId ? presetsData?.find((x) => x.id === state.activePresetId) : null;
    const presetEra = ap ? getPresetEra(ap) : null;
    if (targetEra === PRESENT_ERA) {
      state.photoCompareMode = 'present';
      setEra(targetEra);
      setMapLayer(presetEra === PRESENT_ERA && ap?.mapLayer ? ap.mapLayer : 'present_osm');
      if (presetEra !== PRESENT_ERA) {
        toast('사진 중첩 상태를 유지한 채 현재 모습(7기)과 비교합니다.');
      }
      return;
    }
    if (presetEra !== null && targetEra === presetEra) {
      state.photoCompareMode = 'era';
      setEra(targetEra);
      if (ap?.mapLayer) setMapLayer(ap.mapLayer);
      return;
    }
    state.photoCompareMode = 'custom';
    setEra(targetEra);
    if (defaultMapForEra(targetEra)) {
      setMapLayer(defaultMapForEra(targetEra));
    }
    toast(`사진 중첩 상태를 유지한 채 ${targetEra}기 복원과 비교합니다. 종료 시 원래 시대로 돌아갑니다.`);
    return;
  }
  state.savedEraBeforePhoto = null;
  state.savedMapBeforePhoto = null;
  // 0기를 처음 열 때는 0기의 첫 시점으로 간다. 첫 시점에서 움직이지 않은 채 시대를 바꾸면 그 시대의 첫 시점으로 간다
  const firstEra0 = targetEra === 0 && !state.era0Opened;
  const toHome = targetEra !== state.era && (firstEra0 || isAtHomeView(state.era)) && homeViewForEra(targetEra) !== homeViewForEra(state.era);
  if (targetEra === 0) state.era0Opened = true;
  setEra(targetEra);
  if (toHome) flyHomeView(targetEra);
}

function formatMapCalibMeta(m) {
  if (!m) return '';
  const parts = [];
  if (m.mode === 'osm_direct' || m.mode === 'digital_render' || m.mode === 'vector_direct') {
    parts.push(`방식: ${m.note || '현대 OSM 벡터 · 5m DEM 등고선 직접 렌더링'}`);
  } else {
    const modeMap = {
      tps: 'TPS',
      similarity: '유사변환',
      perspective: '투영변환',
      affine: '아핀변환',
      aerial_warp: '항공사진 정합',
      geodetic_direct: '측지 직투영',
      'EPSG:5179_geodetic_direct_affine': 'EPSG:5179 측지 직투영',
    };
    const modeKr = modeMap[m.mode] || m.mode || '정합';
    const gcpTxt = m.gcpCount > 0 ? ` (${m.gcpCount}기준점)` : '';
    parts.push(`정합: ${modeKr}${gcpTxt}`);
    if (typeof m.gcpResidualRmsM === 'number') {
      parts.push(`기준점 잔차 ${m.gcpResidualRmsM.toFixed(2)}m`);
    }
    if (typeof m.checkPointRmsM === 'number') {
      const cntTxt = m.checkPointCount != null ? `(${m.checkPointCount}점)` : '';
      parts.push(`독립 검증${cntTxt} ${m.checkPointRmsM.toFixed(2)}m`);
    }
    if (typeof m.hospitalCheckPointRmsM === 'number') {
      const hCntTxt = m.hospitalCheckPointCount != null ? `(${m.hospitalCheckPointCount}점)` : '';
      parts.push(`병원 검증${hCntTxt} ${m.hospitalCheckPointRmsM.toFixed(2)}m`);
    }
    if (typeof m.interiorLooRmsM === 'number') {
      const cntTxt = m.interiorLooCount != null ? `(${m.interiorLooCount}점)` : '';
      parts.push(`내부 LOO${cntTxt} ${m.interiorLooRmsM.toFixed(2)}m`);
    }
  }
  if (typeof m.outputPxPerM === 'number') {
    const outTier = m.outputTier || (m.outputPxPerM >= 3.5 ? 'High' : 'Standard');
    parts.push(`출력 ${m.outputPxPerM.toFixed(1)}px/m(${outTier})`);
  }
  if (typeof m.nativePxPerM === 'number') {
    const tierTxt = m.resolutionTier ? `(${m.resolutionTier})` : '';
    parts.push(`원도 ${m.nativePxPerM.toFixed(2)}px/m${tierTxt}`);
  } else if (m.resolutionTier) {
    parts.push(`원도 등급 ${m.resolutionTier}`);
  }
  const body = parts.join(' · ');
  return body;
}

function setMapLayer(layerKey) {
  state.mapLayer = layerKey;
  document.getElementById('sel-map-layer').value = layerKey;
  terrainMesh.material.map = loadMapTex(layerKey);
  terrainMesh.material.needsUpdate = true;
  syncNorthGround();
  const calibEl = document.getElementById('map-calib-meta');
  if (calibEl) {
    const m = mapCalibMetrics?.layers?.[layerKey];
    calibEl.textContent = m ? formatMapCalibMeta(m) : '';
  }
  syncMapEraHint();
  syncRoadsVisibility();
  syncMadeungsanOverlayVisibility();
  syncClockVisibility();
  explorer?.renderMapList();
  if (state.activePresetId) drawLocatorMinimap();
}

function computeAdaptiveCameraNear() {
  if (!camera || !controls) return 2.0;
  const agl = Math.max(1.1, camera.position.y - getWorldY(camera.position.x, camera.position.z));
  const distToTarget = camera.position.distanceTo(controls.target);
  return Math.max(1.0, Math.min(18.0, Math.min(agl, distToTarget) * 0.12));
}

function restoreStandardProjection() {
  if (!camera) return;
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.near = computeAdaptiveCameraNear();
  camera.far = 16000.0;
  camera.updateProjectionMatrix();
}

function layoutPhotoStageBox(aspect = state.photoAspect) {
  const layer = document.getElementById('photo-overlay-layer');
  const box = document.getElementById('photo-stage-box');
  const img = document.getElementById('photo-overlay-img');
  const svg = document.getElementById('photo-grid-svg');
  if (!layer || !box || layer.classList.contains('hidden')) return;

  const lr = layer.getBoundingClientRect();
  const availW = Math.max(160, lr.width - 4);
  const availH = Math.max(120, lr.height - 4);
  const safeAspect = aspect > 0.2 ? aspect : 1.4324;
  let boxW = availW;
  let boxH = boxW / safeAspect;
  if (boxH > availH) {
    boxH = availH;
    boxW = boxH * safeAspect;
  }
  box.style.width = `${boxW.toFixed(1)}px`;
  box.style.height = `${boxH.toFixed(1)}px`;

  const z = state.photoZoom || 1.0;
  const zTransform = z > 1.001 ? `scale(${z.toFixed(4)})` : 'none';
  if (img) img.style.transform = zTransform;
  if (svg) svg.style.transform = zTransform;
  updatePhotoStageBadge();
}

function updatePhotoStageBadge() {
  const badge = document.getElementById('photo-stage-badge');
  if (!badge) return;
  const p = presetsData?.find((x) => x.id === state.activePresetId);
  if (!p) {
    badge.textContent = '불러온 사진';
    return;
  }
  const yearLabel = formatPresetYearFull(p);
  const hbLabel = formatPresetHeightBasis(p);
  const hbPart = hbLabel ? ` · ${hbLabel}` : '';
  if (state.userHasOrbitedFromAnchor) {
    badge.textContent = `[${yearLabel}${hbPart}] 사진과 어긋난 시점입니다 · 「찍은 시점으로」를 누르면 다시 겹칩니다`;
  } else {
    const zTxt = state.photoZoom > 1.01 ? ` · 줌 ${state.photoZoom.toFixed(2)}×` : '';
    badge.textContent = `[${yearLabel}${hbPart}]${p.positionStatus ? ` ${p.positionStatus}` : ''}${zTxt}`;
  }
}

/**
 * Off-Center Rising-Front / Shift-Lens Projection Matrix matching #photo-stage-box 1:1 in screen pixels.
 */
function applyCalibratedPhotoProjection() {
  if (!camera || !state.photoOverlayActive || state.photoViewMode !== 'first_person' || !state.activePresetId || state.userHasOrbitedFromAnchor) {
    return false;
  }
  const p = presetsData?.find((x) => x.id === state.activePresetId);
  const box = document.getElementById('photo-stage-box');
  if (!p || !box) return false;
  const rect = box.getBoundingClientRect();
  const W = window.innerWidth;
  const H = window.innerHeight;
  if (rect.width < 16 || rect.height < 16 || W < 16 || H < 16) return false;

  const aspect = p.aspect || (rect.width / rect.height);
  const hfov = p.hfov || ((2 * Math.atan(Math.tan((p.fov * Math.PI) / 360) * aspect) * 180) / Math.PI);
  const [cxNorm, cyNorm] = p.principalPoint || [0.5, 0.5];
  const zoom = state.photoZoom || 1.0;

  const fPx = (rect.width * zoom) / (2 * Math.tan(((hfov * Math.PI) / 180) * 0.5));
  const Px = rect.left + rect.width * 0.5 + (cxNorm - 0.5) * rect.width * zoom;
  const Py = rect.top + rect.height * 0.5 + (cyNorm - 0.5) * rect.height * zoom;

  const near = 1.0;
  const far = 9000.0;
  const e = camera.projectionMatrix.elements;
  // rollDeg: 사진기가 옆으로 기울어 찍힌 사진(항공사진)의 화면 회전. 주점을 가운데로 시계 방향이 +, 적지 않으면 0.
  const roll = ((p.rollDeg || 0) * Math.PI) / 180;
  e[0] = (2 * fPx * Math.cos(roll)) / W; e[4] = (2 * fPx * Math.sin(roll)) / W; e[8] = 1 - (2 * Px) / W; e[12] = 0;
  e[1] = (-2 * fPx * Math.sin(roll)) / H; e[5] = (2 * fPx * Math.cos(roll)) / H; e[9] = (2 * Py) / H - 1; e[13] = 0;
  e[2] = 0; e[6] = 0; e[10] = -(far + near) / (far - near); e[14] = (-2 * far * near) / (far - near);
  e[3] = 0; e[7] = 0; e[11] = -1; e[15] = 0;
  camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
  return true;
}

function clearActivePhotographerBeacon() {
  if (!activeBeaconGroup) return;
  activeBeaconGroup.traverse((o) => {
    if (o.isCSS2DObject && o.element && o.element.parentNode) {
      o.element.parentNode.removeChild(o.element);
    }
  });
  scene.remove(activeBeaconGroup);
  disposeObject3D(activeBeaconGroup);
  activeBeaconGroup = null;
}

function buildActivePhotographerBeacon(p) {
  clearActivePhotographerBeacon();
  if (!p || !state.presetAnchorPos || !state.presetAnchorTgt) return;

  activeBeaconGroup = new THREE.Group();
  const camV = state.presetAnchorPos.clone();
  const tgtV = state.presetAnchorTgt.clone();
  const groundY = getWorldY(camV.x, camV.z);
  const dir = new THREE.Vector3().subVectors(tgtV, camV);
  const fullDist = Math.max(20, dir.length());

  // 1. Glowing ground bullseye target rings + vertical anchor mast down to terrain
  const ringMat = new THREE.MeshBasicMaterial({ color: 0xffbf47, side: THREE.DoubleSide, transparent: true, opacity: 0.90, depthWrite: false });
  const rScale = fullDist > 260 ? 2.4 : 1.0;
  for (const [rIn, rOut] of [[1.5 * rScale, 2.5 * rScale], [4.4 * rScale, 5.4 * rScale]]) {
    const rg = new THREE.RingGeometry(rIn, rOut, 36);
    rg.rotateX(-Math.PI / 2);
    const rm = new THREE.Mesh(rg, ringMat);
    rm.position.set(camV.x, groundY + 0.35, camV.z);
    activeBeaconGroup.add(rm);
  }
  const mastH = Math.max(1.6, camV.y - groundY);
  const mast = new THREE.Mesh(
    new THREE.CylinderGeometry(0.28 * rScale, 0.42 * rScale, mastH, 12),
    new THREE.MeshBasicMaterial({ color: 0xffcf6b })
  );
  mast.position.set(camV.x, groundY + mastH * 0.5, camV.z);
  activeBeaconGroup.add(mast);

  // 3 Tripod legs splaying cleanly onto the terrain
  for (let k = 0; k < 3; k++) {
    const ang = (k * Math.PI * 2) / 3 + 0.4;
    const foot = new THREE.Vector3(camV.x + Math.cos(ang) * 2.1 * rScale, getWorldY(camV.x + Math.cos(ang) * 2.1 * rScale, camV.z + Math.sin(ang) * 2.1 * rScale) + 0.15, camV.z + Math.sin(ang) * 2.1 * rScale);
    const legGeo = new THREE.BufferGeometry().setFromPoints([camV, foot]);
    activeBeaconGroup.add(new THREE.Line(legGeo, new THREE.LineBasicMaterial({ color: 0xffe094 })));
  }

  // Glowing photographer camera beacon head
  const head = new THREE.Mesh(
    new THREE.SphereGeometry(1.35 * rScale, 20, 16),
    new THREE.MeshBasicMaterial({ color: 0xff5938 })
  );
  head.position.copy(camV);
  activeBeaconGroup.add(head);

  const halo = new THREE.Mesh(
    new THREE.SphereGeometry(2.2 * rScale, 20, 16),
    new THREE.MeshBasicMaterial({ color: 0xffcb5c, transparent: true, opacity: 0.38, depthWrite: false })
  );
  halo.position.copy(camV);
  activeBeaconGroup.add(halo);

  // 2. Extended Golden Viewing Frustum Cone opening directly toward photographed target
  const aspect = p.aspect || 1.5;
  const hfovRad = ((p.hfov || 48) * Math.PI) / 180;
  const coneLen = Math.min(320, Math.max(40, fullDist * 0.84));
  const halfW = Math.tan(hfovRad * 0.5) * coneLen;
  const halfH = halfW / aspect;

  const apex = [0, 0, 0];
  const cNW = [-halfW, halfH, coneLen];
  const cNE = [halfW, halfH, coneLen];
  const cSE = [halfW, -halfH, coneLen];
  const cSW = [-halfW, -halfH, coneLen];
  const fVerts = new Float32Array([
    ...apex, ...cNW, ...cNE,
    ...apex, ...cNE, ...cSE,
    ...apex, ...cSE, ...cSW,
    ...apex, ...cSW, ...cNW,
  ]);
  const fGeo = new THREE.BufferGeometry();
  fGeo.setAttribute('position', new THREE.BufferAttribute(fVerts, 3));
  fGeo.computeVertexNormals();

  const fGroup = new THREE.Group();
  fGroup.position.copy(camV);
  fGroup.lookAt(tgtV);
  fGroup.add(new THREE.Mesh(
    fGeo,
    new THREE.MeshBasicMaterial({ color: 0xffc954, transparent: true, opacity: 0.16, side: THREE.DoubleSide, depthWrite: false })
  ));
  const ePts = [
    apex, cNW, apex, cNE, apex, cSE, apex, cSW,
    cNW, cNE, cNE, cSE, cSE, cSW, cSW, cNW,
  ].map((v) => new THREE.Vector3(v[0], v[1], v[2]));
  fGroup.add(new THREE.LineSegments(
    new THREE.BufferGeometry().setFromPoints(ePts),
    new THREE.LineBasicMaterial({ color: 0xffdf88, transparent: true, opacity: 0.90 })
  ));
  activeBeaconGroup.add(fGroup);

  // 3. Sightline rays from camV to each in-bounds landmark building
  for (const lm of (p.landmarks || [])) {
    let lPos = null;
    if (lm.id) {
      const b = buildingsData.find((x) => x.id === lm.id);
      if (b) lPos = new THREE.Vector3(b.center[0], getWorldY(b.center[0], b.center[1]) + b.height * 0.6, b.center[1]);
    }
    if (!lPos) continue;
    const rLine = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([camV, lPos]),
      new THREE.LineDashedMaterial({ color: 0xff6e48, dashSize: 4.5, gapSize: 2.5, transparent: true, opacity: 0.82 })
    );
    rLine.computeLineDistances();
    activeBeaconGroup.add(rLine);
  }

  // 4. Floating clickable beacon badge
  const bDiv = document.createElement('div');
  bDiv.className = 'label-3d beacon-callout';
  bDiv.textContent = `📍 [${formatPresetShortTag(p)} 촬영지점] ${spotText(p) || '이 지점에서 촬영'} (클릭 시 사진 시점 복귀)`;
  bDiv.addEventListener('click', (e) => {
    e.stopPropagation();
    setPhotoViewMode('first_person');
  });
  const bObj = new CSS2DObject(bDiv);
  bObj.position.set(camV.x, camV.y + 4.5 * rScale, camV.z);
  activeBeaconGroup.add(bObj);

  scene.add(activeBeaconGroup);
  syncFrustumVisibility();
}

function drawLocatorMinimap() {
  const card = document.getElementById('photo-locator-card');
  const canvas = document.getElementById('locator-minimap-canvas');
  if (!card || !canvas || !state.activePresetId || !demData) return;
  const p = presetsData?.find((x) => x.id === state.activePresetId);
  if (!p) return;

  const ctx = canvas.getContext('2d');
  const cw = canvas.width;
  const ch = canvas.height;
  ctx.clearRect(0, 0, cw, ch);

  const { x_min, x_max, z_min, z_max } = demData.bounds_m;
  const mapW = x_max - x_min;
  const mapH = z_max - z_min;

  // Gather camera + in-bounds landmark coordinates to frame minimap smartly
  const pts = [[p.camPos[0], p.camPos[2]]];
  const lmCoords = [];
  (p.landmarks || []).forEach((lm, idx) => {
    if (lm.id) {
      const b = buildingsData.find((x) => x.id === lm.id);
      if (b) {
        pts.push([b.center[0], b.center[1]]);
        lmCoords.push({ num: idx + 1, x: b.center[0], z: b.center[1], label: lm.label });
      }
    }
  });
  if (pts.length === 1) pts.push([p.target[0], p.target[2]]);

  let minX = Math.min(...pts.map((q) => q[0]));
  let maxX = Math.max(...pts.map((q) => q[0]));
  let minZ = Math.min(...pts.map((q) => q[1]));
  let maxZ = Math.max(...pts.map((q) => q[1]));

  const spanRaw = Math.max(maxX - minX, maxZ - minZ);
  const pad = Math.max(58, spanRaw * 0.34);
  minX -= pad; maxX += pad;
  minZ -= pad; maxZ += pad;

  const cAspect = cw / ch;
  let boxW = Math.max(190, maxX - minX);
  let boxH = Math.max(190 / cAspect, maxZ - minZ);
  if (boxW / boxH > cAspect) {
    boxH = boxW / cAspect;
  } else {
    boxW = boxH * cAspect;
  }
  let midX = (minX + maxX) * 0.5;
  let midZ = (minZ + maxZ) * 0.5;
  midX = Math.max(x_min + boxW * 0.5, Math.min(x_max - boxW * 0.5, midX));
  midZ = Math.max(z_min + boxH * 0.5, Math.min(z_max - boxH * 0.5, midZ));
  const vx0 = midX - boxW * 0.5;
  const vz0 = midZ - boxH * 0.5;

  const toPx = (wx, wz) => [((wx - vx0) / boxW) * cw, ((wz - vz0) / boxH) * ch];

  // Draw historical map crop background
  const mapTex = terrainMesh?.material?.map;
  const img = mapTex?.image;
  if (img && img.width > 0 && img.height > 0) {
    const sx = ((vx0 - x_min) / mapW) * img.width;
    const sy = ((vz0 - z_min) / mapH) * img.height;
    const sw = (boxW / mapW) * img.width;
    const sh = (boxH / mapH) * img.height;
    ctx.drawImage(img, sx, sy, sw, sh, 0, 0, cw, ch);
    ctx.fillStyle = 'rgba(14, 18, 16, 0.28)';
    ctx.fillRect(0, 0, cw, ch);
  } else {
    ctx.fillStyle = '#1e2420';
    ctx.fillRect(0, 0, cw, ch);
  }

  // Subtle coordinate grid
  ctx.strokeStyle = 'rgba(244, 239, 227, 0.14)';
  ctx.lineWidth = 1;
  for (let gx = Math.ceil(vx0 / 100) * 100; gx < vx0 + boxW; gx += 100) {
    const [px] = toPx(gx, vz0);
    ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, ch); ctx.stroke();
  }
  for (let gz = Math.ceil(vz0 / 100) * 100; gz < vz0 + boxH; gz += 100) {
    const [, py] = toPx(vx0, gz);
    ctx.beginPath(); ctx.moveTo(0, py); ctx.lineTo(cw, py); ctx.stroke();
  }

  // FOV Sight-Cone Wedge from camPos toward target
  const [cxP, czP] = toPx(p.camPos[0], p.camPos[2]);
  const dx = p.target[0] - p.camPos[0];
  const dz = p.target[2] - p.camPos[2];
  const centerAng = Math.atan2(dz, dx);
  const halfFov = (((p.hfov || 48) * Math.PI) / 180) * 0.5;
  const coneR = Math.min(cw * 0.72, Math.max(76, (Math.hypot(dx, dz) / boxW) * cw * 1.05));

  ctx.save();
  ctx.beginPath();
  ctx.moveTo(cxP, czP);
  ctx.arc(cxP, czP, coneR, centerAng - halfFov, centerAng + halfFov);
  ctx.closePath();
  const grad = ctx.createRadialGradient(cxP, czP, 4, cxP, czP, coneR);
  grad.addColorStop(0, 'rgba(255, 200, 82, 0.52)');
  grad.addColorStop(1, 'rgba(255, 200, 82, 0.06)');
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.strokeStyle = 'rgba(255, 214, 112, 0.92)';
  ctx.lineWidth = 2;
  ctx.stroke();

  // Center sightline arrow
  const ax = cxP + Math.cos(centerAng) * (coneR * 0.88);
  const ay = czP + Math.sin(centerAng) * (coneR * 0.88);
  ctx.setLineDash([6, 4]);
  ctx.strokeStyle = '#ff6d46';
  ctx.lineWidth = 2.2;
  ctx.beginPath(); ctx.moveTo(cxP, czP); ctx.lineTo(ax, ay); ctx.stroke();
  ctx.setLineDash([]);
  ctx.restore();

  // Draw numbered landmark pins (①, ②, ③...)
  for (const lm of lmCoords) {
    const [lx, ly] = toPx(lm.x, lm.z);
    ctx.beginPath();
    ctx.arc(lx, ly, 11, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(18, 22, 20, 0.92)';
    ctx.fill();
    ctx.lineWidth = 2.2;
    ctx.strokeStyle = '#f6c868';
    ctx.stroke();
    ctx.fillStyle = '#fff7e2';
    ctx.font = 'bold 12px "Pretendard", sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(String(lm.num), lx, ly + 0.5);
  }

  // Draw Photographer Bullseye Pin at camPos
  ctx.beginPath();
  ctx.arc(cxP, czP, 13, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(225, 68, 38, 0.34)';
  ctx.fill();
  ctx.beginPath();
  ctx.arc(cxP, czP, 7.5, 0, Math.PI * 2);
  ctx.fillStyle = '#eb482b';
  ctx.fill();
  ctx.lineWidth = 2.4;
  ctx.strokeStyle = '#ffe59e';
  ctx.stroke();

  // Label "촬영지점" next to bullseye
  const tagTxt = '촬영지점';
  const tagX = cxP > cw * 0.66 ? cxP - 38 : cxP + 38;
  const tagY = czP > ch * 0.82 ? czP - 16 : czP + 16;
  ctx.fillStyle = 'rgba(20, 22, 20, 0.88)';
  ctx.strokeStyle = '#ffbc58';
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.roundRect(tagX - 28, tagY - 10, 56, 20, 5);
  ctx.fill();
  ctx.stroke();
  ctx.fillStyle = '#ffe5a8';
  ctx.font = 'bold 11px "Pretendard", sans-serif';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText(tagTxt, tagX, tagY + 0.5);

  // North arrow badge (top-right) & scale bar (bottom-right)
  ctx.fillStyle = 'rgba(18, 21, 19, 0.84)';
  ctx.fillRect(cw - 44, 8, 36, 22);
  ctx.strokeStyle = 'rgba(222, 178, 102, 0.6)';
  ctx.lineWidth = 1.2;
  ctx.strokeRect(cw - 44, 8, 36, 22);
  ctx.fillStyle = '#f5cb75';
  ctx.font = 'bold 12px "SF Mono", monospace';
  ctx.fillText('N↑', cw - 26, 19.5);

  const scaleM = boxW > 650 ? 200 : (boxW > 320 ? 100 : 50);
  const scalePx = (scaleM / boxW) * cw;
  ctx.fillStyle = 'rgba(18, 21, 19, 0.82)';
  ctx.fillRect(cw - scalePx - 16, ch - 24, scalePx + 10, 18);
  ctx.strokeStyle = '#f4efe3';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(cw - scalePx - 11, ch - 11);
  ctx.lineTo(cw - 11, ch - 11);
  ctx.stroke();
  ctx.fillStyle = '#f4efe3';
  ctx.font = '10px "SF Mono", monospace';
  ctx.textAlign = 'right';
  ctx.fillText(`${scaleM}m`, cw - 12, ch - 16);

  // Update header & footer summary
  const az = ((Math.atan2(dx, -dz) * 180) / Math.PI + 360) % 360;
  const winds = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const wind = winds[Math.round(az / 22.5) % 16];
  let refDist = Math.round(Math.hypot(dx, dz));
  if (lmCoords.length > 0) {
    refDist = Math.round(Math.hypot(lmCoords[0].x - p.camPos[0], lmCoords[0].z - p.camPos[2]));
  }
  document.getElementById('plc-title').textContent = `📍 촬영 위치 [${formatPresetShortTag(p)}]`;
  document.getElementById('plc-foot').innerHTML = `<strong>${escapeHtml(spotText(p) || p.direction.split(' (')[0])}</strong><br/>피사체 거리 ${refDist}m · 해발 ${p.camPos[1].toFixed(1)}m · ${wind} ${Math.round(az)}°`;
}

function setPhotoViewMode(mode) {
  const p = presetsData?.find((x) => x.id === state.activePresetId);
  if (!p || !state.presetAnchorPos || !state.presetAnchorTgt) return;
  state.photoViewMode = mode;

  const layer = document.getElementById('photo-overlay-layer');
  const birdBtn = document.getElementById('btn-pcb-bird');
  const plcBtn = document.getElementById('btn-plc-toggle-view');
  const thumbWrap = document.getElementById('plc-thumb-wrap');
  const thumbImg = document.getElementById('plc-thumb-img');

  if (mode === 'third_person') {
    state.photoOverlayActive = false;
    layer.classList.add('hidden');
    thumbImg.src = p.photoUrl;
    thumbWrap.classList.remove('hidden');
    birdBtn.classList.add('active');
    birdBtn.textContent = '👁 촬영자 시점(사진 포개기) 복귀';
    plcBtn.textContent = '사진 포개기';
    controls.enabled = true;
    camera.fov = 40;
    restoreStandardProjection();

    // Compute smart elevated oblique vantage framing BOTH photographer beacon & target landmarks!
    const camV = state.presetAnchorPos.clone();
    let sumX = 0, sumZ = 0, sumY = 0, cnt = 0;
    for (const lm of (p.landmarks || [])) {
      if (lm.id) {
        const b = buildingsData.find((x) => x.id === lm.id);
        if (b) {
          sumX += b.center[0];
          sumZ += b.center[1];
          sumY += getWorldY(b.center[0], b.center[1]) + b.height * 0.5;
          cnt++;
        }
      }
    }
    const subjV = cnt > 0
      ? new THREE.Vector3(sumX / cnt, sumY / cnt, sumZ / cnt)
      : state.presetAnchorTgt.clone();
    const dx = subjV.x - camV.x;
    const dz = subjV.z - camV.z;
    const hDist = Math.max(45, Math.hypot(dx, dz));
    const ux = dx / hDist;
    const uz = dz / hDist;
    const rx = -uz;
    const rz = ux;

    const midTgt = camV.clone().lerp(subjV, 0.28);
    const backD = Math.min(220, Math.max(82, hDist * 0.56));
    const sideSign = camV.x > 420 ? -0.45 : 0.75;
    const sideD = Math.min(135, Math.max(48, hDist * 0.36)) * sideSign;
    const upD = Math.min(165, Math.max(58, hDist * 0.44));
    const birdPos = new THREE.Vector3(
      Math.max(-445, Math.min(1085, camV.x - ux * backD + rx * sideD)),
      Math.max(camV.y, subjV.y) + upD,
      Math.max(-405, Math.min(410, camV.z - uz * backD + rz * sideD))
    );
    flyCamera(birdPos, midTgt, 42, 650);
  } else {
    state.photoOverlayActive = true;
    state.photoZoom = 1.0;
    state.userHasOrbitedFromAnchor = false;
    layer.classList.remove('hidden');
    thumbWrap.classList.add('hidden');
    birdBtn.classList.remove('active');
    birdBtn.textContent = '🚁 촬영 위치 보기';
    plcBtn.textContent = '조감 보기';
    layoutPhotoStageBox(p.aspect);
    flyCamera(state.presetAnchorPos.clone(), state.presetAnchorTgt.clone(), state.presetAnchorFov, 480);
  }

  syncHighlightBox();
  updateEraVisibility();
  drawLocatorMinimap();
}

function applyPhotoBlendVisuals() {
  const img = document.getElementById('photo-overlay-img');
  const rngAlpha = document.getElementById('rng-photo-alpha');
  const wipeWrap = document.getElementById('pcb-wipe-wrap');
  const wipeVal = Number(document.getElementById('rng-wipe').value);

  document.getElementById('btn-mode-alpha').classList.toggle('active', state.photoBlendMode === 'alpha');
  document.getElementById('btn-mode-wipe').classList.toggle('active', state.photoBlendMode === 'wipe');
  wipeWrap.classList.toggle('hidden', state.photoBlendMode !== 'wipe');

  if (state.photoBlendMode === 'wipe') {
    img.style.opacity = '0.96';
    img.style.clipPath = `inset(0 ${100 - wipeVal}% 0 0)`;
  } else {
    img.style.clipPath = 'none';
    img.style.opacity = String(rngAlpha.value);
  }
}

function syncPhotoControlState() {
  const on = Boolean(state.photoOverlayActive);
  const rng = document.getElementById('rng-photo-alpha');
  if (rng) {
    rng.disabled = !on;
    rng.closest('.slider-row')?.classList.toggle('is-disabled', !on);
  }
  const gridBtn = document.getElementById('btn-toggle-grid');
  if (gridBtn) {
    gridBtn.disabled = !on;
    gridBtn.title = on ? '사진 위에 비례 격자를 켜고 끕니다' : '비교 사진을 띄운 뒤에 쓸 수 있습니다';
  }
}

function showPhotoOverlay(url, title = '외부 사진 중첩', alpha = 0.55, lockOnMove = true, aspect = null) {
  state.photoOverlayActive = true;
  state.photoViewMode = 'first_person';
  state.photoLockOnMove = lockOnMove;
  document.getElementById('chk-lock-photo').checked = lockOnMove;

  const layer = document.getElementById('photo-overlay-layer');
  const img = document.getElementById('photo-overlay-img');
  const rng = document.getElementById('rng-photo-alpha');
  if (aspect) state.photoAspect = aspect;
  img.onload = () => {
    if (!aspect && img.naturalWidth && img.naturalHeight) {
      state.photoAspect = img.naturalWidth / img.naturalHeight;
    }
    layoutPhotoStageBox(state.photoAspect);
  };
  img.src = url;
  rng.value = String(alpha);
  document.getElementById('val-photo-alpha').textContent = `${Math.round(alpha * 100)}%`;
  layer.classList.remove('hidden');
  layoutPhotoStageBox(state.photoAspect);
  document.getElementById('btn-clear-photo').classList.remove('hidden');

  const birdBtn = document.getElementById('btn-pcb-bird');
  birdBtn.classList.remove('active');
  birdBtn.textContent = '🚁 촬영 위치 보기';
  birdBtn.style.display = state.activePresetId ? 'inline-block' : 'none';

  document.getElementById('pcb-title').textContent = `📷 ${title}`;
  document.getElementById('photo-compare-bar').classList.remove('hidden');
  applyPhotoBlendVisuals();
  syncHighlightBox();
  updateEraVisibility();
  syncPhotoControlState();
}

// 촬영 지점 글에서 거리·높이 숫자와 작업 표시말을 뗀다. 숫자는 카메라 값에서 계산한 줄(피사체 거리·해발)에만 적어, 손으로 적어 둔 글과 서로 다르게 나오지 않게 한다
function spotText(p) {
  return String(p.spotName || '').replace(/\(뷰어 높이\)/g, '').replace(/,?\s*(카메라|뷰어)\s*(해발|높이)\s*[\d.]+\s*m/g, '').replace(/\s*약\s*[\d.]+\s*m/g, '').replace(/\s+,/g, ',').replace(/[,\s]+$/, '').trim();
}

function clearPhotoOverlay(silent = false, restorePrev = true) {
  if (!state.photoOverlayActive && !state.activePresetId) return;
  flyAnim = null;
  const prevEra = state.savedEraBeforePhoto;
  const prevMap = state.savedMapBeforePhoto;
  state.photoOverlayActive = false;
  state.photoViewMode = 'first_person';
  state.photoCompareMode = 'era';
  state.photoZoom = 1.0;
  state.userHasOrbitedFromAnchor = false;
  state.activePresetId = null;
  state.presetAnchorPos = null;
  state.presetAnchorTgt = null;
  state.presetAnchorFov = null;
  state.savedEraBeforePhoto = null;
  state.savedMapBeforePhoto = null;
  clearActivePhotographerBeacon();
  restoreDefaultBuildingPins();
  controls.enabled = true;
  if (camera) {
    camera.fov = 38;
    restoreStandardProjection();
  }
  document.getElementById('photo-overlay-layer').classList.add('hidden');
  document.getElementById('photo-compare-bar').classList.add('hidden');
  document.getElementById('photo-locator-card').classList.add('hidden');
  document.getElementById('plc-thumb-wrap').classList.add('hidden');
  document.getElementById('btn-clear-photo').classList.add('hidden');
  document.getElementById('preset-caption').classList.add('hidden');
  document.getElementById('preset-content')?.classList.add('hidden');
  document.getElementById('preset-related')?.classList.add('hidden');
  state.photoPickOpen = false;
  syncPhotoPicker();
  if (restorePrev && prevEra !== null) {
    setEra(prevEra);
    if (prevMap) setMapLayer(prevMap);
  } else {
    syncTerrainForCurrentState();
    updateEraVisibility();
  }
  syncHighlightBox();
  syncPhotoControlState();
  syncPnpSaveCard();
  if (!silent) toast('고사진 중첩 비교를 종료했습니다.');
}

function applyPresetEraComparison(mode) {
  state.photoCompareMode = mode;
  document.getElementById('btn-cmp-present').classList.toggle('active', mode === 'present');
  document.getElementById('btn-cmp-era').classList.toggle('active', mode === 'era');
  const p = presetsData.find((x) => x.id === state.activePresetId);
  if (!p) return;
  if (mode === 'present') {
    setEra(PRESENT_ERA);
    setMapLayer('present_osm');
  } else {
    setEra(getPresetEra(p));
    setMapLayer(p.mapLayer);
  }
}

function activatePhotoPreset(id, compareMode = 'era') {
  const p = presetsData.find((x) => x.id === id);
  if (!p) return;
  let resetExagNotice = false;
  if (Math.abs(state.exag - 1.0) > 1e-3) {
    state.exag = 1.0;
    const rngExag = document.getElementById('rng-exag');
    const valExag = document.getElementById('val-exag');
    if (rngExag) rngExag.value = '1.0';
    if (valExag) valExag.textContent = '1.0×';
    rebuildSceneForExaggeration();
    resetExagNotice = true;
  }
  if (!state.photoOverlayActive && !state.activePresetId && state.savedEraBeforePhoto === null) {
    state.savedEraBeforePhoto = state.era;
    state.savedMapBeforePhoto = state.mapLayer;
  }
  restoreDefaultBuildingPins();

  state.activePresetId = id;
  explorer?.visit('photo', id);
  state.photoViewMode = 'first_person';
  state.photoZoom = 1.0;
  state.userHasOrbitedFromAnchor = false;
  state.photoAspect = p.aspect || 1.4324;
  state.photoPickOpen = false;
  state.photoPickGroup = photoPickGroupOf(p);
  syncPhotoPicker();

  const btnEra = document.getElementById('btn-cmp-era');
  btnEra.textContent = `당시(${formatPresetEraBtnYear(p)}) 복원 중첩`;

  const effectiveMode = getPresetEra(p) === PRESENT_ERA ? 'present' : compareMode;
  applyPresetEraComparison(effectiveMode);

  const camGroundDelta = p.camPos[1] - sampleDem(p.camPos[0], p.camPos[2]);
  const tgtGroundDelta = p.target[1] - sampleDem(p.target[0], p.target[2]);
  const camV = new THREE.Vector3(p.camPos[0], getWorldY(p.camPos[0], p.camPos[2]) + camGroundDelta, p.camPos[2]);
  const tgtV = new THREE.Vector3(p.target[0], getWorldY(p.target[0], p.target[2]) + tgtGroundDelta, p.target[2]);

  state.presetAnchorPos = camV.clone();
  state.presetAnchorTgt = tgtV.clone();
  state.presetAnchorFov = p.fov;

  syncExtraCallouts(p);
  // 찍은 곳을 모르는 사진은 촬영 위치 지도와 표지를 보이지 않는다
  const spotUnknown = p.positionStatus === '촬영 자리 모름';
  if (spotUnknown) clearActivePhotographerBeacon(); else buildActivePhotographerBeacon(p);

  const primaryBid = p.landmarks?.find((lm) => lm.id)?.id;
  if (primaryBid) selectBuilding(primaryBid, false, true, true);

  showPhotoOverlay(p.photoUrl, p.title.split(' (')[0], 0.55, true, p.aspect);
  flyCamera(camV, tgtV, p.fov, 520);
  syncPnpSaveCard();

  document.getElementById('photo-locator-card').classList.toggle('hidden', spotUnknown);
  document.getElementById('btn-pcb-bird').style.display = spotUnknown ? 'none' : '';
  document.getElementById('plc-thumb-wrap').classList.add('hidden');
  document.getElementById('btn-plc-toggle-view').textContent = '조감 보기';
  drawLocatorMinimap();

  const cap = document.getElementById('preset-caption');
  const basisLine = p.shotBasis ? `촬영 시기 근거: ${escapeHtml(p.shotBasis)}<br/>` : '';
  const hbText = formatPresetHeightBasis(p);
  const hbKind = p.heightBasis?.kind || '';
  const hbReason = currentHeightReason(p.heightBasis);
  const isUnexplained = hbKind === '설명되지 않음' || hbKind === '하한에 걸림';
  const hbParts = [];
  if (hbText) hbParts.push(escapeHtml(hbText));
  if (!isUnexplained && hbReason && !hbText.includes(hbReason)) hbParts.push(escapeHtml(hbReason));
  // heightBasis.note 는 다시 계산한 기록이어서 화면에 보이지 않고, 지금 값만 적는다
  const camY = p.camPos?.[1];
  const agl = p.heightBasis?.aglM;
  if (Number.isFinite(camY) && Number.isFinite(agl)) hbParts.push(`사진기 높이 ${camY.toFixed(1)}m, 지면 ${(camY - agl).toFixed(1)}m`);
  const heightBasisLine = hbParts.length && !spotUnknown ? `${hbParts.join(' — ')}<br/>` : '';
  cap.innerHTML = `
    <strong>${escapeHtml(p.title)}</strong><br/>
    시기: ${escapeHtml(formatPresetYearFull(p))}<br/>
    ${basisLine}
    ${heightBasisLine}
    ${p.positionStatus ? `<strong>${escapeHtml(p.positionStatus)}</strong> — ${escapeHtml(p.positionNote || '화면의 카메라는 사진과 맞지 않는다.')}<br/>` : ''}
    ${spotUnknown ? '' : `촬영지점: ${escapeHtml(spotText(p) || p.direction)}<br/>
    사각: ${escapeHtml(p.direction)}<br/>`}
    식별 지물: ${escapeHtml((p.visibleLandmarks || []).join(' · '))}<br/>
    출처: ${escapeHtml(String(p.source).replace(/,? ?SHA-256: [0-9a-f]+…?/g, ''))}
  `;
  cap.classList.remove('hidden');
  const presetContent = document.getElementById('preset-content');
  if (presetContent && explorer) {
    presetContent.innerHTML = explorer.presetContentHtml(p);
    presetContent.classList.remove('hidden');
    // 이어진 자료는 겹쳐 보는 방법과 촬영 위치의 근거 뒤에 놓는다
    const related = document.getElementById('preset-related');
    related.replaceChildren(...presetContent.querySelectorAll('.rel-part'));
    related.classList.remove('hidden');
  }
  if (resetExagNotice) {
    toast('프리셋은 지형 기복 1.0× 기준이므로 기복 배율을 1.0×로 되돌렸습니다.');
  }
}

function resolveLandmarkBuildingId(grp, key, item) {
  if (item && Object.prototype.hasOwnProperty.call(item, 'buildingId')) {
    return item.buildingId || null;
  }
  const pos = item?.pos;
  const bm = demData?.bounds_m;
  const outOfDem = Boolean(
    pos && bm && (pos[0] < bm.x_min || pos[0] > bm.x_max || pos[2] < bm.z_min || pos[2] > bm.z_max)
  );
  if (outOfDem || (typeof key === 'string' && key.endsWith('_peak'))) {
    return null;
  }
  if (typeof key === 'string') {
    if (key.startsWith('annex_west_')) return 'annex_west';
    if (key.startsWith('ward_w1_')) return 'ward_w1';
    if (key.startsWith('med_east_') || key.startsWith('lec_') || key.startsWith('wing2F_')) return 'keijo_med_east_quad';
    if (key.startsWith('south_hall_')) return 'keijo_univ_south_hall';
    if (key.startsWith('sci_hall_')) return 'keijo_univ_science_hall';
    if (key.startsWith('east_lib_')) return 'keijo_univ_east_lib';
    if (key.startsWith('kth_main_')) return 'kth_main_h_west';
  }
  if (grp && Object.prototype.hasOwnProperty.call(grp, 'buildingId')) {
    return grp.buildingId || null;
  }
  return null;
}

function getWorldAnchorPoint(rawPos, opts = null) {
  const bm = demData?.bounds_m;
  const outOfDem = Boolean(
    bm && (rawPos[0] < bm.x_min || rawPos[0] > bm.x_max || rawPos[2] < bm.z_min || rawPos[2] > bm.z_max)
  );
  const optObj = (typeof opts === 'string') ? { buildingId: opts } : (opts || null);
  const isPeakKey = typeof optObj?.key === 'string' && optObj.key.endsWith('_peak');
  // 원경 산악 배경(buildMountainBackdrop, DEM 영역 밖 산봉우리)은 기복 배율(exag)을 타지 않으므로 고정 해발 Y를 유지한다.
  // 반면 DEM 영역 안의 지형 능선(예: 낙산 능선 buildingId=null)은 terrainGeom 과 동일하게 exag 를 따른다.
  const isMountain = Boolean(optObj?.isMountain || outOfDem || isPeakKey);
  if (isMountain) {
    return new THREE.Vector3(rawPos[0], rawPos[1], rawPos[2]);
  }
  const bid = optObj?.buildingId || null;
  if (bid && Array.isArray(buildingsData)) {
    const bldg = buildingsSys?.itemById?.get(bid)?.b || buildingsData.find((x) => x.id === bid);
    if (bldg && Array.isArray(bldg.center)) {
      const cx = bldg.center[0];
      const cz = bldg.center[1];
      const curGround = sampleDem(cx, cz);
      const refGround = Number.isFinite(optObj?.refGroundY) ? optObj.refGroundY : curGround;
      const dEra = curGround - refGround;
      const dExag = getWorldY(cx, cz) - curGround;
      return new THREE.Vector3(rawPos[0], rawPos[1] + dEra + dExag, rawPos[2]);
    }
  }
  const gyRaw = sampleDem(rawPos[0], rawPos[2]);
  const delta = rawPos[1] - gyRaw;
  return new THREE.Vector3(rawPos[0], getWorldY(rawPos[0], rawPos[2]) + delta, rawPos[2]);
}

function worldPointToRawAnchor(worldPt, opts = null) {
  const wx = Array.isArray(worldPt) ? worldPt[0] : worldPt.x;
  const wy = Array.isArray(worldPt) ? worldPt[1] : worldPt.y;
  const wz = Array.isArray(worldPt) ? worldPt[2] : worldPt.z;
  const bm = demData?.bounds_m;
  const outOfDem = Boolean(bm && (wx < bm.x_min || wx > bm.x_max || wz < bm.z_min || wz > bm.z_max));
  const optObj = (typeof opts === 'string') ? { buildingId: opts } : (opts || null);
  const isPeakKey = typeof optObj?.key === 'string' && optObj.key.endsWith('_peak');
  if (Boolean(optObj?.isMountain || outOfDem || isPeakKey)) {
    return [wx, wy, wz];
  }
  const bid = optObj?.buildingId || null;
  if (bid && Array.isArray(buildingsData)) {
    const bldg = buildingsSys?.itemById?.get(bid)?.b || buildingsData.find((x) => x.id === bid);
    if (bldg && Array.isArray(bldg.center)) {
      const cx = bldg.center[0];
      const cz = bldg.center[1];
      const curGround = sampleDem(cx, cz);
      const refGround = Number.isFinite(optObj?.refGroundY) ? optObj.refGroundY : curGround;
      const dEra = curGround - refGround;
      const dExag = getWorldY(cx, cz) - curGround;
      return [wx, wy - (dEra + dExag), wz];
    }
  }
  const dLocal = getWorldY(wx, wz) - sampleDem(wx, wz);
  return [wx, wy - dLocal, wz];
}

function clearPnp3DAnchors() {
  if (!pnpAnchorsGroup) return;
  pnpAnchorsGroup.traverse((o) => {
    if (o.isCSS2DObject && o.element && o.element.parentNode) {
      o.element.parentNode.removeChild(o.element);
    }
  });
  scene.remove(pnpAnchorsGroup);
  disposeObject3D(pnpAnchorsGroup);
  pnpAnchorsGroup = null;
}

function isVisibleSolidBuildingHit(hit) {
  if (!hit?.object?.isMesh || !buildingsSys) return false;
  let cur = hit.object;
  let hasBuildingId = false;
  while (cur && cur !== buildingsSys.root) {
    if (!cur.visible || cur.userData?.isGhost) return false;
    if (cur.userData?.buildingId) hasBuildingId = true;
    cur = cur.parent;
  }
  return hasBuildingId;
}

function isLandmarkInCurrentEra(grp, item, key = null) {
  if (Array.isArray(item?.eras) && !item.eras.includes(state.era)) return false;
  if (!Array.isArray(item?.eras) && Array.isArray(grp?.eras) && !grp.eras.includes(state.era)) return false;
  const curYr = getTerrainYear(state.era);
  if (Number.isFinite(curYr)) {
    if (Number.isFinite(item?.yearFrom) && curYr < item.yearFrom) return false;
    if (Number.isFinite(item?.yearTo) && curYr > item.yearTo) return false;
  }
  const bid = resolveLandmarkBuildingId(grp, key, item);
  if (bid && Array.isArray(buildingsData)) {
    const bldg = buildingsSys?.itemById?.get(bid)?.b || buildingsData.find((x) => x.id === bid);
    if (bldg && !isBuildingActiveInEra(bldg, state.era, curYr)) return false;
  }
  return true;
}

function buildPnp3DAnchors() {
  clearPnp3DAnchors();
  _pnpOccSignature = '';
  if (!state.pnpActive || !landmarks3dData) return;
  pnpAnchorsGroup = new THREE.Group();
  for (const grp of (landmarks3dData.groups || [])) {
    for (const [key, item] of Object.entries(grp.points || {})) {
      if (!isLandmarkInCurrentEra(grp, item, key)) continue;
      const resolvedBid = resolveLandmarkBuildingId(grp, key, item);
      const anchorOpts = {
        buildingId: resolvedBid,
        key,
        refGroundY: item.refGroundY,
      };
      const wPos = getWorldAnchorPoint(item.pos, anchorOpts);
      const eraAdjPos = worldPointToRawAnchor(wPos, { buildingId: resolvedBid, key });
      const dot = new THREE.Mesh(
        new THREE.SphereGeometry(0.42, 10, 8),
        new THREE.MeshBasicMaterial({ color: 0x5be7ff })
      );
      dot.position.copy(wPos);
      dot.userData = { isPnpAnchorDot: true, key, label: item.label, rawPos: item.pos, refGroundY: item.refGroundY, groupId: grp.id, buildingId: resolvedBid };
      pnpAnchorsGroup.add(dot);

      const div = document.createElement('div');
      div.className = 'label-3d pnp-anchor-pin';
      div.textContent = `⊕ ${item.label}`;
      div.title = `${key} (${eraAdjPos.map((v) => Number(v.toFixed(3))).join(', ')}) — 클릭하여 현재 사진 점과 연결`;
      div.addEventListener('click', (e) => {
        e.stopPropagation();
        bindPendingUVTo3DPoint(key, item.label, eraAdjPos, resolvedBid);
      });
      const obj = new CSS2DObject(div);
      obj.position.copy(wPos);
      obj.userData = { rawPos: item.pos, refGroundY: item.refGroundY, labelLen: item.label.length, dotMesh: dot, groupId: grp.id, buildingId: resolvedBid };
      pnpAnchorsGroup.add(obj);
    }
  }
  scene.add(pnpAnchorsGroup);
}

const _occRay = new THREE.Raycaster();
const _occDir = new THREE.Vector3();

function updatePnpAnchorDeclutter() {
  if (!pnpAnchorsGroup || !state.pnpActive || !camera) return [];
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const { leftMin, rightMax } = getSafeCenterHorizontalBounds(vw);
  const sig = `${camera.position.x.toFixed(1)},${camera.position.y.toFixed(1)},${camera.position.z.toFixed(1)}|${camera.quaternion.x.toFixed(3)},${camera.quaternion.y.toFixed(3)},${camera.quaternion.z.toFixed(3)},${camera.quaternion.w.toFixed(3)}|${state.era}|${state.exag.toFixed(2)}|${state.showContext ? 1 : 0}`;
  const needRaycast = sig !== _pnpOccSignature;
  _pnpOccSignature = sig;
  const cands = [];
  for (const child of pnpAnchorsGroup.children) {
    if (!child.isCSS2DObject || !child.element) continue;
    child.getWorldPosition(_pinWorldV);
    const dist = camera.position.distanceTo(_pinWorldV);

    // Keep hospital facade pins visible even from high bird's-eye views (up to 1,800m), and campus/mountain pins up to 6.5km
    const maxDist = child.userData?.groupId === 'keijo_campus_mountains' ? 6500 : 1800;
    if (dist > maxDist) {
      child.visible = false;
      child.element.style.display = 'none';
      if (child.userData?.dotMesh) child.userData.dotMesh.visible = false;
      continue;
    }

    _pinWorldV.project(camera);
    if (_pinWorldV.z > 1.0 || _pinWorldV.z < -1.0) {
      child.visible = false;
      child.element.style.display = 'none';
      if (child.userData?.dotMesh) child.userData.dotMesh.visible = false;
      continue;
    }
    const sx = (_pinWorldV.x * 0.5 + 0.5) * vw;
    const sy = (-_pinWorldV.y * 0.5 + 0.5) * vh;
    if (sx < leftMin || sx > rightMax || sy < 90 || sy > vh - 46) {
      child.visible = false;
      child.element.style.display = 'none';
      if (child.userData?.dotMesh) child.userData.dotMesh.visible = false;
      continue;
    }

    // Raycast depth check cached when camera & scene state are unchanged
    let occluded = child.userData?.cachedOccluded;
    if (needRaycast || occluded === undefined) {
      child.getWorldPosition(_occDir);
      _occDir.sub(camera.position).normalize();
      _occRay.set(camera.position, _occDir);
      _occRay.far = Math.max(1.0, dist - 2.2);
      const blockers = buildingsSys ? _occRay.intersectObjects(buildingsSys.root.children, true) : [];
      occluded = blockers.some(isVisibleSolidBuildingHit);
      child.userData.cachedOccluded = occluded;
    }
    if (occluded) {
      child.visible = false;
      child.element.style.display = 'none';
      if (child.userData?.dotMesh) child.userData.dotMesh.visible = false;
      continue;
    }
    if (child.userData?.dotMesh) child.userData.dotMesh.visible = true;

    const hw = Math.min(84, Math.max(34, (child.userData?.labelLen || 8) * 5.4 + 13));
    cands.push({ child, sx, sy, hw, hh: 11.5, dist });
  }
  cands.sort((a, b) => a.dist - b.dist);
  const placed = [];
  for (const c of cands) {
    let blocked = false;
    for (const p of placed) {
      if (Math.abs(c.sx - p.sx) < (c.hw + p.hw) && Math.abs(c.sy - p.sy) < (c.hh + p.hh)) {
        blocked = true;
        break;
      }
    }
    c.child.visible = !blocked;
    c.child.element.style.display = blocked ? 'none' : 'block';
    if (!blocked) placed.push(c);
  }
  return placed;
}

// 작업 창의 사진 칸 안에서 사진이 놓인 사각형(화면 화소). 확대·이동을 반영한다.
function getPnpImageRect() {
  const box = document.getElementById('pnp-thumb-box');
  const vpW = box?.clientWidth || 1;
  const vpH = box?.clientHeight || 1;
  const nw = state.pnpNaturalW || 1;
  const nh = state.pnpNaturalH || 1;
  const base = Math.min(vpW / nw, vpH / nh);
  const scale = base * state.pnpView.zoom;
  const w = nw * scale;
  const h = nh * scale;
  return { x: (vpW - w) / 2 + state.pnpView.panX, y: (vpH - h) / 2 + state.pnpView.panY, w, h, vpW, vpH, scale };
}

function clampPnpPan() {
  const r = getPnpImageRect();
  const limX = Math.max(0, (r.w - r.vpW) / 2) + r.vpW * 0.35;
  const limY = Math.max(0, (r.h - r.vpH) / 2) + r.vpH * 0.35;
  state.pnpView.panX = Math.max(-limX, Math.min(limX, state.pnpView.panX));
  state.pnpView.panY = Math.max(-limY, Math.min(limY, state.pnpView.panY));
}

function setPnpZoom(nextZoom, anchorX = null, anchorY = null) {
  const before = getPnpImageRect();
  const ax = anchorX ?? before.vpW / 2;
  const ay = anchorY ?? before.vpH / 2;
  const u = (ax - before.x) / before.w;
  const v = (ay - before.y) / before.h;
  state.pnpView.zoom = Math.max(1, Math.min(16, nextZoom));
  const after = getPnpImageRect();
  // 커서 아래의 사진 점이 그 자리에 머물도록 옮긴다
  state.pnpView.panX = ax - u * after.w - (after.vpW - after.w) / 2;
  state.pnpView.panY = ay - v * after.h - (after.vpH - after.h) / 2;
  if (state.pnpView.zoom <= 1.0001) {
    state.pnpView.panX = 0;
    state.pnpView.panY = 0;
  }
  clampPnpPan();
  layoutPnpPhoto();
}

function layoutPnpPhoto() {
  const img = document.getElementById('pnp-pick-img');
  if (!img) return;
  const r = getPnpImageRect();
  img.style.left = `${r.x.toFixed(2)}px`;
  img.style.top = `${r.y.toFixed(2)}px`;
  img.style.width = `${r.w.toFixed(2)}px`;
  img.style.height = `${r.h.toFixed(2)}px`;
  const zv = document.getElementById('pnp-zoom-val');
  if (zv) zv.textContent = `${state.pnpView.zoom.toFixed(1)}×`;
  renderPnpThumbMarkers();
}

function updatePnpLoupe(mx, my) {
  const loupe = document.getElementById('pnp-loupe');
  const img = document.getElementById('pnp-pick-img');
  if (!loupe || !img || !state.pnpPhotoUrl) return;
  const r = getPnpImageRect();
  const u = (mx - r.x) / r.w;
  const v = (my - r.y) / r.h;
  // 이미 사진 1화소가 화면 2화소 이상으로 보이면 돋보기를 띄우지 않는다
  if (mx == null || u < 0 || u > 1 || v < 0 || v > 1 || r.scale >= 2) {
    loupe.classList.add('hidden');
    return;
  }
  const pxPerNat = 4; // 돋보기 안에서는 사진 원본 1화소를 화면 4화소로 보인다
  const bw = state.pnpNaturalW * pxPerNat;
  const bh = state.pnpNaturalH * pxPerNat;
  const size = 150;
  loupe.style.backgroundImage = `url("${img.src}")`;
  loupe.style.backgroundSize = `${bw.toFixed(1)}px ${bh.toFixed(1)}px`;
  loupe.style.backgroundPosition = `${(size / 2 - u * bw).toFixed(1)}px ${(size / 2 - v * bh).toFixed(1)}px`;
  // 커서를 가리지 않게 오른쪽 위에 두고, 칸 밖으로 나가면 반대쪽에 둔다
  let lx = mx + 24;
  let ly = my - size - 24;
  if (lx + size > r.vpW - 4) lx = mx - size - 24;
  if (ly < 4) ly = my + 24;
  loupe.style.left = `${lx}px`;
  loupe.style.top = `${ly}px`;
  loupe.classList.remove('hidden');
}

function pickPnpPhotoPointAt(mx, my) {
  const r = getPnpImageRect();
  const u = (mx - r.x) / r.w;
  const v = (my - r.y) / r.h;
  if (u < 0 || u > 1 || v < 0 || v > 1) {
    toast('사진 밖입니다. 사진 안의 건물 모서리를 클릭하세요.');
    return;
  }
  state.pnpPendingUV = [Number(u.toFixed(5)), Number(v.toFixed(5))];
  if (flyAnim) {
    camera.position.copy(flyAnim.toPos);
    controls.target.copy(flyAnim.toTarget);
    flyAnim = null;
    controls.update();
  }
  if (state.photoOverlayActive || state.activePresetId) {
    clearPhotoOverlay(true, false);
  }
  if (!state.pnpActive) {
    state.pnpActive = true;
    buildPnp3DAnchors();
    updateEraVisibility();
  }
  renderPnpThumbMarkers();
}

// 지난 계산에서 크게 벗어난 쌍: 오차가 사진 대각선의 2% 이상(이 세션이 정한 기준, 등록된 11종의 평균 오차는 0.8% 이하)
function getPnpBadPairIndexes() {
  const diag = Math.hypot(state.pnpNaturalW || 1, state.pnpNaturalH || 1);
  const limit = Math.max(8, diag * 0.02);
  return state.pnpPairs.map((pr, i) => (pr.errPx != null && Number(pr.errPx) >= limit ? i : -1)).filter((i) => i >= 0);
}

// 붉은 점(계산된 카메라로 그 3D 점이 사진에 와야 할 자리)이 찍은 자리에서 어느 쪽으로 벗어났는지 말로 푼다
function describePnpPairMiss(pr) {
  if (!pr.predUV || pr.predUV[0] < 0) return '';
  const W = state.pnpNaturalW || 1;
  const H = state.pnpNaturalH || 1;
  const dx = (pr.predUV[0] - pr.uv[0]) * W;
  const dy = (pr.predUV[1] - pr.uv[1]) * H;
  const tips = [];
  if (/벽면 한 점/.test(pr.label)) tips.push('3D에서 모서리가 아닌 벽면을 찍었습니다');
  if (Math.abs(dy) >= Math.abs(dx)) {
    tips.push(dy < 0
      ? '3D에서 찍은 자리가 사진에서 찍은 자리보다 높은 부분입니다(예: 3D는 지붕·처마, 사진은 벽 아래)'
      : '3D에서 찍은 자리가 사진에서 찍은 자리보다 낮은 부분입니다(예: 3D는 벽 아래·바닥, 사진은 처마)');
  } else {
    tips.push('3D에서 찍은 자리가 사진의 그 점과 옆으로 어긋납니다(옆 건물이나 건물의 다른 끝을 찍었을 수 있습니다)');
  }
  return tips.join(' · ');
}

function renderPnpStageResult(badSet = new Set(getPnpBadPairIndexes())) {
  const box = document.getElementById('pnp-stage-result');
  if (!box) return;
  const sv = state.pnpLastSolved;
  const hasPred = state.pnpPairs.some((pr) => pr.predUV && pr.predUV[0] >= 0);
  if (!sv || !hasPred || !state.pnpPhotoUrl) {
    box.classList.add('hidden');
    box.innerHTML = '';
    return;
  }
  const bad = [...badSet].sort((a, b) => (state.pnpPairs[b].errPx || 0) - (state.pnpPairs[a].errPx || 0));
  const head = sv.badFit
    ? `<strong>지난 계산: 사진과 맞지 않습니다</strong> (오차 ${sv.rmsPx}px · ${sv.rmsPct}%)`
    : `<strong>지난 계산: 사진과 맞습니다</strong> (오차 ${sv.rmsPx}px · ${sv.rmsPct}%)`;
  const legend = '<div class="psr-legend">하늘색 원 = 찍으신 자리 · <span class="psr-red">붉은 점</span> = 계산된 촬영 위치에서 그 3D 점이 사진에 보여야 할 자리 · 노란 선이 길수록 그 쌍이 다른 쌍들과 맞지 않습니다. 붉은 테두리 번호가 다시 확인할 쌍입니다.</div>';
  const looLine = sv.loo && state.pnpPairs[sv.loo.k]
    ? `<div class="psr-loo">#${sv.loo.k + 1} ${escapeHtml(state.pnpPairs[sv.loo.k].label)} 하나만 빼고 계산하면 오차가 ${sv.rmsPx}px → ${sv.loo.rms}px로 줄어듭니다. 이 쌍부터 다시 찍으십시오.</div>`
    : '';
  const items = bad.slice(0, 4).map((i) => `<li><b>#${i + 1} ${escapeHtml(state.pnpPairs[i].label)}</b> (오차 ${state.pnpPairs[i].errPx}px): ${escapeHtml(describePnpPairMiss(state.pnpPairs[i]))}</li>`).join('');
  const how = bad.length
    ? `<div class="psr-how">고치는 법: 오차가 가장 큰 쌍부터 목록의 ✕로 지우고, 사진과 3D에서 <b>같은 건물의 같은 모서리, 같은 높이</b>(처마 끝이면 둘 다 처마 끝)를 다시 찍은 뒤 [촬영 위치 계산]을 누르십시오. 틀린 쌍 하나가 다른 쌍들의 붉은 점까지 함께 밀어내므로, 큰 것부터 하나씩 고치면 나머지 선도 짧아집니다.</div>`
    : (sv.badFit ? '<div class="psr-how">크게 어긋난 쌍은 없지만 전체가 맞지 않습니다. 사진 전체에 고르게(가까운 건물과 먼 본관 모두) 6쌍 이상 찍어 보십시오. 높은 곳에서 찍은 사진이면 「고고도·항공 사진」을 켜십시오.</div>' : '');
  box.innerHTML = `${head}${legend}${looLine}${items ? `<ul class="psr-list">${items}</ul>` : ''}${how}`;
  box.classList.toggle('is-bad', Boolean(sv.badFit));
  box.classList.remove('hidden');
}

function renderPnpThumbMarkers() {
  const svg = document.getElementById('pnp-pick-svg');
  const listEl = document.getElementById('pnp-pairs-list');
  const hintEl = document.getElementById('pnp-step-hint');
  if (!svg || !listEl || !hintEl) return;

  // 표시는 사진과 함께 움직이되, 확대해도 크기는 그대로 둔다(화면 화소 기준)
  const r = getPnpImageRect();
  svg.setAttribute('viewBox', `0 0 ${r.vpW} ${r.vpH}`);
  const toScreen = (uv) => [r.x + uv[0] * r.w, r.y + uv[1] * r.h];
  const parts = [];
  const badSet = new Set(getPnpBadPairIndexes());
  state.pnpPairs.forEach((pr, idx) => {
    const [cx, cy] = toScreen(pr.uv);
    parts.push(`<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="9" fill="rgba(18,22,20,0.88)" stroke="${badSet.has(idx) ? '#ff5a4a' : '#5be7ff'}" stroke-width="${badSet.has(idx) ? 3.5 : 2.5}"/>`);
    parts.push(`<text x="${cx.toFixed(1)}" y="${(cy + 4).toFixed(1)}" text-anchor="middle" fill="#ffffff" font-size="11" font-weight="700">${idx + 1}</text>`);
    if (pr.predUV && pr.predUV[0] >= 0) {
      const [px, py] = toScreen(pr.predUV);
      parts.push(`<line x1="${cx.toFixed(1)}" y1="${cy.toFixed(1)}" x2="${px.toFixed(1)}" y2="${py.toFixed(1)}" stroke="#ffd84d" stroke-width="2"/>`);
      parts.push(`<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="4" fill="#ff5242"/>`);
    }
  });
  if (state.pnpPendingUV) {
    const [ux, uy] = toScreen(state.pnpPendingUV);
    parts.push(`<circle cx="${ux.toFixed(1)}" cy="${uy.toFixed(1)}" r="11" fill="rgba(255,196,72,0.25)" stroke="#ffcf54" stroke-width="2.5"/>`);
    parts.push(`<line x1="${(ux - 18).toFixed(1)}" y1="${uy.toFixed(1)}" x2="${(ux + 18).toFixed(1)}" y2="${uy.toFixed(1)}" stroke="#ffcf54" stroke-width="1.5"/>`);
    parts.push(`<line x1="${ux.toFixed(1)}" y1="${(uy - 18).toFixed(1)}" x2="${ux.toFixed(1)}" y2="${(uy + 18).toFixed(1)}" stroke="#ffcf54" stroke-width="1.5"/>`);
  }
  svg.innerHTML = parts.join('');

  listEl.innerHTML = state.pnpPairs.map((pr, idx) => `
    <div class="pnp-pair-chip${badSet.has(idx) ? ' is-bad' : ''}" title="${badSet.has(idx) ? escapeHtml(describePnpPairMiss(pr)) : ''}">
      <span>#${idx + 1} ${escapeHtml(pr.label)}${pr.errPx != null ? ` · 오차 ${pr.errPx}px` : ''}${badSet.has(idx) ? ' · 다시 확인' : ''}</span>
      <span class="pnp-pair-del" data-idx="${idx}" title="삭제">✕</span>
    </div>
  `).join('');
  listEl.querySelectorAll('.pnp-pair-del').forEach((el) => {
    el.addEventListener('click', () => {
      state.pnpPairs.splice(Number(el.dataset.idx), 1);
      renderPnpThumbMarkers();
    });
  });

  renderPnpStageResult(badSet);
  hintEl.classList.toggle('step-2', Boolean(state.pnpPhotoUrl && state.pnpPendingUV));
  if (!state.pnpPhotoUrl) {
    hintEl.textContent = '먼저 [외부 사진으로 촬영 위치 찾기]로 사진을 불러오세요.';
  } else if (state.pnpPendingUV) {
    hintEl.textContent = '2단계: 오른쪽 3D 지도에서 방금 찍은 노란 표시(⊕)와 똑같은 건물 모서리나 하늘색 핀(⊕)을 클릭하세요. (3D 지도는 끌어서 옮기고, 오른쪽 단추로 끌어서 돌리고, 휠로 당길 수 있습니다)';
  } else if (state.pnpPairs.length >= 4) {
    hintEl.textContent = `준비 완료(${state.pnpPairs.length}곳 연결됨): 아래 [촬영 위치 계산]을 누르거나 다른 모서리를 더 찍으세요.`;
  } else {
    hintEl.textContent = `1단계: 왼쪽 사진에서 건물 모서리를 한 곳 클릭하세요. 휠로 확대하면 정확히 찍을 수 있습니다. (현재 ${state.pnpPairs.length} / 4곳)`;
  }
}

function populatePnpLandmarkSelect() {
  const sel = document.getElementById('sel-pnp-landmark');
  if (!sel || !landmarks3dData) return;
  const prevVal = sel.value;
  sel.innerHTML = '<option value="">-- 또는 목록에서 3D 기준점 선택 후 [점 연결] --</option>';
  for (const grp of (landmarks3dData.groups || [])) {
    const entries = Object.entries(grp.points || {}).filter(([key, item]) => isLandmarkInCurrentEra(grp, item, key));
    if (!entries.length) continue;
    const og = document.createElement('optgroup');
    og.label = grp.name;
    for (const [key, item] of entries) {
      const opt = document.createElement('option');
      opt.value = key;
      opt.textContent = `${item.label} (${key})`;
      og.appendChild(opt);
    }
    sel.appendChild(og);
  }
  if (prevVal && [...sel.options].some((o) => o.value === prevVal)) {
    sel.value = prevVal;
  }
}

function bindPendingUVTo3DPoint(key, label, rawPos, buildingId = null) {
  if (!state.pnpPendingUV) {
    toast('먼저 왼쪽 사진에서 건물 모서리를 클릭하세요.');
    return;
  }
  state.pnpPairs.push({
    name: key,
    label,
    buildingId: buildingId || null,
    pos: [Number(rawPos[0].toFixed(2)), Number(rawPos[1].toFixed(2)), Number(rawPos[2].toFixed(2))],
    uv: [...state.pnpPendingUV],
  });
  state.pnpPendingUV = null;
  renderPnpThumbMarkers();
  toast(`기준점 #${state.pnpPairs.length} 연결: ${label}`);
}

function buildLandmarksFromPnpPairs(pairs, eraNum = state.era) {
  const circ = ['①', '②', '③', '④', '⑤', '⑥', '⑦', '⑧'];
  const seen = new Set();
  const out = [];
  for (const pr of (pairs || [])) {
    const bid = pr?.buildingId;
    if (!bid || seen.has(bid)) continue;
    const b = buildingsData?.find((x) => x.id === bid);
    if (!b) continue;
    seen.add(bid);
    const shortName = (b.eraNames?.[`era${eraNum}`] || b.name).split(' (')[0];
    const num = circ[out.length] || `${out.length + 1}.`;
    out.push({ id: bid, label: `${num} ${shortName}` });
    if (out.length >= 6) break;
  }
  if (!out.length) {
    return [{ id: 'daehan_main', label: '① 대한의원 본관' }];
  }
  return out;
}

function isPnpStageOpen() {
  const card = document.getElementById('pnp-calibrator-card');
  return Boolean(card && !card.classList.contains('hidden') && state.pnpPhotoUrl);
}

// 지도의 가운데를 글 칸과 설정 칸을 뺀 나머지의 가운데로 옮긴다. 칸을 여닫으면 갈 곳만 정하고, 그리기 되풀이에서 조금씩 옮긴다
const mapShift = { x: 0, to: 0, sig: '' };
function syncMapCenter() {
  const vw = window.innerWidth;
  const { leftMin, rightMax } = getSafeCenterHorizontalBounds(vw);
  mapShift.to = rightMax - leftMin > 200 ? Math.round((leftMin + rightMax) / 2 - vw / 2) : 0;
}
function stepMapCenter() {
  if (document.body.classList.contains('pnp-stage-open') && !state.photoOverlayActive) return false;
  const d = mapShift.to - mapShift.x;
  mapShift.x = Math.abs(d) < 1 ? mapShift.to : mapShift.x + d * 0.16;
  const sig = `${mapShift.x}|${window.innerWidth}|${window.innerHeight}`;
  if (sig === mapShift.sig) return false;
  mapShift.sig = sig;
  if (mapShift.x) camera.setViewOffset(window.innerWidth, window.innerHeight, -mapShift.x, 0, window.innerWidth, window.innerHeight);
  else camera.clearViewOffset();
  return true;
}

// 작업 창이 열려 있으면 3D 지도의 가운데를 화면 오른쪽 절반의 가운데로 옮긴다
function applyPnpViewOffset() {
  if (!camera) return;
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  if (document.body.classList.contains('pnp-stage-open') && !state.photoOverlayActive) {
    const r = document.getElementById('pnp-calibrator-card').getBoundingClientRect();
    const dx = (r.right + vw) / 2 - vw / 2;
    camera.setViewOffset(vw, vh, -dx, 0, vw, vh);
    mapShift.x = dx;
    mapShift.sig = '';
  } else {
    syncMapCenter();
  }
}

function syncPnpStageLayout() {
  const open = isPnpStageOpen();
  document.body.classList.toggle('pnp-stage-open', open);
  applyPnpViewOffset();
  if (open) layoutPnpPhoto();
  else document.getElementById('pnp-loupe')?.classList.add('hidden');
}

function syncPnpToolbarUi() {
  syncPnpStageLayout();
  syncPnpSaveCard();
  const hasPhoto = Boolean(state.pnpPhotoUrl);
  const cardEl = document.getElementById('pnp-calibrator-card');
  const cardOpen = Boolean(cardEl && !cardEl.classList.contains('hidden'));
  const uploadBtn = document.getElementById('btn-upload-photo');
  const toggleBtn = document.getElementById('btn-open-pnp');
  const metaEl = document.getElementById('pnp-photo-meta');
  if (uploadBtn) {
    uploadBtn.textContent = hasPhoto ? '다른 사진 불러오기' : '외부 사진으로 촬영 위치 찾기';
  }
  if (toggleBtn) {
    toggleBtn.classList.toggle('hidden', !hasPhoto);
    toggleBtn.textContent = cardOpen ? '위치 찾기 창 닫기' : '위치 찾기 창 열기';
  }
  if (metaEl) {
    metaEl.textContent = hasPhoto ? `불러온 사진: ${state.pnpPhotoName || '외부 사진'}` : '불러온 사진: -';
    metaEl.title = hasPhoto ? (state.pnpPhotoName || '외부 사진') : '';
  }
}

function openPnpCalibrator(photoUrl = null, photoName = '외부 사진', opts = {}) {
  const url = photoUrl || state.pnpPhotoUrl || null;
  const nm = photoUrl ? photoName : (state.pnpPhotoName || photoName);
  if (!url) {
    syncPnpToolbarUi();
    toast('먼저 비교할 외부 사진 파일을 선택해 주세요.');
    return false;
  }
  // Finish any in-flight preset camera animation before detaching preset state
  if (flyAnim) {
    camera.position.copy(flyAnim.toPos);
    controls.target.copy(flyAnim.toTarget);
    flyAnim = null;
    controls.update();
  }
  // Exit active preset / locked 1st-person overlay cleanly while keeping current era & map layer
  if (state.photoOverlayActive || state.activePresetId) {
    clearPhotoOverlay(true, false);
  }
  state.pnpActive = true;
  if (url !== state.pnpPhotoUrl) {
    state.pnpPhotoUrl = url;
    state.pnpPhotoName = nm;
    state.pnpPairs = Array.isArray(opts.pairs) ? opts.pairs.map((pr) => ({ name: pr.name, label: pr.label, pos: [...pr.pos], uv: [...pr.uv] })) : [];
    state.pnpPendingUV = null;
    state.pnpLastSolved = null;
    state.pnpEditingId = opts.editingId || null;
    if (opts.blob) state.pnpPhotoBlob = opts.blob;
    state.pnpView = { zoom: 1, panX: 0, panY: 0 };
    if (opts.mode) document.getElementById('sel-pnp-mode').value = opts.mode;
    if (typeof opts.highAgl === 'boolean') document.getElementById('chk-pnp-high-agl').checked = opts.highAgl;
    document.getElementById('pnp-result-summary').classList.add('hidden');
  } else if (photoUrl && photoName) {
    state.pnpPhotoName = nm;
  }
  const pickImg = document.getElementById('pnp-pick-img');
  const syncPickImgSize = () => {
    if (!pickImg.naturalWidth || !pickImg.naturalHeight) return;
    state.pnpNaturalW = pickImg.naturalWidth;
    state.pnpNaturalH = pickImg.naturalHeight;
    layoutPnpPhoto();
  };
  pickImg.onload = syncPickImgSize;
  if (pickImg.getAttribute('src') !== url) pickImg.src = url;
  if (pickImg.complete && pickImg.naturalWidth > 0) syncPickImgSize();

  document.getElementById('pnp-calibrator-card').classList.remove('hidden');
  populatePnpLandmarkSelect();
  buildPnp3DAnchors();
  updateEraVisibility();
  renderPnpThumbMarkers();
  syncPnpToolbarUi();
  return true;
}

function closePnpCalibrator() {
  state.pnpActive = false;
  state.pnpPendingUV = null;
  clearPnp3DAnchors();
  document.getElementById('pnp-calibrator-card').classList.add('hidden');
  updateEraVisibility();
  syncPnpToolbarUi();
}

function clearExternalPnpPhoto(silent = false) {
  const dynId = 'preset_live_pnp';
  if (state.activePresetId === dynId) {
    clearPhotoOverlay(true);
  }
  if (Array.isArray(presetsData)) {
    const idx = presetsData.findIndex((x) => x.id === dynId);
    if (idx >= 0) presetsData.splice(idx, 1);
  }
  syncPhotoPicker();
  if (activeUploadObjectUrl) {
    try { URL.revokeObjectURL(activeUploadObjectUrl); } catch (_) {}
    activeUploadObjectUrl = null;
  }
  state.pnpActive = false;
  state.pnpPhotoUrl = null;
  state.pnpPhotoName = '';
  state.pnpPairs = [];
  state.pnpPendingUV = null;
  state.pnpLastSolved = null;
  state.pnpPhotoBlob = null;
  state.pnpEditingId = null;
  state.pnpView = { zoom: 1, panX: 0, panY: 0 };
  clearPnp3DAnchors();
  const pickImg = document.getElementById('pnp-pick-img');
  if (pickImg) pickImg.removeAttribute('src');
  const inp = document.getElementById('inp-upload-photo');
  if (inp) inp.value = '';
  document.getElementById('pnp-result-summary')?.classList.add('hidden');
  document.getElementById('pnp-calibrator-card')?.classList.add('hidden');
  renderPnpThumbMarkers();
  updateEraVisibility();
  syncPnpToolbarUi();
  if (!silent) toast('불러온 외부 사진과 촬영 위치 찾기 기록을 비웠습니다.');
}

// ---- 계산한 촬영 위치를 이 브라우저에 저장한다(서버를 쓰지 않는다) ----
const USER_PRESET_DB = 'dau3d_user_photo_presets';
const USER_PRESET_STORE = 'presets';

function openUserPresetDb() {
  return new Promise((resolve, reject) => {
    if (!('indexedDB' in window)) {
      reject(new Error('이 브라우저는 저장소를 쓸 수 없습니다.'));
      return;
    }
    const rq = indexedDB.open(USER_PRESET_DB, 1);
    rq.onupgradeneeded = () => {
      if (!rq.result.objectStoreNames.contains(USER_PRESET_STORE)) {
        rq.result.createObjectStore(USER_PRESET_STORE, { keyPath: 'id' });
      }
    };
    rq.onsuccess = () => resolve(rq.result);
    rq.onerror = () => reject(rq.error);
  });
}

async function userPresetDbRun(mode, fn) {
  const db = await openUserPresetDb();
  try {
    return await new Promise((resolve, reject) => {
      const tx = db.transaction(USER_PRESET_STORE, mode);
      const store = tx.objectStore(USER_PRESET_STORE);
      const rq = fn(store);
      tx.oncomplete = () => resolve(rq?.result);
      tx.onerror = () => reject(tx.error);
      tx.onabort = () => reject(tx.error);
    });
  } finally {
    db.close();
  }
}

function userRecordToPreset(rec) {
  const photoUrl = URL.createObjectURL(rec.photoBlob);
  return {
    id: rec.id,
    title: rec.title,
    year: rec.year || '연도 미상',
    era: rec.era,
    mapLayer: rec.mapLayer,
    photoUrl,
    camPos: rec.camPos,
    target: rec.target,
    fov: rec.fov,
    hfov: rec.hfov,
    principalPoint: rec.principalPoint,
    aspect: rec.aspect,
    spotName: rec.spotName,
    direction: rec.direction,
    source: `내가 저장한 사진 (${rec.photoName}, 기준점 ${rec.pairs.length}쌍, ${new Date(rec.savedAt).toLocaleDateString('ko-KR')} 저장)`,
    visibleLandmarks: rec.pairs.slice(0, 4).map((x) => x.label),
    landmarks: buildLandmarksFromPnpPairs(rec.pairs, rec.era),
    userSaved: true,
    userRecord: rec,
  };
}

function upsertUserPresetEntry(preset) {
  const idx = presetsData.findIndex((x) => x.id === preset.id);
  if (idx >= 0) {
    const old = presetsData[idx];
    if (old.photoUrl && old.photoUrl !== preset.photoUrl && old.photoUrl.startsWith('blob:')) {
      try { URL.revokeObjectURL(old.photoUrl); } catch (_) {}
    }
    presetsData[idx] = preset;
  } else {
    presetsData.push(preset);
  }
  syncPhotoPicker();
}

async function loadUserPresets() {
  let recs = [];
  try {
    recs = (await userPresetDbRun('readonly', (st) => st.getAll())) || [];
  } catch (_) {
    return;
  }
  recs.sort((a, b) => (a.savedAt || 0) - (b.savedAt || 0));
  for (const rec of recs) upsertUserPresetEntry(userRecordToPreset(rec));
  if (recs.length) buildFrustums();
}

function syncPnpSaveCard() {
  const card = document.getElementById('pnp-save-card');
  if (!card) return;
  const active = presetsData?.find((x) => x.id === state.activePresetId);
  const hasLive = Boolean(state.pnpLastSolved && state.pnpPhotoUrl);
  const viewingSaved = !hasLive && Boolean(active?.userSaved);
  const wasHidden = card.classList.contains('hidden');
  card.classList.toggle('hidden', !hasLive && !viewingSaved);
  if (wasHidden && hasLive) explorer?.openDrawer('photo');
  if (!hasLive && !viewingSaved) return;
  const titleEl = document.getElementById('pnp-save-title');
  const saveBtn = document.getElementById('btn-pnp-save');
  const delBtn = document.getElementById('btn-pnp-delete');
  const resBox = document.getElementById('pnp-result-summary');
  if (viewingSaved) {
    titleEl.textContent = `내가 저장한 사진: ${active.title}`;
    saveBtn.textContent = '제목·연도 저장';
    resBox.classList.add('hidden');
    if (card.dataset.forId !== active.id) {
      document.getElementById('inp-pnp-title').value = active.title;
      document.getElementById('inp-pnp-year').value = active.year === '연도 미상' ? '' : active.year;
      card.dataset.forId = active.id;
    }
    delBtn.classList.remove('hidden');
  } else {
    titleEl.textContent = state.pnpLastSolved?.badFit ? '계산한 촬영 위치 — 사진과 맞지 않음' : (state.pnpEditingId ? '다시 계산한 촬영 위치' : '계산한 촬영 위치');
    const reBtn = document.getElementById('btn-pnp-reedit');
    if (state.pnpLastSolved?.badFit) saveBtn.parentNode.insertBefore(reBtn, saveBtn);
    else saveBtn.parentNode.insertBefore(saveBtn, reBtn);
    reBtn.classList.toggle('pnp-solve-btn', Boolean(state.pnpLastSolved?.badFit));
    saveBtn.classList.toggle('pnp-solve-btn', !state.pnpLastSolved?.badFit);
    saveBtn.textContent = state.pnpEditingId ? '고친 내용 저장' : '이 브라우저에 저장';
    resBox.classList.remove('hidden');
    card.dataset.forId = '';
    delBtn.classList.toggle('hidden', !state.pnpEditingId);
  }
  delBtn.textContent = '지우기';
  delBtn.dataset.armed = '';
}

async function savePnpResultToBrowser() {
  const title = (document.getElementById('inp-pnp-title').value || '').trim() || '제목 없는 사진';
  const year = (document.getElementById('inp-pnp-year').value || '').trim() || '연도 미상';
  const active = presetsData.find((x) => x.id === state.activePresetId);
  const hasLive = Boolean(state.pnpLastSolved && state.pnpPhotoUrl);
  let rec;
  if (hasLive) {
    if (!state.pnpPhotoBlob) {
      toast('사진 파일을 다시 불러온 뒤 저장해 주세요.');
      return null;
    }
    const solved = state.pnpLastSolved;
    const live = presetsData.find((x) => x.id === 'preset_live_pnp');
    const prevRec = state.pnpEditingId ? presetsData.find((x) => x.id === state.pnpEditingId)?.userRecord : null;
    rec = {
      id: state.pnpEditingId || `user_photo_${Date.now()}`,
      title,
      year,
      era: live?.era ?? state.era,
      mapLayer: live?.mapLayer ?? state.mapLayer,
      photoName: state.pnpPhotoName || '외부 사진',
      photoBlob: state.pnpPhotoBlob,
      aspect: solved.aspect,
      camPos: solved.camPos,
      target: solved.target,
      fov: solved.fov,
      hfov: solved.hfov,
      principalPoint: solved.principalPoint,
      spotName: live?.spotName || '',
      direction: live?.direction || '',
      pairs: state.pnpPairs.map((pr) => ({ name: pr.name, label: pr.label, pos: pr.pos, uv: pr.uv })),
      mode: document.getElementById('sel-pnp-mode').value || 'shift',
      highAgl: Boolean(document.getElementById('chk-pnp-high-agl').checked),
      rmsPx: solved.rmsPx,
      savedAt: prevRec?.savedAt || Date.now(),
      updatedAt: Date.now(),
    };
  } else if (active?.userSaved) {
    rec = { ...active.userRecord, title, year, updatedAt: Date.now() };
  } else {
    return null;
  }
  try {
    await userPresetDbRun('readwrite', (st) => st.put(rec));
  } catch (err) {
    toast(`저장하지 못했습니다: ${err?.message || err}`);
    return null;
  }
  const preset = userRecordToPreset(rec);
  if (hasLive) clearExternalPnpPhoto(true);
  else clearPhotoOverlay(true, false);
  upsertUserPresetEntry(preset);
  buildFrustums();
  activatePhotoPreset(preset.id, 'era');
  syncPnpToolbarUi();
  toast(`「${title}」을 이 브라우저에 저장했습니다. 사진 목록의 「내가 저장한 사진」에서 다시 엽니다.`);
  return preset.id;
}

async function deleteUserPreset(id) {
  try {
    await userPresetDbRun('readwrite', (st) => st.delete(id));
  } catch (err) {
    toast(`지우지 못했습니다: ${err?.message || err}`);
    return false;
  }
  const p = presetsData.find((x) => x.id === id);
  if (state.activePresetId === id) clearPhotoOverlay(true);
  if (state.pnpEditingId === id) clearExternalPnpPhoto(true);
  const idx = presetsData.findIndex((x) => x.id === id);
  if (idx >= 0) presetsData.splice(idx, 1);
  if (p?.photoUrl?.startsWith('blob:')) {
    try { URL.revokeObjectURL(p.photoUrl); } catch (_) {}
  }
  syncPhotoPicker();
  buildFrustums();
  syncPnpToolbarUi();
  toast(`「${p?.title || '저장한 사진'}」을 지웠습니다.`);
  return true;
}

function reopenPnpForEditing() {
  const active = presetsData.find((x) => x.id === state.activePresetId);
  if (state.pnpLastSolved && state.pnpPhotoUrl) {
    openPnpCalibrator();
    return;
  }
  if (active?.userSaved) {
    const rec = active.userRecord;
    clearExternalPnpPhoto(true);
    const url = rememberUploadObjectUrl(rec.photoBlob);
    openPnpCalibrator(url, rec.photoName, { blob: rec.photoBlob, pairs: rec.pairs, editingId: rec.id, mode: rec.mode, highAgl: rec.highAgl });
  }
}

function runInteractivePnpSolve() {
  if (state.pnpPairs.length < 4) {
    toast(`현재 ${state.pnpPairs.length}쌍입니다. 최소 4쌍 이상의 사진-3D 기준점을 연결해 주세요.`);
    return null;
  }
  const mode = document.getElementById('sel-pnp-mode').value || 'shift';
  const disableHighAglPenalty = Boolean(document.getElementById('chk-pnp-high-agl')?.checked);
  const solved = solveShiftLensPnP(
    state.pnpPairs,
    state.pnpNaturalW,
    state.pnpNaturalH,
    sampleDem,
    mode,
    { disableHighAglPenalty }
  );
  state.pnpLastSolved = solved;
  state.pnpPairs.forEach((pr, idx) => {
    const pe = solved.pointErrors[idx];
    if (pe) {
      pr.predUV = pe.pred;
      pr.errPx = pe.errPx;
    }
  });
  renderPnpThumbMarkers();

  const [lon, lat] = xzToLonLat(solved.camPos[0], solved.camPos[2]);
  // 찍은 점끼리 맞지 않는 결과를 가른다: 오차율 3% 초과(이 세션이 정한 값, 등록된 11종은 0.8% 이하), 렌즈 중심이 허용 범위 끝, 높이 상한 45m
  const ppB = mode === 'modern' ? [[0.40, 0.60], [0.40, 0.60]] : [[0.18, 0.82], [0.22, 0.92]];
  const atPpBound = solved.principalPoint.some((v, i) => v <= ppB[i][0] + 0.003 || v >= ppB[i][1] - 0.003);
  const atHeight = !disableHighAglPenalty && solved.aglM >= 44.5;
  const badFit = solved.rmsPct > 3 || atPpBound || atHeight;
  solved.badFit = badFit;
  // 맞지 않으면 쌍을 하나씩 빼고 다시 계산해, 한 쌍만 빼도 오차가 절반 아래로 줄고 다른 쌍을 뺀 경우보다 뚜렷이 작을 때만 그 쌍을 알린다
  solved.loo = null;
  if (badFit && state.pnpPairs.length >= 6) {
    const loo = state.pnpPairs.map((_, k) => {
      try {
        const r = solveShiftLensPnP(state.pnpPairs.filter((__, i) => i !== k), state.pnpNaturalW, state.pnpNaturalH, sampleDem, mode, { disableHighAglPenalty });
        return { k, rms: r.rmsPx };
      } catch (_) {
        return { k, rms: Infinity };
      }
    }).sort((a, b) => a.rms - b.rms);
    if (loo.length >= 2 && loo[0].rms < solved.rmsPx * 0.5 && loo[0].rms < loo[1].rms * 0.6) solved.loo = { k: loo[0].k, rms: loo[0].rms };
  }
  const worstPairs = state.pnpPairs.map((pr, i) => ({ n: i + 1, label: pr.label, e: pr.errPx ?? 0 }))
    .sort((a, b) => b.e - a.e).slice(0, 3);
  const badHtml = badFit ? `<div class="pnp-bad-fit">⚠ 찍은 점끼리 서로 맞지 않아 이 결과는 사진과 맞지 않습니다.<br/>오차가 큰 점: ${worstPairs.map((w) => `#${w.n} ${escapeHtml(w.label)} ${w.e}px`).join(' · ')}<br/>[기준점 다시 고치기]를 눌러 이 점들을 사진과 3D에서 같은 모서리로 다시 찍어 주십시오.${atHeight ? '<br/>높이가 상한(지면+45m)에 걸렸습니다. 높은 곳에서 찍은 사진이면 「고고도·항공 사진」을 켜고 다시 계산하십시오.' : ''}</div>` : '';
  const warnHtml = badHtml + (solved.warnings || [])
    .map((w) => `<div class="pnp-warn-line">⚠ ${w}</div>`)
    .join('');
  const resBox = document.getElementById('pnp-result-summary');
  resBox.innerHTML = `
    <strong>촬영 위치 계산 완료 (기준점 ${state.pnpPairs.length}쌍 · 오차 ${solved.rmsPx}px / ${solved.rmsPct}%)</strong><br/>
    촬영점: (${solved.camPos[0]}, ${solved.camPos[2]})m · 해발 ${solved.camPos[1]}m (+${solved.aglM}m)<br/>
    방위·화각: ${solved.wind} ${solved.azimuthDeg}° · 가로화각 ${solved.hfov}° · 주점 [${solved.principalPoint[0].toFixed(3)}, ${solved.principalPoint[1].toFixed(3)}]<br/>
    위경도: ${lat.toFixed(5)}°N, ${lon.toFixed(5)}°E · 거리 ${solved.subjectDistM}m
    ${warnHtml}
  `;
  resBox.classList.remove('hidden');

  // Register or update live dynamic preset so 1:1 Shift-Lens overlay, Minimap & 3rd-person Bird Tripod work immediately!
  const dynId = 'preset_live_pnp';
  const dynPreset = {
    id: dynId,
    title: `외부 사진 촬영 위치 (${state.pnpPhotoName || '외부 사진'})`,
    year: 'LIVE',
    era: state.era,
    mapLayer: state.mapLayer,
    photoUrl: state.pnpPhotoUrl,
    camPos: solved.camPos,
    target: solved.target,
    fov: solved.fov,
    hfov: solved.hfov,
    principalPoint: solved.principalPoint,
    aspect: solved.aspect,
    spotName: `계산된 촬영 지점 (${solved.wind} ${Math.round(solved.azimuthDeg)}° · 거리 ${solved.subjectDistM}m)`,
    direction: `${solved.wind} ${solved.azimuthDeg}° · 앙각 ${solved.pitchDeg}° · 가로화각 ${solved.hfov}° (오차 ${solved.rmsPx}px)`,
    source: `${state.pnpPhotoName || '외부 사진'} (기준점 ${state.pnpPairs.length}쌍 계산, ${solved.solveTimeMs}ms)`,
    visibleLandmarks: state.pnpPairs.slice(0, 4).map((x) => x.label),
    landmarks: buildLandmarksFromPnpPairs(state.pnpPairs, state.era),
  };

  const existIdx = presetsData.findIndex((x) => x.id === dynId);
  if (existIdx >= 0) {
    presetsData[existIdx] = dynPreset;
  } else {
    presetsData.push(dynPreset);
  }
  syncPhotoPicker();

  const editing = state.pnpEditingId ? presetsData.find((x) => x.id === state.pnpEditingId) : null;
  document.getElementById('inp-pnp-title').value = editing?.title || (state.pnpPhotoName || '외부 사진').replace(/\.[A-Za-z0-9]+$/, '');
  document.getElementById('inp-pnp-year').value = editing && editing.year !== '연도 미상' ? editing.year : '';

  const openLiveOverlay = () => {
    clearPnp3DAnchors();
    state.pnpActive = false;
    state.pnpPendingUV = null;
    document.getElementById('pnp-calibrator-card').classList.add('hidden');
    syncPnpStageLayout();
    activatePhotoPreset(dynId, 'era');
    syncPnpToolbarUi();
  };

  if (badFit) {
    // 맞지 않는 결과는 기준점 수정 창을 닫지 않고 유지하며, 필요 시 사용자가 직접 중첩 미리보기를 열 수 있게 한다
    const stageRes = document.getElementById('pnp-stage-result');
    if (stageRes) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'chip-btn';
      btn.style.marginTop = '6px';
      btn.textContent = '그래도 중첩 미리보기';
      btn.addEventListener('click', openLiveOverlay);
      stageRes.appendChild(btn);
    }
    syncPnpToolbarUi();
    toast(`찍은 점끼리 맞지 않습니다(오차 ${solved.rmsPx}px). 기준점을 고치거나 [그래도 중첩 미리보기]로 확인하세요.`);
    return solved;
  }

  openLiveOverlay();
  toast(`촬영 위치 계산 완료 (${solved.solveTimeMs}ms, 오차 ${solved.rmsPx}px)`);
  return solved;
}

function updateTelemetry() {
  const cx = camera.position.x, cy = camera.position.y, cz = camera.position.z;
  const tx = controls.target.x, ty = controls.target.y, tz = controls.target.z;

  const groundRaw = sampleDem(cx, cz);
  const groundWorld = getWorldY(cx, cz);
  const agl = cy - groundWorld;
  const [lon, lat] = xzToLonLat(cx, cz);

  const dx = tx - cx, dy = ty - cy, dz = tz - cz;
  const horiz = Math.hypot(dx, dz);
  const dist = Math.hypot(horiz, dy);
  const az = ((Math.atan2(dx, -dz) * 180) / Math.PI + 360) % 360;
  const pitch = (Math.atan2(dy, horiz) * 180) / Math.PI;
  const winds = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
  const wind = winds[Math.round(az / 22.5) % 16];

  document.getElementById('tel-xz').textContent = `(${cx.toFixed(1)}, ${cz.toFixed(1)})m · ${lat.toFixed(5)}, ${lon.toFixed(5)}`;
  document.getElementById('tel-elev').textContent = `${cy.toFixed(1)}m ASL (지면 ${groundRaw.toFixed(1)}m / +${agl.toFixed(1)}m)`;
  document.getElementById('tel-angles').textContent = `${wind} ${az.toFixed(1)}° · 앙각 ${pitch >= 0 ? '+' : ''}${pitch.toFixed(1)}°`;
  // 사진을 찍은 시점에 고정해 보는 동안에는 화면이 그 사진의 화각으로 그려진다(camera.fov 는 바뀌지 않는다). 적는 값도 그 사진의 화각이다
  const lockedToPhoto = state.photoViewMode === 'first_person' && Boolean(state.activePresetId) && !state.userHasOrbitedFromAnchor && state.presetAnchorFov;
  const shownFov = lockedToPhoto ? state.presetAnchorFov : camera.fov;
  document.getElementById('tel-target').textContent = `(${tx.toFixed(1)}, ${tz.toFixed(1)}) · 거리 ${dist.toFixed(1)}m · FOV ${shownFov.toFixed(0)}°`;
  document.getElementById('nav-needle').style.transform = `rotate(${(-az).toFixed(1)}deg)`;
  document.getElementById('nav-north').dataset.tip = `지금 ${['북', '북동', '동', '남동', '남', '남서', '서', '북서'][Math.round(az / 45) % 8]}쪽을 봅니다. 누르면 북쪽이 위로 옵니다`;
  const fromTop = pitch < -75;
  document.getElementById('nav-tilt').textContent = fromTop ? '입체로' : '위에서';
  document.getElementById('nav-tilt').dataset.tip = fromTop ? '건물이 입체로 보이게 기울이기' : '바로 위에서 북쪽을 위로 두고 보기';

  const rngFov = document.getElementById('rng-fov');
  if (document.activeElement !== rngFov) {
    rngFov.value = String(Math.round(shownFov));
    document.getElementById('val-fov').textContent = `${Math.round(shownFov)}°`;
  }
  const rngAgl = document.getElementById('rng-eye-agl');
  if (document.activeElement !== rngAgl) {
    const clampedAgl = Math.max(1.2, Math.min(700, agl));
    rngAgl.value = String(clampedAgl.toFixed(1));
    document.getElementById('val-eye-agl').textContent = `+${agl.toFixed(1)}m`;
  }
}

function rebuildSceneForExaggeration(mats = currentBuildingMats) {
  if (!mats || !terrainGeom) return;
  _pnpOccSignature = '';
  applyTerrainExaggeration();
  if (buildingsSys) {
    updateBuildingsElevation(buildingsSys, getWorldY, glbCache, modelsManifest?.models || null);
  } else {
    buildingsSys = buildAllBuildings(buildingsData, mats, getWorldY, glbCache, modelsManifest?.models || null);
    scene.add(buildingsSys.root);
    for (const item of buildingsSys.meshItems) {
      if (item.pinEl) {
        item.pinEl.addEventListener('click', (ev) => {
          ev.stopPropagation();
          if (state.activePresetId) selectBuilding(item.b.id, false, true);
          else selectBuilding(item.b.id, true);
        });
      }
    }
  }
  updateEraVisibility();
  setBuildingsWireframeVisible(buildingsSys, state.wireframe, getWorldY);
  void ensureEraModelsLoaded(state.era);
  rebuildRoads();
  rebuildWallsAndTrees(mats);
  rebuildPalaceStone();
  syncDaehanPlazaPosition();
  buildFrustums();
  rebuildExcavation();
  rebuildMadeungsanOverlay();
  if (clockVisSys) {
    clockVisSys.rebuildRings(getWorldY);
    syncClockVisibility();
  }
  if (state.pnpActive) buildPnp3DAnchors();
  if (state.activePresetId) {
    const ap = presetsData.find((x) => x.id === state.activePresetId);
    if (ap) {
      const camDelta = ap.camPos[1] - sampleDem(ap.camPos[0], ap.camPos[2]);
      const tgtDelta = ap.target[1] - sampleDem(ap.target[0], ap.target[2]);
      state.presetAnchorPos = new THREE.Vector3(ap.camPos[0], getWorldY(ap.camPos[0], ap.camPos[2]) + camDelta, ap.camPos[2]);
      state.presetAnchorTgt = new THREE.Vector3(ap.target[0], getWorldY(ap.target[0], ap.target[2]) + tgtDelta, ap.target[2]);
      syncExtraCallouts(ap);
      buildActivePhotographerBeacon(ap);
    }
  }
  if (state.selectedContentId || state.selectedPersonId || state.selectedInscriptionId) syncHighlightBox();
  else if (state.selectedId) selectBuilding(state.selectedId, false, true, true);
}

let _exagRafId = 0;

function wireUI(mats) {
  document.querySelectorAll('.era-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      handleEraTabClick(Number(btn.dataset.era));
    });
  });

  document.querySelectorAll('.era2-sub-btn, .era3-sub-btn').forEach((btn) => {
    btn.addEventListener('click', () => {
      setEraSubYear(Number(btn.dataset.subyear));
    });
  });

  document.getElementById('sel-map-layer').addEventListener('change', (e) => {
    if (!state.photoOverlayActive && !state.activePresetId) {
      state.savedMapBeforePhoto = null;
    }
    setMapLayer(e.target.value);
  });

  document.getElementById('rng-exag').addEventListener('input', (e) => {
    state.exag = parseFloat(e.target.value);
    document.getElementById('val-exag').textContent = `${state.exag.toFixed(1)}×`;
    if (_exagRafId) return;
    _exagRafId = requestAnimationFrame(() => {
      _exagRafId = 0;
      rebuildSceneForExaggeration(mats);
    });
  });

  document.getElementById('rng-contour').addEventListener('input', (e) => {
    state.contourAlpha = parseFloat(e.target.value);
    document.getElementById('val-contour').textContent = `${Math.round(state.contourAlpha * 100)}%`;
    contourMesh.material.opacity = state.contourAlpha;
  });

  document.getElementById('rng-road').addEventListener('input', (e) => {
    state.roadAlpha = parseFloat(e.target.value);
    document.getElementById('val-road').textContent = `${Math.round(state.roadAlpha * 100)}%`;
    syncRoadOpacity();
  });

  document.getElementById('chk-labels').addEventListener('change', (e) => {
    state.showLabels = e.target.checked;
    updateEraVisibility();
  });
  document.getElementById('chk-roads')?.addEventListener('change', (e) => {
    state.showRoads = e.target.checked;
    if (state.showRoads) state.madeungsanHiddenCats.delete('road');
    else state.madeungsanHiddenCats.add('road');
    renderMadeungsanLegendCard();
    updateEraVisibility();
  });
  document.getElementById('chk-frustums').addEventListener('change', (e) => {
    state.showFrustums = e.target.checked;
    updateEraVisibility();
  });
  document.getElementById('chk-frustums-all-eras')?.addEventListener('change', (e) => {
    state.frustumAllEras = e.target.checked;
    syncFrustumVisibility();
  });
  document.getElementById('chk-ghost').addEventListener('change', (e) => {
    state.showGhost = e.target.checked;
    updateEraVisibility();
  });
  document.getElementById('chk-walls').addEventListener('change', (e) => {
    state.showWalls = e.target.checked;
    wallsGroup.visible = state.showWalls;
  });
  document.getElementById('chk-trees').addEventListener('change', (e) => {
    state.showTrees = e.target.checked;
    treesGroup.visible = state.showTrees;
    const modTrees = modernHospitalGroundsGroup?.getObjectByName('ModernHospitalTrees');
    if (modTrees) modTrees.visible = state.showTrees;
    syncDaehanPlazaPosition();
  });
  document.getElementById('chk-wireframe').addEventListener('change', (e) => {
    state.wireframe = e.target.checked;
    setBuildingsWireframeVisible(buildingsSys, state.wireframe, getWorldY);
  });
  document.getElementById('chk-context')?.addEventListener('change', (e) => {
    state.showContext = e.target.checked;
    _pnpOccSignature = '';
    updateEraVisibility();
  });
  document.getElementById('chk-excavation')?.addEventListener('change', (e) => {
    setExcavationVisible(e.target.checked);
  });
  document.getElementById('chk-madeungsan-legend')?.addEventListener('change', (e) => {
    state.showMadeungsanLegend = e.target.checked;
    syncMadeungsanOverlayVisibility();
  });
  document.getElementById('chk-clock-vis')?.addEventListener('change', (e) => {
    setClockVisibilityVisible(e.target.checked);
  });
  document.getElementById('btn-clock-vis-close')?.addEventListener('click', () => {
    setClockVisibilityVisible(false);
  });
  document.getElementById('btn-clock-vis-plan')?.addEventListener('click', () => {
    flyToClockVisibilityOverview();
  });
  document.getElementById('rng-clock-vis-alpha')?.addEventListener('input', (e) => {
    state.clockVisOpacity = parseFloat(e.target.value);
    const vEl = document.getElementById('val-clock-vis-alpha');
    if (vEl) vEl.textContent = `${Math.round(state.clockVisOpacity * 100)}%`;
    clockVisSys?.setOpacity(state.clockVisOpacity);
  });
  document.getElementById('chk-clock-vis-rings')?.addEventListener('change', (e) => {
    state.showClockVisRings = e.target.checked;
    syncClockVisibility();
    updateEraVisibility();
  });
  document.getElementById('chk-main-interior')?.addEventListener('change', (e) => {
    setMainInteriorVisible(e.target.checked);
  });
  document.getElementById('btn-main-int-close')?.addEventListener('click', () => {
    setMainInteriorVisible(false, false);
  });
  document.getElementById('btn-main-int-iso')?.addEventListener('click', () => {
    flyToMainInteriorView('iso');
  });
  document.getElementById('btn-main-int-plan')?.addEventListener('click', () => {
    flyToMainInteriorView('plan');
  });
  document.querySelectorAll('#main-int-floors .main-int-tab').forEach((btn) => {
    btn.addEventListener('click', () => setMainInteriorMode(btn.dataset.intMode));
  });
  document.getElementById('chk-main-int-labels')?.addEventListener('change', (e) => {
    state.showMainIntLabels = e.target.checked;
    syncMainInterior();
    updateEraVisibility();
  });
  document.getElementById('chk-main-int-furniture')?.addEventListener('change', (e) => {
    state.showMainIntFurniture = e.target.checked;
    syncMainInterior();
  });
  document.getElementById('btn-toggle-excavation')?.addEventListener('click', () => setExcavationVisible(!state.showExcavation));
  document.querySelectorAll('.exc-filter-btn').forEach((btn) => {
    btn.addEventListener('click', () => setExcavationFilter(btn.dataset.excFilter));
  });
  document.getElementById('chk-excavation-badges')?.addEventListener('change', (e) => {
    state.showExcavationBadges = e.target.checked;
    updateEraVisibility();
  });
  document.getElementById('btn-excavation-overview')?.addEventListener('click', () => {
    flyToExcavationOverview(false);
    toast('연건동 일대 16개 발굴구역 전체 평면 시점으로 이동했습니다.');
  });
  document.getElementById('btn-excavation-era7')?.addEventListener('click', () => {
    flyToExcavationOverview(true);
    toast('7기(현재 캠퍼스) 건물 위로 16개 발굴구역을 대조합니다.');
  });

  document.getElementById('sel-bldg-cat').addEventListener('change', (e) => {
    state.catFilter = e.target.value;
    renderBuildingList();
  });

  // Photo presets & upload matcher (strictly chronological by year)
  document.getElementById('photo-picker').addEventListener('click', (e) => {
    const group = e.target.closest('[data-pick-group]');
    const photo = e.target.closest('[data-pick-photo]');
    if (group) {
      state.photoPickGroup = group.dataset.pickGroup;
      syncPhotoPicker();
      document.querySelector(`#photo-picker [data-pick-group="${state.photoPickGroup}"]`)?.focus();
    } else if (e.target.closest('[data-pick-toggle]')) {
      state.photoPickOpen = !state.photoPickOpen;
      syncPhotoPicker();
      document.querySelector('#photo-picker [data-pick-toggle]')?.focus();
      document.querySelector('#photo-picker .photo-pick-list .selected')?.scrollIntoView({ block: 'nearest' });
    } else if (photo && photo.dataset.pickPhoto !== state.activePresetId) {
      activatePhotoPreset(photo.dataset.pickPhoto);
    }
  });
  syncPhotoPicker();

  // Photo comparison floating toolbar handlers
  document.getElementById('btn-cmp-present').addEventListener('click', () => applyPresetEraComparison('present'));
  document.getElementById('btn-cmp-era').addEventListener('click', () => applyPresetEraComparison('era'));
  document.getElementById('btn-mode-alpha').addEventListener('click', () => {
    state.photoBlendMode = 'alpha';
    applyPhotoBlendVisuals();
  });
  document.getElementById('btn-mode-wipe').addEventListener('click', () => {
    state.photoBlendMode = 'wipe';
    applyPhotoBlendVisuals();
  });
  document.getElementById('rng-wipe').addEventListener('input', applyPhotoBlendVisuals);
  document.getElementById('chk-photo-callouts').addEventListener('change', (e) => {
    state.showPhotoCallouts = e.target.checked;
    updateEraVisibility();
  });
  document.getElementById('btn-pcb-bird').addEventListener('click', () => {
    setPhotoViewMode(state.photoViewMode === 'third_person' ? 'first_person' : 'third_person');
  });
  document.getElementById('btn-plc-toggle-view').addEventListener('click', () => {
    setPhotoViewMode(state.photoViewMode === 'third_person' ? 'first_person' : 'third_person');
  });
  document.getElementById('chk-lock-photo').addEventListener('change', (e) => {
    state.photoLockOnMove = e.target.checked;
  });
  document.getElementById('btn-pcb-reset').addEventListener('click', () => {
    if (state.activePresetId && state.presetAnchorPos && state.presetAnchorTgt) {
      state.photoZoom = 1.0;
      state.userHasOrbitedFromAnchor = false;
      if (state.photoViewMode === 'third_person') {
        setPhotoViewMode('first_person');
      } else {
        layoutPhotoStageBox();
        flyCamera(state.presetAnchorPos.clone(), state.presetAnchorTgt.clone(), state.presetAnchorFov, 420);
      }
      toast('사진을 찍은 시점으로 되돌렸습니다.');
    }
  });
  document.getElementById('btn-pcb-close').addEventListener('click', () => clearPhotoOverlay(false));
  document.getElementById('btn-clear-photo').addEventListener('click', () => clearPhotoOverlay(false));

  // ESC closes active photo overlay or preset cleanly
  window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && (state.photoOverlayActive || state.activePresetId)) clearPhotoOverlay(false);
  });

  const inpUpload = document.getElementById('inp-upload-photo');
  document.getElementById('btn-upload-photo').addEventListener('click', () => inpUpload.click());
  inpUpload.addEventListener('change', (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const objUrl = rememberUploadObjectUrl(file);
    const fileName = file.name;
    inpUpload.value = '';
    state.pnpPhotoBlob = file;
    openPnpCalibrator(objUrl, fileName);
    toast(`사진 불러옴: ${fileName} — 사진과 3D 건물 기준점 4쌍 이상을 찍어 촬영 위치를 계산하세요.`);
  });

  document.getElementById('btn-open-pnp').addEventListener('click', () => {
    if (!state.pnpPhotoUrl) {
      inpUpload.click();
      return;
    }
    const cardOpen = !document.getElementById('pnp-calibrator-card')?.classList.contains('hidden');
    if (state.pnpActive || cardOpen) closePnpCalibrator();
    else openPnpCalibrator();
  });
  document.getElementById('btn-pnp-close').addEventListener('click', () => closePnpCalibrator());
  document.getElementById('btn-pnp-clear')?.addEventListener('click', () => clearExternalPnpPhoto(false));

  // 큰 사진 칸: 휠 = 확대·축소, 끌기 = 옮기기, 클릭(끌지 않음) = 점 찍기
  const pnpBox = document.getElementById('pnp-thumb-box');
  let pnpDrag = null;
  const boxXY = (e) => {
    const rect = pnpBox.getBoundingClientRect();
    return [e.clientX - rect.left, e.clientY - rect.top];
  };
  pnpBox.addEventListener('wheel', (e) => {
    e.preventDefault();
    const [mx, my] = boxXY(e);
    setPnpZoom(state.pnpView.zoom * Math.exp(-e.deltaY * 0.0015), mx, my);
    updatePnpLoupe(mx, my);
  }, { passive: false });
  pnpBox.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.target.closest('.pnp-zoom-ctrl')) return;
    const [mx, my] = boxXY(e);
    pnpDrag = { sx: mx, sy: my, panX: state.pnpView.panX, panY: state.pnpView.panY, moved: false };
    try { pnpBox.setPointerCapture(e.pointerId); } catch (_) {}
  });
  pnpBox.addEventListener('pointermove', (e) => {
    const [mx, my] = boxXY(e);
    if (pnpDrag) {
      const dx = mx - pnpDrag.sx;
      const dy = my - pnpDrag.sy;
      if (!pnpDrag.moved && Math.hypot(dx, dy) > 4) pnpDrag.moved = true;
      if (pnpDrag.moved) {
        pnpBox.classList.add('dragging');
        state.pnpView.panX = pnpDrag.panX + dx;
        state.pnpView.panY = pnpDrag.panY + dy;
        clampPnpPan();
        layoutPnpPhoto();
        document.getElementById('pnp-loupe')?.classList.add('hidden');
        return;
      }
    }
    if (!e.target.closest('.pnp-zoom-ctrl')) updatePnpLoupe(mx, my);
  });
  pnpBox.addEventListener('pointerup', (e) => {
    if (!pnpDrag) return;
    const wasMoved = pnpDrag.moved;
    pnpDrag = null;
    pnpBox.classList.remove('dragging');
    try { pnpBox.releasePointerCapture(e.pointerId); } catch (_) {}
    if (wasMoved) return;
    const [mx, my] = boxXY(e);
    pickPnpPhotoPointAt(mx, my);
  });
  pnpBox.addEventListener('pointerleave', () => document.getElementById('pnp-loupe')?.classList.add('hidden'));
  document.getElementById('btn-pnp-zoom-in').addEventListener('click', () => setPnpZoom(state.pnpView.zoom * 1.6));
  document.getElementById('btn-pnp-zoom-out').addEventListener('click', () => setPnpZoom(state.pnpView.zoom / 1.6));
  document.getElementById('btn-pnp-zoom-fit').addEventListener('click', () => setPnpZoom(1));
  document.getElementById('btn-pnp-change').addEventListener('click', () => inpUpload.click());

  // 계산 결과 저장 칸
  document.getElementById('btn-pnp-save').addEventListener('click', () => { void savePnpResultToBrowser(); });
  document.getElementById('btn-pnp-reedit').addEventListener('click', () => reopenPnpForEditing());
  document.getElementById('btn-pnp-delete').addEventListener('click', (e) => {
    const btn = e.currentTarget;
    const id = state.activePresetId && presetsData.find((x) => x.id === state.activePresetId)?.userSaved
      ? state.activePresetId
      : state.pnpEditingId;
    if (!id) return;
    // 한 번 눌러 확인 글자를 보이고, 다시 눌러야 지운다
    if (btn.dataset.armed !== '1') {
      btn.dataset.armed = '1';
      btn.textContent = '한 번 더 누르면 지웁니다';
      setTimeout(() => {
        if (btn.dataset.armed === '1') {
          btn.dataset.armed = '';
          btn.textContent = '지우기';
        }
      }, 4000);
      return;
    }
    btn.dataset.armed = '';
    void deleteUserPreset(id);
  });

  document.getElementById('btn-pnp-bind-lm').addEventListener('click', () => {
    const key = document.getElementById('sel-pnp-landmark').value;
    if (!key || !landmarks3dData) {
      toast('드롭다운에서 3D 기준점을 선택하거나 3D 화면의 파란 핀(⊕)을 클릭하세요.');
      return;
    }
    for (const grp of (landmarks3dData.groups || [])) {
      if (grp.points?.[key]) {
        const ptItem = grp.points[key];
        const resolvedBid = resolveLandmarkBuildingId(grp, key, ptItem);
        const wPos = getWorldAnchorPoint(ptItem.pos, { buildingId: resolvedBid, key, refGroundY: ptItem.refGroundY });
        const eraAdjPos = worldPointToRawAnchor(wPos, { buildingId: resolvedBid, key });
        bindPendingUVTo3DPoint(key, ptItem.label, eraAdjPos, resolvedBid);
        return;
      }
    }
  });

  document.getElementById('btn-pnp-solve').addEventListener('click', () => {
    try {
      runInteractivePnpSolve();
    } catch (err) {
      toast(err?.message || '촬영 위치 계산에 실패했습니다.');
    }
  });

  document.getElementById('btn-pnp-undo').addEventListener('click', () => {
    if (state.pnpPendingUV) state.pnpPendingUV = null;
    else state.pnpPairs.pop();
    renderPnpThumbMarkers();
  });

  window.addEventListener('dragover', (e) => e.preventDefault());
  window.addEventListener('drop', (e) => {
    e.preventDefault();
    const file = e.dataTransfer?.files?.[0];
    if (file && file.type.startsWith('image/')) {
      const objUrl = rememberUploadObjectUrl(file);
      state.pnpPhotoBlob = file;
      openPnpCalibrator(objUrl, file.name);
      toast(`드롭한 사진 불러옴: ${file.name}`);
    }
  });

  document.getElementById('rng-photo-alpha').addEventListener('input', (e) => {
    const v = parseFloat(e.target.value);
    document.getElementById('val-photo-alpha').textContent = `${Math.round(v * 100)}%`;
    if (state.photoBlendMode !== 'alpha') {
      state.photoBlendMode = 'alpha';
    }
    applyPhotoBlendVisuals();
  });

  function unlockLocked1PForManualCamera() {
    if (state.photoOverlayActive && state.photoViewMode === 'first_person' && state.activePresetId && !state.userHasOrbitedFromAnchor) {
      state.userHasOrbitedFromAnchor = true;
      controls.enabled = true;
      restoreStandardProjection();
      updatePhotoStageBadge();
    }
  }

  document.getElementById('rng-fov').addEventListener('input', (e) => {
    const v = parseFloat(e.target.value);
    document.getElementById('val-fov').textContent = `${v}°`;
    camera.fov = v;
    unlockLocked1PForManualCamera();
    camera.updateProjectionMatrix();
  });

  document.getElementById('rng-eye-agl').addEventListener('input', (e) => {
    const agl = parseFloat(e.target.value);
    document.getElementById('val-eye-agl').textContent = `+${agl.toFixed(1)}m`;
    unlockLocked1PForManualCamera();
    camera.position.y = getWorldY(camera.position.x, camera.position.z) + agl;
  });

  document.getElementById('btn-eye-walk').addEventListener('click', () => {
    unlockLocked1PForManualCamera();
    const gy = getWorldY(camera.position.x, camera.position.z);
    flyCamera(
      new THREE.Vector3(camera.position.x, gy + 1.65, camera.position.z),
      new THREE.Vector3(controls.target.x, getWorldY(controls.target.x, controls.target.z) + 12.0, controls.target.z),
      camera.fov,
      500
    );
    toast('카메라 높이를 현재 지점 지면 +1.65m 보행자 눈높이로 조정했습니다.');
  });

  document.getElementById('btn-toggle-grid').addEventListener('click', () => {
    document.getElementById('photo-grid-svg').classList.toggle('hidden');
  });

  // Quick viewpoints always dismiss any stuck photo overlay cleanly!
  const showPanelsBtn = document.getElementById('btn-show-panels');
  const setPanelsHidden = (hide) => { document.body.classList.toggle('panels-collapsed', hide); showPanelsBtn.classList.toggle('hidden', !hide); layoutPhotoStageBox(); };
  document.getElementById('btn-only-map').addEventListener('click', () => setPanelsHidden(true));
  showPanelsBtn.addEventListener('click', () => setPanelsHidden(false));
  explorer?.wire();
  if (explorer) wireAsk({ data: explorer.askData, escapeHtml });
}

// index.html 머리에서 먼저 받기 시작한 요청이 있으면 그것을 이어받는다
function earlyFetch(url) {
  const key = url.startsWith('./') ? url : `./${url}`;
  const early = window.__early?.[key];
  if (early) {
    delete window.__early[key];
    return early;
  }
  return fetch(url, { cache: 'no-cache' });
}

async function fetchCoreJson(url) {
  let resp;
  try {
    resp = await earlyFetch(url);
  } catch (err) {
    throw new Error(`${url} (${err?.message || '네트워크 요청 실패'})`);
  }
  if (!resp.ok) {
    throw new Error(`${url} (HTTP ${resp.status})`);
  }
  return resp.json();
}

async function init() {
  setLoadingStatus('지형 · 건물 · 고사진 메타데이터 불러오는 중...');
  const [demRes, bRes, vRes, pRes, mRes, lmRes, verRes, mcRes, excRes, madRes, conRes, inscRes, rptRes, dlRes, clkRes, intRes, medIntRes, ndlGuideRes, searchNamesRes] = await Promise.all([
    fetchCoreJson('./data/dem_grid.json'),
    fetchCoreJson('./data/buildings.json'),
    fetchCoreJson('./data/vectors.json'),
    fetchCoreJson('./data/photo_presets.json'),
    earlyFetch('./assets/models/manifest.json').then((r) => (r.ok ? r.json() : { models: {} })).catch(() => ({ models: {} })),
    earlyFetch('./data/landmarks_3d.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/archive_version.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/map_calibration_metrics.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/excavation_zones.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/madeungsan_1906_legend.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/contents.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/inscriptions.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/reports.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/download_links.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/clock_visibility_1908.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/daehan_main_interior_1908.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/daehan_med_school_interior_1909.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/ndl_search_guide.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
    earlyFetch('./data/search_names.json').then((r) => (r.ok ? r.json() : null)).catch(() => null),
  ]);
  demData = demRes;
  let loadedPeriods = false;
  try {
    const tpResp = await earlyFetch('./data/terrain_periods.json');
    if (tpResp.ok) {
      const tp = await tpResp.json();
      if (Array.isArray(tp.rows) && tp.rows.length > 0 && (!tp.nx || tp.nx === demData.nx) && (!tp.nz || tp.nz === demData.nz)) {
        let baseHeights = null;
        const patchRows = [];
        for (const row of tp.rows) {
          let resolvedHeights = null;
          let resolvedCells = null;
          if (typeof row.cells === 'string') {
            const relPath = row.cells.startsWith('./') ? row.cells : `./${row.cells}`;
            const rResp = await earlyFetch(relPath);
            if (!rResp.ok) throw new Error(`terrain row file failed: ${relPath}`);
            const rData = await rResp.json();
            if (Array.isArray(rData.heights) && rData.heights.length === demData.heights.length && rData.nx === demData.nx && rData.nz === demData.nz) {
              resolvedHeights = rData.heights;
            } else if (Array.isArray(rData.cells)) {
              resolvedCells = rData.cells;
            }
          } else if (Array.isArray(row.cells)) {
            resolvedCells = row.cells;
          }
          const isBase = row.role === 'base' || (row.year_from == null && row.year_to == null && resolvedHeights);
          if (isBase && resolvedHeights && !baseHeights) {
            baseHeights = resolvedHeights;
          } else if (resolvedHeights || resolvedCells) {
            patchRows.push({
              zone: row.zone || '',
              year_from: row.year_from ?? null,
              year_to: row.year_to ?? null,
              resolvedHeights,
              resolvedCells,
            });
          }
        }
        if (baseHeights) {
          const eraDefaultYear = (tp.era_default_year && typeof tp.era_default_year === 'object')
            ? { ...ERA_DEFAULT_YEAR, ...Object.fromEntries(Object.entries(tp.era_default_year).map(([k, v]) => [Number(k), Number(v)])) }
            : { ...ERA_DEFAULT_YEAR };
          const eraBounds = Array.isArray(tp.era_bounds) && tp.era_bounds.length
            ? (tp.era_bounds.some((b) => Number(b.era) === 0) ? tp.era_bounds : [{ era: 0, max_year: 1907 }, ...tp.era_bounds])
            : DEFAULT_ERA_BOUNDS;
          demData.terrainPeriods = { baseHeights, patchRows, eraDefaultYear, eraBounds, cache: new Map() };
          loadedPeriods = true;
        }
      }
    }
  } catch (err) {
    console.warn('연도별 땅 대장(terrain_periods.json)을 읽지 못해 이전 방식으로 돌아갑니다', err);
  }
  if (!loadedPeriods) {
    try {
      const patchResp = await fetch('./data/dem_pre1978_patch.json', { cache: 'no-cache' });
      if (patchResp.ok) {
        const patch = await patchResp.json();
        if (patch.nx === demData.nx && patch.nz === demData.nz && Array.isArray(patch.cells)) {
          const old = demData.heights.slice();
          for (const [idx, h] of patch.cells) old[idx] = h;
          demData.heightsPre1978 = old;
          demData.pre1978Eras = patch.eras || [];
          demData.heightsByEra = {};
          for (const [eraKey, idxs] of Object.entries(patch.extraEras || {})) {
            const h = demData.heights.slice();
            for (const idx of idxs) h[idx] = old[idx];
            demData.heightsByEra[Number(eraKey)] = h;
          }
        }
      }
    } catch (err) {
      console.warn('옛 땅 높이 덧자료를 읽지 못했습니다', err);
    }
    try {
      const nowResp = await earlyFetch('./data/terrain_now_2023.json');
      if (nowResp.ok) {
        const tn = await nowResp.json();
        if (tn.nx === demData.nx && tn.nz === demData.nz && Array.isArray(tn.heights) && tn.heights.length === demData.heights.length) {
          demData.heightsNow = tn.heights;
          demData.nowEras = tn.eras || [];
        }
      }
    } catch (err) {
      console.warn('6·7기 땅 높이(terrain_now_2023.json)를 읽지 못해 지금 땅 자료를 그대로 씁니다', err);
    }
  }
  try {
    const northResp = await fetch('./data/terrain_north_changgyeong.json');
    if (northResp.ok) demData.north = await northResp.json();
  } catch (err) {
    console.warn('창경원 북쪽 땅 높이를 읽지 못했습니다', err);
  }
  buildingsData = bRes;
  vectorsData = vRes;
  presetsData = [...pRes].sort((a, b) => Number(a.year) - Number(b.year));
  modelsManifest = mRes;
  landmarks3dData = lmRes;
  archiveVersionData = verRes;
  mapCalibMetrics = mcRes;
  syncMapLayerSelectLabels();
  excavationData = excRes;
  downloadLinksData = dlRes;
  madeungsanData = madRes;
  clockVisData = clkRes;
  mainInteriorData = intRes;
  medSchoolInteriorData = medIntRes;
  contentsData = conRes;
  inscriptionsData = inscRes;
  reportsData = rptRes;
  // 주소에 시대가 적혀 있으면 그 시대로 시작한다(#era=5). 처음 시대의 모델과 바탕 지도는 화면을 짓는 동안 함께 받는다.
  const hashEra = Number(new URLSearchParams(location.hash.replace(/^#/, '')).get('era') ?? NaN);
  const startEra = Number.isInteger(hashEra) && hashEra >= 0 && hashEra <= 7 ? hashEra : INITIAL_ERA;
  if (startEra !== INITIAL_ERA) {
    state.era = startEra;
    state.mapLayer = defaultMapForEra(startEra);
  }
  glbCache = new Map();
  void ensureEraModelsLoaded(startEra);
  loadMapTex(state.mapLayer);
  const buildingMap = new Map(buildingsData.map((b) => [b.id, b]));
  const peopleData = await fetch('./data/people_relations.json', { cache: 'no-cache' }).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  explorer = createExplorer({
    state,
    escapeHtml,
    people: peopleData,
    contents: contentsData,
    inscriptions: inscriptionsData,
    reports: reportsData,
    ndlGuide: ndlGuideRes,
    searchNames: searchNamesRes,
    originals: downloadLinksData?.contents,
    buildings: buildingsData,
    excavationZones: excavationData?.zones,
    presets: () => presetsData,
    ready: () => Boolean(buildingsSys),
    buildingById: (id) => buildingMap.get(id) || null,
    isBuildingListed: isBuildingListedInEra,
    isBuildingActive: (b) => isBuildingActiveInEra(b, state.era, getTerrainYear(state.era)),
    categoryName: (c) => CATEGORY_BADGE_KO[c] || '건물',
    presetEra: getPresetEra,
    presetPrefix: formatPresetListPrefix,
    presetYearFull: formatPresetYearFull,
    eraOfYear: (year) => (demData?.terrainPeriods?.eraBounds || DEFAULT_ERA_BOUNDS).find((b) => b.max_year == null || year <= b.max_year)?.era ?? null,
    setTab: setLeftIndexTab,
    setEra,
    setSubYear: setEraSubYear,
    goToBuilding,
    focusContent,
    focusInscription,
    clearSelection,
    leavePhoto: () => clearPhotoOverlay(true),
    activatePhoto: activatePhotoPreset,
    selectZone: (id) => selectExcavationZone(id, true),
    renderExcavationList,
    setExcavationVisible,
    hasClockVisibility: () => Boolean(clockVisData),
    toggleClockVisibility: () => setClockVisibilityVisible(!state.showClockVisibility),
    setClockVisibility: (on) => setClockVisibilityVisible(on),
    hasMainInterior: () => Boolean(mainInteriorData),
    toggleMainInterior: () => setMainInteriorVisible(!(state.showMainInterior && state.activeInteriorId !== 'charity_ward_sw_1916')),
    setMainInterior: (on) => setMainInteriorVisible(on),
    hasMedSchoolInterior: () => isMedSchoolInteriorContext(),
    toggleMedSchoolInterior: () => setMedSchoolInteriorVisible(!(state.showMainInterior && state.activeInteriorId === 'charity_ward_sw_1916')),
    setMedSchoolInterior: (on) => setMedSchoolInteriorVisible(on),
    setPhotoMarkers: (on) => {
      state.showFrustums = Boolean(on);
      document.getElementById('chk-frustums').checked = state.showFrustums;
      updateEraVisibility();
    },
    onLayout: () => { layoutPhotoStageBox(); syncMapCenter(); },
    mapMetrics: () => mapCalibMetrics,
    defaultMapForEra: (eraNum) => defaultMapForEra(eraNum),
    toast,
    setMapLayer: (key) => { state.savedMapBeforePhoto = null; setMapLayer(key); },
    flyHome: () => flyHomeView(),
    // 지금 지도를 보는 시점과, 적어 둔 시점으로 돌아가기(다른 것을 열었다가 돌아올 때 쓴다)
    cameraView: () => ({ pos: camera.position.toArray(), tgt: controls.target.toArray(), fov: camera.fov }),
    flyTo: (v) => { if (v?.pos && v?.tgt) flyCamera(new THREE.Vector3(...v.pos), new THREE.Vector3(...v.tgt), v.fov || 38, 500); },
  });
  const eraButtonsCount = document.querySelectorAll('.era-btn').length;
  const brandSubEl = document.getElementById('brand-sub-summary');
  if (brandSubEl) {
    brandSubEl.textContent = `${eraButtonsCount}개 시대 건물 ${buildingsData.length.toLocaleString('ko-KR')}동을 실제 땅 높이 위에 세우고, 옛 사진 ${presetsData.length}장을 찍힌 자리에서 겹쳐 봅니다`;
  }
  if (archiveVersionData) {
    const verStr = String(archiveVersionData.version || '1.0.1');
    const edPrefix = archiveVersionData.edition ? archiveVersionData.edition.split(' ')[0] : `제${verStr}판`;
    const bBadge = document.getElementById('brand-edition-badge');
    if (bBadge) {
      bBadge.textContent = `사적 서울 대한의원 · 1906년～현재 · ${edPrefix}`;
      bBadge.title = `${archiveVersionData.edition} · ${archiveVersionData.editionCode} (${archiveVersionData.releasedAt})`;
      const pv = document.getElementById('page-version');
      if (pv) pv.textContent = `${edPrefix} · ${String(archiveVersionData.releasedAt || '').slice(0, 16).replace('T', ' ')}`;
    }
  }
  // 건물 모델은 화면을 띄운 뒤에도 이어서 받는다(ensureEraModelsLoaded 가 받은 것부터 세운다).
  // 목록·검색·보고서는 모델을 기다리지 않고 바로 쓸 수 있다.

  const container = document.getElementById('webgl-container');
  scene = new THREE.Scene();
  scene.background = new THREE.Color(0xdbe1e2);
  scene.fog = new THREE.FogExp2(0xe4dfd4, 0.00038);

  camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 2.0, 16000);
  camera.position.set(...homeViewForEra(startEra).pos);

  renderer = new THREE.WebGLRenderer({ antialias: true, logarithmicDepthBuffer: true, stencil: true });
  renderer.localClippingEnabled = true;
  renderer.setSize(window.innerWidth, window.innerHeight);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  container.appendChild(renderer.domElement);

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.32;
  pmrem.dispose();

  labelRenderer = new CSS2DRenderer();
  labelRenderer.setSize(window.innerWidth, window.innerHeight);
  labelRenderer.domElement.style.position = 'absolute';
  labelRenderer.domElement.style.top = '0';
  labelRenderer.domElement.style.pointerEvents = 'none';
  container.appendChild(labelRenderer.domElement);

  // 이름표 위에서 시작한 끌기와 휠도 지도로 넘긴다. 끌지 않고 누르면 전처럼 이름표가 눌린다
  let labelDown = null;
  labelRenderer.domElement.addEventListener('wheel', (e) => { e.preventDefault(); renderer.domElement.dispatchEvent(new WheelEvent('wheel', e)); }, { passive: false });
  labelRenderer.domElement.addEventListener('contextmenu', (e) => e.preventDefault());
  labelRenderer.domElement.addEventListener('pointerdown', (e) => { labelDown = e; });
  window.addEventListener('pointerup', () => { labelDown = null; }, true);
  window.addEventListener('pointermove', (e) => {
    if (!labelDown || Math.hypot(e.clientX - labelDown.clientX, e.clientY - labelDown.clientY) <= 5) return;
    const d = labelDown; labelDown = null;
    renderer.domElement.dispatchEvent(new PointerEvent('pointerdown', d));
  }, true);

  let groundLag = 0, groundFollow = false, aimZoomAtCursor = null;
  let orbitAnim = null;
  controls = new OrbitControls(camera, renderer.domElement);
  controls.target.set(...homeViewForEra(startEra).tgt);
  if (startEra === 0) state.era0Opened = true;
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.maxPolarAngle = Math.PI * 0.72;
  controls.minDistance = 10;
  controls.maxDistance = 4000;
  // 지도 사이트와 같은 조작: 왼쪽 끌기 = 지도를 잡아 옮기기, 휠 = 커서가 있는 곳으로 다가가기, 오른쪽 끌기 = 화면 가운데를 중심으로 돌리기
  controls.mouseButtons = { LEFT: THREE.MOUSE.PAN, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: THREE.MOUSE.ROTATE };
  controls.touches = { ONE: THREE.TOUCH.PAN, TWO: THREE.TOUCH.DOLLY_ROTATE };
  controls.zoomToCursor = true;
  const viewRay = new THREE.Raycaster();
  const ndcAt = (x, y) => new THREE.Vector2((x / window.innerWidth) * 2 - 1, -(y / window.innerHeight) * 2 + 1);
  const camHeight = () => camera.position.y - getWorldY(camera.position.x, camera.position.z);
  // 보는 방향은 그대로 두고, 다가가거나 도는 기준이 되는 거리만 바꾼다
  const setTargetDistance = (d) => {
    controls.target.copy(camera.position).addScaledVector(camera.getWorldDirection(new THREE.Vector3()), Math.max(controls.minDistance, d));
  };
  const groundDistanceAt = (ndc) => {
    viewRay.setFromCamera(ndc, camera);
    return viewRay.intersectObjects(groundTargets(), false)[0]?.distance ?? null;
  };
  // 도는 중심: 고른 건물이 화면 가운데에 있으면 그 건물, 아니면 화면 가운데에 보이는 건물이나 땅
  const pivotDistance = () => {
    const dir = camera.getWorldDirection(new THREE.Vector3());
    const sel = state.selectedId && buildingsSys.meshItems.find((m) => m.b.id === state.selectedId && m.group.visible);
    if (sel) {
      const [x, z] = sel.b.center, c = new THREE.Vector3(x, getWorldY(x, z) + (sel.b.height || 6) / 2, z).sub(camera.position);
      const along = c.dot(dir), off = Math.sqrt(Math.max(0, c.lengthSq() - along * along));
      if (along > 0 && off < Math.max(12, Math.sqrt(sel.b.area || 0) * 0.7)) return along;
    }
    viewRay.setFromCamera(new THREE.Vector2(0, 0), camera);
    const b = viewRay.intersectObjects(buildingsSys.root.children, true).find(isVisibleSolidBuildingHit);
    const d = Math.min(b?.distance ?? Infinity, viewRay.intersectObjects(groundTargets(), false)[0]?.distance ?? Infinity);
    return Math.min(d, Math.max(camHeight() * 6, 25));
  };
  let lastZoomAim = 0;
  aimZoomAtCursor = (e) => {
    const now = performance.now(), idle = now - lastZoomAim > 120;
    lastZoomAim = now; groundFollow = false;
    if (!idle) return;
    const d = groundDistanceAt(ndcAt(e.clientX, e.clientY));
    if (d != null) setTargetDistance(Math.min(d, controls.maxDistance));
  };
  renderer.domElement.addEventListener('pointerdown', (e) => {
    groundFollow = false;
    if (!controls.enabled || (e.button !== 2 && !e.shiftKey && !e.ctrlKey && !e.metaKey)) return;
    setTargetDistance(pivotDistance());
  }, { capture: true });
  // 오른쪽 아래 단추: 마우스 조작을 몰라도 화면 가운데를 중심으로 돌리고, 기울이고, 가까이 간다
  let headingBeforeTop = null;
  const moveView = ({ turn = 0, scale = 1, north = false, polar = null, theta = null, ms = 350 }) => {
    // 옛 사진을 찍은 시점에 고정해 보는 동안에는 휠과 같이 사진을 키우고 줄인다
    if (scale !== 1 && state.photoOverlayActive && state.photoViewMode === 'first_person' && state.activePresetId && !state.userHasOrbitedFromAnchor) {
      state.photoZoom = Math.max(1.0, Math.min(2.8, state.photoZoom * (scale < 1 ? 1.2 : 1 / 1.2)));
      layoutPhotoStageBox();
      return;
    }
    clearPhotoOverlay(true);
    if (flyAnim) { camera.position.copy(flyAnim.toPos); controls.target.copy(flyAnim.toTarget); flyAnim = null; camera.lookAt(controls.target); camera.updateMatrixWorld(); }
    setTargetDistance(pivotDistance());
    const tgt = controls.target.clone(), sp = new THREE.Spherical().setFromVector3(camera.position.clone().sub(tgt));
    const from = sp.clone();
    sp.theta = north ? 0 : sp.theta + turn * Math.PI / 180;
    if (north) sp.theta = Math.abs(from.theta) > Math.PI ? Math.sign(from.theta) * 2 * Math.PI : 0;
    if (polar != null) sp.phi = polar;
    if (theta != null) sp.theta = from.theta + Math.atan2(Math.sin(theta - from.theta), Math.cos(theta - from.theta)); // 가까운 쪽으로 돈다
    sp.radius = THREE.MathUtils.clamp(sp.radius * scale, controls.minDistance, controls.maxDistance);
    orbitAnim = { tgt, from, to: sp, start: performance.now(), durationMs: ms };
  };
  const navs = { 'nav-ccw': () => moveView({ turn: -30 }), 'nav-cw': () => moveView({ turn: 30 }), 'nav-north': () => moveView({ north: true }), 'nav-in': () => moveView({ scale: 0.65 }), 'nav-out': () => moveView({ scale: 1 / 0.65 }),
    'nav-tilt': () => {
      const now = new THREE.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
      if (now.phi < 15 * Math.PI / 180) { moveView({ polar: 50 * Math.PI / 180, theta: headingBeforeTop ?? now.theta, ms: 700 }); headingBeforeTop = null; }
      else { headingBeforeTop = now.theta; moveView({ polar: 0.02, north: true, ms: 700 }); }
    }, 'nav-home': () => { clearPhotoOverlay(true); orbitAnim = null; flyHomeView(); } };
  for (const [id, fn] of Object.entries(navs)) document.getElementById(id).addEventListener('click', fn);
  controls.addEventListener('start', () => {
    // 돌리다가 땅속이나 하늘만 보이게 되지 않게, 지평선 아래로는 내려가지 않는다(이미 내려가 있으면 그 각도까지)
    controls.maxPolarAngle = Math.max(controls.getPolarAngle(), Math.PI * 0.49);
    orbitAnim = null; renderer.domElement.classList.add('grabbing'); });
  controls.addEventListener('end', () => renderer.domElement.classList.remove('grabbing'));
  renderer.domElement.classList.add('grab');
  // 누른 곳의 땅이 커서를 따라오게 옮긴다. 지평선 가까이와 눈높이에서는 너무 많이 또는 너무 적게 옮겨지지 않게 막는다
  const groundSpot = (pt, h) => {
    viewRay.setFromCamera(ndcAt(pt.x, pt.y), camera);
    const r = viewRay.ray.direction;
    return new THREE.Vector3(r.x, 0, r.z).multiplyScalar(h / Math.max(-r.y, 0.08));
  };
  controls._pan = function () {
    groundFollow = true;
    const h = Math.max(camera.position.y - getWorldY(this.target.x, this.target.z), 6);
    this._panOffset.add(groundSpot(this._panStart, h)).sub(groundSpot(this._panEnd, h));
  };
  controls.update();

  // Locked 1st-person photo zoom (scales photo + Shift-Lens f_px 1:1) & intentional >6px drag unlock
  let dragStart = null;
  renderer.domElement.addEventListener('wheel', (e) => {
    if (state.photoOverlayActive && state.photoViewMode === 'first_person' && state.activePresetId && !state.userHasOrbitedFromAnchor) {
      e.preventDefault();
      e.stopImmediatePropagation();
      flyAnim = null;
      const factor = e.deltaY < 0 ? 1.10 : 0.91;
      state.photoZoom = Math.max(1.0, Math.min(2.8, state.photoZoom * factor));
      layoutPhotoStageBox();
      return;
    }
    flyAnim = null; orbitAnim = null;
    aimZoomAtCursor(e);
  }, { passive: false, capture: true });

  renderer.domElement.addEventListener('pointerdown', (e) => {
    flyAnim = null;
    dragStart = { x: e.clientX, y: e.clientY };
  }, { capture: true });

  window.addEventListener('pointermove', (e) => {
    if (!dragStart) return;
    if (state.photoOverlayActive && state.photoViewMode === 'first_person' && state.activePresetId && !state.userHasOrbitedFromAnchor) {
      if (Math.hypot(e.clientX - dragStart.x, e.clientY - dragStart.y) > 6) {
        state.userHasOrbitedFromAnchor = true;
        controls.enabled = true;
        const ap = presetsData.find((x) => x.id === state.activePresetId);
        if (ap) camera.fov = ap.fov;
        restoreStandardProjection();
        updatePhotoStageBadge();
      }
    }
  });
  window.addEventListener('pointerup', () => { dragStart = null; });

  // Auto-dismiss preset photo overlay ONLY when user explicitly unchecks '이동시 유지' and moves far away
  controls.addEventListener('change', () => {
    if (!flyAnim && state.photoOverlayActive && state.activePresetId && !state.photoLockOnMove && state.presetAnchorPos) {
      const moved = camera.position.distanceTo(state.presetAnchorPos);
      const tgtMoved = controls.target.distanceTo(state.presetAnchorTgt);
      if (moved > 45.0 || tgtMoved > 45.0) {
        clearPhotoOverlay(true);
        toast('카메라 원거리 이동으로 고사진 중첩이 해제되었습니다.');
      }
    }
  });

  // Sunlight & warm architectural fill
  const hemi = new THREE.HemisphereLight(0xf6f9fc, 0x7a6e5b, 0.96);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff4e0, 1.72);
  sun.position.set(-280, 420, 260);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.camera.left = -520;
  sun.shadow.camera.right = 760;
  sun.shadow.camera.top = 480;
  sun.shadow.camera.bottom = -480;
  sun.shadow.camera.near = 50;
  sun.shadow.camera.far = 1400;
  sun.shadow.bias = -0.0005;
  scene.add(sun);

  const mats = createBuildingMaterials();
  currentBuildingMats = mats;
  buildTerrain();
  buildMountainBackdrop();
  buildingsSys = buildAllBuildings(buildingsData, mats, getWorldY, glbCache, modelsManifest?.models || null);
  scene.add(buildingsSys.root);
  rebuildRoads();
  rebuildWallsAndTrees(mats);
  rebuildPalaceStone();
  await loadDaehanFrontPlaza();
  buildFrustums();
  rebuildExcavation();
  rebuildMadeungsanOverlay();
  rebuildClockVisibilityOverlay();
  rebuildMainInterior();
  wireUI(mats);

  // Raycast left-click to select/deselect buildings & double-click ground to focus
  const raycaster = new THREE.Raycaster();
  const pointer = new THREE.Vector2();
  let downPos = null;
  renderer.domElement.addEventListener('pointerdown', (e) => {
    downPos = e.button === 0 ? { x: e.clientX, y: e.clientY } : null;
  });
  let _clockProbeLastMs = 0;
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (e.buttons !== 0 || state.photoOverlayActive || state.activePresetId || state.pnpActive) return;
    const activeIntSys = getInteriorSysById(getActiveInteriorId());
    if (activeIntSys) {
      const now = performance.now();
      if (now - _clockProbeLastMs < 50) return;
      _clockProbeLastMs = now;
      pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
      raycaster.setFromCamera(pointer, camera);
      const ihits = raycaster.intersectObjects(activeIntSys.getActivePickables(), false);
      const rid = ihits[0]?.object?.userData?.interiorRoomId || null;
      activeIntSys.setHoveredRoom(rid);
      renderer.domElement.style.cursor = rid ? 'pointer' : '';
      return;
    }
    if (!clockVisSys || !isClockVisibilityActive()) return;
    const now = performance.now();
    if (now - _clockProbeLastMs < 60) return;
    _clockProbeLastMs = now;
    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObject(terrainMesh);
    const probeEl = document.getElementById('clock-vis-probe');
    if (!probeEl) return;
    if (!hits.length) {
      probeEl.textContent = '지도 위에 커서를 두면 직선거리와 가시 구역을 표시합니다.';
      return;
    }
    const pt = hits[0].point;
    const sample = clockVisSys.sampleAt(pt.x, pt.z);
    if (!sample) {
      probeEl.textContent = '계산 격자 범위 밖입니다.';
      return;
    }
    probeEl.innerHTML = `커서 지점: <strong>직선 ${Math.round(sample.distM)}m · ${escapeHtml(sample.dirKo)}</strong> — ${escapeHtml(sample.subLabel)}`;
  });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (e.button !== 0 || !downPos) {
      downPos = null;
      return;
    }
    const moved = Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y);
    downPos = null;
    if (moved > 5) return;
    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const activeIntSysClick = !state.pnpActive ? getInteriorSysById(getActiveInteriorId()) : null;
    if (activeIntSysClick) {
      const ihits = raycaster.intersectObjects(activeIntSysClick.getActivePickables(), false);
      const rid = ihits[0]?.object?.userData?.interiorRoomId || null;
      if (rid) {
        selectMainInteriorRoom(rid, false);
        return;
      }
    }
    const hits = raycaster.intersectObjects(buildingsSys.root.children, true);
    if (state.pnpActive && state.pnpPendingUV) {
      const solidHit = hits.find(isVisibleSolidBuildingHit);
      if (solidHit) {
        // 누른 자리 가까이(화면 14px 안, 3D 4m 안)에 모델 꼭짓점이 있으면 그 꼭짓점(실제 모서리)에 붙인다
        let pt = solidHit.point.clone();
        let snapped = false;
        const geo = solidHit.object.geometry;
        const posAttr = geo?.attributes?.position;
        if (posAttr && !solidHit.object.isInstancedMesh) {
          const idxs = posAttr.count <= 20000
            ? Array.from({ length: posAttr.count }, (_, i) => i)
            : (solidHit.face ? [solidHit.face.a, solidHit.face.b, solidHit.face.c] : []);
          const v = new THREE.Vector3();
          const sv = new THREE.Vector3();
          let best = null;
          let bestD = Infinity;
          for (const i of idxs) {
            v.fromBufferAttribute(posAttr, i).applyMatrix4(solidHit.object.matrixWorld);
            if (v.distanceTo(solidHit.point) > 4.0) continue;
            sv.copy(v).project(camera);
            if (sv.z > 1) continue;
            const d = Math.hypot((sv.x * 0.5 + 0.5) * window.innerWidth - e.clientX, (-sv.y * 0.5 + 0.5) * window.innerHeight - e.clientY);
            if (d < bestD) { bestD = d; best = v.clone(); }
          }
          if (best && bestD <= 14) { pt = best; snapped = true; }
        }
        let hitCur = solidHit.object;
        while (hitCur && !hitCur.userData?.buildingId) hitCur = hitCur.parent;
        const hitBid = hitCur?.userData?.buildingId || null;
        const rawPos = worldPointToRawAnchor(pt, { buildingId: hitBid });
        const hitBldg = hitBid ? buildingsData.find((x) => x.id === hitBid) : null;
        const baseName = hitBldg ? (hitBldg.eraNames?.[`era${state.era}`] || hitBldg.name).split(' (')[0] : '3D 건물';
        const hitName = snapped ? `${baseName} 모서리` : `${baseName} 벽면 한 점(모서리 아님)`;
        bindPendingUVTo3DPoint(`mesh_${state.pnpPairs.length + 1}`, hitName, rawPos, hitBid);
        if (!snapped) toast('누른 자리 가까이에 건물 모서리가 없어 벽면 한 점으로 연결했습니다. 사진과 같은 모서리를 누르면 더 정확합니다.');
        return;
      }
    }
    const selectHit = hits.find(isVisibleSolidBuildingHit);
    if (selectHit) {
      let cur = selectHit.object;
      while (cur && !cur.userData?.buildingId) cur = cur.parent;
      if (cur?.userData?.buildingId) {
        // 사진을 겹쳐 보는 중이 아니면 몸체를 눌러도 그 건물 쪽으로 옮겨 간다
        selectBuilding(cur.userData.buildingId, !state.activePresetId && !state.photoOverlayActive);
        return;
      }
    }
    if (state.showExcavation && excavationSys && !state.pnpActive && !state.photoOverlayActive && !state.activePresetId) {
      const excHits = raycaster.intersectObjects(excavationSys.clickableMeshes, false)
        .filter((h) => h.object?.parent?.visible && excavationSys.root.visible);
      if (excHits.length) {
        excHits.sort((a, b) => (b.object.userData?.drawIdx ?? 0) - (a.object.userData?.drawIdx ?? 0));
        const zid = excHits[0].object.userData?.excavationId;
        if (zid) {
          selectExcavationZone(zid, false);
          return;
        }
      }
    }
    if (!state.pnpActive && !state.photoOverlayActive && !state.activePresetId && (state.selectedId || state.selectedExcavationId)) {
      clearSelection();
    }
  });

  renderer.domElement.addEventListener('dblclick', (e) => {
    if (state.pnpActive) return;
    clearPhotoOverlay(true);
    pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
    pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(groundTargets(), false);
    if (hits.length) {
      const pt = hits[0].point;
      flyCamera(camera.position.clone(), new THREE.Vector3(pt.x, pt.y + 4, pt.z), null, 450);
    }
  });

  for (const item of buildingsSys.meshItems) {
    if (item.pinEl) {
      item.pinEl.addEventListener('click', (e) => {
        e.stopPropagation();
        if (state.activePresetId) selectBuilding(item.b.id, false, true);
        else selectBuilding(item.b.id, true);
      });
    }
  }

  window.addEventListener('resize', () => {
    renderer.setSize(window.innerWidth, window.innerHeight);
    labelRenderer.setSize(window.innerWidth, window.innerHeight);
    layoutPhotoStageBox();
    if (!applyCalibratedPhotoProjection()) {
      restoreStandardProjection();
    }
    syncPnpStageLayout();
  });

  setEra(startEra);
  syncGlbLoadWarningUI();
  syncPnpToolbarUi();
  syncPhotoControlState();
  void loadUserPresets();
  hideLoadingOverlay();
  // 주소에 적힌 시대와 항목이 있으면 그 화면을 연다
  explorer?.applyAddress();

  window.__APP__ = {
    state, setEra, setEraSubYear, setMapLayer, loadMapTex, evictOldestMapTex, formatMapCalibMeta, formatMapFallbackHint, syncMapLayerSelectLabels, syncMapEraHint, loadedMaps, MAX_CACHED_MAPS,
    ensureEraModelsLoaded, getSharedLoaderStats, getGlbLoadFailures,
    getTerrainYear, heightsForYear, heightsForCurrentState, formatPresetHeightBasis, wasDemolishedBeforeEra,
    shouldUseModernDaehanPlaza, shouldShowModernUpperMainPlaza, getWorldAnchorPoint, worldPointToRawAnchor, resolveLandmarkBuildingId,
    activatePhotoPreset, applyPresetEraComparison, handleEraTabClick, syncPresetCompareButtons,
    setPhotoViewMode, layoutPhotoStageBox, applyCalibratedPhotoProjection, drawLocatorMinimap,
    explorer, contentsData, inscriptionsData, reportsData, goToBuilding,
    clearPhotoOverlay, selectBuilding, clearSelection, flyCamera, camera, controls, scene, renderer,
    glbCache, modelsManifest, presetsData, buildingsData, vectorsData, excavationData, madeungsanData, clockVisData, mainInteriorData, medSchoolInteriorData,
    setExcavationVisible, setExcavationFilter, setLeftIndexTab, selectExcavationZone, flyToExcavationOverview,
    syncMadeungsanOverlayVisibility, setClockVisibilityVisible, flyToClockVisibilityOverview, syncClockVisibility,
    setMainInteriorVisible, setMedSchoolInteriorVisible, setMainInteriorMode, selectMainInteriorRoom, flyToMainInteriorView, syncMainInterior,
    mapRoadGroups, mapRoadLabelGroups,
    landmarks3dData, archiveVersionData, openPnpCalibrator, closePnpCalibrator, clearExternalPnpPhoto, runInteractivePnpSolve, bindPendingUVTo3DPoint,
    getPnpImageRect, setPnpZoom, savePnpResultToBrowser, deleteUserPreset, loadUserPresets, reopenPnpForEditing,
    get buildingsSys() { return buildingsSys; },
    get excavationSys() { return excavationSys; },
    get madeungsanSys() { return madeungsanSys; },
    get clockVisSys() { return clockVisSys; },
    get mainInteriorSys() { return mainInteriorSys; },
    get medSchoolInteriorSys() { return medSchoolInteriorSys; },
    get modernHospitalGroundsGroup() { return modernHospitalGroundsGroup; },
    get era7MainPlazaGroup() { return era7MainPlazaGroup; },
    get wallsGroup() { return wallsGroup; },
    get treesGroup() { return treesGroup; },
    get frustumsGroup() { return frustumsGroup; },
    get highlightBox() { return highlightBox; },
    get daehanPlazaGroup() { return daehanPlazaGroup; },
    get daehanPlazaNowGroup() { return daehanPlazaNowGroup; },
    get activeBeaconGroup() { return activeBeaconGroup; },
    get extraCalloutGroup() { return extraCalloutGroup; },
  };

  let _lastCamSig = '';
  let _lastMoveAt = 0;
  let _lastDrawAt = 0;
  window.addEventListener('pointerdown', () => { _lastMoveAt = performance.now(); }, true);
  window.addEventListener('pointermove', () => { _lastMoveAt = performance.now(); }, true);
  window.addEventListener('keydown', () => { _lastMoveAt = performance.now(); }, true);
  window.addEventListener('wheel', () => { _lastMoveAt = performance.now(); }, true);

  function animate(now) {
    requestAnimationFrame(animate);
    const isLocked1P = state.photoOverlayActive
      && state.photoViewMode === 'first_person'
      && Boolean(state.activePresetId)
      && !state.userHasOrbitedFromAnchor;

    if (flyAnim) {
      const t = Math.min(1, (now - flyAnim.start) / flyAnim.durationMs);
      const ease = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      camera.position.lerpVectors(flyAnim.fromPos, flyAnim.toPos, ease);
      controls.target.lerpVectors(flyAnim.fromTgt, flyAnim.toTarget, ease);
      if (flyAnim.toFov != null && !isLocked1P) {
        camera.fov = flyAnim.fromFov + (flyAnim.toFov - flyAnim.fromFov) * ease;
        restoreStandardProjection();
      }
      if (t >= 1) flyAnim = null;
    }

    if (orbitAnim && !flyAnim) {
      const t = Math.min(1, (now - orbitAnim.start) / orbitAnim.durationMs), e = 1 - Math.pow(1 - t, 3), { from, to, tgt } = orbitAnim, L = THREE.MathUtils.lerp;
      camera.position.setFromSpherical(new THREE.Spherical(L(from.radius, to.radius, e), L(from.phi, to.phi, e), L(from.theta, to.theta, e))).add(tgt);
      controls.target.copy(tgt);
      if (t >= 1) orbitAnim = null;
    }

    if (isLocked1P && state.presetAnchorPos && state.presetAnchorTgt) {
      controls.enabled = false;
      if (!flyAnim) {
        camera.position.copy(state.presetAnchorPos);
        controls.target.copy(state.presetAnchorTgt);
      }
      camera.up.set(0, 1, 0);
      camera.lookAt(controls.target);
      camera.updateMatrixWorld(true);
      applyCalibratedPhotoProjection();
    } else if (state.customOrthoLocked) {
      controls.enabled = false;
    } else {
      controls.enabled = true;
      const cx0 = camera.position.x, cz0 = camera.position.z;
      const g0 = getWorldY(cx0, cz0), low = camera.position.y - g0 < 40;
      controls.update();
      // 낮은 곳에서 옮겨 다닐 때는 땅이 높거나 낮아지는 만큼 보는 높이도 천천히 따라간다
      if (flyAnim || !groundFollow) groundLag = 0;
      else if (low && (camera.position.x !== cx0 || camera.position.z !== cz0)) groundLag += getWorldY(camera.position.x, camera.position.z) - g0;
      if (groundLag) {
        const step = Math.abs(groundLag) < 0.02 ? groundLag : groundLag * 0.15;
        groundLag -= step; controls.target.y += step; camera.position.y += step;
      }
      const groundFloor = getWorldY(camera.position.x, camera.position.z) + 1.1;
      if (camera.position.y < groundFloor) camera.position.y = groundFloor;
      const desiredNear = computeAdaptiveCameraNear();
      if (Math.abs(camera.near - desiredNear) > 0.25) {
        camera.near = desiredNear;
        camera.updateProjectionMatrix();
      }
      if (stepMapCenter()) _lastMoveAt = now;
    }

    // 시점이 2초 넘게 그대로이고 움직이는 것이 없으면 1초에 4번만 다시 그린다(탭을 여러 개 열어 둘 때 컴퓨터가 느려지지 않게)
    const camSig = `${camera.position.x.toFixed(3)},${camera.position.y.toFixed(3)},${camera.position.z.toFixed(3)},${controls.target.x.toFixed(3)},${controls.target.y.toFixed(3)},${controls.target.z.toFixed(3)},${camera.fov.toFixed(2)},${camera.zoom}`;
    if (camSig !== _lastCamSig || flyAnim || state.pnpActive) {
      _lastCamSig = camSig;
      _lastMoveAt = now;
    }
    const behindIntro = document.documentElement.classList.contains('intro-open'); // 첫 페이지에 가려 있는 동안은 1초에 1번만 그린다
    if ((behindIntro || now - _lastMoveAt > 2000) && now - _lastDrawAt < (behindIntro ? 1000 : 250)) return;
    _lastDrawAt = now;

    updateFrustumProximityCulling();
    updateLabelPinDeclutter();
    updateExcavationBadgeBounds();
    // 사진을 켰을 때 촬영 위치 30m 안의 꾸밈 나무(무작위 배치)는 그리지 않는다 — 0기 마등산실형도 구역 내 임의 나무도 숨겨 원도 송림·초지 기호만 표시
    if (treesGroup && state.showTrees) {
      const hideNear = Boolean(state.activePresetId);
      const inMad = isMadeungsanContext();
      for (const t of treesGroup.children) {
        if (inMad && t.userData?.hideInMadeungsan) {
          t.visible = false;
          continue;
        }
        const dx = t.position.x - camera.position.x;
        const dz = t.position.z - camera.position.z;
        t.visible = !t.userData.offCourt && !(hideNear && dx * dx + dz * dz < 900);
      }
    }
    renderer.render(scene, camera);
    labelRenderer.render(scene, camera);
    updateTelemetry();
  }
  requestAnimationFrame(animate);
}

init().catch((err) => {
  console.error('[Viewer Init Error]', err);
  setLoadingStatus(
    `<strong>아카이브 데이터를 불러오지 못했습니다.</strong><br/>실패 항목: <code>${escapeHtml(err?.message || String(err))}</code><br/>로컬 서버(<code>scripts/serve_viewer.sh</code>) 실행 경로와 데이터 파일을 확인해 주세요.`,
    true
  );
});
