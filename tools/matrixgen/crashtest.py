"""
Ensayo de choque virtual (sin BeamNG): integra la estructura JBeam ensamblada como lo hace
BeamNG (Euler simplectico a 2000 Hz, vigas muelle-amortiguador con deformacion plastica cuando la
fuerza pasa de beamDeform y rotura cuando pasa de beamStrength, con sus breakGroups) y la empuja
contra un muro rigido que avanza a velocidad constante. Devuelve la curva fuerza-aplastamiento.

No reproduce las colisiones entre nodos y triangulos del propio coche (en BeamNG el material
aplastado se apila y la fuerza sube al final): sirve para la primera parte del aplastamiento, que
es la que fija si la parte delantera se deforma como la de un coche real o como un bloque.

Referencia: un compacto de ~1300 kg contra un muro rigido a 56 km/h se aplasta ~0,55-0,65 m con
una fuerza media de ~250 kN (dinamica; estatica ~20 % menos). Un frontal que no baja de 400-500 kN
en los primeros 30 cm es "indestructible"; uno que se aplasta con menos de 100 kN es "de papel".
"""
import numpy as np

from . import dynamics


def _arrays(S):
    nb = len(S.limits)
    I = np.array([b[0] for b in S.beams[:nb]], int)
    J = np.array([b[1] for b in S.beams[:nb]], int)
    K = np.array([b[2] for b in S.beams[:nb]], float)
    C = np.array([b[3] for b in S.beams[:nb]], float)
    DEF = np.array([l[0] for l in S.limits], float)
    STR = np.array([l[1] for l in S.limits], float)
    BG = [l[2] for l in S.limits]
    SUP = np.array(["SUPPORT" in str(l[3]) for l in S.limits], bool)
    BND = np.array(["BOUNDED" in str(l[3]) for l in S.limits], bool)
    return I, J, K, C, DEF, STR, BG, SUP, BND


def run(S, nodes, fixed, direction=(0.0, 1.0, 0.0), speed=1.0, crush=0.6, dt=1.0 / 2000.0, region=None,
        collide=None, report_every=0.02):
    """Muro perpendicular a `direction` que avanza hacia el coche (en el sentido de `direction`) a
    `speed` m/s, desde el nodo mas adelantado hasta `crush` m. `fixed`: nodos inmoviles (la parte
    del coche que no se aplasta). `region(pos)`: opcional, limita el muro (choque descentrado).
    Devuelve dict con la curva [(aplastamiento, fuerza N)] y las vigas deformadas/rotas."""
    I, J, K, C, DEF, STR, BG, SUP, BND = _arrays(S)
    P = S.P.copy()
    P0 = S.P.copy()
    V = np.zeros_like(P)
    M = np.maximum(S.M, 1e-3)[:, None]
    n = len(S.ids)
    dvec = np.asarray(direction, float)
    dvec /= np.linalg.norm(dvec)
    d0 = P[I] - P[J]
    L0 = np.linalg.norm(P[J] - P[I], axis=1)
    alive = (K > 0) & (L0 > 1e-6)
    yielded = np.zeros(len(I), bool)
    fix = np.zeros(n, bool)
    for q in fixed:
        if q in S.idx:
            fix[S.idx[q]] = True
    col = np.ones(n, bool)
    if collide is not None:
        for q, ok in collide.items():
            if q in S.idx:
                col[S.idx[q]] = ok
    s = P @ dvec
    inwall = col.copy()
    if region is not None:
        inwall &= np.array([bool(region(p)) for p in P])
    # el muro empieza en el nodo mas saliente de la zona que golpea
    wall0 = float(s[inwall].min())
    # generales (barras de torsion, slidenodes) como rigidez lineal alrededor de la posicion inicial
    gen = [(np.array([q for q, _ in t]), np.array([v for _, v in t]), k) for t, k, c, _ in S.general]
    groups = {}
    for e, g in enumerate(BG):
        if g:
            groups.setdefault(g, []).append(e)
    steps = int(crush / speed / dt)
    curve = []
    imp, t_acc = 0.0, 0.0
    rep_steps = max(1, int(round(report_every / speed / dt)))
    for step in range(steps):
        wall = wall0 + speed * dt * step
        d = P[J] - P[I]
        L = np.linalg.norm(d, axis=1)
        L = np.where(L < 1e-9, 1e-9, L)
        u = d / L[:, None]
        ext = L - L0
        fs = K * ext
        # plasticidad perfecta: la longitud de reposo se ajusta para que |fs| = beamDeform
        over = alive & ~BND & (np.abs(fs) > DEF)
        if over.any():
            L0[over] = L[over] - np.sign(ext[over]) * DEF[over] / K[over]
            fs[over] = np.sign(ext[over]) * DEF[over]
            yielded |= over
        # rotura (y la de su breakGroup)
        brk = alive & (np.abs(fs) > STR)
        if brk.any():
            for e in np.nonzero(brk)[0]:
                alive[e] = False
                for e2 in groups.get(BG[e], ()):
                    alive[e2] = False
        vrel = np.einsum("ij,ij->i", V[J] - V[I], u)
        f = fs + C * vrel
        f = np.where(SUP & (ext > 0), 0.0, f)
        f = np.where(alive, f, 0.0)
        F = np.zeros((n, 3))
        fu = f[:, None] * u
        for ax in range(3):
            F[:, ax] += np.bincount(I, weights=fu[:, ax], minlength=n)
            F[:, ax] -= np.bincount(J, weights=fu[:, ax], minlength=n)
        for idxs, vecs, k in gen:
            g = np.einsum("ij,ij->", P[idxs] - P0[idxs], vecs)
            F[idxs] -= k * g * vecs
        V += dt * F / M
        V[fix] = 0.0
        P += dt * V
        P[fix] = P0[fix]
        # muro: los nodos que lo atraviesan se colocan sobre el y siguen su velocidad
        s = P @ dvec
        hit = inwall & (s < wall)
        force = 0.0
        if hit.any():
            dv = speed - V[hit] @ dvec
            dv = np.maximum(dv, 0.0)
            force = float((M[hit, 0] * dv).sum() / dt)
            P[hit] += (wall - s[hit])[:, None] * dvec
            V[hit] += dv[:, None] * dvec
        imp += force * dt
        t_acc += dt
        if (step + 1) % rep_steps == 0:
            # fuerza media del tramo (impulso / tiempo)
            curve.append([wall - wall0, imp / t_acc])
            imp, t_acc = 0.0, 0.0
    return {"curve": curve, "yielded": yielded, "alive": alive, "P": P, "S": S}


