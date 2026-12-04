"""
Rigidizador automatico de estructuras JBeam.

Una celosia de nodos y vigas solo resiste esfuerzos axiales: una zona de una sola capa de
nodos sin diagonales ni refuerzos fuera de su plano se comporta como una membrana (una
tela) y ondea o se dobla sin resistencia. En BeamNG eso se ve como carroceria "de tela".

Este modulo:
  * monta la matriz de rigidez lineal de una pieza (vigas axiales) y su matriz de masas,
  * calcula sus modos propios libres (los 6 primeros son de solido rigido),
  * mientras el primer modo elastico este por debajo del objetivo, anade la viga entre dos
    nodos cercanos que mas energia de deformacion anade a ese modo (relacion de Rayleigh),
  * puede crear antes una capa interior de nodos para piezas de una sola capa (capo,
    porton, aletas, paragolpes), como el bastidor interior de una pieza real.
Tambien calcula la rigidez a torsion de la carroceria para documentarla.
"""
import math

import numpy as np


def assemble(ids, pos, beams):
    idx = {n: i for i, n in enumerate(ids)}
    N = len(ids)
    K = np.zeros((3 * N, 3 * N))
    for a, b, k in beams:
        if a not in idx or b not in idx:
            continue
        u = pos[b] - pos[a]
        L = float(np.linalg.norm(u))
        if L < 1e-6:
            continue
        u = u / L
        ke = k * np.outer(u, u)
        i, j = idx[a], idx[b]
        K[3 * i:3 * i + 3, 3 * i:3 * i + 3] += ke
        K[3 * j:3 * j + 3, 3 * j:3 * j + 3] += ke
        K[3 * i:3 * i + 3, 3 * j:3 * j + 3] -= ke
        K[3 * j:3 * j + 3, 3 * i:3 * i + 3] -= ke
    return K


def modes(ids, pos, mass, beams, fixed=()):
    """Modos propios de los nodos `ids`. Los nodos `fixed` (anclajes a otras piezas) entran en el
    montaje pero se consideran empotrados: asi se estudia la pieza montada en el coche."""
    fixed = [n for n in fixed if n not in set(ids)]
    allids = list(ids) + list(fixed)
    K = assemble(allids, pos, beams)
    n = 3 * len(ids)
    K = K[:n, :n]
    m = np.repeat(np.array([max(mass[q], 1e-3) for q in ids]), 3)
    mi = 1.0 / np.sqrt(m)
    w2, psi = np.linalg.eigh(K * mi[:, None] * mi[None, :])
    f = np.sqrt(np.maximum(w2, 0.0)) / (2 * math.pi)
    return f, psi * mi[:, None]


def mirror_map(pos, ids, tol=2e-3):
    """Nodo simetrico (x -> -x) de cada nodo de `ids` que lo tenga (los del plano medio: el mismo)."""
    keys = {}
    for n in ids:
        p = pos[n]
        keys[(round(p[0] / tol), round(p[1] / tol), round(p[2] / tol))] = n
    out = {}
    for n in ids:
        p = pos[n]
        m = keys.get((round(-p[0] / tol), round(p[1] / tol), round(p[2] / tol)))
        if m is not None:
            out[n] = m
    return out


def node_stiffness(beams, pos, out=None):
    """Rigidez direccional (3x3) que las vigas (a, b, k) dan a cada nodo."""
    out = {} if out is None else out
    for a, b, k in beams:
        if a not in pos or b not in pos:
            continue
        u = pos[b] - pos[a]
        L = float(np.linalg.norm(u))
        if L < 1e-9:
            continue
        uu = np.outer(u / L, u / L) * k
        for q in (a, b):
            out[q] = out[q] + uu if q in out else uu.copy()
    return out


