# Blender scene for Urineko. Usage: python build.py <out.png> [view] [fur 0/1] [samples] [scale%]
import bpy, sys, math, time
import numpy as np
from mathutils import Matrix, Vector
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rig import *

OUT = sys.argv[1]
VIEW = sys.argv[2] if len(sys.argv) > 2 else 'front'
FUR = int(sys.argv[3]) if len(sys.argv) > 3 else 1
SAMPLES = int(sys.argv[4]) if len(sys.argv) > 4 else 64
PCT = int(sys.argv[5]) if len(sys.argv) > 5 else 100
CLAY = not FUR

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
col = sc.collection

# ---------------------------------------------------------------- materials
def mat(name, base=(0.5, 0.5, 0.5), rough=0.5, metal=0.0, emit=None, es=0.0, coat=0.0, sss=0.0, trans=0.0, ior=1.45):
    m = bpy.data.materials.new(name)
    nt = m.node_tree if m.node_tree else None
    if nt is None:
        m.use_nodes = True; nt = m.node_tree
    p = nt.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value = (*base, 1)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Transmission Weight'].default_value = trans
    p.inputs['IOR'].default_value = ior
    if sss:
        p.inputs['Subsurface Weight'].default_value = sss
        p.inputs['Subsurface Radius'].default_value = (0.02, 0.008, 0.006)
    if emit:
        p.inputs['Emission Color'].default_value = (*emit, 1)
        p.inputs['Emission Strength'].default_value = es
    return m

def node_mat(name):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    return m, nt, nt.nodes, nt.links

SKIN = mat('skin', (0.012, 0.01, 0.014), 0.6) if not CLAY else mat('clay', (0.32, 0.30, 0.33), 0.55)
EAR_IN = mat('ear_in', (0.78, 0.36, 0.42), 0.55, sss=0.25)
MOUTH_M = mat('mouth', (0.16, 0.015, 0.025), 0.45)
PINK = mat('pad', (0.92, 0.42, 0.50), 0.45, sss=0.3, coat=0.15)
NOSE_M = mat('nose', (0.88, 0.40, 0.47), 0.32, coat=0.4, sss=0.2)
TONGUE = mat('tongue', (0.93, 0.36, 0.44), 0.32, sss=0.3, coat=0.3)
WHITE = mat('white', (0.95, 0.95, 0.96), 0.3, emit=(1, 1, 1), es=0.25)
GOLD = mat('gold', (1.0, 0.70, 0.30), 0.22, metal=1.0)
GEM = mat('gem', (0.10, 0.25, 1.0), 0.02, trans=1.0, ior=2.0, emit=(0.2, 0.4, 1.0), es=0.8)

