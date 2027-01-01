/** 문 3채의 옛 모델에서 지붕을 빼고 새 지붕을 넣는다. 나무·단청·돌의 색은 이번에 만든 행각과 같게 한다. */
import fs from 'node:fs'; import {createRequire} from 'node:module'; const rq=createRequire(process.cwd()+'/viewer/package.json');
const {NodeIO}=rq('@gltf-transform/core'),{ALL_EXTENSIONS,KHRDracoMeshCompression}=rq('@gltf-transform/extensions'),{weld,dedup,prune,mergeDocuments}=rq('@gltf-transform/functions'),draco=rq('draco3dgltf');
const mk=async()=>new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'draco3d.decoder':await draco.createDecoderModule(),'draco3d.encoder':await draco.createEncoderModule()});
const DROP=/(roof|ridge|chwidu|japsang|hip_ridges|naerim|maksae|gable_wall|bargeboard|barge_|verge|sumaksae|tile_ribs|ammaksae|rafter|windboards|pyeonggodae|mangwa|cornice_1f)/;
const COL=[[/Seokganju|WoodCrimson/,[.24,.065,.052]],[/DancheongGreen/,[.10,.26,.20]],[/DancheongBlue/,[.08,.17,.20]],[/WhiteLime|LimeRidge/,[.70,.62,.46]],[/Panmun/,[.20,.05,.04]]];
for(const id of ['w788188056','w613371838','w613392455']){ const io=await mk(),d=await io.read(`viewer/assets/models/${id}.glb`),R=d.getRoot(); let cut=0; for(const n of R.listNodes()) if(n.getMesh()&&DROP.test(n.getName())){n.dispose();cut++}
  for(const m of R.listMaterials()) for(const [re,c] of COL) if(re.test(m.getName())) m.setBaseColorFactor([...c,1]).setRoughnessFactor(.82).setMetallicFactor(0);
  const r=await io.read('out/palace_kan/scan2/gates/roofs.glb'); for(const n of r.getRoot().listNodes()) if(n.getMesh()&&n.getName()!==id) n.dispose(); await r.transform(prune()); r.getRoot().listNodes().forEach(n=>n.setName(id+'_new_top'));
  mergeDocuments(d,r); const S=R.listScenes(); for(const n of S[1].listChildren()) S[0].addChild(n); S[1].dispose(); const b=R.listBuffers(); for(const a of R.listAccessors()) a.setBuffer(b[0]); b.slice(1).forEach(x=>x.dispose()); R.setDefaultScene(S[0]);
  await d.transform(prune(),dedup(),weld()); const D=d.createExtension(KHRDracoMeshCompression).setRequired(true); D.setEncoderOptions({method:1,encodeSpeed:3,decodeSpeed:5,quantizePosition:14,quantizeNormal:10,quantizeTexcoord:13});
  fs.writeFileSync(`out/candidates/scan2/${id}.glb`,await io.writeBinary(d)); console.log(id,'뺀 지붕 부재',cut,(fs.statSync(`out/candidates/scan2/${id}.glb`).size/1e6).toFixed(2),'MB') }
