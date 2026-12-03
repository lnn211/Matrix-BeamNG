"""
Renderizador de previsualizacion (algoritmo del pintor con PIL) para revisar
mallas y estructura JBeam sin abrir BeamNG. Solo para control visual.
"""
import math
import numpy as np
from PIL import Image, ImageDraw

DEFAULT_COLORS = {}


def _view_matrix(view):
    if view == "side":       # lado izquierdo, frente a la izquierda de la imagen
        return lambda P: np.stack([P[:, 1], P[:, 2], P[:, 0]], axis=1), False
    if view == "right":
        return lambda P: np.stack([-P[:, 1], P[:, 2], -P[:, 0]], axis=1), False
    if view == "front":      # desde delante: +X (izquierda del coche) a la derecha
        return lambda P: np.stack([P[:, 0], P[:, 2], -P[:, 1]], axis=1), False
    if view == "rear":
        return lambda P: np.stack([-P[:, 0], P[:, 2], P[:, 1]], axis=1), False
    if view == "top":        # frente a la izquierda
        return lambda P: np.stack([P[:, 1], P[:, 0], P[:, 2]], axis=1), False
    if view == "bottom":
        return lambda P: np.stack([P[:, 1], -P[:, 0], -P[:, 2]], axis=1), False
    raise ValueError(view)


def _persp(cam, target, fov=35.0):
    cam = np.asarray(cam, float)
    target = np.asarray(target, float)
    f = target - cam
    f /= np.linalg.norm(f)
    up = np.array([0, 0, 1.0])
    r = np.cross(f, up)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    s = 1.0 / math.tan(math.radians(fov) / 2)

    def proj(P):
        d = P - cam
        x = d @ r
        y = d @ u
        z = d @ f
        z = np.maximum(z, 0.05)
        return np.stack([x / z * s, y / z * s, -z], axis=1)
    return proj, True


def render(meshes, out_path, view="side", size=(1400, 700), colors=None, lines=None, points=None,
           cam=None, target=(0, 1.2, 0.7), fov=32.0, bg=(235, 238, 242), title=None, margin=0.05):
    colors = colors or {}
    if view == "persp":
        proj, persp = _persp(cam, target, fov)
    else:
        proj, persp = _view_matrix(view)
    tris = []
    for m in meshes:
        for mat, s in m.subs.items():
            if not s.tris:
                continue
            P = np.array(s.pos)
            T = np.array(s.tris)
            col = np.array(colors.get(mat, (170, 170, 175)), float)
            tris.append((P[T], col))
    if not tris and not lines and points is None:
        raise ValueError("nada que dibujar")
    all_tri = np.concatenate([t[0] for t in tris]) if tris else np.zeros((0, 3, 3))
    all_col = np.concatenate([np.repeat(t[1][None], len(t[0]), axis=0) for t in tris]) if tris else np.zeros((0, 3))
    flat = all_tri.reshape(-1, 3)
    extra = []
    if lines:
        for a, b, c in lines:
            extra.extend([a, b])
    if points is not None:
        extra.extend([p for p, _ in points])
    pts_all = np.concatenate([flat, np.array(extra)]) if extra else flat
    Q = proj(pts_all)
    W, H = size
    mn = Q[:, :2].min(axis=0)
    mx = Q[:, :2].max(axis=0)
    span = mx - mn
    sc = min(W * (1 - 2 * margin) / max(span[0], 1e-6), H * (1 - 2 * margin) / max(span[1], 1e-6))
    off = np.array([W / 2, H / 2]) - (mn + mx) / 2 * sc

    def to_px(q):
        return np.stack([q[:, 0] * sc + off[0], H - (q[:, 1] * sc + off[1])], axis=1)

    img = Image.new("RGB", size, bg)
    dr = ImageDraw.Draw(img)
    if len(all_tri):
        Qt = proj(flat).reshape(-1, 3, 3)
        # normales en espacio de vista para sombreado
        e1 = Qt[:, 1] - Qt[:, 0]
        e2 = Qt[:, 2] - Qt[:, 0]
        n2d = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
        nw = np.cross(all_tri[:, 1] - all_tri[:, 0], all_tri[:, 2] - all_tri[:, 0])
        ln = np.linalg.norm(nw, axis=1)
        ln[ln < 1e-12] = 1
        nw = nw / ln[:, None]
        light = np.array([0.45, -0.55, 0.70])
        light /= np.linalg.norm(light)
        lam = np.abs(nw @ light)
        shade = 0.35 + 0.65 * lam
        depth = Qt[:, :, 2].mean(axis=1)
        order = np.argsort(depth)
        px = to_px(Qt.reshape(-1, 3)).reshape(-1, 3, 2)
        for i in order:
            c = tuple(int(min(255, v)) for v in all_col[i] * shade[i])
            dr.polygon([tuple(px[i, 0]), tuple(px[i, 1]), tuple(px[i, 2])], fill=c)
    if lines:
        Ls = np.array([[a, b] for a, b, c in lines], float)
        q = proj(Ls.reshape(-1, 3))
        p2 = to_px(q).reshape(-1, 2, 2)
        for (a, b), (_, _, col) in zip(p2, lines):
            dr.line([tuple(a), tuple(b)], fill=col, width=1)
    if points is not None:
        Ps = np.array([p for p, _ in points], float)
        q = to_px(proj(Ps))
        for (x, y), (_, col) in zip(q, points):
            dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=col)
    if title:
        dr.text((10, 10), title, fill=(20, 20, 20))
    img.save(out_path)
    return out_path
