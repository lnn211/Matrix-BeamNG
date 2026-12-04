"""
Piezas de carroceria desmontables: puertas (4), capo, porton y aletas.

Cada pieza tiene nodos propios (piel exterior + capa interior para el espesor),
bisagras (2 nodos anclados al monocasco con 3-4 vigas cada uno: el eje queda
libre para girar) y cierre con grupo de rotura (`breakGroup`): en un choque el
cierre puede ceder y la puerta queda colgando de las bisagras, como en las
piezas de serie de BeamNG.
"""
import numpy as np
from . import geometry as G
from .builder import NodeTable, BeamTable, TriTable, P, NODES, mirror_name, oriented_quad, tri_facing
from .jbeamio import Part

DOOR_DEFS = {
    # nombre: (y_delante, y_detras, nodos bisagra cuerpo, nodos cierre cuerpo)
    "FL": dict(y0=0.445, y1=1.445, top_v=5.88, side=1,
               hinge=[["pa1ll", "sl0ll", "fl0ll", "bh2l"], ["pa2ll", "pa1ll", "bh3ll", "pa3ll"]],
               latch=["pb1ll", "pb2ll", "sl2ll"], mass=24.0, front=True),
    "RL": dict(y0=1.535, y1=2.385, top_v=5.88, side=1,
               hinge=[["pb1ll", "sl2ll", "fl2ll", "fl2l"], ["pb2ll", "pb1ll", "rf2ll", "rf2l"]],
               latch=["pc1ll", "pc2ll", "sl4ll"], mass=20.0, front=False),
}


def _door_side(defn):
    side = defn["side"]
    return side


