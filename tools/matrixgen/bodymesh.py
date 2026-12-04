"""
Mallas de carroceria ("proxy") generadas a partir de la misma superficie parametrica
que los nodos JBeam (geometry.py). Cada panel es un objeto independiente con el
nombre que usa su flexbody, de forma que un artista puede sustituirlos uno a uno por
modelos detallados sin tocar el JBeam (ver docs/MODELADO_3D.md).
"""
import math
import numpy as np
from . import geometry as G
from .meshlib import Mesh, tube, cylinder, box, oriented_box, disc, revolve, catmull_rom, normalize

PAINT = "matrix_paint"
BLACK = "matrix_trim_black"
GREY = "matrix_trim_grey"
CHROME = "matrix_chrome"
GLASS = "matrix_glass"
UNDER = "matrix_underbody"

Y_BREAKS = [-0.778, -0.745, -0.71, -0.66, -0.43, -0.40, -0.36, 0.0, 0.12, 0.13, 0.17, 0.36, 0.40, 0.42, 0.445,
            0.99, 1.0, 1.445, 1.465, 1.49, 1.515, 1.535, 2.26, 2.385, 2.405, 2.47, 2.835, 2.86, 2.94, 2.98, 3.0,
            3.04, 3.15, 3.21, 3.247]
V_BREAKS = [0.0, 1.0, 1.6, 2.3, 3.9, 4.1, 4.6, 4.75, 4.9, 5.0, 5.15, 5.55, 5.85, 5.95, 6.15, 6.4, 8.0]


def _samples(breaks, step):
    out = []
    for a, b in zip(breaks[:-1], breaks[1:]):
        n = max(1, int(math.ceil((b - a) / step)))
        for k in range(n):
            out.append(a + (b - a) * k / n)
    out.append(breaks[-1])
    return np.array(out)


class Shell:
    """Rejilla fina de la superficie (lado izquierdo)."""

    def __init__(self, ystep=0.03, vstep=0.12):
        self.Y = _samples(Y_BREAKS, ystep)
        self.V = _samples(V_BREAKS, vstep)
        ny, nv = len(self.Y), len(self.V)
        self.P = np.zeros((ny, nv, 3))
        for i, y in enumerate(self.Y):
            pts, vs = G.section(y, sub=12)
            xs = np.interp(self.V, vs, pts[:, 0])
            zs = np.interp(self.V, vs, pts[:, 1])
            self.P[i, :, 0] = xs
            self.P[i, :, 1] = y
            self.P[i, :, 2] = zs
        self._snap_arches()
        self.N = self._normals()

    def _snap_arches(self):
        for (ay, az, r) in (G.ARCH_F, G.ARCH_R):
            for i in range(len(self.Y)):
                for j, v in enumerate(self.V):
                    if not (1.0 <= v <= 4.9):
                        continue
                    p = self.P[i, j]
                    d = math.hypot(p[1] - ay, p[2] - az)
                    if d < r:
                        ang = math.atan2(p[2] - az, p[1] - ay)
                        if p[2] < az - 0.02:
                            continue
                        ny = ay + r * math.cos(ang)
                        nz = az + r * math.sin(ang)
                        vv = G.v_at_z(ny, nz, 1.0, 5.0)
                        q = G.point(ny, vv, 1)
                        self.P[i, j] = q

    def _normals(self):
        P = self.P
        du = np.gradient(P, axis=0)
        dv = np.gradient(P, axis=1)
        n = np.cross(du, dv)
        ln = np.linalg.norm(n, axis=2)
        ln[ln < 1e-9] = 1
        return n / ln[..., None]

    def point(self, i, j, side=1):
        p = self.P[i, j].copy()
        p[0] *= side
        return p


