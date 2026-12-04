"""
Tren motriz del Matrix: motores, turbo VGT, intercooler, admision, centralita,
soportes, radiador, escape, deposito, embrague/convertidor, cajas y diferencial.

Motores ofertados en Europa 2001-2010 (ver spec.py):
  D4FA 1.5 CRDi 16v VGT 102 CV (motor principal, 2005-2008), D4FA 110 CV (2008-2010),
  D3EA 1.5 CRDi 3 cil. 82 CV (2001-2005), G4ED 1.6 16v 103 CV, G4GB 1.8 16v 122 CV.
Cajas: M5CF2 (diesel), M5BF2 (gasolina), A4AF3 (1.6 aut.), F4A42 (1.8 aut.).

Todas las magnitudes sensibles al desgaste usan las expresiones de condition.py.
"""
import numpy as np
from . import spec
from . import condition as C
from .builder import NodeTable, BeamTable, TriTable, P, mirror_name
from .jbeamio import Part, Comment
from .interior import PEDALS, REF_PEDALS, REF_CONSOLE, tacho_prop, _d

E = C.expr
FLEX = ["mesh", "[group]:", "nonFlexMaterials"]
PT = ["type", "name", "inputName", "inputIndex"]
PROPS = ["func", "mesh", "idRef:", "idX:", "idY:", "baseRotation", "rotation", "translation", "min", "max", "offset", "multiplier"]
SHIFTER_BASE = P(0.02, 0.86, 0.56)    # palanca alta en la consola central (tipica del Matrix)

# --------------------------------------------------------------------------- curvas de par
# Par final a plena carga (Nm). Diesel: incluye la sobrealimentacion; la parte
# atmosferica se obtiene dividiendo por (1 + presion_bar * eficiencia).
TORQUE_FINAL = {
    "d4fa_102": [(0, 0), (500, 60), (800, 112), (1000, 150), (1250, 175), (1500, 205), (1750, 228), (1900, 235),
                 (2000, 235), (2250, 235), (2500, 233), (2750, 226), (3000, 218), (3250, 208), (3500, 197),
                 (3750, 188), (4000, 179), (4250, 160), (4500, 125), (4750, 60), (5000, 0)],
    "d4fa_110": [(0, 0), (500, 60), (800, 112), (1000, 150), (1250, 178), (1500, 208), (1750, 230), (1900, 235),
                 (2000, 235), (2250, 235), (2500, 235), (2750, 235), (3000, 228), (3250, 221), (3500, 213),
                 (3750, 203), (4000, 193), (4250, 176), (4500, 140), (4750, 70), (5000, 0)],
    "d3ea_82": [(0, 0), (500, 50), (800, 95), (1000, 115), (1250, 140), (1500, 165), (1750, 182), (1900, 187),
                (2000, 187), (2500, 187), (2750, 185), (3000, 175), (3500, 160), (4000, 143), (4300, 118),
                (4600, 50), (4800, 0)],
    "g4ed_103": [(0, 0), (500, 70), (750, 92), (1000, 105), (1500, 115), (2000, 122), (2500, 127), (3000, 131),
                 (3500, 135), (4000, 139), (4500, 141), (5000, 138), (5500, 132), (5800, 125), (6000, 120),
                 (6300, 108), (6600, 85), (7000, 40)],
    "g4gb_122": [(0, 0), (500, 78), (750, 100), (1000, 118), (1500, 130), (2000, 140), (2500, 146), (3000, 151),
                 (3500, 155), (4000, 159), (4500, 162), (5000, 160), (5500, 152), (6000, 143), (6300, 130),
                 (6600, 110), (7000, 60)],
}
# presion de turbo (bar) en regimen estable a plena carga y eficiencia supuesta del modelo
BOOST_BAR = [(0, 0.0), (800, 0.10), (1000, 0.25), (1250, 0.45), (1500, 0.75), (1750, 1.00), (2000, 1.15),
             (3500, 1.15), (4000, 1.05), (4500, 0.95), (5000, 0.90)]
TURBO_EFF = [(0, 0.0), (1000, 1.0), (3500, 1.0), (4000, 0.92), (4500, 0.85), (5000, 0.80)]


def _interp(tab, x):
    xs = [a for a, b in tab]
    ys = [b for a, b in tab]
    return float(np.interp(x, xs, ys))


def base_torque(key):
    out = []
    for rpm, t in TORQUE_FINAL[key]:
        if spec.ENGINES[key]["fuel"] == "diesel":
            f = 1 + _interp(BOOST_BAR, rpm) * _interp(TURBO_EFF, rpm)
            t = t / f
        out.append((rpm, round(t, 1)))
    return out


# --------------------------------------------------------------------------- nodos de motor
# motor transversal, caja a la izquierda (+X, lado conductor)
ENGINE_BOX = {
    "d4fa": dict(xr=-0.36, xl=0.10, yf=-0.42, yb=-0.14, zl=0.30, zu=0.76, mass=145.0),
    "d3ea": dict(xr=-0.30, xl=0.10, yf=-0.43, yb=-0.13, zl=0.30, zu=0.78, mass=150.0),
    "g4ed": dict(xr=-0.35, xl=0.10, yf=-0.40, yb=-0.15, zl=0.31, zu=0.74, mass=100.0),
    "g4gb": dict(xr=-0.36, xl=0.10, yf=-0.41, yb=-0.15, zl=0.31, zu=0.76, mass=126.0),
}


