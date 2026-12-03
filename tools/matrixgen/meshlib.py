"""
Libreria minima de mallas para generar los modelos 3D "proxy" del Matrix.

Cada `Mesh` es un objeto con nombre (el nombre que usa la seccion `flexbodies`/`props`
de JBeam) y uno o varios materiales. Las primitivas generan normales y UV basicas.
"""
import math
import numpy as np


def v3(x, y, z):
    return np.array([x, y, z], dtype=float)


def normalize(v):
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def frame_from_axis(axis):
    """Base ortonormal (u, v, w) con w = eje."""
    w = normalize(np.asarray(axis, float))
    a = np.array([0.0, 0.0, 1.0]) if abs(w[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = normalize(np.cross(a, w))
    v = np.cross(w, u)
    return u, v, w


class SubMesh:
    def __init__(self):
        self.pos = []
        self.uv = []
        self.tris = []
        self.nrm = None

    def add_vertex(self, p, uv=(0.0, 0.0)):
        self.pos.append(np.asarray(p, float))
        self.uv.append((float(uv[0]), float(uv[1])))
        return len(self.pos) - 1


class Mesh:
    def __init__(self, name):
        self.name = name
        self.subs = {}          # material -> SubMesh
        self.smooth = True

    # -- construccion ----------------------------------------------------------
    def sub(self, mat):
        if mat not in self.subs:
            self.subs[mat] = SubMesh()
        return self.subs[mat]

    def add_tri(self, mat, a, b, c, uva=(0, 0), uvb=(1, 0), uvc=(0, 1)):
        s = self.sub(mat)
        i = s.add_vertex(a, uva)
        j = s.add_vertex(b, uvb)
        k = s.add_vertex(c, uvc)
        s.tris.append((i, j, k))

    def add_quad(self, mat, a, b, c, d, uvs=None):
        """Cuadrilatero a-b-c-d en sentido antihorario visto desde fuera."""
        uvs = uvs or ((0, 0), (1, 0), (1, 1), (0, 1))
        s = self.sub(mat)
        i = [s.add_vertex(p, uv) for p, uv in zip((a, b, c, d), uvs)]
        s.tris.append((i[0], i[1], i[2]))
        s.tris.append((i[0], i[2], i[3]))

    def add_grid(self, mat, grid, uv=None, closed_u=False, closed_v=False, flip=False, mask=None):
        """Rejilla de puntos grid[i][j] (i a lo largo de u, j a lo largo de v).

        Genera quads (i,j)-(i+1,j)-(i+1,j+1)-(i,j+1). `flip` invierte la cara.
        `mask(i, j)` -> False para omitir el quad (huecos).
        """
        g = np.asarray(grid, float)
        nu, nv = g.shape[0], g.shape[1]
        s = self.sub(mat)
        idx = np.zeros((nu, nv), dtype=int)
        for i in range(nu):
            for j in range(nv):
                if uv is not None:
                    tc = uv[i][j]
                else:
                    tc = (i / max(1, nu - 1), j / max(1, nv - 1))
                idx[i, j] = s.add_vertex(g[i, j], tc)
        iu = nu if closed_u else nu - 1
        jv = nv if closed_v else nv - 1
        for i in range(iu):
            for j in range(jv):
                if mask is not None and not mask(i, j):
                    continue
                a = idx[i, j]
                b = idx[(i + 1) % nu, j]
                c = idx[(i + 1) % nu, (j + 1) % nv]
                d = idx[i, (j + 1) % nv]
                if flip:
                    s.tris.append((a, c, b))
                    s.tris.append((a, d, c))
                else:
                    s.tris.append((a, b, c))
                    s.tris.append((a, c, d))
        return idx

    def merge(self, other, mat_map=None):
        for mat, s in other.subs.items():
            m = (mat_map or {}).get(mat, mat)
            d = self.sub(m)
            off = len(d.pos)
            d.pos.extend(s.pos)
            d.uv.extend(s.uv)
            d.tris.extend([(a + off, b + off, c + off) for a, b, c in s.tris])
        return self

    # -- transformaciones ------------------------------------------------------
    def transform(self, fn):
        for s in self.subs.values():
            s.pos = [np.asarray(fn(p), float) for p in s.pos]
            s.nrm = None
        return self

    def translate(self, t):
        t = np.asarray(t, float)
        return self.transform(lambda p: p + t)

    def rotate(self, axis, deg, origin=(0, 0, 0)):
        o = np.asarray(origin, float)
        k = normalize(np.asarray(axis, float))
        th = math.radians(deg)
        c, s_ = math.cos(th), math.sin(th)

        def rot(p):
            v = p - o
            return o + v * c + np.cross(k, v) * s_ + k * np.dot(k, v) * (1 - c)
        return self.transform(rot)

    def scale(self, sx, sy, sz, origin=(0, 0, 0)):
        o = np.asarray(origin, float)
        sc = np.array([sx, sy, sz])
        self.transform(lambda p: o + (p - o) * sc)
        if sx * sy * sz < 0:
            self.flip_faces()
        return self

    def mirror_x(self):
        """Simetria respecto al plano X=0 (lado izquierdo -> derecho)."""
        self.transform(lambda p: np.array([-p[0], p[1], p[2]]))
        self.flip_faces()
        return self

    def flip_faces(self):
        for s in self.subs.values():
            s.tris = [(a, c, b) for a, b, c in s.tris]
        return self

    def copy(self, name=None):
        m = Mesh(name or self.name)
        m.smooth = self.smooth
        for mat, s in self.subs.items():
            d = m.sub(mat)
            d.pos = [p.copy() for p in s.pos]
            d.uv = list(s.uv)
            d.tris = list(s.tris)
        return m

    # -- utilidades ------------------------------------------------------------
    def compute_normals(self):
        for s in self.subs.values():
            P = np.array(s.pos) if s.pos else np.zeros((0, 3))
            N = np.zeros_like(P)
            for a, b, c in s.tris:
                n = np.cross(P[b] - P[a], P[c] - P[a])
                N[a] += n
                N[b] += n
                N[c] += n
            ln = np.linalg.norm(N, axis=1)
            ln[ln < 1e-12] = 1.0
            s.nrm = N / ln[:, None]

    def vertex_count(self):
        return sum(len(s.pos) for s in self.subs.values())

    def tri_count(self):
        return sum(len(s.tris) for s in self.subs.values())

    def bounds(self):
        allp = [p for s in self.subs.values() for p in s.pos]
        if not allp:
            return None
        A = np.array(allp)
        return A.min(axis=0), A.max(axis=0)

    def weld(self, tol=1e-6):
        """Fusiona vertices coincidentes (normales suaves en superficies cosidas)."""
        for s in self.subs.values():
            if not s.pos:
                continue
            P = np.array(s.pos)
            key = np.round(P / tol).astype(np.int64)
            uniq = {}
            remap = np.zeros(len(P), dtype=int)
            newpos, newuv = [], []
            for i, k in enumerate(map(tuple, key)):
                if k not in uniq:
                    uniq[k] = len(newpos)
                    newpos.append(P[i])
                    newuv.append(s.uv[i])
                remap[i] = uniq[k]
            s.pos = newpos
            s.uv = newuv
            s.tris = [(remap[a], remap[b], remap[c]) for a, b, c in s.tris
                      if len({remap[a], remap[b], remap[c]}) == 3]
        return self


# ---------------------------------------------------------------------------
# Primitivas
# ---------------------------------------------------------------------------
def box(name, mat, center, size, mesh=None, uv_scale=1.0):
    """Caja alineada con los ejes. size = (sx, sy, sz)."""
    m = mesh or Mesh(name)
    m.smooth = False
    c = np.asarray(center, float)
    hx, hy, hz = [s / 2 for s in size]
    P = [c + np.array(v) for v in [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                                     (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    for f in faces:
        m.add_quad(mat, *[P[i] for i in f])
    return m


def oriented_box(name, mat, origin, ax_u, ax_v, ax_w, size, mesh=None):
    """Caja con ejes arbitrarios (u, v, w unitarios); origin = centro."""
    m = mesh or Mesh(name)
    m.smooth = False
    o = np.asarray(origin, float)
    u, v, w = [normalize(np.asarray(a, float)) for a in (ax_u, ax_v, ax_w)]
    hu, hv, hw = [s / 2 for s in size]
    pts = []
    for sw in (-1, 1):
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append(o + u * su * hu + v * sv * hv + w * sw * hw)
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    # orientar segun quiralidad de la base
    if np.dot(np.cross(u, v), w) < 0:
        faces = [tuple(reversed(f)) for f in faces]
    for f in faces:
        m.add_quad(mat, *[pts[i] for i in f])
    return m


def cylinder(name, mat, p0, p1, r0, r1=None, seg=16, caps=True, mesh=None, cap_mat=None):
    m = mesh or Mesh(name)
    r1 = r0 if r1 is None else r1
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    u, v, w = frame_from_axis(p1 - p0)
    rings = []
    for (p, r) in ((p0, r0), (p1, r1)):
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            ring.append(p + (u * math.cos(a) + v * math.sin(a)) * r)
        rings.append(ring)
    uv = [[(k / seg, t) for k in range(seg)] for t in (0, 1)]
    m.add_grid(mat, rings, uv=uv, closed_v=True)
    if caps:
        cm = cap_mat or mat
        for p, ring, outward in ((p0, rings[0], -w), (p1, rings[1], w)):
            s = m.sub(cm)
            ci = s.add_vertex(p, (0.5, 0.5))
            ids = [s.add_vertex(q, (0.5 + 0.5 * math.cos(2 * math.pi * k / seg), 0.5 + 0.5 * math.sin(2 * math.pi * k / seg)))
                   for k, q in enumerate(ring)]
            for k in range(seg):
                a, b = ids[k], ids[(k + 1) % seg]
                n = np.cross(s.pos[a] - p, s.pos[b] - p)
                if np.dot(n, outward) >= 0:
                    s.tris.append((ci, a, b))
                else:
                    s.tris.append((ci, b, a))
    return m


def tube(name, mat, path, r, seg=10, closed=False, caps=True, mesh=None):
    """Barrido de una seccion circular a lo largo de una polilinea."""
    m = mesh or Mesh(name)
    P = [np.asarray(p, float) for p in path]
    n = len(P)
    rings = []
    prev_u = None
    for i in range(n):
        if closed:
            t = P[(i + 1) % n] - P[i - 1]
        else:
            t = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]
        t = normalize(t)
        if prev_u is None:
            u, v, _ = frame_from_axis(t)
        else:
            u = normalize(prev_u - t * np.dot(prev_u, t))
            v = np.cross(t, u)
        prev_u = u
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rings.append([P[i] + (u * math.cos(2 * math.pi * k / seg) + v * math.sin(2 * math.pi * k / seg)) * rr
                      for k in range(seg)])
    L = [0.0]
    for i in range(1, n):
        L.append(L[-1] + float(np.linalg.norm(P[i] - P[i - 1])))
    uv = [[(k / seg, L[i]) for k in range(seg)] for i in range(n)]
    m.add_grid(mat, rings, uv=uv, closed_u=closed, closed_v=True)
    if caps and not closed:
        for idx, sign in ((0, -1), (n - 1, 1)):
            s = m.sub(mat)
            ci = s.add_vertex(P[idx], (0.5, 0.5))
            ids = [s.add_vertex(q) for q in rings[idx]]
            t = normalize(P[min(idx + 1, n - 1)] - P[max(idx - 1, 0)]) * sign
            for k in range(seg):
                a, b = ids[k], ids[(k + 1) % seg]
                nn = np.cross(s.pos[a] - P[idx], s.pos[b] - P[idx])
                s.tris.append((ci, a, b) if np.dot(nn, t) >= 0 else (ci, b, a))
    return m


def revolve(name, mat, profile, center, axis, seg=24, mesh=None, start_deg=0.0, sweep_deg=360.0, mats=None):
    """Superficie de revolucion. profile = [(radio, distancia_axial), ...].

    El perfil se recorre en orden; las normales salen hacia la izquierda del
    recorrido visto con el eje apuntando hacia arriba.
    `mats` opcional: lista de material por tramo del perfil.
    """
    m = mesh or Mesh(name)
    c = np.asarray(center, float)
    u, v, w = frame_from_axis(axis)
    full = abs(sweep_deg - 360.0) < 1e-6
    nseg = seg if full else seg + 1
    ang = [math.radians(start_deg + sweep_deg * k / seg) for k in range(nseg)]
    for j in range(len(profile) - 1):
        (r0, z0), (r1, z1) = profile[j], profile[j + 1]
        mt = mats[j] if mats else mat
        grid = []
        uv = []
        for k, a in enumerate(ang):
            d = u * math.cos(a) + v * math.sin(a)
            grid.append([c + d * r0 + w * z0, c + d * r1 + w * z1])
            uv.append([(k / seg, j / max(1, len(profile) - 1)), (k / seg, (j + 1) / max(1, len(profile) - 1))])
        m.add_grid(mt, grid, uv=uv, closed_u=full, flip=True)
    return m


def torus(name, mat, center, axis, R, r, seg_u=32, seg_v=12, mesh=None):
    prof = []
    for k in range(seg_v + 1):
        a = 2 * math.pi * k / seg_v
        prof.append((R + r * math.cos(a), r * math.sin(a)))
    return revolve(name, mat, prof, center, axis, seg=seg_u, mesh=mesh)


def extrude(name, mat, poly, origin, ax_u, ax_v, depth, mesh=None, side_mat=None, cap_back=True):
    """Extruye un poligono plano (lista (u,v) antihorario) a lo largo de la normal u x v."""
    m = mesh or Mesh(name)
    o = np.asarray(origin, float)
    U = normalize(np.asarray(ax_u, float))
    V = normalize(np.asarray(ax_v, float))
    W = np.cross(U, V)
    front = [o + U * a + V * b for a, b in poly]
    back = [p - W * depth for p in front]
    n = len(poly)
    s = m.sub(mat)
    # tapa frontal (abanico desde el centroide; valido para poligonos estrellados)
    cen = sum(front) / n
    ci = s.add_vertex(cen, (0.5, 0.5))
    ids = [s.add_vertex(p, poly[i]) for i, p in enumerate(front)]
    for i in range(n):
        s.tris.append((ci, ids[i], ids[(i + 1) % n]))
    if cap_back:
        cb = sum(back) / n
        ci2 = s.add_vertex(cb, (0.5, 0.5))
        idb = [s.add_vertex(p, poly[i]) for i, p in enumerate(back)]
        for i in range(n):
            s.tris.append((ci2, idb[(i + 1) % n], idb[i]))
    sm = side_mat or mat
    for i in range(n):
        a, b = front[i], front[(i + 1) % n]
        m.add_quad(sm, a, back[i], back[(i + 1) % n], b)
    return m


def disc(name, mat, center, axis, r_out, r_in=0.0, seg=24, mesh=None, both_sides=False):
    m = mesh or Mesh(name)
    c = np.asarray(center, float)
    u, v, w = frame_from_axis(axis)
    s = m.sub(mat)
    ring_o = [c + (u * math.cos(2 * math.pi * k / seg) + v * math.sin(2 * math.pi * k / seg)) * r_out for k in range(seg)]
    if r_in <= 0:
        ci = s.add_vertex(c, (0.5, 0.5))
        ids = [s.add_vertex(p, (0.5 + 0.5 * math.cos(2 * math.pi * k / seg), 0.5 + 0.5 * math.sin(2 * math.pi * k / seg)))
               for k, p in enumerate(ring_o)]
        for k in range(seg):
            s.tris.append((ci, ids[k], ids[(k + 1) % seg]))
            if both_sides:
                s.tris.append((ci, ids[(k + 1) % seg], ids[k]))
    else:
        ring_i = [c + (u * math.cos(2 * math.pi * k / seg) + v * math.sin(2 * math.pi * k / seg)) * r_in for k in range(seg)]
        grid = [[ring_i[k], ring_o[k]] for k in range(seg)]
        m.add_grid(mat, grid, closed_u=True, flip=True)
        if both_sides:
            m.add_grid(mat, grid, closed_u=True, flip=False)
    return m


def helix(name, mat, p0, p1, r_coil, r_wire, turns, seg_per_turn=12, seg=6, mesh=None):
    """Muelle helicoidal entre p0 y p1 (para muelles de suspension)."""
    p0 = np.asarray(p0, float)
    p1 = np.asarray(p1, float)
    u, v, w = frame_from_axis(p1 - p0)
    L = float(np.linalg.norm(p1 - p0))
    n = max(4, int(turns * seg_per_turn))
    path = []
    for i in range(n + 1):
        t = i / n
        a = 2 * math.pi * turns * t
        path.append(p0 + w * L * t + (u * math.cos(a) + v * math.sin(a)) * r_coil)
    return tube(name, mat, path, r_wire, seg=seg, mesh=mesh)


def catmull_rom(points, n_sub, closed=False):
    """Interpola una polilinea con Catmull-Rom centripeta (n_sub tramos por segmento)."""
    P = [np.asarray(p, float) for p in points]
    if len(P) < 3:
        out = []
        for i in range(len(P) - 1):
            for k in range(n_sub):
                t = k / n_sub
                out.append(P[i] * (1 - t) + P[i + 1] * t)
        out.append(P[-1])
        return out
    out = []
    N = len(P)
    rng = range(N) if closed else range(N - 1)
    for i in rng:
        p0 = P[i - 1] if (i > 0 or closed) else P[i] * 2 - P[i + 1]
        p1 = P[i]
        p2 = P[(i + 1) % N]
        if closed or i + 2 < N:
            p3 = P[(i + 2) % N]
        else:
            p3 = P[i + 1] * 2 - P[i]
        for k in range(n_sub):
            t = k / n_sub
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    if not closed:
        out.append(P[-1])
    return out
