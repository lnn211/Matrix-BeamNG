"""
Piezas exteriores: paragolpes (con absorbedores), faros, pilotos, calandra,
cristales (parabrisas, laterales, luneta, custodias), retrovisores, molduras
laterales (embellecedores), barras de techo, aleron, limpiaparabrisas,
matriculas y faldillas.
"""
import numpy as np
from . import geometry as G
from .builder import NodeTable, BeamTable, TriTable, P, NODES, mirror_name, oriented_quad
from .jbeamio import Part

FLEX = ["mesh", "[group]:", "nonFlexMaterials"]


def flex(part, rows):
    t = part.table("flexbodies", FLEX)
    t.extend(rows)


def glass_flex(mesh, groups, dgroup, sound=True):
    """Cristal exterior (refleja el entorno) + capa interior <malla>_int (reflejos negros).
    Al romperse, las dos capas pasan al material de cristal roto."""
    extra = {"deformSound": "event:>Destruction>Vehicle>Glass>glassbreaksound4", "deformVolume": 0.6} if sound else {}
    return [{"deformGroup": dgroup, "deformMaterialBase": "matrix_glass", "deformMaterialDamaged": "matrix_glass_dmg"},
            [mesh, groups, [], extra] if extra else [mesh, groups, []],
            {"deformMaterialBase": "matrix_glass_int", "deformMaterialDamaged": "matrix_glass_dmg"},
            [mesh + "_int", groups, []],
            {"deformGroup": ""}]


def glass_beams(bt, pairs, dgroup, strength=2400):
    """Vigas que rompen el cristal. Deben ignorar la flexion normal de la carroceria (asentamiento al
    aparecer, baches, torsion) y romper solo con una deformacion de choque: ~3 cm elasticos antes
    de deformar y un 2 % de deformacion plastica para activar la rotura."""
    bt.comment("vigas de cristal (rotura por deformacion de choque)")
    bt.props(beamSpring=101000, beamDamp=10, beamDeform=3000, beamStrength=max(2 * 3000, strength * 2),
             deformGroup=dgroup, deformationTriggerRatio=0.02, disableMeshBreaking=True)
    for a, b in pairs:
        bt.beam(a, b)
    bt.props(deformGroup="", deformationTriggerRatio="", disableMeshBreaking=False)