def engine_part(key):
    e = spec.ENGINES[key]
    fam = e["code"].lower()
    diesel = e["fuel"] == "diesel"
    box = ENGINE_BOX[fam]
    name = "matrix_engine_%s" % key
    he, hi, hc = C.h("engine"), C.h("inject"), C.h("cooling")
    part = Part(name, "matrix_engine", e["name"], value={"d4fa_102": 4200, "d4fa_110": 4600, "d3ea_82": 3300,
                                                          "g4ed_103": 2600, "g4gb_122": 3100}[key])
    tslot = "matrix_transmission_%s" % ("diesel" if diesel else fam)
    tdef = {"diesel": "matrix_transmission_m5cf2", "g4ed": "matrix_transmission_m5bf2_16",
            "g4gb": "matrix_transmission_m5bf2_18"}["diesel" if diesel else fam]
    slots = [
        ["matrix_enginemounts", "matrix_enginemounts", "Soportes de motor", {"coreSlot": True}],
        ["matrix_enginesound_%s" % ("diesel" if diesel else "petrol"),
         "matrix_enginesound_%s_a" % ("diesel" if diesel else "petrol"), "Sonido del motor", {"coreSlot": True}],
        ["matrix_intake_%s" % ("diesel" if diesel else "petrol"), "matrix_intake_%s" % ("diesel" if diesel else "petrol"), "Admision / filtro de aire"],
        ["matrix_ecu_%s" % key, "matrix_ecu_%s_stock" % key, "Centralita (ECU)", {"coreSlot": True}],
        [tslot, tdef, "Transmision", {"coreSlot": True}],
        ["matrix_radiator", "matrix_radiator", "Radiador"],
        ["matrix_exhaust", "matrix_exhaust_%s" % ("diesel" if diesel else "petrol"), "Escape"],
    ]
    if diesel:
        slots.insert(2, ["matrix_turbo_%s" % key, "matrix_turbo_%s" % key, "Turbo e intercooler"])
    part.slots(slots)
    pt = part.table("powertrain", PT)
    pt.append(["combustionEngine", "mainEngine", "dummy", 0])
    me = part.dict("mainEngine")
    tq = [["rpm", "torque"]]
    tfac = "(0.84+0.16*%s)*(%s)" % (he, "0.94+0.06*%s" % hi if diesel else "1")
    for rpm, t in base_torque(key):
        tq.append([rpm, E("%.1f*%s" % (t, tfac)) if t > 0 else 0])
    me["torque"] = tq
    me["idleRPM"] = e["idle_rpm"]
    me["idleRPMRoughness"] = E("%d*(1+2.5*(1-%s)+1.5*(1-%s))" % (45 if diesel else 25, hi if diesel else he, he))
    me["maxRPM"] = e["max_rpm"] + (250 if diesel else 300)
    me["hasRevLimiter"] = True
    me["revLimiterType"] = "timeBased"
    me["revLimiterRPM"] = e["max_rpm"]
    me["revLimiterCutTime"] = 0.08 if diesel else 0.12
    me["inertia"] = 0.11 if diesel else 0.075
    me["friction"] = E("%.1f*(1+0.35*(1-%s))" % (14.0 if diesel else (11.0 if fam == "g4ed" else 12.0), he))
    me["dynamicFriction"] = E("%.4f*(1+0.3*(1-%s))" % (0.030 if diesel else 0.024, he))
    me["engineBrakeTorque"] = 34 if diesel else 26
    eff = [[0, 0.12], [0.05, 0.28], [0.4, 0.38], [0.7, 0.42], [1, 0.36]] if diesel else \
          [[0, 0.10], [0.05, 0.22], [0.4, 0.30], [0.7, 0.33], [1, 0.27]]
    me["burnEfficiency"] = [[l, E("%.3f*(0.90+0.10*%s)" % (v, he))] for l, v in eff]
    me["energyStorage"] = "mainTank"
    me["requiredEnergyType"] = "diesel" if diesel else "gasoline"
    part.set("mainTank", {"energyType": "diesel" if diesel else "gasoline"})
    me[Comment("refrigeracion y aceite")] = Comment("refrigeracion y aceite")
    me["thermalsEnabled"] = True
    me["engineBlockMaterial"] = "iron"
    me["oilVolume"] = e["oil_l"]
    me[Comment("durabilidad (umbrales escalados por el estado del motor)")] = Comment("durabilidad")
    me["engineBlockTemperatureDamageThreshold"] = E("150*(0.85+0.15*%s)" % hc)
    me["cylinderWallTemperatureDamageThreshold"] = E("%d*(0.8+0.2*%s)" % (165 if diesel else 175, he))
    me["headGasketDamageThreshold"] = E("1500000*(0.45+0.55*%s)" % he)
    me["pistonRingDamageThreshold"] = E("1500000*(0.35+0.65*%s)" % he)
    me["connectingRodDamageThreshold"] = E("%d*(0.45+0.55*%s)" % (2000000 if diesel else 1800000, he))
    me["maxTorqueRating"] = E("%d*(0.7+0.3*%s)" % ({"d4fa": 330, "d3ea": 270, "g4ed": 200, "g4gb": 230}[fam], he))
    me["maxOverTorqueDamage"] = {"d4fa": 200, "d3ea": 170, "g4ed": 120, "g4gb": 140}[fam]
    me["particulates"] = E("%.3f*(1+2.5*(1-%s)+1.5*(1-%s))" % ((0.10, hi, he) if diesel else (0.015, he, he)))
    me["instantAfterFireCoef"] = 0 if diesel else 0.3
    me["sustainedAfterFireCoef"] = 0 if diesel else 0.2
    me["torqueReactionNodes:"] = ["e1l", "e2l", "e4r"]
    me["waterDamage"] = {"[engineGroup]:": ["engine_intake"]}
    me["radiator"] = {"[engineGroup]:": ["radiator"]}
    me["engineBlock"] = {"[engineGroup]:": ["engine_block"]}
    me["breakTriggerBeam"] = "engine"
    me["uiName"] = "Motor %s" % e["code"]
    me["soundConfig"] = "soundConfig"
    me["soundConfigExhaust"] = "soundConfigExhaust"
    me["starterSample"] = "event:>Engine>Starter>i4_1996_eng"
    me["starterSampleExhaust"] = "event:>Engine>Starter>i4_1996_exh"
    me["shutOffSampleEngine"] = "event:>Engine>Shutoff>i4_1996_eng"
    me["shutOffSampleExhaust"] = "event:>Engine>Shutoff>i4_1996_exh"
    me["starterVolume"] = 0.8
    me["starterVolumeExhaust"] = 0.6
    me["shutOffVolumeEngine"] = 0.5
    me["shutOffVolumeExhaust"] = 0.5
    me["starterThrottleKillTime"] = 1.0
    # arranque: bateria y bujias de precalentamiento (diesel) peores = arranque mas lento
    hb = C.h("battery")
    me["idleRPMStartRate"] = E("%.2f*(0.45+0.55*%s)" % (1.2 if diesel else 1.5, hb))
    me["idleRPMStartCoef"] = 1.2
    me["maxIdleThrottle"] = 0.12 if diesel else 0.10

    vc = part.dict("vehicleController")
    vc["clutchLaunchStartRPM"] = 1100 if diesel else 1400
    vc["clutchLaunchTargetRPM"] = 1500 if diesel else 2000
    vc["highShiftUpRPM"] = e["max_rpm"] - (450 if diesel else 400)

    # --- nodos
    xr, xl, yf, yb, zl, zu = box["xr"], box["xl"], box["yf"], box["yb"], box["zl"], box["zu"]
    nt = NodeTable(part, {"group": "matrix_engine", "nodeMaterial": "|NM_METAL", "frictionCoef": 0.6,
                          "selfCollision": False})
    m = box["mass"]
    nt.props(nodeWeight=round(m * 0.115, 2), engineGroup="engine_block")
    nt.node("e1r", P(xr, yf, zl))
    nt.node("e1l", P(xl, yf, zl))
    nt.node("e2r", P(xr, yb, zl))
    nt.node("e2l", P(xl, yb, zl))
    fire = {"chemEnergy": 1000, "burnRate": 0.39, "flashPoint": 800, "specHeat": 0.1, "selfIgnitionCoef": False,
            "smokePoint": 650, "baseTemp": "thermals", "conductionRadius": 0.15}
    nt.props(engineGroup=["engine_block", "engine_intake"])
    nt.node("e3r", P(xr, yf - 0.02, zu), **fire)
    nt.node("e3l", P(xl, yf - 0.02, zu), **fire)
    nt.node("e4r", P(xr, yb - 0.02, zu + 0.02))
    nt.node("e4l", P(xl, yb - 0.02, zu + 0.02))
    nt.props(engineGroup="")
    nt.comment("colector de escape / turbo (nodo de humo)")
    nt.props(nodeWeight=round(m * 0.04, 2))
    nt.node("e5", P((xr + xl) / 2, yf - 0.08, (zl + zu) / 2 + 0.05), isExhaust="mainEngine")
    nt.node("e6", P((xr + xl) / 2, yb + 0.05, zu - 0.08))
    nt.props(nodeWeight=0.3, collision=False)
    nt.node("e7", P(xr - 0.05, (yf + yb) / 2, zl + 0.15))
    nt.end()

    bt = BeamTable(part)
    bt.comment("bloque motor")
    bt.props(beamSpring=9001000, beamDamp=250, beamDeform=200000, beamStrength="FLT_MAX", deformLimitExpansion=1.2)
    blk = ["e1r", "e1l", "e2r", "e2l", "e3r", "e3l", "e4r", "e4l"]
    for i in range(8):
        for j in range(i + 1, 8):
            bt.beam(blk[i], blk[j])
    bt.props(beamSpring=4001000, beamDamp=200, beamDeform=80000)
    for n in ("e5", "e6"):
        for b in ("e1r", "e1l", "e3r", "e3l", "e4r", "e4l"):
            bt.beam(n, b, **({"isExhaust": "mainEngine"} if (n == "e5" and b == "e3l") else {}))
    bt.props(beamSpring=501000, beamDamp=20, beamDeform=20000)
    for b in ("e1r", "e2r", "e3r", "e4r"):
        bt.beam("e7", b)
    bt.end()
    tt = TriTable(part, group="matrix_engine", drag=6)
    tt.quad("e1r", "e1l", "e3l", "e3r")
    tt.quad("e2l", "e2r", "e4r", "e4l")
    tt.quad("e3r", "e3l", "e4l", "e4r")
    tt.quad("e1l", "e1r", "e2r", "e2l")
    tt.quad("e1r", "e3r", "e4r", "e2r")
    tt.quad("e1l", "e2l", "e4l", "e3l")
    tt.end()
    part.table("flexbodies", FLEX).extend([
        ["matrix_engine_%s" % fam, ["matrix_engine"], []],
        ["matrix_enginebaycover", ["matrix_engine"], []],
    ])
    p = part.table("props", PROPS)
    p.append(tacho_prop(diesel))
    return part


