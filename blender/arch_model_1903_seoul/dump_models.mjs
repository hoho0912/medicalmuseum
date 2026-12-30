/** 자리 표에 적힌 기존 모델(viewer GLB)을 풀어 좌표와 재질 갈래만 꺼낸다. 모델의 모양은 바꾸지 않고, 화면에서 1 m가 1화소쯤이라 면의 수만 줄인다. */
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module'; import {fileURLToPath} from 'node:url';
const H=path.dirname(fileURLToPath(import.meta.url)),R=path.resolve(H,'../..'),rq=createRequire(path.join(R,'viewer/package.json'));
const {NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS}=rq('@gltf-transform/extensions'),draco=rq('draco3dgltf');
const {weld,simplify}=rq('@gltf-transform/functions'); let MS=null; try{({MeshoptSimplifier:MS}=rq('meshoptimizer')); await MS.ready}catch{}
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule()});
const man=JSON.parse(fs.readFileSync(path.join(R,'viewer/assets/models/manifest.json'))).models,P=JSON.parse(fs.readFileSync(path.join(H,'placement_1903.json')));
const B=Object.fromEntries(JSON.parse(fs.readFileSync(path.join(R,'viewer/data/buildings.json'))).map(b=>[b.id,b]));
// 영희전은 main 의 자료를 쓴다: git archive main … | tar -x -C data/main_src (README 의 「영희전」 줄)
const SRC=path.join(H,'data/main_src'); let Y=null;
if(fs.existsSync(SRC)){Y=JSON.parse(fs.readFileSync(path.join(SRC,'viewer/assets/models/manifest.json'))).models; for(const b of JSON.parse(fs.readFileSync(path.join(SRC,'viewer/data/buildings.json'))))if(b.id.startsWith('yonghuijeon'))B[b.id]=b}
const OUT=path.join(H,'data/models'); fs.mkdirSync(OUT,{recursive:true}); const meta={};
const cls=n=>/window|glass|hanji/i.test(n)&&!/sash/i.test(n)?3:/roof|giwa|tile|amkiwa|slate/i.test(n)?1:/^mat\d|defaultmat/i.test(n)?-1:/dark|void|interior/i.test(n)?2:0;
for(const id of new Set([...P.own,...P.put.map(p=>p[0]),'w788189947'])){
  const yh=Y&&id.startsWith('yonghuijeon'),m=yh?Y[id]:man[id],doc=await io.read(path.join(yh?SRC:R,'viewer',m.url.split('?')[0]));if(yh)console.log(id,doc.getRoot().listMaterials().map(q=>q.getName()+':'+cls(q.getName())).join(' ')); let n=0;
  for(const me of doc.getRoot().listMeshes())for(const p of me.listPrimitives())n+=(p.getIndices()?.getCount()||0)/3;
  if(MS&&n>30000)await doc.transform(weld(),simplify({simplifier:MS,ratio:30000/n,error:.004}));
  const tri=[],c=[]; const mul=(M,v)=>[0,1,2].map(i=>M[i]*v[0]+M[4+i]*v[1]+M[8+i]*v[2]+M[12+i]);
  for(const nd of doc.getRoot().listNodes()){const me=nd.getMesh(); if(!me)continue; const M=nd.getWorldMatrix();
    for(const p of me.listPrimitives()){const a=p.getAttribute('POSITION'),ix=p.getIndices(),k=cls(p.getMaterial()?.getName()||''),N=ix?ix.getCount():a.getCount();
      for(let i=0;i+2<N;i+=3){for(let j=0;j<3;j++)tri.push(...mul(M,a.getElement(ix?ix.getScalar(i+j):i+j,[])));c.push(k)}}}
  fs.writeFileSync(path.join(OUT,id+'.f32'),Buffer.from(new Float32Array(tri).buffer)); fs.writeFileSync(path.join(OUT,id+'.i8'),Buffer.from(new Int8Array(c).buffer));
  const b=B[id]; meta[id]={offset:m.offset,rot:m.rotationY||0,center:b?.center||[0,0],name:b?.name,tris:c.length};
}
fs.writeFileSync(path.join(OUT,'meta.json'),JSON.stringify(meta)); for(const[k,v]of Object.entries(meta))console.log(k,v.tris,v.center.join(),v.name);
