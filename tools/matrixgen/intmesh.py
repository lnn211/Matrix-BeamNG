"""
Mallas del interior (proxy).

Convenciones:
  * Las piezas fijas (salpicadero, consola, asientos, guarnecidos) estan en coordenadas
    del vehiculo y se deforman con los nodos de su grupo (flexbodies).
  * Las piezas animadas (`props`: volante, agujas, pedales, palancas, freno de mano) se
    modelan con el pivote en el origen; el JBeam las coloca con baseTranslationGlobal y
    baseRotationGlobal. Volante y agujas giran alrededor de su eje Y local (cara hacia +Y);
    pedales y freno de mano alrededor de su eje X local.
"""
import math
import numpy as np
from . import geometry as G
from .meshlib import Mesh, box, oriented_box, cylinder, tube, revolve, torus, disc, normalize
from .interior import (SPEEDO_C, TACHO_C, FUELTEMP_C, GAUGE_POD, GAUGE_NORMAL, DRIVER_X, WHEEL_CENTER,
                       COLUMN_DIR)

DARK = "matrix_interior_dark"
GREY = "matrix_interior_grey"
FABRIC = "matrix_fabric"
CENTER = "matrix_trim_center"
BLACK = "matrix_trim_black"

N = normalize(np.asarray(GAUGE_NORMAL, float))          # normal de las esferas (hacia el conductor)
UP_IN = np.array([0.0, -N[2], N[1]])                     # "arriba" dentro del plano de las esferas
XA = np.array([1.0, 0.0, 0.0])
STACK_UP = normalize(np.array([0.0, -0.30, 0.954]))      # consola central: inclinada, base hacia atras
STACK_N = normalize(np.array([0.0, 0.954, 0.30]))
STACK_C = np.array([0.0, 0.815, 0.78])


def dashboard():
    m = Mesh("matrix_dashboard")

    def prof(x):
        ax = abs(x)
        k = (ax / 0.78) ** 2
        top = 1.045 - 0.05 * k
        edge_y = 0.76 + (0.03 if ax > 0.5 else 0.0)
        return [(0.24, 1.0 - 0.03 * k), (0.40, top), (0.60, top - 0.01), (edge_y, top - 0.09),
                (edge_y + 0.04, 0.84), (edge_y + 0.03, 0.66), (edge_y - 0.04, 0.50)]
    grid = [[np.array([x, y, z]) for y, z in prof(x)] for x in np.linspace(-0.79, 0.79, 27)]
    m.add_grid(DARK, grid, flip=True)
    # tapas laterales del salpicadero
    for x in (-0.79, 0.79):
        pts = [np.array([x, y, z]) for y, z in prof(x)]
        c = sum(pts) / len(pts)
        for i in range(len(pts) - 1):
            m.add_tri(DARK, c, pts[i], pts[i + 1])
    # guantera (lado del acompanante), aireadores laterales y difusor del desempanado
    box("tmp", GREY, (-0.40, 0.815, 0.72), (0.40, 0.02, 0.17), mesh=m)
    for x in (0.70, -0.70):
        box("tmp", BLACK, (x, 0.80, 0.90), (0.10, 0.02, 0.07), mesh=m)
    box("tmp", BLACK, (0.0, 0.30, 1.03), (0.9, 0.08, 0.008), mesh=m)
    return m