def stiffen(ids, pos, mass, beams, k_new, radius, f_target, max_add=200, allow=None, min_len=0.05, nmodes=4,
            fixed=(), stab_limit=1.35, dt=1.0 / 2000.0, mirror=None, anchors=(), kn0=None):
    """Anade vigas hasta que el primer modo elastico libre supere f_target (Hz).

    ids: nodos de la pieza; pos: id -> np.array; mass: id -> kg; beams: lista (a, b, k).
    allow(a, b) -> bool filtra los candidatos. mirror: nodo -> nodo simetrico; si se da, cada viga
    se anade junto con su simetrica (la estructura sigue siendo simetrica: el coche no "tira" de
    un lado ni se deforma distinto a cada lado). anchors: nodos de otras piezas (entre los fijos) a
    los que tambien se pueden anadir vigas. kn0: rigidez 3x3 que ya tiene cada nodo en el coche
    completo (para el control de estabilidad; mass debe incluir entonces los anclajes).
    Devuelve (vigas anadidas, frecuencias final)."""
    ids = list(ids)
    anchors = [n for n in anchors if n not in set(ids)]
    existing = {frozenset((a, b)) for a, b, _ in beams}
    cand = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:] + anchors:
            if frozenset((a, b)) in existing:
                continue
            L = float(np.linalg.norm(pos[b] - pos[a]))
            if min_len <= L <= radius and (allow is None or allow(a, b)):
                cand.append((a, b, L))
    index = {frozenset((a, b)): i for i, (a, b, _) in enumerate(cand)}
    alive = np.ones(len(cand), bool)
    work = list(beams)
    added = []
    idx = {n: i for i, n in enumerate(ids + anchors)}
    nfree = len(ids)
    r0 = 0 if fixed else 6           # modos de solido rigido (pieza libre)
    # rigidez direccional por nodo: una viga nueva solo se acepta si sus dos nodos siguen siendo
    # estables a 2000 Hz (sqrt(lambda_max/m)*dt <= stab_limit; BeamNG diverge por encima de ~2)
    if kn0 is None:
        Kn = {n: np.zeros((3, 3)) for n in ids}
        node_stiffness([(a, b, k) for a, b, k in beams if a in Kn or b in Kn], pos, Kn)
        Kn = {n: Kn[n] for n in ids}
    else:
        Kn = {n: np.array(kn0[n]) if n in kn0 else np.zeros((3, 3)) for n in ids + anchors if n in mass}

    def trial(group):
        """Rigidez de los nodos con las vigas `group` anadidas, o None si alguno se vuelve inestable."""
        out = {}
        for g in group:
            a, b, _ = cand[g]
            uu = np.outer(U[g], U[g]) * k_new
            for q in (a, b):
                if q in Kn:
                    out[q] = out.get(q, Kn[q]) + uu
        for q, K in out.items():
            lam = float(np.linalg.eigvalsh(K)[-1])
            if math.sqrt(max(lam, 0.0) / max(mass[q], 1e-3)) * dt > stab_limit:
                return None
        return out
    f, V = modes(ids, pos, mass, work, fixed)
    A = np.array([[idx[a], idx[b]] for a, b, _ in cand], int) if cand else np.zeros((0, 2), int)
    U = np.array([(pos[b] - pos[a]) / L for a, b, L in cand]) if cand else np.zeros((0, 3))
    Lc = np.array([L for _, _, L in cand]) if cand else np.zeros(0)
    while len(added) < max_add:
        if len(f) <= r0 or f[r0] >= f_target or not alive.any():
            break
        # puntuacion: energia que la viga nueva anade a los modos elasticos mas flojos, ponderada
        # por 1/f^2 (un modo casi libre pesa mucho mas que uno ya rigido)
        score = np.zeros(len(A))
        for k in range(r0, min(r0 + nmodes, V.shape[1])):
            v = np.vstack([V[:, k].reshape(-1, 3), np.zeros((len(idx) - nfree, 3))])
            d = ((v[A[:, 1]] - v[A[:, 0]]) * U).sum(1)
            score += d * d / max(f[k], 0.05) ** 2
        score /= np.maximum(Lc, 0.25)
        score[~alive] = -1.0
        best = None
        for c in np.argsort(-score)[:80]:
            if score[c] <= 1e-18:
                break
            group = [int(c)]
            if mirror:
                a, b, _ = cand[c]
                if a in mirror and b in mirror:
                    m = index.get(frozenset((mirror[a], mirror[b])))
                    if m is not None and m != c and alive[m]:
                        group.append(int(m))
            kt = trial(group)
            if kt is not None:
                best = (group, kt)
                break
        if best is None:
            break
        group, kt = best
        Kn.update(kt)
        for g in group:
            a, b, _ = cand[g]
            alive[g] = False
            work.append((a, b, k_new))
            added.append((a, b))
        f, V = modes(ids, pos, mass, work, fixed)
    return added, f[r0:]


