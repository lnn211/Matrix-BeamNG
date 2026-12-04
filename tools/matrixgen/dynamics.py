"""
Modelo dinamico del vehiculo ensamblado (sin BeamNG): matrices globales de masa, rigidez y
amortiguacion de todos los nodos (incluidos los anillos de buje y neumatico que BeamNG genera
en cada rueda) y analisis de estabilidad numerica "de verdad".

stability.py estima la estabilidad nodo a nodo (rigidez de sus vigas frente a su masa). Eso
subestima el caso de dos nodos ligeros unidos entre si por una viga rigida: oscilan uno contra
otro con w^2 = k*(1/m1 + 1/m2), hasta sqrt(2) veces mas rapido que lo que ve cada nodo por
separado. Ademas la amortiguacion reduce el limite: con el integrador explicito de BeamNG
(Euler simplectico, 2000 Hz), un modo de frecuencia w y amortiguacion c (por unidad de masa)
es estable solo si

    (w*dt)^2 + 2*c*dt <= 4

Aqui se calculan los modos propios de toda la estructura (M^-1/2 K M^-1/2), su amortiguacion
modal y ese indice S = sqrt((w*dt)^2 + 2*c*dt) (2 = limite), y se indica que nodos y que vigas
participan en cada modo peligroso.
"""
import math
from collections import defaultdict

import numpy as np

from .jbeamio import table_rows
from .stability import _num, _wheel_rows, DT, DEFAULT_SPRING, DEFAULT_DAMP


def cutoff_factor(fc, dt=DT, theta=1.5):
    """Parte disipativa de la amortiguacion filtrada (dampCutoffHz) a la frecuencia de los modos
    criticos (w*dt ~ 1,5): filtro de primer orden sobre la velocidad, como el de BeamNG."""
    if not fc or fc <= 0:
        return 1.0
    w = 2 * math.pi * fc * dt
    a = w / (1 + w)
    den = complex(1 - (1 - a) * math.cos(theta), (1 - a) * math.sin(theta))
    return max(0.0, min(1.0, (a / den).real))


class System:
    def __init__(self):
        self.ids = []
        self.idx = {}
        self.pos = []
        self.mass = []
        self.part = []
        # elementos lineales: (i, j, k, c, origen, fila)
        self.beams = []
        # resistencia de las vigas de las piezas (beamDeform, beamStrength, breakGroup, tipo), en el
        # mismo orden que las primeras entradas de self.beams
        self.limits = []
        # rigidez generalizada (torsionbars, slidenodes): (lista de (indice, vector 3), k, c, origen)
        self.general = []

    def add_node(self, nid, pos, m, part):
        if nid in self.idx:
            return self.idx[nid]
        self.idx[nid] = len(self.ids)
        self.ids.append(nid)
        self.pos.append(np.asarray(pos, float))
        self.mass.append(float(m))
        self.part.append(part)
        return self.idx[nid]

    def finish(self):
        self.P = np.array(self.pos)
        self.M = np.array(self.mass)
        return self


