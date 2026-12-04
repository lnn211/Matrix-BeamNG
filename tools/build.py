#!/usr/bin/env python3
"""
Genera el mod completo en mod/ y lo valida.

    python3 tools/build.py            # genera + valida
    python3 tools/build.py --zip      # ademas crea dist/hyundai_matrix.zip listo para BeamNG
    python3 tools/build.py --render   # ademas renderiza vistas de control en docs/img/
    python3 tools/build.py --no-art   # no regenera .dae ni materiales (modelo 3D hecho a mano)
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
from matrixgen import bodymesh, mechmesh, intmesh, materials, dae, exterior  # noqa: E402
from matrixgen import flexcheck, meshcheck, dynamics, crashtest  # noqa: E402

# indice de estabilidad de los modos de todo el coche (ver dynamics.py): 2 = limite del integrador
# de BeamNG; por encima de ~1,8 las piezas tiemblan; se exige margen
STAB_ERR, STAB_WARN = 1.8, 1.55

DAE_FILES = [("hyundai_matrix_body.dae", bodymesh), ("hyundai_matrix_mechanical.dae", mechmesh),
             ("hyundai_matrix_interior.dae", intmesh)]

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


def write_art(vdir):
    """Escribe las mallas (.dae) y main.materials.json. Devuelve estadisticas."""
    for f in glob.glob(os.path.join(vdir, "*.dae")) + glob.glob(os.path.join(vdir, "*.materials.json")):
        os.remove(f)
    used = set()
    tris = 0
    nmesh = 0
    colors = materials.colors_for_dae()
    allm = {}
    for fn, mod in DAE_FILES:
        ms = list(mod.all_meshes().values())
        allm.update({m.name: m for m in ms})
        for m in ms:
            for mat, sm in m.subs.items():
                if sm.tris:
                    used.add(mat)
        nmesh += len(ms)
        tris += dae.write_dae(os.path.join(vdir, fn), ms, colors)
    mats, missing = materials.build(used, exterior.glowmap_section())
    materials.write(os.path.join(vdir, "main.materials.json"), mats)
    return {"meshes": nmesh, "triangles": tris, "materials": len(mats), "missing": missing, "all": allm}


def render_all(vdir):
    """Vistas de control (docs/img) y miniaturas del selector de vehiculos (<config>.jpg)."""
    from matrixgen import preview
    docs_img = os.path.join(ROOT, "docs", "img")
    default_pc = os.path.join(vdir, configs.CONFIGS[0][0] + ".pc")
    files = preview.render_views(vdir, docs_img, pc_file=default_pc, prefix="matrix")
    for f in glob.glob(os.path.join(vdir, "*.jpg")):
        os.remove(f)
    for c in configs.CONFIGS:
        name = c[0]
        info = json.load(open(os.path.join(vdir, "info_%s.json" % name), encoding="utf-8"))
        paint = configs.PAINTS[info.get("defaultPaintName1", "Plata Brillante")][0][:3]
        files.append(preview.thumbnail(vdir, os.path.join(vdir, name + ".jpg"), os.path.join(vdir, name + ".pc"), paint))
    shutil.copyfile(os.path.join(vdir, configs.CONFIGS[0][0] + ".jpg"), os.path.join(vdir, "default.jpg"))
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--no-balance", action="store_true")
    ap.add_argument("--no-art", action="store_true", help="conserva los .dae y main.materials.json existentes")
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
    if not args.no_art:
        art = write_art(VDIR)
        print("Mallas: %d (%d triangulos) en %d .dae; materiales: %d" % (art["meshes"], art["triangles"], len(DAE_FILES),
                                                                         art["materials"]))
        for m in art["missing"]:
            rep.err("material sin definir: %s" % m)
        meshcheck.check(art["all"], rep)
    parts = validate.load_parts(VDIR, rep)
    validate.check_materials(parts, VDIR, rep)
    print("Piezas JBeam: %d" % len(parts))
    for name, nb, f1, a, b in vehicle.RIGIDIFY_REPORT:
        if name == "carroceria":
            print("Rigidez carroceria: +%d vigas, torsion %.0f -> %.0f Nm/grado, 1er modo libre %.1f Hz" % (nb, a, b, f1))
        else:
            print("Rigidez %-26s +%3d vigas, 1er modo montado %5.1f -> %5.1f Hz" % (name, nb, a, f1))
    pcs = sorted(glob.glob(os.path.join(VDIR, "*.pc")))
    mesh_names = validate.dae_mesh_names(VDIR) or None
    cfgs = [{"parts": {}, "vars": {}, "__file": "(por defecto)"}]
    for pc in pcs:
        d = json.load(open(pc, encoding="utf-8"))
        d["__file"] = pc
        cfgs.append(d)
    stats_by_config = {}
    worst_nodes = {}
    stab_max = {}
    crash_lines = []
    for c in cfgs:
        stats, order, variables = validate.validate_config(parts, c, rep, mesh_names)
        tag = os.path.basename(c["__file"])
        validate.check_powertrain(parts, order, rep, tag)
        flexcheck.check(parts, order, variables, validate.resolve, rep, tag)
        _, nodes = validate.check_assembly(parts, order, variables, validate.Report(), tag)
        # modos propios de todo el coche (con los anillos de las ruedas y los topes de los
        # amortiguadores apoyados): detecta tambien nodos ligeros que vibran unos contra otros
        system = dynamics.build(parts, order, variables, nodes, validate.resolve, rep, limits=True)
        modes, smax, _ = dynamics.modal_stability(system, threshold=STAB_WARN, top=300)
        for md in dynamics.worst_by_part(modes):
            key = md["nodes"][0][1]
            if key not in worst_nodes or md["index"] > worst_nodes[key][1]:
                worst_nodes[key] = (tag, md["index"], md)
        stab_max[tag] = smax
        if c["__file"] == "(por defecto)":
            crash_lines, crash_warns = crashtest.suite(parts, order, variables, nodes, validate.resolve, rep)
            for w in crash_warns:
                rep.warn("(por defecto): " + w)
        stats_by_config[os.path.splitext(os.path.basename(c["__file"]))[0]] = stats
        print("%-40s piezas=%3d nodos=%4d vigas=%5d tri=%4d masa=%7.1f kg (ruedas %5.1f, combustible %4.1f L) "
              "eje del.=%4.1f %%  cdg=(%.3f, %.3f, %.3f)" % (
                  os.path.basename(c["__file"]), stats["parts"], stats["nodes"], stats["beams"], stats["triangles"],
                  stats["mass_total"], stats["mass_wheels"], stats["fuel_l"], stats["front_share"] * 100, *stats["cog"]))
    configs.write_all(VDIR, stats_by_config)
    for line in crash_lines:
        print(line)
    print("Estabilidad (indice maximo de los modos, limite 2): %s" % ", ".join(
        "%s %.2f" % (os.path.splitext(t)[0], v) for t, v in sorted(stab_max.items())))
    for key, (tag, idx, md) in sorted(worst_nodes.items(), key=lambda t: -t[1][1]):
        msg = "%s: %s vibra al limite: %s" % (tag, key, dynamics.describe(md))
        (rep.err if idx > STAB_ERR else rep.warn)(msg)
    for w in rep.warnings[:60]:
        print("AVISO:", w)
    if len(rep.warnings) > 60:
        print("... %d avisos mas" % (len(rep.warnings) - 60))
    for e in rep.errors[:120]:
        print("ERROR:", e)
    print("Errores: %d  Avisos: %d" % (len(rep.errors), len(rep.warnings)))
    if args.render:
        files = render_all(VDIR)
        print("Imagenes generadas: %d" % len(files))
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
