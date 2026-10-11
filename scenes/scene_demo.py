# scene_demo.py — ПРИМЕР сцены для RemoteLab.
# Запускается сервером: POST /render {"scene":"scene_demo","f_start":0,"f_end":59}
# Рендерит воксельный остров с камерой-нырком. 60 кадров = 2 сек @ 30fps.
# Аргументы --fstart/--fend/--out передаёт api_server.
import bpy, math, os, random, time, sys

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def arg(name, default):
    for a in ARGS:
        if a.startswith(name + '='):
            return a.split('=', 1)[1]
    return default

F_START = int(arg('--fstart', '0'))
F_END = int(arg('--fend', '59'))
OUT = arg('--out', 'C:/oasis_renders/scene_demo')
RES_X, RES_Y = 1280, 720
SAMPLES = 32
os.makedirs(OUT, exist_ok=True)

def force_gpu():
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dt in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try:
            prefs.compute_device_type = dt
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != 'CPU']
            if gpus:
                for d in prefs.devices:
                    d.use = (d.type != 'CPU')
                break
        except Exception:
            continue
    try:
        bpy.context.scene.cycles.device = 'GPU'
    except Exception:
        pass

bpy.ops.wm.read_factory_settings(use_empty=True)
force_gpu()
scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = SAMPLES
scene.cycles.use_denoising = False
scene.cycles.max_bounces = 4
scene.render.resolution_x = RES_X
scene.render.resolution_y = RES_Y
scene.render.fps = 30

world = bpy.data.worlds.new('W'); world.use_nodes = True
world.node_tree.nodes['Background'].inputs[0].default_value = (0.09, 0.11, 0.16, 1)
scene.world = world
scene.view_settings.exposure = 1.3

def voxel_mesh(name, blocks):
    verts, faces, cols = [], [], []
    for (x, y, z, c) in blocks:
        v0 = len(verts)
        verts += [(x+sx, y+sy, z+sz) for sx in (0,1) for sy in (0,1) for sz in (0,1)]
        faces += [(v0,v0+1,v0+3,v0+2),(v0+4,v0+6,v0+7,v0+5),(v0,v0+4,v0+5,v0+1),
                  (v0+2,v0+3,v0+7,v0+6),(v0,v0+2,v0+6,v0+4),(v0+1,v0+5,v0+7,v0+3)]
        cols += [c]*8
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces); me.update()
    vc = me.vertex_colors.new(name='Col')
    for li, loop in enumerate(me.loops):
        vc.data[li].color = (*cols[loop.vertex_index], 1.0)
    obj = bpy.data.objects.new(name, me)
    scene.collection.objects.link(obj)
    return obj

def vmat():
    m = bpy.data.materials.new('v'); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'Col'
    bs.inputs['Roughness'].default_value = 0.95
    nt.links.new(at.outputs['Color'], bs.inputs['Base Color'])
    nt.links.new(bs.outputs['BSDF'], out.inputs['Surface'])
    return m

random.seed(7)
blocks = []
G, H = 24, 6
GRASS=(0.24,0.44,0.2); DIRT=(0.36,0.28,0.2); SNOW=(0.6,0.58,0.55)
for gx in range(G):
    for gz in range(G):
        dx=(gx-G/2)/(G/2); dz=(gz-G/2)/(G/2); r=math.sqrt(dx*dx+dz*dz)
        if r > 1: continue
        h = max(1, min(H, int(H*(1-r)*(1+0.3*math.sin(dx*5.3)+0.22*math.cos(dz*4.1)))+1))
        for y in range(h):
            c = DIRT if y <= 2 else (GRASS if y < h-1 else SNOW)
            blocks.append((gx-G//2, gz-G//2, y-1, c))
o = voxel_mesh('island', blocks); o.data.materials.append(vmat())

bpy.ops.object.light_add(type='SUN', location=(20,15,35))
bpy.context.active_object.data.energy = 5
bpy.ops.object.light_add(type='AREA', location=(0,0,30))
a = bpy.context.active_object; a.data.energy = 1400; a.data.size = 30
a.data.color = (0.4,0.8,1.0)

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
scene.collection.objects.link(cam); cam.data.lens = 24; scene.camera = cam
N = F_END - F_START + 1
for f in range(F_START, F_END+1):
    t = (f - F_START) / (N - 1)
    cam.location = (-6+6*t, -16+16*t, 26-20*t)
    cam.rotation_euler = (math.radians(55-40*t), 0, 0)
    cam.keyframe_insert('location', frame=f)
    cam.keyframe_insert('rotation_euler', frame=f)

print('SCENE_DEMO RENDER %d-%d' % (F_START, F_END), flush=True)
t0 = time.time()
for f in range(F_START, F_END+1):
    force_gpu()
    scene.frame_set(f)
    scene.render.filepath = '%s/f_%04d.png' % (OUT, f)
    bpy.ops.render.render(write_still=True)
print('SCENE_DEMO DONE %d frames in %.1fs' % (N, time.time()-t0), flush=True)
