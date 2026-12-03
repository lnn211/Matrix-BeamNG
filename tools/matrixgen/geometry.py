"""
Superficie exterior parametrica del Hyundai Matrix (FC, 2005-2008).

La carroceria se describe con secciones transversales ("plano de formas") en
estaciones longitudinales. Cada seccion tiene 9 puntos de control (lado izquierdo,
X>=0) desde el centro inferior hasta el centro del techo:

    v=0  P0 centro de los bajos            v=5  P5 linea de cintura / arista del capo
    v=1  P1 borde de los bajos             v=6  P6 borde superior de la luna lateral (pilares)
    v=2  P2 base del estribo               v=7  P7 hombro del techo / capo
    v=3  P3 costado bajo (z~0.45)          v=8  P8 centro del techo / capo / portón
    v=4  P4 maxima anchura (z~0.70)

Las cotas salen de la foto lateral ortografica corregida (ver spec.py, fuente [PH])
y de las dimensiones oficiales. La misma superficie se usa para colocar los nodos
JBeam y para generar las mallas, de forma que ambos coinciden.
"""
import math
import numpy as np
from . import spec

# (y, [(x,z) P0..P8])
KEY_SECTIONS = [
    (-0.778, [(0, 0.45), (0.10, 0.45), (0.16, 0.46), (0.20, 0.49), (0.21, 0.53), (0.20, 0.57), (0.16, 0.60), (0.09, 0.615), (0, 0.62)]),
    (-0.750, [(0, 0.30), (0.30, 0.30), (0.42, 0.33), (0.48, 0.42), (0.50, 0.55), (0.48, 0.64), (0.40, 0.68), (0.22, 0.70), (0, 0.705)]),
    (-0.700, [(0, 0.23), (0.45, 0.235), (0.60, 0.27), (0.66, 0.40), (0.68, 0.56), (0.66, 0.69), (0.56, 0.735), (0.30, 0.75), (0, 0.755)]),
    (-0.620, [(0, 0.22), (0.55, 0.225), (0.70, 0.27), (0.76, 0.40), (0.78, 0.58), (0.765, 0.74), (0.68, 0.79), (0.38, 0.805), (0, 0.81)]),
    (-0.500, [(0, 0.22), (0.60, 0.225), (0.76, 0.28), (0.815, 0.42), (0.83, 0.62), (0.815, 0.80), (0.73, 0.845), (0.40, 0.865), (0, 0.87)]),
    (-0.330, [(0, 0.24), (0.62, 0.245), (0.79, 0.30), (0.845, 0.45), (0.86, 0.66), (0.845, 0.865), (0.75, 0.905), (0.42, 0.925), (0, 0.93)]),
    (0.000, [(0, 0.24), (0.64, 0.245), (0.80, 0.30), (0.86, 0.45), (0.868, 0.68), (0.85, 0.95), (0.77, 0.99), (0.43, 1.01), (0, 1.015)]),
    (0.150, [(0, 0.24), (0.66, 0.24), (0.80, 0.29), (0.862, 0.45), (0.869, 0.70), (0.85, 0.985), (0.775, 1.035), (0.43, 1.068), (0, 1.075)]),
    (0.400, [(0, 0.21), (0.68, 0.215), (0.80, 0.26), (0.862, 0.42), (0.870, 0.70), (0.848, 1.00), (0.77, 1.12), (0.43, 1.19), (0, 1.21)]),
    (0.700, [(0, 0.20), (0.70, 0.205), (0.80, 0.25), (0.865, 0.40), (0.870, 0.70), (0.848, 1.005), (0.735, 1.29), (0.40, 1.36), (0, 1.375)]),
    (1.000, [(0, 0.20), (0.71, 0.205), (0.80, 0.25), (0.865, 0.40), (0.870, 0.70), (0.848, 1.01), (0.695, 1.505), (0.40, 1.535), (0, 1.545)]),
    (1.500, [(0, 0.20), (0.71, 0.205), (0.80, 0.25), (0.865, 0.40), (0.870, 0.70), (0.848, 1.015), (0.685, 1.56), (0.40, 1.605), (0, 1.615)]),
    (2.000, [(0, 0.20), (0.71, 0.205), (0.80, 0.25), (0.865, 0.40), (0.870, 0.70), (0.848, 1.03), (0.685, 1.575), (0.40, 1.623), (0, 1.633)]),
    (2.400, [(0, 0.20), (0.71, 0.205), (0.80, 0.25), (0.865, 0.40), (0.870, 0.70), (0.850, 1.05), (0.685, 1.57), (0.40, 1.618), (0, 1.628)]),
    (2.600, [(0, 0.22), (0.71, 0.225), (0.80, 0.26), (0.865, 0.41), (0.870, 0.70), (0.850, 1.08), (0.680, 1.555), (0.40, 1.60), (0, 1.612)]),
    (2.830, [(0, 0.25), (0.71, 0.255), (0.80, 0.29), (0.862, 0.43), (0.868, 0.70), (0.850, 1.11), (0.660, 1.52), (0.38, 1.552), (0, 1.56)]),
    (2.950, [(0, 0.27), (0.70, 0.275), (0.79, 0.31), (0.855, 0.45), (0.862, 0.70), (0.840, 1.10), (0.660, 1.41), (0.38, 1.435), (0, 1.44)]),
    (3.050, [(0, 0.28), (0.68, 0.285), (0.78, 0.32), (0.845, 0.46), (0.850, 0.70), (0.825, 1.02), (0.660, 1.22), (0.38, 1.245), (0, 1.25)]),
    (3.140, [(0, 0.30), (0.64, 0.305), (0.76, 0.34), (0.820, 0.46), (0.825, 0.66), (0.790, 0.86), (0.620, 0.95), (0.36, 0.965), (0, 0.97)]),
    (3.210, [(0, 0.33), (0.52, 0.335), (0.66, 0.36), (0.750, 0.44), (0.770, 0.58), (0.720, 0.68), (0.550, 0.72), (0.30, 0.73), (0, 0.735)]),
    (3.247, [(0, 0.42), (0.20, 0.42), (0.32, 0.43), (0.400, 0.47), (0.420, 0.52), (0.400, 0.56), (0.300, 0.585), (0.16, 0.595), (0, 0.60)]),
]

