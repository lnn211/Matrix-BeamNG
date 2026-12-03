"""
Validador del mod (no necesita BeamNG):

  * sintaxis de todos los .jbeam (parser tolerante equivalente al de BeamNG),
  * ensamblado del arbol de piezas para cada configuracion (.pc),
  * nodos duplicados, referencias a nodos inexistentes (vigas, triangulos, hydros,
    torsionbars, rails, slidenodes, ruedas, props, camaras, refNodes),
  * vigas duplicadas o de longitud nula,
  * grupos de flexbody sin nodos y mallas inexistentes en los .dae,
  * variables usadas pero no definidas y expresiones '$=' evaluadas con los valores
    por defecto (deben dar numeros finitos),
  * masa total, centro de gravedad y reparto de pesos por ejes.
"""
import glob
import json
import math
import os
import re
from collections import defaultdict

from .jbeamio import parse_jbeam, table_rows

NODE_REF_SECTIONS = {
    "beams": ["id1:", "id2:"],
    "hydros": ["id1:", "id2:"],
    "triangles": ["id1:", "id2:", "id3:"],
    "torsionbars": ["id1:", "id2:", "id3:", "id4:"],
    "torsionHydros": ["id1:", "id2:", "id3:", "id4:"],
}


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.info = []

    def err(self, m):
        self.errors.append(m)

    def warn(self, m):
        self.warnings.append(m)

    def note(self, m):
        self.info.append(m)


def load_parts(vehicle_dir, rep):
    parts = {}
    for fn in sorted(glob.glob(os.path.join(vehicle_dir, "**", "*.jbeam"), recursive=True)):
        try:
            data = parse_jbeam(open(fn, encoding="utf-8").read())
        except Exception as e:
            rep.err("%s: error de sintaxis: %s" % (os.path.basename(fn), e))
            continue
        for name, p in data.items():
            if name in parts:
                rep.err("pieza duplicada %s (%s)" % (name, os.path.basename(fn)))
            p["__file"] = os.path.basename(fn)
            parts[name] = p
    return parts


def slot_rows(part):
    s = part.get("slots")
    if not s:
        return []
    header = s[0]
    out = []
    for r in s[1:]:
        if isinstance(r, list):
            d = dict(zip(header, r))
            if r and isinstance(r[-1], dict):
                d.update(r[-1])
            out.append(d)
    return out


def assemble(parts, main_name, overrides, rep, tag):
    """Recorre el arbol de slots (preorden) y devuelve la lista ordenada de piezas."""
    by_slot = defaultdict(list)
    for n, p in parts.items():
        st = p.get("slotType")
        for s in (st if isinstance(st, list) else [st]):
            by_slot[s].append(n)
    order = []
    missing = []

    def visit(name, depth):
        if depth > 20:
            rep.err("%s: recursion de slots" % tag)
            return
        p = parts[name]
        order.append(name)
        for row in slot_rows(p):
            stype = row.get("type")
            chosen = overrides.get(stype, row.get("default", ""))
            if chosen in (None, ""):
                if row.get("coreSlot"):
                    rep.err("%s: slot obligatorio vacio %s" % (tag, stype))
                continue
            if chosen not in parts:
                missing.append((stype, chosen))
                continue
            cst = parts[chosen].get("slotType")
            if stype not in (cst if isinstance(cst, list) else [cst]):
                rep.err("%s: la pieza %s (slotType %s) no encaja en el slot %s" % (tag, chosen, cst, stype))
            visit(chosen, depth + 1)
    visit(main_name, 0)
    for stype, chosen in missing:
        rep.err("%s: el slot %s apunta a una pieza inexistente '%s'" % (tag, stype, chosen))
    for st in overrides:
        if st not in by_slot and overrides[st]:
            rep.warn("%s: el .pc define el slot %s que no existe en ninguna pieza" % (tag, st))
    return order


# ------------------------------------------------------------------------ expresiones
_FUNCS = {
    "clamp": lambda x, a, b: max(a, min(b, x)),
    "min": min, "max": max, "abs": abs, "exp": math.exp, "sqrt": math.sqrt, "floor": math.floor,
    "ceil": math.ceil, "round": round, "square": lambda x: x * x, "pow": math.pow, "log": math.log,
    "sin": math.sin, "cos": math.cos, "pi": math.pi,
    "case": lambda c, a, b=None, *rest: (a if c else b) if isinstance(c, bool) else ([a, b] + list(rest))[min(int(c), len(rest) + 2) - 1],
}


def eval_expr(expr, variables):
    code = expr[2:] if expr.startswith("$=") else expr
    code = code.replace("~=", "!=").replace("nil", "None")

    def sub(m):
        v = m.group(1)
        if v not in variables:
            raise KeyError(v)
        return repr(variables[v])
    py = re.sub(r"\$([A-Za-z_][A-Za-z0-9_]*)", sub, code)
    return eval(py, {"__builtins__": {}}, dict(_FUNCS))