def summary(res, S, nodes, parts_of_interest=None):
    """Fuerzas medias por tramos y piezas que se han deformado o roto."""
    curve = np.array(res["curve"])
    out = {}
    for a, b in ((0.0, 0.15), (0.15, 0.30), (0.30, 0.45), (0.45, 0.60)):
        m = (curve[:, 0] >= a) & (curve[:, 0] < b)
        if m.any():
            out["%.2f-%.2f" % (a, b)] = float(curve[m, 1].mean())
    per_part = {}
    for e, (i, j, k, c, src, r) in enumerate(S.beams[:len(S.limits)]):
        part = src.split(":", 1)[0]
        d = per_part.setdefault(part, [0, 0, 0])
        d[0] += 1
        if res["yielded"][e]:
            d[1] += 1
        if not res["alive"][e] and k > 0:
            d[2] += 1
    return out, per_part


# --------------------------------------------------------------------------- ensayos de referencia
CURB_WEIGHT_N = 1305 * 9.81


def _avg(curve, a, b):
    vals = [f for c, f in curve if a <= c < b]
    return sum(vals) / len(vals) if vals else 0.0


def _peak(curve, upto):
    vals = [f for c, f in curve if c <= upto]
    return max(vals) if vals else 0.0


def suite(parts, order, variables, nodes, resolve, rep):
    """Ensayos virtuales de la configuracion por defecto: resistencia de la suspension (cargas en
    la rueda) y choques (frontal, descentrado, trasero, puerta FMVSS 214, techo FMVSS 216).
    Devuelve (lineas de informe, avisos)."""
    import math
    lines, warns = [], []
    S = dynamics.build(parts, order, variables, nodes, resolve, rep, wheels=False, limits="bumpstops")
    body = [n for n, d in nodes.items() if d["part"] == "hyundai_matrix_body"]
    # --- suspension
    cases = [("del. lateral", ["fw1l", "fw1ll"], (-1, 0, 0)), ("del. longitudinal", ["fw1l", "fw1ll"], (0, 1, 0)),
             ("del. vertical", ["fw1l", "fw1ll"], (0, 0, 1)), ("tras. lateral", ["rw1l", "rw1ll"], (-1, 0, 0)),
             ("tras. longitudinal", ["rw1l", "rw1ll"], (0, 1, 0)), ("tras. vertical", ["rw1l", "rw1ll"], (0, 0, 1))]
    parts_txt = []
    for name, ax, vec in cases:
        if not all(q in S.idx for q in ax):
            continue
        yld, brk, _ = dynamics.load_case(S, body, {q: np.array(vec, float) / len(ax) for q in ax}, top=1)
        y, b = yld[0][0] / 1000, brk[0][0] / 1000
        parts_txt.append("%s cede %.0f / rompe %.0f kN" % (name, y, b))
        if not 12 <= y <= 40:
            warns.append("suspension %s: cede con %.0f kN en la rueda (%s); un coche real, 15-30 kN" % (
                name, y, yld[0][1]))
    if all(q in S.idx for q in ("fw1l", "fw1ll")):
        p1, p2 = S.P[S.idx["fw1l"]], S.P[S.idx["fw1ll"]]
        F = 1000.0 / max(abs(p1[0] - p2[0]), 1e-3)
        yld, brk, _ = dynamics.load_case(S, body, {"fw1l": np.array([0, F, 0]), "fw1ll": np.array([0, -F, 0])}, top=1)
        parts_txt.append("par de giro cede %.1f / rompe %.1f kNm" % (yld[0][0], brk[0][0]))
        if not 0.8 <= yld[0][0] <= 3.0:
            warns.append("bieleta de direccion: cede con %.1f kNm de par de giro (real ~1-2 kNm)" % yld[0][0])
    lines.append("Suspension (carga en el centro de la rueda): " + "; ".join(parts_txt))
    # --- choques
    S = dynamics.build(parts, order, variables, nodes, resolve, rep, wheels=False, limits=False)
    pos = lambda n: nodes[n]["pos"]
    tests = {
        "frontal": dict(fixed=[n for n in nodes if pos(n)[1] > 1.6], direction=(0, 1, 0), speed=1.0, crush=0.6),
        "descentrado 50 %": dict(fixed=[n for n in nodes if pos(n)[1] > 1.6], direction=(0, 1, 0), speed=1.0,
                                 crush=0.6, region=lambda p: p[0] > 0.0),
        "trasero": dict(fixed=[n for n in nodes if pos(n)[1] < 0.9], direction=(0, -1, 0), speed=1.0, crush=0.6),
        "puerta (FMVSS 214)": dict(fixed=[n for n in nodes if pos(n)[0] < -0.5], direction=(-1, 0, 0), speed=0.5,
                                   crush=0.46, region=lambda p: abs(p[1] - 0.935) < 0.1525 and 0.457 < p[2] < 1.0),
        "techo (FMVSS 216)": dict(fixed=[n for n in nodes if pos(n)[2] < 0.45],
                                  direction=(-math.sin(math.radians(25)), 0.0, -math.cos(math.radians(25))),
                                  speed=0.5, crush=0.20, region=lambda p: p[0] > 0.0 and p[2] > 1.2 and p[1] < 1.6,
                                  report_every=0.01),
    }
    W = CURB_WEIGHT_N
    for name, kw in tests.items():
        res = run(S, nodes, **kw)
        c = res["curve"]
        if name in ("frontal", "trasero", "descentrado 50 %"):
            mean = _avg(c, 0.15, 0.60) / 1000
            peak = _peak(c, 0.6) / 1000
            lines.append("Choque %s contra muro: fuerza media %.0f kN (15-60 cm), pico %.0f kN" % (name, mean, peak))
            lo, hi = (90, 260) if name.startswith("desc") else (150, 320)
            if not lo <= mean <= hi or peak > 500:
                warns.append("choque %s: fuerza media %.0f kN, pico %.0f kN (coche real: %d-%d kN, pico < 500)" % (
                    name, mean, peak, lo, hi))
        elif name.startswith("puerta"):
            a6, a12, pk = _avg(c, 0, 0.1525) / 1000, _avg(c, 0, 0.305) / 1000, _peak(c, 0.46) / 1000
            lines.append("Aplastamiento de puerta: %.0f kN (15 cm), %.0f kN (30 cm), pico %.0f kN (minimos 10/15,6/31)" % (
                a6, a12, pk))
            if a6 < 10 or a12 < 15.6 or pk < 31:
                warns.append("puerta por debajo de FMVSS 214: %.0f/%.0f/%.0f kN" % (a6, a12, pk))
        else:
            pk = _peak(c, 0.127) / 1000
            lines.append("Aplastamiento de techo: %.0f kN en 127 mm = %.1f veces el peso (2006: 1,5 minimo; ~2,5-4 tipico)" % (
                pk, pk * 1000 / W))
            if not 1.5 <= pk * 1000 / W <= 6.0:
                warns.append("techo: %.1f veces el peso del coche" % (pk * 1000 / W))
    return lines, warns
