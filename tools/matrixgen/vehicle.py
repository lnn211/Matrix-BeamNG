"""
Ensamblado del vehiculo: pieza principal, arbol de slots y escritura de los .jbeam.
"""
import os
from . import spec, body, closures, exterior, suspension, wheels, powertrain, interior
from . import rigidify
from . import condition as C
from .builder import NODES
from .jbeamio import Part, write_jbeam

MODEL = "hyundai_matrix"

HEADER = """Hyundai Matrix (FC) 2001-2010 para BeamNG.drive 0.40
Fichero GENERADO por tools/build.py a partir de tools/matrixgen/*.py.
No editar a mano: los cambios se pierden al regenerar. Para anadir piezas nuevas
crea ficheros .jbeam propios en vehicles/hyundai_matrix/custom/ (ver docs/ARQUITECTURA.md)."""

# pesos por nodo del monocasco (kg); el equilibrado de masas los escala (ver build.py)
BODY_WEIGHTS = {"floor": 4.0, "sill": 4.2, "pillar": 3.0, "wheelhouse": 3.2, "roof": 2.2, "front": 3.0,
                "rail": 3.4, "rear": 3.2}


def scale_body_weights(part, kf, kr, y_split=1.3):
    """Escala el peso de cada nodo del monocasco (delante/detras de y_split)."""
    t = part.sections["nodes"]
    out = []
    cur = None
    for r in t:
        if isinstance(r, dict) and "nodeWeight" in r:
            cur = r["nodeWeight"]
            continue
        if isinstance(r, list) and r and r[0] != "id" and cur is not None:
            k = kf if r[2] < y_split else kr
            extra = dict(r[4]) if len(r) > 4 and isinstance(r[4], dict) else {}
            extra["nodeWeight"] = round(cur * k, 3)
            r = r[:4] + [extra]
        out.append(r)
    part.sections["nodes"] = out


def main_part(weights, kf=1.0, kr=1.0):
    p = Part("hyundai_matrix_body", "main", "Hyundai Matrix FC - Monovolumen 5 puertas", value=9000,
             description="Carroceria autoportante del Hyundai Matrix (FC) 2005-2008")
    p.slots([
        ["matrix_condition", "matrix_condition", "Estado del vehiculo (km, anos, mantenimiento)", {"coreSlot": True}],
        ["matrix_ABS", "matrix_ABS", "Sistema antibloqueo"],
        ["matrix_engine", "matrix_engine_d4fa_102", "Motor", {"coreSlot": True}],
        ["matrix_battery", "matrix_battery", "Bateria"],
        ["matrix_fueltank", "matrix_fueltank", "Deposito de combustible"],
        ["matrix_suspension_F", "matrix_suspension_F", "Suspension delantera", {"coreSlot": True}],
        ["matrix_suspension_R", "matrix_suspension_R", "Suspension trasera", {"coreSlot": True}],
        ["matrix_hood", "matrix_hood", "Capo"],
        ["matrix_fender_L", "matrix_fender_L", "Aleta delantera izquierda"],
        ["matrix_fender_R", "matrix_fender_R", "Aleta delantera derecha"],
        ["matrix_bumper_F", "matrix_bumper_F", "Paragolpes delantero"],
        ["matrix_headlight_L", "matrix_headlight_L", "Faro izquierdo"],
        ["matrix_headlight_R", "matrix_headlight_R", "Faro derecho"],
        ["matrix_bumper_R", "matrix_bumper_R", "Paragolpes trasero"],
        ["matrix_taillight_L", "matrix_taillight_L", "Piloto trasero izquierdo"],
        ["matrix_taillight_R", "matrix_taillight_R", "Piloto trasero derecho"],
        ["matrix_door_FL", "matrix_door_FL", "Puerta delantera izquierda"],
        ["matrix_door_FR", "matrix_door_FR", "Puerta delantera derecha"],
        ["matrix_door_RL", "matrix_door_RL", "Puerta trasera izquierda"],
        ["matrix_door_RR", "matrix_door_RR", "Puerta trasera derecha"],
        ["matrix_tailgate", "matrix_tailgate", "Porton trasero"],
        ["matrix_windshield", "matrix_windshield", "Parabrisas"],
        ["matrix_quarterglass", "matrix_quarterglass", "Cristales de custodia"],
        ["matrix_roofrails", "matrix_roofrails", "Barras de techo"],
        ["matrix_mudflaps", "", "Faldillas"],
        ["matrix_interior", "matrix_interior_gls", "Interior / acabado"],
        ["matrix_mod", "", "Modificacion adicional"],
    ])
    p.variables([
        ["$ffbstrength", "range", "", "Chasis", 1, 0.5, 1.5, "Fuerza del volante (FFB)",
         "Escala del force feedback de este coche", {"minDis": 50, "maxDis": 150}],
    ])
    p.set("refNodes", [["ref:", "back:", "left:", "up:", "leftCorner:", "rightCorner:"],
                       ["fl2", "fl3", "fl2l", "rf2", "fr0l", "fr0r"]])
    p.set("cameraExternal", {"distance": 5.6, "distanceMin": 3.5, "offset": {"x": 0, "y": -0.35, "z": 0.45}, "fov": 65})
    p.set("cameraChase", {"distance": 5.4, "distanceMin": 3.5, "defaultRotation": {"x": 0, "y": -11, "z": 0},
                          "offset": {"x": 0, "y": -0.3, "z": 0.75}, "fov": 65})
    p.set("camerasInternal", interior.cameras_internal())
    ctl = p.table("controller", ["fileName"])
    ctl.append(["vehicleController", {}])
    p.set("glowMap", exterior.glowmap_section())
    p.table("flexbodies", ["mesh", "[group]:", "nonFlexMaterials"]).extend([
        ["matrix_body", ["matrix_body"], []],
        ["matrix_body_trim", ["matrix_body"], []],
        ["matrix_underbody", ["matrix_body"], []],
        ["matrix_wheelhouses", ["matrix_body"], []],
        ["matrix_enginebay", ["matrix_body"], []],
        ["matrix_doorhandles_body", ["matrix_body"], []],
    ])
    body.build(p, weights)
    scale_body_weights(p, kf, kr)
    return p