def classify(y, v, x, z):
    """Panel al que pertenece una cara de la piel (lado izquierdo)."""
    in_arch = (1.0 <= v <= 4.9) and G.in_arch(y, z, margin=-0.005)
    # --- frontal: cotas segun la foto frontal (capo hasta z~0.76, faros/calandra 0.64-0.76)
    if y < -0.43:
        if v >= 5.95 or z >= 0.765:
            return "hood"
        return "bumper_F"
    if y < 0.42:
        if v >= 5.95:
            if y < 0.12:
                return "hood"
            if y < 0.17:
                return "cowl"
            return "windshield" if v >= 6.15 else "body"
        if in_arch:
            return None
        if v < 1.0:
            return "bumper_F" if y < -0.30 else "underbody"
        if v < 1.6:
            return "bumper_F" if y < -0.33 else "body"
        return "fender"
    # --- trasera
    if y >= 2.98:
        if v >= 6.0 or z >= 0.66:
            if v >= 6.45 and y < 3.045:
                return "tailgateglass"
            return "tailgate" if x <= 0.60 or v >= 6.0 else "body"
        return "bumper_R"
    if v < 1.0:
        return "underbody"
    if y < 0.99:
        if v >= 6.15:
            return "windshield"
        if v >= 5.85:
            return "body"
        if v >= 5.0:
            return "doorglass_F" if y >= 0.445 else "body"
        if v >= 2.3:
            return "door_F" if y >= 0.42 else "body"
        return "body"
    if y < 1.465:
        if v >= 5.85:
            return "body"
        if v >= 5.0:
            return "doorglass_F"
        if v >= 2.3:
            return "door_F"
        return "body"
    if y < 1.515:
        if 5.0 <= v < 5.85:
            return "trim"
        return "body"
    if y < 2.405:
        if v >= 5.85:
            return "body"
        if v >= 5.0:
            return "doorglass_R"
        if in_arch:
            return None
        if v >= 2.3:
            return "door_R"
        return "body"
    if y < 2.47:
        if 5.0 <= v < 5.85:
            return "trim"
        if in_arch:
            return None
        return "body"
    if y < 2.86:
        if v >= 6.15:
            return "body" if y < 2.835 else "tailgate"
        if 5.15 <= v < 5.85:
            return "quarterglass"
        if in_arch:
            return None
        return "body"
    if v >= 6.15:
        return "tailgateglass" if v >= 6.45 else "tailgate"
    if in_arch:
        return None
    return "body"


PANEL_MAT = {"bumper_F": PAINT, "bumper_R": PAINT, "grille": "matrix_grille", "headlight": "matrix_headlight_lens",
             "hood": PAINT, "cowl": BLACK, "windshield": GLASS, "body": PAINT, "underbody": UNDER, "fender": PAINT,
             "doorglass_F": GLASS, "doorglass_R": GLASS, "door_F": PAINT, "door_R": PAINT, "trim": BLACK,
             "quarterglass": GLASS, "tailgate": PAINT, "tailgateglass": GLASS, "taillight": "matrix_taillight"}

# panel -> (malla izquierda, malla derecha) o malla unica (simetrica)
PANEL_MESH = {"bumper_F": "matrix_bumper_F", "bumper_R": "matrix_bumper_R", "grille": "matrix_grille",
              "headlight": ("matrix_headlightlens_L", "matrix_headlightlens_R"), "hood": "matrix_hood", "cowl": "matrix_body_trim",
              "windshield": "matrix_windshield", "body": "matrix_body", "underbody": "matrix_underbody",
              "fender": ("matrix_fender_L", "matrix_fender_R"), "doorglass_F": ("matrix_doorglass_FL", "matrix_doorglass_FR"),
              "doorglass_R": ("matrix_doorglass_RL", "matrix_doorglass_RR"), "door_F": ("matrix_door_FL", "matrix_door_FR"),
              "door_R": ("matrix_door_RL", "matrix_door_RR"), "trim": "matrix_body_trim",
              "quarterglass": ("matrix_quarterglass_L", "matrix_quarterglass_R"), "tailgate": "matrix_tailgate",
              "tailgateglass": "matrix_tailgateglass", "taillight": ("matrix_taillight_L", "matrix_taillight_R")}

GLASS_PANELS = {"windshield", "doorglass_F", "doorglass_R", "quarterglass", "tailgateglass"}
THICK_PANELS = {"hood": 0.018, "door_F": 0.02, "door_R": 0.02, "tailgate": 0.02, "fender": 0.012,
                "bumper_F": 0.02, "bumper_R": 0.02}


def _material_override(panel, y, v, x, z):
    """Tonos dentro de un panel (zona baja de los paragolpes en plastico gris)."""
    if panel in ("bumper_F", "bumper_R") and z < 0.255:
        return GREY
    return None


