"""
Analisis estatico de estabilidad numerica (sin BeamNG).

BeamNG integra la fisica a 2000 Hz con un esquema explicito. Un nodo de masa m unido
por vigas de rigidez total K y amortiguacion total C es estable si, aproximadamente,

    w*dt = sqrt(K/m)*dt < 2      y      C*dt/m < 2

En la practica los coches de serie se mantienen por debajo de ~1,3-1,5 en ambos
indices. Este modulo suma, nodo a nodo, las vigas (incluidos amortiguadores y topes),
hydros, slidenodes y barras de torsion del ensamblado y devuelve los nodos con
peores indices para localizar las causas de "Instability detected".
"""
import math
from collections import defaultdict

import numpy as np

from .jbeamio import table_rows

DT = 1.0 / 2000.0
DEFAULT_SPRING = 4300000.0
DEFAULT_DAMP = 580.0


def _num(v, variables, resolve, rep, ctx, default=0.0):
    if v is None or v == "":
        return default
    v = resolve(v, variables, rep, ctx)
    if v in ("FLT_MAX", None):
        return default
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def analyze(parts, order, variables, nodes, resolve, rep, dt=DT, mats=None):
    """nodes: dict id -> {"pos": [...], "w": masa}. Devuelve lista de dicts ordenada por riesgo.
    Si `mats` es un dict, se rellena con las matrices (K, C) de cada nodo (para combinarlas con
    las vigas que BeamNG genera en las ruedas)."""
    K = defaultdict(lambda: np.zeros((3, 3)))
    C = defaultdict(lambda: np.zeros((3, 3)))
    KL = defaultdict(lambda: np.zeros((3, 3)))
    CL = defaultdict(lambda: np.zeros((3, 3)))
    who = defaultdict(list)
    ISO = np.eye(3)

    def add(nid, k, c, kl=0.0, cl=0.0, src="", u=None):
        """u: direccion de la viga (None = isotropo, p.ej. slidenodes)."""
        if nid not in nodes:
            return
        M = np.outer(u, u) if u is not None else ISO
        K[nid] += k * M
        C[nid] += c * M
        KL[nid] += kl * M
        CL[nid] += cl * M
        who[nid].append((k + kl, c + cl, src))

    def unit(a, b):
        pa, pb = np.array(nodes[a]["pos"], float), np.array(nodes[b]["pos"], float)
        d = pb - pa
        n = np.linalg.norm(d)
        return d / n if n > 1e-9 else None

    for pn in order:
        p = parts[pn]
        for sec in ("beams", "hydros"):
            for r in table_rows(p.get(sec) or []):
                a, b = r.get("id1:"), r.get("id2:")
                if a not in nodes or b not in nodes:
                    continue
                ctx = "%s.%s %s-%s" % (pn, sec, a, b)
                bt = str(r.get("beamType", "|NORMAL"))
                k = _num(r.get("beamSpring", DEFAULT_SPRING), variables, resolve, rep, ctx, DEFAULT_SPRING)
                c = max(_num(r.get(key), variables, resolve, rep, ctx, 0.0)
                        for key in ("beamDamp", "beamDampRebound", "beamDampFast", "beamDampReboundFast"))
                if r.get("beamDamp") is None and "BOUNDED" not in bt:
                    c = max(c, DEFAULT_DAMP)
                kl = cl = 0.0
                if "BOUNDED" in bt:
                    kl = _num(r.get("beamLimitSpring"), variables, resolve, rep, ctx, 0.0)
                    cl = max(_num(r.get("beamLimitDamp"), variables, resolve, rep, ctx, 0.0),
                             _num(r.get("beamLimitDampRebound"), variables, resolve, rep, ctx, 0.0))
                name = r.get("name") or ""
                src = "%s:%s %s-%s%s" % (pn, sec, a, b, (" (%s)" % name) if name else "")
                u = unit(a, b)
                add(a, k, c, kl, cl, src, u)
                add(b, k, c, kl, cl, src, u)
        for r in table_rows(p.get("torsionbars") or []):
            ids = [r.get(k) for k in ("id1:", "id2:", "id3:", "id4:")]
            if not all(i in nodes for i in ids):
                continue
            spring = _num(r.get("spring"), variables, resolve, rep, "%s.torsionbars" % pn, 0.0)
            damp = _num(r.get("damp"), variables, resolve, rep, "%s.torsionbars" % pn, 0.0)
            p2, p3 = nodes[ids[1]]["pos"], nodes[ids[2]]["pos"]
            for end in (ids[0], ids[3]):
                pe = nodes[end]["pos"]
                r_arm = _dist_point_line(pe, p2, p3)
                if r_arm > 1e-3:
                    add(end, spring / r_arm ** 2, damp / r_arm ** 2, src="%s:torsionbar" % pn)
        rails = p.get("rails") or {}
        for r in table_rows(p.get("slidenodes") or []):
            nid = r.get("id:")
            k = _num(r.get("spring"), variables, resolve, rep, "%s.slidenodes" % pn, 0.0)
            add(nid, k, 0.0, src="%s:slidenode %s" % (pn, r.get("railName")))
            links = (rails.get(r.get("railName")) or {}).get("links:", [])
            for l in links:
                add(l, k / max(1, len(links)), 0.0, src="%s:rail %s" % (pn, r.get("railName")))
    out = []
    lam = lambda M: float(np.linalg.eigvalsh(M)[-1])
    if mats is not None:
        for nid in K:
            mats[nid] = (K[nid] + KL[nid] * 0.0, C[nid])
    for nid, d in nodes.items():
        m = d.get("w") or 0.0
        if m <= 0 or nid not in K:
            continue
        k, c = lam(K[nid]), lam(C[nid])
        kl, cl = lam(K[nid] + KL[nid]), lam(C[nid] + CL[nid])
        s = math.sqrt(k / m) * dt
        dd = c / m * dt
        sl = math.sqrt(kl / m) * dt
        dl = cl / m * dt
        out.append({"node": nid, "mass": m, "part": d.get("part"), "K": k, "C": c,
                    "stiff": s, "damp": dd, "stiff_lim": sl, "damp_lim": dl,
                    "risk": max(s, dd, 0.8 * sl, 0.8 * dl),
                    "top": sorted(who[nid], key=lambda t: -(t[0] * dt * dt / m + t[1] * dt / m))[:4]})
    out.sort(key=lambda e: -e["risk"])
    return out