# --------------------------------------------------------------------------- paragolpes
def bumper_front():
    part = Part("matrix_bumper_F", "matrix_bumper_F", "Paragolpes delantero", value=210)
    part.slots([
        ["matrix_foglight", "matrix_foglight", "Faros antiniebla"],
        ["matrix_licenseplate_F", "matrix_licenseplate_F", "Matricula delantera"],
        ["matrix_grille", "matrix_grille", "Calandra"],
    ])
    grp = "matrix_bumper_F"
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "nodeMaterial": "|NM_PLASTIC", "frictionCoef": 0.5})
    nt.comment("viga de refuerzo (acero) sobre los absorbedores")
    nt.props(nodeWeight=0.9, nodeMaterial="|NM_METAL")
    nt.node("bfx", P(0, -0.735, 0.46))
    nt.sym("bfx1l", P(0.47, -0.715, 0.46))
    nt.sym("bfx2l", P(0.68, -0.665, 0.46))
    nt.comment("piel plastica")
    nt.props(nodeWeight=0.28, nodeMaterial="|NM_PLASTIC", group=grp)
    rows = {"t": 0.66, "m": 0.47, "b": 0.30}
    xs = [0.0, 0.40, 0.66, 0.80]
    names = {}
    for rk, z in rows.items():
        pts, vs = None, None
        for c, x in enumerate(xs):
            # buscar y de la superficie frontal para (x, z): barrido en y
            y = _front_y(x, z)
            if c == 0:
                n = "bf%s0" % rk
                nt.node(n, P(0, y, z))
                names[(rk, 0, 1)] = names[(rk, 0, -1)] = n
            else:
                n = "bf%s%d" % (rk, c)
                nt.sym(n + "l", P(x, y, z))
                names[(rk, c, 1)] = n + "l"
                names[(rk, c, -1)] = n + "r"
    nt.comment("aletas laterales del paragolpes (hasta el paso de rueda)")
    for rk, z in (("t", 0.62), ("b", 0.34)):
        p = G.side_point_z(-0.40, z, 1)
        nt.sym("bfs%sl" % rk, p)
    nt.end()

    def row(rk):
        return [names[(rk, 3, -1)], names[(rk, 2, -1)], names[(rk, 1, -1)], names[(rk, 0, 1)],
                names[(rk, 1, 1)], names[(rk, 2, 1)], names[(rk, 3, 1)]]

    bt = BeamTable(part)
    bt.comment("viga de refuerzo")
    bt.props(beamSpring=2001000, beamDamp=120, beamDeform=45000, beamStrength="FLT_MAX", deformLimitExpansion=1.1)
    bt.chain(["bfx2r", "bfx1r", "bfx", "bfx1l", "bfx2l"])
    bt.comment("absorbedores (crash-box) sobre las puntas de los largueros")
    bt.props(beamSpring=1501000, beamDamp=100, beamDeform=32000, beamStrength=120000, breakGroup="bumper_F_mount")
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(L("bfx1l"), L("fr0l"))
        bt.beam(L("bfx1l"), L("fu0l"))
        bt.beam(L("bfx2l"), L("fr0l"))
        bt.beam(L("bfx2l"), L("fu0l"))
        bt.beam("bfx", L("fr0l"))
        bt.beam(L("bfx1l"), L("rs2l"))
    bt.props(breakGroup="")
    bt.comment("piel")
    bt.props(beamSpring=181000, beamDamp=25, beamDeform=4500, beamStrength=14000, deformLimitExpansion=1.3)
    for rk in ("t", "m", "b"):
        bt.chain(row(rk))
    for c in range(7):
        bt.chain([row("t")[c], row("m")[c], row("b")[c]])
    for a, b in (("t", "m"), ("m", "b")):
        A, B = row(a), row(b)
        for c in range(6):
            bt.beam(A[c], B[c + 1])
            bt.beam(A[c + 1], B[c])
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(L("bfstl"), names[("t", 3, sd)])
        bt.beam(L("bfsbl"), names[("b", 3, sd)])
        bt.beam(L("bfstl"), L("bfsbl"))
        bt.beam(L("bfstl"), names[("m", 3, sd)])
        bt.beam(L("bfsbl"), names[("m", 3, sd)])
    bt.comment("anclajes de la piel (clips) a la viga, aletas y travesano")
    bt.props(beamSpring=201000, beamDamp=30, beamDeform=5000, beamStrength=5500, breakGroup="bumper_F_skin")
    for c in range(7):
        sd = 1 if c >= 3 else -1
        b = ["bfx2r", "bfx1r", "bfx1r", "bfx", "bfx1l", "bfx1l", "bfx2l"][c]
        bt.beam(row("m")[c], b)
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(names[("t", 1, sd)], L("rs1l"))
        bt.beam(L("bfstl"), L("ap0l"))
        bt.beam(L("bfsbl"), L("fr0l"))
        bt.beam(names[("b", 1, sd)], L("rs2l"))
    bt.beam(names[("t", 0, 1)], "rs1")
    # clips de los extremos al borde delantero de las aletas (opcionales: la aleta se puede quitar)
    bt.props(optional=True)
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        fe = "fe%s" % ("l" if sd == 1 else "r")
        bt.beam(L("bfstl"), fe + "01")
        bt.beam(L("bfstl"), fe + "00")
        bt.beam(L("bfsbl"), fe + "b0")
    bt.props(optional=False, breakGroup="")
    bt.comment("apoyos piel -> viga (solo compresion)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=301000, beamDamp=30, beamDeform=9000, beamStrength=50000)
    for c, b in zip(range(7), ["bfx2r", "bfx2r", "bfx1r", "bfx", "bfx1l", "bfx2l", "bfx2l"]):
        bt.beam(row("t")[c], b)
        bt.beam(row("b")[c], b)
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1)
    bt.end()

    tt = TriTable(part, group=grp, drag=14, ground="plastic")
    for a, b in (("t", "m"), ("m", "b")):
        A, B = row(a), row(b)
        for c in range(6):
            o = oriented_quad([A[c], A[c + 1], B[c + 1], B[c]], np.array([0, -1.0, 0]))
            tt.quad(*o)
    tt.end()
    flex(part, [["matrix_bumper_F", [grp], []]])
    return part


def _front_y(x, z):
    """y (hacia delante) de la superficie frontal para un punto (x, z) del frontal."""
    best = None
    for y in np.linspace(-0.778, -0.30, 97):
        pts, vs = G.section(y, sub=8)
        # x maximo de la seccion a la altura z
        xs = [p[0] for p, v in zip(pts, vs) if abs(p[1] - z) < 0.03 and v < 6.5]
        if xs and max(xs) >= x:
            return y
    return -0.40


