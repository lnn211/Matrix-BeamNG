"""
Mallas mecanicas y de ruedas (proxy): motor, caja, turbo, radiador, escape, deposito,
suspension, direccion, frenos, llantas y neumaticos.
"""
import math
import numpy as np
from . import spec
from .meshlib import Mesh, box, oriented_box, cylinder, tube, revolve, torus, disc, helix
from .suspension import FRONT, REAR, HALF_TRACK, WZ, YR
from .powertrain import ENGINE_BOX

MET = "matrix_metal"
DARK = "matrix_metal_dark"
ALU = "matrix_alu"
BLACK = "matrix_trim_black"
RUBBER = "matrix_rubber"


def mirror_mesh(m, name):
    c = m.copy(name)
    c.mirror_x()
    return c


# --------------------------------------------------------------------------- motor
def engine_meshes():
    out = []
    for fam, b in ENGINE_BOX.items():
        m = Mesh("matrix_engine_%s" % fam)
        xr, xl, yf, yb, zl, zu = b["xr"], b["xl"], b["yf"], b["yb"], b["zl"], b["zu"]
        cx, cy = (xr + xl) / 2, (yf + yb) / 2
        # bloque y carter
        box("tmp", DARK, (cx, cy, zl + 0.20), (xl - xr, yb - yf, 0.30), mesh=m)
        box("tmp", DARK, (cx, cy + 0.01, zl + 0.03), (xl - xr - 0.04, yb - yf - 0.04, 0.08), mesh=m)
        # culata y tapa de balancines
        box("tmp", ALU, (cx, cy - 0.01, zl + 0.40), (xl - xr - 0.02, yb - yf - 0.02, 0.12), mesh=m)
        box("tmp", BLACK if fam.startswith("d") else "matrix_engine_cover", (cx, cy, zu - 0.04), (xl - xr - 0.06, yb - yf - 0.08, 0.07), mesh=m)
        # colector de escape delante / admision detras
        box("tmp", "matrix_exhaust", (cx, yf - 0.04, zl + 0.30), (xl - xr - 0.08, 0.06, 0.08), mesh=m)
        box("tmp", BLACK if fam.startswith("d") else ALU, (cx, yb + 0.05, zl + 0.36), (xl - xr - 0.06, 0.08, 0.10), mesh=m)
        # distribucion (lado derecho) y alternador
        box("tmp", BLACK, (xr - 0.03, cy, zl + 0.25), (0.05, yb - yf - 0.02, 0.38), mesh=m)
        cylinder("tmp", MET, (xr - 0.06, yf + 0.05, zl + 0.17), (xr - 0.02, yf + 0.05, zl + 0.17), 0.065, seg=16, mesh=m)
        cylinder("tmp", ALU, (xr + 0.05, yf - 0.05, zl + 0.40), (xr + 0.17, yf - 0.05, zl + 0.40), 0.06, seg=14, mesh=m)
        if fam.startswith("d"):
            # bomba de alta presion y rail comun
            cylinder("tmp", MET, (xl - 0.08, yb + 0.06, zl + 0.20), (xl - 0.08, yb + 0.16, zl + 0.20), 0.045, seg=12, mesh=m)
            tube("tmp", MET, [(xr + 0.06, yb - 0.02, zu - 0.10), (xl - 0.06, yb - 0.02, zu - 0.10)], 0.012, seg=8, mesh=m)
        out.append(m)
    cover = Mesh("matrix_enginebaycover")
    box("tmp", BLACK, (-0.12, -0.30, 0.83), (0.40, 0.22, 0.03), mesh=cover)
    out.append(cover)
    mounts = Mesh("matrix_enginemounts")
    for p in ((-0.47, -0.27, 0.66), (0.46, -0.20, 0.62)):
        cylinder("tmp", RUBBER, (p[0], p[1], p[2] - 0.03), (p[0], p[1], p[2] + 0.03), 0.04, seg=12, mesh=mounts)
        box("tmp", DARK, (p[0] * 0.92, p[1], p[2]), (0.12, 0.07, 0.025), mesh=mounts)
    out.append(mounts)
    pulley = Mesh("matrix_beltpulley")
    cylinder("tmp", MET, (0, 0, 0), (0.02, 0, 0), 0.07, seg=18, mesh=pulley)
    out.append(pulley)
    turbo = Mesh("matrix_turbo")
    c = np.array([0.05, -0.50, 0.55])
    torus("tmp", "matrix_exhaust", c, (1, 0, 0), 0.055, 0.035, seg_u=14, seg_v=8, mesh=turbo)
    torus("tmp", ALU, c + np.array([0.09, 0, 0]), (1, 0, 0), 0.05, 0.03, seg_u=14, seg_v=8, mesh=turbo)
    tube("tmp", "matrix_exhaust", [c + np.array([-0.02, 0, -0.06]), (0.02, -0.48, 0.30), (-0.02, -0.14, 0.20)], 0.03, seg=10, mesh=turbo)
    out.append(turbo)
    ic = Mesh("matrix_intercooler")
    box("tmp", ALU, (0.0, -0.66, 0.34), (0.55, 0.05, 0.12), mesh=ic)
    out.append(ic)
    for name, mat in (("matrix_airbox", BLACK), ("matrix_airbox_sport", "matrix_rubber_red")):
        a = Mesh(name)
        if name == "matrix_airbox":
            box("tmp", mat, (0.30, -0.40, 0.80), (0.24, 0.30, 0.14), mesh=a)
        else:
            cylinder("tmp", mat, (0.24, -0.45, 0.78), (0.36, -0.45, 0.78), 0.07, seg=16, mesh=a)
        tube("tmp", BLACK, [(0.20, -0.30, 0.80), (0.05, -0.20, 0.78), (-0.05, -0.20, 0.74)], 0.035, seg=10, mesh=a)
        out.append(a)
    return out