KEY_Y = np.array([k[0] for k in KEY_SECTIONS])
KEY_PTS = np.array([k[1] for k in KEY_SECTIONS], dtype=float)  # (S, 9, 2)
NV = 9

# Hitos laterales (plano del costado), ver [PH]
WHEEL_Z = 0.285                 # centro de rueda a altura estatica
ARCH_F = (0.0, WHEEL_Z, 0.360)  # (y, z, radio) hueco paso de rueda delantero
ARCH_R = (spec.WHEELBASE, WHEEL_Z, 0.340)
Y_DOOR_F_FRONT = 0.42           # borde delantero puerta delantera
Y_DOOR_F_REAR = 1.465           # borde trasero puerta delantera
Y_DOOR_R_FRONT = 1.515          # borde delantero puerta trasera
Y_DOOR_R_REAR = 2.405           # borde trasero puerta trasera (zona superior)
Y_HOOD_REAR = 0.12              # borde trasero del capo (antes del parabrisas)
Y_HOOD_FRONT = -0.70
Y_WINDSHIELD_BASE = 0.16
Y_ROOF_FRONT = 0.99
Y_ROOF_REAR = 2.835
Y_QUARTERGLASS = (2.47, 2.86)


def _pchip_slopes(x, y):
    h = np.diff(x)
    d = np.diff(y) / h
    n = len(x)
    m = np.zeros(n)
    for i in range(1, n - 1):
        if d[i - 1] * d[i] <= 0:
            m[i] = 0.0
        else:
            w1 = 2 * h[i] + h[i - 1]
            w2 = h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    m[0] = d[0]
    m[-1] = d[-1]
    return m