def door_part(pos_code, side):
    """Genera la pieza de una puerta. pos_code: 'FL','FR','RL','RR'."""
    base = DOOR_DEFS[pos_code[0] + "L"]
    s = 1 if side == "L" else -1
    code = pos_code
    low = code.lower()
    grp = "matrix_door_%s" % code
    part = Part("matrix_door_%s" % code, "matrix_door_%s" % code,
                "Puerta %s %s" % ("delantera" if code[0] == "F" else "trasera", "izquierda" if side == "L" else "derecha"),
                value=320 if code[0] == "F" else 280)
    part.slots([
        ["matrix_doorglass_%s" % code, "matrix_doorglass_%s" % code, "Cristal de puerta"],
        ["matrix_doorpanel_%s" % code, "matrix_doorpanel_%s" % code, "Panel interior (guarnecido)"],
        ["matrix_molding_%s" % code, "matrix_molding_%s" % code, "Moldura lateral (embellecedor)"],
    ] + ([["matrix_mirror_%s" % side, "matrix_mirror_%s" % side, "Retrovisor exterior"]] if code[0] == "F" else []))
    y0, y1 = base["y0"], base["y1"]
    ym = (y0 + y1) / 2
    cols = [y0, ym, y1]
    rows = [0.33, 0.66, 0.985]
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "nodeMaterial": "|NM_METAL", "frictionCoef": 0.5})
    # las bisagras (acero) pesan mas: ademas son los nodos con mas vigas y deben ser
    # suficientemente pesados para la integracion a 2000 Hz; el total de la puerta no cambia
    hinge_w = 1.6
    nnodes = 9 + 9 + 3
    nt.props(nodeWeight=round((base["mass"] - 2 * hinge_w) / nnodes, 3))
    names = {}
    nt.comment("piel exterior")
    for r, z in enumerate(rows):
        for c, y in enumerate(cols):
            zz = z if not (c == 2 and r == 2) else min(z, G.belt_z(y))
            p = G.side_point_z(y, zz, s)
            n = "d%s%d%d" % (low, r, c)
            nt.node(n, p)
            names[(r, c)] = n
    nt.comment("capa interior (espesor de puerta)")
    thick = [0.09, 0.13, 0.07]
    for r, z in enumerate(rows):
        for c, y in enumerate(cols):
            p = G.side_point_z(y, z, s)
            p[0] -= s * thick[r]
            n = "d%si%d%d" % (low, r, c)
            nt.node(n, p)
            names[("i", r, c)] = n
    nt.comment("marco de la ventanilla")
    top = []
    if code[0] == "F":
        wy = [0.70, 1.08, y1 - 0.02]
    else:
        wy = [y0 + 0.02, (y0 + y1) / 2, y1 - 0.03]
    for k, y in enumerate(wy):
        v = base["top_v"]
        p = G.point(y, v, s)
        p[0] -= s * 0.015
        n = "d%sw%d" % (low, k)
        nt.node(n, p)
        top.append(n)
    nt.comment("bisagras (en el eje de giro)")
    hz = [0.50, 0.86]
    hy = y0 - 0.025
    hinges = []
    for k, z in enumerate(hz):
        p = G.side_point_z(hy, z, s)
        p[0] -= s * 0.05
        n = "d%sh%d" % (low, k)
        nt.node(n, p, nodeWeight=hinge_w)
        hinges.append(n)
    nt.end()

    # ------------------------------------------------------------- vigas
    bt = BeamTable(part)
    bt.comment("estructura de la puerta")
    bt.props(beamSpring=901000, beamDamp=70, beamDeform=24000, beamStrength="FLT_MAX", deformLimitExpansion=1.2)
    for r in range(3):
        bt.chain([names[(r, c)] for c in range(3)])
        bt.chain([names[("i", r, c)] for c in range(3)])
    for c in range(3):
        bt.chain([names[(r, c)] for r in range(3)])
        bt.chain([names[("i", r, c)] for r in range(3)])
    for r in range(2):
        for c in range(2):
            bt.beam(names[(r, c)], names[(r + 1, c + 1)])
            bt.beam(names[(r + 1, c)], names[(r, c + 1)])
            bt.beam(names[("i", r, c)], names[("i", r + 1, c + 1)])
            bt.beam(names[("i", r + 1, c)], names[("i", r, c + 1)])
    bt.comment("espesor (piel <-> interior)")
    for r in range(3):
        for c in range(3):
            bt.beam(names[(r, c)], names[("i", r, c)])
            if c < 2:
                bt.beam(names[(r, c)], names[("i", r, c + 1)])
                bt.beam(names[("i", r, c)], names[(r, c + 1)])
            if r < 2:
                bt.beam(names[(r, c)], names[("i", r + 1, c)])
    bt.comment("barra antiintrusion (mas rigida)")
    bt.props(beamSpring=1501000, beamDamp=100, beamDeform=55000)
    bt.beam(names[(1, 0)], names[(1, 2)])
    bt.beam(names[("i", 1, 0)], names[("i", 1, 2)])
    bt.comment("marco de ventanilla")
    bt.props(beamSpring=701000, beamDamp=60, beamDeform=9000)
    bt.chain([names[(2, 0)]] + top + [names[(2, 2)]])
    bt.beam(top[0], names[("i", 2, 0)])
    bt.beam(top[-1], names[("i", 2, 2)])
    for k, n in enumerate(top):
        bt.beam(n, names[(1, min(2, k))])
        bt.beam(n, names[("i", 2, 1)])
    bt.beam(top[0], names[(2, 1)])
    bt.beam(top[-1], names[(2, 1)])
    bt.beam(top[1], names[(2, 0)])
    bt.beam(top[1], names[(2, 2)])
    bt.comment("bisagras: union rigida a la puerta")
    bt.props(beamSpring=901000, beamDamp=80, beamDeform=40000, beamStrength="FLT_MAX")
    for h, r in zip(hinges, (0, 1)):
        for n in (names[(r, 0)], names[(r + 1, 0)], names[("i", r, 0)], names[("i", r + 1, 0)], names[(r, 1)]):
            bt.beam(h, n)
    bt.beam(hinges[0], hinges[1])
    bt.comment("bisagras: anclaje al monocasco (se rompen con impactos muy fuertes)")
    hb = base["hinge"]
    bt.props(beamSpring=1501000, beamDamp=100, beamDeform=60000, beamStrength=95000,
             breakGroup="door_%s_hinge" % code)
    for h, bodyn in zip(hinges, hb):
        for b in bodyn:
            bt.beam(h, b if side == "L" else mirror_name(b))
    bt.comment("cierre (cerradura): se suelta en choques")
    lt = base["latch"]
    bt.props(beamSpring=1201000, beamDamp=90, beamDeform=20000, beamStrength=26000,
             breakGroup="door_%s_latch" % code)
    L = (lambda n: n if side == "L" else mirror_name(n))
    bt.beam(names[(1, 2)], L(lt[0]))
    bt.beam(names[("i", 1, 2)], L(lt[0]))
    bt.beam(names[(2, 2)], L(lt[1]))
    bt.beam(names[(0, 2)], L(lt[2]))
    bt.beam(names[("i", 0, 2)], L(lt[2]))
    bt.props(breakGroup="")
    bt.comment("topes de puerta (impiden que se meta en el habitaculo)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=601000, beamDamp=60, beamDeform=30000,
             beamStrength=110000, beamPrecompression=1.0)
    bt.beam(names[("i", 1, 2)], L(lt[1]))
    bt.beam(names[("i", 0, 0)], L(hb[0][1]))
    bt.beam(names[("i", 2, 2)], L(lt[0]))
    bt.beam(names[("i", 0, 2)], L(lt[0]))
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1, beamPrecompression=1)
    bt.end()

    # ------------------------------------------------------------- triangulos
    tt = TriTable(part, group=grp, drag=10)
    outward = np.array([s, 0.0, 0.0])
    for r in range(2):
        for c in range(2):
            o = oriented_quad([names[(r, c)], names[(r, c + 1)], names[(r + 1, c + 1)], names[(r + 1, c)]], outward)
            tt.quad(*o)
    o = oriented_quad([names[("i", 0, 0)], names[("i", 0, 2)], names[("i", 2, 2)], names[("i", 2, 0)]], -outward)
    tt.quad(*o)
    tt.end()

    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).append(["matrix_door_%s" % code, [grp], []])
    return part