def resolve(value, variables, rep, ctx):
    if isinstance(value, str) and value.startswith("$="):
        try:
            r = eval_expr(value, variables)
        except KeyError as e:
            rep.err("%s: variable no definida %s en '%s'" % (ctx, e, value[:80]))
            return None
        except Exception as e:
            rep.err("%s: expresion invalida '%s': %s" % (ctx, value[:80], e))
            return None
        if isinstance(r, (int, float)) and not isinstance(r, bool) and not math.isfinite(r):
            rep.err("%s: expresion no finita '%s'" % (ctx, value[:80]))
        return r
    if isinstance(value, str) and value.startswith("$") and not value.startswith(("$+", "$*")):
        name = value[1:]
        if name in ("components",) or "." in name:
            return value
        if name not in variables:
            rep.err("%s: variable no definida $%s" % (ctx, name))
            return None
        return variables[name]
    if isinstance(value, list):
        return [resolve(v, variables, rep, ctx) for v in value]
    if isinstance(value, dict):
        return {k: resolve(v, variables, rep, ctx) for k, v in value.items()}
    return value


def collect_variables(parts, order, overrides_vars):
    var = {}
    for n in order:
        for r in table_rows(parts[n].get("variables") or []):
            var[r["name"].lstrip("$")] = r["default"]
    for k, v in (overrides_vars or {}).items():
        var[k.lstrip("$")] = v
    return var


