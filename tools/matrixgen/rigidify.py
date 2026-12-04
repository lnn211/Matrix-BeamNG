"""
Rigidizacion de la estructura JBeam (post-proceso de las piezas generadas).

La primera prueba visual en el juego mostro una carroceria "de tela": la estructura tenia
zonas de una sola capa de nodos sin refuerzos fuera de su plano (mecanismos) y una rigidez a
torsion de 88 Nm/grado (un coche real de este tamano: 15.000-25.000 Nm/grado).

Con stiffen.py se anaden, al final de cada pieza afectada, las vigas que mas rigidez aportan
a sus modos mas flojos (y, en las piezas de una sola capa, una capa interior de nodos como el
bastidor de un capo real). Las vigas nuevas toman la rigidez y la resistencia tipicas de la
pieza para deformarse en un choque como el resto de su estructura.
"""
import os
import pickle
import re
from collections import Counter

import numpy as np

from . import stiffen
from .jbeamio import Comment, table_rows

RESET_NODES = {"group": "", "engineGroup": "", "selfCollision": False, "collision": True}
RESET_BEAMS = [{"breakGroup": "", "breakGroupType": 0, "deformGroup": "", "deformationTriggerRatio": "",
                "optional": False, "disableMeshBreaking": False, "disableTriangleBreaking": False},
               {"beamPrecompression": 1, "beamType": "|NORMAL", "beamLongBound": 1, "beamShortBound": 1}]

# carroceria: objetivo del primer modo elastico libre (Hz) y vigas de refuerzo
# los refuerzos solo deben dar rigidez en marcha: ceden (beamDeform) con deform_margin veces la fuerza
# maxima que les llega con 5 kNm de torsion, nunca por debajo de deform_min, y sin romperse. Son
# cientos: con 12 kN cada uno, los ~65 que cruzan la zona trasera sumaban 270 kN en un choque (el
# ensayo de crashtest.py lo detecto); con 4 kN (como los "rigidifier" del tutorial oficial, 5 kN)
# rigidizan igual en marcha y ceden en un golpe
BODY = dict(part="hyundai_matrix_body", f=28.0, radius=1.0, k=801000, damp=45, deform_min=4000, deform_margin=4.0,
            strength="FLT_MAX", max_add=400, stab=1.35)
# piezas de una sola capa: centro hacia el que se crea la capa interior, separacion de las celdas,
# profundidad de la capa interior y prefijo de los nodos nuevos
PANELS = {
    "matrix_hood": ((0.0, -0.35, 0.45), 0.30, 0.045, "rgh"),
    "matrix_tailgate": ((0.0, 2.70, 0.95), 0.30, 0.045, "rgt"),
    "matrix_fender_L": ((0.35, -0.30, 0.55), 0.25, 0.040, "rgfl"),
    "matrix_fender_R": ((-0.35, -0.30, 0.55), 0.25, 0.040, "rgfr"),
    "matrix_bumper_F": ((0.0, -0.40, 0.45), 0.25, 0.050, "rgbf"),
    "matrix_bumper_R": ((0.0, 2.85, 0.55), 0.25, 0.050, "rgbr"),
}
PANEL_F = 18.0
PANEL_RADIUS = 0.75    # longitud maxima de los refuerzos de panel (el capo necesita llegar a las bisagras)
# masa de cada nodo interior respecto a la media de los de la piel; la masa total de la pieza se
# conserva (la piel se aligera en la misma cantidad): el capo, las aletas, etc. pesan lo mismo
PANEL_INNER_FRAC = 0.5
PANEL_SCALE_MIN = 0.8  # la piel se aligera como mucho un 20 %
PANEL_DEFORM = 0.5     # los refuerzos de panel ceden con la mitad de fuerza que la piel
STAB_KEEP = 1.0        # nodos de piel que no se aligeran si su indice de estabilidad pasaria de este valor
STAB_CLUSTER = 1.40    # indice maximo de los modos locales al anadir una viga (el integrador diverge en 2;
                       # el grupo local subestima ~10 % el indice de los modos del coche completo)