def build(parts, order, variables, nodes, resolve, rep, wheels=True, limits=False):
    """Ensambla el sistema lineal de una configuracion. limits=True incluye los topes de todas las
    vigas |BOUNDED como si estuvieran apoyados; limits="bumpstops" solo los de los topes de
    suspension (los que definen shortBoundRange/longBoundRange; no los semiejes, que tienen holgura)."""
    S = System()
    for nid, d in nodes.items():
        S.add_node(nid, d["pos"], d.get("w") or 0.0, d.get("part"))
    for pn in order:
        p = parts[pn]
        for sec in ("beams", "hydros"):
            for r in table_rows(p.get(sec) or []):
                a, b = r.get("id1:"), r.get("id2:")
                if a not in S.idx or b not in S.idx:
                    continue
                ctx = "%s.%s %s-%s" % (pn, sec, a, b)
                bt = str(r.get("beamType", "|NORMAL"))
                k = _num(r.get("beamSpring", DEFAULT_SPRING), variables, resolve, rep, ctx, DEFAULT_SPRING)
                c = max(_num(r.get(key), variables, resolve, rep, ctx, 0.0)
                        for key in ("beamDamp", "beamDampRebound", "beamDampFast", "beamDampReboundFast"))
                if r.get("beamDamp") is None and "BOUNDED" not in bt:
                    c = max(c, DEFAULT_DAMP)
                if "BOUNDED" in bt and limits and (limits is True or "shortBoundRange" in r or "longBoundRange" in r):
                    k += _num(r.get("beamLimitSpring"), variables, resolve, rep, ctx, 0.0)
                    c = max(c, _num(r.get("beamLimitDamp"), variables, resolve, rep, ctx, 0.0),
                            _num(r.get("beamLimitDampRebound"), variables, resolve, rep, ctx, 0.0))
                c *= cutoff_factor(_num(r.get("dampCutoffHz"), variables, resolve, rep, ctx, 0.0))
                if k <= 0 and c <= 0:
                    continue
                S.beams.append((S.idx[a], S.idx[b], k, c, "%s:%s %s-%s" % (pn, sec, a, b), r))
                inf = float("inf")
                S.limits.append((_num(r.get("beamDeform"), variables, resolve, rep, ctx, inf),
                                 _num(r.get("beamStrength"), variables, resolve, rep, ctx, inf),
                                 r.get("breakGroup") or "", bt))
        for r in table_rows(p.get("torsionbars") or []):
            ids = [r.get(q) for q in ("id1:", "id2:", "id3:", "id4:")]
            if not all(i in S.idx for i in ids):
                continue
            spring = _num(r.get("spring"), variables, resolve, rep, "%s.torsionbars" % pn, 0.0)
            damp = _num(r.get("damp"), variables, resolve, rep, "%s.torsionbars" % pn, 0.0)
            g = _dihedral_gradient(*[np.asarray(nodes[i]["pos"], float) for i in ids])
            if g is not None:
                S.general.append(([(S.idx[i], g[n]) for n, i in enumerate(ids)], spring, damp,
                                  "%s:torsionbar %s" % (pn, "-".join(ids))))
        rails = p.get("rails") or {}
        for r in table_rows(p.get("slidenodes") or []):
            nid = r.get("id:")
            links = (rails.get(r.get("railName")) or {}).get("links:", [])
            if nid not in S.idx or len(links) < 2 or not all(l in S.idx for l in links):
                continue
            k = _num(r.get("spring"), variables, resolve, rep, "%s.slidenodes" % pn, 0.0)
            pa, pb = np.asarray(nodes[links[0]]["pos"], float), np.asarray(nodes[links[-1]]["pos"], float)
            u = (pb - pa) / np.linalg.norm(pb - pa)
            pn_ = np.asarray(nodes[nid]["pos"], float)
            t = float(np.clip(np.dot(pn_ - pa, u) / np.linalg.norm(pb - pa), 0.0, 1.0))
            # dos direcciones perpendiculares al rail: el nodo sigue al punto del rail
            ref = np.array([1.0, 0, 0]) if abs(u[0]) < 0.9 else np.array([0, 1.0, 0])
            for e in (np.cross(u, ref), None):
                if e is None:
                    e = np.cross(u, np.cross(u, ref))
                e = e / np.linalg.norm(e)
                S.general.append(([(S.idx[nid], e), (S.idx[links[0]], -(1 - t) * e), (S.idx[links[-1]], -t * e)],
                                  k, 0.0, "%s:slidenode %s" % (pn, nid)))
    if wheels:
        _add_wheels(S, parts, order, variables, nodes, resolve, rep)
    return S.finish()