# ------------------------------------------------------------------------ validacion de un ensamblado
def check_assembly(parts, order, variables, rep, tag, mesh_names=None, verbose=False):
    nodes = {}
    node_groups = defaultdict(set)
    node_mass = {}
    fuel_nodes = []
    for n in order:
        p = parts[n]
        rows = table_rows(p.get("nodes") or [])
        for r in rows:
            nid = r.get("id")
            if nid in nodes:
                rep.err("%s: nodo duplicado %s (%s y %s)" % (tag, nid, nodes[nid]["part"], n))
            pos = [resolve(r.get(k), variables, rep, "%s/%s" % (n, nid)) for k in ("posX", "posY", "posZ")]
            w = resolve(r.get("nodeWeight", 25), variables, rep, "%s/%s" % (n, nid))
            nodes[nid] = {"pos": pos, "part": n, "w": w}
            g = r.get("group", "")
            for gg in (g if isinstance(g, list) else [g]):
                if gg:
                    node_groups[gg].add(nid)
            eg = r.get("engineGroup", "")
            if eg == "fuel" or (isinstance(eg, list) and "fuel" in eg):
                fuel_nodes.append(nid)
    # nodos generados por la camara interior
    wheel_groups = set()
    wheel_mass = 0.0
    wheels = []
    pw_scope = {}
    for n in order:
        sec = parts[n].get("pressureWheels")
        if not sec:
            continue
        header = sec[0]
        for r in sec[1:]:
            if isinstance(r, dict):
                pw_scope.update(r)
                continue
            d = dict(pw_scope)
            vals = r[:-1] if isinstance(r[-1], dict) else r
            d.update(dict(zip(header, vals)))
            if isinstance(r[-1], dict):
                d.update(r[-1])
            wheels.append((n, d))
            for k in ("hubGroup", "group"):
                wheel_groups.add(d[k])
            if d.get("hubcapGroup"):
                wheel_groups.add(d["hubcapGroup"])
            for k in ("node1:", "node2:", "nodeArm:", "torqueCoupling:", "torqueArm:", "torqueArm2:",
                      "steerAxisUp:", "steerAxisDown:"):
                if k in d and d[k] not in nodes and d[k] != 9999:
                    rep.err("%s: rueda %s referencia nodo inexistente %s=%s" % (tag, d["name"], k, d[k]))
            nr = d.get("numRays", 10)
            hw = resolve(d.get("hubNodeWeight", 0), variables, rep, n) or 0
            tw = resolve(d.get("nodeWeight", 0), variables, rep, n) or 0
            wheel_mass += nr * 2 * (hw + (tw if d.get("hasTire", True) else 0))
    # resolver todos los valores (detecta variables y expresiones)
    for n in order:
        for sec, data in parts[n].items():
            if sec.startswith("__") or sec in ("information", "slotType", "slots", "variables"):
                continue
            resolve(data, variables, rep, "%s.%s" % (n, sec))
    # referencias a nodos
    beam_pairs = defaultdict(list)
    for n in order:
        p = parts[n]
        for sec, keys in NODE_REF_SECTIONS.items():
            if sec not in p:
                continue
            for r in table_rows(p[sec]):
                if r.get("optional"):
                    continue
                ids = [r.get(k) for k in keys]
                for i in ids:
                    if i not in nodes:
                        rep.err("%s: %s.%s referencia nodo inexistente %s (%s)" % (tag, n, sec, i, ids))
                if sec == "beams" and all(i in nodes for i in ids):
                    a, b = ids
                    if a == b:
                        rep.err("%s: viga degenerada %s-%s en %s" % (tag, a, b, n))
                    pa, pb = nodes[a]["pos"], nodes[b]["pos"]
                    if None not in pa + pb:
                        L = math.dist(pa, pb)
                        if L < 0.002:
                            rep.err("%s: viga de longitud nula %s-%s en %s" % (tag, a, b, n))
                    bt = str(r.get("beamType", "|NORMAL"))
                    if "BOUNDED" not in bt and "SUPPORT" not in bt and not r.get("deformGroup") and r.get("beamSpring", 1) != 0:
                        beam_pairs[tuple(sorted((a, b)))].append(n)
        for railname, rail in (p.get("rails") or {}).items():
            for i in rail.get("links:", []):
                if i not in nodes:
                    rep.err("%s: rail %s nodo inexistente %s" % (tag, railname, i))
        for r in table_rows(p.get("slidenodes") or []):
            if r.get("id:") not in nodes:
                rep.err("%s: slidenode inexistente %s" % (tag, r.get("id:")))
        for r in table_rows(p.get("props") or []):
            if r.get("optional"):
                continue
            for k in ("idRef:", "idX:", "idY:"):
                if r.get(k) not in nodes:
                    rep.err("%s: prop %s nodo inexistente %s" % (tag, r.get("mesh"), r.get(k)))
            if mesh_names is not None and r.get("mesh") not in ("SPOTLIGHT", "POINTLIGHT") and r.get("mesh") not in mesh_names:
                rep.err("%s: prop con malla inexistente %s (%s)" % (tag, r.get("mesh"), n))
        for r in table_rows(p.get("camerasInternal") or []):
            for k in ("id1:", "id2:", "id3:", "id4:", "id5:", "id6:"):
                v = r.get(k)
                if v and v not in nodes:
                    rep.err("%s: camara %s nodo inexistente %s" % (tag, r.get("type"), v))
        for r in table_rows(p.get("refNodes") or []):
            for k, v in r.items():
                if k.endswith(":") and v not in nodes:
                    rep.err("%s: refNode %s inexistente %s" % (tag, k, v))
    for pair, who in beam_pairs.items():
        if len(who) > 1:
            rep.warn("%s: viga duplicada %s (%s)" % (tag, pair, ", ".join(sorted(set(who)))))
    # flexbodies
    all_groups = set(node_groups) | wheel_groups
    flex_meshes = set()
    for n in order:
        fb = parts[n].get("flexbodies")
        if not fb:
            continue
        for r in table_rows(fb):
            mesh = r.get("mesh")
            groups = r.get("[group]:") or []
            flex_meshes.add(mesh)
            for g in groups:
                if g not in all_groups:
                    rep.err("%s: flexbody %s usa el grupo %s sin nodos (%s)" % (tag, mesh, g, n))
            if mesh_names is not None and mesh not in mesh_names:
                rep.err("%s: flexbody con malla inexistente %s (%s)" % (tag, mesh, n))
    # masas
    mt = {}
    for n in order:
        mt.update(parts[n].get("mainTank") or {})
    fuel_l = (resolve(mt.get("startingFuelCapacity", 0), variables, rep, "mainTank") or 0) if mt else 0.0
    density = 0.84 if mt.get("energyType") == "diesel" else 0.74
    if mt and not mt.get("energyType"):
        rep.err("%s: el deposito no tiene tipo de combustible (energyType)" % tag)
    node_total = 0.0
    m_front = 0.0
    sx = sy = sz = 0.0
    for nid, d in nodes.items():
        w = d["w"] or 0
        if nid in fuel_nodes and fuel_nodes:
            w += fuel_l * density / len(fuel_nodes)
        x, y, z = d["pos"]
        node_total += w
        m_front += w * (2.6 - y) / 2.6
        sx += w * x
        sy += w * y
        sz += w * z
    total = node_total + wheel_mass
    m_front += wheel_mass / 2
    stats = {
        "nodes": len(nodes), "beams": sum(len(table_rows(parts[n].get("beams") or [])) for n in order),
        "triangles": sum(len(table_rows(parts[n].get("triangles") or [])) for n in order),
        "mass_nodes": node_total, "mass_wheels": wheel_mass, "mass_total": total, "fuel_l": fuel_l,
        "front_share": m_front / total if total else 0, "cog": (sx / node_total, sy / node_total, sz / node_total),
        "flexbodies": len(flex_meshes), "parts": len(order),
    }
    return stats, nodes


