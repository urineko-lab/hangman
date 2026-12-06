# Build the cat's body as one signed distance field, mesh it, and compute fur weights.
import numpy as np, time, sys
from skimage.measure import marching_cubes
import os
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rig import *

VOX = float(sys.argv[1]) if len(sys.argv) > 1 else 0.007
f32 = np.float32

def ell(p, c, r):
    q = (p - c) / r
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm((p - c) / (r * r), axis=-1)
    return (k0 * (k0 - 1) / np.maximum(k1, 1e-6)).astype(f32)

def rcone(p, a, b, r1, r2):
    # iq round cone
    ba = b - a; l2 = ba @ ba; rr = r1 - r2; a2 = l2 - rr * rr; il2 = 1.0 / l2
    pa = p - a
    y = pa @ ba
    z = y - l2
    xv = pa * l2 - y[..., None] * ba
    x2 = np.einsum('...i,...i->...', xv, xv)
    y2 = y * y * l2; z2 = z * z * l2
    k = np.sign(rr) * rr * rr * x2
    out = np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - r2,
          np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - r1,
                   (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - r1))
    return out.astype(f32)

def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return (b * (1 - h) + a * h - k * h * (1 - h)).astype(f32)

def ssub(a, b, k):  # a minus b
    return -smin(-a, b, k)

def body_sdf(P):
    # ---------- head (local)
    H = head_local(P)
    d = ell(H, V(0, 0, 0), SKULL)
    for c, r in CHEEK: d = smin(d, ell(H, c, r), 0.10)
    d = smin(d, ell(H, *MUZZLE), 0.07)
    d = smin(d, ell(H, *CHIN), 0.08)
    for e in EARS:
        ax = e['tip'] - e['base']; ax /= np.linalg.norm(ax)
        fwd = V(0.0, -1, 0.0) - ax * ax[1] * -1; fwd /= np.linalg.norm(fwd)
        # ear faces forward and a little outward
        side = np.cross(ax, fwd)
        Rm = np.stack([side, fwd, ax], 1)
        L = (H - e['base']) @ Rm
        L0 = L.copy(); L0[..., 1] /= e['flat']
        ln = np.linalg.norm(e['tip'] - e['base'])
        outer = rcone(L0, V(0, 0, 0), V(0, 0, ln), e['r1'], e['r2']) * e['flat']
        L1 = L.copy(); L1[..., 1] = (L1[..., 1] - 0.05) / (e['flat'] * 0.85)
        inner = rcone(L1, V(0, 0, 0.03), V(0, 0, ln * 0.93), e['r1'] * 0.8, e['r2'] * 0.4) * e['flat']
        ear = ssub(outer, inner, 0.015)
        d = smin(d, ear, 0.05)
    for c in EYE: d = ssub(d, ell(H, c + V(0, -0.01, 0), EYE_R * V(1.05, 1, 1.05)), 0.03)
    cav = np.maximum(ell(H, MOUTH, MOUTH_R), (H[..., 2] - MOUTH_TOP).astype(f32))
    d = ssub(d, cav, 0.018)
    for sx in (-1, 1): d = smin(d, ell(H, V(sx * 0.034, -0.392, MOUTH_TOP + 0.004), V(0.036, 0.03, 0.026)), 0.012)
    d = d * HS
    # ---------- body (world)
    b = smin(ell(P, *BELLY), ell(P, *CHEST), 0.15)
    b = smin(b, ell(P, *HIPS), 0.12)
    b = smin(b, rcone(P, NECK[0], NECK[1], NECK[2], NECK[3]), 0.1)
    d = smin(d, b, 0.12)
    for A in (ARM_L, ARM_R):
        a = smin(rcone(P, A['s'], A['e'], A['r'][0], A['r'][1]), rcone(P, A['e'], A['w'], A['r'][1], A['r'][2]), 0.05)
        a = smin(a, ell(P, A['paw'], A['paw_r']), 0.05)
        d = smin(d, a, 0.07)
    for L in (LEG_S, LEG_U):
        a = smin(rcone(P, L['h'], L['k'], L['r'][0], L['r'][1]), rcone(P, L['k'], L['a'], L['r'][1], L['r'][2]), 0.06)
        a = smin(a, ell(P, L['foot'], L['foot_r']), 0.06)
        d = smin(d, a, 0.13)
    t = None
    for (p0, r0), (p1, r1) in zip(TAIL[:-1], TAIL[1:]):
        s = rcone(P, p0, p1, r0, r1)
        t = s if t is None else smin(t, s, 0.07)
    d = smin(d, t, 0.06)
    # toes: small bumps on the paws/feet
    for A, up, fw in ((ARM_L, V(0.25, 0, 1), V(0, -1, 0)), (ARM_R, V(0, -1, -0.3), V(0, 0, 1)),
                      (LEG_S, V(0, -1, 0.15), V(0, 0, 1)), (LEG_U, V(0, 0, 1), V(0, -1, 0))):
        c = A['paw'] if 'paw' in A else A['foot']
        rr = A['paw_r'] if 'paw' in A else A['foot_r']
        u = up / np.linalg.norm(up); side = np.cross(u, fw); side /= np.linalg.norm(side)
        ext = np.abs(u) @ rr
        for dx in (-0.066, -0.022, 0.022, 0.066):
            tc = c + u * (ext * 0.78 - 0.25 * abs(dx)) + side * dx * 1.05
            d = smin(d, ell(P, tc, V(0.036, 0.036, 0.036)), 0.02)
    return d