def hood_part():
    part = Part("matrix_hood", "matrix_hood", "Capo", value=260)
    part.slots([["matrix_hood_latch", "matrix_hood_latch", "Cierre del capo"]])
    grp = "matrix_hood"
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "frictionCoef": 0.5})
    nt.props(nodeWeight=0.85)
    ys = [-0.655, -0.30, 0.095]
    xs = [0.0, 0.40, 0.70]
    names = {}
    for r, y in enumerate(ys):
        cp = G.control_points(y)
        for c, x in enumerate(xs):
            # punto en la superficie superior (arco P6-P7-P8)
            x6, z6 = cp[6]
            x7, z7 = cp[7]
            z8 = cp[8][1]
            xx = min(x, x6 - 0.01)
            if xx >= x7:
                z = z7 + (z6 - z7) * (xx - x7) / (x6 - x7)
            else:
                z = z8 + (z7 - z8) * (xx / x7)
            n = "hd%d%d" % (r, c)
            if c == 0:
                nt.node("hd%d" % r, P(0, y, z))
                names[(r, 0, 1)] = names[(r, 0, -1)] = "hd%d" % r
            else:
                nt.node(n + "l", P(xx, y, z))
                nt.node(n + "r", P(-xx, y, z))
                names[(r, c, 1)] = n + "l"
                names[(r, c, -1)] = n + "r"
    nt.comment("bisagras traseras")
    nt.sym("hdhl", P(0.62, 0.14, 1.00))
    nt.end()

    def row(r):
        return [names[(r, 2, -1)], names[(r, 1, -1)], names[(r, 0, 1)], names[(r, 1, 1)], names[(r, 2, 1)]]

    bt = BeamTable(part)
    bt.props(beamSpring=601000, beamDamp=60, beamDeform=12000, beamStrength="FLT_MAX", deformLimitExpansion=1.2)
    for r in range(3):
        bt.chain(row(r))
    for c in range(5):
        bt.chain([row(r)[c] for r in range(3)])
    for r in range(2):
        a, b = row(r), row(r + 1)
        for c in range(4):
            bt.beam(a[c], b[c + 1])
            bt.beam(a[c + 1], b[c])
    bt.comment("rigidizadores del refuerzo interior")
    bt.props(beamSpring=401000, beamDamp=40, beamDeform=9000)
    bt.beam(row(0)[0], row(2)[4])
    bt.beam(row(0)[4], row(2)[0])
    bt.comment("bisagras")
    bt.props(beamSpring=1201000, beamDamp=90, beamDeform=30000, beamStrength=60000, breakGroup="hood_hinge")
    for sd, h in ((1, "hdhl"), (-1, "hdhr")):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(h, names[(2, 2, sd)])
        bt.beam(h, names[(2, 1, sd)])
        bt.beam(h, names[(1, 2, sd)])
        bt.beam(h, L("bh3ll"))
        bt.beam(h, L("ap2l"))
        bt.beam(h, L("bh3l"))
        bt.beam(h, L("stl"))
    bt.props(breakGroup="")
    bt.comment("apoyos de goma sobre los faldones y largueros (solo compresion, casi verticales)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=301000, beamDamp=40, beamDeform=20000,
             beamStrength=60000)
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(names[(1, 2, sd)], L("ap1l"))
        bt.beam(names[(0, 2, sd)], L("fu0l"))
        bt.beam(names[(2, 2, sd)], L("ap2l"))
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1)
    bt.end()

    tt = TriTable(part, group=grp, drag=12)
    for r in range(2):
        a, b = row(r), row(r + 1)
        for c in range(4):
            o = oriented_quad([a[c], a[c + 1], b[c + 1], b[c]], np.array([0, -0.3, 1.0]))
            tt.quad(*o)
    tt.end()
    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).append(["matrix_hood", [grp], []])

    latch = Part("matrix_hood_latch", "matrix_hood_latch", "Cierre del capo", value=40)
    bl = BeamTable(latch)
    bl.props(beamSpring=1001000, beamDamp=80, beamDeform=15000, beamStrength=14000, breakGroup="hood_latch",
             optional=True)
    bl.beam("hd0", "rs1")
    bl.beam("hd01l", "rs1l")
    bl.beam("hd01r", "rs1r")
    # el gancho sujeta tambien en vertical, y tira del capo contra los topes de goma delanteros
    # (precarga): sin esto el borde delantero quedaba libre arriba/abajo y el capo aleteaba
    bl.beam("hd0", "rs2")
    bl.beam("hd01l", "rs2l")
    bl.beam("hd01r", "rs2r")
    bl.props(optional=False)
    bl.end()
    return [part, latch]