def cooling_meshes():
    r = Mesh("matrix_radiator")
    box("tmp", ALU, (0, -0.57, 0.55), (0.62, 0.035, 0.38), mesh=r)
    box("tmp", BLACK, (0.33, -0.57, 0.55), (0.04, 0.05, 0.40), mesh=r)
    box("tmp", BLACK, (-0.33, -0.57, 0.55), (0.04, 0.05, 0.40), mesh=r)
    f = Mesh("matrix_radfan")
    cylinder("tmp", BLACK, (0.12, -0.54, 0.55), (0.12, -0.50, 0.55), 0.16, seg=20, mesh=f)
    bat = Mesh("matrix_battery")
    box("tmp", "matrix_battery_case", (0.47, -0.46, 0.66), (0.17, 0.24, 0.19), mesh=bat)
    return [r, f, bat]


def gearbox_meshes():
    out = []
    for name, ln in (("matrix_gearbox_manual", 0.30), ("matrix_gearbox_auto", 0.36)):
        g = Mesh(name)
        cylinder("tmp", ALU, (0.10, -0.22, 0.45), (0.10 + ln, -0.22, 0.45), 0.17, 0.12, seg=16, mesh=g)
        box("tmp", ALU, (0.25, -0.07, 0.30), (0.20, 0.14, 0.14), mesh=g)
        out.append(g)
    for side, code in ((1, "FL"), (-1, "FR")):
        h = Mesh("matrix_halfshaft_%s" % code)
        a = np.array([0.30 if side == 1 else -0.22, -0.04, 0.29])
        b = np.array([side * (HALF_TRACK - 0.08), 0.0, WZ])
        tube("tmp", MET, [a, b], 0.015, seg=8, mesh=h)
        cylinder("tmp", RUBBER, a + (b - a) * 0.05, a + (b - a) * 0.15, 0.04, 0.025, seg=10, mesh=h)
        cylinder("tmp", RUBBER, a + (b - a) * 0.85, a + (b - a) * 0.97, 0.025, 0.045, seg=10, mesh=h)
        out.append(h)
    return out


def exhaust_tank_meshes():
    ex = Mesh("matrix_exhaust")
    path = [(-0.02, -0.12, 0.20), (0.05, 0.45, 0.185), (0.07, 1.25, 0.18), (0.09, 1.95, 0.19), (0.17, 2.52, 0.27),
            (0.30, 2.86, 0.25), (0.38, 3.04, 0.25), (0.42, 3.17, 0.235)]
    tube("tmp", "matrix_exhaust", path, 0.024, seg=10, mesh=ex)
    cylinder("tmp", "matrix_exhaust", (0.02, 0.0, 0.19), (0.04, 0.35, 0.19), 0.06, seg=14, mesh=ex)      # catalizador
    cylinder("tmp", "matrix_exhaust", (0.08, 1.75, 0.19), (0.09, 2.10, 0.19), 0.06, seg=14, mesh=ex)     # silencioso central
    box("tmp", "matrix_exhaust", (0.30, 2.95, 0.25), (0.34, 0.24, 0.13), mesh=ex)                       # silencioso trasero
    ft = Mesh("matrix_fueltank")
    box("tmp", BLACK, (0, 2.19, 0.33), (0.86, 0.44, 0.15), mesh=ft)
    return [ex, ft]


