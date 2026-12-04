"""
Suspensiones, direccion, frenos y datos de rueda.

Delantera: McPherson real (el amortiguador es un rail solidario a la mangueta y la
copela superior es un `slidenode` que desliza por el, tal y como recomienda la
documentacion oficial para McPherson), trapecio inferior en L sobre subchasis,
barra estabilizadora (torsionbar) con bieletas, direccion de cremallera con
bieletas `hydros` (3,15 vueltas, giro interior 40 grados).
Trasera: "dual link" de puntal: dos bieletas transversales + brazo longitudinal +
puntal McPherson, barra estabilizadora.

Cotas: ver spec.py (vias 1485 mm, avance 2 grados 47', salida 12 grados 12',
radio de pivotamiento -1,4 mm, caida trasera -1 grado).
"""
import math
import numpy as np
from . import spec
from . import condition as C
from .builder import NodeTable, BeamTable, TriTable, P, NODES, mirror_name, mirror_pos
from .jbeamio import Part, Comment

E = C.expr
HALF_TRACK = spec.TRACK_F / 2.0
WZ = 0.285            # centro de rueda (altura estatica)
YR = spec.WHEELBASE

# --------------------------------------------------------------------------- geometria
FRONT = {
    "fw1l": P(HALF_TRACK - 0.07, 0.0, WZ),     # eje rueda interior
    "fw1ll": P(HALF_TRACK + 0.07, 0.0, WZ),    # eje rueda exterior
    "fh1l": P(0.705, 0.000, 0.150),            # rotula inferior (radio pivot. -1,4 mm)
    "fh3l": P(0.655, 0.135, 0.265),            # brazo de direccion (cremallera detras del eje)
    "fh4l": P(0.665, 0.085, 0.395),            # pinza de freno (nodeArm)
    "fs1l": P(0.557, 0.033, 0.830),            # copela superior (slidenode)
}
_ax = FRONT["fs1l"] - FRONT["fh1l"]
STRUT_AXIS_F = _ax / np.linalg.norm(_ax)
FRONT["fh2l"] = FRONT["fh1l"] + STRUT_AXIS_F * (0.32 / STRUT_AXIS_F[2])   # abrazadera del amortiguador
FRONT["fs2l"] = FRONT["fh1l"] + STRUT_AXIS_F * 0.86                        # extremo superior del rail
FRONT.update({
    "fa1l": P(0.360, -0.215, 0.190),   # pivote delantero del trapecio (subchasis)
    "fa2l": P(0.385, 0.225, 0.205),    # pivote trasero (silentblock vertical)
    "fx1l": P(0.290, 0.150, 0.285),    # extremo de la cremallera
    "fb1l": P(0.400, 0.255, 0.255),    # estabilizadora: apoyo en subchasis
    "fb2l": P(0.590, 0.040, 0.300),    # estabilizadora: extremo de palanca
})

REAR = {
    "rw1l": P(HALF_TRACK - 0.07, YR, WZ),
    "rw1ll": P(HALF_TRACK + 0.07, YR, WZ),
    "rh1l": P(0.710, YR, 0.160),            # base de mangueta
    "rh3l": P(0.700, YR - 0.150, 0.250),    # anclaje del brazo longitudinal
    "rh4l": P(0.690, YR + 0.100, 0.380),    # pinza / plato de freno (nodeArm)
    "rh5l": P(0.705, YR + 0.120, 0.170),    # bieleta trasera (exterior)
    "rh6l": P(0.705, YR - 0.120, 0.170),    # bieleta delantera (exterior)
    "rq1l": P(0.630, YR + 0.020, 0.790),    # copela superior trasera (slidenode)
}
_ax = REAR["rq1l"] - REAR["rh1l"]
STRUT_AXIS_R = _ax / np.linalg.norm(_ax)
REAR["rh2l"] = REAR["rh1l"] + STRUT_AXIS_R * (0.31 / STRUT_AXIS_R[2])
REAR["rq2l"] = REAR["rh1l"] + STRUT_AXIS_R * 0.82
REAR.update({
    "rx1l": P(0.280, YR - 0.120, 0.215),    # bieleta delantera (interior, travesano)
    "rx2l": P(0.280, YR + 0.120, 0.225),    # bieleta trasera (interior)
    "rt1l": P(0.660, 2.050, 0.280),         # soporte del brazo longitudinal (carroceria)
    "rb1l": P(0.380, YR + 0.190, 0.250),    # estabilizadora trasera: apoyo
    "rb2l": P(0.620, YR + 0.200, 0.230),    # estabilizadora trasera: palanca
})


def steering_factor():
    """Factor de la bieleta (hydro) para girar la rueda interior 40 grados (kinematica simple)."""
    fh1 = FRONT["fh1l"]
    axis = STRUT_AXIS_F
    arm = FRONT["fh3l"]
    rack = FRONT["fx1l"]
    L0 = np.linalg.norm(arm - rack)

    def rot(p, deg):
        th = math.radians(deg)
        v = p - fh1
        k = axis
        return fh1 + v * math.cos(th) + np.cross(k, v) * math.sin(th) + k * np.dot(k, v) * (1 - math.cos(th))
    # rueda izquierda girando a la izquierda (+Z) = rueda interior en giro a izquierdas
    l_in = np.linalg.norm(rot(arm, spec.STEERING["inner_wheel_lock_deg"]) - rack)
    l_out = np.linalg.norm(rot(arm, -spec.STEERING["outer_wheel_lock_deg"]) - rack)
    return (abs(l_in - L0) + abs(l_out - L0)) / 2 / L0, L0


