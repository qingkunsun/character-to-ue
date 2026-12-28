"""Run with Python and path to Blender. Uses a disposable factory scene."""
import subprocess as sp
import tempfile, sys, json, re
from pathlib import Path
root=Path(__file__).resolve().parent
skill=root/"character-to-ue"
scripts=skill/"scripts"
for doc in skill.rglob("*.md"):
    for link in re.findall(r"\]\(([^)]+)\)",doc.read_text(encoding="utf8")):
        assert (doc.parent/link).is_file(), link
for script in scripts.glob("*.py"):
    compile(script.read_bytes(), str(script), "exec")
with tempfile.TemporaryDirectory(dir=root) as tmp:
    out=Path(tmp)/"report.json"
    cmd=[sys.argv[1],"-b","--factory-startup","--disable-autoexec","--python-exit-code","1",
         "-P",str(root/"fixture.py"),"-P",str(scripts/"surface_audit.py"),"--","--out",str(out),"--prefix","CHR_","--limit","7"]
    sp.run(cmd,check=True)
    raw=out.read_bytes()
    data=json.loads(raw)
    m=data["meshes"]
    assert len(m)==5 and data["over_budget"] and m["CHR_Sub"]["evaluated_triangles"]>1
    assert m["CHR_Shared"]["uv"]["overlap_pairs"]["found"]==0
    assert m["CHR_Overlap"]["uv"]["overlap_pairs"]["found"]==1
    assert m["CHR_Long"]["uv"]["stretch_faces"]==[0]
    assert m["CHR_Flat"]["uv"]["collapsed_faces"]==[0]
    assert m["CHR_Long"]["boundary"]==3
    assert any(i["review_space"] for i in data["file_images"])
    assert sp.run(cmd,capture_output=True).returncode!=0 and raw==out.read_bytes()
    print("surface tests passed")
    for frames,code in [("1,0,0,0\n2,1,0,0",0),("1,0,0,0\n2,1.5,0,0",1),
                        ("1,3,0,0\n2,3,0,0",1),("1,0,0,0\n3,0,0,0",2),
                        ("1,nan,0,0\n2,0,0,0",2),("",2)]:
        csv=Path(tmp)/"contact.csv"
        csv.write_text("frame,x,y,z\n"+frames,encoding="utf8")
        ret=sp.run([sys.executable,str(scripts/"contact_check.py"),str(csv),"--max-drift","1","--max-gap","2"],capture_output=True)
        assert ret.returncode==code,(ret,frames)
        if code<2:
            assert json.loads(ret.stdout)["within_limits"]==(code==0)
    print("contact tests passed")