t0 = time.time()
lo = V(-1.25, -0.80, -0.04); hi = V(1.05, 0.62, 2.72)
n = np.ceil((hi - lo) / VOX).astype(int) + 1
xs = [np.linspace(lo[i], lo[i] + VOX * (n[i] - 1), n[i]).astype(f32) for i in range(3)]
vol = np.empty(n, f32)
for i in range(0, n[0], 24):
    X, Y, Z = np.meshgrid(xs[0][i:i + 24], xs[1], xs[2], indexing='ij')
    P = np.stack([X, Y, Z], -1).astype(np.float64)
    vol[i:i + 24] = body_sdf(P)
print('sdf', n, round(time.time() - t0, 1), 's')
verts, faces, normals, _ = marching_cubes(vol, 0.0, spacing=(VOX, VOX, VOX))
verts += lo
print('mc', verts.shape, faces.shape, round(time.time() - t0, 1), 's')

# ---------- per-vertex fur weights
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

Hl = head_local(verts)
dens = np.ones(len(verts)); ln = np.full(len(verts), 0.5)
mat = np.zeros(len(verts), int)   # 0 fur-skin, 1 inner ear, 2 mouth
def ellr(p, c, r): return np.linalg.norm((p - c) / r, axis=-1)
# eyes / mouth / nose bald
for c in EYE: dens *= sstep(1.0, 1.16, ellr(Hl, c, EYE_R))
dens *= 1 - (1 - sstep(1.0, 1.16, ellr(Hl, MOUTH, MOUTH_R))) * (Hl[:, 2] < MOUTH_TOP + 0.012)
dens *= sstep(0.85, 1.2, ellr(Hl, NOSE, V(0.045, 0.04, 0.032)))
mat[(ellr(Hl, MOUTH, MOUTH_R * 1.04) < 1) & (Hl[:, 2] < MOUTH_TOP + 0.004)] = 2
# inner ear
inner = np.zeros(len(verts), bool); tuft = np.zeros(len(verts))
for e in EARS:
    ax = e['tip'] - e['base']; ax /= np.linalg.norm(ax)
    fwd = V(0.0, -1, 0.0) - ax * ax[1] * -1; fwd /= np.linalg.norm(fwd)
    side = np.cross(ax, fwd); Rm = np.stack([side, fwd, ax], 1)
    L = (Hl - e['base']) @ Rm; lnE = np.linalg.norm(e['tip'] - e['base'])
    hgt = L[:, 2] / lnE
    rad = e['r1'] * 0.8 * (1 - hgt) + e['r2'] * 0.4 * hgt
    ins = (hgt > 0.08) & (hgt < 0.97) & (np.abs(L[:, 0]) < rad * 0.98) & (L[:, 1] > -0.004)
    inner |= ins
    tuft += ins * sstep(0.5, 0.12, hgt) * sstep(rad * 0.9, rad * 0.2, L[:, 0] * np.sign(e['base'][0]) * -1 + rad * 0.3)
    onear = (hgt > 0.12)
    ln = np.where(onear, 0.14, ln)
mat[inner] = 1; dens[inner] = 0
# face front short, cheeks long
front = sstep(-0.18, -0.32, Hl[:, 1]) * sstep(0.34, 0.2, np.abs(Hl[:, 0])) * sstep(-0.32, -0.2, Hl[:, 2])
ln = ln * (1 - front) + 0.12 * front
cheek = sstep(0.24, 0.40, np.abs(Hl[:, 0])) * sstep(0.08, -0.06, Hl[:, 2]) * sstep(-0.4, -0.1, Hl[:, 2] - 0.0) * (Hl[:, 1] < 0.15)
ln = np.maximum(ln, 0.95 * cheek)
headtop = sstep(0.12, 0.3, Hl[:, 2]) * (np.linalg.norm(Hl, axis=1) < 0.5)
ln = np.where(headtop > 0, ln * (1 - headtop) + 0.38 * headtop, ln)
# body
z = verts[:, 2]
chest = sstep(1.62, 1.5, z) * sstep(1.12, 1.3, z) * sstep(-0.05, -0.18, verts[:, 1])
ln = np.maximum(ln, 0.75 * chest)
# tail
tp = np.array([p for p, _ in TAIL])
dt = np.min(np.linalg.norm(verts[:, None, :] - tp[None], axis=-1), 1)
ln = np.where(dt < 0.17, 0.95, ln)
# paws and feet: short
for c in (ARM_L['paw'], ARM_R['paw'], LEG_S['foot'], LEG_U['foot']):
    dp = np.linalg.norm(verts - c, axis=1)
    ln = np.where(dp < 0.2, ln * sstep(0.08, 0.2, dp) + 0.2 * sstep(0.2, 0.08, dp), ln)
