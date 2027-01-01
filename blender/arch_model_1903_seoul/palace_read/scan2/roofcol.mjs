/** 모델마다 재질별로 세모의 위치·무늬 좌표와 무늬 그림을 적는다: node roofcol.mjs <출력 폴더> <이름=glb>… */
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module'; const rq=createRequire(process.cwd()+'/viewer/package.json');
const {NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS}=rq('@gltf-transform/extensions'),draco=rq('draco3dgltf');
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule()}); const [,,O,...A]=process.argv;
for(const q of A){const [id,f]=q.split('='),d=await io.read(f),meta=[]; let i=0; const T=new Map();
 for(const n of d.getRoot().listNodes()){const M=n.getMesh(); if(!M)continue; const W=n.getWorldMatrix(); for(const p of M.listPrimitives()){const a=p.getAttribute('POSITION'),u=p.getAttribute('TEXCOORD_0'),ix=p.getIndices(),N=ix?ix.getCount():a.getCount(),o=new Float32Array(N*5),v=[0,0,0],t=[0,0],c=p.getMaterial(),x=c?.getBaseColorTexture();
  for(let k=0;k<N;k++){const j=ix?ix.getScalar(k):k;a.getElement(j,v);if(u)u.getElement(j,t);o.set([W[0]*v[0]+W[4]*v[1]+W[8]*v[2]+W[12],W[1]*v[0]+W[5]*v[1]+W[9]*v[2]+W[13],W[2]*v[0]+W[6]*v[1]+W[10]*v[2]+W[14],t[0],t[1]],k*5)}
  let img=null; if(x){ if(!T.has(x)){const e=(x.getMimeType()||'image/jpeg').split('/')[1]; const g=`${O}/${id}_t${T.size}.${e}`; fs.writeFileSync(g,x.getImage()); T.set(x,g)} img=T.get(x)}
  const g=`${O}/${id}_${i++}.bin`; fs.writeFileSync(g,Buffer.from(o.buffer)); meta.push({bin:g,img,mat:c?.getName(),fac:c?.getBaseColorFactor(),rough:c?.getRoughnessFactor(),metal:c?.getMetallicFactor()})}}
 fs.writeFileSync(`${O}/${id}.json`,JSON.stringify(meta))}
