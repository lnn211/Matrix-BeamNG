#!/usr/bin/env python3
"""
Genera el mod completo en mod/ y lo valida.

    python3 tools/build.py            # genera + valida
    python3 tools/build.py --zip      # ademas crea dist/hyundai_matrix.zip listo para BeamNG
    python3 tools/build.py --render   # ademas renderiza vistas de control en docs/img/
"""
import argparse
import glob
import json
import os
import shutil
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from matrixgen import vehicle, validate, spec, configs  # noqa: E402

MOD = os.path.join(ROOT, "mod")
VDIR = os.path.join(MOD, "vehicles", vehicle.MODEL)


def _assembly_stats(kf, kr):
    files = vehicle.build_files(None, kf, kr)
    vehicle.write_files(files, VDIR)
    rep = validate.Report()
    parts = validate.load_parts(VDIR, rep)
    order = validate.assemble(parts, "hyundai_matrix_body", {}, rep, "balance")
    variables = validate.collect_variables(parts, order, {})
    stats, nodes = validate.check_assembly(parts, order, variables, rep, "balance")
    bf = bfm = br = brm = 0.0
    for nid, d in nodes.items():
        if d["part"] != "hyundai_matrix_body":
            continue
        w = d["w"] or 0
        y = d["pos"][1]
        if y < 1.3:
            bf += w
            bfm += w * (2.6 - y) / 2.6
        else:
            br += w
            brm += w * (2.6 - y) / 2.6
    return stats, bf, bfm, br, brm


def balance_weights(target_mass, target_front):
    """Resuelve los factores delante/detras del monocasco para clavar masa y reparto reales."""
    kf = kr = 1.0
    for _ in range(3):
        stats, bf, bfm, br, brm = _assembly_stats(kf, kr)
        M = stats["mass_total"]
        F = stats["front_share"] * M
        # masas ajenas al monocasco (con los factores actuales descontados)
        Mo = M - bf - br
        Fo = F - bfm - brm
        # incognitas: a = kf_nuevo/kf, b = kr_nuevo/kr
        # Mo + a*bf + b*br = Mt ;  Fo + a*bfm + b*brm = Mt*share
        import numpy as np
        A = np.array([[bf, br], [bfm, brm]])
        rhs = np.array([target_mass - Mo, target_mass * target_front - Fo])
        a, b = np.linalg.solve(A, rhs)
        kf *= max(0.3, a)
        kr *= max(0.3, b)
    stats = _assembly_stats(kf, kr)[0]
    return (kf, kr), stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--no-balance", action="store_true")
    args = ap.parse_args()

    os.makedirs(VDIR, exist_ok=True)
    for f in glob.glob(os.path.join(VDIR, "*.jbeam")):
        os.remove(f)
    target = spec.CURB_WEIGHT["d4fa_102"]
    if args.no_balance:
        files = vehicle.build_files()
        vehicle.write_files(files, VDIR)
    else:
        (kf, kr), stats = balance_weights(target, spec.FRONT_AXLE_SHARE["diesel"])
        print("Monocasco equilibrado: factor delantero %.3f, trasero %.3f" % (kf, kr))

    for f in glob.glob(os.path.join(VDIR, "*.pc")) + glob.glob(os.path.join(VDIR, "info*.json")):
        os.remove(f)
    configs.write_all(VDIR)
    rep = validate.Report()
    parts = validate.load_parts(VDIR, rep)
    print("Piezas JBeam: %d" % len(parts))
    pcs = sorted(glob.glob(os.path.join(VDIR, "*.pc")))
    mesh_names = validate.dae_mesh_names(VDIR) or None
    cfgs = [{"parts": {}, "vars": {}, "__file": "(por defecto)"}]
    for pc in pcs:
        d = json.load(open(pc, encoding="utf-8"))
        d["__file"] = pc
        cfgs.append(d)
    stats_by_config = {}
    for c in cfgs:
        stats, order, variables = validate.validate_config(parts, c, rep, mesh_names)
        stats_by_config[os.path.splitext(os.path.basename(c["__file"]))[0]] = stats
        print("%-40s piezas=%3d nodos=%4d vigas=%5d tri=%4d masa=%7.1f kg (ruedas %5.1f, combustible %4.1f L) "
              "eje del.=%4.1f %%  cdg=(%.3f, %.3f, %.3f)" % (
                  os.path.basename(c["__file"]), stats["parts"], stats["nodes"], stats["beams"], stats["triangles"],
                  stats["mass_total"], stats["mass_wheels"], stats["fuel_l"], stats["front_share"] * 100, *stats["cog"]))
    configs.write_all(VDIR, stats_by_config)
    for w in rep.warnings[:60]:
        print("AVISO:", w)
    if len(rep.warnings) > 60:
        print("... %d avisos mas" % (len(rep.warnings) - 60))
    for e in rep.errors[:120]:
        print("ERROR:", e)
    print("Errores: %d  Avisos: %d" % (len(rep.errors), len(rep.warnings)))
    if args.zip:
        os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
        zp = os.path.join(ROOT, "dist", "hyundai_matrix.zip")
        with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
            for dp, dn, fn in os.walk(MOD):
                for f in fn:
                    full = os.path.join(dp, f)
                    z.write(full, os.path.relpath(full, MOD))
        print("Zip:", zp)
    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
