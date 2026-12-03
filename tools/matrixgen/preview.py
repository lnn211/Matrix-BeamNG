"""
Vista previa del vehiculo ensamblado tal como lo montaria BeamNG en reposo: recorre el
arbol de piezas de una configuracion, coloca cada flexbody (pos/rot/scale) y cada prop
(baseTranslationGlobal/baseRotationGlobal), aplica materialOverride y el estado "off"
del glowMap, y renderiza vistas de control con el rasterizador de render.py.

Solo sirve para revisar proporciones y encaje de las mallas proxy; no simula la fisica.
"""
import json
import os

import numpy as np

from . import bodymesh, mechmesh, intmesh, materials, exterior, validate
from . import render as R
from .interior import EYE_DRIVER

_LIB = None


def library():
    global _LIB
    if _LIB is None:
        _LIB = {}
        for mod in (bodymesh, mechmesh, intmesh):
            _LIB.update(mod.all_meshes())
    return _LIB


def _rot(m, rot):
    # rotaciones de Euler en grados (x, y, z); en este mod solo se usan giros simples
    for ax, vec in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        a = float((rot or {}).get(ax, 0) or 0)
        if abs(a) > 1e-9:
            m.rotate(vec, a)


def _vec(d, default=0.0):
    d = d or {}
    return np.array([float(d.get("x", default)), float(d.get("y", default)), float(d.get("z", default))])


def scene(vdir, pc_file=None, hide_meshes=(), hide_parts=(), only_parts=None):
    rep = validate.Report()
    parts = validate.load_parts(vdir, rep)
    pc = {"parts": {}, "vars": {}}
    if pc_file:
        pc = json.load(open(pc_file, encoding="utf-8"))
    order = validate.assemble(parts, pc.get("mainPartName", "hyundai_matrix_body"), pc.get("parts", {}), rep, "preview")
    lib = library()
    glow = exterior.glowmap_section()
    out = []
    for pn in order:
        if pn in hide_parts or (only_parts and not any(pn.startswith(o) for o in only_parts)):
            continue
        p = parts[pn]
        for r in validate.table_rows(p.get("flexbodies") or []):
            name = r.get("mesh")
            if not name or name in hide_meshes or name not in lib:
                continue
            m = lib[name].copy(name)
            if r.get("scale"):
                s = _vec(r["scale"], 1.0)
                m.scale(s[0], s[1], s[2])
            _rot(m, r.get("rot"))
            if r.get("pos"):
                m.translate(_vec(r["pos"]))
            ov = {a: b for a, b in (r.get("materialOverride") or []) if isinstance(a, str)}
            if ov:
                m.subs = {ov.get(k, k): v for k, v in m.subs.items()}
            out.append(m)
        for r in validate.table_rows(p.get("props") or []):
            name = r.get("mesh")
            if not name or name in ("SPOTLIGHT", "POINTLIGHT") or name in hide_meshes or name not in lib:
                continue
            m = lib[name].copy(name)
            # posicion de reposo: (clamp(0, min, max) + offset) * multiplier * rotation
            try:
                v = min(max(0.0, float(r.get("min", 0))), float(r.get("max", 0)))
                k = (v + float(r.get("offset", 0) or 0)) * float(r.get("multiplier", 1) or 1)
                rv = r.get("rotation") or {}
                _rot(m, {a: float(rv.get(a, 0) or 0) * k for a in ("x", "y", "z")})
            except (TypeError, ValueError):
                pass
            _rot(m, r.get("baseRotationGlobal"))
            if r.get("baseTranslationGlobal"):
                m.translate(_vec(r["baseTranslationGlobal"]))
            out.append(m)
    # estado "apagado" del glowMap
    for m in out:
        m.subs = {glow[k]["off"] if k in glow else k: v for k, v in m.subs.items()}
    return out, order


def _srgb(c):
    return tuple(int(255 * min(1.0, max(0.0, float(v))) ** (1 / 2.2)) for v in c[:3])


