import bpy
if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError('Run via verify.py in an empty background session')
bpy.ops.wm.read_factory_settings(use_empty=True)
def make(name, groups):
    m=bpy.data.meshes.new(name)
    m.from_pydata([(k*2+x,y,0) for k in range(len(groups)) for x,y in [(0,0),(1,0),(0,1)]],[],[(3*i,3*i+1,3*i+2) for i in range(len(groups))])
    obj=bpy.data.objects.new("CHR_"+name,m)
    bpy.context.collection.objects.link(obj)
    uv=m.uv_layers.new()
    for i,pair in enumerate(sum(groups,[])):
        uv.data[i].uv=pair
    return obj
a=[(0,0),(1,0),(0,1)]
make("Overlap",[a,a])
make("Shared",[a,[(1,1),(1,0),(0,1)]])
make("Long",[[(0,0),(4,0),(0,0.25)]])
make("Flat",[[(0,0)]*3])
obj=make("Sub",[a])
mod=obj.modifiers.new("Sub","SUBSURF")
mod.levels=1
bpy.ops.mesh.primitive_cube_add()
tex=bpy.data.images.new("T_Face_Normal.png",4,4)
tex.colorspace_settings.name="sRGB"
tex.use_fake_user=True
bpy.context.view_layer.update()
