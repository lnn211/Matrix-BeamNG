"""
Llantas y neumaticos del Matrix.

Llantas: acero 5,5Jx14 con tapacubos (GL), aleacion 5,5Jx15 de 7 radios (GLS / GLS
Full) y aleacion 6Jx15 (1.8 GLS). ET alta (radio de pivotamiento -1,4 mm), 4x114,3.

Neumaticos: medidas de serie (185/65R14, 195/55R15, 195/60R15, 205/55R15) x tipo
(OEM verano, premium verano, economico, invierno, 4 estaciones). Cada pieza expone
en Tuning la presion, la profundidad de dibujo (mm) y la antiguedad (anos): con
la edad la goma se endurece ("cristaliza"), pierde agarre y el flanco se agrieta.
"""
from . import spec
from .jbeamio import Part
from .suspension import HALF_TRACK, WZ, YR

TIRE_TYPES = {
    # fc, sfc, tread, noLoad, fullLoad, slope, softness, stiffness, tread_new_mm, value, nombre
    "oem":      (1.00, 0.96, 0.70, 1.30, 0.40, 0.00019, 0.65, 1.00, 8.0, 260, "OEM verano (Hankook/Kumho de serie)"),
    "premium":  (1.06, 1.00, 0.68, 1.36, 0.44, 0.00018, 0.70, 1.06, 8.0, 420, "Premium verano"),
    "budget":   (0.92, 0.86, 0.72, 1.22, 0.34, 0.00021, 0.52, 0.90, 7.5, 150, "Economico / gama baja"),
    "winter":   (0.90, 0.84, 0.90, 1.22, 0.36, 0.00021, 0.85, 0.84, 9.0, 330, "Invierno (laminillas, 3PMSF)"),
    "allseason": (0.96, 0.92, 0.80, 1.26, 0.38, 0.00020, 0.72, 0.93, 8.5, 340, "Todas las estaciones (M+S)"),
}

TIRE_SIZES = {
    "185_65_14": ("185/65R14", 14, 7.3),
    "195_55_15": ("195/55R15", 15, 7.8),
    "195_60_15": ("195/60R15", 15, 8.0),
    "205_55_15": ("205/55R15", 15, 8.3),
}

WHEELS = {
    # nombre: (titulo, diametro_in, ancho_in, masa_kg, malla, tapacubos, valor, escala_x)
    "14_steel": ("Llanta de acero 5,5Jx14 con tapacubos (GL)", 14, 5.5, 6.6, "matrix_wheel_14_steel", True, 90, 1.0),
    "15_alloy": ("Llanta de aleacion 5,5Jx15 7 radios (GLS)", 15, 5.5, 7.1, "matrix_wheel_15_alloy", False, 380, 1.0),
    "15_alloy6": ("Llanta de aleacion 6Jx15 7 radios (1.8 GLS)", 15, 6.0, 7.4, "matrix_wheel_15_alloy", False, 420, 1.09),
}

FLEX = ["mesh", "[group]:", "nonFlexMaterials"]
PW = ["name", "hubGroup", "group", "node1:", "node2:", "nodeS", "nodeArm:", "wheelDir"]


def _positions(axle):
    y = 0.0 if axle == "F" else YR
    return [("%sL" % axle, {"x": HALF_TRACK, "y": y, "z": WZ}, {"x": 0, "y": 0, "z": 0}),
            ("%sR" % axle, {"x": -HALF_TRACK, "y": y, "z": WZ}, {"x": 0, "y": 0, "z": 180})]


def wheel_part(key, axle):
    title, dia, width, mass, mesh, hubcap, value, sx = WHEELS[key]
    name = "matrix_wheel_%s_%s" % (key, axle)
    part = Part(name, "matrix_wheel_%s" % axle, title, value=value)
    part.slots([["matrix_tire_%s_%d" % (axle, dia), "matrix_tire_%s_%s_oem" % (axle, "185_65_14" if dia == 14 else "195_55_15"),
                 "Neumaticos %s" % ("delanteros" if axle == "F" else "traseros")]]
               + ([["matrix_hubcap_%s" % axle, "matrix_hubcap_%s" % axle, "Tapacubos"]] if hubcap else []))
    pw = part.table("pressureWheels", PW)
    pw.append({"disableMeshBreaking": False, "disableHubMeshBreaking": False, "hasTire": False})
    hub_r = dia * 0.0254 / 2 + 0.012
    pw.append({"hubRadius": round(hub_r, 4)})
    pw.append({"hubWidth": round(width * 0.0254 + 0.012, 4)})
    pw.append({"wheelOffset": 0.0})
    pw.append({"numRays": 16})
    # valores del ejemplo oficial de BeamNG: con bujes mas ligeros o mas rigidos la rueda vibra a
    # 2000 Hz, rompe sus vigas al aparecer y el juego oculta la llanta y el neumatico. Parte de la
    # masa del neumatico (talon y flanco) se lleva al buje, como recomienda la documentacion.
    pw.append({"hubTreadBeamSpring": 601000, "hubTreadBeamDamp": 5})
    pw.append({"hubPeripheryBeamSpring": 601000, "hubPeripheryBeamDamp": 5})
    pw.append({"hubSideBeamSpring": 701000, "hubSideBeamDamp": 5})
    pw.append({"hubNodeWeight": round(max(0.40, (mass + 0.55 * 7.8) / 32.0), 3)})
    pw.append({"hubNodeMaterial": "|NM_METAL"})
    pw.append({"hubFrictionCoef": 0.5})
    steel = "steel" in key
    pw.append({"hubBeamDeform": 20000 if steel else 15000, "hubBeamStrength": 80000 if steel else 66000})
    fb = part.table("flexbodies", FLEX)
    for code, pos, rot in _positions(axle):
        row = {"pos": pos, "rot": rot}
        if sx != 1.0:
            row["scale"] = {"x": sx, "y": 1, "z": 1}
        fb.append([mesh, ["wheel_%s" % code, "wheelhub_%s" % code], [], row])
    return part