def corner_loads(curb, front_share, unsprung_f=37.0, unsprung_r=30.0):
    g = 9.81
    fa = curb * front_share
    ra = curb - fa
    sf = (fa / 2 - unsprung_f) * g
    sr = (ra / 2 - unsprung_r) * g
    return sf, sr


# --------------------------------------------------------------------------- delantera
def suspension_front():
    part = Part("matrix_suspension_F", "matrix_suspension_F", "Suspension delantera McPherson", value=900)
    part.slots([
        ["matrix_brake_F", "matrix_brake_F_vented", "Frenos delanteros"],
        ["matrix_wheel_F", "matrix_wheel_15_alloy_F", "Llantas delanteras"],
        ["matrix_wheeldata_F", "matrix_wheeldata_F", "Bujes delanteros", {"coreSlot": True}],
        ["matrix_spring_F", "matrix_spring_F_diesel", "Muelles delanteros"],
        ["matrix_shock_F", "matrix_shock_F", "Amortiguadores delanteros"],
        ["matrix_swaybar_F", "matrix_swaybar_F", "Barra estabilizadora delantera"],
        ["matrix_steering", "matrix_steering_hydraulic", "Direccion"],
    ])
    part.variables([
        ["$toe_F", "range", "", "Alineacion", 0.0, -0.01, 0.01, "Convergencia delantera",
         "Ajuste de bieletas (+ = convergencia). Serie: 0 +/- 2'", {"subCategory": "Delantera", "minDis": -100, "maxDis": 100}],
    ])
    nt = NodeTable(part, {"group": "matrix_suspension_F", "nodeMaterial": "|NM_METAL", "selfCollision": False})
    nt.comment("subchasis delantero (travesano) y pivotes de trapecios")
    nt.props(nodeWeight=4.2, group="matrix_subframe_F")
    nt.sym("fa1l", FRONT["fa1l"])
    nt.sym("fa2l", FRONT["fa2l"])
    nt.node("fsf1", P(0, -0.20, 0.205))
    nt.node("fsf2", P(0, 0.235, 0.215))
    nt.props(nodeWeight=2.4)
    nt.sym("fx1l", FRONT["fx1l"])
    nt.props(nodeWeight=1.2, group="matrix_swaybar_F")
    nt.sym("fb1l", FRONT["fb1l"])
    nt.comment("manguetas, bujes y pinzas")
    for sd, tag in ((1, "l"), (-1, "r")):
        g = "matrix_hub_F" + tag.upper()
        M = (lambda n: n if sd == 1 else mirror_name(n))
        Pm = (lambda p: p if sd == 1 else mirror_pos(p))
        nt.props(group=g)
        # ~15 kg por rueda entre mangueta, buje, pinza y cuerpo del amortiguador, repartidos
        # sin nodos demasiado ligeros (estabilidad a 2000 Hz)
        nt.node(M("fh1l"), Pm(FRONT["fh1l"]), nodeWeight=2.0)
        nt.node(M("fh2l"), Pm(FRONT["fh2l"]), nodeWeight=2.6)
        nt.node(M("fh3l"), Pm(FRONT["fh3l"]), nodeWeight=1.8)
        nt.node(M("fh4l"), Pm(FRONT["fh4l"]), nodeWeight=2.3)
        nt.node(M("fs2l"), Pm(FRONT["fs2l"]), nodeWeight=1.8, collision=False)
        nt.props(group=[g, "wheelhub_F" + tag.upper()])
        # nodos del eje (buje, rodamiento y disco, ~8 kg reales): reciben las 32 vigas del buje de
        # la rueda que genera BeamNG; con 3 kg el modo eje-llanta quedaba al limite (S=1,98)
        nt.node(M("fw1l"), Pm(FRONT["fw1l"]), nodeWeight=4.0)
        nt.node(M("fw1ll"), Pm(FRONT["fw1ll"]), nodeWeight=4.0)
        nt.props(group="matrix_strut_F" + tag.upper())
        # copela: rodamiento, taco y asiento superior del muelle (~3 kg)
        nt.node(M("fs1l"), Pm(FRONT["fs1l"]), nodeWeight=3.0, collision=False)
    nt.end()

    hb = C.h("bushing")
    bt = BeamTable(part)
    # Resistencias calibradas con dynamics.load_case (cargas en el centro de la rueda, monocasco
    # fijo): cada componente cede con la carga de rueda indicada en su comentario. Antes todo era
    # FLT_MAX o de 55-90 kN y la suspension no se doblaba ni en choques fuertes.
    bt.comment("mangueta (fundicion): cede con ~54 kN laterales, se rompe con ~110 kN")
    bt.props(beamSpring=2001000, beamDamp=120, beamDeform=55000, beamStrength=110000)
    hub = ["fh1l", "fh2l", "fh3l", "fh4l", "fw1l", "fw1ll"]
    for sd in (1, -1):
        hs = hub if sd == 1 else [mirror_name(n) for n in hub]
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                bt.beam(hs[i], hs[j])
    bt.comment("tubo de la columna McPherson sobre la mangueta: se dobla con ~27 kN verticales o ~30 kN"
               " laterales/longitudinales (bache muy fuerte, bordillo), se parte con ~70 kN")
    bt.props(beamDeform=20000, beamStrength=50000)
    for sd in (1, -1):
        hs = hub if sd == 1 else [mirror_name(n) for n in hub]
        for n in hs:
            bt.beam(n, "fs2l" if sd == 1 else "fs2r")
    bt.comment("subchasis (chapa estampada): cede con ~45 kN en la rueda")
    bt.props(beamSpring=2501000, beamDamp=150, beamDeform=25000, beamStrength="FLT_MAX")
    bt.chain(["fa1r", "fsf1", "fa1l"])
    bt.chain(["fa2r", "fsf2", "fa2l"])
    bt.sym("fa1l", "fa2l")
    bt.sym("fa1l", "fsf2")
    bt.sym("fa2l", "fsf1")
    bt.beam("fsf1", "fsf2")
    bt.sym("fx1l", "fa2l")
    bt.sym("fx1l", "fsf2")
    bt.sym("fx1l", "fa1l")
    bt.beam("fx1l", "fx1r")
    bt.sym("fb1l", "fa2l")
    bt.sym("fb1l", "fsf2")
    bt.sym("fb1l", "fx1l")
    bt.comment("anclajes del subchasis a los largueros (tornillos): ceden con ~36 kN, se arrancan con ~80 kN")
    bt.props(beamSpring=2001000, beamDamp=150, beamDeform=16000, beamStrength=36000, breakGroup="subframe_F")
    for n in ("fr1l", "fr2l", "fu1l"):
        bt.sym("fa1l", n)
    for n in ("fr3l", "fl0l", "fr2l", "bh1l"):
        bt.sym("fa2l", n)
    bt.beam("fsf1", "fr1l")
    bt.beam("fsf1", "fr1r")
    bt.beam("fsf2", "fl0")
    bt.props(breakGroup="")
    bt.comment("trapecio inferior (rigidez de los silentblocks segun su estado)")
    # trapecio de chapa: se dobla con ~16 kN longitudinales (golpe frontal en la rueda) o ~30 kN
    # laterales; la rotula se separa con ~41 kN longitudinales
    bt.props(beamSpring=E("2501000*(0.35+0.65*%s)" % hb), beamDamp=E("220*(0.5+0.5*%s)" % hb),
             beamDeform=16000, beamStrength=40000, breakGroup="")
    bt.sym("fh1l", "fa1l")
    bt.sym("fh1l", "fa2l")
    bt.comment("copela superior (taco de goma) -> torreta del monocasco")
    # copela: cede con ~29 kN verticales en la rueda (aterrizaje muy duro), se arranca con ~67 kN
    bt.props(beamSpring=E("1201000*(0.5+0.5*%s)" % hb), beamDamp=120, beamDeform=14000, beamStrength=32000,
             breakGroup="strutmount_F")
    for n in ("stl", "ap2l", "fu3l", "ap1l", "bh3ll"):
        bt.sym("fs1l", n)
    bt.props(breakGroup="")
    bt.comment("limitadores de giro (topes de direccion en la cremallera)")
    bt.props(beamType="|SUPPORT", beamLongBound=2.0, beamSpring=1001000, beamDamp=100, beamDeform=30000,
             beamStrength=80000, beamPrecompression=0.66)
    bt.sym("fh4l", "fx1l")
    bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1, beamPrecompression=1)
    bt.end()

    rails = part.dict("rails")
    rails["strut_FL"] = {"links:": ["fh2l", "fs2l"], "broken:": [], "looped": False, "capped": True}
    rails["strut_FR"] = {"links:": ["fh2r", "fs2r"], "broken:": [], "looped": False, "capped": True}
    sl = part.table("slidenodes", ["id:", "railName", "attached", "fixToRail", "tolerance", "spring", "strength", "capStrength"])
    sl.append(["fs1l", "strut_FL", True, True, 0.0, 3001000, "FLT_MAX", 350000])
    sl.append(["fs1r", "strut_FR", True, True, 0.0, 3001000, "FLT_MAX", 350000])

    tt = TriTable(part, group="matrix_suspension_F", drag=0)
    tt.props(triangleType="NONCOLLIDABLE")
    tt.sym_tri("fa1l", "fa2l", "fh1l")
    tt.end()

    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
        ["matrix_subframe_F", ["matrix_subframe_F"], []],
        ["matrix_arm_FL", ["matrix_subframe_F", "matrix_hub_FL"], []],
        ["matrix_arm_FR", ["matrix_subframe_F", "matrix_hub_FR"], []],
        ["matrix_knuckle_FL", ["matrix_hub_FL"], []],
        ["matrix_knuckle_FR", ["matrix_hub_FR"], []],
        ["matrix_strutbody_FL", ["matrix_hub_FL"], []],
        ["matrix_strutbody_FR", ["matrix_hub_FR"], []],
        ["matrix_steeringrack", ["matrix_subframe_F"], []],
    ])
    return part


