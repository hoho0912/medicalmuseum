"""영희전 어재실 본채: out/plates/ej/build.py가 유리건판 7373·7374의 외곽선에 맞춰 만든 장면에서 건물만 뷰어용 GLB로 내보낸다."""
import bpy,bmesh,os,sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R+'/blender')
from arch_lib import build_shared_materials, guard_master_model_write
guard_master_model_write(model_id='yonghuijeon_annex_n1', target_path='/private/tmp/claude-502/stage/yonghuijeon_annex_n1.glb')
bpy.ops.wm.open_mainfile(filepath=R+'/out/plates/ej/eojaesil.blend')
keep={'roof','ribs','caps','buyeon','rafters','soffit','ridges','ridgetile','gable','barge','gableskirt','vergecaps','ikgong','core','frame','paper','lattice','opening','stone','rafterends','tosu','sarae','dancheong','dancheong2','mortar'}
for o in list(bpy.data.objects):
    if o.name.split('.')[0] not in keep: bpy.data.objects.remove(o,do_unlink=True)
print('남긴 부위',sorted(o.name for o in bpy.data.objects))
M=build_shared_materials(); mp=dict(tile='giwa_dark',lime='white_plaster',wood='wood_crimson',dark='wood_door',green='dancheong_green',stone='granite',paper='white_plaster',wall='hanok_plaster',brick='granite_dark')
me=bpy.data.meshes.new('skirt'); b=bmesh.new()
from mathutils import Matrix
for x0,x1,y0,y1,z0,z1 in((-7.40,7.40,-4.52,4.95,-3.4,-.63),(-4.5,4.5,-5.14,-4.5,-2.4,-.63)):
    bmesh.ops.create_cube(b,size=1,matrix=Matrix.Translation(((x0+x1)/2,(y0+y1)/2,(z0+z1)/2))@Matrix.Diagonal((x1-x0,y1-y0,z1-z0,1)))
b.to_mesh(me); sk=bpy.data.objects.new('skirt',me); me.materials.append(bpy.data.materials['stone']); bpy.context.scene.collection.objects.link(sk)
bpy.ops.object.select_all(action='DESELECT'); obs=list(bpy.data.objects)
for o in obs:
    bpy.context.view_layer.objects.active=o
    for m in list(o.modifiers): o.modifiers.remove(m)
    k=o.data.materials[0].name.split('.')[0]; o.data.materials[0]=M[mp[k]]; d=o.data
    for u in list(d.uv_layers): d.uv_layers.remove(u)
    uv=d.uv_layers.new(name='UVMap')
    for p in d.polygons:
        n=[abs(v) for v in p.normal]; a=n.index(max(n)); i,j=((1,2),(0,2),(0,1))[a]
        for li in p.loop_indices: c=d.vertices[d.loops[li].vertex_index].co; uv.data[li].uv=(c[i]/1.4,c[j]/1.4)
    o.select_set(True)
bpy.context.view_layer.objects.active=obs[0]; bpy.ops.object.join(); o=bpy.context.object; o.name='Yeonghuijeon_02_Eojaesil'
for v in o.data.vertices: v.co.z+=.78   # 기단 윗면 높이
bpy.ops.export_scene.gltf(filepath='/private/tmp/claude-502/stage/yonghuijeon_annex_n1.glb',export_format='GLB',use_selection=True,export_apply=True,export_yup=True)
print('삼각형',sum(len(p.vertices)-2 for p in o.data.polygons),'크기',tuple(round(v,2) for v in o.dimensions))
