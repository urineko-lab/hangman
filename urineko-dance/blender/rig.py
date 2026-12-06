# Shared character layout (world units, Z up, character faces -Y toward the camera).
import numpy as np

def rot(ax, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    if ax == 'x': return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    if ax == 'y': return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

V = lambda *a: np.array(a, dtype=float)

# ---- head (local frame: x = cat's left -> viewer right, -y = forward, z = up)
HEAD_C = V(0.03, 0.0, 1.86)
HS = 1.12                                                   # head scale
HEAD_R = rot('z', 14) @ rot('y', -14) @ rot('x', -7)     # world_from_local
SKULL = V(0.44, 0.39, 0.35)
CHEEK = [(V(s * 0.25, -0.17, -0.12), V(0.21, 0.20, 0.17)) for s in (-1, 1)]
MUZZLE = (V(0, -0.29, -0.13), V(0.13, 0.11, 0.09))
CHIN = (V(0, -0.20, -0.24), V(0.16, 0.14, 0.10))
EYE = [V(s * 0.185, -0.335, 0.025) for s in (-1, 1)]      # socket centres
EYE_R = V(0.102, 0.055, 0.106)
EYE_YAW = 7                                               # eyes turn outward a bit
NOSE = V(0, -0.418, -0.075)
MOUTH = V(0, -0.40, -0.158)
MOUTH_R = V(0.082, 0.09, 0.105)
MOUTH_TOP = -0.166
EARS = [dict(base=V(s * 0.26, 0.06, 0.21), tip=V(s * 0.41, 0.08, 0.52), r1=0.205, r2=0.068, flat=0.30)
        for s in (-1, 1)]

# ---- body (world)
BELLY = (V(-0.02, -0.03, 1.00), V(0.33, 0.29, 0.33))
CHEST = (V(0.01, -0.04, 1.33), V(0.31, 0.27, 0.28))
HIPS = (V(-0.05, 0.03, 0.80), V(0.30, 0.26, 0.22))
NECK = (V(0.02, -0.02, 1.38), V(0.03, 0.0, 1.62), 0.21, 0.18)

ARM_L = dict(s=V(0.26, 0.0, 1.45), e=V(0.47, -0.08, 1.72), w=V(0.63, -0.12, 2.0), r=(0.125, 0.105, 0.095),
             paw=V(0.67, -0.13, 2.10), paw_r=V(0.125, 0.10, 0.135))
ARM_R = dict(s=V(-0.25, -0.02, 1.42), e=V(-0.37, -0.24, 1.30), w=V(-0.41, -0.43, 1.25), r=(0.125, 0.105, 0.095),
             paw=V(-0.41, -0.50, 1.23), paw_r=V(0.125, 0.13, 0.11))
LEG_S = dict(h=V(0.0, 0.03, 0.74), k=V(-0.01, -0.05, 0.40), a=V(-0.01, 0.02, 0.11), r=(0.19, 0.115, 0.085),
             foot=V(-0.01, -0.07, 0.07), foot_r=V(0.11, 0.155, 0.075))
LEG_U = dict(h=V(-0.17, -0.02, 0.80), k=V(-0.25, -0.38, 0.93), a=V(-0.27, -0.42, 0.70), r=(0.19, 0.13, 0.11),
             foot=V(-0.28, -0.47, 0.67), foot_r=V(0.115, 0.08, 0.14))
TAIL = [(V(-0.10, 0.22, 0.82), 0.09), (V(-0.35, 0.36, 0.86), 0.12), (V(-0.62, 0.40, 0.98), 0.14),
        (V(-0.82, 0.38, 1.18), 0.15), (V(-0.90, 0.33, 1.42), 0.14), (V(-0.83, 0.27, 1.62), 0.12),
        (V(-0.68, 0.22, 1.74), 0.09), (V(-0.52, 0.18, 1.72), 0.06)]

# paw pads (world): (centre, half-size, normal) - pink, no fur
def _pads(paw, pr, normal, up, side, depth):
    n = normal / np.linalg.norm(normal); u = up / np.linalg.norm(up); sd = side / np.linalg.norm(side)
    face = paw + n * depth * 0.97
    out = [(face - u * pr * 0.18, V(0.052, 0.022, 0.043), n, u)]
    for i, dx in enumerate((-0.068, -0.024, 0.024, 0.068)):
        out.append((face + sd * dx * (pr / 0.12) + u * pr * (0.55 - 0.18 * abs(dx) / 0.068) - n * 0.006,
                    V(0.023, 0.016, 0.026), n, u))
    return out

PADS = _pads(ARM_L['paw'], 0.125, V(0.05, -1, 0.05), V(0.25, 0, 1), V(1, 0, -0.25), 0.10) + \
       _pads(LEG_U['foot'], 0.13, V(0, -1, 0.05), V(0, 0, 1), V(1, 0, 0), 0.08)

def head_local(p):
    """world points (N,3) -> head-local"""
    return (p - HEAD_C) @ HEAD_R / HS

def head_world(p):
    return (p * HS) @ HEAD_R.T + HEAD_C

# necklace: ellipse around the neck, front tipped down, body turned slightly to viewer right
NECK_C = V(0.03, -0.02, 1.575)
NECK_AB = (0.285, 0.27)
NECK_TILT = 24
NECK_YAW = 14

def necklace_pts(n=160):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    p = np.stack([NECK_AB[0] * np.cos(t), NECK_AB[1] * np.sin(t), np.zeros_like(t)], 1)
    p[:, 2] += -0.05 * np.clip(-np.sin(t), 0, 1) ** 2        # sag at the front
    R = rot('z', NECK_YAW) @ rot('x', NECK_TILT)
    return p @ R.T + NECK_C, t
