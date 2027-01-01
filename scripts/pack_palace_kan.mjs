#!/usr/bin/env node
/** 동궐도형의 칸대로 그린 창경궁 건물(blender/arch_model_1903_seoul/palace_pack.py 의 geometry.bin·meta.json)을 GLB 1개로 묶는다.
 *  건물마다 노드 1개. 기와는 명정전 실측(국가유산청)의 지붕면을 편 무늬(palace_read/scan2/giwa.py)이고, 화강석과 나무·벽·창호의 색은 영희전 중삼문 모델(yonghuijeon_jungsammun)의 것이다.
 *  사용법: node scripts/pack_palace_kan.mjs <자료 폴더> <저장할 GLB> */
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module'; import {fileURLToPath} from 'node:url';
const R=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..'),rq=createRequire(path.join(R,'viewer/package.json'));
const {Document,NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS,KHRDracoMeshCompression}=rq('@gltf-transform/extensions'),{weld,dedup}=rq('@gltf-transform/functions'),draco=rq('draco3dgltf');
const [,,DIR,OUT]=process.argv,bin=fs.readFileSync(path.join(DIR,'geometry.bin')),meta=JSON.parse(fs.readFileSync(path.join(DIR,'meta.json')));
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule(),'draco3d.encoder':await draco.createEncoderModule()});
const doc=new Document(),buf=doc.createBuffer(),sc=doc.createScene('palace_kan'),T=n=>{const f=path.join(R,'viewer/assets/textures',n);return doc.createTexture(n.replace(/_[0-9a-f]{8}\.\w+$/,'')).setImage(fs.readFileSync(f)).setMimeType('image/png')};
const J=n=>doc.createTexture(n.replace('.jpg','')).setImage(fs.readFileSync(path.join(R,'out/palace_kan/scan2/tex',n))).setMimeType('image/jpeg');
const giwa=doc.createMaterial('Mat_GiwaScan').setBaseColorTexture(J('giwa_scan_albedo.jpg')).setNormalTexture(J('giwa_scan_normal.jpg')).setNormalScale(.6).setBaseColorFactor([.58,.58,.58,1]).setRoughnessFactor(.92).setMetallicFactor(0);
const stone=doc.createMaterial('Mat_Granite').setBaseColorTexture(T('granite_albedo_9506af8a.png')).setNormalTexture(T('granite_normal_75b53482.png')).setRoughnessFactor(.95).setMetallicFactor(0);
const brick=doc.createMaterial('Mat_Brick').setBaseColorTexture(stone.getBaseColorTexture()).setNormalTexture(stone.getNormalTexture()).setBaseColorFactor([.50,.48,.45,1]).setRoughnessFactor(.95).setMetallicFactor(0);
const paint=doc.createMaterial('Mat_HanokPaint').setRoughnessFactor(.82).setMetallicFactor(0);
// 재질 번호는 palace_build.py 와 같다: 돌, 회벽, 나무, 창호지 문, 트인 칸, 기와, 양성 바른 마루, 처마 밑, 판문. 9～13은 종묘(palace_read/scan2/jongmyo.py)의 석간주 벽, 분홍 벽, 초록 창호, 양성을 바른 마루, 벽돌
const COL={1:[.70,.62,.46],2:[.24,.065,.052],3:[.80,.76,.66],4:[.035,.035,.04],6:[.74,.73,.70],7:[.10,.26,.20],8:[.20,.13,.09],9:[.33,.085,.055],10:[.50,.235,.185],11:[.045,.20,.12],12:[.60,.59,.55]};
let tris=0;
for(const b of meta){ if(!b.prims.length)continue;                       // 실측 모델을 쓰는 전각은 따로 둔 GLB 를 쓴다
  const G={giwa:[],stone:[],paint:[],brick:[]};
  for(const p of b.prims)(p.mat===5||p.mat===6?G.giwa:p.mat===0?G.stone:p.mat===13?G.brick:G.paint).push(p);
  const mesh=doc.createMesh(b.id);
  for(const [k,L] of Object.entries(G)){ if(!L.length)continue; const n=L.reduce((s,p)=>s+p.count,0),P=new Float32Array(n*3),N=new Float32Array(n*3),U=new Float32Array(n*2),C=k==='paint'?new Uint8Array(n*4):null; let i=0;
    for(const p of L){const f=new Float32Array(bin.buffer,bin.byteOffset+p.offset,p.count*8); for(let j=0;j<p.count;j++,i++){P.set(f.subarray(j*8,j*8+3),i*3);N.set(f.subarray(j*8+3,j*8+6),i*3);U.set(f.subarray(j*8+6,j*8+8),i*2); if(C){const c=COL[p.mat];C.set([...c.map(v=>Math.round(v*255)),255],i*4)}}}
    tris+=n/3; const A=(a,t,norm)=>{const x=doc.createAccessor().setType(t).setArray(a).setBuffer(buf); if(norm)x.setNormalized(true); return x};
    const q=doc.createPrimitive().setAttribute('POSITION',A(P,'VEC3')).setAttribute('NORMAL',A(N,'VEC3')).setMaterial({giwa,stone,paint,brick}[k]); if(C)q.setAttribute('COLOR_0',A(C,'VEC4',true)); else q.setAttribute('TEXCOORD_0',A(U,'VEC2')); mesh.addPrimitive(q)}
  sc.addChild(doc.createNode(b.id).setMesh(mesh));
}
await doc.transform(weld(),dedup({propertyTypes:['Accessor','Texture','Material']}));
doc.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({method:KHRDracoMeshCompression.EncoderMethod.EDGEBREAKER,encodeSpeed:3,decodeSpeed:5,quantizePosition:14,quantizeNormal:10,quantizeTexcoord:13,quantizeColor:8});
fs.mkdirSync(path.dirname(OUT),{recursive:true}); fs.writeFileSync(OUT,await io.writeBinary(doc)); console.log(meta.length,'채',tris,'세모',(fs.statSync(OUT).size/1e6).toFixed(2),'MB');
