/** 국가유산청 3차원 실측(창경궁 문정전·숭문당)에 색을 맞춘 무늬를 붙이고, 둘레에 딸려 온 마당 조각을 뺀 GLB 를 만든다. 블렌더 원본 파일은 읽기만 한다.
 *  사용법: node scan_hall.mjs <입력 GLB> <저장할 GLB> <설정 JSON> */
import fs from 'node:fs'; import {createRequire} from 'node:module'; const rq=createRequire(process.cwd()+'/viewer/package.json');
const {NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS,KHRDracoMeshCompression}=rq('@gltf-transform/extensions'),{weld,dedup,prune,flatten}=rq('@gltf-transform/functions'),draco=rq('draco3dgltf');
const [,,IN,OUT,CFG]=process.argv,C=JSON.parse(CFG); const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule(),'draco3d.encoder':await draco.createEncoderModule()});
const d=await io.read(IN); await d.transform(flatten()); const R=d.getRoot(),buf=R.listBuffers()[0];
for(const m of R.listMaterials()){const k=m.getName().replace(/\.\d+$/,''),f=C.tex[k]; if(f){const t=d.createTexture(f).setImage(fs.readFileSync(C.dir+'/'+f)).setMimeType('image/jpeg'); m.setBaseColorTexture(t).setBaseColorFactor([1,1,1,1]).setMetallicFactor(0).setRoughnessFactor(.9)}}
let cut=0,all=0;
for(const n of R.listNodes()){const M=n.getMesh(); if(!M)continue; if((C.drop||[]).some(x=>n.getName().includes(x))){n.dispose();continue}
  const W=n.getWorldMatrix(); for(const p of M.listPrimitives()){const a=p.getAttribute('POSITION'),ix=p.getIndices(),I=ix.getArray(),keep=[],v=[0,0,0],w=i=>{a.getElement(i,v);return [W[0]*v[0]+W[4]*v[1]+W[8]*v[2]+W[12],W[1]*v[0]+W[5]*v[1]+W[9]*v[2]+W[13],W[2]*v[0]+W[6]*v[1]+W[10]*v[2]+W[14]]};
    for(let i=0;i<I.length;i+=3){const q=[w(I[i]),w(I[i+1]),w(I[i+2])],y=Math.max(q[0][1],q[1][1],q[2][1]); all++;
      const cx=(q[0][0]+q[1][0]+q[2][0])/3,cz=(q[0][2]+q[1][2]+q[2][2])/3; if(y<C.low&&!C.keep.some(b=>cx>=b[0]&&cx<=b[1]&&cz>=b[2]&&cz<=b[3])){cut++;continue} keep.push(I[i],I[i+1],I[i+2])}
    p.setIndices(d.createAccessor().setType('SCALAR').setArray(new Uint32Array(keep)).setBuffer(buf))}}
// 비탈로 드러나는 기단 옆면: 장대석 무늬를 붙인 상자
if(C.stone){const X=n=>d.createTexture(n).setImage(fs.readFileSync('viewer/assets/textures/'+n)).setMimeType('image/png'),m=d.createMaterial('Mat_Granite').setBaseColorTexture(X('granite_albedo_9506af8a.png')).setNormalTexture(X('granite_normal_75b53482.png')).setRoughnessFactor(.95).setMetallicFactor(0),P=[],N=[],U=[],K=1.5;
  for(const [x0,x1,y0,y1,z0,z1] of C.stone){const F=(a,b,c,e,n)=>{for(const v of [a,b,c,a,c,e]){P.push(...v);N.push(...n);U.push((Math.abs(n[0])>.5?v[2]:v[0])/K,(Math.abs(n[1])>.5?v[2]:-v[1])/K)}};
    F([x0,y1,z1],[x1,y1,z1],[x1,y1,z0],[x0,y1,z0],[0,1,0]);F([x0,y0,z1],[x1,y0,z1],[x1,y1,z1],[x0,y1,z1],[0,0,1]);F([x1,y0,z0],[x0,y0,z0],[x0,y1,z0],[x1,y1,z0],[0,0,-1]);F([x1,y0,z1],[x1,y0,z0],[x1,y1,z0],[x1,y1,z1],[1,0,0]);F([x0,y0,z0],[x0,y0,z1],[x0,y1,z1],[x0,y1,z0],[-1,0,0])}
  const A=(a,t)=>d.createAccessor().setType(t).setArray(new Float32Array(a)).setBuffer(buf); R.listScenes()[0].addChild(d.createNode('base_stone').setMesh(d.createMesh('base_stone').addPrimitive(d.createPrimitive().setAttribute('POSITION',A(P,'VEC3')).setAttribute('NORMAL',A(N,'VEC3')).setAttribute('TEXCOORD_0',A(U,'VEC2')).setMaterial(m))))}
if(C.dy){const g=d.createNode(C.name||'hall').setTranslation([0,C.dy,0]),sc=R.listScenes()[0]; for(const n of sc.listChildren()){sc.removeChild(n);g.addChild(n)} sc.addChild(g)}
await d.transform(prune(),dedup(),weld()); d.createExtension(KHRDracoMeshCompression).setRequired(true).setEncoderOptions({method:1,encodeSpeed:3,decodeSpeed:5,quantizePosition:14,quantizeNormal:9,quantizeTexcoord:12});
fs.writeFileSync(OUT,await io.writeBinary(d)); console.log(OUT,'뺀 세모',cut,'/',all,(fs.statSync(OUT).size/1e6).toFixed(2),'MB');