def tailgate_part():
    part = Part("matrix_tailgate", "matrix_tailgate", "Porton trasero", value=380)
    part.slots([
        ["matrix_tailgateglass", "matrix_tailgateglass", "Luneta trasera"],
        ["matrix_wiper_R", "matrix_wiper_R", "Limpiaparabrisas trasero"],
        ["matrix_spoiler", "matrix_spoiler", "Aleron de techo"],
        ["matrix_licenseplate_R", "matrix_licenseplate_R", "Matricula trasera"],
    ])
    grp = "matrix_tailgate"
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "frictionCoef": 0.5})
    nt.props(nodeWeight=1.1)
    rows = [(2.865, 6.9), (3.035, 6.2), (3.10, 5.55), (3.185, 4.75)]  # (y, v) aproximados
    xs = [0.0, 0.42, 0.60]
    names = {}
    for r, (y, v) in enumerate(rows):
        pts, vs = G.section(y, sub=8)
        for c, xt in enumerate(xs):
            # punto del contorno con x ~ xt por encima de z_min de la fila
            zmin = 0.62
            cand = [(abs(p[0] - xt), p) for p, vv in zip(pts, vs) if vv >= 4.5 and p[1] >= zmin]
            p = min(cand, key=lambda t: t[0])[1]
            z = p[1]
            if c == 0:
                n = "tg%d" % r
                nt.node(n, P(0, y, z))
                names[(r, 0, 1)] = names[(r, 0, -1)] = n
            else:
                n = "tg%d%d" % (r, c)
                nt.node(n + "l", P(xt, y, z))
                nt.node(n + "r", P(-xt, y, z))
                names[(r, c, 1)] = n + "l"
                names[(r, c, -1)] = n + "r"
    nt.comment("capa interior del porton (zona inferior)")
    for r in (2, 3):
        for c, xt in enumerate(xs):
            for sd in ((1,) if c == 0 else (1, -1)):
                base = names[(r, c, sd)]
                p = NODES[base]["pos"].copy()
                p[1] -= 0.08
                n = base + "i" if c else "tgi%d" % r
                if c == 0:
                    nt.node(n, p)
                    names[("i", r, 0, 1)] = names[("i", r, 0, -1)] = n
                else:
                    nt.node(base[:-1] + "i" + base[-1], p)
                    names[("i", r, c, sd)] = base[:-1] + "i" + base[-1]
    nt.comment("bisagras superiores")
    nt.sym("tghl", P(0.40, 2.84, 1.545))
    nt.end()

    def row(r):
        return [names[(r, 2, -1)], names[(r, 1, -1)], names[(r, 0, 1)], names[(r, 1, 1)], names[(r, 2, 1)]]

    def irow(r):
        return [names[("i", r, 2, -1)], names[("i", r, 1, -1)], names[("i", r, 0, 1)], names[("i", r, 1, 1)], names[("i", r, 2, 1)]]

    bt = BeamTable(part)
    bt.props(beamSpring=801000, beamDamp=70, beamDeform=18000, beamStrength="FLT_MAX", deformLimitExpansion=1.2)
    for r in range(4):
        bt.chain(row(r))
    for c in range(5):
        bt.chain([row(r)[c] for r in range(4)])
    for r in range(3):
        a, b = row(r), row(r + 1)
        for c in range(4):
            bt.beam(a[c], b[c + 1])
            bt.beam(a[c + 1], b[c])
    for r in (2, 3):
        bt.chain(irow(r))
        for c in range(5):
            bt.beam(row(r)[c], irow(r)[c])
        for c in range(4):
            bt.beam(row(r)[c], irow(r)[c + 1])
            bt.beam(irow(r)[c], row(r)[c + 1])
    for c in range(5):
        bt.beam(irow(2)[c], irow(3)[c])
        bt.beam(row(1)[c], irow(2)[c])
    bt.comment("bisagras")
    bt.props(beamSpring=1501000, beamDamp=100, beamDeform=40000, beamStrength=80000, breakGroup="tailgate_hinge")
    for sd, h in ((1, "tghl"), (-1, "tghr")):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(h, names[(0, 1, sd)])
        bt.beam(h, names[(0, 0, 1)])
        bt.beam(h, names[(1, 1, sd)])
        bt.beam(h, names[(0, 2, sd)])
        bt.beam(h, L("rf5l"))
        bt.beam(h, L("rf5ll"))
        bt.beam(h, "rf5")
        bt.beam(h, L("rf4l"))
    bt.comment("cerradura inferior")
    bt.props(beamSpring=1201000, beamDamp=90, beamDeform=20000, beamStrength=24000, breakGroup="tailgate_latch")
    bt.beam(names[(3, 0, 1)], "re1")
    bt.beam(names[("i", 3, 0, 1)], "re1")
    bt.beam(names[(3, 1, 1)], "re1l")
    bt.beam(names[(3, 1, -1)], "re1r")
    # sujecion longitudinal del cierre (el gancho abraza el percutor): sin ella el porton
    # solo se apoyaba en los topes y podia separarse de la carroceria
    bt.beam(names[(3, 0, 1)], "fl5")
    bt.beam(names[(3, 1, 1)], "wh2ll")
    bt.beam(names[(3, 1, -1)], "wh2rr")
    bt.props(breakGroup="")
    bt.comment("topes de goma en el sentido de cierre (solo compresion)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=401000, beamDamp=40, beamDeform=20000, beamStrength=60000)
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(names[(2, 2, sd)], L("pd2ll"))
        bt.beam(names[(1, 2, sd)], L("pd2ll"))
        bt.beam(names[(3, 2, sd)], L("pd1ll"))
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1)
    bt.end()

    tt = TriTable(part, group=grp, drag=12)
    for r in range(3):
        a, b = row(r), row(r + 1)
        for c in range(4):
            o = oriented_quad([a[c], a[c + 1], b[c + 1], b[c]], np.array([0, 1.0, 0.3]))
            tt.quad(*o)
    tt.end()
    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).append(["matrix_tailgate", [grp], []])
    return part