def gauge_pod():
    pod = Mesh("matrix_gaugepod")
    c = GAUGE_POD + np.array([0.0, -0.02, 0.0])
    prof = [(0.0, -0.17), (0.105, -0.17), (0.115, -0.16), (0.115, 0.16), (0.105, 0.17), (0.0, 0.17)]
    # visera semicilindrica (eje X): de 45 grados (labio sobre las esferas) a 180 (hacia el parabrisas)
    revolve("tmp", DARK, prof, c, (1, 0, 0), seg=14, mesh=pod, start_deg=45, sweep_deg=135)
    # fondo de las esferas (placa inclinada 20 grados) y base hasta el salpicadero
    oriented_box("tmp", BLACK, SPEEDO_C - N * 0.024, XA, UP_IN, N, (0.34, 0.20, 0.01), mesh=pod)
    box("tmp", DARK, (0.0, c[1] - 0.06, 1.07), (0.35, 0.12, 0.07), mesh=pod)

    gauges = Mesh("matrix_gauges")
    for cpos, r in ((SPEEDO_C, 0.058), (TACHO_C, 0.044), (FUELTEMP_C, 0.036)):
        disc("tmp", "matrix_gauges_face", cpos - N * 0.004, N, r, seg=32, mesh=gauges)
        torus("tmp", "matrix_chrome", cpos - N * 0.002, N, r + 0.003, 0.003, seg_u=32, seg_v=6, mesh=gauges)
        # marcas de la escala (240 grados)
        for k in range(13):
            a = math.radians(-120 + 20 * k)
            d = XA * -math.sin(a) + UP_IN * math.cos(a)
            p0 = cpos - N * 0.0035 + d * (r * 0.80)
            p1 = cpos - N * 0.0035 + d * (r * 0.95)
            t = np.cross(N, d) * 0.0012
            gauges.add_quad("matrix_gauges_marks", p0 - t, p1 - t, p1 + t, p0 + t)

    tell = Mesh("matrix_telltales")
    base = np.array([DRIVER_X, 0.712, 0.99])
    keys = ["matrix_tell_signal_L", "matrix_tell_highbeam", "matrix_tell_battery", "matrix_tell_oil",
            "matrix_tell_checkengine", "matrix_tell_glowplug", "matrix_tell_abs", "matrix_tell_parkingbrake",
            "matrix_tell_lowfuel", "matrix_tell_signal_R"]
    box("tmp", BLACK, base, (0.22, 0.012, 0.035), mesh=tell)
    y = base[1] + 0.0065
    for k, key in enumerate(keys):
        x = base[0] + 0.10 - k * 0.022
        z = base[2]
        tell.add_quad(key, np.array([x + 0.008, y, z - 0.008]), np.array([x - 0.008, y, z - 0.008]),
                      np.array([x - 0.008, y, z + 0.008]), np.array([x + 0.008, y, z + 0.008]))
    return [pod, gauges, tell]


def _stack_point(du, dv, dn=0.0):
    return STACK_C + XA * du + STACK_UP * dv + STACK_N * dn


def center_console():
    m = Mesh("matrix_centerconsole")
    oriented_box("tmp", CENTER, STACK_C, XA, STACK_UP, STACK_N, (0.30, 0.36, 0.04), mesh=m)
    # radio 2-DIN con pantalla, aireadores centrales, mandos de climatizacion y boton de emergencia
    oriented_box("tmp", BLACK, _stack_point(0, 0.085, 0.021), XA, STACK_UP, STACK_N, (0.19, 0.105, 0.006), mesh=m)
    oriented_box("tmp", "matrix_radio_lcd", _stack_point(0, 0.10, 0.025), XA, STACK_UP, STACK_N, (0.09, 0.022, 0.003), mesh=m)
    for x in (0.075, -0.075):
        oriented_box("tmp", BLACK, _stack_point(x, 0.155, 0.021), XA, STACK_UP, STACK_N, (0.12, 0.04, 0.006), mesh=m)
    for x in (0.075, 0.0, -0.075):
        p = _stack_point(x, -0.045, 0.02)
        cylinder("tmp", BLACK, p, p + STACK_N * 0.022, 0.021, seg=16, mesh=m)
    hz = _stack_point(0, 0.155, 0.025)
    oriented_box("tmp", "matrix_rubber_red", _stack_point(0, 0.155, 0.02), XA, STACK_UP, STACK_N, (0.03, 0.026, 0.012), mesh=m)
    w = XA * 0.012
    h = STACK_UP * 0.010
    m.add_quad("matrix_tell_hazard", hz - w - h, hz + w - h, hz + w + h, hz - w + h)
    # bloque inferior de la consola (palanca alta) y consola entre asientos
    box("tmp", DARK, (0.0, 0.87, 0.52), (0.24, 0.10, 0.16), mesh=m)
    box("tmp", DARK, (0.0, 1.10, 0.40), (0.20, 0.55, 0.12), mesh=m)
    box("tmp", BLACK, (0.0, 1.32, 0.462), (0.12, 0.20, 0.006), mesh=m)

    col = Mesh("matrix_steeringcolumn")
    a = WHEEL_CENTER - COLUMN_DIR * 0.06
    b = WHEEL_CENTER - COLUMN_DIR * 0.30
    cylinder("tmp", DARK, b, a, 0.058, 0.048, seg=16, mesh=col)
    for sx in (1, -1):
        tube("tmp", BLACK, [a + np.array([sx * 0.03, 0.0, 0.0]), a + np.array([sx * 0.15, 0.01, 0.015])], 0.006, seg=6, mesh=col)
    return [m, col]