PANEL_K = 0.6          # rigidez de los refuerzos de panel respecto a la tipica de la pieza
# piezas montadas que se refuerzan sin nodos nuevos: prefijo del nombre -> (objetivo en Hz, se
# pueden anadir anclajes a las piezas vecinas). Los anclajes nuevos copian la rigidez, resistencia y
# grupo de rotura de los anclajes existentes (el espejo sigue rompiendose como antes, etc.).
# El escape no se rigidiza montado: cuelga de silentblocks de goma y debe oscilar sobre ellos.
INSITU = {"matrix_seat_R": (15.0, True), "matrix_mirror_": (15.0, True), "matrix_taillight_": (18.0, True),
          "matrix_door_": (15.0, False)}

_CACHE = {}
_DISK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".rigidify_cache.pkl")


def _load_disk():
    try:
        with open(_DISK, "rb") as f:
            _CACHE.update(pickle.load(f))
    except (OSError, EOFError, pickle.PickleError, AttributeError, ImportError):
        pass


def save_disk():
    """Guarda los resultados (tools/.rigidify_cache.pkl, fuera del repositorio)."""
    try:
        with open(_DISK, "wb") as f:
            pickle.dump(_CACHE, f)
    except OSError:
        pass


def _num(v, default=None):
    if isinstance(v, bool):
        return default
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        m = re.match(r"\$=\s*([0-9.]+)", v)
        if m:
            return float(m.group(1))
        try:
            return float(v)
        except ValueError:
            return default
    return default


def part_nodes(part):
    out = {}
    for r in table_rows(part.sections.get("nodes") or []):
        nid = r.get("id")
        if nid is None:
            continue
        out[nid] = {"pos": np.array([float(r["posX"]), float(r["posY"]), float(r["posZ"])]),
                    "w": _num(r.get("nodeWeight"), 25.0) or 25.0,
                    "group": r.get("group", "")}
    return out


def part_beams(part, optional=False, support=False):
    """Vigas lineales de la pieza. Las opcionales (p. ej. el cierre del capo, que es otra pieza)
    solo existen si sus dos nodos existen: se incluyen con optional=True. Con support=True se
    incluyen los topes (|SUPPORT, solo compresion): en una pieza montada estan precargados por
    el cierre y el peso, y para vibraciones pequenas trabajan en los dos sentidos."""
    out = []
    for r in table_rows(part.sections.get("beams") or []):
        bt = str(r.get("beamType", "|NORMAL"))
        if "BOUNDED" in bt or ("SUPPORT" in bt and not support) or (r.get("optional") and not optional):
            continue
        k = _num(r.get("beamSpring"), 4300000.0) or 4300000.0
        out.append((r.get("id1:"), r.get("id2:"), k, r))
    return out


def _typical(beams, ids):
    """Valores tipicos (mediana) de las vigas internas de la pieza."""
    inner = [r for a, b, k, r in beams if a in ids and b in ids]
    def med(key, default):
        vals = [_num(r.get(key)) for r in inner]
        vals = [v for v in vals if v is not None]
        return float(np.median(vals)) if vals else default
    st = [r.get("beamStrength") for r in inner]
    strength = "FLT_MAX" if st and Counter(map(str, st)).most_common(1)[0][0] == "FLT_MAX" else med("beamStrength", 60000)
    return {"k": med("beamSpring", 801000), "damp": med("beamDamp", 60), "deform": med("beamDeform", 20000),
            "strength": strength}


def _append_beams(part, pairs, props, note):
    t = part.sections.setdefault("beams", [["id1:", "id2:"]])
    t.append(Comment(note))
    t.append({"beamType": "|NORMAL", "beamPrecompression": 1, "breakGroup": "", "deformGroup": ""})
    t.append(dict(props))
    for a, b in pairs:
        t.append([a, b])
    for r in RESET_BEAMS:
        t.append(dict(r))


def _scale_weights(part, s, keep=()):
    """Multiplica por s el nodeWeight de los nodos de la pieza salvo los de `keep` (a esos se les
    pone en linea su peso original, porque las filas de propiedades afectan a todos los siguientes)."""
    def num(v):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError("nodeWeight no numerico en %s: %r" % (part.name, v))
        return float(v)
    t = part.sections.get("nodes") or []
    current = None
    for row in t:
        if isinstance(row, dict) and "nodeWeight" in row:
            current = num(row["nodeWeight"])
            row["nodeWeight"] = round(current * s, 4)
        elif isinstance(row, list) and row and isinstance(row[0], str) and len(row) >= 4 and \
                not isinstance(row[1], str):
            inline = row[-1] if isinstance(row[-1], dict) else None
            if inline is not None and "nodeWeight" in inline:
                w = num(inline["nodeWeight"])
                if row[0] not in keep:
                    inline["nodeWeight"] = round(w * s, 4)
            elif row[0] in keep and current is not None:
                if inline is None:
                    row.append({"nodeWeight": current})
                else:
                    inline["nodeWeight"] = current