def inner_layer(skin, pos, center, offset, spacing, k_near=5, per=2.5, sym=False):
    """Nodos interiores para una pieza de una sola capa (como el bastidor de un capo real).

    Se eligen ~len(skin)/per centros repartidos por muestreo del punto mas lejano; cada centro
    da un nodo interior desplazado `offset` m hacia `center`, unido a los nodos de piel de su
    zona y a los `k_near` mas cercanos (piramides: rigidez fuera del plano). Con sym=True los
    centros se eligen en la mitad x >= 0 y se reflejan (pieza simetrica respecto al plano medio).
    Devuelve lista de (posicion, [nodos de piel])."""
    P = np.array([pos[n] for n in skin])
    n = len(skin)
    if n < 3:
        return []
    tol = 2e-3
    m = max(3, int(round(n / per)))
    pool = np.where(P[:, 0] >= -tol)[0] if sym else np.arange(n)
    first = pool[int(np.argmin(np.linalg.norm(P[pool] - P.mean(0), axis=1)))]
    centers = []

    def add_center(p):
        centers.append(p.copy())
        if sym and abs(p[0]) > tol:
            q = p.copy()
            q[0] = -q[0]
            centers.append(q)
    add_center(P[first])
    d = np.min(np.linalg.norm(P[:, None, :] - np.array(centers)[None, :, :], axis=2), axis=1)
    while len(centers) < m:
        i = pool[int(np.argmax(d[pool]))]
        if d[i] < spacing * 0.5:
            break
        add_center(P[i])
        d = np.min(np.linalg.norm(P[:, None, :] - np.array(centers)[None, :, :], axis=2), axis=1)
    centers = np.array(centers)
    D = np.linalg.norm(P[:, None, :] - centers[None, :, :], axis=2)
    dmin = D.min(1)
    out = []
    for c in range(len(centers)):
        # empates (nodos del plano medio equidistantes de dos centros simetricos): a ambos
        sel = np.where(D[:, c] <= dmin + 1e-6)[0]
        if not len(sel):
            continue
        cen = P[sel].mean(0)
        dc = np.linalg.norm(P - cen, axis=1)
        dk = np.sort(dc)[min(k_near, n) - 1]
        near = np.where(dc <= dk + 1e-6)[0]
        members = sorted({skin[i] for i in sel} | {skin[i] for i in near})
        dv = np.asarray(center, float) - cen
        nd = np.linalg.norm(dv)
        if nd < 1e-6:
            continue
        out.append((cen + dv / nd * offset, members))
    return out


def torsion(ids, pos, beams, fixed, left, right, force=1000.0):
    """Rigidez a torsion (Nm/grado): nodos `fixed` empotrados, par vertical en left/right."""
    idx = {n: i for i, n in enumerate(ids)}
    K = assemble(ids, pos, beams)
    N = len(ids)
    free = np.ones(3 * N, bool)
    for n in fixed:
        free[3 * idx[n]:3 * idx[n] + 3] = False
    F = np.zeros(3 * N)
    F[3 * idx[left] + 2] = force
    F[3 * idx[right] + 2] = -force
    x = np.zeros(3 * N)
    Kf = K[np.ix_(free, free)] + np.eye(int(free.sum())) * 1e-3
    x[free] = np.linalg.solve(Kf, F[free])
    dl, dr = x[3 * idx[left] + 2], x[3 * idx[right] + 2]
    track = abs(pos[left][0] - pos[right][0])
    ang = math.degrees(math.atan((dl - dr) / track))
    return force * track / max(abs(ang), 1e-12)