def build_shell_meshes(shell=None):
    S = shell or Shell()
    ny, nv = len(S.Y), len(S.V)
    meshes = {}

    def get(name):
        if name not in meshes:
            meshes[name] = Mesh(name)
        return meshes[name]

    # indices de vertices compartidos por malla y lado
    cache = {}
    for side in (1, -1):
        for i in range(ny - 1):
            for j in range(nv - 1):
                c = (S.P[i, j] + S.P[i + 1, j + 1]) / 2
                yc, zc, xc = c[1], c[2], abs(c[0])
                vc = (S.V[j] + S.V[j + 1]) / 2
                panel = classify(yc, vc, xc, zc)
                if panel is None:
                    continue
                mname = PANEL_MESH[panel]
                if isinstance(mname, tuple):
                    mname = mname[0] if side == 1 else mname[1]
                mat = _material_override(panel, yc, vc, xc * side, zc) or PANEL_MAT[panel]
                if panel == "taillight" and side == -1 and mat == "matrix_signal_R_L":
                    mat = "matrix_signal_R_R"
                m = get(mname)
                sub = m.sub(mat)
                key_base = (mname, mat, side)
                quad = []
                for (a, b) in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    k = key_base + (a, b)
                    if k not in cache:
                        p = S.point(a, b, side)
                        if panel in GLASS_PANELS:
                            n = S.N[a, b].copy()
                            n[0] *= side
                            p = p - n * 0.008
                        cache[k] = sub.add_vertex(p, (S.Y[a], S.V[b] * 0.2))
                    quad.append(cache[k])
                if side == 1:
                    sub.tris.append((quad[0], quad[1], quad[2]))
                    sub.tris.append((quad[0], quad[2], quad[3]))
                else:
                    sub.tris.append((quad[0], quad[2], quad[1]))
                    sub.tris.append((quad[0], quad[3], quad[2]))
    # espesor de piezas moviles: copia interior desplazada con las caras invertidas
    for panel, t in THICK_PANELS.items():
        names = PANEL_MESH[panel] if isinstance(PANEL_MESH[panel], tuple) else (PANEL_MESH[panel],)
        for name in names:
            if name not in meshes:
                continue
            m = meshes[name]
            inner = Mesh("tmp")
            for mat, s in m.subs.items():
                d = inner.sub(BLACK if mat == PAINT and panel.startswith("bumper") else (mat if mat != GLASS else GLASS))
                P = np.array(s.pos)
                if len(P) == 0:
                    continue
                # normal aproximada por vertice desde las caras
                N = np.zeros_like(P)
                for a, b, c in s.tris:
                    nn = np.cross(P[b] - P[a], P[c] - P[a])
                    N[a] += nn
                    N[b] += nn
                    N[c] += nn
                ln = np.linalg.norm(N, axis=1)
                ln[ln < 1e-12] = 1
                N /= ln[:, None]
                off = len(d.pos)
                d.pos.extend(list(P - N * t))
                d.uv.extend(s.uv)
                d.tris.extend([(a + off, c + off, b + off) for a, b, c in s.tris])
            m.merge(inner)
    return meshes, S


# --------------------------------------------------------------------------- detalles
def wheelhouse_liners():
    m = Mesh("matrix_wheelhouses")
    for (ay, az, r), xin, xout in ((G.ARCH_F, 0.56, 0.86), (G.ARCH_R, 0.58, 0.86)):
        for side in (1, -1):
            prof = []
            grid = []
            for k in range(13):
                a = math.radians(-12 + 204 * k / 12)
                y = ay - (r + 0.015) * math.cos(a)
                z = az + (r + 0.015) * math.sin(a)
                grid.append([np.array([side * xin, y, z]), np.array([side * xout, y, z])])
            m.add_grid(BLACK, grid, flip=(side == 1))
    return m


def enginebay():
    m = Mesh("matrix_enginebay")
    # faldones interiores, torpedo y bandeja del radiador (superficies simples)
    for side in (1, -1):
        s = side
        pts = [[np.array([s * 0.47, y, 0.40]), np.array([s * 0.72, y, 0.80])] for y in np.linspace(-0.62, 0.32, 8)]
        m.add_grid(GREY, pts, flip=(side == -1))
    fw = [[np.array([x, 0.30, 0.30]), np.array([x, 0.25, 1.0])] for x in np.linspace(-0.72, 0.72, 9)]
    m.add_grid(UNDER, fw, flip=True)
    rs = [[np.array([x, -0.62, 0.30]), np.array([x, -0.60, 0.80])] for x in np.linspace(-0.55, 0.55, 5)]
    m.add_grid(GREY, rs)
    return m


