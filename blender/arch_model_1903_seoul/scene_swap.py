"""장면 파일의 땅·건물·담·나무·불빛·집을 data/ply 의 새 파일로 바꿔 끼운다. 재질과 카메라는 그대로 둔다.
사용법: blender --background blender/daehan_arch_model_1903_seoul.blend --python blender/arch_model_1903_seoul/scene_swap.py"""
import bpy, math, pathlib
H = str(pathlib.Path(__file__).resolve().parent / 'data/ply') + '/'
assert bpy.data.filepath.endswith('daehan_arch_model_1903_seoul.blend')
VL = bpy.context.view_layer
def active(n): VL.active_layer_collection = VL.layer_collection.children[n]
for m in bpy.data.materials:
    if m.name.startswith(('Seoul_', 'Model_')): m.use_fake_user = True
active('Seoul_1903'); r = {}
for n, ang in (('ground', 35), ('water', 0), ('citywall', 0), ('gardenwall', 0), ('table', 0), ('tree_pine', 180), ('tree_leaf', 180), ('tree_trunk', 0), ('shoplight', 0), ('palacelight', 0), ('oillight', 0), ('b_dark', 0), ('b_pane', 0), ('b_white', 0), ('b_roof', 0)):
    o = bpy.data.objects['S1903_' + n]; m = o.data.materials[0]; old = o.data
    bpy.ops.wm.ply_import(filepath=H + n + '.ply'); t = bpy.context.object; t.data.materials.append(m)
    if ang:
        bpy.ops.object.select_all(action='DESELECT'); t.select_set(True); VL.objects.active = t; bpy.ops.object.shade_smooth_by_angle(angle=math.radians(ang))
    o.data = t.data; bpy.data.objects.remove(t); bpy.data.meshes.remove(old); r[n] = (m.name, len(o.data.polygons))
hc = bpy.data.collections['Houses_1912']; before = len(hc.objects); bpy.data.batch_remove(list(hc.objects)); active('Houses_1912')
bpy.ops.import_scene.gltf(filepath=H + 'houses.glb')
MP = {'Thatch': 'Seoul_Straw', 'Giwa': 'Seoul_Giwa', 'RidgeWhite': 'Seoul_Giwa', 'MudWall': 'Seoul_MudWall', 'Plaster': 'Model_WhiteCard', 'Stone': 'Model_WhiteCard', 'WafuRoof': 'Seoul_Giwa', 'WhiteWall': 'Seoul_HousePane'}
left = set()
for m in {o.data.name: o.data for o in hc.objects if o.type == 'MESH'}.values():
    for i, x in enumerate(m.materials):
        k = next((v for a, v in MP.items() if x and x.name.startswith('Mat_H13_' + a)), None)
        if k: m.materials[i] = bpy.data.materials[k]
        else: left.add(x.name if x else None)
bpy.ops.outliner.orphans_purge(do_recursive=True); bpy.ops.wm.save_mainfile(compress=False)
print('SWAP', r, '집', before, '→', len(hc.objects), '재질을 바꾸지 못한 것', left)