def bumper_rear():
    part = Part("matrix_bumper_R", "matrix_bumper_R", "Paragolpes trasero", value=190)
    part.slots([["matrix_rearfog", "matrix_rearfog", "Antiniebla trasero"],
                ["matrix_towhitch", "", "Enganche de remolque"]])
    grp = "matrix_bumper_R"
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "nodeMaterial": "|NM_PLASTIC", "frictionCoef": 0.5})
    nt.props(nodeWeight=0.9, nodeMaterial="|NM_METAL")
    nt.node("brx", P(0, 3.205, 0.46))
    nt.sym("brx1l", P(0.47, 3.19, 0.46))
    nt.sym("brx2l", P(0.70, 3.15, 0.46))
    nt.props(nodeWeight=0.26, nodeMaterial="|NM_PLASTIC")
    rows = {"t": 0.62, "m": 0.47, "b": 0.31}
    xs = [0.0, 0.40, 0.66, 0.80]
    names = {}
    for rk, z in rows.items():
        for c, x in enumerate(xs):
            y = _rear_y(x, z)
            if c == 0:
                n = "br%s0" % rk
                nt.node(n, P(0, y, z))
                names[(rk, 0, 1)] = names[(rk, 0, -1)] = n
            else:
                n = "br%s%d" % (rk, c)
                nt.sym(n + "l", P(x, y, z))
                names[(rk, c, 1)] = n + "l"
                names[(rk, c, -1)] = n + "r"
    for rk, z in (("t", 0.60), ("b", 0.34)):
        nt.sym("brs%sl" % rk, G.side_point_z(2.96, z, 1))
    nt.end()

    def row(rk):
        return [names[(rk, 3, -1)], names[(rk, 2, -1)], names[(rk, 1, -1)], names[(rk, 0, 1)],
                names[(rk, 1, 1)], names[(rk, 2, 1)], names[(rk, 3, 1)]]

    bt = BeamTable(part)
    bt.props(beamSpring=1801000, beamDamp=110, beamDeform=40000, beamStrength="FLT_MAX", deformLimitExpansion=1.1)
    bt.chain(["brx2r", "brx1r", "brx", "brx1l", "brx2l"])
    bt.props(beamSpring=1401000, beamDamp=100, beamDeform=30000, beamStrength=110000, breakGroup="bumper_R_mount")
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(L("brx1l"), L("rr3l"))
        bt.beam(L("brx2l"), L("rr3l"))
        bt.beam(L("brx2l"), L("pe0ll"))
        bt.beam(L("brx1l"), L("re1l"))
        bt.beam("brx", L("rr3l"))
    bt.props(breakGroup="")
    bt.props(beamSpring=171000, beamDamp=25, beamDeform=4200, beamStrength=13000, deformLimitExpansion=1.3)
    for rk in ("t", "m", "b"):
        bt.chain(row(rk))
    for c in range(7):
        bt.chain([row("t")[c], row("m")[c], row("b")[c]])
    for a, b in (("t", "m"), ("m", "b")):
        A, B = row(a), row(b)
        for c in range(6):
            bt.beam(A[c], B[c + 1])
            bt.beam(A[c + 1], B[c])
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(L("brstl"), names[("t", 3, sd)])
        bt.beam(L("brsbl"), names[("b", 3, sd)])
        bt.beam(L("brstl"), L("brsbl"))
        bt.beam(L("brstl"), names[("m", 3, sd)])
    bt.props(beamSpring=191000, beamDamp=30, beamDeform=5000, beamStrength=5200, breakGroup="bumper_R_skin")
    for c, b in zip(range(7), ["brx2r", "brx1r", "brx1r", "brx", "brx1l", "brx1l", "brx2l"]):
        bt.beam(row("m")[c], b)
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(names[("t", 1, sd)], L("re1l"))
        bt.beam(L("brstl"), L("pd1ll"))
        bt.beam(L("brsbl"), L("pe0ll"))
        bt.beam(names[("t", 3, sd)], L("pe1ll"))
    bt.props(breakGroup="")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=301000, beamDamp=30, beamDeform=9000, beamStrength=50000)
    for c, b in zip(range(7), ["brx2r", "brx2r", "brx1r", "brx", "brx1l", "brx2l", "brx2l"]):
        bt.beam(row("t")[c], b)
        bt.beam(row("b")[c], b)
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1)
    bt.end()
    tt = TriTable(part, group=grp, drag=14, ground="plastic")
    for a, b in (("t", "m"), ("m", "b")):
        A, B = row(a), row(b)
        for c in range(6):
            o = oriented_quad([A[c], A[c + 1], B[c + 1], B[c]], np.array([0, 1.0, 0]))
            tt.quad(*o)
    tt.end()
    flex(part, [["matrix_bumper_R", [grp], []]])
    return part