def steering_wheels():
    out = []
    for name, rim_mat in (("matrix_steeringwheel", BLACK), ("matrix_steeringwheel_leather", "matrix_leather")):
        m = Mesh(name)
        # aro en el plano XZ (cara hacia +Y, el conductor), pivote en el centro; 4 radios
        torus("tmp", rim_mat, (0, 0, 0), (0, 1, 0), 0.188, 0.016, seg_u=40, seg_v=8, mesh=m)
        for ang in (-80, -28, 28, 80):
            a = math.radians(ang)
            d = np.array([math.sin(a), 0.0, -math.cos(a)])
            tube("tmp", BLACK, [d * 0.05 + np.array([0, -0.03, 0]), d * 0.18], 0.012, seg=8, mesh=m)
        oriented_box("tmp", BLACK, (0, -0.035, 0), (1, 0, 0), (0, 0, 1), (0, 1, 0), (0.14, 0.12, 0.06), mesh=m)
        disc("tmp", "matrix_chrome", (0, -0.0045, 0.01), (0, 1, 0), 0.022, seg=16, mesh=m)
        out.append(m)
    return out


def needles():
    out = []
    # (nombre, longitud con signo: + apunta a +Z, - a -Z, semiancho)
    for name, length, w in (("matrix_needle_speedo", 0.052, 0.0035), ("matrix_needle_tacho", 0.040, 0.003),
                            ("matrix_needle_fuel", 0.024, 0.0025), ("matrix_needle_temp", -0.024, 0.0025)):
        m = Mesh(name)
        tail = -0.008 if length > 0 else 0.008
        a, b, c = np.array([-w, 0.003, tail]), np.array([w, 0.003, tail]), np.array([0.0, 0.003, length])
        m.add_tri("matrix_needle", a, b, c)
        m.add_tri("matrix_needle", b, a, c)
        disc("tmp", BLACK, (0, 0.0045, 0), (0, 1, 0), 0.0065, seg=12, mesh=m)
        out.append(m)
    return out


def pedals():
    out = []
    pad_n = normalize(np.array([0.0, 0.92, 0.40]))      # cara del pedal (hacia el pie)
    pad_up = normalize(np.array([0.0, -0.40, 0.92]))
    for name, arm, w, h in (("matrix_pedal_brake", (0, 0.10, -0.23), 0.075, 0.060),
                            ("matrix_pedal_clutch", (0, 0.10, -0.23), 0.065, 0.055),
                            ("matrix_pedal_throttle", (0, 0.08, -0.21), 0.045, 0.110)):
        m = Mesh(name)
        arm = np.array(arm, float)
        tube("tmp", "matrix_metal_dark", [(0, 0, 0), arm * 0.55 + np.array([0, -0.01, 0]), arm], 0.007, seg=6, mesh=m)
        cylinder("tmp", "matrix_metal_dark", (-0.02, 0, 0), (0.02, 0, 0), 0.012, seg=10, mesh=m)
        oriented_box("tmp", "matrix_rubber", arm + pad_n * 0.008, XA, pad_up, pad_n, (w, h, 0.012), mesh=m)
        out.append(m)
    return out