def enginemounts_part():
    hm = C.h("mounts")
    part = Part("matrix_enginemounts", "matrix_enginemounts", "Soportes de motor hidraulicos (serie)", value=180)
    nt = NodeTable(part, {"group": "matrix_enginemounts", "selfCollision": False})
    # soporte metalico + taco: ~3 kg (un nodo mas ligero se vuelve inestable con la amortiguacion del taco)
    nt.props(nodeWeight=3.0)
    nt.node("em1r", P(-0.47, -0.27, 0.66))
    nt.node("em1l", P(0.46, -0.20, 0.62))
    nt.end()
    bt = BeamTable(part)
    bt.comment("soportes fijados a la carroceria")
    bt.props(beamSpring=3001000, beamDamp=150, beamDeform=60000, beamStrength=120000, breakGroup="enginemount")
    for n in ("fu1r", "fu2r", "ap1r", "ap0r", "fr1r"):
        bt.beam("em1r", n)
    for n in ("fu1l", "fu2l", "ap1l", "ap0l", "fr1l"):
        bt.beam("em1l", n)
    bt.props(breakGroup="")
    bt.comment("tacos elasticos (rigidez y amortiguacion segun su estado)")
    bt.props(beamSpring=E("451000*(0.4+0.6*%s)" % hm), beamDamp=E("700*(0.45+0.55*%s)" % hm),
             beamDeform=14000, beamStrength=36000)
    bt.beam("e3r", "em1r", name="engine", dampCutoffHz=500)
    bt.beam("e4r", "em1r", dampCutoffHz=500)
    bt.beam("e1r", "em1r", dampCutoffHz=500)
    bt.beam("e2r", "em1r", dampCutoffHz=500)
    bt.beam("tra3", "em1l", dampCutoffHz=500)
    bt.beam("tra4", "em1l", dampCutoffHz=500)
    bt.beam("tra1", "em1l", dampCutoffHz=500)
    bt.beam("e4l", "em1l", dampCutoffHz=500)
    bt.comment("bieleta antipar trasera al subchasis")
    bt.props(beamSpring=E("351000*(0.4+0.6*%s)" % hm), beamDamp=E("600*(0.45+0.55*%s)" % hm),
             beamDeform=16000, beamStrength=40000)
    bt.beam("e2l", "fsf2", dampCutoffHz=500)
    bt.beam("e2r", "fsf2", dampCutoffHz=500)
    bt.beam("e1r", "fsf1", dampCutoffHz=500)
    bt.beam("e1l", "fsf1", dampCutoffHz=500)
    bt.end()
    part.table("flexbodies", FLEX).append(["matrix_enginemounts", ["matrix_enginemounts", "matrix_body"], []])
    return part


