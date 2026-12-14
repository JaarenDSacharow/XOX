"""The C001 street hoodie's hood, lying down: a bunched roll around the neck and a U-shaped drape down the upper back
(the street Meshy design). Shared by build_street_outfit.py (T pose: reserves the hood's UV space) and outfit_to_bind.py
(bind pose: the real shape, built on the bind-pose hoodie).

A grid: NT columns around the neck axis (theta = 0 straight back, +-THETA ends at the front, in the lapel tops) x NS
rows along one cross-section profile per column, in the plane of the neck axis and the column's horizontal direction,
relative to the hoodie's collar edge at that theta (radius r0, height z0):
  rows 0..NI-1           inner face: stands up from the collar to the rim height H (faces the neck: lining colour)
  rows NI..NI+NL-1       lip: a half roll of thickness ROLL over the top
  rows NI+NL..ROOT_ROW   outer face: down and out to the bulge (BULGE behind the neck, less at the sides)
  rows ROOT_ROW+1..NS-1  drape: down the back on the hoodie to DRAPE_BOT at the back centre (a U, gone by +-DRAPE_W)
The rim and roll taper off over the last TAPER degrees at the front ends. Every point is kept CLEAR cm outside the
outermost hoodie surface (and outside `avoid` surfaces: body, choker, hair) along its horizontal direction.
The grid size and row meanings are fixed, so the T and bind builds match vertex for vertex.
"""
import math

import numpy as np
from mathutils import Vector

THETA, TAPER = 100.0, 35.0
NI, NL, NO, ND = 4, 4, 4, 10
NT = 49
NS = NI + NL + NO + ND
ROOT_ROW = NI + NL + NO - 1              # the bulge on the back: where the hood's physics chain starts
LINING_ROWS = NI + NL // 2               # faces below this row show the lining (inner face + inner half of the lip)
H_BACK, H_SIDE = 3.6, 3.0                # rim height above the collar edge
ROLL = 2.2                               # lip thickness
IN0, IN1 = 1.3, 1.8                      # inner face: out from the collar edge at its foot, at its top
BULGE, BULGE_SIDE = 5.0, 1.4             # outer face: out from the collar edge, 1.5 cm under it
DRAPE_BOT, DRAPE_W = 121.0, 66.0
HEM, HEM_OFF = 1.3, 1.6                  # drape hem: height of the tuck-under strip, lift of the edge off the hoodie
HEM_ROW = NS - 2                         # faces between rows HEM_ROW and NS-1: the hem strip (seam colour)
CLEAR = 0.6
# kept for reports
TOP, TIP, RIM = None, DRAPE_BOT, ROLL


def faces():
    return [[j * NT + i, j * NT + i + 1, (j + 1) * NT + i + 1, (j + 1) * NT + i]
            for j in range(NS - 1) for i in range(NT - 1)]


def collar(verts, polys):
    """The hoodie's collar edge: (axis_xy, thetas, r0, z0) per grid column. verts (N, 3) world, polys: index lists.
    Open edges above 125 cm; per column the highest one within +-10 degrees (the lapel tops at the front ends)."""
    ec = {}
    for f in polys:
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            ec[k] = ec.get(k, 0) + 1
    bv = sorted({i for k, c in ec.items() if c == 1 for i in k})
    P = np.array([verts[i] for i in bv])
    P = P[P[:, 2] > 125.0]
    top = P[P[:, 2] > P[:, 2].max() - 4.0]
    wide = top[np.abs(top[:, 0]) > 0.8 * np.abs(top[:, 0]).max()]
    axis = np.array([float(np.median(P[:, 0])), float(wide[:, 1].mean())])
    th = np.degrees(np.arctan2(P[:, 0] - axis[0], P[:, 1] - axis[1]))
    rr = np.hypot(P[:, 0] - axis[0], P[:, 1] - axis[1])
    T = np.linspace(-THETA, THETA, NT)
    r0, z0 = np.zeros(NT), np.zeros(NT)
    for i, t in enumerate(T):
        d = np.abs(((th - t + 180) % 360) - 180)
        w = 10.0
        while not (d < w).any():
            w += 5.0
        m = d < w
        k = np.argmax(P[m, 2])
        r0[i], z0[i] = rr[m][k], P[m, 2][k]
    for _ in range(2):                                   # calm the collar edge's notches
        r0[1:-1] = 0.25 * r0[:-2] + 0.5 * r0[1:-1] + 0.25 * r0[2:]
        z0[1:-1] = 0.25 * z0[:-2] + 0.5 * z0[1:-1] + 0.25 * z0[2:]
    return axis, T, r0, z0