def _rear_y(x, z):
    for y in np.linspace(3.247, 2.90, 70):
        pts, vs = G.section(y, sub=8)
        xs = [p[0] for p, v in zip(pts, vs) if abs(p[1] - z) < 0.03 and v < 6.5]
        if xs and max(xs) >= x:
            return y
    return 2.95


# --------------------------------------------------------------------------- luces
def headlight(side):
    s = 1 if side == "L" else -1
    lo = side.lower()
    grp = "matrix_headlight_%s" % side
    part = Part("matrix_headlight_%s" % side, "matrix_headlight_%s" % side,
                "Faro delantero %s (H4)" % ("izquierdo" if side == "L" else "derecho"), value=120)
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "nodeMaterial": "|NM_PLASTIC"})
    nt.props(nodeWeight=0.65)
    a = G.point(-0.69, 5.35, s)
    b = G.point(-0.45, 5.45, s)
    c = G.point(-0.58, 4.95, s)
    d = np.array(b)
    d[0] -= s * 0.10
    d[2] -= 0.02
    for n, p in (("hl1", a), ("hl2", b), ("hl3", c), ("hl4", d)):
        nt.node(n + lo, p)
    nt.end()
    L = (lambda n: n if side == "L" else mirror_name(n))
    bt = BeamTable(part)
    bt.props(beamSpring=601000, beamDamp=50, beamDeform=7000, beamStrength="FLT_MAX")
    names = ["hl1" + lo, "hl2" + lo, "hl3" + lo, "hl4" + lo]
    for i in range(4):
        for j in range(i + 1, 4):
            bt.beam(names[i], names[j])
    bt.props(beamSpring=401000, beamDamp=40, beamDeform=4000, beamStrength=5000, breakGroup="headlight_%s" % side)
    bt.beam(names[0], L("rs1l"))
    bt.beam(names[0], L("ap0l"))
    bt.beam(names[1], L("ap0l"))
    bt.beam(names[1], L("ap1l"))
    bt.beam(names[2], L("fu0l"))
    bt.beam(names[3], L("rs1l"))
    bt.beam(names[3], L("fu0l"))
    bt.beam(names[2], L("ap0l"))
    bt.props(breakGroup="")
    glass_beams(bt, [(names[0], names[2]), (names[1], names[2])], "headlightglass_%s_break" % side, strength=3500)
    bt.end()
    dg = "headlightglass_%s_break" % side
    flex(part, [
        ["matrix_headlight_%s" % side, [grp], []],
        {"deformGroup": dg, "deformMaterialBase": "matrix_headlight_lens", "deformMaterialDamaged": "matrix_glass_dmg"},
        ["matrix_headlightlens_%s" % side, [grp], [], {"deformSound": "event:>Destruction>Vehicle>Glass>glassbreaksound4", "deformVolume": 0.5}],
        {"deformGroup": ""},
    ])
    # luces reales (props SPOTLIGHT) y testigo de posicion
    p = part.table("props", ["func", "mesh", "idRef:", "idX:", "idY:", "baseRotation", "rotation", "translation", "min", "max", "offset", "multiplier"])
    p.append({"lightInnerAngle": 0, "lightOuterAngle": 110, "lightColor": {"r": 255, "g": 245, "b": 210, "a": 255},
              "lightCastShadows": True, "flareName": "vehicleHeadLightFlare",
              "cookieName": "art/special/BNG_light_cookie_headlight.dds", "texSize": 256, "shadowSoftness": 0.5})
    ref, ix, iy = names[0], names[1], names[2]
    # orientacion en coordenadas del coche (no del triangulo de nodos, que es simetrico y cambia de
    # quiralidad entre lados): el haz sale por el eje +Y del prop; z=180 lo gira hacia delante y
    # x negativo lo inclina hacia el suelo. Ver docs/MODELADO_3D.md
    p.append(["lowbeam", "SPOTLIGHT", ref, ix, iy, {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0},
              0, 0, 0, 1, {"baseTranslationGlobal": {"x": float(s * 0.62), "y": -0.62, "z": 0.80},
                           "baseRotationGlobal": {"x": -1.5, "y": 0, "z": 180},
                           "lightRange": 55, "lightIntensityCd": 1100, "lightOuterAngle": 95, "flareScale": 0.06, "deformGroup": dg}])
    p.append(["highbeam", "SPOTLIGHT", ref, ix, iy, {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0},
              0, 0, 0, 1, {"baseTranslationGlobal": {"x": float(s * 0.62), "y": -0.62, "z": 0.80},
                           "baseRotationGlobal": {"x": 0, "y": 0, "z": 180},
                           "lightRange": 110, "lightIntensityCd": 3200, "lightOuterAngle": 60, "flareScale": 0.09, "deformGroup": dg}])
    p.append({"lightCastShadows": False, "cookieName": "", "texSize": 128})
    return part


