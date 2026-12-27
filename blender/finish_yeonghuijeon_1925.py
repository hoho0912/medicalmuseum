"""작업 결과 GLB에 공용 재질을 입히고 건물에서 떨어진 조각을 뺀다. 인자: 입력 출력 [동쪽 한계 x]"""
import bpy,bmesh,os,sys
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,R+'/blender')
from arch_lib import build_shared_materials, guard_master_model_write
a=sys.argv[sys.argv.index('--')+1:]
guard_master_model_write(target_path=a[1])
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=a[0])
for m in list(bpy.data.materials): m.name='old_'+m.name
M=build_shared_materials(); mp=dict(DancheongGreen='dancheong_green',GableBrick='granite_dark',GiwaClay='giwa_dark',GiwaRoof='giwa_dark',Granite='granite',GraniteFoundation='granite_dark',HanokPlaster='hanok_plaster',LimeMortar='white_plaster',ShadowCore='wood_door',WhitePlaster='white_plaster',WoodCrimson='wood_crimson',WoodDoor='wood_door',brick='granite_dark',dancheong_green='dancheong_green',giwa_roof='giwa_dark',granite='granite',granite_dark='granite_dark',hanok_plaster='hanok_plaster',lime_ridge='white_plaster',white_plaster='white_plaster',wood_crimson='wood_crimson',wood_dark='wood_door')
O=[o for o in bpy.data.objects if o.type=='MESH']; bpy.ops.object.select_all(action='DESELECT')
for o in O:
    d=o.data
    if len(a)>2:
        b=bmesh.new(); b.from_mesh(d); seen=set(); v=[]
        for q0 in b.verts:
            if q0 in seen: continue
            st=[q0]; isl=[]; seen.add(q0)
            while st:
                q=st.pop(); isl.append(q)
                for e in q.link_edges:
                    w=e.other_vert(q)
                    if w not in seen: seen.add(w); st.append(w)
            P=[o.matrix_world@q.co for q in isl]
            if max(p.x for p in P)>float(a[2]) or max(p.y for p in P)>6.3: v+=isl; print('뺀 점',o.name,len(v)) if v else None; bmesh.ops.delete(b,geom=v,context='VERTS'); b.to_mesh(d); b.free()
    for i,m in enumerate(d.materials): d.materials[i]=M[mp[m.name.replace('old_','').replace('Mat_','').split('.')[0]]]
    for u in list(d.uv_layers): d.uv_layers.remove(u)
    uv=d.uv_layers.new(name='UVMap')
    for p in d.polygons:
        n=[abs(v) for v in p.normal]; k=n.index(max(n)); i,j=((1,2),(0,2),(0,1))[k]
        for li in p.loop_indices: c=d.vertices[d.loops[li].vertex_index].co; uv.data[li].uv=(c[i]/1.4,c[j]/1.4)
    o.select_set(True)
bpy.context.view_layer.objects.active=O[0]; bpy.ops.object.join()
bpy.ops.export_scene.gltf(filepath=a[1],export_format='GLB',use_selection=True,export_yup=True)
