/** 갖고 있는 1913년 추정 민가 모델(context_pack_e2_00.glb)의 초가·기와집을 houses_1912.json 의 자리에 놓은 GLB 1개로 적는다. 집 모양은 그대로 두고 자리·방향·크기만 정한다. */
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module'; import {fileURLToPath} from 'node:url';
const H=path.dirname(fileURLToPath(import.meta.url)),R=path.resolve(H,'../..'),rq=createRequire(path.join(R,'viewer/package.json'));
const {NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS,KHRDracoMeshCompression}=rq('@gltf-transform/extensions'),draco=rq('draco3dgltf'),{prune,unpartition}=rq('@gltf-transform/functions');
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule()});
const doc=await io.read(path.join(R,'viewer/assets/models/context_pack_e2_00.glb')),r=doc.getRoot(),M=r.listMeshes(),sc=r.listScenes()[0];
for(const n of r.listNodes())n.dispose();
const ZC={ci:0,gi:0,cL:2.25,cL2:2.25,gL:2.4,gU:2.4},{houses}=JSON.parse(fs.readFileSync(path.join(H,'data/houses_1912.json')));
houses.forEach(([i,x,y,z,a,sx,sz,k],n)=>{const o=ZC[k]*sz;sc.addChild(doc.createNode('H12_'+n).setMesh(M[i]).setTranslation([x-Math.sin(a)*o,z,-(y+Math.cos(a)*o)]).setRotation([0,Math.sin(a/2),0,Math.cos(a/2)]).setScale([sx,(sx+sz)/2>1?1.05:.95,sz]))});
for(const m of r.listMaterials()){m.setBaseColorTexture(null).setNormalTexture(null).setMetallicRoughnessTexture(null).setOcclusionTexture(null)}
for(const e of r.listExtensionsUsed())if(e.extensionName==='KHR_draco_mesh_compression')e.dispose();
await doc.transform(prune(),unpartition()); await io.write(path.join(H,'data/ply/houses.glb'),doc); console.log('집',houses.length,'모양',r.listMeshes().length,(fs.statSync(path.join(H,'data/ply/houses.glb')).size/1e6).toFixed(1)+'MB');