# --------------------------------------------------------------------------- turbo / admision / ecu / sonido
def turbo_part(key):
    ht = C.h("turbo")
    e = spec.ENGINES[key]
    big = key == "d4fa_110"
    part = Part("matrix_turbo_%s" % key, "matrix_turbo_%s" % key,
                "Turbo %s + intercooler (serie)" % ("VGT Garrett GT1544V" if "d4fa" in key else "Garrett GT15"), value=1100)
    ws = 17.5 if big else (16.0 if "d4fa" in key else 14.5)
    tb = part.dict("turbocharger")
    tb["bovSoundFileName"] = "event:>Vehicle>Forced_Induction>Turbo_01>turbo_bov"
    tb["hissLoopEvent"] = "event:>Vehicle>Forced_Induction>Turbo_07>turbo_hiss"
    tb["whineLoopEvent"] = "event:>Vehicle>Forced_Induction>Turbo_05>turbo_spin"
    tb["turboSizeCoef"] = 0.2
    tb["bovSoundVolumeCoef"] = 0.0
    tb["hissVolumePerPSI"] = 0.02
    tb["whineVolumePer10kRPM"] = E("0.006*(1+4*(1-%s))" % ht)
    tb["whinePitchPer10kRPM"] = 0.045
    tb["wastegateStart"] = E("%.1f*(0.80+0.20*%s)" % (ws, ht))
    tb["wastegateLimit"] = E("%.1f*(0.80+0.20*%s)" % (ws + 1.0, ht))
    tb["maxExhaustPower"] = E("%d*(0.65+0.35*%s)" % (26000 if big else 24000, ht))
    tb["backPressureCoef"] = 0.000035
    tb["pressureRatePSI"] = 25
    tb["frictionCoef"] = E("18*(1+1.6*(1-%s))" % ht)
    tb["inertia"] = 0.45
    tb["damageThresholdTemperature"] = E("700*(0.82+0.18*%s)" % ht)
    tb["pressurePSI"] = [[0, -1.0], [20000, -0.3], [50000, 3.0], [80000, 8.0], [110000, 13.0], [150000, 17.5],
                         [190000, 20.0], [230000, 21.5]]
    tb["engineDef"] = [[0, 0.0, 0.0], [700, 0.6, 0.30], [1000, 1.0, 0.45], [1500, 1.0, 0.62], [2000, 1.0, 0.78],
                       [2500, 1.0, 0.86], [3000, 1.0, 0.90], [3500, 1.0, 0.92], [4000, 0.92, 0.93],
                       [4500, 0.85, 0.94], [5000, 0.80, 0.95]]
    part.dict("mainEngine")["turbocharger"] = "turbocharger"
    part.table("flexbodies", FLEX).extend([
        ["matrix_turbo", ["matrix_engine"], []],
        ["matrix_intercooler", ["matrix_radiator", "matrix_bumper_F", "matrix_body"], []],
    ])
    return part


def intake_parts():
    out = []
    for fuel in ("diesel", "petrol"):
        p = Part("matrix_intake_%s" % fuel, "matrix_intake_%s" % fuel, "Caja de filtro de aire (serie)", value=60)
        p.dict("mainEngine")["torqueModIntake"] = [["rpm", "torque"], [0, 0], [7000, 0]]
        p.table("flexbodies", FLEX).append(["matrix_airbox", ["matrix_engine", "matrix_body"], []])
        out.append(p)
        q = Part("matrix_intake_%s_clogged" % fuel, "matrix_intake_%s" % fuel, "Filtro de aire colmatado (sin mantenimiento)", value=10)
        q.dict("mainEngine")["torqueModIntake"] = [["rpm", "torque"], [0, 0], [1500, -2], [2500, -6], [3500, -10],
                                                   [4500, -12], [5500, -12], [7000, -12]]
        q.table("flexbodies", FLEX).append(["matrix_airbox", ["matrix_engine", "matrix_body"], []])
        out.append(q)
        r = Part("matrix_intake_%s_sport" % fuel, "matrix_intake_%s" % fuel, "Filtro deportivo de algodon", value=140)
        r.dict("mainEngine")["torqueModIntake"] = [["rpm", "torque"], [0, 0], [2000, 1], [3500, 3], [5000, 4], [7000, 4]]
        r.dict("soundConfig")["$+intakeMuffling"] = -0.2
        r.table("flexbodies", FLEX).append(["matrix_airbox_sport", ["matrix_engine"], []])
        out.append(r)
    return out


def ecu_parts(key):
    e = spec.ENGINES[key]
    diesel = e["fuel"] == "diesel"
    out = []
    s = Part("matrix_ecu_%s_stock" % key, "matrix_ecu_%s" % key, "Centralita de serie (%s)" % ("Bosch EDC16C" if diesel else "Siemens/Kefico"), value=300)
    out.append(s)
    if diesel:
        t = Part("matrix_ecu_%s_stage1" % key, "matrix_ecu_%s" % key, "Reprogramacion Stage 1 (+20 % par)", value=450)
        t.dict("mainEngine")["torqueModMult"] = [["rpm", "torque"], [0, 1.0], [1000, 1.05], [1750, 1.18], [2500, 1.20],
                                                 [3500, 1.18], [4000, 1.15], [5000, 1.10]]
        out.append(t)
    l = Part("matrix_ecu_%s_limp" % key, "matrix_ecu_%s" % key, "Modo de emergencia (averia electronica)", value=100)
    l.dict("mainEngine")["torqueModMult"] = [["rpm", "torque"], [0, 0.6], [7000, 0.6]]
    l.dict("mainEngine")["revLimiterRPM"] = 3000
    out.append(l)
    return out


SOUNDS = {
    # (titulo, engine sample, exhaust sample, cilindros del sample)
    "diesel_a": ("Sonido diesel I4 (muestras I4D)", "I4D_engine", "I4D_exhaust", 4),
    "diesel_b": ("Sonido diesel (muestras I6D_3)", "I6D_3_engine", "I6D_3_exhaust", 6),
    "diesel_c": ("Sonido alternativo I4 (i4p 1.6 de la documentacion)", "i4p_01600cc_motorsport_02_engine", "i4p_01600cc_motorsport_02_exhaust", 4),
    "petrol_a": ("Sonido gasolina I4 (i4p 1.6)", "i4p_01600cc_motorsport_02_engine", "i4p_01600cc_motorsport_02_exhaust", 4),
    "petrol_b": ("Sonido gasolina I4 (muestras B4_2 de la plantilla)", "B4_2_engine_rear", "B4_2_exhaust", 4),
}