# --------------------------------------------------------------------------- suspension
def suspension_meshes():
    out = []
    F, R = FRONT, REAR
    sub = Mesh("matrix_subframe_F")
    tube("tmp", DARK, [F["fa1l"], (0, -0.20, 0.205), (-F["fa1l"][0], F["fa1l"][1], F["fa1l"][2])], 0.03, seg=8, mesh=sub)
    tube("tmp", DARK, [F["fa2l"], (0, 0.235, 0.215), (-F["fa2l"][0], F["fa2l"][1], F["fa2l"][2])], 0.03, seg=8, mesh=sub)
    for s in (1, -1):
        tube("tmp", DARK, [(s * F["fa1l"][0], F["fa1l"][1], F["fa1l"][2]), (s * F["fa2l"][0], F["fa2l"][1], F["fa2l"][2])], 0.025, seg=8, mesh=sub)
    out.append(sub)
    rack = Mesh("matrix_steeringrack")
    cylinder("tmp", ALU, (F["fx1l"][0], F["fx1l"][1], F["fx1l"][2]), (-F["fx1l"][0], F["fx1l"][1], F["fx1l"][2]), 0.028, seg=10, mesh=rack)
    out.append(rack)
    for side, code in ((1, "L"), (-1, "R")):
        sx = lambda p: np.array([side * p[0], p[1], p[2]])
        arm = Mesh("matrix_arm_F%s" % code)
        tube("tmp", DARK, [sx(F["fa1l"]), sx(F["fh1l"]), sx(F["fa2l"])], 0.02, seg=8, mesh=arm)
        out.append(arm)
        kn = Mesh("matrix_knuckle_F%s" % code)
        tube("tmp", DARK, [sx(F["fh1l"]), sx(F["fw1l"]), sx(F["fh2l"])], 0.035, seg=8, mesh=kn)
        tube("tmp", DARK, [sx(F["fw1l"]), sx(F["fh3l"])], 0.018, seg=6, mesh=kn)
        out.append(kn)
        sb = Mesh("matrix_strutbody_F%s" % code)
        top = sx(F["fh2l"]) + (sx(F["fs1l"]) - sx(F["fh2l"])) * 0.45
        cylinder("tmp", BLACK, sx(F["fh2l"]), top, 0.026, seg=12, mesh=sb)
        out.append(sb)
        rod = Mesh("matrix_strutrod_F%s" % code)
        cylinder("tmp", MET, sx(F["fs1l"]) - (sx(F["fs1l"]) - sx(F["fh2l"])) * 0.6, sx(F["fs1l"]), 0.011, seg=8, mesh=rod)
        out.append(rod)
        spr = Mesh("matrix_spring_F%s" % code)
        a = sx(F["fh2l"]) + (sx(F["fs1l"]) - sx(F["fh2l"])) * 0.12
        b = sx(F["fs1l"]) - (sx(F["fs1l"]) - sx(F["fh2l"])) * 0.06
        helix("tmp", "matrix_spring", a, b, 0.065, 0.0065, 6.0, mesh=spr)
        out.append(spr)
        tr = Mesh("matrix_tierod_F%s" % code)
        tube("tmp", MET, [sx(F["fx1l"]), sx(F["fh3l"])], 0.010, seg=6, mesh=tr)
        out.append(tr)
        # trasera
        lk = Mesh("matrix_links_R%s" % code)
        tube("tmp", DARK, [sx(R["rx1l"]), sx(R["rh6l"])], 0.016, seg=8, mesh=lk)
        tube("tmp", DARK, [sx(R["rx2l"]), sx(R["rh5l"])], 0.016, seg=8, mesh=lk)
        tube("tmp", DARK, [sx(R["rt1l"]), sx(R["rh3l"])], 0.022, seg=8, mesh=lk)
        out.append(lk)
        knr = Mesh("matrix_knuckle_R%s" % code)
        tube("tmp", DARK, [sx(R["rh1l"]), sx(R["rw1l"]), sx(R["rh2l"])], 0.03, seg=8, mesh=knr)
        out.append(knr)
        sbr = Mesh("matrix_strutbody_R%s" % code)
        cylinder("tmp", BLACK, sx(R["rh2l"]), sx(R["rh2l"]) + (sx(R["rq1l"]) - sx(R["rh2l"])) * 0.45, 0.024, seg=12, mesh=sbr)
        out.append(sbr)
        rr = Mesh("matrix_strutrod_R%s" % code)
        cylinder("tmp", MET, sx(R["rq1l"]) - (sx(R["rq1l"]) - sx(R["rh2l"])) * 0.6, sx(R["rq1l"]), 0.010, seg=8, mesh=rr)
        out.append(rr)
        sr = Mesh("matrix_spring_R%s" % code)
        a = sx(R["rh2l"]) + (sx(R["rq1l"]) - sx(R["rh2l"])) * 0.12
        b = sx(R["rq1l"]) - (sx(R["rq1l"]) - sx(R["rh2l"])) * 0.06
        helix("tmp", "matrix_spring", a, b, 0.06, 0.006, 6.5, mesh=sr)
        out.append(sr)
    rsub = Mesh("matrix_subframe_R")
    tube("tmp", DARK, [R["rx1l"], (0, YR - 0.12, 0.215), (-R["rx1l"][0], R["rx1l"][1], R["rx1l"][2])], 0.03, seg=8, mesh=rsub)
    tube("tmp", DARK, [R["rx2l"], (0, YR + 0.12, 0.225), (-R["rx2l"][0], R["rx2l"][1], R["rx2l"][2])], 0.03, seg=8, mesh=rsub)
    out.append(rsub)
    for axle, nodes in (("F", (F["fb1l"], F["fh1l"])), ("R", (R["rb1l"], R["rh5l"]))):
        sw = Mesh("matrix_swaybar_%s" % axle)
        a, b = nodes
        path = [(-b[0], b[1], b[2] + 0.02), (-a[0], a[1], a[2]), (a[0], a[1], a[2]), (b[0], b[1], b[2] + 0.02)]
        tube("tmp", BLACK, path, 0.011 if axle == "F" else 0.008, seg=8, mesh=sw)
        out.append(sw)
    return out