def taillight(side):
    s = 1 if side == "L" else -1
    lo = side.lower()
    grp = "matrix_taillight_%s" % side
    part = Part("matrix_taillight_%s" % side, "matrix_taillight_%s" % side,
                "Piloto trasero %s" % ("izquierdo" if side == "L" else "derecho"), value=90)
    nt = NodeTable(part, {"group": grp, "selfCollision": True, "nodeMaterial": "|NM_PLASTIC"})
    nt.props(nodeWeight=0.3)
    a = G.point(2.98, 5.85, s)
    b = G.point(3.12, 4.85, s)
    c = np.array(b)
    c[0] -= s * 0.12
    # cuarto nodo (esquina superior interior): sin el, los tres nodos vistos desde arriba
    # quedan casi alineados y BeamNG no puede anclar la malla (VY node not found)
    d = np.array(a)
    d[0] -= s * 0.12
    for n, pp in (("tl1", a), ("tl2", b), ("tl3", c), ("tl4", d)):
        nt.node(n + lo, pp)
    nt.end()
    L = (lambda n: n if side == "L" else mirror_name(n))
    names = ["tl1" + lo, "tl2" + lo, "tl3" + lo, "tl4" + lo]
    bt = BeamTable(part)
    bt.props(beamSpring=401000, beamDamp=40, beamDeform=5000, beamStrength="FLT_MAX")
    bt.chain([names[0], names[1], names[2], names[3], names[0]])
    bt.beam(names[0], names[2])
    bt.beam(names[1], names[3])
    bt.props(beamSpring=301000, beamDamp=30, beamDeform=3500, beamStrength=4500, breakGroup="taillight_%s" % side)
    bt.beam(names[0], L("pd2ll"))
    bt.beam(names[0], L("rf5ll"))
    bt.beam(names[1], L("pe1ll"))
    bt.beam(names[1], L("pd1ll"))
    bt.beam(names[2], L("pe1ll"))
    bt.beam(names[2], L("pd2ll"))
    bt.beam(names[3], L("pd2ll"))
    bt.beam(names[3], L("rf5ll"))
    bt.props(breakGroup="")
    glass_beams(bt, [(names[0], names[1])], "taillightglass_%s_break" % side, strength=3000)
    bt.end()
    dg = "taillightglass_%s_break" % side
    flex(part, [
        {"deformGroup": dg, "deformMaterialBase": "matrix_taillight", "deformMaterialDamaged": "matrix_glass_dmg"},
        ["matrix_taillight_%s" % side, [grp], []],
        {"deformGroup": ""},
    ])
    p = part.table("props", ["func", "mesh", "idRef:", "idX:", "idY:", "baseRotation", "rotation", "translation", "min", "max", "offset", "multiplier"])
    p.append({"lightInnerAngle": 30, "lightOuterAngle": 150, "lightCastShadows": False, "flareName": "vehicleBrakeLightFlare", "texSize": 64})
    for func, col, rng, cd in (("brakelights", {"r": 255, "g": 20, "b": 10, "a": 255}, 8, 300),
                               ("reverse", {"r": 255, "g": 255, "b": 240, "a": 255}, 9, 260),
                               ("signal_%s" % ("L" if side == "L" else "R"), {"r": 255, "g": 120, "b": 0, "a": 255}, 6, 200)):
        p.append([func, "SPOTLIGHT", names[0], names[1], names[2], {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0},
                  {"x": 0, "y": 0, "z": 0}, 0, 0, 0, 1,
                  {"baseTranslationGlobal": {"x": float(s * 0.74), "y": 3.13, "z": 0.92},
                   "baseRotationGlobal": {"x": -8, "y": 0, "z": 0}, "lightRange": rng,
                   "lightIntensityCd": cd, "lightColor": col, "flareScale": 0.03, "deformGroup": dg}])
    return part