def steering_parts():
    fac, L0 = steering_factor()
    hs = C.h("steering")
    parts = []
    for name, title, assist, val in (
            ("matrix_steering_hydraulic", "Direccion asistida hidraulica (serie)", 1.0, 450),
            ("matrix_steering_manual", "Direccion sin asistencia", 0.0, 250)):
        part = Part(name, "matrix_steering", title, value=val)
        hy = part.table("hydros", ["id1:", "id2:"])
        hy.append({"beamPrecompression": 1.0, "beamType": "|NORMAL", "beamLongBound": 1, "beamShortBound": 1})
        # bieleta (varilla de ~15 mm): se dobla con ~12 kN de fuerza en la bieleta (~1,5 kNm de par de
        # giro en la rueda al golpear un bordillo con el borde del neumatico) y se rompe con ~30 kN
        hy.append({"beamSpring": E("4001000*(0.45+0.55*%s)" % hs), "beamDamp": 100, "beamDeform": 12000, "beamStrength": 30000})
        lock = spec.STEERING["turns_lock_to_lock"] * 360.0 / 2.0
        rate = 1.6 if assist else 1.1
        hy.append(["fh3l", "fx1l", {"factor": round(fac, 4), "steeringWheelLock": round(lock, 1), "inRate": rate,
                                    "outRate": rate, "precompressionRange": "$=$toe_F"}])
        hy.append(["fh3r", "fx1r", {"factor": round(-fac, 4), "steeringWheelLock": round(lock, 1), "inRate": rate,
                                    "outRate": rate, "precompressionRange": "$=$toe_F"}])
        hy.append({"beamPrecompression": 1.0, "beamType": "|NORMAL", "beamLongBound": 1, "beamShortBound": 1})
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
            ["matrix_tierod_FL", ["matrix_hub_FL", "matrix_subframe_F"], []],
            ["matrix_tierod_FR", ["matrix_hub_FR", "matrix_subframe_F"], []],
        ])
        part.set("input", {"FFBcoef": "$=$ffbstrength*%s" % (14 if assist else 26)})
        parts.append(part)
    return parts


