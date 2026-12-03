"""
Comprobacion offline del anclaje de flexbodies (equivalente al de BeamNG).

Para cada vertice de una malla deformable BeamNG busca, entre los nodos de los grupos
indicados en la tabla `flexbodies`:
  * ref: el nodo mas cercano,
  * nx:  el siguiente nodo mas cercano (eje X local),
  * ny:  el nodo mas cercano cuya direccion desde ref forme entre 45 y 135 grados con
         ref->nx (eje Y local).
Si para algun vertice no existe ny, el juego registra
"FLEXBODY ERROR on mesh <malla>: VY node not found" y esa parte de la malla queda mal
anclada. Ocurre cuando los nodos del grupo estan casi alineados vistos desde un extremo.

Los nodos que BeamNG genera para las ruedas (buje, neumatico, tapacubos) se aproximan
con anillos de `numRays` nodos alrededor del eje definido por node1/node2.
"""
import math
from collections import defaultdict

import numpy as np

from .jbeamio import table_rows
from . import preview

# Umbral calibrado con el log de BeamNG 0.40.3: el juego rechazo mallas cuyo peor vertice solo
# tenia nodos a <= 22,9 grados y acepto todas las de >= 35,8 grados. Se exige 35 (lado seguro).
COS_LIMIT = math.cos(math.radians(35.0))


def _num(v, variables, resolve, rep, ctx, default=0.0):
    v = resolve(v, variables, rep, ctx) if v is not None else None
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def node_positions(parts, order, variables, resolve, rep):
    pos = {}
    groups = defaultdict(list)
    for pn in order:
        for r in table_rows(parts[pn].get("nodes") or []):
            nid = r.get("id")
            p = [_num(r.get(k), variables, resolve, rep, pn) for k in ("posX", "posY", "posZ")]
            pos[nid] = np.array(p, float)
            g = r.get("group", "")
            for gg in (g if isinstance(g, list) else [g]):
                if gg:
                    groups[gg].append(nid)
    # nodos generados por pressureWheels (aproximacion geometrica)
    scope = {}
    gen = 0
    for pn in order:
        sec = parts[pn].get("pressureWheels")
        if not sec:
            continue
        header = sec[0]
        for r in sec[1:]:
            if isinstance(r, dict):
                scope.update(r)
                continue
            d = dict(scope)
            vals = r[:-1] if isinstance(r[-1], dict) else r
            d.update(dict(zip(header, vals)))
            if isinstance(r[-1], dict):
                d.update(r[-1])
            n1, n2 = d.get("node1:"), d.get("node2:")
            if n1 not in pos or n2 not in pos:
                continue
            p1, p2 = pos[n1], pos[n2]
            axis = p2 - p1
            L = float(np.linalg.norm(axis))
            if L < 1e-6:
                continue
            a = axis / L
            ref = np.array([0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            u = np.cross(a, ref)
            u /= np.linalg.norm(u)
            v = np.cross(a, u)
            c = (p1 + p2) / 2
            nr = int(_num(d.get("numRays", 10), variables, resolve, rep, pn, 10))

            def ring(group, radius, width, offset=0.0):
                nonlocal gen
                if not group or radius <= 0:
                    return
                for side in (-0.5, 0.5):
                    for i in range(nr):
                        ang = 2 * math.pi * (i + 0.5 * (side > 0)) / nr
                        p = c + a * (side * width + offset) + (u * math.cos(ang) + v * math.sin(ang)) * radius
                        nid = "~%s_%d_%d" % (group, i, side > 0)
                        pos[nid] = p
                        groups[group].append(nid)
                        gen += 1
            hub_r = _num(d.get("hubRadius"), variables, resolve, rep, pn, 0.15)
            hub_w = _num(d.get("hubWidth"), variables, resolve, rep, pn, L)
            ring(d.get("hubGroup"), hub_r, hub_w)
            if d.get("hasTire", True) is not False:
                ring(d.get("group"), _num(d.get("radius"), variables, resolve, rep, pn, hub_r + 0.1),
                     _num(d.get("tireWidth"), variables, resolve, rep, pn, hub_w))
            if d.get("hubcapGroup"):
                ring(d.get("hubcapGroup"), _num(d.get("hubcapRadius"), variables, resolve, rep, pn, hub_r * 0.9),
                     max(0.01, abs(_num(d.get("hubcapWidth"), variables, resolve, rep, pn, 0.02))),
                     offset=-0.5 * hub_w * (1 if float(d.get("wheelDir", 1) or 1) > 0 else -1))
    return pos, groups


def _place(mesh, row):
    m = mesh.copy(mesh.name)
    if row.get("scale"):
        s = preview._vec(row["scale"], 1.0)
        m.scale(s[0], s[1], s[2])
    preview._rot(m, row.get("rot"))
    if row.get("pos"):
        m.translate(preview._vec(row["pos"]))
    pts = [p for sm in m.subs.values() for p in sm.pos]
    if not pts:
        return np.zeros((0, 3))
    return np.unique(np.round(np.array(pts), 4), axis=0)


def locate(V, P, chunk=1500):
    """Devuelve el numero de vertices sin nodo VX y sin nodo VY."""
    n = len(P)
    if n < 2:
        return len(V), len(V)
    if n < 3:
        return 0, len(V)
    bad_y = 0
    for s in range(0, len(V), chunk):
        Vc = V[s:s + chunk]
        d2 = ((Vc[:, None, :] - P[None, :, :]) ** 2).sum(-1)
        idx = np.argsort(d2, axis=1)
        ref, nx = idx[:, 0], idx[:, 1]
        vx = P[nx] - P[ref]
        vx /= np.maximum(np.linalg.norm(vx, axis=1, keepdims=True), 1e-12)
        vt = P[None, :, :] - P[ref][:, None, :]
        nt = np.linalg.norm(vt, axis=2)
        cos = np.abs((vt * vx[:, None, :]).sum(-1)) / np.maximum(nt, 1e-12)
        ok = (cos <= COS_LIMIT) & (nt > 1e-9)
        rows = np.arange(len(Vc))
        ok[rows, ref] = False
        ok[rows, nx] = False
        bad_y += int((~ok.any(axis=1)).sum())
    return 0, bad_y


_CACHE = {}


def check(parts, order, variables, resolve, rep, tag, lib=None):
    lib = lib if lib is not None else preview.library()
    pos, groups = node_positions(parts, order, variables, resolve, rep)
    problems = []
    for pn in order:
        for r in table_rows(parts[pn].get("flexbodies") or []):
            mesh = r.get("mesh")
            gl = r.get("[group]:") or []
            if mesh not in lib or not gl or any(g not in groups for g in gl):
                continue
            ids = sorted({i for g in gl for i in groups[g]})
            key = (mesh, tuple(gl), str(r.get("pos")), str(r.get("rot")), str(r.get("scale")), tuple(ids),
                   tuple(np.round(np.array([pos[i] for i in ids]), 4).ravel()))
            if key not in _CACHE:
                V = _place(lib[mesh], r)
                P = np.array([pos[i] for i in ids])
                _CACHE[key] = locate(V, P) + (len(V),)
            bx, by, nv = _CACHE[key]
            if bx or by:
                problems.append((pn, mesh, gl, bx, by, nv))
                rep.err("%s: FLEXBODY %s (%s) grupos %s: %d de %d vertices sin nodo %s" % (
                    tag, mesh, pn, gl, bx or by, nv, "VX" if bx else "VY"))
    return problems
