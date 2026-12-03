"""
Lectura/escritura de JBeam.

- `Part` describe una pieza (seccion -> datos) y se serializa con formato legible
  similar al de los vehiculos de serie (tablas fila a fila, modificadores, comentarios).
- `parse_jbeam` es un parser tolerante (comentarios, comas opcionales/finales) usado
  por el validador para comprobar lo generado y cualquier jbeam escrito a mano.
"""
import math
import re


class Comment(str):
    """Linea de comentario dentro de una tabla JBeam."""


class Raw(str):
    """Texto JBeam ya formateado que se inserta tal cual."""


def fmt_num(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            raise ValueError("numero no finito en jbeam: %r" % v)
        if v == int(v) and abs(v) < 1e12:
            return str(int(v))
        av = abs(v)
        if av >= 1000:
            s = "%.2f" % v
        elif av >= 1:
            s = "%.4f" % v
        elif av >= 0.001:
            s = "%.6f" % v
        else:
            s = "%.9f" % v
        s = s.rstrip("0").rstrip(".")
        if s in ("-0", ""):
            s = "0"
        return s
    raise TypeError(v)


def fmt_value(v, indent=0, inline=True):
    pad = " " * indent
    if v is None:
        return "null"
    if isinstance(v, (bool, int, float)):
        return fmt_num(v)
    if isinstance(v, Raw):
        return str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(v, dict):
        if inline:
            return "{" + ", ".join('"%s":%s' % (k, fmt_value(x)) for k, x in v.items()) + "}"
        lines = ["{"]
        for k, x in v.items():
            lines.append(pad + "    " + '"%s":%s,' % (k, fmt_value(x, indent + 4, inline=_is_small(x))))
        lines.append(pad + "}")
        return "\n".join(lines)
    if isinstance(v, (list, tuple)):
        if inline or _is_small(v):
            return "[" + ", ".join(fmt_value(x) for x in v) + "]"
        lines = ["["]
        for x in v:
            if isinstance(x, Comment):
                lines.append(pad + "    //" + str(x))
            else:
                lines.append(pad + "    " + fmt_value(x, indent + 4, inline=True) + ",")
        lines.append(pad + "]")
        return "\n".join(lines)
    raise TypeError("tipo no soportado en jbeam: %r" % (v,))


def _is_small(x):
    if isinstance(x, (list, tuple)):
        return len(x) <= 12 and all(not isinstance(e, (list, tuple, dict)) for e in x)
    if isinstance(x, dict):
        return len(x) <= 6 and all(not isinstance(e, (list, tuple, dict)) for e in x.values())
    return True


class Part:
    """Una pieza JBeam. Las secciones se escriben en el orden en que se crean."""

    def __init__(self, name, slot_type, info_name, authors="Matrix-BeamNG", value=0, description=None):
        self.name = name
        self.sections = {}
        self.sections["information"] = {"authors": authors, "name": info_name, "value": value}
        if description:
            self.sections["information"]["description"] = description
        self.sections["slotType"] = slot_type

    def table(self, section, header):
        """Devuelve (creando si hace falta) una tabla con cabecera."""
        if section not in self.sections:
            self.sections[section] = [list(header)]
        return self.sections[section]

    def dict(self, section):
        return self.sections.setdefault(section, {})

    def set(self, section, value):
        self.sections[section] = value

    def slots(self, rows):
        t = self.table("slots", ["type", "default", "description"])
        t.extend(rows)

    def variables(self, rows):
        t = self.table("variables", ["name", "type", "unit", "category", "default", "min", "max", "title", "description"])
        t.extend(rows)

    # -- serializacion -------------------------------------------------------
    def to_text(self):
        out = ['"%s": {' % self.name]
        for sec, data in self.sections.items():
            out.append(_section_text(sec, data, 4))
        out.append("},")
        return "\n".join(out)


def _section_text(sec, data, indent):
    pad = " " * indent
    if isinstance(data, list):
        lines = [pad + '"%s": [' % sec]
        for row in data:
            if isinstance(row, Comment):
                lines.append(pad + "    //" + str(row))
            elif isinstance(row, Raw):
                lines.append(pad + "    " + str(row))
            elif isinstance(row, dict):
                lines.append(pad + "    " + fmt_value(row) + ",")
            else:
                lines.append(pad + "    " + fmt_value(row) + ",")
        lines.append(pad + "],")
        return "\n".join(lines)
    if isinstance(data, dict):
        lines = [pad + '"%s": {' % sec]
        for k, v in data.items():
            if isinstance(v, Comment):
                lines.append(pad + "    //" + str(v))
                continue
            if isinstance(v, list) and v and isinstance(v[0], (list, tuple)) and not _is_small(v):
                # tabla dentro de diccionario (curvas de par, etc.)
                lines.append(pad + '    "%s": [' % k)
                for row in v:
                    if isinstance(row, Comment):
                        lines.append(pad + "        //" + str(row))
                    else:
                        lines.append(pad + "        " + fmt_value(row) + ",")
                lines.append(pad + "    ],")
            elif isinstance(v, dict) and not _is_small(v):
                lines.append(pad + '    "%s": %s,' % (k, fmt_value(v, indent + 4, inline=False)))
            else:
                lines.append(pad + '    "%s": %s,' % (k, fmt_value(v)))
        lines.append(pad + "},")
        return "\n".join(lines)
    return pad + '"%s": %s,' % (sec, fmt_value(data))


def write_jbeam(path, parts, header_comment=None):
    out = []
    if header_comment:
        for line in header_comment.strip().splitlines():
            out.append("// " + line)
    out.append("{")
    for p in parts:
        out.append(p.to_text())
    out.append("}")
    text = "\n".join(out) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    return text


# ---------------------------------------------------------------------------
# Parser tolerante (JBeam = JSON con comentarios y comas opcionales)
# ---------------------------------------------------------------------------
_TOKEN = re.compile(r'''
    (?P<ws>\s+) |
    (?P<lc>//[^\n]*) |
    (?P<bc>/\*.*?\*/) |
    (?P<str>"(?:[^"\\]|\\.)*") |
    (?P<num>-?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?) |
    (?P<punct>[{}\[\]:,]) |
    (?P<word>[A-Za-z_][A-Za-z0-9_]*)
''', re.S | re.X)


class JBeamParseError(Exception):
    pass


def _tokens(text):
    pos = 0
    n = len(text)
    line = 1
    while pos < n:
        m = _TOKEN.match(text, pos)
        if not m:
            raise JBeamParseError("caracter inesperado %r en linea %d" % (text[pos], line))
        kind = m.lastgroup
        val = m.group(kind)
        line += val.count("\n")
        pos = m.end()
        if kind in ("ws", "lc", "bc"):
            continue
        yield kind, val, line


def parse_jbeam(text):
    toks = list(_tokens(text))
    i = 0

    def peek():
        return toks[i] if i < len(toks) else (None, None, -1)

    def value():
        nonlocal i
        kind, val, line = peek()
        if kind is None:
            raise JBeamParseError("fin inesperado")
        i += 1
        if kind == "str":
            return bytes(val[1:-1], "utf-8").decode("unicode_escape") if "\\" in val else val[1:-1]
        if kind == "num":
            return float(val) if any(c in val for c in ".eE") else int(val)
        if kind == "word":
            if val == "true":
                return True
            if val == "false":
                return False
            if val == "null":
                return None
            # BeamNG acepta FLT_MAX sin comillas en algunos ficheros antiguos
            return val
        if val == "{":
            obj = {}
            while True:
                k, v2, ln = peek()
                if v2 == ",":
                    i += 1
                    continue
                if v2 == "}":
                    i += 1
                    return obj
                key = value()
                if not isinstance(key, str):
                    raise JBeamParseError("clave no textual en linea %d" % ln)
                k, v3, ln = peek()
                if v3 != ":":
                    raise JBeamParseError("falta ':' tras %r en linea %d" % (key, ln))
                i += 1
                if key in obj:
                    raise JBeamParseError("clave duplicada %r en linea %d" % (key, ln))
                obj[key] = value()
        if val == "[":
            arr = []
            while True:
                k, v2, ln = peek()
                if v2 == ",":
                    i += 1
                    continue
                if v2 == "]":
                    i += 1
                    return arr
                arr.append(value())
        raise JBeamParseError("token inesperado %r en linea %d" % (val, line))

    result = value()
    if i != len(toks):
        raise JBeamParseError("contenido sobrante tras el objeto raiz (token %d de %d)" % (i, len(toks)))
    return result


def table_rows(section):
    """Convierte una tabla JBeam en lista de dicts (aplicando modificadores de ambito)."""
    if not section:
        return []
    header = section[0]
    scope = {}
    rows = []
    for r in section[1:]:
        if isinstance(r, dict):
            scope.update(r)
            continue
        if not isinstance(r, list):
            continue
        d = dict(scope)
        extra = None
        vals = r
        if r and isinstance(r[-1], dict):
            extra = r[-1]
            vals = r[:-1]
        for h, v in zip(header, vals):
            d[h] = v
        if extra:
            d.update(extra)
        rows.append(d)
    return rows
