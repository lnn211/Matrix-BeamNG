"""
Constructores de secciones JBeam con registro global de nodos.

Evitan los dos errores mas tipicos de JBeam:
  * fugas de modificadores de ambito entre piezas (cada seccion termina
    restableciendo group/breakGroup/deformGroup/optional),
  * referencias a nodos inexistentes (se comprueba al escribir las vigas).
"""
import numpy as np
from .jbeamio import Comment

# registro global: nombre_nodo -> dict(pos, part, props)
NODES = {}


def P(x, y, z):
    return np.array([x, y, z], dtype=float)


def mirror_name(n):
    """Nombre del nodo simetrico: sufijos l/ll <-> r/rr; L <-> R."""
    if n.endswith("ll"):
        return n[:-2] + "rr"
    if n.endswith("rr"):
        return n[:-2] + "ll"
    if n.endswith("l"):
        return n[:-1] + "r"
    if n.endswith("r"):
        return n[:-1] + "l"
    return n


def mirror_pos(p):
    return np.array([-p[0], p[1], p[2]])


class NodeTable:
    def __init__(self, part, defaults=None):
        self.part = part
        self.t = part.table("nodes", ["id", "posX", "posY", "posZ"])
        self.names = []
        base = {"collision": True, "selfCollision": False, "nodeMaterial": "|NM_METAL",
                "frictionCoef": 0.5, "group": ""}
        base.update(defaults or {})
        self.props(**base)

    def comment(self, txt):
        self.t.append(Comment(txt))

    def props(self, **kw):
        for k, v in kw.items():
            self.t.append({k: v})

    def node(self, name, pos, **row):
        # las piezas alternativas (motores, escapes, muelles...) pueden repetir nombres de
        # nodo; la unicidad real se comprueba por configuracion en validate.py
        if name in self.names:
            raise ValueError("nodo repetido %s en la pieza %s" % (name, self.part.name))
        pos = np.asarray(pos, float)
        r = [name, round(float(pos[0]), 4), round(float(pos[1]), 4), round(float(pos[2]), 4)]
        if row:
            r.append(dict(row))
        self.t.append(r)
        NODES[name] = {"pos": pos, "part": self.part.name}
        self.names.append(name)
        return name

    def sym(self, name_l, pos_l, **row):
        """Nodo izquierdo y su simetrico derecho."""
        self.node(name_l, pos_l, **row)
        self.node(mirror_name(name_l), mirror_pos(pos_l), **row)
        return name_l, mirror_name(name_l)

    def end(self):
        self.props(group="", engineGroup="", selfCollision=False, collision=True)


class BeamTable:
    HEADER = ["id1:", "id2:"]

    def __init__(self, part, section="beams"):
        self.part = part
        self.section = section
        self.t = part.table(section, self.HEADER)
        self.count = 0
        self.t.append({"beamPrecompression": 1, "beamType": "|NORMAL", "beamLongBound": 1, "beamShortBound": 1})

    def comment(self, txt):
        self.t.append(Comment(txt))

    def props(self, **kw):
        self.t.append(dict(kw))

    def beam(self, a, b, **row):
        if a == b:
            raise ValueError("viga degenerada %s" % a)
        r = [a, b]
        if row:
            r.append(dict(row))
        self.t.append(r)
        self.count += 1

    def sym(self, a, b, **row):
        self.beam(a, b, **row)
        ma, mb = mirror_name(a), mirror_name(b)
        if (ma, mb) != (a, b) and (mb, ma) != (a, b):
            self.beam(ma, mb, **row)

    def chain(self, names, **row):
        for a, b in zip(names[:-1], names[1:]):
            self.beam(a, b, **row)

    def sym_chain(self, names, **row):
        for a, b in zip(names[:-1], names[1:]):
            self.sym(a, b, **row)

    def ladder(self, A, B, diag=True, cross=True, **row):
        """Une dos filas paralelas: peldanos + diagonales (en X si cross)."""
        for a, b in zip(A, B):
            self.beam(a, b, **row)
        if diag:
            for i in range(len(A) - 1):
                self.beam(A[i], B[i + 1], **row)
                if cross:
                    self.beam(B[i], A[i + 1], **row)

    def end(self):
        self.t.append({"breakGroup": "", "breakGroupType": 0, "deformGroup": "", "deformationTriggerRatio": "",
                       "optional": False, "disableMeshBreaking": False, "disableTriangleBreaking": False})
        self.t.append({"beamPrecompression": 1, "beamType": "|NORMAL", "beamLongBound": 1, "beamShortBound": 1})


class TriTable:
    def __init__(self, part, group="", drag=10, ground="metal"):
        self.part = part
        self.t = part.table("triangles", ["id1:", "id2:", "id3:"])
        self.t.append({"groundModel": ground})
        self.t.append({"group": group})
        self.t.append({"dragCoef": drag})
        self.count = 0

    def comment(self, txt):
        self.t.append(Comment(txt))

    def props(self, **kw):
        self.t.append(dict(kw))

    def tri(self, a, b, c, **row):
        r = [a, b, c]
        if row:
            r.append(dict(row))
        self.t.append(r)
        self.count += 1

    def quad(self, a, b, c, d, **row):
        """Quad a-b-c-d antihorario visto desde fuera -> 2 triangulos."""
        self.tri(a, b, c, **row)
        self.tri(a, c, d, **row)

    def sym_tri(self, a, b, c, **row):
        self.tri(a, b, c, **row)
        self.tri(mirror_name(a), mirror_name(c), mirror_name(b), **row)

    def sym_quad(self, a, b, c, d, **row):
        self.quad(a, b, c, d, **row)
        self.quad(mirror_name(a), mirror_name(d), mirror_name(c), mirror_name(b), **row)

    def strip(self, A, B, **row):
        """Tira de quads entre dos filas (A arriba/delante, B abajo/detras)."""
        for i in range(len(A) - 1):
            self.quad(A[i], B[i], B[i + 1], A[i + 1], **row)

    def end(self):
        self.t.append({"group": "", "breakGroup": "", "optional": False, "triangleType": "NORMALTYPE"})


def oriented_quad(names, outward):
    """Reordena un quad (lista de 4 nodos) para que su normal apunte hacia `outward`."""
    p = [NODES[n]["pos"] for n in names]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    if np.dot(n, outward) < 0:
        return [names[0], names[3], names[2], names[1]]
    return list(names)


def tri_facing(a, b, c, outward):
    p = [NODES[n]["pos"] for n in (a, b, c)]
    n = np.cross(p[1] - p[0], p[2] - p[0])
    return (a, b, c) if np.dot(n, outward) >= 0 else (a, c, b)


def dist(a, b):
    return float(np.linalg.norm(NODES[a]["pos"] - NODES[b]["pos"]))


def pos(n):
    return NODES[n]["pos"]