def shifters():
    out = []
    L = normalize(np.array([0.0, 0.45, 0.89]))          # palanca: hacia arriba y hacia atras
    side = np.array([0.0, 0.89, -0.45])
    m = Mesh("matrix_shifter_manual")
    tube("tmp", "matrix_metal_dark", [(0, 0, 0), L * 0.13], 0.007, seg=8, mesh=m)
    revolve("tmp", BLACK, [(0.0, -0.006), (0.022, 0.0), (0.026, 0.02), (0.018, 0.04), (0.0, 0.043)], L * 0.125, L, seg=16, mesh=m)
    revolve("tmp", "matrix_gaiter", [(0.065, -0.01), (0.045, 0.03), (0.025, 0.065), (0.012, 0.095)], (0, 0, 0), L, seg=16, mesh=m)
    out.append(m)
    a = Mesh("matrix_shifter_auto")
    tube("tmp", "matrix_metal_dark", [(0, 0, 0), L * 0.12], 0.008, seg=8, mesh=a)
    oriented_box("tmp", BLACK, L * 0.14, XA, L, side, (0.035, 0.07, 0.045), mesh=a)
    oriented_box("tmp", CENTER, -L * 0.004, XA, side, L, (0.10, 0.22, 0.008), mesh=a)
    oriented_box("tmp", BLACK, L * 0.001 + side * 0.02, XA, side, L, (0.012, 0.15, 0.004), mesh=a)
    out.append(a)
    hb = Mesh("matrix_handbrake")
    tube("tmp", BLACK, [(0, -0.02, 0.0), (0, 0.12, 0.03), (0, 0.25, 0.055)], 0.016, seg=10, mesh=hb)
    cylinder("tmp", "matrix_chrome", (0, 0.25, 0.055), (0, 0.265, 0.058), 0.009, seg=10, mesh=hb)
    revolve("tmp", "matrix_gaiter", [(0.05, -0.012), (0.03, 0.02), (0.018, 0.04)], (0, 0.02, -0.01), (0, 0.3, 1), seg=12, mesh=hb)
    out.append(hb)
    return out


def seat_mesh(name, x0, front=True):
    m = Mesh(name)
    if front:
        y0, y1 = 1.18, 1.62
        cz = 0.42
        box("tmp", FABRIC, (x0, (y0 + y1) / 2, cz + 0.07), (0.48, y1 - y0, 0.13), mesh=m)
        # cojin con bordes laterales (sujecion)
        for sx in (-1, 1):
            box("tmp", FABRIC, (x0 + sx * 0.215, (y0 + y1) / 2, cz + 0.10), (0.05, y1 - y0 - 0.04, 0.09), mesh=m)
        up = normalize(np.array([0.0, 0.34, 0.94]))
        nn = normalize(np.array([0.0, 0.94, -0.34]))
        c = np.array([x0, y1 + 0.07, cz + 0.42])
        oriented_box("tmp", FABRIC, c, XA, up, nn, (0.48, 0.62, 0.11), mesh=m)
        oriented_box("tmp", FABRIC, c + up * 0.42 + nn * 0.01, XA, up, nn, (0.24, 0.18, 0.09), mesh=m)
        for sx in (-0.06, 0.06):
            tube("tmp", "matrix_chrome", [c + up * 0.30 + XA * sx, c + up * 0.34 + XA * sx], 0.005, seg=6, mesh=m)
        box("tmp", "matrix_metal_dark", (x0, (y0 + y1) / 2, cz - 0.06), (0.40, 0.40, 0.10), mesh=m)
        for sx in (-0.17, 0.17):
            box("tmp", "matrix_metal_dark", (x0 + sx, (y0 + y1) / 2, cz - 0.10), (0.03, 0.55, 0.02), mesh=m)
    else:
        y0, y1 = 2.00, 2.44
        cz = 0.47
        up = normalize(np.array([0.0, 0.26, 0.97]))
        nn = normalize(np.array([0.0, 0.97, -0.26]))
        # banqueta corredera 60/40 (60 % tras el conductor)
        for xs, wd in ((0.24, 0.68), (-0.35, 0.46)):
            box("tmp", FABRIC, (xs, (y0 + y1) / 2, cz + 0.06), (wd, y1 - y0, 0.13), mesh=m)
            c = np.array([xs, y1 + 0.06, cz + 0.42])
            oriented_box("tmp", FABRIC, c, XA, up, nn, (wd, 0.64, 0.10), mesh=m)
        for xh in (0.42, 0.0, -0.40):
            oriented_box("tmp", FABRIC, np.array([xh, 2.60, 1.25]), XA, up, nn, (0.22, 0.15, 0.08), mesh=m)
        box("tmp", "matrix_metal_dark", (0.0, (y0 + y1) / 2, cz - 0.03), (1.10, 0.40, 0.06), mesh=m)
    return m