def _dist_point_line(p, a, b):
    ax, ay, az = a
    bx, by, bz = b
    px, py, pz = p
    ux, uy, uz = bx - ax, by - ay, bz - az
    L2 = ux * ux + uy * uy + uz * uz
    if L2 < 1e-12:
        return math.dist(p, a)
    t = ((px - ax) * ux + (py - ay) * uy + (pz - az) * uz) / L2
    qx, qy, qz = ax + t * ux, ay + t * uy, az + t * uz
    return math.dist(p, (qx, qy, qz))


# --------------------------------------------------------------------------- ruedas generadas
def _wheel_rows(parts, order):
    """Filas de pressureWheels con su ambito acumulado (como las concatena BeamNG)."""
    scope = {}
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
            yield pn, d


def wheel_report(parts, order, variables, nodes, resolve, rep, dt=DT, base=None):
    """Aproxima la estructura que BeamNG genera para cada pressureWheel (anillos de buje y de
    neumatico con vigas de banda, periferia, flanco y refuerzos) y calcula los mismos indices de
    estabilidad para los nodos de buje, de neumatico y para los nodos del eje (node1/node2)."""
    out = []
    num = lambda v, d=0.0: _num(v, variables, resolve, rep, "pressureWheels", d)
    for pn, d in _wheel_rows(parts, order):
        n1, n2 = d.get("node1:"), d.get("node2:")
        if n1 not in nodes or n2 not in nodes:
            continue
        p1 = np.array(nodes[n1]["pos"], float)
        p2 = np.array(nodes[n2]["pos"], float)
        a = p2 - p1
        L = float(np.linalg.norm(a))
        a /= L
        ref = np.array([0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        u = np.cross(a, ref)
        u /= np.linalg.norm(u)
        v = np.cross(a, u)
        c = (p1 + p2) / 2
        N = int(num(d.get("numRays"), 10))
        hubR, R = num(d.get("hubRadius"), 0.2), num(d.get("radius"), 0.3)
        hubW, tW = num(d.get("hubWidth"), L), num(d.get("tireWidth"), L)
        has_tire = d.get("hasTire", True) is not False
        pos = {n1: p1, n2: p2}
        mass = {n1: float(nodes[n1].get("w") or 0), n2: float(nodes[n2].get("w") or 0)}
        hw, tw = num(d.get("hubNodeWeight"), 0.5), num(d.get("nodeWeight"), 0.3)
        for i in range(N):
            ang = 2 * math.pi * i / N
            r = u * math.cos(ang) + v * math.sin(ang)
            pos[("h1", i)] = c - a * hubW / 2 + r * hubR
            pos[("h2", i)] = c + a * hubW / 2 + r * hubR
            mass[("h1", i)] = mass[("h2", i)] = hw
            if has_tire:
                pos[("t1", i)] = c - a * tW / 2 + r * R
                pos[("t2", i)] = c + a * tW / 2 + r * R
                mass[("t1", i)] = mass[("t2", i)] = tw
        K = defaultdict(lambda: np.zeros((3, 3)))
        Cm = defaultdict(lambda: np.zeros((3, 3)))
        if base:
            # nodos del eje: sumar sus vigas de mangueta/suspension
            for q in (n1, n2):
                if q in base:
                    K[q] = K[q] + base[q][0]
                    Cm[q] = Cm[q] + base[q][1]

        def beam(x, y, k, cdamp):
            dvec = pos[y] - pos[x]
            nd = np.linalg.norm(dvec)
            if nd < 1e-9:
                return
            M = np.outer(dvec / nd, dvec / nd)
            for q in (x, y):
                K[q] += k * M
                Cm[q] += cdamp * M
        g = lambda key, dflt=0.0: num(d.get(key), dflt)
        for i in range(N):
            j, j2 = (i + 1) % N, (i + 2) % N
            # buje
            beam(("h1", i), ("h2", i), g("hubTreadBeamSpring"), g("hubTreadBeamDamp"))
            beam(("h1", i), ("h2", j), g("hubTreadBeamSpring"), g("hubTreadBeamDamp"))
            beam(("h1", i), ("h1", j), g("hubPeripheryBeamSpring"), g("hubPeripheryBeamDamp"))
            beam(("h2", i), ("h2", j), g("hubPeripheryBeamSpring"), g("hubPeripheryBeamDamp"))
            beam(n1, ("h1", i), g("hubSideBeamSpring"), g("hubSideBeamDamp"))
            beam(n2, ("h2", i), g("hubSideBeamSpring"), g("hubSideBeamDamp"))
            beam(n1, ("h2", i), g("hubSideBeamSpring"), g("hubSideBeamDamp"))
            beam(n2, ("h1", i), g("hubSideBeamSpring"), g("hubSideBeamDamp"))
            if not has_tire:
                continue
            # neumatico (el flanco trabaja estirado por la presion: rigidez de expansion)
            side_k = g("wheelSideBeamSpring") + g("wheelSideBeamSpringExpansion")
            side_c = max(g("wheelSideBeamDamp"), g("wheelSideBeamDampExpansion"))
            beam(("h1", i), ("t1", i), side_k, side_c)
            beam(("h2", i), ("t2", i), side_k, side_c)
            if d.get("enableTireSideReinfBeams"):
                rk = g("wheelSideReinfBeamSpring") + g("wheelSideReinfBeamSpringExpansion")
                rc = max(g("wheelSideReinfBeamDamp"), g("wheelSideReinfBeamDampExpansion"))
                beam(("h1", i), ("t1", j), rk, rc)
                beam(("h2", i), ("t2", j), rk, rc)
            if d.get("enableTireLbeams"):
                beam(("h1", i), ("t2", i), g("wheelSideBeamSpring"), g("wheelSideBeamDamp"))
                beam(("h2", i), ("t1", i), g("wheelSideBeamSpring"), g("wheelSideBeamDamp"))
            if d.get("enableTireReinfBeams"):
                beam(("h1", i), ("t2", j), g("wheelReinfBeamSpring"), g("wheelReinfBeamDamp"))
                beam(("h2", i), ("t1", j), g("wheelReinfBeamSpring"), g("wheelReinfBeamDamp"))
            beam(("t1", i), ("t2", i), g("wheelTreadBeamSpring"), g("wheelTreadBeamDamp"))
            beam(("t1", i), ("t2", j), g("wheelTreadBeamSpring"), g("wheelTreadBeamDamp"))
            if d.get("enableTreadReinfBeams"):
                beam(("t1", i), ("t2", j2), g("wheelTreadReinfBeamSpring"), g("wheelTreadReinfBeamDamp"))
            beam(("t1", i), ("t1", j), g("wheelPeripheryBeamSpring"), g("wheelPeripheryBeamDamp"))
            beam(("t2", i), ("t2", j), g("wheelPeripheryBeamSpring"), g("wheelPeripheryBeamDamp"))
            if d.get("enableTirePeripheryReinfBeams"):
                beam(("t1", i), ("t1", j2), g("wheelPeripheryReinfBeamSpring"), g("wheelPeripheryReinfBeamDamp"))
                beam(("t2", i), ("t2", j2), g("wheelPeripheryReinfBeamSpring"), g("wheelPeripheryReinfBeamDamp"))
        lam = lambda M: float(np.linalg.eigvalsh(M)[-1])
        worst = {}
        for q in K:
            m = mass.get(q, 0.0)
            if m <= 0:
                continue
            kind = "eje" if q in (n1, n2) else ("buje" if q[0].startswith("h") else "neumatico")
            s = math.sqrt(lam(K[q]) / m) * dt
            dd = lam(Cm[q]) / m * dt
            if kind not in worst or max(s, dd) > max(worst[kind][1], worst[kind][2]):
                worst[kind] = (m, s, dd)
        for kind, (m, s, dd) in worst.items():
            out.append({"part": pn, "wheel": d.get("name"), "kind": kind, "mass": m, "stiff": s, "damp": dd})
    return out