def sound_parts():
    out = []
    for k, (title, se, sx, cyl) in SOUNDS.items():
        fuel = k.split("_")[0]
        p = Part("matrix_enginesound_%s" % k, "matrix_enginesound_%s" % fuel, title, value=0)
        diesel = fuel == "diesel"
        p.set("soundConfig", {
            "sampleName": se, "intakeMuffling": 0.85, "mainGain": -9 if diesel else -10,
            "onLoadGain": 1.0, "offLoadGain": 0.55, "maxLoadMix": 0.7, "minLoadMix": 0,
            "eqLowGain": 2, "eqLowFreq": 300, "eqLowWidth": 0.2, "eqHighGain": -4 if diesel else -6,
            "eqHighFreq": 3000, "eqHighWidth": 0.3, "lowShelfGain": 0, "lowShelfFreq": 120,
            "highShelfGain": -6, "highShelfFreq": 6000, "fundamentalFrequencyCylinderCount": cyl, "eqFundamentalGain": 0,
        })
        p.set("soundConfigExhaust", {
            "sampleName": sx, "mainGain": -2 if diesel else -3, "onLoadGain": 1.0, "offLoadGain": 0.55,
            "maxLoadMix": 0.7, "minLoadMix": 0, "eqLowGain": 4, "eqLowFreq": 250, "eqLowWidth": 0.3,
            "eqHighGain": -6, "eqHighFreq": 3500, "eqHighWidth": 0.3, "lowShelfGain": 0, "lowShelfFreq": 120,
            "highShelfGain": -8, "highShelfFreq": 5000, "fundamentalFrequencyCylinderCount": cyl, "eqFundamentalGain": -2,
        })
        out.append(p)
    return out


# --------------------------------------------------------------------------- radiador, bateria, deposito
def radiator_parts():
    hc = C.h("cooling")
    out = []
    for name, title, area, eff, val in (("matrix_radiator", "Radiador de aluminio (serie) + electroventilador", 0.24, 5500, 220),
                                        ("matrix_radiator_hd", "Radiador reforzado (doble fila)", 0.27, 7500, 380)):
        p = Part(name, "matrix_radiator", title, value=val)
        me = p.dict("mainEngine")
        me["radiatorArea"] = area
        me["radiatorEffectiveness"] = E("%d*(0.45+0.55*%s)" % (eff, hc))
        me["coolantVolume"] = 6.3
        me["radiatorFanType"] = "electric"
        me["radiatorFanTemperature"] = E("98+6*(1-%s)" % hc)
        me["radiatorFanMaxAirSpeed"] = E("6*(0.6+0.4*%s)" % hc)
        me["thermostatTemperature"] = E("88+6*(1-%s)" % hc)
        nt = NodeTable(p, {"group": "matrix_radiator", "nodeMaterial": "|NM_METAL", "selfCollision": False})
        nt.props(nodeWeight=2.6, engineGroup="radiator")
        nt.sym("rad1l", P(0.33, -0.565, 0.36))
        nt.sym("rad2l", P(0.33, -0.575, 0.74))
        nt.props(engineGroup="")
        nt.end()
        bt = BeamTable(p)
        bt.props(beamSpring=601000, beamDamp=40, beamDeform=7000, beamStrength="FLT_MAX")
        bt.chain(["rad1l", "rad1r", "rad2r", "rad2l", "rad1l"])
        bt.beam("rad1l", "rad2r")
        bt.beam("rad1r", "rad2l")
        bt.props(beamSpring=401000, beamDamp=30, beamDeform=6000, beamStrength=14000, breakGroup="radiator_mount")
        for sd in (1, -1):
            L = (lambda n: n if sd == 1 else mirror_name(n))
            bt.beam(L("rad1l"), L("rs2l"))
            bt.beam(L("rad1l"), "rs2")
            bt.beam(L("rad2l"), L("rs1l"))
            bt.beam(L("rad2l"), "rs1")
            bt.beam(L("rad1l"), L("rs1l"))
        bt.props(breakGroup="")
        bt.end()
        p.table("flexbodies", FLEX).extend([["matrix_radiator", ["matrix_radiator"], []],
                                            ["matrix_radfan", ["matrix_radiator"], []]])
        out.append(p)
    return out


def battery_part():
    hb = C.h("battery")
    p = Part("matrix_battery", "matrix_battery", "Bateria 12 V 60 Ah", value=90)
    nt = NodeTable(p, {"group": "matrix_battery", "nodeMaterial": "|NM_PLASTIC", "selfCollision": False})
    nt.props(nodeWeight=16.5)
    nt.node("bat1", P(0.47, -0.46, 0.70))
    nt.end()
    bt = BeamTable(p)
    bt.props(beamSpring=1501000, beamDamp=100, beamDeform=20000, beamStrength=45000, breakGroup="battery")
    for n in ("ap0l", "fu0l", "fu1l", "rs1l", "ap1l"):
        bt.beam("bat1", n)
    bt.props(breakGroup="")
    bt.end()
    p.table("flexbodies", FLEX).append(["matrix_battery", ["matrix_battery", "matrix_body"], []])
    return p


def fueltank_part():
    p = Part("matrix_fueltank", "matrix_fueltank", "Deposito de combustible 55 L", value=280)
    p.variables([["$fuel", "range", "L", "Chasis", 45, 0, spec.FUEL_TANK_L, "Combustible",
                  "Litros de combustible al aparecer", {"stepDis": 0.5}]])
    es = p.table("energyStorage", ["type", "name"])
    es.append(["fuelTank", "mainTank"])
    p.set("mainTank", {"fuelCapacity": spec.FUEL_TANK_L, "startingFuelCapacity": "$fuel",
                       "fuel": {"[engineGroup]:": ["fuel"]}, "breakTriggerBeam": "fuelTank"})
    nt = NodeTable(p, {"group": "matrix_fueltank", "nodeMaterial": "|NM_PLASTIC", "selfCollision": False})
    nt.props(nodeWeight=1.8, engineGroup="fuel")
    nt.sym("ft1l", P(0.40, 1.98, 0.26))
    nt.sym("ft2l", P(0.40, 2.40, 0.27))
    nt.sym("ft3l", P(0.38, 2.00, 0.40))
    nt.props(engineGroup="")
    nt.end()
    bt = BeamTable(p)
    bt.props(beamSpring=801000, beamDamp=50, beamDeform=6000, beamStrength="FLT_MAX")
    bt.beam("ft1l", "ft1r", name="fuelTank", containerBeam="fuelTank")
    bt.chain(["ft1l", "ft2l", "ft2r", "ft1r"])
    bt.sym("ft3l", "ft1l")
    bt.sym("ft3l", "ft2l")
    bt.beam("ft3l", "ft3r")
    bt.beam("ft1l", "ft2r")
    bt.beam("ft1r", "ft2l")
    bt.props(beamSpring=601000, beamDamp=50, beamDeform=9000, beamStrength=25000, breakGroup="fueltank")
    for sd in (1, -1):
        L = (lambda n: n if sd == 1 else mirror_name(n))
        bt.beam(L("ft1l"), L("fl3l"))
        bt.beam(L("ft2l"), L("fl4l"))
        bt.beam(L("ft3l"), L("fl3l"))
        bt.beam(L("ft2l"), "fl4")
        bt.beam(L("ft1l"), "fl3")
        bt.beam(L("ft3l"), "fl3")
    bt.props(breakGroup="")
    bt.end()
    p.table("flexbodies", FLEX).append(["matrix_fueltank", ["matrix_fueltank"], []])
    return [p]