def mirror_meshes():
    out = []
    for side, code in ((1, "L"), (-1, "R")):
        base = G.side_point_z(0.62, 1.03, side)
        m = Mesh("matrix_mirror_%s" % code)
        g = Mesh("matrix_mirrorglass_%s" % code)
        c = base + np.array([side * 0.115, 0.03, 0.045])
        # carcasa: caja redondeada aproximada con una revolucion achatada
        prof = [(0.0, -0.05), (0.06, -0.045), (0.085, -0.02), (0.09, 0.02), (0.07, 0.045), (0.0, 0.05)]
        mm = revolve("tmp", PAINT, prof, (0, 0, 0), (0, 1, 0), seg=16)
        mm.scale(1.25, 1.0, 0.75)
        mm.translate(c)
        m.merge(mm)
        # brazo
        m.merge(oriented_box("tmp", BLACK, base + np.array([side * 0.035, 0.01, 0.0]), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                             (0.07, 0.05, 0.05)))
        # espejo (cara trasera)
        disc("tmp", "matrix_mirrorglass", c + np.array([0, 0.052, 0]), (0, 1, 0), 0.07, seg=14, mesh=g)
        g.scale(1.25, 1.0, 0.72, origin=c + np.array([0, 0.052, 0]))
        out += [m, g]
    return out


def door_handles(meshes):
    for code, y, z in (("FL", 1.29, 0.835), ("RL", 2.26, 0.865)):
        for side, sc in ((1, code), (-1, code[0] + "R")):
            p = G.side_point_z(y, z, side)
            hmesh = oriented_box("tmp", CHROME, p + np.array([side * 0.008, 0, 0]), (0, 1, 0), (0, 0, 1), (side, 0, 0),
                                 (0.15, 0.03, 0.02))
            meshes["matrix_door_%s" % sc].merge(hmesh)


def moldings():
    out = []
    for code, y0, y1 in (("FL", 0.46, 1.44), ("RL", 1.55, 2.37)):
        for side, sc in ((1, code), (-1, code[0] + "R")):
            m = Mesh("matrix_molding_%s" % sc)
            ys = np.linspace(y0, y1, 12)
            top = [G.side_point_z(y, 0.605, side) + np.array([side * 0.008, 0, 0]) for y in ys]
            bot = [G.side_point_z(y, 0.565, side) + np.array([side * 0.008, 0, 0]) for y in ys]
            grid = [[t, b] for t, b in zip(top, bot)]
            m.add_grid(BLACK, grid, flip=(side == 1))
            out.append(m)
    return out


def doorpanels():
    out = []
    for code, y0, y1 in (("FL", 0.48, 1.42), ("RL", 1.56, 2.36)):
        for side, sc in ((1, code), (-1, code[0] + "R")):
            m = Mesh("matrix_doorpanel_%s" % sc)
            grid = []
            for y in np.linspace(y0, y1, 8):
                col = []
                for z in np.linspace(0.36, 0.99, 8):
                    p = G.side_point_z(y, z, side)
                    p[0] -= side * 0.11
                    col.append(p)
                grid.append(col)
            m.add_grid("matrix_interior_grey", grid, flip=(side == -1))
            # reposabrazos
            arm = G.side_point_z((y0 + y1) / 2, 0.70, side)
            arm[0] -= side * 0.15
            m.merge(oriented_box("tmp", "matrix_interior_dark", arm, (0, 1, 0), (0, 0, 1), (1, 0, 0), ((y1 - y0) * 0.6, 0.05, 0.08)))
            out.append(m)
    return out


def roofrails():
    m = Mesh("matrix_roofrails")
    for side in (1, -1):
        path = []
        for y in np.linspace(1.12, 2.78, 24):
            cp = G.control_points(y)
            x6, z6 = cp[6]
            x7, z7 = cp[7]
            x = 0.60
            z = z7 + (z6 - z7) * (x - x7) / (x6 - x7)
            path.append(np.array([side * x, y, z + 0.055]))
        tube("tmp", "matrix_roofrail", path, 0.012, seg=8, mesh=m)
        for k in (0, 11, 23):
            p = path[k]
            m.merge(box("tmp", BLACK, p - np.array([0, 0, 0.03]), (0.03, 0.08, 0.06)))
    return m


