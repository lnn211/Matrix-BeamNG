"""
Interior del Matrix (FC 2005-2008): salpicadero con el cuadro de instrumentos en
posicion central sobre el salpicadero y testigos tras el volante, consola central
con mandos de climatizacion, asientos delanteros y banqueta trasera corredera
60/40, guarnecidos, moqueta y techo. Acabados GL y GLS con sus tapicerias.

Las agujas, el volante y los pedales son `props` animados con electrics.
"""
import numpy as np
from .builder import NodeTable, BeamTable, TriTable, P, mirror_name
from .jbeamio import Part

FLEX = ["mesh", "[group]:", "nonFlexMaterials"]
PROPS = ["func", "mesh", "idRef:", "idX:", "idY:", "baseRotation", "rotation", "translation", "min", "max", "offset", "multiplier"]

# puntos clave (vehiculo con volante a la izquierda: conductor en +X)
DRIVER_X = 0.365
WHEEL_CENTER = P(DRIVER_X, 0.86, 0.93)        # centro del volante
COLUMN_DIR = np.array([0.0, 0.906, 0.423])    # eje de la columna (hacia el conductor)
GAUGE_POD = P(0.0, 0.49, 1.10)                # centro del cuadro central
GAUGE_NORMAL = np.array([0.0, 0.94, 0.34])
SPEEDO_C = P(0.0, 0.492, 1.105)
TACHO_C = P(0.105, 0.485, 1.095)
FUELTEMP_C = P(-0.105, 0.485, 1.095)
# ejes de giro de los pedales colgantes (la malla cuelga hacia abajo desde el origen)
PEDALS = {"throttle": P(0.25, 0.42, 0.64), "brake": P(0.36, 0.40, 0.67), "clutch": P(0.48, 0.40, 0.67)}
HANDBRAKE = P(0.0, 1.20, 0.47)                 # eje de la palanca del freno de mano
EYE_DRIVER = P(DRIVER_X, 1.55, 1.27)
# nodos de referencia de los props: siempre de la carroceria (existen aunque se quite el interior)
REF_GAUGES = ("bh3", "bh3l", "bh2")
REF_PEDALS = ("bh2l", "bh2", "bh1l")
REF_CONSOLE = ("fl1", "fl1l", "bh2")


