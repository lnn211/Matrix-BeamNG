"""
Exportador COLLADA 1.4.1 compatible con el importador de BeamNG (mismo esquema que
el exportador de Blender): Z arriba, metros, un nodo por malla, materiales con
id "<nombre>-material" y name "<nombre>" (BeamNG asocia por el nombre).
"""
import datetime
import numpy as np


def _fmt(arr):
    return " ".join("%.5f" % x for x in arr)


def write_dae(path, meshes, material_colors=None):
    material_colors = material_colors or {}
    now = datetime.datetime(2026, 1, 1).strftime("%Y-%m-%dT%H:%M:%S")
    mats = []
    for m in meshes:
        for mat in m.subs:
            if mat not in mats:
                mats.append(mat)
    out = []
    w = out.append
    w('<?xml version="1.0" encoding="utf-8"?>')
    w('<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1" '
      'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">')
    w('  <asset>')
    w('    <contributor><author>Matrix-BeamNG</author><authoring_tool>matrixgen</authoring_tool></contributor>')
    w('    <created>%s</created>' % now)
    w('    <modified>%s</modified>' % now)
    w('    <unit name="meter" meter="1"/>')
    w('    <up_axis>Z_UP</up_axis>')
    w('  </asset>')
    w('  <library_effects>')
    for mat in mats:
        r, g, b = material_colors.get(mat, (0.6, 0.6, 0.6))
        w('    <effect id="%s-effect">' % mat)
        w('      <profile_COMMON><technique sid="common"><lambert>')
        w('        <emission><color sid="emission">0 0 0 1</color></emission>')
        w('        <diffuse><color sid="diffuse">%.4f %.4f %.4f 1</color></diffuse>' % (r, g, b))
        w('        <index_of_refraction><float sid="ior">1.45</float></index_of_refraction>')
        w('      </lambert></technique></profile_COMMON>')
        w('    </effect>')
    w('  </library_effects>')
    w('  <library_images/>')
    w('  <library_materials>')
    for mat in mats:
        w('    <material id="%s-material" name="%s"><instance_effect url="#%s-effect"/></material>' % (mat, mat, mat))
    w('  </library_materials>')
    w('  <library_geometries>')
    for m in meshes:
        m.compute_normals()
        gid = m.name + "-mesh"
        P, N, T = [], [], []
        chunks = []
        off = 0
        for mat, s in m.subs.items():
            if not s.tris:
                continue
            P.extend(s.pos)
            N.extend(s.nrm)
            T.extend(s.uv)
            chunks.append((mat, [(a + off, b + off, c + off) for a, b, c in s.tris]))
            off += len(s.pos)
        if not chunks:
            continue
        P = np.array(P)
        N = np.array(N)
        T = np.array(T)
        w('    <geometry id="%s" name="%s">' % (gid, m.name))
        w('      <mesh>')
        w('        <source id="%s-positions">' % gid)
        w('          <float_array id="%s-positions-array" count="%d">%s</float_array>' % (gid, P.size, _fmt(P.ravel())))
        w('          <technique_common><accessor source="#%s-positions-array" count="%d" stride="3">'
          '<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/>'
          '</accessor></technique_common>' % (gid, len(P)))
        w('        </source>')
        w('        <source id="%s-normals">' % gid)
        w('          <float_array id="%s-normals-array" count="%d">%s</float_array>' % (gid, N.size, _fmt(N.ravel())))
        w('          <technique_common><accessor source="#%s-normals-array" count="%d" stride="3">'
          '<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/>'
          '</accessor></technique_common>' % (gid, len(N)))
        w('        </source>')
        w('        <source id="%s-map-0">' % gid)
        w('          <float_array id="%s-map-0-array" count="%d">%s</float_array>' % (gid, T.size, _fmt(T.ravel())))
        w('          <technique_common><accessor source="#%s-map-0-array" count="%d" stride="2">'
          '<param name="S" type="float"/><param name="T" type="float"/></accessor></technique_common>' % (gid, len(T)))
        w('        </source>')
        w('        <vertices id="%s-vertices"><input semantic="POSITION" source="#%s-positions"/></vertices>' % (gid, gid))
        for mat, tris in chunks:
            w('        <triangles material="%s-material" count="%d">' % (mat, len(tris)))
            w('          <input semantic="VERTEX" source="#%s-vertices" offset="0"/>' % gid)
            w('          <input semantic="NORMAL" source="#%s-normals" offset="0"/>' % gid)
            w('          <input semantic="TEXCOORD" source="#%s-map-0" offset="0" set="0"/>' % gid)
            w('          <p>%s</p>' % " ".join("%d %d %d" % t for t in tris))
            w('        </triangles>')
        w('      </mesh>')
        w('    </geometry>')
    w('  </library_geometries>')
    w('  <library_visual_scenes>')
    w('    <visual_scene id="Scene" name="Scene">')
    for m in meshes:
        if not any(s.tris for s in m.subs.values()):
            continue
        w('      <node id="%s" name="%s" type="NODE">' % (m.name, m.name))
        w('        <matrix sid="transform">1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</matrix>')
        w('        <instance_geometry url="#%s-mesh" name="%s">' % (m.name, m.name))
        w('          <bind_material><technique_common>')
        for mat, s in m.subs.items():
            if s.tris:
                w('            <instance_material symbol="%s-material" target="#%s-material">'
                  '<bind_vertex_input semantic="UVMap" input_semantic="TEXCOORD" input_set="0"/></instance_material>' % (mat, mat))
        w('          </technique_common></bind_material>')
        w('        </instance_geometry>')
        w('      </node>')
    w('    </visual_scene>')
    w('  </library_visual_scenes>')
    w('  <scene><instance_visual_scene url="#Scene"/></scene>')
    w('</COLLADA>')
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out) + "\n")
    return sum(m.tri_count() for m in meshes)
