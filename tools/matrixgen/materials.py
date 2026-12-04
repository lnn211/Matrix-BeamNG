"""
Materiales PBR (formato v1.5 de BeamNG) para las mallas proxy del Matrix.

No se usan texturas propias: cada material se define con factores (color base,
metalico, rugosidad, opacidad, emisivo en nits). La pintura usa la paleta comun de
BeamNG (/vehicles/common/nullcolormaskR.color.png), de modo que toma el color 1 de
la configuracion/pintura elegida en el juego, con su metalizado y barniz.

Los materiales "clave" del glowMap (los que llevan las mallas) se definen como copia
del estado "off" para que la malla se vea correcta aunque el glowMap aun no se haya
aplicado (la documentacion indica que ya no son obligatorios, pero no estorban).
"""
import copy
import json

PAINT_MASK = "/vehicles/common/nullcolormaskR.color.png"

# nombre -> (color base RGBA, metalico, rugosidad, extras)
BASE = {
    # chapa: el color, metalizado y rugosidad vienen de la pintura elegida (paleta, canal R)
    "matrix_paint": ((1, 1, 1, 1), 1.0, 1.0, {"palette": True, "clearCoat": (1.0, 0.03), "doubleSided": True}),
    # plasticos y gomas exteriores
    "matrix_trim_black": ((0.025, 0.025, 0.027, 1), 0.0, 0.62, {"doubleSided": True}),
    "matrix_trim_grey": ((0.10, 0.10, 0.105, 1), 0.0, 0.70, {"doubleSided": True}),
    "matrix_grille": ((0.015, 0.015, 0.017, 1), 0.0, 0.35, {"doubleSided": True}),
    "matrix_roofrail": ((0.48, 0.49, 0.51, 1), 1.0, 0.45, {}),          # aluminio anodizado mate
    "matrix_chrome": ((0.90, 0.90, 0.91, 1), 1.0, 0.10, {}),
    "matrix_plate": ((0.86, 0.86, 0.84, 1), 0.0, 0.45, {}),
    "matrix_rubber": ((0.025, 0.025, 0.025, 1), 0.0, 0.85, {"doubleSided": True}),
    "matrix_rubber_red": ((0.30, 0.04, 0.03, 1), 0.0, 0.80, {}),
    "matrix_underbody": ((0.06, 0.06, 0.06, 1), 0.0, 0.88, {"doubleSided": True}),
    # mecanica
    "matrix_alu": ((0.72, 0.72, 0.73, 1), 1.0, 0.38, {}),
    "matrix_metal": ((0.55, 0.55, 0.56, 1), 1.0, 0.45, {}),
    "matrix_metal_dark": ((0.035, 0.035, 0.038, 1), 0.0, 0.55, {}),    # acero pintado de negro
    "matrix_spring": ((0.025, 0.025, 0.028, 1), 0.0, 0.45, {}),        # muelle pintado
    "matrix_exhaust": ((0.33, 0.31, 0.28, 1), 1.0, 0.62, {}),
    "matrix_brakedisc": ((0.45, 0.45, 0.46, 1), 1.0, 0.50, {}),
    "matrix_caliper": ((0.10, 0.10, 0.105, 1), 0.0, 0.55, {}),         # fundicion pintada
    "matrix_engine_cover": ((0.035, 0.035, 0.04, 1), 0.0, 0.50, {}),
    "matrix_battery_case": ((0.04, 0.04, 0.045, 1), 0.0, 0.60, {}),
    # ruedas
    "matrix_tire": ((0.035, 0.035, 0.035, 1), 0.0, 0.90, {}),
    "matrix_wheel_steel": ((0.055, 0.055, 0.06, 1), 0.0, 0.50, {}),    # acero pintado
    "matrix_wheel_alloy": ((0.62, 0.63, 0.65, 1), 1.0, 0.30, {"clearCoat": (1.0, 0.05)}),
    "matrix_hubcap": ((0.58, 0.59, 0.61, 1), 1.0, 0.45, {}),           # plastico con pintura plata
    # cristales
    "matrix_glass": ((0.05, 0.075, 0.07, 1), 0.75, 0.0, {"glass": 0.28}),
    # cara interior de los cristales: reflejos negros (BlackSkyCubemap), como recomienda la guia oficial
    "matrix_glass_int": ((0.05, 0.075, 0.07, 1), 0.75, 0.0, {"glass": 0.062, "cubemap": "BlackSkyCubemap"}),
    "matrix_glass_dmg": ((0.55, 0.60, 0.60, 1), 0.75, 0.55, {"glass": 0.75, "doubleSided": True}),
    "matrix_mirrorglass": ((0.85, 0.85, 0.85, 1), 1.0, 0.02, {}),
    "matrix_headlight_lens": ((0.92, 0.92, 0.92, 1), 0.75, 0.0, {"glass": 0.10, "doubleSided": True}),
    # opticas (estado apagado / encendido; emisivo en nits)
    "matrix_headlight_reflector": ((0.80, 0.80, 0.80, 1), 1.0, 0.10, {}),
    "matrix_headlight_reflector_on": ((0.80, 0.80, 0.80, 1), 1.0, 0.10, {"emissive": ((1.0, 0.96, 0.88), 20000)}),
    "matrix_headlight_reflector_on_intense": ((0.80, 0.80, 0.80, 1), 1.0, 0.10, {"emissive": ((1.0, 0.97, 0.92), 40000)}),
    "matrix_signal_amber": ((0.70, 0.33, 0.02, 1), 0.0, 0.15, {}),
    "matrix_signal_amber_on": ((0.70, 0.33, 0.02, 1), 0.0, 0.15, {"emissive": ((1.0, 0.42, 0.02), 5000)}),
    "matrix_taillight": ((0.40, 0.015, 0.015, 1), 0.0, 0.10, {}),
    "matrix_taillight_on": ((0.40, 0.015, 0.015, 1), 0.0, 0.10, {"emissive": ((1.0, 0.03, 0.02), 700)}),
    "matrix_taillight_on_intense": ((0.40, 0.015, 0.015, 1), 0.0, 0.10, {"emissive": ((1.0, 0.03, 0.02), 4500)}),
    "matrix_reverse": ((0.85, 0.85, 0.85, 1), 0.0, 0.10, {}),
    "matrix_reverse_on": ((0.85, 0.85, 0.85, 1), 0.0, 0.10, {"emissive": ((1.0, 1.0, 1.0), 5000)}),
    # instrumentacion
    "matrix_gauges": ((0.02, 0.02, 0.022, 1), 0.0, 0.30, {}),
    "matrix_gauges_on": ((0.02, 0.02, 0.022, 1), 0.0, 0.30, {"emissive": ((0.80, 0.88, 1.0), 35)}),
    "matrix_gauges_marks": ((0.90, 0.90, 0.90, 1), 0.0, 0.40, {}),
    "matrix_needle": ((0.95, 0.30, 0.03, 1), 0.0, 0.40, {"emissive": ((1.0, 0.35, 0.05), 25)}),
    "matrix_radio_lcd": ((0.02, 0.03, 0.02, 1), 0.0, 0.20, {"emissive": ((0.35, 1.0, 0.65), 90)}),
    "matrix_invis": ((0, 0, 0, 0), 0.0, 1.0, {"invisible": True}),
    "matrix_telltale_green": ((0.02, 0.2, 0.02, 1), 0.0, 0.3, {"emissive": ((0.1, 1.0, 0.2), 300)}),
    "matrix_telltale_blue": ((0.02, 0.05, 0.3, 1), 0.0, 0.3, {"emissive": ((0.1, 0.3, 1.0), 300)}),
    "matrix_telltale_amber": ((0.3, 0.15, 0.01, 1), 0.0, 0.3, {"emissive": ((1.0, 0.55, 0.02), 300)}),
    "matrix_telltale_red": ((0.3, 0.02, 0.02, 1), 0.0, 0.3, {"emissive": ((1.0, 0.05, 0.03), 300)}),
    # interior
    "matrix_interior_dark": ((0.045, 0.045, 0.05, 1), 0.0, 0.75, {"doubleSided": True}),
    "matrix_interior_grey": ((0.20, 0.20, 0.21, 1), 0.0, 0.80, {"doubleSided": True}),
    "matrix_trim_silver": ((0.50, 0.51, 0.53, 1), 1.0, 0.50, {"doubleSided": True}),   # plastico pintado plata
    "matrix_fabric_gls": ((0.15, 0.16, 0.20, 1), 0.0, 0.95, {"doubleSided": True}),
    "matrix_fabric_gl": ((0.17, 0.17, 0.17, 1), 0.0, 0.95, {"doubleSided": True}),
    "matrix_leather": ((0.035, 0.035, 0.035, 1), 0.0, 0.55, {}),
    "matrix_gaiter": ((0.03, 0.03, 0.03, 1), 0.0, 0.60, {"doubleSided": True}),
    "matrix_carpet": ((0.055, 0.055, 0.06, 1), 0.0, 1.00, {"doubleSided": True}),
    "matrix_headliner": ((0.52, 0.52, 0.50, 1), 0.0, 0.95, {"doubleSided": True}),
}