def spring_parts_front(load_f_diesel, load_f_petrol):
    hs = C.h("spring")
    out = []
    defs = [
        ("matrix_spring_F_diesel", "Muelles delanteros de serie (motor diesel)", 26000, load_f_diesel, 0.0, 120),
        ("matrix_spring_F_petrol", "Muelles delanteros de serie (motor gasolina)", 23500, load_f_petrol, 0.0, 120),
        ("matrix_spring_F_sport", "Muelles deportivos -30 mm", 36000, load_f_diesel, -0.030, 220),
        ("matrix_spring_F_hd", "Muelles reforzados (carga / remolque)", 31000, load_f_diesel, 0.012, 180),
    ]
    for name, title, k, load, dz, val in defs:
        part = Part(name, "matrix_spring_F", title, value=val)
        part.variables([
            ["$spring_F", "range", "N/m", "Suspension", k, int(k * 0.6), int(k * 1.8), "Dureza muelle delantero",
             "Rigidez del muelle (N/m)", {"stepDis": 500, "subCategory": "Delantera"}],
            ["$springheight_F", "range", "+m", "Suspension", dz, -0.06, 0.04, "Altura delantera",
             "Variacion de altura de la carroceria", {"stepDis": 0.001, "subCategory": "Delantera"}],
        ])
        bt = BeamTable(part)
        bt.props(beamSpring=E("$spring_F*(0.97+0.03*%s)" % hs), beamDamp=60, beamDeform="FLT_MAX",
                 beamStrength="FLT_MAX", beamPrecompressionTime=0.5)
        pre = "%.5f/$spring_F + $springheight_F - (1-%s)*0.016" % (load, hs)
        bt.beam("fh2l", "fs1l", precompressionRange=E(pre), name="spring_FL")
        bt.beam("fh2r", "fs1r", precompressionRange=E(pre), name="spring_FR")
        bt.props(beamPrecompressionTime="")
        bt.end()
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
            ["matrix_spring_FL", ["matrix_hub_FL", "matrix_strut_FL", "matrix_body"], []],
            ["matrix_spring_FR", ["matrix_hub_FR", "matrix_strut_FR", "matrix_body"], []],
        ])
        out.append(part)
    return out