def _pchip_eval(x, y, m, t):
    i = int(np.clip(np.searchsorted(x, t) - 1, 0, len(x) - 2))
    h = x[i + 1] - x[i]
    s = (t - x[i]) / h
    h00 = 2 * s ** 3 - 3 * s ** 2 + 1
    h10 = s ** 3 - 2 * s ** 2 + s
    h01 = -2 * s ** 3 + 3 * s ** 2
    h11 = s ** 3 - s ** 2
    return h00 * y[i] + h10 * h * m[i] + h01 * y[i + 1] + h11 * h * m[i + 1]


_SLOPES = None


def _slopes():
    global _SLOPES
    if _SLOPES is None:
        _SLOPES = np.zeros(KEY_PTS.shape)
        for j in range(NV):
            for c in range(2):
                _SLOPES[:, j, c] = _pchip_slopes(KEY_Y, KEY_PTS[:, j, c])
    return _SLOPES


def control_points(y):
    """Los 9 puntos de control (x,z) de la seccion en la estacion y."""
    y = float(np.clip(y, KEY_Y[0], KEY_Y[-1]))
    sl = _slopes()
    pts = np.zeros((NV, 2))
    for j in range(NV):
        for c in range(2):
            pts[j, c] = _pchip_eval(KEY_Y, KEY_PTS[:, j, c], sl[:, j, c], y)
    return pts


def section(y, sub=4):
    """Seccion densificada: devuelve (pts[(x,z)], v[]) con v en [0, 8]."""
    cp = control_points(y)
    out = []
    vs = []
    for j in range(NV - 1):
        p0 = cp[j - 1] if j > 0 else cp[0] * 2 - cp[1]
        p1, p2 = cp[j], cp[j + 1]
        p3 = cp[j + 2] if j + 2 < NV else cp[-1] * 2 - cp[-2]
        # en los extremos del contorno (centro) forzamos tangente horizontal
        if j == 0:
            p0 = np.array([-p2[0], p2[1]])
        if j == NV - 2:
            p3 = np.array([-p1[0], p1[1]])
        for k in range(sub):
            t = k / sub
            t2, t3 = t * t, t * t * t
            q = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)
            out.append(q)
            vs.append(j + t)
    out.append(cp[-1])
    vs.append(float(NV - 1))
    pts = np.array(out)
    pts[:, 0] = np.maximum(pts[:, 0], 0.0)
    return pts, np.array(vs)


def point(y, v, side=1):
    """Punto 3D de la superficie en (y, v). side=+1 izquierda, -1 derecha."""
    pts, vs = section(y, sub=8)
    x = np.interp(v, vs, pts[:, 0])
    z = np.interp(v, vs, pts[:, 1])
    return np.array([side * x, y, z])


def v_at_z(y, z, vmin=1.0, vmax=6.0):
    """Parametro v del costado (entre vmin y vmax) a una altura z dada."""
    pts, vs = section(y, sub=8)
    sel = (vs >= vmin) & (vs <= vmax)
    zz = pts[sel, 1]
    vv = vs[sel]
    order = np.argsort(zz)
    return float(np.interp(z, zz[order], vv[order]))


def side_point_z(y, z, side=1):
    """Punto del costado a la altura z (para nodos de pilares, puertas...)."""
    return point(y, v_at_z(y, z), side)


def top_z(y):
    return float(control_points(y)[-1][1])


def belt_z(y):
    return float(control_points(y)[5][1])


def in_arch(y, z, margin=0.0):
    for (ay, az, r) in (ARCH_F, ARCH_R):
        if (y - ay) ** 2 + (z - az) ** 2 < (r + margin) ** 2:
            return True
    return False


def arch_for(y):
    return ARCH_F if y < 1.3 else ARCH_R