def colors(paint=(0.62, 0.64, 0.66)):
    col = {}
    for name, (c, metal, rough, ex) in materials.BASE.items():
        if ex.get("palette"):
            col[name] = _srgb(paint)
        elif ex.get("invisible"):
            continue
        else:
            col[name] = _srgb(c)
    for a, b in materials.ALIAS.items():
        col[a] = col[b]
    return col


def drop_materials(meshes, mats):
    for m in meshes:
        m.subs = {k: v for k, v in m.subs.items() if k not in mats}
    return [m for m in meshes if any(s.tris for s in m.subs.values())]


def render_views(vdir, outdir, pc_file=None, paint=(0.62, 0.64, 0.66), size=(1400, 860), prefix="matrix"):
    os.makedirs(outdir, exist_ok=True)
    col = colors(paint)
    invis = {"matrix_invis"}
    ext, _ = scene(vdir, pc_file)
    ext = drop_materials(ext, invis)
    files = []

    def go(fn, meshes, **kw):
        path = os.path.join(outdir, "%s_%s.png" % (prefix, fn))
        R.render(meshes, path, colors=col, size=kw.pop("size", size), **kw)
        files.append(path)

    go("34_delantera", ext, view="persp", cam=(5.0, -4.6, 2.1), target=(0, 1.2, 0.70), fov=32)
    go("34_trasera", ext, view="persp", cam=(-4.5, 6.8, 2.3), target=(0, 1.35, 0.72), fov=32)
    go("lateral", ext, view="side", size=(1600, 720))
    go("frontal", ext, view="front", size=(1000, 900))
    # interior: sin cristales para ver el puesto de conduccion
    inner = drop_materials(scene(vdir, pc_file)[0], invis | {"matrix_glass", "matrix_glass_dmg"})
    eye = np.asarray(EYE_DRIVER, float)
    go("interior_conductor", inner, view="persp", cam=tuple(eye + np.array([0.0, 0.05, 0.02])),
       target=(0.25, 0.40, 1.00), fov=78, fit=False, near=0.06, size=(1400, 860))
    go("interior_salpicadero", inner, view="persp", cam=(-0.25, 1.75, 1.30), target=(0.15, 0.55, 0.92), fov=70,
       fit=False, near=0.06, size=(1400, 860))
    # mecanica: sin carroceria ni interior
    hide_body = ("hyundai_matrix_body", "matrix_door", "matrix_hood", "matrix_tailgate", "matrix_fender", "matrix_bumper",
                 "matrix_windshield", "matrix_quarterglass", "matrix_interior", "matrix_dash", "matrix_seat", "matrix_headlight",
                 "matrix_taillight", "matrix_roofrails", "matrix_mirror", "matrix_cargocover", "matrix_grille", "matrix_molding",
                 "matrix_wiper", "matrix_licenseplate", "matrix_spoiler", "matrix_foglight", "matrix_rearfog", "matrix_mudflaps",
                 "matrix_steeringwheel", "matrix_pedals")
    rep = validate.Report()
    parts = validate.load_parts(vdir, rep)
    mech_hide = {pn for pn in parts if pn.startswith(hide_body)}
    mech = drop_materials(scene(vdir, pc_file, hide_parts=mech_hide)[0], invis)
    mech = [m for m in mech if not m.name.startswith(("matrix_body", "matrix_underbody", "matrix_wheelhouses", "matrix_doorhandles"))]
    go("mecanica", mech, view="persp", cam=(3.4, -3.0, 2.6), target=(0, 1.1, 0.40), fov=36)
    go("mecanica_inferior", mech, view="bottom", size=(1600, 820))
    return files


def thumbnail(vdir, out_path, pc_file=None, paint=(0.62, 0.64, 0.66), size=(640, 360)):
    """Miniatura 3/4 delantera para el selector de vehiculos de BeamNG (<config>.jpg)."""
    col = colors(paint)
    meshes = drop_materials(scene(vdir, pc_file)[0], {"matrix_invis"})
    R.render(meshes, out_path, view="persp", cam=(5.0, -4.6, 2.1), target=(0, 1.2, 0.70), fov=32,
             size=size, colors=col, margin=0.08)
    return out_path