# --------------------------------------------------------------------------- escape
def exhaust_parts():
    hx = C.h("exhaust")
    out = []
    pts = [("ex1", P(-0.02, -0.12, 0.20)), ("ex2", P(0.05, 0.45, 0.185)), ("ex3", P(0.07, 1.25, 0.18)),
           ("ex4", P(0.09, 1.95, 0.19)), ("ex5", P(0.17, 2.52, 0.27)), ("ex6", P(0.30, 2.86, 0.25)),
           ("ex7", P(0.38, 3.04, 0.25)), ("ex8", P(0.42, 3.17, 0.235))]
    for name, title, gain, muff, val, fuel in (
            ("matrix_exhaust_diesel", "Escape de serie con catalizador de oxidacion (diesel)", -1.0, 0.7, 320, "diesel"),
            ("matrix_exhaust_petrol", "Escape de serie con catalizador (gasolina)", -1.0, 0.7, 300, "petrol"),
            ("matrix_exhaust_sport", "Silencioso deportivo", 3.0, 0.35, 450, "any"),
            ("matrix_exhaust_broken", "Escape con fuga / silencioso roto", 6.0, 0.05, 20, "any")):
        p = Part(name, "matrix_exhaust", title, value=val)
        nt = NodeTable(p, {"group": "matrix_exhaust", "nodeMaterial": "|NM_METAL", "selfCollision": False})
        # cada estacion: nodo del tubo (0,6 kg) + dos nodos auxiliares (0,5 kg) que forman con el una
        # seccion triangular: el escape es un prisma rigido (una escalera plana podia girar sobre el
        # tubo) con la misma masa total
        nt.props(nodeWeight=0.6)
        for n, pos in pts[:-1]:
            nt.node(n, pos)
        nt.props(nodeWeight=0.5, collision=False)
        for n, pos in pts[:-1]:
            sx = 1 if pos[0] > 0 else -1
            nt.node(n + "b", pos + P(-0.04 * sx, 0.0, 0.06))
            nt.node(n + "c", pos + P(0.05 * sx, 0.0, 0.03))
        nt.node(pts[-1][0] + "b", pts[-1][1] + P(-0.04, -0.02, 0.07), nodeWeight=0.3)
        nt.props(nodeWeight=0.5, collision=True)
        nt.node(pts[-1][0], pts[-1][1], afterFireAudioCoef=0.1 if fuel != "diesel" else 0.0,
                afterFireVisualCoef=0.1 if fuel != "diesel" else 0.0,
                exhaustAudioMufflingCoef=E("%.2f*(0.4+0.6*%s)" % (muff, hx)),
                exhaustAudioGainChange=E("%.1f+5*(1-%s)" % (gain, hx)))
        nt.end()
        bt = BeamTable(p)
        # nodos de 0,5-0,6 kg: rigidez y amortiguacion moderadas (los modos del prisma llegaban al
        # limite de estabilidad del integrador y el escape temblaba en el juego)
        bt.props(beamSpring=601000, beamDamp=30, beamDeform=E("9000*(0.5+0.5*%s)" % hx), beamStrength="FLT_MAX")
        chain = ["e5"] + [n for n, _ in pts]
        for a, b in zip(chain[:-1], chain[1:]):
            bt.beam(a, b, isExhaust="mainEngine")
        bt.comment("prisma triangular del tubo (nodos auxiliares b y c)")
        bt.props(beamSpring=401000, beamDamp=20)
        aux = [n + "b" for n, _ in pts[:-1]]
        auc = [n + "c" for n, _ in pts[:-1]]
        main = [n for n, _ in pts[:-1]]
        for k in range(len(aux)):
            bt.beam(main[k], aux[k])
            bt.beam(main[k], auc[k])
            bt.beam(aux[k], auc[k])
            if k + 1 < len(aux):
                bt.beam(aux[k], aux[k + 1])
                bt.beam(auc[k], auc[k + 1])
                bt.beam(main[k], aux[k + 1])
                bt.beam(aux[k], main[k + 1])
                bt.beam(main[k], auc[k + 1])
                bt.beam(auc[k], aux[k + 1])
        bt.beam(aux[-1], pts[-1][0])
        bt.beam(auc[-1], pts[-1][0])
        tip = pts[-1][0]
        for n in (tip, aux[-1], main[-1]):
            bt.beam(tip + "b", n)
        bt.comment("colgadores de goma")
        bt.props(beamSpring=101000, beamDamp=80, beamDeform=3000, beamStrength=E("6000*(0.6+0.4*%s)" % hx),
                 breakGroup="exhaust_hangers")
        for n, b in (("ex2", "fl0"), ("ex2", "fl0l"), ("ex3", "fl1"), ("ex3", "fl1l"), ("ex4", "fl3"), ("ex4", "fl3l"),
                     ("ex5", "rx2"), ("ex6", "fl5l"), ("ex6", "rr2l"), ("ex7", "rr3l"), ("ex7", "fl6l"), ("ex8", "rr3l")):
            bt.beam(n, b)
        bt.beam("ex1", "fsf2")
        bt.beam("ex1", "e2l")
        bt.props(breakGroup="")
        bt.end()
        p.table("flexbodies", FLEX).append(["matrix_exhaust", ["matrix_exhaust"], []])
        if "sport" in name or "broken" in name:
            p.dict("mainEngine")["torqueModExhaust"] = [["rpm", "torque"], [0, 0], [3000, 1 if "sport" in name else -2],
                                                        [5000, 2 if "sport" in name else -3], [7000, 2 if "sport" in name else -3]]
        out.append(p)
    return out