def hubcap_part(axle):
    part = Part("matrix_hubcap_%s" % axle, "matrix_hubcap_%s" % axle, "Tapacubos de plastico Hyundai (14\")", value=40)
    pw = part.table("pressureWheels", PW)
    pw.append({"enableHubcaps": True})
    pw.append({"hubcapSelfCollision": True})
    pw.append({"hubcapCollision": True})
    pw.append({"enableExtraHubcapBeams": True})
    pw.append({"hubcapOffset": -0.03})
    pw.append({"hubcapWidth": -0.025})
    pw.append({"hubcapRadius": 0.17})
    pw.append({"hubcapBeamSpring": 121000, "hubcapBeamDamp": 4})
    pw.append({"hubcapBeamDeform": 3500, "hubcapBeamStrength": 15000})
    pw.append({"hubcapAttachBeamSpring": 121000, "hubcapAttachBeamDamp": 8})
    pw.append({"hubcapAttachBeamDeform": 1200, "hubcapAttachBeamStrength": 1800})
    pw.append({"hubcapSupportBeamDeform": 2500, "hubcapSupportBeamStrength": 5000})
    pw.append({"hubcapNodeWeight": 0.05})
    pw.append({"hubcapCenterNodeWeight": 0.05})
    pw.append({"hubcapNodeMaterial": "|NM_PLASTIC"})
    pw.append({"hubcapFrictionCoef": 0.7})
    fb = part.table("flexbodies", FLEX)
    for code, pos, rot in _positions(axle):
        fb.append(["matrix_hubcap_14in", ["hubcap_%s" % code], [], {"pos": pos, "rot": rot}])
    return part