def glowmap_section():
    """Mapa de materiales emisivos (comun a todo el vehiculo, en la pieza principal)."""
    lf = "matrix_lights"
    return {
        "matrix_headlight_lowbeam": {"simpleFunction": {"lowbeam": 0.49, "highbeam": 1}, "off": "matrix_headlight_reflector",
                                     "on": "matrix_headlight_reflector_on", "on_intense": "matrix_headlight_reflector_on_intense"},
        "matrix_parklight": {"simpleFunction": {"lowhighbeam": 0.49, "parkingLights": 0.49}, "off": "matrix_headlight_reflector",
                             "on": "matrix_headlight_reflector_on"},
        "matrix_signal_F_L": {"simpleFunction": {"signal_L": 0.49}, "off": "matrix_signal_amber", "on": "matrix_signal_amber_on"},
        "matrix_signal_F_R": {"simpleFunction": {"signal_R": 0.49}, "off": "matrix_signal_amber", "on": "matrix_signal_amber_on"},
        "matrix_taillight_L_m": {"simpleFunction": {"lowhighbeam": 0.49, "brake": 1}, "off": "matrix_taillight",
                                 "on": "matrix_taillight_on", "on_intense": "matrix_taillight_on_intense"},
        "matrix_taillight_R_m": {"simpleFunction": {"lowhighbeam": 0.49, "brake": 1}, "off": "matrix_taillight",
                                 "on": "matrix_taillight_on", "on_intense": "matrix_taillight_on_intense"},
        "matrix_reverse_m": {"simpleFunction": {"reverse": 0.49}, "off": "matrix_reverse", "on": "matrix_reverse_on"},
        "matrix_signal_R_L": {"simpleFunction": {"signal_L": 0.49}, "off": "matrix_signal_amber", "on": "matrix_signal_amber_on"},
        "matrix_signal_R_R": {"simpleFunction": {"signal_R": 0.49}, "off": "matrix_signal_amber", "on": "matrix_signal_amber_on"},
        "matrix_chmsl": {"simpleFunction": {"brake": 100}, "off": "matrix_taillight", "on": "matrix_taillight_on_intense"},
        "matrix_foglight_m": {"simpleFunction": {"fog": 1}, "off": "matrix_headlight_reflector", "on": "matrix_headlight_reflector_on"},
        "matrix_rearfog_m": {"simpleFunction": {"fog": 1}, "off": "matrix_taillight", "on": "matrix_taillight_on_intense"},
        "matrix_gauges_face": {"simpleFunction": {"lowhighbeam": 0.6, "ignitionLevel": 0.1}, "off": "matrix_gauges", "on": "matrix_gauges_on"},
        "matrix_tell_signal_L": {"simpleFunction": "signal_L", "off": "matrix_invis", "on": "matrix_telltale_green"},
        "matrix_tell_signal_R": {"simpleFunction": "signal_R", "off": "matrix_invis", "on": "matrix_telltale_green"},
        "matrix_tell_highbeam": {"simpleFunction": "highbeam", "off": "matrix_invis", "on": "matrix_telltale_blue"},
        "matrix_tell_checkengine": {"simpleFunction": {"checkengine": 1, "matrix_cel": 1}, "off": "matrix_invis", "on": "matrix_telltale_amber"},
        "matrix_tell_oil": {"simpleFunction": {"oil": 1, "matrix_oilwarn": 1}, "off": "matrix_invis", "on": "matrix_telltale_red"},
        "matrix_tell_battery": {"simpleFunction": "battery", "off": "matrix_invis", "on": "matrix_telltale_red"},
        "matrix_tell_parkingbrake": {"simpleFunction": "parkingbrake", "off": "matrix_invis", "on": "matrix_telltale_red"},
        "matrix_tell_abs": {"simpleFunction": "abs", "off": "matrix_invis", "on": "matrix_telltale_amber"},
        "matrix_tell_lowfuel": {"simpleFunction": "lowfuel", "off": "matrix_invis", "on": "matrix_telltale_amber"},
        "matrix_tell_glowplug": {"simpleFunction": "matrix_glowplug", "off": "matrix_invis", "on": "matrix_telltale_amber"},
        "matrix_tell_hazard": {"simpleFunction": "hazard", "off": "matrix_invis", "on": "matrix_telltale_red"},
    }