for c, hs, nrm, up in PADS:
    dens *= sstep(1.0, 1.6, np.linalg.norm((verts - c) / (hs * 1.25), axis=1))
# thighs / elbows fluffier
for c in (LEG_S['h'] + V(0, -0.05, -0.08), LEG_U['k'] + V(0, 0.05, -0.02), ARM_L['e'], ARM_R['e']):
    ln = np.maximum(ln, 0.62 * sstep(0.2, 0.05, np.linalg.norm(verts - c, axis=1)))
# necklace: march outward from the neck centre until we leave the body
raw, tt = necklace_pts(200)
dirs = raw - NECK_C; dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
rr = np.full(len(raw), 0.10)
for it in range(120):
    q = NECK_C + dirs * rr[:, None]
    dd = body_sdf(q[None])[0]
    rr += np.clip(-dd + 0.001, 0.0, 0.04) * (dd < 0)
print('neck radius', rr.min().round(3), rr.max().round(3))
neckpts = NECK_C + dirs * (rr[:, None] + 0.06)
nk = neckpts
dn = np.min(np.linalg.norm(verts[:, None, :] - nk[None], axis=-1), 1)
ln *= 0.15 + 0.85 * sstep(0.05, 0.14, dn)
# ---------- stripes ("uri" melon pattern): forehead, back/flanks, tail rings
stripe = np.zeros(len(verts))
phi = np.arctan2(Hl[:, 0], Hl[:, 2] + 0.22)
fore = sstep(0.35, 0.8, np.cos(phi * 2 * np.pi / 0.30)) * sstep(0.03, 0.15, Hl[:, 2]) * sstep(0.85, 0.6, np.abs(phi)) \
       * sstep(0.42, 0.2, Hl[:, 1]) * (np.linalg.norm(Hl, axis=1) < 0.62) * sstep(1.25, 1.6, ellr(Hl, EYE[0], EYE_R)) * sstep(1.25, 1.6, ellr(Hl, EYE[1], EYE_R))
# ears and inner ear excluded
fore *= ~inner
stripe = np.maximum(stripe, fore * 0.85)
th = np.arctan2(verts[:, 0] - 0.0, verts[:, 1] + 0.02)
torso = sstep(0.5, 0.62, verts[:, 2]) * sstep(1.62, 1.48, verts[:, 2]) * (np.linalg.norm(Hl, axis=1) > 0.62) \
        * sstep(0.5, 0.4, np.hypot(verts[:, 0], verts[:, 1] + 0.02))
backs = sstep(0.3, 0.72, np.cos(th * 2 * np.pi / 0.42)) * sstep(1.9, 1.5, np.abs(th)) * torso
stripe = np.maximum(stripe, backs * 0.8)
# tail arc length
seg_s = [0.0]
for (p0, _), (p1, _) in zip(TAIL[:-1], TAIL[1:]): seg_s.append(seg_s[-1] + np.linalg.norm(p1 - p0))
best = np.full(len(verts), 9.0); arc = np.zeros(len(verts))
for k, ((p0, _), (p1, _)) in enumerate(zip(TAIL[:-1], TAIL[1:])):
    d_ = p1 - p0; l2 = d_ @ d_; tt = np.clip((verts - p0) @ d_ / l2, 0, 1)
    dist = np.linalg.norm(verts - (p0 + tt[:, None] * d_), axis=1)
    m_ = dist < best; best[m_] = dist[m_]; arc[m_] = seg_s[k] + tt[m_] * np.sqrt(l2)
ontail = (best < 0.2) & (arc > 0.12)
rings = sstep(0.1, 0.6, np.cos(arc * 2 * np.pi / 0.24)) * ontail
stripe = np.maximum(stripe, rings * 0.85)
# thighs: a couple of soft bands
for L_ in (LEG_S, LEG_U):
    ax_ = L_['k'] - L_['h']; l_ = np.linalg.norm(ax_); tt = (verts - L_['h']) @ ax_ / l_ ** 2
    near = np.linalg.norm(verts - (L_['h'] + np.clip(tt, 0, 1)[:, None] * ax_), axis=1) < 0.26
    stripe = np.maximum(stripe, 0.6 * near * (tt > 0.15) * (tt < 0.95) * sstep(0.4, 0.8, np.cos(tt * 2 * np.pi / 0.42)))

# per-face material by majority of vertices
fm = np.max(mat[faces], axis=1)
np.savez_compressed(os.path.join(HERE, 'body.npz'), verts=verts.astype(f32), faces=faces.astype(np.int32),
                    fmat=fm.astype(np.int8), dens=dens.astype(f32), ln=np.clip(ln, 0, 1).astype(f32), tuft=np.clip(tuft, 0, 1).astype(f32), neck=neckpts.astype(f32), stripe=stripe.astype(f32))
print('done', round(time.time() - t0, 1), 's')