def load_case(S, fixed, loads, top=6):
    """Analisis estatico lineal: nodos `fixed` empotrados (p. ej. todo el monocasco), cargas
    {nodo: vector N}. Devuelve las vigas que primero se deforman (beamDeform) y se rompen
    (beamStrength) al escalar la carga: [(factor de carga, origen, fuerza por unidad de carga)]."""
    K, _ = matrices(S)
    n = len(S.ids)
    free = np.ones(3 * n, bool)
    for q in fixed:
        if q in S.idx:
            i = S.idx[q]
            free[3 * i:3 * i + 3] = False
    F = np.zeros(3 * n)
    for q, v in loads.items():
        i = S.idx[q]
        F[3 * i:3 * i + 3] += v
    Kf = K[np.ix_(free, free)]
    Kf = Kf + np.eye(Kf.shape[0]) * (1e-6 * max(float(np.abs(np.diag(Kf)).max()), 1.0))
    x = np.zeros(3 * n)
    x[free] = np.linalg.solve(Kf, F[free])
    X = x.reshape(-1, 3)
    yld, brk = [], []
    for e, (i, j, k, c, src, r) in enumerate(S.beams[:len(S.limits)]):
        d = S.P[j] - S.P[i]
        L = np.linalg.norm(d)
        if L < 1e-9 or k <= 0:
            continue
        f = k * float(np.dot(X[j] - X[i], d / L))
        if abs(f) < 1e-9:
            continue
        deform, strength, bg, bt = S.limits[e]
        if "SUPPORT" in bt and f > 0:
            continue
        yld.append((deform / abs(f), src, f))
        brk.append((strength / abs(f), src, f))
    yld.sort(key=lambda t: t[0])
    brk.sort(key=lambda t: t[0])
    return yld[:top], brk[:top], X


def _dihedral_gradient(p1, p2, p3, p4):
    b1, b2, b3 = p2 - p1, p3 - p2, p4 - p3
    n1, n2 = np.cross(b1, b2), np.cross(b2, b3)
    L2 = float(np.dot(b2, b2))
    if np.dot(n1, n1) < 1e-12 or np.dot(n2, n2) < 1e-12 or L2 < 1e-12:
        return None
    L = math.sqrt(L2)
    g1 = -L / np.dot(n1, n1) * n1
    g4 = L / np.dot(n2, n2) * n2
    g2 = (np.dot(b1, b2) / L2 - 1) * g1 - np.dot(b3, b2) / L2 * g4
    g3 = (np.dot(b3, b2) / L2 - 1) * g4 - np.dot(b1, b2) / L2 * g1
    return [g1, g2, g3, g4]