def shock_parts(axle, bump, rebound, bump_fast, reb_fast, travel_bump, travel_reb):
    """Amortiguadores (de serie, deportivos y reforzados) para un eje."""
    comp = "shock_F" if axle == "F" else "shock_R"
    hsk = C.h(comp)
    a, b = ("fh2l", "fs1l") if axle == "F" else ("rh2l", "rq1l")
    out = []
    for suffix, title, mult, val in (("", "de serie (gas, Hyundai OEM)", 1.0, 160), ("_sport", "deportivos (gas, mas firmes)", 1.45, 320),
                                     ("_hd", "reforzados (uso con carga)", 1.2, 240)):
        name = "matrix_shock_%s%s" % (axle, suffix)
        part = Part(name, "matrix_shock_%s" % axle, "Amortiguadores %s %s" % ("delanteros" if axle == "F" else "traseros", title), value=val)
        part.variables([
            ["$damp_bump_%s" % axle, "range", "N/m/s", "Suspension", round(bump * mult), 300, 6000,
             "Amortiguacion compresion", "Coeficiente de compresion (lento)", {"stepDis": 10, "subCategory": "Delantera" if axle == "F" else "Trasera"}],
            ["$damp_rebound_%s" % axle, "range", "N/m/s", "Suspension", round(rebound * mult), 500, 12000,
             "Amortiguacion extension", "Coeficiente de extension (lento)", {"stepDis": 10, "subCategory": "Delantera" if axle == "F" else "Trasera"}],
        ])
        bt = BeamTable(part)
        bt.comment("amortiguador (valores del manual de taller a 0,3 m/s, escalados por su estado)")
        bt.props(beamType="|BOUNDED", beamLongBound=1.0, beamShortBound=1.0, beamSpring=0,
                 beamDamp=E("$damp_bump_%s*(0.35+0.65*%s)" % (axle, hsk)),
                 beamLimitSpring=0, beamLimitDamp=0, beamDeform=16000, beamStrength=90000)
        dr = E("$damp_rebound_%s*(0.15+0.85*%s)" % (axle, hsk))
        row = {"beamDampRebound": dr, "beamDampVelocitySplit": 0.32,
               "beamDampFast": E("%s*$damp_bump_%s/%s*(0.35+0.65*%s)" % (bump_fast, axle, bump, hsk)),
               "beamDampReboundFast": E("%s*$damp_rebound_%s/%s*(0.15+0.85*%s)" % (reb_fast, axle, rebound, hsk)),
               "dampCutoffHz": 500}
        bt.beam(a, b, name="shock_%sL" % axle, **row)
        bt.beam(mirror_name(a), mirror_name(b), name="shock_%sR" % axle, **row)
        bt.comment("tope de compresion (goma progresiva) y limitador de extension")
        bt.props(beamDamp=0, beamLimitSpring=E("85000*%s" % mult), beamLimitDamp=1500, beamDeform=60000, beamStrength=200000)
        for x, y in ((a, b), (mirror_name(a), mirror_name(b))):
            bt.beam(x, y, shortBoundRange=travel_bump, longBoundRange=travel_reb, boundZone=0.012,
                    beamLimitDampRebound=1500, dampCutoffHz=250)
        bt.props(beamType="|NORMAL", beamLongBound=1, beamShortBound=1, beamLimitSpring="", beamLimitDamp="")
        bt.end()
        side_meshes = [["matrix_strutrod_%sL" % axle, ["matrix_strut_%sL" % axle, "matrix_body"], []],
                       ["matrix_strutrod_%sR" % axle, ["matrix_strut_%sR" % axle, "matrix_body"], []]]
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend(side_meshes)
        out.append(part)
    return out


def swaybar_parts(axle):
    out = []
    if axle == "F":
        lever, axis1, axis2, lever2, link = "fh1l", "fb1l", "fb1r", "fh1r", None
        defs = [("matrix_swaybar_F", "Barra estabilizadora delantera 22 mm (serie)", 2400, 120),
                ("matrix_swaybar_F_sport", "Barra estabilizadora delantera 25 mm (deportiva)", 3900, 220)]
    else:
        lever, axis1, axis2, lever2, link = "rh5l", "rb1l", "rb1r", "rh5r", None
        defs = [("matrix_swaybar_R", "Barra estabilizadora trasera 16 mm (serie)", 950, 90),
                ("matrix_swaybar_R_sport", "Barra estabilizadora trasera 19 mm (deportiva)", 1700, 180)]
    hb = C.h("bushing")
    for name, title, k, val in defs:
        part = Part(name, "matrix_swaybar_%s" % axle, title, value=val)
        part.variables([["$swaybar_%s" % axle, "range", "Nm/rad", "Suspension", k, 0, int(k * 2.5),
                         "Rigidez estabilizadora", "Rigidez a torsion de la barra",
                         {"stepDis": 50, "subCategory": "Delantera" if axle == "F" else "Trasera"}]])
        tb = part.table("torsionbars", ["id1:", "id2:", "id3:", "id4:"])
        tb.append({"spring": E("$swaybar_%s*(0.7+0.3*%s)" % (axle, hb)), "damp": 8, "deform": 9000, "strength": 30000})
        tb.append([lever, axis1, axis2, lever2])
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).append(
            ["matrix_swaybar_%s" % axle, ["matrix_swaybar_%s" % axle, "matrix_subframe_%s" % axle], []])
        out.append(part)
    none = Part("matrix_swaybar_%s_none" % axle, "matrix_swaybar_%s" % axle, "Sin barra estabilizadora", value=0)
    out.append(none)
    return out