def _append_nodes(part, rows, props, note):
    t = part.sections.setdefault("nodes", [["id", "posX", "posY", "posZ"]])
    t.append(Comment(note))
    t.append(dict(props))
    for nid, p in rows:
        t.append([nid, round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4)])
    t.append(dict(RESET_NODES))


def _key(name, ids, pos, beams, extra=()):
    return (name, tuple(sorted(ids)), tuple(np.round(np.array([pos[i] for i in sorted(ids)]), 3).ravel()),
            tuple(sorted((a, b) for a, b, _ in beams)), extra)


def rigidify_body(part, report, kn=None, cn=None, checker=None):
    nodes = part_nodes(part)
    ids = list(nodes)
    pos = {n: d["pos"] for n, d in nodes.items()}
    mass = {n: d["w"] for n, d in nodes.items()}
    beams = [(a, b, k) for a, b, k, r in part_beams(part) if a in pos and b in pos]
    key = _key(part.name, ids, pos, beams, (BODY["k"], BODY["damp"]))
    if key not in _CACHE:
        lim = checker.limit if checker is not None else None
        if checker is not None:
            checker.limit = BODY["stab"]
        added, f = stiffen.stiffen(ids, pos, mass, beams, BODY["k"], BODY["radius"], BODY["f"], BODY["max_add"],
                                   mirror=stiffen.mirror_map(pos, ids), kn0=kn, cn0=cn, c_new=BODY["damp"],
                                   checker=checker, tries=400)
        if checker is not None:
            checker.limit = lim
        allb = beams + [(a, b, BODY["k"]) for a, b in added]
        fixed = ["wh1ll", "wh1rr", "fl6"]
        tors0 = stiffen.torsion(ids, pos, beams, fixed, "stl", "str")
        tors1 = stiffen.torsion(ids, pos, allb, fixed, "stl", "str")
        # fuerza maxima en un refuerzo con el par de torsion mas alto de la conduccion normal (una
        # rueda delantera subida a un bordillo con el coche cargado: ~5 kNm); los refuerzos solo
        # deben rigidizar en marcha y ceder en un choque, asi que su beamDeform se fija con margen
        # sobre esa fuerza y muy por debajo de la de las vigas principales
        fmax = stiffen.beam_forces_torsion(ids, pos, allb, fixed, "stl", "str", 5000.0, only=set(map(frozenset, added)))
        _CACHE[key] = (added, float(f[0]), tors0, tors1, fmax)
        fresh = True
    else:
        fresh = False
    added, f1, tors0, tors1, fmax = _CACHE[key]
    deform = int(max(BODY["deform_min"], round(BODY["deform_margin"] * fmax, -3)))
    _append_beams(part, added, {"beamSpring": BODY["k"], "beamDamp": BODY["damp"], "beamDeform": deform,
                                "beamStrength": BODY["strength"], "deformLimitExpansion": 1.15},
                  "--- refuerzos de rigidez (rigidify.py): torsion %.0f -> %.0f Nm/grado, 1er modo libre %.1f Hz;"
                  " ceden con %d N (con 5 kNm de torsion trabajan a %.0f N como maximo) ---"
                  % (tors0, tors1, f1, deform, fmax))
    _update_kc(kn, cn, added, pos, BODY["k"], BODY["damp"], checker, cached=not fresh)
    report.append(("carroceria", len(added), f1, tors0, tors1))


def _update_kc(kn, cn, pairs, pos, k, c, checker=None, cached=True):
    """Anade las vigas nuevas a la rigidez/amortiguacion por nodo y al comprobador global (si se
    acaban de calcular, stiffen ya las anadio al comprobador)."""
    if checker is not None and cached:
        for a, b in pairs:
            checker.add(a, b, k, c)
    if kn is not None:
        stiffen.node_stiffness([(a, b, k) for a, b in pairs], pos, kn)
    if cn is not None:
        stiffen.node_stiffness([(a, b, c) for a, b in pairs], pos, cn)


