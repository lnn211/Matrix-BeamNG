"""
Comprobacion de la orientacion de las caras (normales) de las mallas de una sola capa.

Una cara girada hacia dentro se ilumina y refleja al reves: con pintura metalizada, cromo
o cristal se ve oscura o con reflejos invertidos. Las piezas de doble piel (puertas, capo,
paragolpes...) llevan a proposito una cara interior girada, por eso solo se comprueban las
mallas de una capa, con la direccion que deben mirar:
  "out"  -> hacia fuera del coche (desde su centro),  "in" -> hacia el habitaculo,
  vector -> una direccion fija del coche (p. ej. +Y = hacia atras).
"""
import numpy as np

CENTER = np.array([0.0, 1.15, 0.80])
GLASS = ["matrix_windshield", "matrix_tailgateglass", "matrix_quarterglass_L", "matrix_quarterglass_R",
         "matrix_doorglass_FL", "matrix_doorglass_FR", "matrix_doorglass_RL", "matrix_doorglass_RR"]
EXPECT = {}
for g in GLASS:
    EXPECT[(g, "matrix_glass")] = "out"
    EXPECT[(g + "_int", "matrix_glass_int")] = "in"
EXPECT.update({
    ("matrix_plate_F", "matrix_plate"): (0.0, -1.0, 0.0),
    ("matrix_plate_R", "matrix_plate"): (0.0, 1.0, 0.0),
    ("matrix_spoiler", "matrix_paint"): (0.0, 0.0, 1.0),
    ("matrix_spoiler", "matrix_chmsl"): (0.0, 1.0, 0.0),
    ("matrix_mirrorglass_L", "matrix_mirrorglass"): (0.0, 1.0, 0.0),
    ("matrix_mirrorglass_R", "matrix_mirrorglass"): (0.0, 1.0, 0.0),
    ("matrix_headlightlens_L", "matrix_headlight_lens"): "out",
    ("matrix_headlightlens_R", "matrix_headlight_lens"): "out",
    ("matrix_body", "matrix_paint"): "out",
})


def facing(mesh, mat, want):
    s = mesh.subs.get(mat)
    if not s or not s.tris:
        return None
    P = np.array(s.pos)
    T = np.array(s.tris)
    A, B, C = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    n = np.cross(B - A, C - A)
    ar = np.linalg.norm(n, axis=1) / 2
    nn = n / np.maximum(ar[:, None] * 2, 1e-12)
    if isinstance(want, str):
        d = (A + B + C) / 3 - CENTER
        d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        if want == "in":
            d = -d
    else:
        d = np.broadcast_to(np.asarray(want, float), nn.shape)
    ok = (nn * d).sum(1) > 0.1
    return float(ar[ok].sum() / max(ar.sum(), 1e-12))


def check(meshes, rep, min_ok=0.8):
    for (name, mat), want in EXPECT.items():
        if name not in meshes:
            rep.warn("normales: falta la malla %s" % name)
            continue
        f = facing(meshes[name], mat, want)
        if f is not None and f < min_ok:
            rep.err("normales: %s (%s) solo %.0f %% de su superficie mira hacia donde debe (%s)" % (
                name, mat, 100 * f, want))