# --------------------------------------------------------------------------- frenos
def brake_parts():
    hbk = C.h("brakes")
    out = []
    common_vars = [["$brakestrength", "range", "", "Frenos", 1, 0.6, 1.2, "Fuerza de frenado",
                    "Multiplicador de la presion de frenado", {"minDis": 60, "maxDis": 120}]]

    def brake(name, axle, title, torque, park, diam, mass, btype, vent, val, pad="basic"):
        part = Part(name, "matrix_brake_%s" % axle, title, value=val)
        if axle == "F":
            part.variables(common_vars)
        pw = part.table("pressureWheels", ["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"])
        pw.append({"brakeTorque": E("$brakestrength*%d*(0.72+0.28*%s)" % (torque, hbk))})
        pw.append({"parkingTorque": park})
        pw.append({"brakeSpring": 140})
        pw.append({"enableBrakeThermals": True})
        pw.append({"brakeDiameter": diam})
        pw.append({"brakeMass": mass})
        pw.append({"brakeType": btype})
        pw.append({"rotorMaterial": "steel"})
        pw.append({"brakeVentingCoef": vent})
        pw.append({"padMaterial": pad})
        pw.append({"squealCoefNatural": 0.0, "squealCoefLowSpeed": E("0.15*(1-%s)" % hbk)})
        pw.append({"squealCoefGlazing": E("0.6+0.8*(1-%s)" % hbk)})
        meshes = {"F": [["matrix_brakedisc_FL", ["wheel_FL"], []], ["matrix_brakedisc_FR", ["wheel_FR"], []],
                        ["matrix_caliper_FL", ["matrix_hub_FL"], []], ["matrix_caliper_FR", ["matrix_hub_FR"], []]]}
        if btype == "drum":
            fb = [["matrix_drum_RL", ["wheel_RL"], []], ["matrix_drum_RR", ["wheel_RR"], []],
                  ["matrix_backplate_RL", ["matrix_hub_RL"], []], ["matrix_backplate_RR", ["matrix_hub_RR"], []]]
        elif axle == "R":
            fb = [["matrix_brakedisc_RL", ["wheel_RL"], []], ["matrix_brakedisc_RR", ["wheel_RR"], []],
                  ["matrix_caliper_RL", ["matrix_hub_RL"], []], ["matrix_caliper_RR", ["matrix_hub_RR"], []]]
        else:
            fb = meshes["F"]
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend(fb)
        return part

    b = spec.BRAKES
    out.append(brake("matrix_brake_F_vented", "F", "Discos ventilados 257x24 mm, pinza flotante 54 mm (serie)",
                     1750, 0, b["front"]["diameter"], 5.2, "vented-disc", 1.0, 260))
    out.append(brake("matrix_brake_F_sport", "F", "Discos ventilados 257 mm + pastillas deportivas",
                     1950, 0, b["front"]["diameter"], 5.2, "vented-disc", 1.1, 420, pad="sport"))
    out.append(brake("matrix_brake_R_disc", "R", "Discos traseros macizos 258x10 mm (versiones con ABS)",
                     640, 1150, b["rear_disc"]["diameter"], 3.6, "disc", 0.9, 220))
    out.append(brake("matrix_brake_R_drum", "R", "Tambores traseros 203 mm (versiones sin ABS)",
                     560, 1050, b["rear_drum"]["diameter"], 4.8, "drum", 0.7, 150))
    return out


def abs_parts():
    a = Part("matrix_ABS", "matrix_ABS", "ABS + EBD (Bosch 8.0)", value=600)
    pw = a.table("pressureWheels", ["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"])
    pw.append({"enableABS": True})
    pw.append({"absSlipRatioTarget": 0.16})
    n = Part("matrix_ABS_none", "matrix_ABS", "Sin ABS (frenos convencionales con limitador)", value=0)
    pw = n.table("pressureWheels", ["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"])
    pw.append({"enableABS": False})
    return [a, n]


# --------------------------------------------------------------------------- datos de rueda
def wheeldata(axle):
    part = Part("matrix_wheeldata_%s" % axle, "matrix_wheeldata_%s" % axle,
                "Bujes y rodamientos %s" % ("delanteros" if axle == "F" else "traseros"), value=0)
    pw = part.table("pressureWheels", ["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"])
    pw.append({"selfCollision": False})
    pw.append({"collision": True})
    if axle == "F":
        rows = [("FR", "fw1rr", "fw1r", "fh4r", 1, "r"), ("FL", "fw1ll", "fw1l", "fh4l", -1, "l")]
    else:
        rows = [("RR", "rw1rr", "rw1r", "rh4r", 1, "r"), ("RL", "rw1ll", "rw1l", "rh4l", -1, "l")]
    for name, n1, n2, arm, wdir, sd in rows:
        pw.append({"hubcapBreakGroup": "hubcap_%s" % name})
        pw.append({"hubcapGroup": "hubcap_%s" % name})
        pw.append({"axleBeams": ["axle_%s" % name] if axle == "F" else []})
        extra = {"speedo": True}
        if axle == "F":
            extra.update({"steerAxisUp:": "fs1" + sd, "steerAxisDown:": "fh1" + sd,
                          "torqueCoupling:": "tra1", "torqueArm:": "tra3", "torqueArm2:": "tra4"})
        pw.append([name, "wheel_%s" % name, "tire_%s" % name, n1, n2, 9999, arm, wdir, extra])
    pw.append({"selfCollision": True})
    pw.append({"axleBeams": []})
    pw.append({"hubcapBreakGroup": ""})
    pw.append({"hubcapGroup": ""})
    if axle == "R":
        # ultimo conjunto de ruedas cargado: se restablecen todas las propiedades
        for k in ("enableHubcaps", "enableTireLbeams", "enableTireSideReinfBeams", "enableTireReinfBeams",
                  "enableTreadReinfBeams", "enableTirePeripheryReinfBeams", "enableBrakeThermals", "enableABS"):
            pw.append({k: False})
        for k in ("loadSensitivitySlope", "noLoadCoef", "fullLoadCoef", "frictionCoef", "slidingFrictionCoef"):
            pw.append({k: ""})
        pw.append({"softnessCoef": 0.5})
        pw.append({"treadCoef": 1.0})
        pw.append({"brakeTorque": 0})
        pw.append({"parkingTorque": 0})
    return part