def _attachments(part, nodes, allparts, gpos):
    """Vigas de otras piezas que sujetan los nodos de `part` (cierres, soportes...)."""
    out = []
    for q in allparts:
        if q is part:
            continue
        for a, b, k, r in part_beams(q, optional=True, support=True):
            if (a in nodes or b in nodes) and a in gpos and b in gpos:
                out.append((a, b, k))
    return out


def rigidify_panel(part, gpos, report, allparts=(), kn=None, cn=None, checker=None):
    center, spacing, offset, prefix = PANELS[part.name]
    nodes = part_nodes(part)
    skin = list(nodes)
    groups = Counter(d["group"] if isinstance(d["group"], str) else d["group"][0] for d in nodes.values())
    grp = groups.most_common(1)[0][0]
    pos = dict(gpos)
    beams = [(a, b, k) for a, b, k, r in part_beams(part, optional=True, support=True) if a in pos and b in pos]
    beams += _attachments(part, nodes, allparts, gpos)
    typ = _typical(part_beams(part), set(skin))
    ext = sorted({q for a, b, _ in beams for q in (a, b) if q not in nodes})
    sym = abs(center[0]) < 1e-6
    kb = typ["k"] * PANEL_K
    cb = typ["damp"] * PANEL_K
    key = _key(part.name, skin, pos, beams, (center, spacing, offset, kb, cb))
    if key not in _CACHE:
        layer = stiffen.inner_layer(skin, pos, center, offset, spacing, sym=sym)
        new = []
        for i, (p, grp_nodes) in enumerate(layer):
            nid = "%s%d" % (prefix, i + 1)
            new.append((nid, p, grp_nodes))
        ids = skin + [n for n, _, _ in new]
        for nid, p, _ in new:
            pos[nid] = p
        # cada nodo interior se une a los nodos de piel de su celda y a los nodos interiores vecinos
        base = []
        for nid, p, grp_nodes in new:
            for s in grp_nodes:
                base.append((nid, s))
        # bastidor: cada nodo interior unido a sus 3 vecinos interiores mas cercanos (con empates)
        seen = set()
        for na, pa, _ in new:
            dists = sorted(((np.linalg.norm(pa - pb), nb) for nb, pb, _ in new if nb != na))
            lim = dists[min(3, len(dists)) - 1][0] + 1e-6 if dists else 0.0
            for dd, nb in dists:
                if dd > lim:
                    break
                pair = frozenset((na, nb))
                if pair not in seen:
                    seen.add(pair)
                    base.append((na, nb))
        work = beams + [(a, b, kb) for a, b in base]
        # rigidez y amortiguacion de cada nodo en el coche completo con el bastidor
        k_loc = {n: np.array(kn[n]) for n in skin if kn is not None and n in kn}
        c_loc = {n: np.array(cn[n]) for n in skin if cn is not None and n in cn}
        stiffen.node_stiffness([(a, b, kb) for a, b in base], pos, k_loc)
        stiffen.node_stiffness([(a, b, cb) for a, b in base], pos, c_loc)
        idx = lambda n, m: stiffen.node_index(k_loc.get(n), c_loc.get(n), m)
        # masas: la pieza conserva su masa (los nodos interiores pesan PANEL_INNER_FRAC de la media
        # de la piel y la piel se aligera lo mismo), salvo los nodos que con menos masa pasarian del
        # indice de estabilidad admisible (bisagras, cierres, soportes con vigas rigidas); si no hay
        # masa libre suficiente la pieza gana unos gramos antes que quedar inestable
        w0 = {n: d["w"] for n, d in nodes.items()}
        m_skin = sum(w0.values())
        dt = 0.0005
        need = lambda n: ((float(np.linalg.eigvalsh(k_loc[n])[-1]) * dt * dt
                           + 2 * float(np.linalg.eigvalsh(c_loc[n])[-1]) * dt) / stiffen.STAB_NODE ** 2)
        w_min = max([0.25] + [need(n) for n, _, _ in new if n in k_loc])
        w_in = round(max(PANEL_INNER_FRAC * m_skin / len(skin), w_min), 3)
        mounted = set()
        for _ in range(6):
            m_free = sum(w for n, w in w0.items() if n not in mounted)
            scale = max(PANEL_SCALE_MIN, (m_free - w_in * len(new)) / max(m_free, 1e-6))
            more = {n for n in skin if n not in mounted and n in k_loc and idx(n, w0[n] * scale) > STAB_KEEP}
            if not more:
                break
            mounted |= more
        mass = {n: w * (1.0 if n in mounted else scale) for n, w in w0.items()}
        for nid, _, _ in new:
            mass[nid] = w_in
        mirror = stiffen.mirror_map(pos, ids) if sym else None
        if checker is not None:
            for nid, p, _ in new:
                checker.pos[nid] = p
            checker.mass.update(mass)
            for a, b in base:
                checker.add(a, b, kb, cb)
        added, f = stiffen.stiffen(ids, pos, mass, work, kb, PANEL_RADIUS, PANEL_F, max_add=120, fixed=ext,
                                   mirror=mirror, kn0=k_loc, cn0=c_loc, c_new=cb, checker=checker)
        fresh = True
        f0, _ = stiffen.modes(skin, pos, {n: d["w"] for n, d in nodes.items()}, beams, fixed=ext)
        _CACHE[key] = ([(n, p) for n, p, _ in new], base, added, float(f0[0]), float(f[0]), w_in, scale, mounted)
    else:
        fresh = False
    new_nodes, base, added, f0, f1, w_in, scale, mounted = _CACHE[key]
    if new_nodes:
        _scale_weights(part, scale, keep=mounted)
        _append_nodes(part, new_nodes, {"group": grp, "nodeWeight": w_in, "nodeMaterial": "|NM_METAL",
                                        "selfCollision": False, "collision": False},
                      "--- capa interior (bastidor) para dar rigidez fuera del plano (rigidify.py); la piel"
                      " se ha aligerado un %.0f %% para conservar la masa de la pieza ---" % ((1 - scale) * 100))
    # los refuerzos rigidizan pero ceden pronto en un golpe (como los "rigidifier" del tutorial oficial)
    props = {"beamSpring": round(kb), "beamDamp": round(cb, 1), "beamDeform": round(typ["deform"] * PANEL_DEFORM),
             "beamStrength": typ["strength"], "deformLimitExpansion": 1.2}
    _append_beams(part, base + added, props,
                  "--- bastidor interior y refuerzos (rigidify.py): 1er modo montado %.1f -> %.1f Hz ---" % (f0, f1))
    p2 = dict(gpos)
    for n, p in new_nodes:
        p2[n] = p
    if checker is not None and not fresh:
        for n, p in new_nodes:
            checker.pos[n] = p
            checker.mass[n] = w_in
        for n in nodes:
            checker.mass[n] = nodes[n]["w"] * (1.0 if n in mounted else scale)
    _update_kc(kn, cn, base + added, p2, kb, cb, checker, cached=not fresh)
    report.append((part.name, len(base) + len(added), f1, f0, None))