def spoiler():
    m = Mesh("matrix_spoiler")
    grid = []
    for x in np.linspace(-0.55, 0.55, 9):
        grid.append([np.array([x, 2.80, 1.575]), np.array([x, 2.93, 1.545])])
    m.add_grid(PAINT, grid, flip=False)
    grid2 = [[np.array([x, 2.93, 1.545]), np.array([x, 2.88, 1.515])] for x in np.linspace(-0.55, 0.55, 9)]
    m.add_grid(BLACK, grid2, flip=False)
    m.add_quad("matrix_chmsl", np.array([0.12, 2.925, 1.528]), np.array([-0.12, 2.925, 1.528]),
               np.array([-0.12, 2.932, 1.540]), np.array([0.12, 2.932, 1.540]))
    return m


def wipers():
    f = Mesh("matrix_wipers_F")
    for x0, x1 in ((0.40, -0.18), (-0.25, -0.70)):
        a = np.array([x0, 0.20, 1.10])
        b = np.array([x1, 0.34, 1.17])
        tube("tmp", BLACK, [a, b], 0.008, seg=6, mesh=f)
    r = Mesh("matrix_wiper_R")
    tube("tmp", BLACK, [np.array([0.0, 3.06, 1.20]), np.array([-0.35, 2.97, 1.36])], 0.008, seg=6, mesh=r)
    return [f, r]


def foglights():
    m = Mesh("matrix_foglights")
    for side in (1, -1):
        c = front_point(0.62, 0.345, side) + np.array([0, -0.004, 0])
        cylinder("tmp", CHROME, c + np.array([0, 0.03, 0]), c, 0.045, seg=14, caps=False, mesh=m)
        disc("tmp", "matrix_foglight_m", c, (0, -1, 0), 0.042, seg=14, mesh=m)
    r = Mesh("matrix_rearfog")
    c = rear_point(0.42, 0.40) + np.array([0, 0.005, 0])
    r.add_quad("matrix_rearfog_m", c + np.array([0.06, 0.0, -0.02]), c + np.array([-0.06, 0.0, -0.02]),
               c + np.array([-0.06, 0.0, 0.02]), c + np.array([0.06, 0.0, 0.02]))
    return [m, r]


def mudflaps():
    m = Mesh("matrix_mudflaps")
    for y in (0.40, 2.97):
        for side in (1, -1):
            x = side * 0.74
            m.add_quad("matrix_rubber", np.array([x - 0.09, y, 0.12]), np.array([x + 0.09, y, 0.12]),
                       np.array([x + 0.09, y, 0.30]), np.array([x - 0.09, y, 0.30]))
    return m


# --------------------------------------------------------------------------- superficies frontal/trasera
_FRONT_TAB = None
_REAR_TAB = None


def _width_table(ys):
    """Para cada estacion: funcion z -> semiancho (contorno lateral)."""
    tab = []
    for y in ys:
        pts, vs = G.section(y, sub=12)
        tab.append((y, pts))
    return tab


def _half_width(pts, z):
    best = 0.0
    for k in range(len(pts) - 1):
        (x0, z0), (x1, z1) = pts[k], pts[k + 1]
        if (z0 - z) * (z1 - z) <= 0 and z0 != z1:
            t = (z - z0) / (z1 - z0)
            best = max(best, x0 + (x1 - x0) * t)
    return best


def front_point(x, z, side=1):
    """Punto de la cara delantera con semiancho |x| a la altura z."""
    global _FRONT_TAB
    if _FRONT_TAB is None:
        _FRONT_TAB = _width_table(np.linspace(-0.778, -0.20, 117))
    prev = None
    for y, pts in _FRONT_TAB:
        w = _half_width(pts, z)
        if w >= x:
            if prev is None:
                return np.array([side * x, y, z])
            (py, pw) = prev
            t = (x - pw) / max(w - pw, 1e-6)
            return np.array([side * x, py + (y - py) * t, z])
        prev = (y, w)
    return np.array([side * x, -0.20, z])


def rear_point(x, z, side=1):
    """Punto de la cara trasera con semiancho |x| a la altura z (si la trasera no llega a ese
    ancho, se devuelve el punto del costado en la esquina)."""
    global _REAR_TAB
    if _REAR_TAB is None:
        _REAR_TAB = _width_table(np.linspace(3.247, 2.90, 70))
    prev = None
    for y, pts in _REAR_TAB:
        w = _half_width(pts, z)
        if w >= x:
            if prev is None:
                return np.array([side * x, y, z])
            (py, pw) = prev
            t = (x - pw) / max(w - pw, 1e-6)
            return np.array([side * x, py + (y - py) * t, z])
        prev = (y, w)
    p = G.side_point_z(2.97, z, side)
    return p