# alias: material de la malla -> material del que copia la definicion
ALIAS = {
    "matrix_fabric": "matrix_fabric_gls",          # sustituido por materialOverride segun acabado
    "matrix_trim_center": "matrix_trim_silver",    # idem (GLS plata / GL negro)
}


def _stage(color, metal, rough, ex):
    st = {"baseColorFactor": [round(float(c), 4) for c in color], "metallicFactor": metal, "roughnessFactor": rough}
    if ex.get("palette"):
        st["colorPaletteMap"] = PAINT_MASK
    if "clearCoat" in ex:
        st["clearCoatFactor"], st["clearCoatRoughnessFactor"] = ex["clearCoat"]
    if "glass" in ex:
        st["opacityFactor"] = ex["glass"]
    if ex.get("invisible"):
        st["opacityFactor"] = 0.0
    if "emissive" in ex:
        col, nits = ex["emissive"]
        st["emissiveFactor"] = [float(c) for c in col]
        st["emissiveIntensityNits"] = nits
    return st


def material(name, spec):
    color, metal, rough, ex = spec
    m = {
        "name": name,
        "mapTo": name,
        "class": "Material",
        "Stages": [_stage(color, metal, rough, ex), {}, {}, {}],
        "activeLayers": 1,
        "dynamicCubemap": True,
        "materialTag0": "beamng",
        "materialTag1": "vehicle",
        "version": 1.5,
    }
    if ex.get("cubemap"):
        m["cubemap"] = ex["cubemap"]
        del m["dynamicCubemap"]
    if ex.get("doubleSided"):
        m["doubleSided"] = True
    if "glass" in ex or ex.get("invisible"):
        # cristal de una cara: la exterior refleja el entorno y la interior (matrix_glass_int) no
        m["translucent"] = True
        m["translucentBlendOp"] = "PreMulAlpha"
        m["translucentRecvShadows"] = True
        m["castShadows"] = False
        if ex.get("invisible"):
            m["doubleSided"] = True
    return m


def build(used, glowmap=None):
    """`used`: materiales que aparecen en las mallas. Devuelve (dict, faltantes)."""
    out = {}
    missing = []

    def add(name, src=None):
        if name in out:
            return
        key = src or name
        if key in BASE:
            out[name] = material(name, BASE[key])
        elif key in ALIAS:
            out[name] = material(name, BASE[ALIAS[key]])
        else:
            missing.append(name)

    for name in BASE:
        add(name)
    glowmap = glowmap or {}
    for key, g in glowmap.items():
        for st in ("off", "on", "on_intense"):
            if st in g:
                add(g[st])
        add(key, g.get("off"))
    for name in sorted(used):
        add(name)
    return out, missing


def colors_for_dae():
    """Colores difusos (solo para programas de modelado que abran los .dae)."""
    col = {}
    for name, (c, metal, rough, ex) in BASE.items():
        col[name] = tuple(c[:3]) if not ex.get("palette") else (0.25, 0.30, 0.45)
    for a, b in ALIAS.items():
        col[a] = col[b]
    return col


def write(path, mats):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(mats, f, indent=2, sort_keys=False)
        f.write("\n")