def _mounts(part, nodes):
    """Valores tipicos de los anclajes de la pieza a otras (rigidez, resistencia, grupo de rotura)."""
    rows = [r for a, b, k, r in part_beams(part) if (a in nodes) != (b in nodes)]
    if not rows:
        return None
    def med(key, default):
        vals = [_num(r.get(key)) for r in rows]
        vals = [v for v in vals if v is not None]
        return float(np.median(vals)) if vals else default
    bg = Counter(str(r.get("breakGroup") or "") for r in rows).most_common(1)[0][0]
    strength = Counter(str(r.get("beamStrength")) for r in rows).most_common(1)[0][0]
    strength = "FLT_MAX" if strength == "FLT_MAX" else med("beamStrength", 20000)
    return {"k": med("beamSpring", 301000), "damp": med("beamDamp", 30), "deform": med("beamDeform", 10000),
            "strength": strength, "breakGroup": bg}


def rigidify_insitu(part, gpos, target, report, allparts=(), kn=None, cn=None, gmass=None, anchors_ok=False,
                    checker=None):
    nodes = part_nodes(part)
    ids = list(nodes)
    pos = dict(gpos)
    beams = [(a, b, k) for a, b, k, r in part_beams(part, optional=True, support=True) if a in pos and b in pos]
    beams += _attachments(part, nodes, allparts, gpos)
    if len(ids) < 2 or not beams:
        return
    ext = sorted({q for a, b, _ in beams for q in (a, b) if q not in nodes})
    mass = dict(gmass or {})
    mass.update({n: d["w"] for n, d in nodes.items()})
    typ = _typical(part_beams(part), set(ids))
    mnt = _mounts(part, nodes) if anchors_ok else None
    anchors = ext if mnt else []
    k_new = min(typ["k"], mnt["k"]) if mnt else typ["k"]
    c_new = min(typ["damp"], mnt["damp"]) if mnt else typ["damp"]
    key = _key(part.name, ids, pos, beams, (target, bool(anchors), k_new, c_new))
    if key not in _CACHE:
        f0, _ = stiffen.modes(ids, pos, mass, beams, fixed=ext)
        # los anclajes nuevos usan la rigidez de los existentes; las vigas internas, la tipica de la pieza
        added, f = stiffen.stiffen(ids, pos, mass, beams, k_new, 0.8, target, max_add=60, fixed=ext,
                                   mirror=stiffen.mirror_map(pos, ids + anchors), anchors=anchors, kn0=kn,
                                   cn0=cn, c_new=c_new, checker=checker)
        _CACHE[key] = (added, float(f0[0]), float(f[0]))
        fresh = True
    else:
        fresh = False
    added, f0, f1 = _CACHE[key]
    if not added:
        report.append((part.name, 0, f1, f0, None))
        return
    inner = [(a, b) for a, b in added if a in nodes and b in nodes]
    outer = [(a, b) for a, b in added if not (a in nodes and b in nodes)]
    note = "--- refuerzos de rigidez (rigidify.py): 1er modo montado %.1f -> %.1f Hz ---" % (f0, f1)
    if inner:
        _append_beams(part, inner, {"beamSpring": k_new, "beamDamp": c_new, "beamDeform": typ["deform"],
                                    "beamStrength": typ["strength"]}, note)
    if outer:
        _append_beams(part, outer, {"beamSpring": k_new, "beamDamp": c_new, "beamDeform": mnt["deform"],
                                    "beamStrength": mnt["strength"], "breakGroup": mnt["breakGroup"]},
                      note.replace("refuerzos de rigidez", "anclajes adicionales"))
    _update_kc(kn, cn, added, pos, k_new, c_new, checker, cached=not fresh)
    report.append((part.name, len(added), f1, f0, None))


