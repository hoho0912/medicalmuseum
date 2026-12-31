"""첫 페이지 광역 그림 8장을 렌더링한다. 구글 가상 머신(~/Work/docs/클라우드_L4_렌더링_20261231/안내서.md)에서 돌린다.
사용법: blender --background s.blend --python render_passes.py -- <저장 폴더> <그림 파일이 든 폴더> [pv | 이름,이름…]
amb·sun1～5·lights·mask. pv 를 주면 확인용으로 낮·밤 그림을 작게 그린다."""
import bpy, math, os, sys, time
from mathutils import Vector
A = sys.argv[sys.argv.index('--') + 1:]; O, TEX = A[0], A[1]; pick = A[2] if len(A) > 2 else ''
s = bpy.context.scene; pr = bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX', 'CUDA'):
    try:
        pr.compute_device_type = t; pr.get_devices()
        if any(d.type == t for d in pr.devices): break
    except Exception as ex: print('DEV', t, ex)
for d in pr.devices: d.use = d.type == pr.compute_device_type
s.cycles.device = 'GPU'
for i in bpy.data.images:
    q = os.path.join(TEX, os.path.basename(i.filepath.replace('\\', '/')))
    if i.source == 'FILE' and not i.packed_file and os.path.exists(q): i.filepath = q; i.reload()
print('INFO', pr.compute_device_type, 'missing', [i.filepath for i in bpy.data.images if i.source == 'FILE' and not i.packed_file and not os.path.exists(bpy.path.abspath(i.filepath))], flush=True)
SUN = {'sun1': (88, 11), 'sun2': (122, 24), 'sun3': (180, 38), 'sun4': (238, 24), 'sun5': (272, 11)}
CITY = ('Seoul_HousePane', 'Seoul_PalacePane', 'Seoul_ShopLight', 'Seoul_PalaceLight', 'Seoul_OilLight')
HOSP = (('Model_WindowPale', (1, .66, .34, 1), 6.4), ('Model_WindowCorridor', (1, .62, .30, 1), 2.16), ('Mat_ClockFace', (1, .80, .52, 1), 4.5))
L = bpy.data.objects['Intro_Sun']; bg = next(q for q in s.world.node_tree.nodes if q.type == 'BACKGROUND')
def bsdf(m): return next(q for q in bpy.data.materials[m].node_tree.nodes if q.type == 'BSDF_PRINCIPLED')
def mask():
    WIN = {'Model_WindowPale', 'Model_WindowCorridor'}; FLAT = {'Seoul_Ground', 'Seoul_Water', 'Studio_Grey', 'Model_WhiteBoard', 'Model_BlackLine'}
    for m in bpy.data.materials:
        if not m.node_tree: continue
        nt = m.node_tree; N = nt.nodes.new; out = next((q for q in nt.nodes if q.type == 'OUTPUT_MATERIAL'), None)
        if not out: continue
        cam = N('ShaderNodeCameraData'); mr = N('ShaderNodeMapRange'); mr.inputs[1].default_value = 2400; mr.inputs[2].default_value = 5300; nt.links.new(cam.outputs['View Z Depth'], mr.inputs[0])
        cc = N('ShaderNodeCombineColor'); nt.links.new(mr.outputs[0], cc.inputs[2])
        if m.name in CITY: nt.links.new(nt.nodes['WinOrder'].outputs[0], cc.inputs[1])
        elif m.name in WIN:
            g = N('ShaderNodeNewGeometry'); q = N('ShaderNodeMapRange'); q.inputs[3].default_value = .16; q.inputs[4].default_value = 1; nt.links.new(g.outputs['Random Per Island'], q.inputs[0]); nt.links.new(q.outputs[0], cc.inputs[1])
        elif m.name == 'Mat_ClockFace': cc.inputs[1].default_value = .12
        elif m.name not in FLAT:
            g = N('ShaderNodeNewGeometry'); sp = N('ShaderNodeSeparateXYZ'); q = N('ShaderNodeMapRange'); q.inputs[1].default_value = .25; q.inputs[2].default_value = .75
            nt.links.new(g.outputs['Normal'], sp.inputs[0]); nt.links.new(sp.outputs[2], q.inputs[0]); nt.links.new(q.outputs[0], cc.inputs[0])
        em = N('ShaderNodeEmission'); nt.links.new(cc.outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs['Surface'])
    s.view_settings.view_transform = 'Raw'; s.cycles.use_denoising = False; s.render.dither_intensity = 0; s.cycles.samples = 16; s.cycles.max_bounces = 0
def go(n, small=False):
    s.render.use_border = False; s.render.resolution_x, s.render.resolution_y = (1920, 1080) if small else (2880, 1620); s.render.resolution_percentage = 100
    s.cycles.samples = 64; s.cycles.adaptive_threshold = .02; s.view_settings.view_transform = 'Standard'; s.view_settings.exposure = 0; s.camera = bpy.data.objects['Cam_Seoul']; L.data.energy = 3.0
    bg.inputs['Strength'].default_value = 1.0 if n == 'amb' else 0; L.hide_render = n not in SUN and n != 'pv'
    a, e = (math.radians(v) for v in SUN.get(n, (238, 24))); L.rotation_euler = Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e))).to_track_quat('Z', 'Y').to_euler()
    for m in CITY: bpy.data.materials[m].node_tree.nodes['LightsOn'].outputs[0].default_value = 1 if n == 'lights' else 0
    keep = {}
    if n == 'pv': bg.inputs['Strength'].default_value = .36; L.data.energy = 2.0
    if n == 'lights':
        for m, c, k in HOSP: b = bsdf(m); keep[m] = (tuple(b.inputs['Emission Color'].default_value), b.inputs['Emission Strength'].default_value); b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = k
        s.view_settings.exposure = -1; s.cycles.samples = 128; s.cycles.adaptive_threshold = .03
    if n == 'mask': mask()
    s.render.filepath = os.path.join(O, n + '.png'); t = time.time(); bpy.ops.render.render(write_still=True); print('RENDER', n, round(time.time() - t, 1), flush=True)
    for m, (c, k) in keep.items(): b = bsdf(m); b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = k
if pick == 'pv': go('pv')
else:
    for n in (pick.split(',') if pick else ('amb', 'sun1', 'sun2', 'sun3', 'sun4', 'sun5', 'lights', 'mask')): go(n)   # mask 는 재질을 바꾸므로 맨 끝에 둔다
