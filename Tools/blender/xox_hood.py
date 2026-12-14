"""The C001 street hoodie's hood (hanging down the back), shared by build_street_outfit.py (T pose: reserves the
hood's UV space) and outfit_to_bind.py (bind pose: the real shape, built on the bind-pose hoodie).

A grid in (theta around the neck axis, height): theta = 0 straight back, +-THETA at the sides of the neck. Top rim
at TOP (a little lower at the sides), bottom edge rising from the tip (TIP, centre back) to 2.5 cm under the rim at
the sides. Each grid point is ray-cast from the neck axis onto the hoodie and lifted off it along the hoodie normal:
the rim stands RIM cm off (the opening; its inside shows the lining), easing to 0.6 cm at the sides and the tip.
Same grid (NT x NS, vertex order row by row) in both poses, so the bind-pose positions replace the T ones 1:1.
"""
import math

import numpy as np
from mathutils import Vector

THETA, TOP, TIP, RIM = 60.0, 140.0, 117.0, 4.0
NT, NS = 37, 17


def faces():
    return [[j * NT + i, j * NT + i + 1, (j + 1) * NT + i + 1, (j + 1) * NT + i]
            for j in range(NS - 1) for i in range(NT - 1)]


def grid(bvh, axis=(0.0, 0.0)):
    """Hood vertex positions (NT*NS, 3) on the hoodie in `bvh`, the hit points under them, and the miss count."""
    pts, hits, miss = [], [], 0
    for j in range(NS):
        sv = j / (NS - 1)
        for i in range(NT):
            tv = (i / (NT - 1)) * 2 - 1
            th = math.radians(tv * THETA)
            a = abs(tv)
            ztop = TOP - 3.0 * a ** 2
            zbot = TIP + (ztop - 2.5 - TIP) * a ** 1.3
            zz = ztop + (zbot - ztop) * sv
            o = Vector((axis[0], axis[1], zz))
            d = Vector((math.sin(th), math.cos(th), 0.0))
            loc, n, fi, dd = bvh.ray_cast(o, d, 40.0)
            if loc is None:
                miss += 1
                loc, n = o + d * 12.0, d
            if n.dot(d) < 0:
                n = -n
            h = 0.6 + (RIM - 0.6) * (1 - sv) ** 0.7 * (1 - a ** 2) ** 0.5
            pts.append(np.array(loc + n * h))
            hits.append(np.array(loc))
    P = np.array(pts)
    for _ in range(3):                                   # calm the hoodie's fold noise under the hood
        A = P.reshape(NS, NT, 3)
        G = A.copy()
        G[1:-1, 1:-1] = 0.5 * A[1:-1, 1:-1] + 0.125 * (A[:-2, 1:-1] + A[2:, 1:-1] + A[1:-1, :-2] + A[1:-1, 2:])
        P = G.reshape(-1, 3)
    return P, np.array(hits), miss
