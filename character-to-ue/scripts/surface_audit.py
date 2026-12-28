"""Read-only Blender surface diagnostics. No scene save, repair or export."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument("--out", required=True)
cli.add_argument("--prefix", help="literal object name prefix")
cli.add_argument("--limit", type=int, help="evaluated triangle budget for the entire selection")
cli.add_argument("--stretch", type=float, default=3.0)
cli.add_argument("--pairs", type=int, default=500000, help="UV candidate limit per mesh")
args = cli.parse_args(sys.argv[sys.argv.index("--") + 1:])
if not math.isfinite(args.stretch) or args.stretch < 1 or args.pairs < 1 or (args.limit is not None and args.limit <= 0):
    cli.error("invalid limits")


def overlap(a, b):
    # Separating axes of two convex triangles. Shared edges are not overlaps.
    for poly in (a, b):
        for i, (x, y) in enumerate(poly):
            u, v = poly[i-1]
            dx, dy = u-x, v-y
            p = [dx*(t-y)-dy*(s-x) for s, t in a]
            q = [dx*(t-y)-dy*(s-x) for s, t in b]
            if min(max(p), max(q)) - max(min(p), min(q)) <= 1e-12:
                return False
    return True


def collisions(tris):
    # Sweep by left edge. Cap all active comparisons, including vertical rejects.
    active = []
    count = checks = 0
    examples = []
    for left, right, bottom, top, face, points in sorted(tris):
        remaining = []
        for end, low, high, other, triangle in active:
            if end <= left:
                continue
            checks += 1
            if checks > args.pairs:
                return dict(complete=False, found=count, examples=examples)
            remaining.append((end, low, high, other, triangle))
            if high <= bottom or low >= top:
                continue
            if overlap(points, triangle):
                count += 1
                if len(examples) < 12:
                    examples.append([other, face])
        remaining.append((right, bottom, top, face, points))
        active = remaining
    return dict(complete=True, found=count, examples=examples)


def uv_stats(obj):
    mesh = obj.data
    layer = mesh.uv_layers.active
    if layer is None:
        return None
    mesh.calc_loop_triangles()
    triangles = []
    bad, flat, stretched = set(), set(), set()
    peak = 1.0
    mat = obj.matrix_world.to_3x3()
    for tri in mesh.loop_triangles:
        face = tri.polygon_index
        points = [tuple(layer.data[i].uv) for i in tri.loops]
        if not all(math.isfinite(n) for pair in points for n in pair):
            bad.add(face)
            continue
        (x, y), (u, v), (s, t) = points
        u, v, s, t = u-x, v-y, s-x, t-y
        det = abs(u*t-v*s)
        if det <= 1e-12:
            flat.add(face)
            continue
        xs, ys = zip(*points)
        triangles.append((min(xs), max(xs), min(ys), max(ys), face, points))
        a, b, c = [mesh.vertices[i].co for i in tri.vertices]
        e, f = mat @ (b-a), mat @ (c-a)
        area2 = e.cross(f).length
        if area2 <= 1e-12 or e.length <= 1e-12:
            bad.add(face)
            continue
        # Jacobian in orthonormal surface coordinates. Ratio of singular values.
        xx, xy = u/e.length, v/e.length
        base, height = e.dot(f)/e.length, area2/e.length
        yx, yy = (s-base*xx)/height, (t-base*xy)/height
        trace = xx*xx + xy*xy + yx*yx + yy*yy
        product = det/area2
        ratio = (trace + math.sqrt(max(0, trace*trace-4*product*product)))/(2*product)
        peak = max(peak, ratio)
        if ratio > args.stretch:
            stretched.add(face)
    return dict(layer=layer.name, invalid_faces=sorted(bad), collapsed_faces=sorted(flat),
                stretch_faces=sorted(stretched), peak_ratio=peak, overlap_pairs=collisions(triangles))


def audit(obj, graph):
    bm = bmesh.new()
    try:
        bm.from_mesh(obj.data)
        stats = dict(boundary=sum(e.is_boundary for e in bm.edges),
                     loose_edges=sum(e.is_wire for e in bm.edges),
                     loose_vertices=sum(not v.link_edges for v in bm.verts),
                     multi_face_edges=sum(len(e.link_faces)>2 for e in bm.edges),
                     winding_errors=sum(e.is_manifold and not e.is_contiguous for e in bm.edges),
                     zero_area=sum(f.calc_area() <= 1e-12 for f in bm.faces))
    finally:
        bm.free()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh()
    try:
        mesh.calc_loop_triangles()
        stats["evaluated_triangles"] = len(mesh.loop_triangles)
    finally:
        evaluated.to_mesh_clear()
    stats["uv"] = uv_stats(obj)
    return stats


def texture(image):
    path = bpy.path.abspath(image.filepath, library=image.library)
    packed = bool(image.packed_file)
    cs = image.colorspace_settings
    tokens = Path(path or image.name).stem.lower().replace("-", "_").split("_")
    expected = None
    if set(tokens) & {"normal","roughness","metallic","ao","orm","mask","thickness"}:
        expected = True
    elif set(tokens) & {"basecolor","albedo"}:
        expected = False
    return dict(name=image.name, source=image.source, packed=packed, space=cs.name,
                review_space=None if expected is None else expected != cs.is_data,
                total_bits=image.depth, channels=image.channels,
                missing=not Path(path).is_file() if image.source=="FILE" and not packed else None)


graph = bpy.context.evaluated_depsgraph_get()
rows = {o.name:audit(o,graph) for o in bpy.context.view_layer.objects
        if o.type=="MESH" and (args.prefix is None or o.name.startswith(args.prefix))}
if not rows:
    cli.error("no matching mesh")
total = sum(row["evaluated_triangles"] for row in rows.values())
report = dict(source=bpy.data.filepath, blender=bpy.app.version_string, frame=bpy.context.scene.frame_current,
              meshes=rows, total_evaluated=total, budget=args.limit, stretch_threshold=args.stretch,
              over_budget=None if args.limit is None else total>args.limit,
              file_images=[texture(i) for i in bpy.data.images if i.source!="VIEWER"])
with Path(args.out).open("x",encoding="utf8") as file:
    json.dump(report,file,indent=2,ensure_ascii=False,allow_nan=False)
print("SURFACE_AUDIT_WRITTEN", len(rows))
