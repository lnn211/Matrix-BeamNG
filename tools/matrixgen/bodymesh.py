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
    if y < -0.745:
        return "bumper_F"
    if y < -0.66:
        if v >= 5.95:
            return "grille"
        if v >= 4.9:
            return "headlight" if x > 0.30 else "grille"
        return "bumper_F"
    if y < -0.43:
        if v >= 5.95:
            return "hood"
        if v >= 4.9:
            return "headlight"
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
            return "underbody"
        if v < 1.6:
            return "bumper_F" if y < -0.33 else "body"
        return "fender"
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
    if y < 2.98:
        if v >= 6.15:
            return "tailgateglass" if v >= 6.45 else "tailgate"
        if in_arch:
            return None
        return "body"
    if v >= 6.0:
        return "tailgateglass" if (y < 3.045 and v >= 6.45) else "tailgate"
    if v >= 4.75:
        return "taillight" if x > 0.58 else "tailgate"
    if v >= 4.6:
        return "tailgate" if x <= 0.58 else "body"
    return "bumper_R"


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
    """Detalles de color dentro de un panel (bandas negras, rejillas...)."""
    if panel == "bumper_F":
        if 0.47 <= z <= 0.53 and x > 0.10:
            return BLACK
        if 0.27 <= z <= 0.40 and x < 0.50:
            return "matrix_grille"
        if z < 0.27:
            return GREY
    if panel == "bumper_R":
        if 0.50 <= z <= 0.56:
            return BLACK
        if z < 0.30:
            return GREY
    if panel == "taillight":
        if z > 0.98:
            return "matrix_taillight_L_m" if x > 0 else "matrix_taillight_R_m"
        if z > 0.86:
            return "matrix_signal_R_L"
        return "matrix_reverse_m"
    if panel == "headlight":
        return "matrix_headlight_lens"
    if panel in ("door_F", "door_R") and 3.9 <= v < 4.1:
        return PAINT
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
    m.add_grid(PAINT, grid, flip=True)
    grid2 = [[np.array([x, 2.93, 1.545]), np.array([x, 2.88, 1.515])] for x in np.linspace(-0.55, 0.55, 9)]
    m.add_grid(BLACK, grid2, flip=True)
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


def plates():
    out = []
    f = Mesh("matrix_plate_F")
    yF = -0.79
    f.add_quad("matrix_plate", np.array([0.26, yF, 0.44]), np.array([-0.26, yF, 0.44]), np.array([-0.26, yF, 0.55]),
               np.array([0.26, yF, 0.55]), uvs=((1, 0), (0, 0), (0, 1), (1, 1)))
    out.append(f)
    r = Mesh("matrix_plate_R")
    yR = 3.165
    r.add_quad("matrix_plate", np.array([-0.26, yR, 0.80]), np.array([0.26, yR, 0.80]), np.array([0.26, yR, 0.91]),
               np.array([-0.26, yR, 0.91]), uvs=((0, 0), (1, 0), (1, 1), (0, 1)))
    out.append(r)
    return out


def foglights():
    m = Mesh("matrix_foglights")
    for side in (1, -1):
        c = np.array([side * 0.60, -0.725, 0.345])
        cylinder("tmp", CHROME, c + np.array([0, 0.03, 0]), c, 0.045, seg=14, caps=False, mesh=m)
        disc("tmp", "matrix_foglight_m", c, (0, -1, 0), 0.042, seg=14, mesh=m)
    r = Mesh("matrix_rearfog")
    c = np.array([0.42, 3.235, 0.40])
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


def headlight_housings():
    out = []
    for side, code in ((1, "L"), (-1, "R")):
        m = Mesh("matrix_headlight_%s" % code)
        ys = np.linspace(-0.70, -0.44, 9)
        grid = []
        for y in ys:
            col = []
            for v in np.linspace(4.95, 5.9, 6):
                p = G.point(y, v, side)
                col.append(p + np.array([-side * 0.035, 0.03, 0]))
            grid.append(col)
        # reflector principal (cruce/carretera), intermitente en el extremo exterior
        m.add_grid("matrix_headlight_lowbeam", grid[:6], flip=(side == -1))
        m.add_grid("matrix_signal_F_%s" % code, grid[5:], flip=(side == -1))
        # proyector redondo
        c = G.point(-0.62, 5.4, side) + np.array([-side * 0.05, 0.04, 0])
        disc("tmp", "matrix_parklight", c, (0, -1, 0.2), 0.035, seg=14, mesh=m)
        out.append(m)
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
    grille_logo(meshes)
    fuel_door(meshes)
    extra = [wheelhouse_liners(), enginebay(), roofrails(), spoiler(), mudflaps(), body_detail_meshes()]
    extra += mirror_meshes() + moldings() + doorpanels() + wipers() + plates() + foglights() + headlight_housings()
    for m in extra:
        meshes[m.name] = m
    return meshes