def brake_meshes():
    out = []
    bf = spec.BRAKES
    for axle, y in (("F", 0.0), ("R", YR)):
        for side, code in ((1, "L"), (-1, "R")):
            x = side * (HALF_TRACK - 0.045)
            c = np.array([x, y, WZ])
            if axle == "F":
                r = bf["front"]["diameter"] / 2
                d = Mesh("matrix_brakedisc_%s%s" % (axle, code))
                prof = [(0.06, -0.012), (r, -0.012), (r, 0.012), (0.06, 0.012), (0.06, -0.012)]
                revolve("tmp", "matrix_brakedisc", prof, c, (1, 0, 0), seg=24, mesh=d)
                out.append(d)
                cal = Mesh("matrix_caliper_%s%s" % (axle, code))
                oriented_box("tmp", "matrix_caliper", c + np.array([0, 0.07, 0.085]), (1, 0, 0), (0, 0.6, 0.8), (0, -0.8, 0.6),
                             (0.07, 0.08, 0.12), mesh=cal)
                out.append(cal)
            else:
                r = bf["rear_disc"]["diameter"] / 2
                d = Mesh("matrix_brakedisc_R%s" % code)
                prof = [(0.06, -0.005), (r, -0.005), (r, 0.005), (0.06, 0.005), (0.06, -0.005)]
                revolve("tmp", "matrix_brakedisc", prof, c, (1, 0, 0), seg=24, mesh=d)
                out.append(d)
                cal = Mesh("matrix_caliper_R%s" % code)
                oriented_box("tmp", "matrix_caliper", c + np.array([0, -0.08, 0.075]), (1, 0, 0), (0, 0.6, 0.8), (0, -0.8, 0.6),
                             (0.06, 0.06, 0.09), mesh=cal)
                out.append(cal)
                dr = Mesh("matrix_drum_R%s" % code)
                rd = bf["rear_drum"]["diameter"] / 2 + 0.01
                prof = [(0.05, -0.03 * side), (rd, -0.03 * side), (rd, 0.03 * side), (0.05, 0.03 * side)]
                revolve("tmp", "matrix_brakedisc", prof, c, (1, 0, 0), seg=24, mesh=dr)
                out.append(dr)
                bp = Mesh("matrix_backplate_R%s" % code)
                disc("tmp", DARK, c - np.array([side * 0.035, 0, 0]), (side, 0, 0), rd + 0.005, seg=24, mesh=bp, both_sides=True)
                out.append(bp)
    return out