# --------------------------------------------------------------------------- trasera
def suspension_rear():
    part = Part("matrix_suspension_R", "matrix_suspension_R", "Suspension trasera independiente (dual link)", value=800)
    part.slots([
        ["matrix_brake_R", "matrix_brake_R_disc", "Frenos traseros"],
        ["matrix_wheel_R", "matrix_wheel_15_alloy_R", "Llantas traseras"],
        ["matrix_wheeldata_R", "matrix_wheeldata_R", "Bujes traseros", {"coreSlot": True}],
        ["matrix_spring_R", "matrix_spring_R_diesel", "Muelles traseros"],
        ["matrix_shock_R", "matrix_shock_R", "Amortiguadores traseros"],
        ["matrix_swaybar_R", "matrix_swaybar_R", "Barra estabilizadora trasera"],
    ])
    part.variables([
        ["$toe_R", "range", "", "Alineacion", 0.0, -0.01, 0.01, "Convergencia trasera",
         "Ajuste de la bieleta trasera (+ = convergencia). Serie: +3'", {"subCategory": "Trasera", "minDis": -100, "maxDis": 100}],
    ])
    nt = NodeTable(part, {"group": "matrix_subframe_R", "nodeMaterial": "|NM_METAL", "selfCollision": False})
    nt.comment("travesano trasero y soportes de brazos")
    nt.props(nodeWeight=3.4)
    nt.sym("rx1l", REAR["rx1l"])
    nt.sym("rx2l", REAR["rx2l"])
    nt.node("rx1", P(0, YR - 0.12, 0.215))
    nt.node("rx2", P(0, YR + 0.12, 0.225))
    nt.props(nodeWeight=1.6)
    nt.sym("rt1l", REAR["rt1l"])
    nt.props(nodeWeight=1.0, group="matrix_swaybar_R")
    nt.sym("rb1l", REAR["rb1l"])
    for sd, tag in ((1, "l"), (-1, "r")):
        g = "matrix_hub_R" + tag.upper()
        M = (lambda n: n if sd == 1 else mirror_name(n))
        Pm = (lambda p: p if sd == 1 else mirror_pos(p))
        nt.props(group=g)
        nt.node(M("rh1l"), Pm(REAR["rh1l"]), nodeWeight=1.6)
        nt.node(M("rh2l"), Pm(REAR["rh2l"]), nodeWeight=2.0)
        nt.node(M("rh3l"), Pm(REAR["rh3l"]), nodeWeight=1.5)
        nt.node(M("rh4l"), Pm(REAR["rh4l"]), nodeWeight=2.2)    # nodeArm del freno (>= 2 kg)
        nt.node(M("rh5l"), Pm(REAR["rh5l"]), nodeWeight=1.7)
        nt.node(M("rh6l"), Pm(REAR["rh6l"]), nodeWeight=1.7)
        nt.node(M("rq2l"), Pm(REAR["rq2l"]), nodeWeight=1.8, collision=False)
        nt.props(group=[g, "wheelhub_R" + tag.upper()])
        nt.node(M("rw1l"), Pm(REAR["rw1l"]), nodeWeight=4.0)
        nt.node(M("rw1ll"), Pm(REAR["rw1ll"]), nodeWeight=4.0)
        nt.props(group="matrix_strut_R" + tag.upper())
        nt.node(M("rq1l"), Pm(REAR["rq1l"]), nodeWeight=2.5, collision=False)
    nt.end()

    hb = C.h("bushing")
    bt = BeamTable(part)
    bt.comment("mangueta trasera: cede con ~75 kN en la rueda, se rompe con ~150 kN")
    bt.props(beamSpring=1201000, beamDamp=60, beamDeform=50000, beamStrength=100000)
    hub = ["rh1l", "rh2l", "rh3l", "rh4l", "rh5l", "rh6l", "rw1l", "rw1ll"]
    for sd in (1, -1):
        hs = hub if sd == 1 else [mirror_name(n) for n in hub]
        for i in range(len(hs)):
            for j in range(i + 1, len(hs)):
                bt.beam(hs[i], hs[j])
    bt.comment("cuerpo del amortiguador trasero sobre la mangueta")
    bt.props(beamDeform=18000, beamStrength=45000)
    for sd in (1, -1):
        hs = hub if sd == 1 else [mirror_name(n) for n in hub]
        for n in hs:
            bt.beam(n, "rq2l" if sd == 1 else "rq2r")
    bt.comment("travesano")
    bt.props(beamSpring=2501000, beamDamp=150, beamDeform=35000, beamStrength="FLT_MAX")
    bt.chain(["rx1l", "rx1", "rx1r"])
    bt.chain(["rx2l", "rx2", "rx2r"])
    bt.sym("rx1l", "rx2l")
    bt.sym("rx1l", "rx2")
    bt.sym("rx2l", "rx1")
    bt.beam("rx1", "rx2")
    bt.sym("rb1l", "rx2l")
    bt.sym("rb1l", "rx1l")
    bt.sym("rb1l", "rx2")
    bt.comment("anclajes a la carroceria: ceden con ~24 kN longitudinales / ~31 kN laterales, se arrancan con ~58-75 kN")
    bt.props(beamSpring=2001000, beamDamp=150, beamDeform=24000, beamStrength=58000, breakGroup="subframe_R")
    for n in ("rr1l", "rr2l", "fl4l", "fl5l"):
        bt.sym("rx1l", n) if n != "fl5l" else None
    for n in ("rr2l", "fl5l", "rr1l"):
        bt.sym("rx2l", n)
    bt.beam("rx1", "fl4")
    bt.beam("rx2", "fl5")
    for n in ("fl3ll", "fl3l", "sl3ll", "rr1l"):
        bt.sym("rt1l", n)
    bt.props(breakGroup="")
    bt.comment("bieletas transversales (chapa): se doblan con ~19 kN laterales en la rueda, se rompen con ~48 kN")
    bt.props(beamSpring=E("2201000*(0.35+0.65*%s)" % hb), beamDamp=E("200*(0.5+0.5*%s)" % hb),
             beamDeform=8000, beamStrength=20000)
    bt.sym("rh6l", "rx1l")
    bt.beam("rh5l", "rx2l", precompressionRange="$=-$toe_R")
    bt.beam("rh5r", "rx2r", precompressionRange="$=-$toe_R")
    bt.comment("brazo longitudinal: se dobla con ~21 kN verticales / ~27 kN longitudinales")
    bt.props(beamDeform=16000, beamStrength=40000)
    bt.sym("rh3l", "rt1l")
    bt.sym("rh1l", "rt1l")
    bt.comment("copela trasera -> paso de rueda interior")
    bt.props(beamSpring=E("1101000*(0.5+0.5*%s)" % hb), beamDamp=110, beamDeform=10000, beamStrength=24000,
             breakGroup="strutmount_R")
    for n in ("wh1ll", "pq1ll", "wh0ll", "wh2ll", "pc1ll"):
        bt.sym("rq1l", n)
    bt.props(breakGroup="")
    bt.end()

    rails = part.dict("rails")
    rails["strut_RL"] = {"links:": ["rh2l", "rq2l"], "broken:": [], "looped": False, "capped": True}
    rails["strut_RR"] = {"links:": ["rh2r", "rq2r"], "broken:": [], "looped": False, "capped": True}
    sl = part.table("slidenodes", ["id:", "railName", "attached", "fixToRail", "tolerance", "spring", "strength", "capStrength"])
    sl.append(["rq1l", "strut_RL", True, True, 0.0, 3001000, "FLT_MAX", 300000])
    sl.append(["rq1r", "strut_RR", True, True, 0.0, 3001000, "FLT_MAX", 300000])
    part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
        ["matrix_subframe_R", ["matrix_subframe_R"], []],
        ["matrix_links_RL", ["matrix_subframe_R", "matrix_hub_RL"], []],
        ["matrix_links_RR", ["matrix_subframe_R", "matrix_hub_RR"], []],
        ["matrix_knuckle_RL", ["matrix_hub_RL"], []],
        ["matrix_knuckle_RR", ["matrix_hub_RR"], []],
        ["matrix_strutbody_RL", ["matrix_hub_RL"], []],
        ["matrix_strutbody_RR", ["matrix_hub_RR"], []],
    ])
    return part