def condition_part():
    p = Part("matrix_condition", "matrix_condition", "Estado y desgaste (simulacion de km y anos)", value=0,
             description="Ajusta kilometraje, antiguedad, mantenimiento, clima y uso. Todo el coche envejece en consecuencia.")
    p.variables(C.variables_rows())
    ctl = p.table("controller", ["fileName"])
    ctl.append(["matrixCondition", C.controller_params()])
    return p


RIGIDIFY_REPORT = []


def build_files(weights=None, kf=1.0, kr=1.0):
    NODES.clear()
    weights = weights or dict(BODY_WEIGHTS)
    files = {}
    files["hyundai_matrix_body.jbeam"] = [main_part(weights, kf, kr), condition_part()]
    files["hyundai_matrix_closures.jbeam"] = closures.all_parts()
    files["hyundai_matrix_exterior.jbeam"] = exterior.all_parts()
    files["hyundai_matrix_suspension.jbeam"] = suspension.all_parts(spec.CURB_WEIGHT["d4fa_102"], spec.CURB_WEIGHT["g4ed_103"])
    files["hyundai_matrix_wheels.jbeam"] = wheels.all_parts()
    pt = powertrain.all_parts()
    files["hyundai_matrix_engine.jbeam"] = [p for p in pt if p.sections["slotType"].startswith(
        ("matrix_engine", "matrix_ecu", "matrix_turbo", "matrix_intake", "matrix_enginesound", "matrix_enginemounts"))]
    files["hyundai_matrix_drivetrain.jbeam"] = [p for p in pt if p.sections["slotType"].startswith("matrix_transmission")]
    files["hyundai_matrix_chassis.jbeam"] = [p for p in pt if p.sections["slotType"].startswith(
        ("matrix_radiator", "matrix_battery", "matrix_fueltank", "matrix_exhaust"))]
    files["hyundai_matrix_interior.jbeam"] = interior.interior_parts()
    names = set()
    for fn, parts in files.items():
        for p in parts:
            if p.name in names:
                raise ValueError("pieza duplicada: %s" % p.name)
            names.add(p.name)
    # refuerzos de rigidez (carroceria, paneles de una capa y piezas flojas montadas)
    global RIGIDIFY_REPORT
    RIGIDIFY_REPORT = rigidify.apply(files)
    used = sum(len(v) for v in files.values())
    allpt = len(pt)
    placed = len(files["hyundai_matrix_engine.jbeam"]) + len(files["hyundai_matrix_drivetrain.jbeam"]) + len(files["hyundai_matrix_chassis.jbeam"])
    if placed != allpt:
        raise ValueError("piezas de tren motriz sin fichero: %d/%d" % (placed, allpt))
    return files


def write_files(files, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for fn, parts in files.items():
        write_jbeam(os.path.join(out_dir, fn), parts, HEADER)
