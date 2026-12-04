"""
Monocasco (BIW) del Matrix: nodos, vigas y triangulos de la pieza principal.

Estructura modelada (lado izquierdo, el derecho es simetrico):
  - Suelo: 5 largueros longitudinales (estribo ext., larguero interior, tunel)
    en 7 estaciones (salpicadero -> panel trasero).
  - Estribos (umbrales) con nodo inferior y superior (borde inferior de puertas).
  - Pilares A, B, C y D; arco de techo con largueros laterales y 3 lineas.
  - Frontal: largueros delanteros (seccion caja: inferior + superior), faldones
    (apron) superiores, torretas de amortiguador, salpicadero/torpedo (firewall)
    y travesaño del radiador.
  - Trasera: largueros traseros, pasos de rueda interiores, panel trasero y
    marco del porton.
Los huecos de puertas, capo y porton quedan abiertos (las piezas tienen sus nodos).
"""
from . import condition as C
import numpy as np
from . import geometry as G
from .builder import NodeTable, BeamTable, TriTable, mirror_name, NODES, P, pos

# estaciones del suelo
FLOOR_Y = [0.40, 0.95, 1.49, 2.00, 2.41, 2.80, 3.12]
SILL_STATIONS = [0, 1, 2, 3, 4]


# beamDeform (N) de los grupos de vigas que deciden como se deforma el coche en un choque
# (calibrados con crashtest.py, ver docs/ARQUITECTURA.md)
DEFORM = {
    "pillar_A": 30000, "pillar_B": 10000, "pillar_C": 16000, "quarter": 20000,
    "roof": 9000, "roof_rail": 22000,
    "front_rail": 40000, "rear_rail": 30000, "cabin_brace": 6000,
    "floor": 95000, "floor_cross": 70000, "trunk_floor": 15000,
}


def surf(y, z, side=1, inset=0.0):
    """Punto en la piel lateral a altura z (opcionalmente desplazado hacia dentro)."""
    p = G.side_point_z(y, z, side)
    if inset:
        p[0] -= side * inset
    return p


def roof_pt(y, x_frac, side=1):
    """Punto del techo: x_frac=1 -> larguero lateral (P6), 0 -> centro."""
    cp = G.control_points(y)
    if x_frac >= 1:
        x, z = cp[6]
    elif x_frac <= 0:
        x, z = 0.0, cp[8][1]
    else:
        # interpolar en el arco P6-P7-P8
        x6, z6 = cp[6]
        x7, z7 = cp[7]
        x8, z8 = 0.0, cp[8][1]
        tx = x_frac * x6
        if tx >= x7:
            t = (tx - x7) / (x6 - x7)
            z = z7 + (z6 - z7) * t
        else:
            t = tx / x7
            z = z8 + (z7 - z8) * t
        x = tx
    return P(side * x, y, z)