# --------------------------------------------------------------------------- transmisiones
def wheel_axles():
    """Palieres del tren motriz: salidas 1 y 2 del diferencial a las ruedas delanteras.
    Se rompen con las vigas fisicas axle_FL / axle_FR (semiejes)."""
    return [
        ["shaft", "wheelaxleFL", "differential_F", 1,
         {"connectedWheel": "FL", "breakTriggerBeam": "axle_FL", "uiName": "Palier delantero izquierdo", "friction": 0.5}],
        ["shaft", "wheelaxleFR", "differential_F", 2,
         {"connectedWheel": "FR", "breakTriggerBeam": "axle_FR", "uiName": "Palier delantero derecho", "friction": 0.5}],
    ]


def _gear_vars(g, final):
    rows = [["$gear_R", "range", ":1", "Transmision", g["reverse"], 0.5, 5, "Marcha atras", "Relacion de marcha atras", {"stepDis": 0.001}]]
    for i, r in enumerate(g["ratios"]):
        rows.append(["$gear_%d" % (i + 1), "range", ":1", "Transmision", r, 0.4, 5, "%da marcha" % (i + 1),
                     "Relacion de la marcha", {"stepDis": 0.001}])
    rows.append(["$finaldrive_F", "range", ":1", "Transmision", final, 2.5, 6.0, "Grupo final", "Relacion del diferencial",
                 {"stepDis": 0.001}])
    return rows


def _trans_nodes(part, mass, auto):
    nt = NodeTable(part, {"group": "matrix_transmission", "nodeMaterial": "|NM_METAL", "selfCollision": False})
    nt.props(nodeWeight=round(mass * 0.30, 2))
    nt.node("tra1", P(0.22, -0.06, 0.30))
    nt.props(nodeWeight=round(mass * 0.22, 2))
    nt.node("tra3", P(0.33, -0.26, 0.62 if not auto else 0.64))
    nt.node("tra4", P(0.40, -0.32, 0.36))
    nt.props(nodeWeight=round(mass * 0.13, 2))
    nt.node("tra2l", P(0.30, -0.04, 0.29))
    nt.node("tra2r", P(-0.22, -0.04, 0.28))
    nt.end()
    bt = BeamTable(part)
    bt.props(beamSpring=6001000, beamDamp=180, beamDeform=150000, beamStrength="FLT_MAX")
    for a in ("tra1", "tra3", "tra4", "tra2l"):
        for b in ("e1l", "e2l", "e3l", "e4l"):
            bt.beam(a, b)
    bt.beam("tra1", "tra3")
    bt.beam("tra1", "tra4")
    bt.beam("tra3", "tra4")
    bt.beam("tra2l", "tra1")
    bt.beam("tra2l", "tra4")
    bt.beam("tra2l", "tra3")
    bt.comment("arbol intermedio (soporte en el bloque) para el semieje derecho")
    for b in ("e1r", "e2r", "e2l", "tra1"):
        bt.beam("tra2r", b)
    bt.end()
    hs = BeamTable(part)
    hs.comment("semiejes (palieres) con juntas homocineticas")
    hs.props(beamType="|BOUNDED", beamLongBound=0.06, beamShortBound=0.06, beamSpring=0, beamDamp=0,
             beamDeform=6000, beamStrength=9000, beamLimitSpring=4001000, beamLimitDamp=100,
             breakGroupType=1, breakGroup="wheel_FL", optional=True)
    hs.beam("fw1l", "tra2l", name="axle_FL")
    hs.props(breakGroup="wheel_FR")
    hs.beam("fw1r", "tra2r", name="axle_FR")
    hs.props(optional=False, breakGroup="", breakGroupType=0, beamLimitSpring=0, beamLimitDamp=0,
             beamType="|NORMAL", beamLongBound=1, beamShortBound=1)