# --------------------------------------------------------------------------- ruedas
def wheel_meshes():
    out = []
    # llanta de aleacion 15" de 7 radios (modelada en el origen, eje X, cara exterior hacia +X)
    w = Mesh("matrix_wheel_15_alloy")
    R = 15 * 0.0254 / 2 + 0.012
    width = 5.5 * 0.0254 + 0.012
    prof = [(R - 0.005, -width / 2), (R, -width / 2 + 0.01), (R - 0.018, -width / 2 + 0.02), (R - 0.02, width / 2 - 0.02),
            (R, width / 2 - 0.008), (R - 0.006, width / 2)]
    revolve("tmp", "matrix_wheel_alloy", prof, (0, 0, 0), (1, 0, 0), seg=40, mesh=w)
    disc("tmp", "matrix_wheel_alloy", (width / 2 - 0.035, 0, 0), (1, 0, 0), 0.075, seg=20, mesh=w)
    cylinder("tmp", "matrix_chrome", (width / 2 - 0.03, 0, 0), (width / 2 - 0.02, 0, 0), 0.032, seg=16, mesh=w)
    for k in range(7):
        a = 2 * math.pi * k / 7
        d = np.array([0, math.cos(a), math.sin(a)])
        t = np.array([0, -math.sin(a), math.cos(a)])
        for sgn in (-1, 1):
            p0 = np.array([width / 2 - 0.035, 0, 0]) + d * 0.07 + t * 0.012 * sgn
            p1 = np.array([width / 2 - 0.022, 0, 0]) + d * (R - 0.02) + t * 0.03 * sgn
            tube("tmp", "matrix_wheel_alloy", [p0, p1], 0.011, seg=6, mesh=w)
    out.append(w)
    # llanta de acero 14" (perfil con disco estampado)
    s = Mesh("matrix_wheel_14_steel")
    R = 14 * 0.0254 / 2 + 0.012
    width = 5.5 * 0.0254 + 0.012
    prof = [(R - 0.005, -width / 2), (R, -width / 2 + 0.01), (R - 0.018, -width / 2 + 0.02), (R - 0.02, width / 2 - 0.02),
            (R, width / 2 - 0.008), (R - 0.006, width / 2)]
    revolve("tmp", "matrix_wheel_steel", prof, (0, 0, 0), (1, 0, 0), seg=36, mesh=s)
    prof2 = [(R - 0.02, 0.005), (0.12, 0.02), (0.08, 0.035), (0.0, 0.035)]
    revolve("tmp", "matrix_wheel_steel", prof2, (0, 0, 0), (1, 0, 0), seg=24, mesh=s)
    out.append(s)
    hc = Mesh("matrix_hubcap_14")
    prof = [(0.17, 0.045), (0.16, 0.06), (0.10, 0.075), (0.03, 0.08), (0.0, 0.08)]
    revolve("tmp", "matrix_hubcap", prof, (0, 0, 0), (1, 0, 0), seg=32, mesh=hc)
    out.append(hc)
    # neumaticos (toro achatado con hombros)
    for key, (label, dia, mass) in {"185_65_14": ("185/65R14", 14, 7.3), "195_55_15": ("195/55R15", 15, 7.8),
                                    "195_60_15": ("195/60R15", 15, 8.0), "205_55_15": ("205/55R15", 15, 8.3)}.items():
        t = spec.TIRES[label]
        ro = spec.tire_radius(label)
        ri = dia * 0.0254 / 2 + 0.005
        hw = t["width"] / 2
        tm = Mesh("matrix_tire_%s" % key)
        prof = [(ri, -hw * 0.82), (ri + (ro - ri) * 0.35, -hw), (ro - 0.02, -hw * 0.98), (ro - 0.004, -hw * 0.85), (ro, -hw * 0.55),
                (ro, hw * 0.55), (ro - 0.004, hw * 0.85), (ro - 0.02, hw * 0.98), (ri + (ro - ri) * 0.35, hw), (ri, hw * 0.82)]
        revolve("tmp", "matrix_tire", prof, (0, 0, 0), (1, 0, 0), seg=40, mesh=tm)
        out.append(tm)
    return out


def all_meshes():
    ms = []
    ms += engine_meshes()
    ms += cooling_meshes()
    ms += gearbox_meshes()
    ms += exhaust_tank_meshes()
    ms += suspension_meshes()
    ms += brake_meshes()
    ms += wheel_meshes()
    return {m.name: m for m in ms}