def build(part, w):
    """Rellena la pieza principal con la estructura. `w` = dict de pesos por zona (kg/nodo)."""
    nt = NodeTable(part, {"nodeMaterial": "|NM_METAL", "frictionCoef": 0.5, "selfCollision": True,
                          "collision": True, "group": "matrix_body"})
    groups = {}

    # ------------------------------------------------------------------ suelo
    nt.comment("--- Suelo / bajos ---")
    nt.props(nodeWeight=w["floor"])
    floor_rows = {}
    for k, y in enumerate(FLOOR_Y):
        rear = k >= 5
        zc = 0.30 if not rear else 0.31
        zl = 0.22 if not rear else 0.28
        names = []
        nt.node("fl%d" % k, P(0, y, zc))
        a, b = nt.sym("fl%dl" % k, P(0.42, y, zl))
        if k <= 4:
            pll = surf(y, 0.255, 1)
            pll[0] = min(pll[0], 0.80)
            nt.sym("fl%dll" % k, pll)
        floor_rows[k] = ["fl%dll" % k, "fl%dl" % k, "fl%d" % k, "fl%dr" % k, "fl%drr" % k] if k <= 4 else \
            ["fl%dl" % k, "fl%d" % k, "fl%dr" % k]

    nt.comment("--- Estribos (borde inferior de puertas) ---")
    nt.props(nodeWeight=w["sill"])
    for k in SILL_STATIONS:
        nt.sym("sl%dll" % k, surf(FLOOR_Y[k], 0.40, 1))

    # ---------------------------------------------------------------- pilares
    nt.comment("--- Pilares ---")
    nt.props(nodeWeight=w["pillar"])
    nt.sym("pa1ll", surf(0.40, 0.70, 1))       # pilar de bisagras
    nt.sym("pa2ll", surf(0.40, 1.00, 1))       # base pilar A (cintura)
    pa3 = G.point(0.70, 6.0, 1)
    nt.sym("pa3ll", pa3)                        # pilar A medio
    nt.sym("pb1ll", surf(1.49, 0.70, 1))
    nt.sym("pb2ll", surf(1.49, 1.015, 1))
    nt.sym("pc1ll", surf(2.41, 0.70, 1))
    nt.sym("pc2ll", surf(2.41, 1.05, 1))
    nt.sym("pd1ll", surf(2.95, 0.70, 1))
    nt.sym("pd2ll", surf(2.90, 1.10, 1))
    nt.sym("pe0ll", surf(3.13, 0.40, 1))       # esquina trasera inferior
    nt.sym("pe1ll", surf(3.10, 0.66, 1))       # esquina inferior hueco porton / pilotos
    nt.sym("pq1ll", surf(2.62, 0.98, 1))       # aleta trasera sobre el paso de rueda
    nt.props(nodeWeight=w["wheelhouse"])
    nt.sym("wh1ll", P(0.61, 2.61, 0.80))       # paso de rueda interior (copa amortiguador)
    nt.sym("wh0ll", P(0.62, 2.28, 0.42))
    nt.sym("wh2ll", P(0.62, 2.93, 0.46))

    # ------------------------------------------------------------------ techo
    nt.comment("--- Techo ---")
    nt.props(nodeWeight=w["roof"])
    ROOF_Y = [1.00, 1.25, 1.49, 2.00, 2.41, 2.83]
    for k, y in enumerate(ROOF_Y):
        nt.sym("rf%dll" % k, roof_pt(y, 1.0))
        nt.sym("rf%dl" % k, roof_pt(y, 0.5))
        nt.node("rf%d" % k, roof_pt(y, 0.0))

    # --------------------------------------------------------------- frontal
    nt.comment("--- Torpedo, salpicadero y faldones ---")
    nt.props(nodeWeight=w["front"])
    nt.node("bh1", P(0, 0.32, 0.36))
    nt.sym("bh1l", P(0.45, 0.32, 0.34))
    nt.node("bh2", P(0, 0.30, 0.72))
    nt.sym("bh2l", P(0.48, 0.30, 0.72))
    nt.node("bh3", P(0, 0.19, 1.00))           # caja de aguas (torpedo superior)
    nt.sym("bh3l", P(0.45, 0.20, 1.00))
    nt.sym("bh3ll", P(0.70, 0.26, 1.00))
    nt.comment("largueros delanteros (seccion caja: inferior/superior)")
    nt.props(nodeWeight=w["rail"])
    RAIL = [(-0.68, 0.40, 0.53), (-0.42, 0.38, 0.53), (-0.15, 0.36, 0.52), (0.12, 0.30, 0.48)]
    for k, (y, zl, zu) in enumerate(RAIL):
        nt.sym("fr%dl" % k, P(0.47, y, zl))
        nt.sym("fu%dl" % k, P(0.47, y, zu))
    nt.props(nodeWeight=w["front"])
    nt.comment("faldones superiores (apron) y torretas")
    APRON = [(-0.55, 0.70, 0.76), (-0.25, 0.73, 0.80), (0.05, 0.75, 0.84)]
    for k, (y, x, z) in enumerate(APRON):
        nt.sym("ap%dl" % k, P(x, y, z))
    nt.sym("stl", P(0.565, 0.040, 0.848))
    nt.comment("travesano del radiador")
    nt.node("rs1", P(0, -0.60, 0.80))
    nt.sym("rs1l", P(0.46, -0.60, 0.80))
    nt.node("rs2", P(0, -0.63, 0.30))
    nt.sym("rs2l", P(0.44, -0.63, 0.30))

    # --------------------------------------------------------------- trasera
    nt.comment("--- Trasera: largueros, panel trasero ---")
    nt.props(nodeWeight=w["rear"])
    nt.sym("rr1l", P(0.50, 2.20, 0.24))
    nt.sym("rr2l", P(0.52, 2.80, 0.33))
    nt.sym("rr3l", P(0.52, 3.12, 0.38))
    nt.node("re1", P(0, 3.14, 0.62))
    nt.sym("re1l", P(0.42, 3.14, 0.63))
    nt.end()

    # ================================================================ vigas
    bt = BeamTable(part)
    S = lambda a, b, **k: bt.sym(a, b, **k)

    rust = C.rust()

    def props(spring, damp, deform, strength="FLT_MAX", limit=1.15, rusty=False):
        # zonas que se oxidan (bajos, estribos, largueros traseros): con la corrosion pierden
        # rigidez y, sobre todo, resistencia a la deformacion (rust 0..0.8 -> hasta -40 %)
        if rusty:
            spring = C.expr("%d*(1-0.15*%s)" % (spring, rust))
            deform = C.expr("%d*(1-0.5*%s)" % (deform, rust))
        bt.props(beamSpring=spring, beamDamp=damp, beamDeform=deform, beamStrength=strength,
                 deformLimitExpansion=limit)

    bt.comment("--- suelo: largueros longitudinales ---")
    props(1801000, 105, DEFORM["floor"], rusty=True)
    for side in ("l",):
        bt.sym_chain(["fl%d%s" % (k, side) for k in range(5)])
        bt.sym_chain(["fl%d%s%s" % (k, side, side) for k in range(5)])
    bt.chain(["fl%d" % k for k in range(5)])
    bt.comment("suelo del maletero (detras del eje trasero): zona de deformacion trasera")
    props(1801000, 105, DEFORM["trunk_floor"], rusty=True)
    bt.sym_chain(["fl%dl" % k for k in range(4, 7)])
    bt.chain(["fl%d" % k for k in range(4, 7)])
    bt.comment("estribos")
    props(2201000, 115, 140000, rusty=True)
    bt.sym_chain(["sl%dll" % k for k in range(5)])
    for k in range(5):
        S("sl%dll" % k, "fl%dll" % k)
        S("sl%dll" % k, "fl%dl" % k)
    for k in range(4):
        S("sl%dll" % k, "fl%dll" % (k + 1))
        S("sl%dll" % (k + 1), "fl%dll" % k)
    bt.comment("suelo: travesanos y diagonales")
    props(1501000, 90, DEFORM["floor_cross"], rusty=True)
    for k in range(7):
        if k == 5:
            props(1501000, 90, DEFORM["trunk_floor"], rusty=True)
        row = ["fl%dl" % k, "fl%d" % k, "fl%dr" % k]
        bt.chain(row)
        if k <= 4:
            S("fl%dll" % k, "fl%dl" % k)
    props(1501000, 90, DEFORM["floor_cross"], rusty=True)
    for k in range(6):
        if k == 4:
            props(1501000, 90, DEFORM["trunk_floor"], rusty=True)
        S("fl%dl" % k, "fl%d" % (k + 1))
        S("fl%d" % k, "fl%dl" % (k + 1))
        if k <= 3:
            S("fl%dll" % k, "fl%dl" % (k + 1))
            S("fl%dl" % k, "fl%dll" % (k + 1))
    props(1501000, 90, DEFORM["trunk_floor"], rusty=True)
    # transicion estribo -> trasera
    S("fl4ll", "fl5l")
    S("sl4ll", "fl5l")
    S("fl4ll", "wh0ll")
    S("sl4ll", "wh0ll")

    # resistencias (beamDeform) calibradas con crashtest.py: choque frontal y trasero contra muro,
    # aplastamiento de puerta (FMVSS 214) y de techo (FMVSS 216). Con 150 kN por viga los pilares
    # hacian el techo ~6 veces mas resistente que el de un coche de 2006 (indeformable al volcar).
    bt.comment("--- pilar A / bisagras ---")
    props(2401000, 115, DEFORM["pillar_A"])
    S("sl0ll", "pa1ll")
    S("pa1ll", "pa2ll")
    S("pa2ll", "pa3ll")
    S("pa3ll", "rf0ll")
    S("fl0ll", "pa1ll")
    S("fl0l", "pa1ll")
    S("pa1ll", "bh2l")
    S("pa2ll", "bh3ll")
    S("pa2ll", "bh2l")
    S("pa1ll", "bh1l")
    S("pa3ll", "bh3ll")
    S("pa3ll", "bh3l")
    S("pa3ll", "rf0l")
    bt.comment("--- pilar B ---")
    props(2401000, 115, DEFORM["pillar_B"])
    S("sl2ll", "pb1ll")
    S("pb1ll", "pb2ll")
    S("pb2ll", "rf2ll")
    S("fl2ll", "pb1ll")
    S("fl2l", "pb1ll")
    S("pb1ll", "fl2")
    S("pb2ll", "rf2l")
    S("pb1ll", "sl1ll")
    S("pb1ll", "sl3ll")
    bt.comment("--- pilar C ---")
    props(2401000, 115, DEFORM["pillar_C"])
    S("sl4ll", "pc1ll")
    S("pc1ll", "pc2ll")
    S("pc2ll", "rf4ll")
    S("fl4ll", "pc1ll")
    S("fl4l", "pc1ll")
    S("pc1ll", "wh0ll")
    S("pc1ll", "wh1ll")
    S("pc2ll", "rf4l")
    S("pc2ll", "pq1ll")
    S("pc1ll", "pq1ll")
    bt.comment("--- aleta trasera / pilar D ---")
    props(2401000, 115, DEFORM["quarter"])
    S("pq1ll", "pd2ll")
    S("pq1ll", "pd1ll")
    S("pq1ll", "wh1ll")
    S("pd1ll", "pd2ll")
    S("pd2ll", "rf5ll")
    S("pd2ll", "rf4ll")
    S("pq1ll", "rf4ll")
    S("pd1ll", "pe1ll")
    S("pd2ll", "pe1ll")
    S("pe1ll", "pe0ll")
    S("pd1ll", "pe0ll")
    S("pd1ll", "wh2ll")
    S("pd1ll", "wh1ll")
    S("wh2ll", "pe0ll")
    S("wh0ll", "wh1ll")
    S("wh1ll", "wh2ll")
    S("wh0ll", "wh2ll")
    S("wh0ll", "rr1l")
    S("wh1ll", "rr2l")
    S("wh2ll", "rr2l")
    S("wh2ll", "rr3l")
    S("pe0ll", "rr3l")
    S("pe1ll", "re1l")
    S("pe0ll", "re1l")
    S("wh1ll", "fl5l")
    S("wh0ll", "fl4l")
    S("wh2ll", "fl6l")

    bt.comment("--- techo ---")
    props(1401000, 80, DEFORM["roof"])
    bt.sym_chain(["rf%dl" % k for k in range(6)])
    bt.chain(["rf%d" % k for k in range(6)])
    for k in range(6):
        bt.chain(["rf%dll" % k, "rf%dl" % k, "rf%d" % k, "rf%dr" % k, "rf%drr" % k])
    for k in range(5):
        S("rf%dll" % k, "rf%dl" % (k + 1))
        S("rf%dl" % k, "rf%dll" % (k + 1))
        S("rf%dl" % k, "rf%d" % (k + 1))
        S("rf%d" % k, "rf%dl" % (k + 1))
    bt.comment("arco de techo reforzado (largueros laterales)")
    props(2001000, 105, DEFORM["roof_rail"])
    bt.sym_chain(["rf0ll", "rf1ll", "rf2ll", "rf3ll", "rf4ll", "rf5ll"])

    bt.comment("--- torpedo / caja de aguas ---")
    props(1801000, 100, 90000)
    bt.chain(["bh1l", "bh1", "bh1r"])
    bt.chain(["bh2l", "bh2", "bh2r"])
    bt.chain(["bh3ll", "bh3l", "bh3", "bh3r", "bh3rr"])
    S("bh1l", "bh2l")
    S("bh2l", "bh3l")
    bt.beam("bh1", "bh2")
    bt.beam("bh2", "bh3")
    S("bh1l", "bh2")
    S("bh1", "bh2l")
    S("bh2l", "bh3")
    S("bh2", "bh3l")
    S("bh2l", "bh3ll")
    S("bh1l", "fl0l")
    S("bh1", "fl0")
    S("bh1l", "fl0")
    S("bh1", "fl0l")
    S("bh1l", "fl0ll")
    S("bh3l", "rf0l")
    bt.beam("bh3", "rf0")
    S("bh3ll", "rf0ll")
    bt.comment("--- largueros delanteros (zona de deformacion programada) ---")
    props(2001000, 110, DEFORM["front_rail"], limit=1.1)
    for side in ("l",):
        bt.sym_chain(["fr0l", "fr1l", "fr2l", "fr3l"])
        bt.sym_chain(["fu0l", "fu1l", "fu2l", "fu3l"])
        for k in range(4):
            S("fr%dl" % k, "fu%dl" % k)
        for k in range(3):
            S("fr%dl" % k, "fu%dl" % (k + 1))
            S("fu%dl" % k, "fr%dl" % (k + 1))
    bt.comment("union larguero -> suelo/torpedo (mas rigida)")
    props(2601000, 130, 160000)
    S("fr3l", "fl0l")
    S("fr3l", "bh1l")
    S("fu3l", "bh2l")
    S("fu3l", "bh1l")
    S("fr3l", "fl0")
    S("fu3l", "pa1ll")
    S("fr3l", "fl0ll")
    S("fu3l", "fl0l")
    bt.comment("faldones y torretas")
    props(1601000, 90, 60000)
    bt.sym_chain(["ap0l", "ap1l", "ap2l", "pa2ll"])
    S("ap2l", "bh3ll")
    S("ap2l", "pa1ll")
    S("ap0l", "fu0l")
    S("ap0l", "fu1l")
    S("ap1l", "fu1l")
    S("ap1l", "fu2l")
    S("ap2l", "fu2l")
    S("ap2l", "fu3l")
    S("ap1l", "fr1l")
    S("ap0l", "fr0l")
    S("stl", "ap1l")
    S("stl", "ap2l")
    S("stl", "fu2l")
    S("stl", "fu3l")
    S("stl", "fr2l")
    S("stl", "bh2l")
    S("stl", "bh3l")
    S("stl", "bh3ll")
    bt.comment("travesano del radiador")
    props(1201000, 70, 38000)
    bt.chain(["rs1l", "rs1", "rs1r"])
    bt.chain(["rs2l", "rs2", "rs2r"])
    S("rs1l", "rs2l")
    S("rs1l", "rs2")
    S("rs1", "rs2l")
    S("rs1l", "fu0l")
    S("rs1l", "ap0l")
    S("rs2l", "fr0l")
    S("rs2l", "fu0l")
    S("rs1l", "fr0l")
    bt.beam("rs1", "rs2")

    bt.comment("--- trasera: largueros, panel trasero ---")
    props(1801000, 105, DEFORM["rear_rail"], rusty=True)
    bt.sym_chain(["fl3l", "rr1l", "rr2l", "rr3l"])
    S("rr1l", "fl4l")
    S("rr1l", "fl4ll")
    S("rr2l", "fl5l")
    S("rr3l", "fl6l")
    S("rr2l", "fl6l")
    S("rr1l", "fl5l")
    bt.chain(["re1l", "re1", "re1r"])
    S("re1l", "rr3l")
    S("re1l", "fl6l")
    bt.beam("re1", "fl6")
    S("re1", "fl6l")
    S("rr3l", "fl6")

    bt.comment("--- rigidizadores transversales (torsion del habitaculo) ---")
    props(1201000, 65, DEFORM["cabin_brace"])
    bt.beam("pb2ll", "pb2rr")
    bt.beam("pb1ll", "rf2rr")
    bt.beam("pb1rr", "rf2ll")
    bt.beam("pc1ll", "pc1rr")
    bt.beam("pc2ll", "rf4rr")
    bt.beam("pc2rr", "rf4ll")
    bt.beam("pa1ll", "pa1rr")
    bt.beam("pa2ll", "bh3rr")
    bt.beam("pa2rr", "bh3ll")
    bt.beam("pd1ll", "pd1rr")
    bt.beam("wh1ll", "wh1rr")
    bt.beam("pe1ll", "pe1rr")
    bt.beam("stl", "str")
    bt.beam("fu3l", "fu3r")
    bt.end()

    # ============================================================ triangulos
    tt = TriTable(part, group="matrix_body", drag=10)
    out = lambda *v: np.array(v, float)
    from .builder import oriented_quad, tri_facing

    def q(a, b, c, d, outward):
        o = oriented_quad([a, b, c, d], outward)
        tt.quad(*o)

    def qs(a, b, c, d, outward):
        q(a, b, c, d, outward)
        mo = np.array([-outward[0], outward[1], outward[2]])
        q(mirror_name(a), mirror_name(b), mirror_name(c), mirror_name(d), mo)

    def ts(a, b, c, outward):
        tt.tri(*tri_facing(a, b, c, outward))
        mo = np.array([-outward[0], outward[1], outward[2]])
        tt.tri(*tri_facing(mirror_name(a), mirror_name(b), mirror_name(c), mo))

    tt.comment("bajos (hacia abajo)")
    down = out(0, 0, -1)
    for k in range(6):
        qs("fl%dl" % k, "fl%d" % k, "fl%d" % (k + 1), "fl%dl" % (k + 1), down)
    for k in range(4):
        qs("fl%dll" % k, "fl%dl" % k, "fl%dl" % (k + 1), "fl%dll" % (k + 1), down)
    tt.comment("estribos (hacia fuera)")
    for k in range(4):
        qs("fl%dll" % k, "sl%dll" % k, "sl%dll" % (k + 1), "fl%dll" % (k + 1), out(1, 0, -0.2))
    tt.comment("techo (hacia arriba)")
    up = out(0, 0, 1)
    for k in range(5):
        qs("rf%dll" % k, "rf%dl" % k, "rf%dl" % (k + 1), "rf%dll" % (k + 1), up)
        qs("rf%dl" % k, "rf%d" % k, "rf%d" % (k + 1), "rf%dl" % (k + 1), up)
    tt.comment("torpedo (hacia el vano motor)")
    fwd = out(0, -1, 0)
    qs("bh1l", "bh1", "bh2", "bh2l", fwd)
    qs("bh2l", "bh2", "bh3", "bh3l", fwd)
    ts("bh2l", "bh3l", "bh3ll", fwd)
    ts("bh1l", "bh2l", "pa1ll", fwd)
    tt.comment("pilares y aletas traseras (hacia fuera)")
    side = out(1, 0, 0)
    qs("sl0ll", "pa1ll", "pa2ll", "fl0ll", side)
    ts("pa1ll", "pa2ll", "bh3ll", side)
    qs("pc1ll", "pc2ll", "pq1ll", "wh0ll", side)
    qs("pq1ll", "pd2ll", "pd1ll", "wh1ll", side)
    qs("pd1ll", "pd2ll", "pe1ll", "pe0ll", side)
    ts("pc2ll", "rf4ll", "pq1ll", side)
    ts("pq1ll", "rf4ll", "pd2ll", side)
    ts("pd2ll", "rf4ll", "rf5ll", side)
    tt.comment("paso de rueda trasero interior")
    qs("wh0ll", "wh1ll", "rr2l", "rr1l", out(0, 0, -1))
    qs("wh1ll", "wh2ll", "rr3l", "rr2l", out(0, 0, -1))
    tt.comment("panel trasero (hacia atras)")
    back = out(0, 1, 0)
    qs("pe0ll", "pe1ll", "re1l", "rr3l", back)
    qs("re1l", "re1", "fl6", "fl6l", back)
    ts("rr3l", "re1l", "fl6l", back)
    tt.comment("faldones / paso de rueda delantero (hacia el vano)")
    qs("ap0l", "ap1l", "fu1l", "fu0l", out(-1, 0, 0.3))
    qs("ap1l", "ap2l", "fu2l", "fu1l", out(-1, 0, 0.3))
    qs("ap2l", "pa2ll", "fu3l", "fu2l", out(-1, 0, 0.3))
    tt.end()

    return {"floor_rows": floor_rows}


def body_flexbody_groups():
    return ["matrix_body"]