def _patch(mesh, mat_fn, fn, xs, zs, side, offset, outward):
    """Rejilla sobre la superficie delantera/trasera, desplazada hacia fuera."""
    grid = []
    for x in xs:
        col = []
        for z in zs:
            sg = (1 if x >= 0 else -1) if side == 0 else side
            p = fn(abs(x), z, sg)
            col.append(p + np.asarray(outward, float) * offset)
        grid.append(col)
    g = np.array(grid)
    # material por franja (funcion de z): se divide la rejilla por filas de z
    nz = len(zs)
    start = 0
    while start < nz - 1:
        mat = mat_fn(zs[start], zs[start + 1])
        end = start + 1
        while end < nz - 1 and mat_fn(zs[end], zs[end + 1]) == mat:
            end += 1
        sub = g[:, start:end + 1]
        flip_needed = _needs_flip(sub, outward)
        mesh.add_grid(mat, sub, flip=flip_needed)
        start = end


def _needs_flip(grid, outward):
    a = grid[0, 0]
    b = grid[1, 0]
    d = grid[0, 1]
    n = np.cross(b - a, d - a)
    return np.dot(n, outward) < 0


def front_overlays():
    out = {}
    fwd = np.array([0, -1.0, 0])
    for side, code in ((1, "L"), (-1, "R")):
        lens = Mesh("matrix_headlightlens_%s" % code)
        xs = [side * x for x in np.linspace(0.355, 0.80, 10)]
        zs = list(np.linspace(0.648, 0.772, 5))
        _patch(lens, lambda a, b: "matrix_headlight_lens", front_point, xs, zs, side, 0.004, fwd)
        out[lens.name] = lens
        house = Mesh("matrix_headlight_%s" % code)
        xs_main = [side * x for x in np.linspace(0.36, 0.68, 7)]
        xs_sig = [side * x for x in np.linspace(0.68, 0.795, 4)]
        _patch(house, lambda a, b: "matrix_headlight_lowbeam", front_point, xs_main, zs, side, -0.012, fwd)
        _patch(house, lambda a, b: "matrix_signal_F_%s" % code, front_point, xs_sig, zs, side, -0.012, fwd)
        c = front_point(0.47, 0.71, side) + np.array([0, 0.01, 0])
        disc("tmp", "matrix_parklight", c, (0, -1, 0), 0.03, seg=14, mesh=house)
        out[house.name] = house
    grille = Mesh("matrix_grille")
    xs = list(np.linspace(-0.33, 0.33, 12))
    zs = list(np.linspace(0.66, 0.762, 4))
    _patch(grille, lambda a, b: "matrix_grille", front_point, xs, zs, 0, 0.003, fwd)
    frame = [front_point(abs(x), 0.766, 1 if x >= 0 else -1) + np.array([0, -0.006, 0]) for x in np.linspace(-0.34, 0.34, 12)]
    tube("tmp", CHROME, frame, 0.006, seg=6, mesh=grille)
    c = front_point(0.0, 0.712) + np.array([0, -0.012, 0])
    disc("tmp", CHROME, c, (0, -1, 0.05), 0.042, seg=20, mesh=grille)
    out["matrix_grille"] = grille
    bump = Mesh("matrix_bumper_F_details")
    for side in (1, -1):
        xs = [side * x for x in np.linspace(0.30, 0.83, 8)]
        _patch(bump, lambda a, b: BLACK, front_point, xs, [0.495, 0.545], side, 0.006, fwd)
    _patch(bump, lambda a, b: "matrix_grille", front_point, list(np.linspace(-0.46, 0.46, 10)), [0.285, 0.345, 0.405], 0, 0.003, fwd)
    out["bump_F"] = bump
    return out