def tacho_prop(diesel):
    """Aguja del cuentavueltas: escala 0-6000 (diesel) u 0-8000 rpm (gasolina), barrido 240 grados."""
    full = 6000 if diesel else 8000
    k = 240.0 / full
    return ["rpmTacho", "matrix_needle_tacho", REF_GAUGES[0], REF_GAUGES[1], REF_GAUGES[2], {"x": 0, "y": 0, "z": 0},
            {"x": 0, "y": -round(k, 4), "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, full + 500, -full / 2, 1,
            {"baseTranslationGlobal": _d(TACHO_C), "baseRotationGlobal": {"x": 20, "y": 0, "z": 0}}]


def dash_part():
    p = Part("matrix_dash", "matrix_dash", "Salpicadero con instrumentacion central", value=500)
    nt = NodeTable(p, {"group": "matrix_dash", "nodeMaterial": "|NM_PLASTIC", "selfCollision": False})
    nt.props(nodeWeight=2.6)
    nt.node("dsh1", P(0, 0.72, 0.84))
    nt.sym("dsh1l", P(0.40, 0.76, 0.86))
    nt.node("dsh2", P(0, 0.47, 1.04))
    nt.sym("dsh2l", P(0.56, 0.52, 1.00))
    nt.end()
    bt = BeamTable(p)
    bt.props(beamSpring=1201000, beamDamp=100, beamDeform=25000, beamStrength="FLT_MAX")
    bt.chain(["dsh1r", "dsh1", "dsh1l"])
    bt.chain(["dsh2r", "dsh2", "dsh2l"])
    bt.sym("dsh1l", "dsh2l")
    bt.beam("dsh1", "dsh2")
    bt.sym("dsh1l", "dsh2")
    bt.sym("dsh1", "dsh2l")
    bt.comment("traviesa del salpicadero -> pilares A, torpedo y tunel")
    bt.props(beamSpring=1501000, beamDamp=120, beamDeform=40000, beamStrength=90000, breakGroup="dash")
    for n in ("pa1ll", "pa2ll", "bh2l", "bh3l", "bh3ll"):
        bt.sym("dsh1l", n) if n in ("pa1ll", "bh2l") else bt.sym("dsh2l", n)
    bt.sym("dsh1l", "pa2ll")
    bt.beam("dsh1", "fl1")
    bt.beam("dsh1", "bh2")
    bt.beam("dsh2", "bh3")
    bt.sym("dsh1", "fl1l")
    bt.props(breakGroup="")
    bt.end()
    p.table("flexbodies", FLEX).extend([
        ["matrix_dashboard", ["matrix_dash", "matrix_body"], []],
        ["matrix_gaugepod", ["matrix_dash"], []],
        ["matrix_gauges", ["matrix_dash"], []],
        ["matrix_telltales", ["matrix_dash"], []],
        ["matrix_centerconsole", ["matrix_dash", "matrix_body"], []],
        ["matrix_steeringcolumn", ["matrix_dash"], []],
    ])
    pr = p.table("props", PROPS)
    gr = REF_GAUGES
    # velocimetro 0-180 km/h barrido 240 grados; el cuentavueltas va en la pieza del motor
    # (escala distinta diesel/gasolina). Agujas modeladas en el plano XZ (cara hacia +Y,
    # giran alrededor de su eje Y local); inclinacion del cuadro 20 grados hacia arriba.
    tilt = {"x": 20, "y": 0, "z": 0}
    pr.append(["wheelspeed", "matrix_needle_speedo", gr[0], gr[1], gr[2], {"x": 0, "y": 0, "z": 0},
               {"x": 0, "y": -4.8, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 55, -25, 1,
               {"baseTranslationGlobal": _d(SPEEDO_C), "baseRotationGlobal": tilt}])
    pr.append(["fuel", "matrix_needle_fuel", gr[0], gr[1], gr[2], {"x": 0, "y": 0, "z": 0},
               {"x": 0, "y": -90, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, -0.5, 1,
               {"baseTranslationGlobal": _d(FUELTEMP_C + P(0, 0, 0.012)), "baseRotationGlobal": tilt}])
    pr.append(["watertemp", "matrix_needle_temp", gr[0], gr[1], gr[2], {"x": 0, "y": 0, "z": 0},
               {"x": 0, "y": 1.125, "z": 0}, {"x": 0, "y": 0, "z": 0}, 40, 140, -90, 1,
               {"baseTranslationGlobal": _d(FUELTEMP_C - P(0, 0, 0.012)), "baseRotationGlobal": tilt}])
    rc = REF_CONSOLE
    pr.append(["parkingbrake", "matrix_handbrake", rc[0], rc[1], rc[2], {"x": 0, "y": 0, "z": 0},
               {"x": 24, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, 0, 1,
               {"baseTranslationGlobal": _d(HANDBRAKE)}])
    return p


def _d(v):
    return {"x": round(float(v[0]), 4), "y": round(float(v[1]), 4), "z": round(float(v[2]), 4)}


def steeringwheel_parts():
    out = []
    for name, title, mesh, val in (("matrix_steeringwheel", "Volante de 4 radios con airbag (serie)", "matrix_steeringwheel", 220),
                                   ("matrix_steeringwheel_leather", "Volante forrado en piel (GLS)", "matrix_steeringwheel_leather", 320)):
        p = Part(name, "matrix_steeringwheel", title, value=val)
        pr = p.table("props", PROPS)
        pr.append(["steering", mesh, "dsh1l", "dsh1", "dsh2l", {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": -1, "z": 0},
                   {"x": 0, "y": 0, "z": 0}, -1000, 1000, 0, 1,
                   {"baseTranslationGlobal": _d(WHEEL_CENTER), "baseRotationGlobal": {"x": 25, "y": 0, "z": 0},
                    "breakGroup": "steeringwheel"}])
        out.append(p)
    return out


def pedals_part():
    p = Part("matrix_pedals", "matrix_pedals", "Pedales", value=60)
    pr = p.table("props", PROPS)
    for func, pos in PEDALS.items():
        if func == "clutch":
            continue
        pr.append([func, "matrix_pedal_%s" % func, REF_PEDALS[0], REF_PEDALS[1], REF_PEDALS[2], {"x": 0, "y": 0, "z": 0},
                   {"x": -18, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, 0, 1,
                   {"baseTranslationGlobal": _d(pos)}])
    return p


def seat_parts():
    out = []
    for side in ("L", "R"):
        s = 1 if side == "L" else -1
        lo = side.lower()
        for name, title, mesh, val in (("matrix_seat_F%s" % side, "Asiento delantero (tela)", "matrix_seat_F%s" % side, 260),):
            p = Part(name, "matrix_seat_F%s" % side, title, value=val)
            nt = NodeTable(p, {"group": "matrix_seat_F%s" % side, "nodeMaterial": "|NM_PLASTIC", "selfCollision": False,
                               "collision": False})
            nt.props(nodeWeight=2.9)
            x0 = s * DRIVER_X
            for k, (y, z) in enumerate(((1.18, 0.42), (1.58, 0.40), (1.70, 1.02))):
                nt.node("sf%s%d" % (lo, k), P(x0 + s * 0.20, y, z))
                nt.node("sf%s%di" % (lo, k), P(x0 - s * 0.20, y, z))
            nt.end()
            L = (lambda n: n if side == "L" else mirror_name(n))
            bt = BeamTable(p)
            bt.props(beamSpring=801000, beamDamp=60, beamDeform=15000, beamStrength="FLT_MAX")
            names = ["sf%s%d" % (lo, k) for k in range(3)] + ["sf%s%di" % (lo, k) for k in range(3)]
            for i in range(6):
                for j in range(i + 1, 6):
                    bt.beam(names[i], names[j])
            bt.comment("guias y anclajes al suelo")
            bt.props(beamSpring=1201000, beamDamp=90, beamDeform=30000, beamStrength=60000, breakGroup="seat_F%s" % side)
            for n in names[:2] + names[3:5]:
                bt.beam(n, L("fl1l"))
                bt.beam(n, L("fl2l"))
            bt.beam(names[0], L("fl1ll"))
            bt.beam(names[1], L("fl2ll"))
            bt.beam(names[3], "fl1")
            bt.beam(names[4], "fl2")
            bt.props(breakGroup="")
            bt.end()
            p.table("flexbodies", FLEX).append([mesh, ["matrix_seat_F%s" % side], []])
            out.append(p)
    p = Part("matrix_seat_R", "matrix_seat_R", "Banqueta trasera corredera y abatible 60/40", value=420)
    nt = NodeTable(p, {"group": "matrix_seat_R", "nodeMaterial": "|NM_PLASTIC", "selfCollision": False, "collision": False})
    nt.props(nodeWeight=3.4)
    for k, (y, z) in enumerate(((2.02, 0.48), (2.40, 0.47), (2.52, 1.05))):
        nt.node("sr%d" % k, P(0, y, z))
        nt.sym("sr%dl" % k, P(0.58, y, z))
    nt.end()
    bt = BeamTable(p)
    bt.props(beamSpring=801000, beamDamp=60, beamDeform=15000, beamStrength="FLT_MAX")
    for k in range(3):
        bt.chain(["sr%dr" % k, "sr%d" % k, "sr%dl" % k])
    for c in ("r", "", "l"):
        bt.chain(["sr0" + c, "sr1" + c, "sr2" + c])
    for k in range(2):
        bt.sym("sr%dl" % k, "sr%d" % (k + 1))
        bt.sym("sr%d" % k, "sr%dl" % (k + 1))
    bt.props(beamSpring=1201000, beamDamp=90, beamDeform=30000, beamStrength=60000, breakGroup="seat_R")
    for k, f in ((0, 3), (1, 4)):
        bt.sym("sr%dl" % k, "fl%dl" % f)
        bt.beam("sr%d" % k, "fl%d" % f)
        bt.sym("sr%dl" % k, "fl%dll" % f)
    bt.sym("sr2l", "pc1ll")
    bt.props(breakGroup="")
    bt.end()
    p.table("flexbodies", FLEX).append(["matrix_seat_R", ["matrix_seat_R"], []])
    out.append(p)
    return out


def interior_parts():
    out = []
    trims = {
        "gls": ("Interior GLS (tapiceria de tela gris/azul, consola plata)", "matrix_fabric_gls", "matrix_trim_silver", 900),
        "gl": ("Interior GL (tapiceria de tela gris, consola negra)", "matrix_fabric_gl", "matrix_interior_dark", 600),
    }
    for key, (title, fabric, center, val) in trims.items():
        p = Part("matrix_interior_%s" % key, "matrix_interior", title, value=val)
        p.slots([
            ["matrix_dash", "matrix_dash", "Salpicadero", {"coreSlot": True}],
            ["matrix_steeringwheel", "matrix_steeringwheel" + ("_leather" if key == "gls" else ""), "Volante"],
            ["matrix_pedals", "matrix_pedals", "Pedales", {"coreSlot": True}],
            ["matrix_seat_FL", "matrix_seat_FL", "Asiento del conductor"],
            ["matrix_seat_FR", "matrix_seat_FR", "Asiento del acompanante"],
            ["matrix_seat_R", "matrix_seat_R", "Banqueta trasera"],
            ["matrix_cargocover", "matrix_cargocover", "Cubreequipajes"],
        ])
        ov = [["matrix_fabric", fabric], ["matrix_trim_center", center]]
        p.table("flexbodies", FLEX).extend([
            {"materialOverride": ov},
            ["matrix_carpet", ["matrix_body"], []],
            ["matrix_headliner", ["matrix_body"], []],
            ["matrix_pillartrim", ["matrix_body"], []],
            ["matrix_rearviewmirror", ["matrix_body"], []],
            ["matrix_sunvisors", ["matrix_body"], []],
            ["matrix_trunktrim", ["matrix_body"], []],
            {"materialOverride": []},
        ])
        out.append(p)
    cc = Part("matrix_cargocover", "matrix_cargocover", "Bandeja / cubreequipajes enrollable", value=60)
    cc.table("flexbodies", FLEX).append(["matrix_cargocover", ["matrix_body"], []])
    out.append(cc)
    out.append(dash_part())
    out.extend(steeringwheel_parts())
    out.append(pedals_part())
    out.extend(seat_parts())
    return out


def cameras_internal():
    rows = [["type", "x", "y", "z", "fov", "id1:", "id2:", "id3:", "id4:", "id5:", "id6:"],
            {"nodeWeight": 1.3}, {"selfCollision": False}, {"collision": False},
            {"beamSpring": 46000, "beamDamp": 435},
            ["hood", 0.0, 0.05, 1.17, 64, "bh3", "bh3l", "bh3r", "rf0", "bh2l", "bh2r", {"beamDeform": 5001000, "beamStrength": "FLT_MAX"}],
            {"beamSpring": 3500, "beamDamp": 110},
            ["dash", round(float(EYE_DRIVER[0]), 3), round(float(EYE_DRIVER[1]), 3), round(float(EYE_DRIVER[2]), 3), 68,
             "fl2l", "fl1l", "pb2ll", "pa2ll", "rf1l", "fl2", {"beamDeform": 5001000, "beamStrength": "FLT_MAX"}],
            {"selfCollision": False}, {"collision": True}]
    return rows