def fender_part(side):
    s = 1 if side == "L" else -1
    code = side
    grp = "matrix_fender_%s" % code
    part = Part("matrix_fender_%s" % code, "matrix_fender_%s" % code,
                "Aleta delantera %s" % ("izquierda" if side == "L" else "derecha"), value=150)
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "frictionCoef": 0.5})
    nt.props(nodeWeight=0.38)
    lo = "fe%s" % ("l" if side == "L" else "r")
    names = {}
    # columnas: y; filas: arriba (bajo arista del capo), medio, bajo (borde del paso de rueda)
    cols = [-0.48, -0.22, 0.08, 0.38]
    for c, y in enumerate(cols):
        top = G.point(y, 5.75, s)
        mid = G.side_point_z(y, 0.72, s)
        nt.node("%s%d0" % (lo, c), top)
        nt.node("%s%d1" % (lo, c), mid)
        names[(0, c)] = "%s%d0" % (lo, c)
        names[(1, c)] = "%s%d1" % (lo, c)
    # borde inferior: delante y detras del paso de rueda
    nt.node("%sb0" % lo, G.side_point_z(-0.45, 0.42, s))
    nt.node("%sb1" % lo, G.side_point_z(0.40, 0.36, s))
    nt.end()

    L = (lambda n: n if side == "L" else mirror_name(n))
    bt = BeamTable(part)
    bt.props(beamSpring=351000, beamDamp=40, beamDeform=6500, beamStrength="FLT_MAX", deformLimitExpansion=1.25)
    bt.chain([names[(0, c)] for c in range(4)])
    bt.chain([names[(1, c)] for c in range(4)])
    for c in range(4):
        bt.beam(names[(0, c)], names[(1, c)])
    for c in range(3):
        bt.beam(names[(0, c)], names[(1, c + 1)])
        bt.beam(names[(1, c)], names[(0, c + 1)])
    bt.beam(names[(1, 0)], "%sb0" % lo)
    bt.beam(names[(0, 0)], "%sb0" % lo)
    bt.beam(names[(1, 3)], "%sb1" % lo)
    bt.beam(names[(0, 3)], "%sb1" % lo)
    bt.comment("tornillos de fijacion al monocasco")
    bt.props(beamSpring=601000, beamDamp=50, beamDeform=9000, beamStrength=12000, breakGroup="fender_%s" % code)
    for c, bodyn in ((0, ["ap0l", "rs1l"]), (1, ["ap1l"]), (2, ["ap2l", "stl"]), (3, ["pa2ll", "bh3ll"])):
        for b in bodyn:
            bt.beam(names[(0, c)], L(b))
    bt.beam(names[(1, 3)], L("pa1ll"))
    bt.beam("%sb1" % lo, L("sl0ll"))
    bt.beam("%sb1" % lo, L("pa1ll"))
    bt.beam("%sb0" % lo, L("fr0l"))
    bt.beam(names[(1, 0)], L("fu0l"))
    bt.props(breakGroup="")
    bt.comment("apoyos del paso de rueda interior (solo compresion)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=201000, beamDamp=30, beamDeform=9000, beamStrength=40000)
    bt.beam(names[(1, 1)], L("fu1l"))
    bt.beam(names[(1, 2)], L("fu2l"))
    bt.beam(names[(1, 1)], L("ap1l"))
    bt.beam(names[(1, 2)], L("ap2l"))
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1)
    bt.end()
    tt = TriTable(part, group=grp, drag=10)
    outward = np.array([s, 0, 0.2])
    for c in range(3):
        o = oriented_quad([names[(0, c)], names[(0, c + 1)], names[(1, c + 1)], names[(1, c)]], outward)
        tt.quad(*o)
    tt.end()
    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).append(["matrix_fender_%s" % code, [grp], []])
    return part


def all_parts():
    parts = []
    for code in ("FL", "FR", "RL", "RR"):
        parts.append(door_part(code, code[1]))
    parts.extend(hood_part())
    parts.append(tailgate_part())
    parts.append(fender_part("L"))
    parts.append(fender_part("R"))
    return parts