# --------------------------------------------------------------------------- cristales
def windshield():
    part = Part("matrix_windshield", "matrix_windshield", "Parabrisas laminado", value=280)
    part.slots([["matrix_wipers_F", "matrix_wipers_F", "Limpiaparabrisas delanteros"]])
    bt = BeamTable(part)
    pairs = [("bh3", "rf0"), ("bh3l", "rf0l"), ("bh3r", "rf0r"), ("bh3l", "rf0"), ("bh3r", "rf0"),
             ("bh3ll", "pa3ll"), ("bh3rr", "pa3rr"), ("pa3ll", "rf0l"), ("pa3rr", "rf0r"), ("bh3", "rf0l"), ("bh3", "rf0r")]
    glass_beams(bt, pairs, "windshield_break", strength=6000)
    bt.end()
    tt = TriTable(part, group="matrix_windshield", drag=10, ground="glass")
    up = np.array([0, -0.6, 1.0])
    for quad in (["bh3", "bh3l", "rf0l", "rf0"], ["bh3l", "bh3ll", "pa3ll", "rf0l"], ["pa3ll", "rf0ll", "rf0l", "rf0l"]):
        if len(set(quad)) == 4:
            o = oriented_quad(quad, up)
            tt.quad(*o)
            m = [mirror_name(n) for n in quad]
            o = oriented_quad(m, up)
            tt.quad(*o)
    tt.end()
    flex(part, glass_flex("matrix_windshield", ["matrix_body"], "windshield_break"))
    return part


def door_glass(code):
    side = code[1]
    lo = code.lower()
    part = Part("matrix_doorglass_%s" % code, "matrix_doorglass_%s" % code, "Cristal de puerta", value=60)
    bt = BeamTable(part)
    pairs = [("d%sw0" % lo, "d%s21" % lo), ("d%sw1" % lo, "d%s22" % lo), ("d%sw2" % lo, "d%s21" % lo), ("d%sw1" % lo, "d%s20" % lo)]
    glass_beams(bt, pairs, "doorglass_%s_break" % code, strength=3000)
    bt.end()
    flex(part, glass_flex("matrix_doorglass_%s" % code, ["matrix_door_%s" % code], "doorglass_%s_break" % code))
    return part


def quarter_glass():
    part = Part("matrix_quarterglass", "matrix_quarterglass", "Cristales de custodia", value=80)
    bt = BeamTable(part)
    pairs = [("pc2ll", "rf5ll"), ("pd2ll", "rf4ll"), ("pc2rr", "rf5rr"), ("pd2rr", "rf4rr")]
    glass_beams(bt, pairs, "quarterglass_break", strength=3000)
    bt.end()
    flex(part, glass_flex("matrix_quarterglass_L", ["matrix_body"], "quarterglass_break") +
         glass_flex("matrix_quarterglass_R", ["matrix_body"], "quarterglass_break", sound=False))
    return part


def tailgate_glass():
    part = Part("matrix_tailgateglass", "matrix_tailgateglass", "Luneta termica", value=150)
    bt = BeamTable(part)
    pairs = [("tg0", "tg1"), ("tg01l", "tg11l"), ("tg01r", "tg11r"), ("tg02l", "tg1"), ("tg02r", "tg1")]
    glass_beams(bt, pairs, "rearglass_break", strength=3500)
    bt.end()
    flex(part, glass_flex("matrix_tailgateglass", ["matrix_tailgate"], "rearglass_break"))
    return part