def spring_parts_rear(load_r_diesel, load_r_petrol):
    hs = C.h("spring")
    out = []
    defs = [
        ("matrix_spring_R_diesel", "Muelles traseros de serie", 26000, load_r_diesel, 0.0, 110),
        ("matrix_spring_R_sport", "Muelles traseros deportivos -30 mm", 34000, load_r_diesel, -0.030, 200),
        ("matrix_spring_R_hd", "Muelles traseros reforzados (carga / remolque)", 33000, load_r_diesel, 0.015, 170),
    ]
    for name, title, k, load, dz, val in defs:
        part = Part(name, "matrix_spring_R", title, value=val)
        part.variables([
            ["$spring_R", "range", "N/m", "Suspension", k, int(k * 0.6), int(k * 1.8), "Dureza muelle trasero",
             "Rigidez del muelle (N/m)", {"stepDis": 500, "subCategory": "Trasera"}],
            ["$springheight_R", "range", "+m", "Suspension", dz, -0.06, 0.05, "Altura trasera",
             "Variacion de altura de la carroceria", {"stepDis": 0.001, "subCategory": "Trasera"}],
        ])
        bt = BeamTable(part)
        bt.props(beamSpring=E("$spring_R*(0.97+0.03*%s)" % hs), beamDamp=50, beamDeform="FLT_MAX",
                 beamStrength="FLT_MAX", beamPrecompressionTime=0.5)
        pre = "%.5f/$spring_R + $springheight_R - (1-%s)*0.018" % (load, hs)
        bt.beam("rh2l", "rq1l", precompressionRange=E(pre), name="spring_RL")
        bt.beam("rh2r", "rq1r", precompressionRange=E(pre), name="spring_RR")
        bt.props(beamPrecompressionTime="")
        bt.end()
        part.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
            ["matrix_spring_RL", ["matrix_hub_RL", "matrix_strut_RL", "matrix_body"], []],
            ["matrix_spring_RR", ["matrix_hub_RR", "matrix_strut_RR", "matrix_body"], []],
        ])
        out.append(part)
    return out


def all_parts(curb_diesel=1305, curb_petrol=1248):
    sf_d, sr_d = corner_loads(curb_diesel, spec.FRONT_AXLE_SHARE["diesel"])
    sf_p, sr_p = corner_loads(curb_petrol, spec.FRONT_AXLE_SHARE["petrol"])
    # fuerza en el muelle = carga vertical / cos(inclinacion del puntal)
    lf_d = sf_d / STRUT_AXIS_F[2]
    lf_p = sf_p / STRUT_AXIS_F[2]
    lr_d = sr_d / STRUT_AXIS_R[2]
    lr_p = sr_p / STRUT_AXIS_R[2]
    parts = [suspension_front(), suspension_rear(), wheeldata("F"), wheeldata("R")]
    parts += steering_parts()
    parts += spring_parts_front(lf_d, lf_p)
    parts += spring_parts_rear(lr_d, lr_p)
    s = spec.SUSP_F
    parts += shock_parts("F", 1367, 4233, 760, 2300, 0.072, 0.095)
    parts += shock_parts("R", 1067, 2400, 600, 1300, 0.090, 0.110)
    parts += swaybar_parts("F")
    parts += swaybar_parts("R")
    parts += brake_parts()
    parts += abs_parts()
    return parts
