"""Blender background audit of original mesh data. Does not save the scene."""
import bpy, sys, json, math, argparse
from pathlib import Path
ap=argparse.ArgumentParser()
ap.add_argument('--out',required=True)
ap.add_argument('--rig')
ap.add_argument('--max-influences',type=int)
args=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
scene=bpy.context.scene
rigs=[r for r in scene.objects if r.type=='ARMATURE' and (args.rig is None or r.name==args.rig)]
if args.rig and not rigs:
    raise ValueError('Unknown armature '+args.rig)
rows=[]
for o in scene.objects:
    if o.type!='MESH':
        continue
    rig=o.find_armature()
    if args.rig and rig not in rigs:
        continue
    m=o.data
    m.calc_loop_triangles()
    row=dict(mesh=o.name,vertices=len(m.vertices),base_triangles=len(m.loop_triangles),
             uv=[uv.name for uv in m.uv_layers],materials=[s.material.name if s.material else None for s in o.material_slots],
             rig=rig.name if rig else None,scale=list(o.scale),
             invalid_vertices=sum(not all(math.isfinite(x) for x in v.co) for v in m.vertices))
    if rig:
        index={g.index:g.name for g in o.vertex_groups if g.name in rig.data.bones and rig.data.bones[g.name].use_deform}
        used=set()
        missing=high=bad=maximum=0
        for v in m.vertices:
            weights=[(index[g.group],g.weight) for g in v.groups if g.group in index and g.weight>1e-6]
            used.update(n for n,w in weights)
            missing+=not weights
            bad+=bool(weights) and abs(sum(w for n,w in weights)-1)>.001
            maximum=max(maximum,len(weights))
            if args.max_influences is not None:
                high+=len(weights)>args.max_influences
        row.update(unweighted=missing,non_unit_sum=bad,peak_influences=maximum,
                   over_limit=high if args.max_influences is not None else None,
                   used_bones=sorted(used))
    rows.append(row)
if not rows:
    raise ValueError('No matching mesh')
unused={}
for r in rigs:
    assigned={n for row in rows if row['rig']==r.name for n in row['used_bones']}
    unused[r.name]=sorted(b.name for b in r.data.bones if b.use_deform and b.name not in assigned)
report=dict(source=bpy.data.filepath,scene=scene.name,unit_scale=scene.unit_settings.scale_length,
            influence_limit=args.max_influences,meshes=rows,unused_deform_bones=unused,
            file_actions={a.name:list(a.frame_range) for a in bpy.data.actions})
with Path(args.out).open('x',encoding='utf8') as f:
    json.dump(report,f,ensure_ascii=False,indent=2)
print('BLENDER_AUDIT_WRITTEN',len(rows))