def validate_config(parts, pc, rep, mesh_names=None):
    tag = os.path.basename(pc["__file"]) if "__file" in pc else "defecto"
    overrides = pc.get("parts", {})
    order = assemble(parts, pc.get("mainPartName", "hyundai_matrix_body"), overrides, rep, tag)
    variables = collect_variables(parts, order, pc.get("vars"))
    stats, nodes = check_assembly(parts, order, variables, rep, tag, mesh_names)
    return stats, order, variables


def dae_mesh_names(vehicle_dir):
    names = set()
    for fn in glob.glob(os.path.join(vehicle_dir, "**", "*.dae"), recursive=True):
        txt = open(fn, encoding="utf-8").read()
        names.update(re.findall(r'<node id="[^"]*" name="([^"]+)"', txt))
    return names


def check_materials(parts, vehicle_dir, rep):
    """Todo material citado en el JBeam (deformGroup, materialOverride, glowMap) debe existir."""
    names = set()
    for fn in glob.glob(os.path.join(vehicle_dir, "**", "*.materials.json"), recursive=True):
        try:
            names.update(json.load(open(fn, encoding="utf-8")).keys())
        except ValueError as e:
            rep.err("%s: JSON invalido (%s)" % (fn, e))
    if not names:
        rep.warn("no hay archivos *.materials.json")
        return
    dae_mats = set()
    for fn in glob.glob(os.path.join(vehicle_dir, "**", "*.dae"), recursive=True):
        dae_mats.update(re.findall(r'<material id="[^"]*" name="([^"]+)"', open(fn, encoding="utf-8").read()))
    glow_keys = set()
    for pn, p in parts.items():
        for r in table_rows(p.get("flexbodies") or []):
            for k in ("deformMaterialBase", "deformMaterialDamaged"):
                if r.get(k) and r[k] not in names:
                    rep.err("%s: %s %s no definido" % (pn, k, r[k]))
            for pair in r.get("materialOverride") or []:
                if isinstance(pair, list) and len(pair) == 2 and pair[1] not in names:
                    rep.err("%s: materialOverride a %s no definido" % (pn, pair[1]))
        gm = p.get("glowMap") or {}
        for key, g in gm.items():
            glow_keys.add(key)
            for st in ("off", "on", "on_intense"):
                if st in g and g[st] not in names:
                    rep.err("%s: glowMap %s.%s = %s no definido" % (pn, key, st, g[st]))
            if dae_mats and key not in dae_mats:
                rep.warn("%s: glowMap %s no aparece en ninguna malla" % (pn, key))
    for m in sorted(dae_mats - names - glow_keys):
        rep.err("material de malla sin definir en materials.json: %s" % m)


def check_powertrain(parts, order, rep, tag):
    """Arbol del tren motriz: salidas del diferencial conectadas, ruedas existentes,
    grupos de nodos que pide la termodinamica del motor."""
    devices = []
    for n in order:
        for r in table_rows(parts[n].get("powertrain") or []):
            devices.append(r)
    names = {d.get("name") for d in devices}
    wheels = set()
    for n in order:
        sec = parts[n].get("pressureWheels")
        if sec:
            for r in sec[1:]:
                if isinstance(r, list) and r:
                    wheels.add(r[0])
    children = defaultdict(set)
    for d in devices:
        if d.get("inputName") not in (None, "dummy") and d.get("inputName") not in names:
            rep.err("%s: dispositivo %s conectado a %s inexistente" % (tag, d.get("name"), d.get("inputName")))
        children[d.get("inputName")].add(int(d.get("inputIndex") or 0))
        if d.get("type") == "shaft" and d.get("connectedWheel") and d["connectedWheel"] not in wheels:
            rep.err("%s: palier %s conectado a la rueda inexistente %s" % (tag, d.get("name"), d["connectedWheel"]))
    for d in devices:
        if d.get("type") == "differential":
            for out in (1, 2):
                if out not in children[d.get("name")]:
                    rep.err("%s: la salida %d del diferencial %s no tiene palier (BeamNG pondria un eje ficticio)" % (
                        tag, out, d.get("name")))
    me = {}
    for n in order:
        me.update(parts[n].get("mainEngine") or {})
    if me.get("thermalsEnabled"):
        groups = defaultdict(int)
        for n in order:
            for r in table_rows(parts[n].get("nodes") or []):
                eg = r.get("engineGroup") or []
                for g in (eg if isinstance(eg, list) else [eg]):
                    if g:
                        groups[g] += 1
        for key in ("radiator", "engineBlock"):
            ref = (me.get(key) or {}).get("[engineGroup]:")
            if not ref:
                rep.err("%s: mainEngine sin grupo '%s' (BeamNG desactiva la termodinamica)" % (tag, key))
            elif not any(groups[g] for g in ref):
                rep.err("%s: ningun nodo con engineGroup %s para mainEngine.%s" % (tag, ref, key))