def _add_wheels(S, parts, order, variables, nodes, resolve, rep):
    num = lambda v, d=0.0: _num(v, variables, resolve, rep, "pressureWheels", d)
    for pn, d in _wheel_rows(parts, order):
        n1, n2 = d.get("node1:"), d.get("node2:")
        if n1 not in S.idx or n2 not in S.idx:
            continue
        name = d.get("name") or pn
        p1 = np.asarray(nodes[n1]["pos"], float)
        p2 = np.asarray(nodes[n2]["pos"], float)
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
        hw, tw = num(d.get("hubNodeWeight"), 0.5), num(d.get("nodeWeight"), 0.3)
        H1, H2, T1, T2 = [], [], [], []
        for i in range(N):
            ang = 2 * math.pi * i / N
            r = u * math.cos(ang) + v * math.sin(ang)
            H1.append(S.add_node((name, "h1", i), c - a * hubW / 2 + r * hubR, hw, pn))
            H2.append(S.add_node((name, "h2", i), c + a * hubW / 2 + r * hubR, hw, pn))
            if has_tire:
                T1.append(S.add_node((name, "t1", i), c - a * tW / 2 + r * R, tw, pn))
                T2.append(S.add_node((name, "t2", i), c + a * tW / 2 + r * R, tw, pn))
        g = lambda key, dflt=0.0: num(d.get(key), dflt)
        i1, i2 = S.idx[n1], S.idx[n2]
        src = "%s:rueda %s" % (pn, name)

        def beam(x, y, k, cd, what):
            # amortiguacion filtrada (wheel...BeamDampCutoffHz) segun el tipo de viga
            key = {"banda": "wheelTreadBeamDampCutoffHz", "refuerzo banda": "wheelTreadReinfBeamDampCutoffHz",
                   "periferia": "wheelPeripheryBeamDampCutoffHz", "refuerzo": "wheelReinfBeamDampCutoffHz",
                   "refuerzo periferia": "wheelPeripheryReinfBeamDampCutoffHz"}.get(what)
            if key:
                cd *= cutoff_factor(g(key))
            if k > 0 or cd > 0:
                S.beams.append((x, y, k, cd, "%s %s" % (src, what), None))
        for i in range(N):
            j, j2 = (i + 1) % N, (i + 2) % N
            beam(H1[i], H2[i], g("hubTreadBeamSpring"), g("hubTreadBeamDamp"), "buje banda")
            beam(H1[i], H2[j], g("hubTreadBeamSpring"), g("hubTreadBeamDamp"), "buje banda")
            beam(H1[i], H1[j], g("hubPeripheryBeamSpring"), g("hubPeripheryBeamDamp"), "buje periferia")
            beam(H2[i], H2[j], g("hubPeripheryBeamSpring"), g("hubPeripheryBeamDamp"), "buje periferia")
            for x, y in ((i1, H1[i]), (i2, H2[i]), (i1, H2[i]), (i2, H1[i])):
                beam(x, y, g("hubSideBeamSpring"), g("hubSideBeamDamp"), "buje lateral")
            if not has_tire:
                continue
            side_k = g("wheelSideBeamSpring") + g("wheelSideBeamSpringExpansion")
            side_c = max(g("wheelSideBeamDamp"), g("wheelSideBeamDampExpansion"))
            beam(H1[i], T1[i], side_k, side_c, "flanco")
            beam(H2[i], T2[i], side_k, side_c, "flanco")
            if d.get("enableTireSideReinfBeams"):
                rk = g("wheelSideReinfBeamSpring") + g("wheelSideReinfBeamSpringExpansion")
                rc = max(g("wheelSideReinfBeamDamp"), g("wheelSideReinfBeamDampExpansion"))
                beam(H1[i], T1[j], rk, rc, "refuerzo flanco")
                beam(H2[i], T2[j], rk, rc, "refuerzo flanco")
            if d.get("enableTireLbeams"):
                beam(H1[i], T2[i], g("wheelSideBeamSpring"), g("wheelSideBeamDamp"), "L")
                beam(H2[i], T1[i], g("wheelSideBeamSpring"), g("wheelSideBeamDamp"), "L")
            if d.get("enableTireReinfBeams"):
                beam(H1[i], T2[j], g("wheelReinfBeamSpring"), g("wheelReinfBeamDamp"), "refuerzo")
                beam(H2[i], T1[j], g("wheelReinfBeamSpring"), g("wheelReinfBeamDamp"), "refuerzo")
            beam(T1[i], T2[i], g("wheelTreadBeamSpring"), g("wheelTreadBeamDamp"), "banda")
            beam(T1[i], T2[j], g("wheelTreadBeamSpring"), g("wheelTreadBeamDamp"), "banda")
            if d.get("enableTreadReinfBeams"):
                beam(T1[i], T2[j2], g("wheelTreadReinfBeamSpring"), g("wheelTreadReinfBeamDamp"), "refuerzo banda")
            beam(T1[i], T1[j], g("wheelPeripheryBeamSpring"), g("wheelPeripheryBeamDamp"), "periferia")
            beam(T2[i], T2[j], g("wheelPeripheryBeamSpring"), g("wheelPeripheryBeamDamp"), "periferia")
            if d.get("enableTirePeripheryReinfBeams"):
                beam(T1[i], T1[j2], g("wheelPeripheryReinfBeamSpring"), g("wheelPeripheryReinfBeamDamp"), "refuerzo periferia")
                beam(T2[i], T2[j2], g("wheelPeripheryReinfBeamSpring"), g("wheelPeripheryReinfBeamDamp"), "refuerzo periferia")