def eye_mat():
    m, nt, N, L = node_mat('eye')
    tc = N.new('ShaderNodeTexCoord'); sp = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp.inputs[0])
    def comb(xs, xo, zs, zo):
        mx = N.new('ShaderNodeMath'); mx.operation = 'MULTIPLY_ADD'; L.new(sp.outputs[0], mx.inputs[0]); mx.inputs[1].default_value = xs; mx.inputs[2].default_value = xo
        mz = N.new('ShaderNodeMath'); mz.operation = 'MULTIPLY_ADD'; L.new(sp.outputs[2], mz.inputs[0]); mz.inputs[1].default_value = zs; mz.inputs[2].default_value = zo
        c = N.new('ShaderNodeCombineXYZ'); L.new(mx.outputs[0], c.inputs[0]); L.new(mz.outputs[0], c.inputs[2])
        ln = N.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; L.new(c.outputs[0], ln.inputs[0])
        return ln.outputs['Value']
    r = comb(1, 0, 1, 0)
    ramp = N.new('ShaderNodeValToRGB'); L.new(r, ramp.inputs[0])
    cr = ramp.color_ramp; cr.elements[0].position = 0.0; cr.elements[0].color = (1.0, 0.86, 0.32, 1)
    cr.elements[1].position = 0.97; cr.elements[1].color = (0.0, 0.0, 0.0, 1)
    for pos, c in ((0.42, (1.0, 0.62, 0.10)), (0.74, (0.62, 0.26, 0.03)), (0.88, (0.18, 0.06, 0.01))):
        e = cr.elements.new(pos); e.color = (*c, 1)
    lid = N.new('ShaderNodeMapRange'); L.new(sp.outputs[2], lid.inputs[0]); lid.inputs[1].default_value = 0.2; lid.inputs[2].default_value = 0.95
    lid.inputs[3].default_value = 0.0; lid.inputs[4].default_value = 0.75
    mixl = N.new('ShaderNodeMix'); mixl.data_type = 'RGBA'; L.new(lid.outputs[0], mixl.inputs['Factor'])
    L.new(ramp.outputs[0], mixl.inputs['A']); mixl.inputs['B'].default_value = (0.12, 0.03, 0.0, 1)
    pq = comb(1 / 0.24, 0.0, 1 / 0.70, -0.02)
    pm = N.new('ShaderNodeMapRange'); L.new(pq, pm.inputs[0]); pm.inputs[1].default_value = 1.0; pm.inputs[2].default_value = 0.88
    mix = N.new('ShaderNodeMix'); mix.data_type = 'RGBA'; L.new(pm.outputs[0], mix.inputs['Factor'])
    L.new(mixl.outputs['Result'], mix.inputs['A']); mix.inputs['B'].default_value = (0.005, 0.003, 0.002, 1)
    h1 = comb(1 / 0.20, 0.33 / 0.20, 1 / 0.22, -0.40 / 0.22)
    h2 = comb(1 / 0.09, -0.30 / 0.09, 1 / 0.09, 0.36 / 0.09)
    hm1 = N.new('ShaderNodeMapRange'); L.new(h1, hm1.inputs[0]); hm1.inputs[1].default_value = 1.0; hm1.inputs[2].default_value = 0.8
    hm2 = N.new('ShaderNodeMapRange'); L.new(h2, hm2.inputs[0]); hm2.inputs[1].default_value = 1.0; hm2.inputs[2].default_value = 0.75
    hx = N.new('ShaderNodeMath'); hx.operation = 'MAXIMUM'; L.new(hm1.outputs[0], hx.inputs[0]); L.new(hm2.outputs[0], hx.inputs[1])
    mix2 = N.new('ShaderNodeMix'); mix2.data_type = 'RGBA'; L.new(hx.outputs[0], mix2.inputs['Factor'])
    L.new(mix.outputs['Result'], mix2.inputs['A']); mix2.inputs['B'].default_value = (1, 1, 1, 1)
    em = N.new('ShaderNodeMix'); em.data_type = 'RGBA'; L.new(hx.outputs[0], em.inputs['Factor'])
    L.new(mix.outputs['Result'], em.inputs['A']); em.inputs['B'].default_value = (6, 6, 6, 1)
    p = N.new('ShaderNodeBsdfPrincipled'); L.new(mix2.outputs['Result'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = 0.12; p.inputs['Coat Weight'].default_value = 1.0; p.inputs['Coat Roughness'].default_value = 0.03
    L.new(em.outputs['Result'], p.inputs['Emission Color']); p.inputs['Emission Strength'].default_value = 0.55
    o = N.new('ShaderNodeOutputMaterial'); L.new(p.outputs[0], o.inputs[0])
    return m
EYE_M = eye_mat()

def fur_mat(name, color, rough=0.38):
    m, nt, N, L = node_mat(name)
    h = N.new('ShaderNodeBsdfHairPrincipled')
    try: h.parametrization = 'COLOR'
    except Exception: pass
    for k, v in (('Color', (*color, 1)), ('Roughness', rough), ('Radial Roughness', 0.6), ('Coat', 0.12), ('Random Roughness', 0.25)):
        try: h.inputs[k].default_value = v
        except Exception as e: print('hair input', k, e)
    o = N.new('ShaderNodeOutputMaterial'); L.new(h.outputs[0], o.inputs[0])
    return m
FUR_M = fur_mat('fur', (0.022, 0.017, 0.022), 0.33)
TUFT_M = fur_mat('tuft', (0.85, 0.84, 0.88), 0.3)

# ---------------------------------------------------------------- body
D = np.load(os.path.join(HERE, 'body.npz'))
vs, fs = D['verts'], D['faces']
me = bpy.data.meshes.new('body')
me.vertices.add(len(vs)); me.vertices.foreach_set('co', vs.ravel())
me.loops.add(fs.size); me.loops.foreach_set('vertex_index', fs.ravel())
me.polygons.add(len(fs)); me.polygons.foreach_set('loop_start', np.arange(0, fs.size, 3)); me.polygons.foreach_set('loop_total', np.full(len(fs), 3))
me.polygons.foreach_set('material_index', D['fmat'].astype(np.int32))
me.polygons.foreach_set('use_smooth', np.ones(len(fs), bool))
me.update(); me.validate()
body = bpy.data.objects.new('body', me); col.objects.link(body)
for m_ in (SKIN, EAR_IN, MOUTH_M, FUR_M, TUFT_M): me.materials.append(m_)
for gname in ('dens', 'ln', 'tuft'):
    g = body.vertex_groups.new(name=gname); w = D[gname]
    for val in np.unique(np.round(w, 2)):
        idx = np.nonzero(np.round(w, 2) == val)[0].tolist()
        if val > 0 and idx: g.add(idx, float(val), 'REPLACE')

def place(o, c, cols, scale):
    M = Matrix([list(cols[:, 0]), list(cols[:, 1]), list(cols[:, 2])]).transposed()
    o.matrix_world = Matrix.Translation(Vector(c)) @ M.to_4x4() @ Matrix.Diagonal((*scale, 1))

def ellipsoid(name, m, c, cols, scale, seg=32):
    bm = bpy.data.meshes.new(name)
    import bmesh
    b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=seg, v_segments=seg // 2, radius=1.0)
    for f in b.faces: f.smooth = True
    b.to_mesh(bm); b.free()
    o = bpy.data.objects.new(name, bm); col.objects.link(o); bm.materials.append(m)
    place(o, c, cols, scale)
    return o

def frame(n, up):
    n = n / np.linalg.norm(n); u = up - n * (up @ n); u /= np.linalg.norm(u); s = np.cross(u, n)
    return np.stack([s, n, u], 1)

# head parts (head-local -> world)
def hw(p): return head_world(np.asarray(p, float)[None])[0]
for i, c in enumerate(EYE):
    s = 1 if c[0] > 0 else -1
    R = HEAD_R @ rot('z', s * EYE_YAW)
    ellipsoid('eye%d' % i, EYE_M, hw(c + V(0, -0.004, 0)), R, tuple(HS * np.array((0.093, 0.036, 0.105))), 48)
ellipsoid('nose', NOSE_M, hw(NOSE), HEAD_R @ rot('x', -12), tuple(HS * np.array((0.036, 0.02, 0.022))))
ellipsoid('tongue', TONGUE, hw(MOUTH + V(0, 0.07, -0.062)), HEAD_R @ rot('x', 20), tuple(HS * np.array((0.06, 0.05, 0.022))))
import bmesh
for s in (-1, 1):
    m2 = bpy.data.meshes.new('fang'); b = bmesh.new()
    bmesh.ops.create_cone(b, cap_ends=True, segments=12, radius1=0.0115, radius2=0.0, depth=0.03)
    b.to_mesh(m2); b.free(); o = bpy.data.objects.new('fang', m2); col.objects.link(o); m2.materials.append(WHITE)
    R = HEAD_R @ rot('x', 180)
    place(o, hw(V(s * 0.047, -0.43, MOUTH_TOP - 0.004)), R, (HS, HS, HS))
# whiskers
for s in (-1, 1):
    for k, (dz, ln_, bend) in enumerate(((0.05, 0.40, 0.03), (0.0, 0.44, 0.0), (-0.055, 0.40, -0.03))):
        cu = bpy.data.curves.new('wh', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.0024; cu.bevel_resolution = 2
        sp = cu.splines.new('BEZIER'); sp.bezier_points.add(1)
        a = V(s * 0.085, -0.385, -0.105 + dz * 0.35); bpt = V(s * (0.085 + ln_), -0.30, -0.10 + dz * 2.2)
        for j, p in enumerate((a, bpt)):
            q = hw(p); bp = sp.bezier_points[j]; bp.co = Vector(q)
            bp.handle_left_type = bp.handle_right_type = 'AUTO'
        sp.bezier_points[0].handle_right_type = 'FREE'; sp.bezier_points[0].handle_right = Vector(hw(a + (bpt - a) * 0.4 + V(0, -0.03, bend)))
        o = bpy.data.objects.new('wh', cu); col.objects.link(o); cu.materials.append(WHITE)
# pads
for c, hs, n, up in PADS:
    ellipsoid('pad', PINK, c, frame(n, up), (hs[0], hs[1], hs[2]), 24)

# necklace
pts = D['neck'].astype(float)
cu = bpy.data.curves.new('chain', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.011; cu.bevel_resolution = 3
sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
for i, p in enumerate(pts): sp.points[i].co = (*p, 1)
sp.use_cyclic_u = True
o = bpy.data.objects.new('chain', cu); col.objects.link(o); cu.materials.append(GOLD)
def octa(name, m, c, cols, scale):
    me2 = bpy.data.meshes.new(name)
    v = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    f = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    me2.from_pydata(v, [], f); me2.materials.append(m)
    o = bpy.data.objects.new(name, me2); col.objects.link(o); place(o, c, cols, scale); return o
front = np.argmin(pts[:, 1] + 0.0 * pts[:, 0])
low = np.argmin(pts[:, 2])
NC = len(pts)
for k in (-3, -2, -1, 1, 2, 3):
    i = (low + k * 13) % NC
    p = pts[i]; tg = pts[(i + 1) % NC] - pts[i - 1]
    nrm = p - NECK_C; nrm[2] = 0; nrm /= np.linalg.norm(nrm)
    R = frame(nrm, V(0, 0, 1))
    octa('bead', GEM, p + nrm * 0.012, R, (0.022, 0.016, 0.026))
    octa('beadg', GOLD, p + nrm * 0.006, R, (0.03, 0.01, 0.034))
p = pts[low]; nrm = p - NECK_C; nrm[2] = 0; nrm /= np.linalg.norm(nrm)
R = frame(nrm, V(0, 0, 1))
PC = p + nrm * 0.03 + V(0, 0, -0.105)
octa('pend_gem', GEM, PC + nrm * 0.008, R, (0.058, 0.03, 0.082))
# gold rhombus frame
cu = bpy.data.curves.new('pframe', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 0.007
sp = cu.splines.new('POLY'); sp.points.add(3); sp.use_cyclic_u = True
for i, (dx, dz) in enumerate(((0, 0.092), (0.066, 0), (0, -0.092), (-0.066, 0))):
    q = PC + R @ V(dx, 0, dz) + nrm * 0.004; sp.points[i].co = (*q, 1)
o = bpy.data.objects.new('pframe', cu); col.objects.link(o); cu.materials.append(GOLD)
# bail + little star charm
octa('bail', GOLD, PC + R @ V(0, 0, 0.105), R, (0.012, 0.01, 0.018))
octa('star', GOLD, PC + R @ V(0.012, 0, -0.125), R @ rot('y', 20), (0.018, 0.006, 0.026))

# ---------------------------------------------------------------- fur
if FUR:
    def hair(name, group, length, count, mslot, child=24, step=5, rnd=0.12, align=(0, 0, -0.45), clump=0.45, rad=0.0045):
        md = body.modifiers.new(name, 'PARTICLE_SYSTEM'); ps = md.particle_system
        st = ps.settings; st.name = name
        st.type = 'HAIR'; st.count = count; st.hair_step = step
        st.emit_from = 'FACE'; st.use_emit_random = True; st.distribution = 'JIT'; st.use_even_distribution = True
        # hair length = 4 * |velocity|: scale every velocity term by length / 4
        st.normal_factor = length / 4; st.factor_random = rnd * length / 4
        st.object_align_factor = tuple(a_ * length / 4 for a_ in align)
        st.material_slot = mslot
        st.child_type = 'INTERPOLATED'; st.child_percent = 4; st.rendered_child_count = child
        st.clump_factor = clump; st.clump_shape = -0.35; st.length_random = 0.35
        st.roughness_1 = 0.012; st.roughness_1_size = 1.0
        st.roughness_endpoint = 0.035; st.roughness_end_shape = 1.0
        st.roughness_2 = 0.03; st.roughness_2_size = 1.0; st.roughness_2_threshold = 0.6
        st.root_radius = 1.0; st.tip_radius = 0.0; st.radius_scale = rad; st.use_close_tip = True
        st.render_step = 4; st.display_step = 2
        ps.vertex_group_density = group
        if group == 'dens': ps.vertex_group_length = 'ln'
        ps.seed = hash(name) % 1000
        return ps
    hair('fur', 'dens', 0.2, 28000, 'fur', child=26, clump=0.72)
    hair('tuft', 'tuft', 0.09, 350, 'tuft', child=18, align=(0, 0, 0.9), clump=0.7, rnd=0.25, rad=0.0035)

# ---------------------------------------------------------------- stage
def plane(name, size, loc, rotd=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=[math.radians(a) for a in rotd])
    o = bpy.context.object; o.name = name; o.scale = (*size, 1); return o

floor = plane('floor', (30, 30), (0, 0, 0))
m, nt, N, L = node_mat('floor')
tc = N.new('ShaderNodeTexCoord'); sp_ = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp_.inputs[0])
# pattern computed in floor-object space (scale 30 -> multiply by 30)
def M(op, a, b=None, v=None):
    n = N.new('ShaderNodeMath'); n.operation = op
    (L.new(a, n.inputs[0]) if not isinstance(a, (int, float)) else n.inputs.__getitem__(0).__setattr__('default_value', a))
    if b is not None:
        (L.new(b, n.inputs[1]) if not isinstance(b, (int, float)) else n.inputs.__getitem__(1).__setattr__('default_value', b))
    return n.outputs[0]
x = M('MULTIPLY', sp_.outputs[0], 30.0); y = M('MULTIPLY', sp_.outputs[1], 30.0)
y = M('ADD', y, -0.05)
cmb = N.new('ShaderNodeCombineXYZ'); L.new(x, cmb.inputs[0]); L.new(y, cmb.inputs[1])
rl = N.new('ShaderNodeVectorMath'); rl.operation = 'LENGTH'; L.new(cmb.outputs[0], rl.inputs[0]); r = rl.outputs['Value']
ax_ = M('ABSOLUTE', x); ay_ = M('ABSOLUTE', y)
dia = M('ADD', ax_, ay_); sq = M('MAXIMUM', ax_, ay_)
def line(v, c, w):
    d = M('ABSOLUTE', M('ADD', v, -c)); return M('SUBTRACT', 1.0, M('SMOOTH_MIN', M('DIVIDE', d, w), 1.0) if False else M('MINIMUM', M('DIVIDE', d, w), 1.0))
acc = None
for (v, c, w) in ((r, 1.02, 0.012), (r, 0.94, 0.008), (r, 0.70, 0.009), (r, 0.46, 0.006), (dia, 0.92, 0.008), (sq, 0.65, 0.008)):
    l_ = line(v, c, w)
    acc = l_ if acc is None else M('MAXIMUM', acc, l_)
# clip star lines to inside the circle
inside = M('LESS_THAN', r, 0.95)
acc2 = None
for (v, c, w) in ((dia, 0.92, 0.008), (sq, 0.65, 0.008)):
    l_ = M('MULTIPLY', line(v, c, w), inside); acc2 = l_ if acc2 is None else M('MAXIMUM', acc2, l_)
rings = None
for (c, w) in ((1.02, 0.012), (0.94, 0.008), (0.70, 0.009), (0.46, 0.006)):
    l_ = line(r, c, w); rings = l_ if rings is None else M('MAXIMUM', rings, l_)
pat = M('MAXIMUM', rings, acc2)
glow = M('MULTIPLY', M('SUBTRACT', 1.0, M('MINIMUM', M('DIVIDE', M('ABSOLUTE', M('ADD', r, -0.98)), 0.16), 1.0)), 0.25)
pat = M('ADD', pat, glow)
p = N.new('ShaderNodeBsdfPrincipled'); p.inputs['Base Color'].default_value = (0.012, 0.01, 0.03, 1); p.inputs['Roughness'].default_value = 0.22
p.inputs['Emission Color'].default_value = (1.0, 0.72, 0.36, 1); L.new(pat, p.inputs['Emission Strength'])
o_ = N.new('ShaderNodeOutputMaterial'); L.new(p.outputs[0], o_.inputs[0])
floor.data.materials.append(m)

back = plane('back', (24, 14), (0, 5, 5), (90, 0, 0))
m, nt, N, L = node_mat('back')
tc = N.new('ShaderNodeTexCoord'); sp_ = N.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sp_.inputs[0])
x = M('MULTIPLY', sp_.outputs[0], 24.0); yv = M('MULTIPLY', sp_.outputs[1], 14.0)
g = M('EXPONENT', M('MULTIPLY', M('MULTIPLY', x, x), -0.08))
beam = M('EXPONENT', M('MULTIPLY', M('MULTIPLY', x, x), -0.9))
beam = M('MULTIPLY', beam, M('MULTIPLY', M('ADD', M('MULTIPLY', yv, 0.08), 0.6), 0.45))
ramp = N.new('ShaderNodeValToRGB'); L.new(g, ramp.inputs[0])
ramp.color_ramp.elements[0].color = (0.006, 0.005, 0.02, 1); ramp.color_ramp.elements[1].color = (0.05, 0.04, 0.13, 1)
em = N.new('ShaderNodeEmission'); L.new(ramp.outputs[0], em.inputs[0])
em2 = N.new('ShaderNodeEmission'); em2.inputs[0].default_value = (0.30, 0.24, 0.45, 1); L.new(beam, em2.inputs[1])
ad = N.new('ShaderNodeAddShader'); L.new(em.outputs[0], ad.inputs[0]); L.new(em2.outputs[0], ad.inputs[1])
o_ = N.new('ShaderNodeOutputMaterial'); L.new(ad.outputs[0], o_.inputs[0])
back.data.materials.append(m)

sc.world = bpy.data.worlds.new('w')
if not sc.world.node_tree: sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.02, 0.018, 0.05, 1)

def light(name, kind, loc, target, energy, color, size=1.0, spot=None):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = color
    if kind == 'AREA': ld.shape = 'DISK'; ld.size = size
    if kind == 'SPOT': ld.spot_size = math.radians(spot or 40); ld.spot_blend = 0.6; ld.shadow_soft_size = size
    o = bpy.data.objects.new(name, ld); col.objects.link(o); o.location = loc
    d = Vector(target) - Vector(loc); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o
light('key', 'AREA', (1.6, -3.8, 4.6), (0, 0, 1.5), 420, (1.0, 0.92, 0.9), 2.5)
light('top', 'SPOT', (0.1, 0.5, 6.5), (0, 0, 1.4), 3800, (1.0, 0.84, 0.66), 0.6, 34)
light('rimL', 'AREA', (-3.2, 3.0, 3.2), (-0.2, 0, 1.5), 520, (0.6, 0.45, 0.95), 2.0)
light('rimR', 'AREA', (3.3, 2.6, 2.8), (0.2, 0, 1.4), 480, (0.55, 0.58, 1.0), 2.0)
light('fill', 'AREA', (-1.5, -5, 1.3), (0, 0, 1.2), 140, (0.6, 0.62, 1.0), 4.0)
light('face', 'AREA', (0.4, -2.2, 2.3), hw(V(0, -0.3, 0)), 22, (1.0, 0.9, 0.85), 0.8)

# ---------------------------------------------------------------- decorations
import bmesh
def emis_mat(name, color, strength, soft=True):
    m, nt, N, L = node_mat(name)
    e = N.new('ShaderNodeEmission'); e.inputs[0].default_value = (*color, 1); e.inputs[1].default_value = strength
    out = N.new('ShaderNodeOutputMaterial')
    if soft:
        lw = N.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value = 0.35
        tr = N.new('ShaderNodeBsdfTransparent'); mx = N.new('ShaderNodeMixShader')
        L.new(lw.outputs['Facing'], mx.inputs[0]); L.new(e.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], out.inputs[0])
    else:
        L.new(e.outputs[0], out.inputs[0])
    return m
FLAME = emis_mat('flame', (0.10, 0.32, 1.0), 1.7)
RINGM = emis_mat('ring', (0.36, 0.24, 1.0), 1.5, False)
SPARK = emis_mat('spark', (1.0, 0.85, 0.6), 6.0, False)
PAWG = emis_mat('pawglow', (0.35, 0.55, 1.0), 2.2, False)

def flame(c, size, lean):
    me_ = bpy.data.meshes.new('flame'); b = bmesh.new()
    bmesh.ops.create_uvsphere(b, u_segments=32, v_segments=20, radius=1.0)
    for v in b.verts:
        z = v.co.z
        if z > 0:
            k = z ** 1.6
            v.co.x *= (1 - 0.82 * k); v.co.y *= (1 - 0.82 * k)
            v.co.z = z * 2.1
            v.co.x += lean * k * k * 0.9
    for f in b.faces: f.smooth = True
    b.to_mesh(me_); b.free(); me_.materials.append(FLAME)
    o = bpy.data.objects.new('flame', me_); col.objects.link(o); o.location = c; o.scale = (size, size * 0.6, size)
    # inner bright core
    o2 = o.copy(); o2.data = o.data; col.objects.link(o2); o2.scale = (size * 0.55, size * 0.35, size * 0.55); o2.location = (c[0], c[1] - 0.01, c[2] - size * 0.15)
flame((-0.98, -0.2, 2.38), 0.11, 1.3)
flame((1.02, -0.15, 1.58), 0.12, -1.3)

def ring(rad, tilt, yaw, start, arc, w=0.009, zc=1.25):
    me_ = bpy.data.meshes.new('ring'); b = bmesh.new()
    n = 160; segs = 8
    rows = []
    for i in range(n + 1):
        a = math.radians(start + arc * i / n)
        fade = math.sin(math.pi * i / n)
        r_ = []
        for j in range(segs):
            t = 2 * math.pi * j / segs
            ww = w * (0.25 + 0.75 * fade)
            p = Vector(((rad + ww * math.cos(t)) * math.cos(a), (rad + ww * math.cos(t)) * math.sin(a), ww * math.sin(t)))
            r_.append(b.verts.new(p))
        rows.append(r_)
    for i in range(n):
        for j in range(segs):
            b.faces.new((rows[i][j], rows[i][(j + 1) % segs], rows[i + 1][(j + 1) % segs], rows[i + 1][j]))
    b.to_mesh(me_); b.free(); me_.materials.append(RINGM)
    o = bpy.data.objects.new('ring', me_); col.objects.link(o)
    o.rotation_euler = (math.radians(tilt), 0, math.radians(yaw)); o.location = (0, 0, zc)
ring(1.05, -13, 8, 150, 260, 0.010, 0.98)
ring(0.98, -10, 20, 170, 230, 0.006, 1.06)
ring(0.92, 16, -25, 200, 200, 0.006, 1.72)

def star4(c, s, rotz=0):
    me_ = bpy.data.meshes.new('spark'); v = [(0, 0, 0)]; f = []
    for k in range(8):
        a = math.pi / 4 * k; r_ = 1.0 if k % 2 == 0 else 0.16
        v.append((r_ * math.cos(a), 0, r_ * math.sin(a)))
    for k in range(8): f.append((0, 1 + k, 1 + (k + 1) % 8))
    me_.from_pydata(v, [], f); me_.materials.append(SPARK)
    o = bpy.data.objects.new('spark', me_); col.objects.link(o); o.location = c; o.scale = (s, s, s); o.rotation_euler = (0, math.radians(rotz), 0)
rng = np.random.default_rng(7)
for i in range(26):
    ang = rng.uniform(0, 2 * math.pi); rad_ = rng.uniform(0.85, 1.35)
    c = (rad_ * math.cos(ang) * 1.05, -0.6 - rng.uniform(0, 0.4), 1.35 + rad_ * math.sin(ang) * 1.15)
    star4(c, rng.uniform(0.012, 0.045) * (2.2 if i < 5 else 1))

def pawprint(c, s):
    me_ = bpy.data.meshes.new('paw'); b = bmesh.new()
    def disc(x, z, rx, rz):
        ring_ = []
        for k in range(20):
            a = 2 * math.pi * k / 20; ring_.append(b.verts.new((x + rx * math.cos(a), 0, z + rz * math.sin(a))))
        b.faces.new(ring_)
    disc(0, -0.2, 0.42, 0.34)
    for x, z in ((-0.5, 0.3), (-0.18, 0.55), (0.18, 0.55), (0.5, 0.3)): disc(x, z, 0.16, 0.2)
    b.to_mesh(me_); b.free(); me_.materials.append(PAWG)
    o = bpy.data.objects.new('paw', me_); col.objects.link(o); o.location = c; o.scale = (s, s, s)
pawprint((-1.0, -0.4, 0.72), 0.07)
pawprint((0.95, -0.35, 1.08), 0.06)

camd = bpy.data.cameras.new('cam'); cam = bpy.data.objects.new('cam', camd); col.objects.link(cam); sc.camera = cam
VIEWS = {'front': ((0.25, -7.4, 1.62), (0.02, 0, 1.28), 85, 900, 1125),
         'face': ((0.6, -3.6, 2.12), hw(V(0, -0.2, -0.02)), 85, 900, 900),
         'side': ((-5.5, -4.6, 1.5), (-0.1, 0, 1.25), 85, 900, 1125),
         'three': ((3.6, -6.0, 1.9), (0.0, 0, 1.3), 85, 900, 1125)}
loc, tgt, lens, rx, ry = VIEWS[VIEW]
cam.location = loc; camd.lens = lens
cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
sc.render.resolution_x, sc.render.resolution_y = rx, ry
sc.render.resolution_percentage = PCT
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 16
try:
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e: print('look', e)
sc.render.filepath = OUT
t0 = time.time(); bpy.ops.render.render(write_still=True); print('render', round(time.time() - t0, 1))
if len(sys.argv) > 6: bpy.ops.wm.save_as_mainfile(filepath=sys.argv[6])