def _outer(bvhs, axis, n, z, u_from):
    """Outermost radius of the given surfaces along horizontal direction n at height z, by a ray from u_from inward
    (start it near the neck: from far out, the side columns' rays would hit the shoulder and the sleeve)."""
    best = None
    o = Vector((axis[0] + n[0] * u_from, axis[1] + n[1] * u_from, z))
    d = Vector((-n[0], -n[1], 0.0))
    for b in bvhs:
        loc, _, _, dist = b.ray_cast(o, d, u_from)
        if loc is not None:
            r = u_from - dist
            best = r if best is None else max(best, r)
    return best


def grid(bvh, verts, polys, avoid=(), push=()):
    """Hood vertex positions (NT*NS, 3), a point on the hoodie under each (for its skin weights) and the number of
    drape rays that missed the hoodie. bvh: the hoodie; verts/polys: the hoodie mesh (world); avoid: more BVHs to stay
    outside along horizontal rays (hair cards: no usable normals); push: BVHs with outward normals (the body) that the
    finished hood is pushed out of along their normals, like the hoodie (rays cannot follow the shoulder slope)."""
    axis, T, r0, z0 = collar(verts, polys)
    pts, hits, miss = [], [], 0
    for i, t in enumerate(T):
        a = abs(t)
        f = 1.0 - np.clip((a - (THETA - TAPER)) / TAPER, 0, 1)
        f = f * f * (3 - 2 * f)
        c2 = math.cos(math.radians(min(a, 90.0))) ** 2
        H = (H_SIDE + (H_BACK - H_SIDE) * c2) * (0.25 + 0.75 * f)
        roll = ROLL * (0.35 + 0.65 * f)
        wb = max(0.0, math.cos(math.radians(min(a, DRAPE_W) * 90.0 / DRAPE_W)))
        bul = max(BULGE_SIDE + (BULGE - BULGE_SIDE) * wb, IN1 + roll + 0.3) * (0.5 + 0.5 * f)
        n = (math.sin(math.radians(t)), math.cos(math.radians(t)))
        zc, rc = z0[i], r0[i]
        U = rc + 8.0 + max(0.0, bul)                    # probe start radius
        prof = []                                        # (du from the collar radius, z)
        for k in range(NI):
            s = k / (NI - 1)
            prof.append((IN0 + (IN1 - IN0) * s, zc + H * s))
        cx, cz, rad = IN1 + roll / 2, zc + H, roll / 2
        for k in range(NL):
            ang = math.pi * (1 - (k + 1) / (NL + 1))
            prof.append((cx + rad * math.cos(ang), cz + rad * math.sin(ang) * 1.15))      # inner -> over -> outer
        # the back carries the bulge and the drape; toward the front ends the hood is a narrow band up the neck side
        # (dropping far down the shoulder slope there made it stand out like wings)
        wd = max(0.0, math.cos(math.radians(min(a, DRAPE_W) * 90.0 / DRAPE_W)))
        drop = 0.3 + 1.2 * wd
        d0 = IN1 + roll
        for k in range(NO):
            s = (k + 1) / NO
            prof.append((d0 + (max(bul, d0 + 0.3) - d0) * math.sin(s * math.pi / 2), zc + H - (H + drop) * s))
        # rim rows (inner face, lip, outer face): (du, z) in the column's plane, kept outside the hoodie / avoid
        for j, (du, z) in enumerate(prof):
            u = rc + du
            if j >= NI:
                r = _outer([bvh], axis, n, z, U)
                if r is not None:
                    u = max(u, r + CLEAR)
            if avoid:
                r = _outer(avoid, axis, n, z, U)
                if r is not None:
                    u = max(u, r + (CLEAR if j >= NI else 0.5))
            pts.append((axis[0] + n[0] * u, axis[1] + n[1] * u, z))
            hz = min(z, zc)
            hr = _outer([bvh], axis, n, hz, U)
            hr = rc if hr is None else hr
            hits.append(np.array((axis[0] + n[0] * hr, axis[1] + n[1] * hr, hz)))
        # drape rows: rays from the neck centre (axis, zc - 1) outward and down at falling elevation, so the rows land
        # in order on the hoodie (back, or shoulder top at the sides: horizontal rays cannot follow that slope), lifted
        # off it along the ray; the drape eases from the bulge to HEM_OFF, then the hem tucks back to CLEAR
        C = Vector((axis[0], axis[1], zc - 1.0))
        Ps = Vector(pts[-1])
        hv_ = Ps - C
        e0 = math.atan2(hv_.z, math.hypot(hv_.x, hv_.y))
        zb = zc - drop - 1.2 - (zc - drop - 1.2 - DRAPE_BOT) * wd ** 0.6    # the U: the bottom edge's height

        def cast(e):
            d = Vector((n[0] * math.cos(e), n[1] * math.cos(e), math.sin(e)))
            loc, nrm, _, dist = bvh.ray_cast(C, d, 60.0)
            if loc is None:
                return None, None, d
            if nrm.dot(d) < 0:
                nrm = -nrm
            return loc, nrm, d

        loc0, nrm0, d0_ = cast(e0)
        # the end elevation: where the ray meets the hoodie at the U's height zb (bisection; hit height falls with e)
        lo_, hi_ = -math.radians(85.0), e0
        for _ in range(24):
            mid = 0.5 * (lo_ + hi_)
            lm, _, _ = cast(mid)
            if lm is not None and lm.z > zb:
                hi_ = mid
            else:
                lo_ = mid
        e1 = min(0.5 * (lo_ + hi_), e0 - math.radians(8.0))
        off0 = max(CLEAR + 0.3, (Ps - C).length - ((loc0 - C).length if loc0 is not None else (Ps - C).length - 1.0))
        prev = (loc0, nrm0) if loc0 is not None else (Ps, d0_)
        for k in range(ND):
            if k < ND - 1:
                sk = (k + 1) / (ND - 1)
                e = e0 + (e1 - e0) * sk
                off_end = HEM_OFF * (0.4 + 0.6 * wd)
                off = max(off_end, off0 * (1 - sk) ** 1.3 + off_end * sk)
            else:                                        # the hem: HEM further along the last drape segment
                a_, b_ = Vector(hits[-2]), Vector(hits[-1])
                t_ = (b_ - a_)
                t_ = t_.normalized() if t_.length > 1e-6 else Vector((0.0, 0.0, -1.0))
                loc, nrm, _, _ = bvh.find_nearest(b_ + t_ * HEM)
                if nrm.dot(loc - C) < 0:
                    nrm = -nrm
                pts.append(tuple(loc + nrm * CLEAR))
                hits.append(np.array(loc))
                continue
            loc, nrm, d = cast(e)
            if loc is None:
                miss += 1
                loc, nrm = prev
            prev = (loc, nrm)
            pts.append(tuple(loc + d * off))             # along the ray: the rays fan out, so the rows never cross
            hits.append(np.array(loc))
    # (column, row) order -> row-major grid (row j, column i)
    A = np.array(pts, float).reshape(NT, NS, 3).transpose(1, 0, 2)
    Hh = np.array(hits).reshape(NT, NS, 3).transpose(1, 0, 2)
    for _ in range(2):                                   # smooth along theta only (keeps the lip's profile)
        B = A.copy()
        B[:, 1:-1] = 0.25 * A[:, :-2] + 0.5 * A[:, 1:-1] + 0.25 * A[:, 2:]
        A = B
    P = A.reshape(-1, 3)
    rows = np.repeat(np.arange(NS), NT)
    for _ in range(2):                                   # out of the hoodie (and `push` surfaces) along their normals
        for b, cl in [(bvh, CLEAR)] + [(b_, CLEAR + 0.5) for b_ in push]:
            for k in np.flatnonzero(rows >= NI):
                loc, nrm, _, _ = b.find_nearest(Vector(P[k]))
                if loc is None:
                    continue
                v_ = Vector(P[k]) - loc
                if nrm.dot(v_) < 0 and v_.length > 1e-6 and nrm.dot(v_.normalized()) > -0.2:
                    nrm = -nrm                           # face wound inward
                d = v_.dot(nrm)
                if d < cl and v_.length < 2.5:
                    P[k] = P[k] + np.array(nrm) * (cl - d)
    return P, Hh.reshape(-1, 3), miss