def matrices(S):
    """K y C globales (3N x 3N, densas)."""
    n = len(S.ids)
    K = np.zeros((3 * n, 3 * n))
    C = np.zeros((3 * n, 3 * n))
    for i, j, k, c, _, _ in S.beams:
        d = S.P[j] - S.P[i]
        L = np.linalg.norm(d)
        if L < 1e-9:
            continue
        uu = np.outer(d / L, d / L)
        for M, val in ((K, k), (C, c)):
            if val == 0:
                continue
            e = val * uu
            M[3 * i:3 * i + 3, 3 * i:3 * i + 3] += e
            M[3 * j:3 * j + 3, 3 * j:3 * j + 3] += e
            M[3 * i:3 * i + 3, 3 * j:3 * j + 3] -= e
            M[3 * j:3 * j + 3, 3 * i:3 * i + 3] -= e
    for terms, k, c, _ in S.general:
        g = np.zeros(3 * n)
        for q, vec in terms:
            g[3 * q:3 * q + 3] += vec
        nz = np.nonzero(g)[0]
        if k:
            K[np.ix_(nz, nz)] += k * np.outer(g[nz], g[nz])
        if c:
            C[np.ix_(nz, nz)] += c * np.outer(g[nz], g[nz])
    return K, C


def modal_stability(S, dt=DT, threshold=1.5, top=12):
    """Modos de la estructura con indice S = sqrt((w*dt)^2 + 2*c*dt) por encima de `threshold`.
    Devuelve (lista de modos peligrosos, indice maximo, indice maximo de amortiguacion pura)."""
    K, C = matrices(S)
    m = np.repeat(np.maximum(S.M, 1e-4), 3)
    mi = 1.0 / np.sqrt(m)
    Kh = K * mi[:, None] * mi[None, :]
    Ch = C * mi[:, None] * mi[None, :]
    w2, V = np.linalg.eigh(Kh)
    w2 = np.maximum(w2, 0.0)
    cm = np.maximum(np.einsum("ij,ij->j", V, Ch @ V), 0.0)          # amortiguacion modal (1/s)
    x2 = w2 * dt * dt
    idxs = np.sqrt(x2 + 2.0 * cm * dt)
    cmax = float(np.linalg.eigvalsh(Ch)[-1]) * dt
    out = []
    for k in np.argsort(-idxs)[:top]:
        if idxs[k] < threshold:
            break
        v = V[:, k].reshape(-1, 3)
        amp = np.linalg.norm(v, axis=1)
        share = amp ** 2 / max(float((amp ** 2).sum()), 1e-30)
        nodes = [(S.ids[q], S.part[q], S.mass[q], float(share[q])) for q in np.argsort(-share)[:4]]
        # vigas que mas energia almacenan en el modo
        en = []
        for i, j, kk, c, src, _ in S.beams:
            d = S.P[j] - S.P[i]
            L = np.linalg.norm(d)
            if L < 1e-9:
                continue
            u = d / L
            dl = float(np.dot(v[j] * mi[3 * j] - v[i] * mi[3 * i], u))
            en.append((kk * dl * dl + c * abs(dl) * math.sqrt(w2[k]) * 0.0, src, kk, c))
        en.sort(key=lambda t: -t[0])
        tot = sum(e[0] for e in en) or 1.0
        out.append({"index": float(idxs[k]), "wdt": float(math.sqrt(x2[k])), "cdt": float(cm[k] * dt),
                    "freq": float(math.sqrt(w2[k]) / (2 * math.pi)), "nodes": nodes,
                    "beams": [(src, kk, c, e / tot) for e, src, kk, c in en[:3]]})
    return out, float(idxs.max()), cmax


def worst_by_part(modes):
    """El modo mas peligroso de cada pieza (la del nodo que mas participa)."""
    groups = {}
    for md in modes:
        p = md["nodes"][0][1]
        if p not in groups or md["index"] > groups[p]["index"]:
            groups[p] = md
    return sorted(groups.values(), key=lambda m: -m["index"])


def describe(md):
    nn = lambda n: n if isinstance(n, str) else "/".join(map(str, n))
    return "S=%.2f (w*dt=%.2f, c*dt=%.2f, %.0f Hz) nodos %s; vigas %s" % (
        md["index"], md["wdt"], md["cdt"], md["freq"],
        ", ".join("%s %.2f kg" % (nn(n), m) for n, p, m, s in md["nodes"][:3]),
        "; ".join("%s (k=%.0f c=%.0f)" % (src.split(":", 1)[-1], k, c) for src, k, c, e in md["beams"][:2]))