# --------------------------------------------------------------------------- pequenas piezas
def mirror(side):
    s = 1 if side == "L" else -1
    lo = side.lower()
    code = "F" + side
    part = Part("matrix_mirror_%s" % side, "matrix_mirror_%s" % side,
                "Retrovisor %s (electrico, color carroceria)" % ("izquierdo" if side == "L" else "derecho"), value=75)
    grp = "matrix_mirror_%s" % side
    nt = NodeTable(part, {"group": grp, "selfCollision": False, "nodeMaterial": "|NM_PLASTIC", "collision": True})
    nt.props(nodeWeight=0.45)
    base = G.side_point_z(0.62, 1.03, s)
    tip = base + np.array([s * 0.20, 0.04, 0.03])
    top = base + np.array([s * 0.12, 0.05, 0.12])
    nt.node("mr1" + lo, base)
    nt.node("mr2" + lo, tip)
    nt.node("mr3" + lo, top)
    nt.end()
    bt = BeamTable(part)
    n = ["mr1" + lo, "mr2" + lo, "mr3" + lo]
    bt.props(beamSpring=301000, beamDamp=25, beamDeform=4000, beamStrength="FLT_MAX")
    bt.chain(n + [n[0]])
    bt.props(beamSpring=201000, beamDamp=20, beamDeform=2000, beamStrength=2800, breakGroup="mirror_%s" % side)
    dl = "d" + code.lower()
    bt.beam(n[0], dl + "20")
    bt.beam(n[0], dl + "w0")
    bt.beam(n[1], dl + "20")
    bt.beam(n[2], dl + "w0")
    bt.beam(n[0], dl + "10")
    bt.beam(n[2], dl + "20")
    bt.props(breakGroup="")
    bt.end()
    flex(part, [["matrix_mirror_%s" % side, [grp], []],
                {"deformGroup": "mirrorglass_%s_break" % side, "deformMaterialBase": "matrix_mirrorglass",
                 "deformMaterialDamaged": "matrix_glass_dmg"},
                ["matrix_mirrorglass_%s" % side, [grp], []],
                {"deformGroup": ""}])
    return part


def simple_flex_part(name, slot, title, mesh, groups, value=20, extra=None):
    part = Part(name, slot, title, value=value)
    flex(part, [[mesh, groups, []]])
    if extra:
        extra(part)
    return part


def all_parts():
    parts = [bumper_front(), bumper_rear(), headlight("L"), headlight("R"), taillight("L"), taillight("R"),
             windshield(), quarter_glass(), tailgate_glass(), mirror("L"), mirror("R")]
    for code in ("FL", "FR", "RL", "RR"):
        parts.append(door_glass(code))
        parts.append(simple_flex_part("matrix_molding_%s" % code, "matrix_molding_%s" % code,
                                      "Moldura lateral negra (embellecedor)", "matrix_molding_%s" % code,
                                      ["matrix_door_%s" % code], 25))
        parts.append(simple_flex_part("matrix_doorpanel_%s" % code, "matrix_doorpanel_%s" % code,
                                      "Guarnecido interior de puerta", "matrix_doorpanel_%s" % code,
                                      ["matrix_door_%s" % code], 60))
    parts.append(simple_flex_part("matrix_grille", "matrix_grille", "Calandra (rejilla con logotipo)", "matrix_grille",
                                  ["matrix_bumper_F", "matrix_body"], 60))
    parts.append(simple_flex_part("matrix_foglight", "matrix_foglight", "Faros antiniebla redondos", "matrix_foglights",
                                  ["matrix_bumper_F"], 90))
    parts.append(simple_flex_part("matrix_rearfog", "matrix_rearfog", "Antiniebla trasero", "matrix_rearfog",
                                  ["matrix_bumper_R"], 25))
    parts.append(simple_flex_part("matrix_licenseplate_F", "matrix_licenseplate_F", "Matricula delantera (UE)",
                                  "matrix_plate_F", ["matrix_bumper_F"], 10))
    parts.append(simple_flex_part("matrix_licenseplate_R", "matrix_licenseplate_R", "Matricula trasera (UE)",
                                  "matrix_plate_R", ["matrix_tailgate"], 10))
    parts.append(simple_flex_part("matrix_spoiler", "matrix_spoiler", "Aleron de techo (serie)", "matrix_spoiler",
                                  ["matrix_tailgate"], 80))
    parts.append(simple_flex_part("matrix_wiper_R", "matrix_wiper_R", "Limpia luneta", "matrix_wiper_R",
                                  ["matrix_tailgate"], 35))
    parts.append(simple_flex_part("matrix_wipers_F", "matrix_wipers_F", "Limpiaparabrisas", "matrix_wipers_F",
                                  ["matrix_body"], 45))
    parts.append(simple_flex_part("matrix_roofrails", "matrix_roofrails", "Barras de techo longitudinales (GLS)",
                                  "matrix_roofrails", ["matrix_body"], 120))
    parts.append(simple_flex_part("matrix_mudflaps", "matrix_mudflaps", "Faldillas guardabarros",
                                  "matrix_mudflaps", ["matrix_body", "matrix_bumper_R"], 30))
    return parts