def apply(files):
    """Aplica la rigidizacion a las piezas de `files` (dict fichero -> lista de Part)."""
    if not _CACHE:
        _load_disk()
    n0 = len(_CACHE)
    report = []
    allparts = [p for parts in files.values() for p in parts]
    gpos, gmass = {}, {}
    for p in allparts:
        for nid, d in part_nodes(p).items():
            gpos.setdefault(nid, d["pos"])
            gmass[nid] = min(gmass.get(nid, d["w"]), d["w"])
    # rigidez y amortiguacion de cada nodo en el coche completo (todas las variantes: conservador)
    kn, cn = {}, {}
    allkc = []
    for q in allparts:
        rows = part_beams(q, optional=True, support=True)
        kc = [(a, b, k, _num(r.get("beamDamp"), 0.0) or 0.0) for a, b, k, r in rows]
        allkc += kc
        stiffen.node_stiffness([(a, b, k) for a, b, k, c in kc], gpos, kn)
        stiffen.node_stiffness([(a, b, c) for a, b, k, c in kc], gpos, cn)
    # comprobador de estabilidad con el coche completo (modos de grupos de nodos vecinos)
    checker = stiffen.ClusterCheck(dict(gpos), gmass, allkc, limit=STAB_CLUSTER)
    order = [p for p in allparts if p.name == BODY["part"]] + [p for p in allparts if p.name != BODY["part"]]
    for p in order:
        if p.name == BODY["part"]:
            rigidify_body(p, report, kn, cn, checker)
        elif p.name in PANELS:
            rigidify_panel(p, gpos, report, allparts, kn, cn, checker)
        else:
            for prefix, (target, anchors_ok) in INSITU.items():
                if p.name.startswith(prefix):
                    rigidify_insitu(p, gpos, target, report, allparts, kn, cn, gmass, anchors_ok, checker)
                    break
    if len(_CACHE) != n0:
        save_disk()
    return report