def tire_part(size_key, ttype, axle):
    label, dia, mass = TIRE_SIZES[size_key]
    t = spec.TIRES[label]
    fc, sfc, tread, nl, fl, slope, soft, stiff, tread_new, value, tname = TIRE_TYPES[ttype]
    A = axle
    name = "matrix_tire_%s_%s_%s" % (A, size_key, ttype)
    part = Part(name, "matrix_tire_%s_%d" % (A, dia), "%s %s" % (label, tname), value=value)
    cat = "Neumaticos"
    sub = "Delanteros" if A == "F" else "Traseros"
    part.variables([
        ["$tirepressure_%s" % A, "range", "psi", cat, 30.5, 10, 50, "Presion",
         "Presion en frio (Hyundai: 210-217 kPa = 30,5-31,5 psi)", {"stepDis": 0.5, "subCategory": sub}],
        ["$tiretread_%s" % A, "range", "mm", cat, tread_new, 0.5, tread_new, "Profundidad de dibujo",
         "Nuevo = %.1f mm. Minimo legal 1,6 mm. Afecta sobre todo a mojado, nieve y tierra." % tread_new,
         {"stepDis": 0.1, "subCategory": sub}],
        ["$tireage_%s" % A, "range", "anos", cat, 0, 0, 20, "Antiguedad del neumatico",
         "Con los anos la goma se endurece (cristaliza): menos agarre y mas chirrido.",
         {"stepDis": 0.5, "subCategory": sub}],
    ])
    T = "clamp(($tiretread_%s-1.0)/%.2f, 0, 1)" % (A, tread_new - 1.0)
    H = "clamp(($tireage_%s-4)*0.04, 0, 0.5)" % A
    radius = spec.tire_radius(label)
    width = t["width"]
    aspect = t["aspect"]
    side_k = {0.65: 640, 0.60: 700, 0.55: 780}[aspect]
    pw = part.table("pressureWheels", PW)
    pw.append({"hasTire": True})
    pw.append({"enableTireReinfBeams": False})
    pw.append({"enableTireLbeams": True})
    pw.append({"enableTireSideReinfBeams": False})
    pw.append({"enableTreadReinfBeams": True})
    pw.append({"enableTirePeripheryReinfBeams": True})
    pw.append({"radius": round(radius, 4)})
    pw.append({"tireWidth": round(width * 0.93, 4)})
    S = stiff
    pw.append({"wheelSideBeamSpring": "$=$tirepressure_%s*%d" % (A, round(side_k * S)), "wheelSideBeamDamp": 20})
    pw.append({"wheelSideBeamSpringExpansion": round(300000 * S), "wheelSideBeamDampExpansion": 30})
    pw.append({"wheelSideTransitionZone": 0.09, "wheelSideBeamPrecompression": 0.98})
    pw.append({"wheelSideReinfBeamSpring": round(9000 * S), "wheelSideReinfBeamDamp": 15})
    pw.append({"wheelSideReinfBeamSpringExpansion": round(60000 * S), "wheelSideReinfBeamDampExpansion": 15})
    pw.append({"wheelReinfBeamSpring": round(17000 * S), "wheelReinfBeamDamp": 140})
    pw.append({"wheelReinfBeamDampCutoffHz": 500, "wheelReinfBeamPrecompression": 0.98})
    pw.append({"wheelTreadBeamSpring": "$=%d*(1.08-0.08*%s)" % (round(58000 * S), T), "wheelTreadBeamDamp": 50})
    pw.append({"wheelTreadBeamDampCutoffHz": 500, "wheelTreadBeamPrecompression": 0.98})
    pw.append({"wheelTreadReinfBeamSpring": round(130000 * S), "wheelTreadReinfBeamDamp": 28})
    pw.append({"wheelTreadReinfBeamDampCutoffHz": 500, "wheelTreadReinfBeamPrecompression": 0.98})
    pw.append({"wheelPeripheryBeamSpring": round(42000 * S), "wheelPeripheryBeamDamp": 23})
    pw.append({"wheelPeripheryBeamDampCutoffHz": 500, "wheelPeripheryBeamPrecompression": 0.98})
    pw.append({"wheelPeripheryReinfBeamSpring": round(100000 * S), "wheelPeripheryReinfBeamDamp": 23})
    pw.append({"wheelPeripheryReinfBeamDampCutoffHz": 500, "wheelPeripheryReinfBeamPrecompression": 0.98})
    # ~45 % de la masa del neumatico en la banda (como el ejemplo oficial: 0,11 kg/nodo); el resto
    # (talones y flancos) va en los nodos del buje (hubNodeWeight de la llanta)
    # (minimo 0,125 kg: con neumaticos pequenos los nodos de 0,10 kg vibraban al limite)
    pw.append({"nodeWeight": round(max(0.125, mass * 0.45 / 32.0), 4)})
    pw.append({"nodeMaterial": "|NM_RUBBER"})
    pw.append({"triangleCollision": False})
    pw.append({"pressurePSI": "$tirepressure_%s" % A})
    pw.append({"maxPressurePSI": 60})
    pw.append({"dragCoef": 5})
    pw.append({"frictionCoef": "$=%.3f*(1.02-0.02*%s)*(1-0.5*%s)" % (fc, T, H)})
    pw.append({"slidingFrictionCoef": "$=%.3f*(0.97+0.03*%s)*(1-0.6*%s)" % (sfc, T, H)})
    pw.append({"treadCoef": "$=%.3f*(0.30+0.70*%s)" % (tread, T)})
    pw.append({"noLoadCoef": "$=%.3f*(1-0.25*%s)" % (nl, H)})
    pw.append({"loadSensitivitySlope": slope})
    pw.append({"fullLoadCoef": fl})
    pw.append({"softnessCoef": "$=%.3f*(1-0.8*%s)" % (soft, H)})
    pw.append({"stribeckExponent": 1.75})
    # resistencia estructural fija (ejemplo oficial de BeamNG): con valores mas bajos un neumatico
    # viejo o gastado revienta solo al aparecer. La edad y el dibujo actuan sobre agarre y tacto.
    pw.append({"wheelSideBeamDeform": 11000, "wheelSideBeamStrength": 15000})
    pw.append({"wheelTreadBeamDeform": 10000, "wheelTreadBeamStrength": 13000})
    pw.append({"wheelPeripheryBeamDeform": 40000, "wheelPeripheryBeamStrength": 40000})
    fb = part.table("flexbodies", FLEX)
    mesh = "matrix_tire_%s_mesh" % size_key
    for code, pos, rot in _positions(A):
        fb.append([mesh, ["wheel_%s" % code, "tire_%s" % code], [], {"pos": pos, "rot": rot}])
    return part


def all_parts():
    parts = []
    for axle in ("F", "R"):
        for key in WHEELS:
            parts.append(wheel_part(key, axle))
        parts.append(hubcap_part(axle))
        for size_key in TIRE_SIZES:
            for ttype in TIRE_TYPES:
                parts.append(tire_part(size_key, ttype, axle))
    return parts
