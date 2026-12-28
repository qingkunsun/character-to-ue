"""Read skeletal assets using UE Editor Python. Writes only a new JSON report."""
import os, json, math, unreal as u
from pathlib import Path
cfg=json.loads(Path(os.environ['CHARACTER_AUDIT_CONFIG']).read_text(encoding='utf-8-sig'))
load=u.EditorAssetLibrary.load_asset
mesh=load(cfg['mesh'])
if not isinstance(mesh,u.SkeletalMesh) or not mesh.skeleton:
    raise ValueError(cfg['mesh'])
ex=u.AnimPoseExtensions
opt=u.AnimPoseEvaluationOptions()
report={'skeleton':mesh.skeleton.get_path_name(),
        'empty_materials':[str(s.material_slot_name) for s in mesh.materials if not s.material_interface],
        'clips':{}}
fps=float(cfg['fps'])
if not cfg['clips'] or not cfg['bones'] or not 0<fps<1000:
    raise ValueError('Check clips, bones and fps')
for path in cfg['clips']:
    a=load(path)
    if not isinstance(a,u.AnimSequence) or a.get_editor_property('skeleton')!=mesh.skeleton:
        raise ValueError('Missing sequence or skeleton mismatch '+path)
    duration=a.get_play_length()
    frames=max(1,math.ceil(duration*fps-1e-4))
    data={n:[] for n in cfg['bones']}
    for j in range(frames+1):
        pose=ex.get_anim_pose_at_time(a,duration if j==frames else min(j/fps,duration),opt)
        if j==0:
            missing=set(data)-{str(n) for n in ex.get_bone_names(pose)}
            if missing:
                raise ValueError('Unknown bones '+str(missing))
        for n,rows in data.items():
            transform=ex.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)
            xyz=list(transform.translation.to_tuple())
            if not all(math.isfinite(x) for x in xyz):
                raise ValueError((path,j,n))
            rows.append(xyz)
    stats={}
    for n,rows in data.items():
        stats[n]=dict(span_cm=[round(max(v)-min(v),4) for v in zip(*rows)],
                      endpoint_delta_cm=round(math.dist(rows[0],rows[-1]),4))
    report['clips'][path]=dict(seconds=duration,samples=frames+1,bones=stats)
with Path(cfg['out']).open('x',encoding='utf8') as f:
    json.dump(report,f,ensure_ascii=False,indent=2)
u.log_warning('CHARACTER_AUDIT_WRITTEN '+str(len(report['clips'])))