def rear_overlays():
    out = {}
    back = np.array([0, 1.0, 0])
    for side, code in ((1, "L"), (-1, "R")):
        tl = Mesh("matrix_taillight_%s" % code)
        xs = [side * x for x in np.linspace(0.585, 0.80, 6)]
        zs = list(np.linspace(0.72, 1.14, 12))
        tail = "matrix_taillight_%s_m" % code
        sig = "matrix_signal_R_%s" % code

        def zone(a, b, tail=tail, sig=sig):
            zc = (a + b) / 2
            if zc > 0.99:
                return tail
            if zc > 0.88:
                return sig
            return "matrix_reverse_m"
        _patch(tl, zone, rear_point, xs, zs, side, 0.004, back)
        out[tl.name] = tl
    bump = Mesh("matrix_bumper_R_details")
    _patch(bump, lambda a, b: BLACK, rear_point, list(np.linspace(-0.83, 0.83, 16)), [0.50, 0.56], 0, 0.006, back)
    out["bump_R"] = bump
    return out


def plates():
    out = []
    f = Mesh("matrix_plate_F")
    yF = min(front_point(abs(x), z)[1] for x in (0.0, 0.26) for z in (0.445, 0.555)) - 0.006
    f.add_quad("matrix_plate", np.array([-0.26, yF, 0.445]), np.array([0.26, yF, 0.445]), np.array([0.26, yF, 0.555]),
               np.array([-0.26, yF, 0.555]), uvs=((0, 0), (1, 0), (1, 1), (0, 1)))
    out.append(f)
    r = Mesh("matrix_plate_R")
    yR = max(rear_point(abs(x), z)[1] for x in (0.0, 0.26) for z in (0.80, 0.91)) + 0.006
    r.add_quad("matrix_plate", np.array([0.26, yR, 0.80]), np.array([-0.26, yR, 0.80]), np.array([-0.26, yR, 0.91]),
               np.array([0.26, yR, 0.91]), uvs=((0, 0), (1, 0), (1, 1), (0, 1)))
    out.append(r)
    return out


def grille_logo(meshes):
    g = meshes.get("matrix_grille") or Mesh("matrix_grille")
    c = np.array([0.0, -0.768, 0.705])
    disc("tmp", CHROME, c, (0, -1, 0.1), 0.045, seg=20, mesh=g)
    meshes["matrix_grille"] = g


def fuel_door(meshes):
    p = G.side_point_z(2.92, 0.98, -1)
    meshes["matrix_body"].merge(oriented_box("tmp", PAINT, p + np.array([-0.004, 0, 0]), (0, 1, 0), (0, 0, 1), (-1, 0, 0),
                                             (0.16, 0.13, 0.004)))


def body_detail_meshes():
    m = Mesh("matrix_doorhandles_body")
    # tapa del deposito y antena de techo
    p = np.array([0.0, 2.45, G.top_z(2.45)])
    tube("tmp", BLACK, [p, p + np.array([0, 0.09, 0.17])], 0.004, seg=5, mesh=m)
    return m


def all_meshes():
    meshes, S = build_shell_meshes()
    door_handles(meshes)
    fuel_door(meshes)
    fo = front_overlays()
    ro = rear_overlays()
    meshes["matrix_bumper_F"].merge(fo.pop("bump_F"))
    meshes["matrix_bumper_R"].merge(ro.pop("bump_R"))
    meshes.update(fo)
    meshes.update(ro)
    extra = [wheelhouse_liners(), enginebay(), roofrails(), spoiler(), mudflaps(), body_detail_meshes()]
    extra += mirror_meshes() + moldings() + doorpanels() + wipers() + plates() + foglights()
    for m in extra:
        meshes[m.name] = m
    for name in [n for n, m in meshes.items() if "matrix_glass" in m.subs]:
        inner = interior_glass(meshes[name])
        meshes[inner.name] = inner
    return meshes


def interior_glass(mesh, offset=0.004):
    """Copia del cristal 4 mm hacia dentro, con las caras invertidas y el material matrix_glass_int
    (reflejos negros): desde el habitaculo el cristal no se ve como un velo blanco."""
    m = Mesh(mesh.name + "_int")
    src = mesh.copy("tmp")
    src.subs = {"matrix_glass_int": src.subs["matrix_glass"]}
    src.compute_normals()
    s = src.subs["matrix_glass_int"]
    d = m.sub("matrix_glass_int")
    for p, n in zip(s.pos, s.nrm):
        d.add_vertex(np.asarray(p) - np.asarray(n) * offset)
    d.uv = list(s.uv)
    d.tris = [(a, c, b) for a, b, c in s.tris]
    return m