def manual_transmission(name, gkey, title, final, clutch_mass, flywheel_inertia, val, shifts):
    g = spec.GEARBOXES[gkey]
    hc, hg = C.h("clutch"), C.h("gearbox")
    p = Part(name, name.rsplit("_", 1)[0] if name.endswith(("_16", "_18")) else name, title, value=val)
    p.sections["slotType"] = shifts["slot"]
    p.variables(_gear_vars(g, final))
    pt = p.table("powertrain", PT)
    pt.append(["frictionClutch", "clutch", "mainEngine", 1])
    pt.append(["manualGearbox", "gearbox", "clutch", 1])
    pt.append(["torsionReactor", "torsionReactorF", "gearbox", 1, {"gearRatio": "$finaldrive_F"}])
    pt.append(["differential", "differential_F", "torsionReactorF", 1,
               {"diffType": "open", "gearRatio": 1, "friction": E("4*(1+0.5*(1-%s))" % hg), "uiName": "Diferencial delantero",
                "defaultVirtualInertia": 0.1}])
    pt.extend(wheel_axles())
    gb = p.dict("gearbox")
    gb["uiName"] = "Caja de cambios %s" % g["name"].split()[2]
    gb["gearRatios"] = ["$=-$gear_R", 0] + ["$gear_%d" % (i + 1) for i in range(len(g["ratios"]))]
    gb["friction"] = E("2.2*(1+0.8*(1-%s))" % hg)
    gb["gearboxNode:"] = ["tra1"]
    gb["gearDamageThreshold"] = E("3000*(0.35+0.65*%s)" % hg)
    cl = p.dict("clutch")
    cl["uiName"] = "Embrague monodisco en seco"
    cl["additionalEngineInertia"] = flywheel_inertia
    cl["clutchMass"] = clutch_mass
    cl["warningTemp"] = E("240*(0.7+0.3*%s)" % hc)
    cl["maxSafeClutchTemp"] = E("330*(0.55+0.45*%s)" % hc)
    cl["clutchOverheatRange"] = 100
    cl["maxClutchTemp"] = E("560*(0.7+0.3*%s)" % hc)
    cl["clutchFreePlay"] = E("0.25+0.5*(1-%s)" % hc)
    p.set("torsionReactorF", {"torqueReactionNodes:": ["e1l", "tra1", "e2r"]})
    vc = p.dict("vehicleController")
    vc["calculateOptimalLoadShiftPoints"] = True
    vc["shiftDownRPMOffsetCoef"] = 1.2
    vc["lowShiftDownRPM"] = shifts["down"]
    vc["lowShiftUpRPM"] = shifts["up"]
    _trans_nodes(p, 40.0 if gkey == "m5cf2" else 36.0, False)
    p.table("flexbodies", FLEX).extend([
        ["matrix_gearbox_manual", ["matrix_transmission", "matrix_engine"], []],
        ["matrix_halfshaft_FL", ["matrix_transmission", "matrix_engine", "wheelhub_FL"], []],
        ["matrix_halfshaft_FR", ["matrix_transmission", "matrix_engine", "wheelhub_FR"], []],
    ])
    pr = p.table("props", PROPS)
    pr.append(["clutch", "matrix_pedal_clutch", REF_PEDALS[0], REF_PEDALS[1], REF_PEDALS[2], {"x": 0, "y": 0, "z": 0},
               {"x": -18, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, 0, 1, {"baseTranslationGlobal": _d(PEDALS["clutch"])}])
    pr.append(["nop", "matrix_shifter_manual", REF_CONSOLE[0], REF_CONSOLE[1], REF_CONSOLE[2], {"x": 0, "y": 0, "z": 0},
               {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, 0, 1, {"baseTranslationGlobal": _d(SHIFTER_BASE)}])
    return p


def automatic_transmission(name, gkey, title, final, val, slot, lockup_rpm):
    g = spec.GEARBOXES[gkey]
    hg = C.h("gearbox")
    p = Part(name, slot, title, value=val)
    p.variables(_gear_vars(g, final))
    pt = p.table("powertrain", PT)
    pt.append(["torqueConverter", "torqueConverter", "mainEngine", 1])
    pt.append(["automaticGearbox", "gearbox", "torqueConverter", 1])
    pt.append(["torsionReactor", "torsionReactorF", "gearbox", 1, {"gearRatio": "$finaldrive_F"}])
    pt.append(["differential", "differential_F", "torsionReactorF", 1,
               {"diffType": "open", "gearRatio": 1, "friction": 4, "uiName": "Diferencial delantero", "defaultVirtualInertia": 0.1}])
    pt.extend(wheel_axles())
    gb = p.dict("gearbox")
    gb["uiName"] = "Caja automatica %s" % gkey.upper()
    gb["gearRatios"] = ["$=-$gear_R", 0] + ["$gear_%d" % (i + 1) for i in range(len(g["ratios"]))]
    gb["parkLockTorque"] = 2500
    gb["oneWayViscousCoef"] = 25
    gb["friction"] = E("4.5*(1+0.8*(1-%s))" % hg)
    gb["gearboxNode:"] = ["tra1"]
    tc = p.dict("torqueConverter")
    tc["uiName"] = "Convertidor de par"
    tc["converterDiameter"] = 0.24
    tc["converterStiffness"] = 11
    tc["couplingAVRatio"] = 0.88
    tc["stallTorqueRatio"] = 2.0
    tc["lockupClutchTorque"] = E("%d*(0.6+0.4*%s)" % (260 if gkey == "f4a42" else 220, hg))
    tc["additionalEngineInertia"] = 0.06
    p.set("torsionReactorF", {"torqueReactionNodes:": ["e1l", "tra1", "e2r"]})
    vc = p.dict("vehicleController")
    vc["automaticModes"] = "PRND321"
    vc["defaultAutomaticMode"] = "N"
    vc["torqueConverterLockupRPM"] = lockup_rpm
    vc["torqueConverterLockupMinGear"] = 3
    vc["torqueConverterLockupRange"] = 250
    vc["lowShiftDownRPM"] = [0, 0, 0, 1350, 1500, 1600]
    vc["lowShiftUpRPM"] = [0, 0, 2300, 2400, 2500]
    vc["minGearChangeTime"] = 0.35
    vc["maxGearChangeTime"] = 0.9
    vc["throttleCoefWhileShifting"] = 0.8
    _trans_nodes(p, {"a4af3": 57.0, "f4a42": 63.0}[gkey], True)
    p.table("flexbodies", FLEX).extend([
        ["matrix_gearbox_auto", ["matrix_transmission", "matrix_engine"], []],
        ["matrix_halfshaft_FL", ["matrix_transmission", "matrix_engine", "wheelhub_FL"], []],
        ["matrix_halfshaft_FR", ["matrix_transmission", "matrix_engine", "wheelhub_FR"], []],
    ])
    pr = p.table("props", PROPS)
    pr.append(["nop", "matrix_shifter_auto", REF_CONSOLE[0], REF_CONSOLE[1], REF_CONSOLE[2], {"x": 0, "y": 0, "z": 0},
               {"x": 0, "y": 0, "z": 0}, {"x": 0, "y": 0, "z": 0}, 0, 1, 0, 1, {"baseTranslationGlobal": _d(SHIFTER_BASE)}])
    return p


def transmission_parts():
    out = []
    diesel_shift = {"slot": "matrix_transmission_diesel", "down": [0, 0, 0, 1150, 1250, 1300, 1350],
                    "up": [0, 0, 1900, 1950, 2000, 2000]}
    out.append(manual_transmission("matrix_transmission_m5cf2", "m5cf2", "Manual 5 velocidades M5CF2 (diesel)",
                                   spec.GEARBOXES["m5cf2"]["final_drive"], 6.5, 0.09, 1400, diesel_shift))
    for fam, slot in (("16", "matrix_transmission_g4ed"), ("18", "matrix_transmission_g4gb")):
        sh = {"slot": slot, "down": [0, 0, 0, 1400, 1550, 1650, 1700], "up": [0, 0, 2700, 2800, 2800, 2800]}
        out.append(manual_transmission("matrix_transmission_m5bf2_%s" % fam, "m5bf2", "Manual 5 velocidades M5BF2",
                                       spec.GEARBOXES["m5bf2"]["final_drive"], 5.5, 0.06, 1200, sh))
    out.append(automatic_transmission("matrix_transmission_a4af3", "a4af3", "Automatica 4 velocidades A4AF3 (1.6)",
                                      spec.GEARBOXES["a4af3"]["final_drive"], 1800, "matrix_transmission_g4ed", 1650))
    out.append(automatic_transmission("matrix_transmission_f4a42", "f4a42", "Automatica 4 velocidades F4A42 (1.8)",
                                      spec.GEARBOXES["f4a42"]["final_drive"], 2000, "matrix_transmission_g4gb", 1600))
    return out


def all_parts():
    parts = []
    for key in spec.ENGINES:
        parts.append(engine_part(key))
        parts.extend(ecu_parts(key))
        if spec.ENGINES[key]["fuel"] == "diesel":
            parts.append(turbo_part(key))
    parts.append(enginemounts_part())
    parts.extend(intake_parts())
    parts.extend(sound_parts())
    parts.extend(radiator_parts())
    parts.append(battery_part())
    parts.extend(fueltank_part())
    parts.extend(exhaust_parts())
    parts.extend(transmission_parts())
    return parts