def trim_meshes():
    out = []
    carpet = Mesh("matrix_carpet")
    grid = []
    for y in np.linspace(0.36, 3.05, 22):
        if y < 0.6:
            zf = 0.30 + (0.6 - y) * 0.35       # pie inclinado hacia el salpicadero
        elif y < 2.50:
            zf = 0.29
        else:
            zf = 0.47
        row = []
        for x in np.linspace(-0.76, 0.76, 11):
            tunnel = 0.07 if (abs(x) < 0.12 and y < 1.45) else 0.0
            row.append(np.array([x, y, zf + tunnel]))
        grid.append(row)
    carpet.add_grid("matrix_carpet", grid, flip=True)
    out.append(carpet)

    head = Mesh("matrix_headliner")
    grid = []
    for y in np.linspace(0.99, 2.83, 14):
        cp = G.control_points(y)
        x6, z6 = cp[6]
        row = []
        for t in np.linspace(-1, 1, 11):
            x = t * (x6 - 0.03)
            z = cp[8][1] - 0.035 - (cp[8][1] - z6) * t * t
            row.append(np.array([x, y, z]))
        grid.append(row)
    head.add_grid("matrix_headliner", grid)
    out.append(head)

    pil = Mesh("matrix_pillartrim")
    # guarnecidos de pilares B, C y D: siguen la cara interior del costado hasta el techo
    for side in (1, -1):
        for y0, y1, z0 in ((1.455, 1.525, 1.00), (2.395, 2.48, 1.02), (2.84, 2.96, 1.05)):
            grid = []
            for y in np.linspace(y0, y1, 3):
                ztop = G.control_points(y)[6][1] - 0.045
                row = []
                for z in np.linspace(z0, ztop, 6):
                    q = G.side_point_z(y, z, side)
                    q[0] -= side * 0.035
                    row.append(q)
                grid.append(row)
            pil.add_grid(GREY, grid, flip=(side == 1))
    out.append(pil)

    rvm = Mesh("matrix_rearviewmirror")
    box("tmp", BLACK, (0, 1.00, 1.42), (0.24, 0.03, 0.065), mesh=rvm)
    box("tmp", "matrix_mirrorglass", (0, 1.0165, 1.42), (0.22, 0.004, 0.055), mesh=rvm)
    tube("tmp", BLACK, [(0, 0.995, 1.45), (0, 0.975, 1.52)], 0.008, seg=6, mesh=rvm)
    out.append(rvm)

    sv = Mesh("matrix_sunvisors")
    for x in (0.36, -0.36):
        oriented_box("tmp", GREY, (x, 1.04, 1.475), (1, 0, 0), (0, 1, 0.2), (0, -0.2, 1), (0.36, 0.16, 0.02), mesh=sv)
    out.append(sv)

    tt = Mesh("matrix_trunktrim")
    for side in (1, -1):
        grid = [[G.side_point_z(y, z, side) - np.array([side * 0.10, 0, 0]) for z in np.linspace(0.50, 1.00, 4)]
                for y in np.linspace(2.55, 3.05, 5)]
        tt.add_grid(GREY, grid, flip=(side == 1))
    tt.add_quad("matrix_carpet", np.array([0.62, 2.55, 0.475]), np.array([-0.62, 2.55, 0.475]),
                np.array([-0.62, 3.05, 0.475]), np.array([0.62, 3.05, 0.475]))
    out.append(tt)

    cc = Mesh("matrix_cargocover")
    cc.add_quad(BLACK, np.array([0.62, 2.62, 0.98]), np.array([-0.62, 2.62, 0.98]),
                np.array([-0.60, 3.02, 0.98]), np.array([0.60, 3.02, 0.98]))
    cylinder("tmp", GREY, (-0.63, 2.62, 0.98), (0.63, 2.62, 0.98), 0.025, seg=10, mesh=cc)
    out.append(cc)
    return out


def all_meshes():
    ms = [dashboard()] + gauge_pod() + center_console() + steering_wheels() + needles() + pedals() + shifters()
    ms += [seat_mesh("matrix_seat_FL", DRIVER_X), seat_mesh("matrix_seat_FR", -DRIVER_X), seat_mesh("matrix_seat_R", 0, front=False)]
    ms += trim_meshes()
    return {m.name: m for m in ms}
