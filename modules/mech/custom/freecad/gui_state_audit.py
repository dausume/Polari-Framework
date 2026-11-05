"""@module mech.custom.freecad.gui_state_audit
Verify headless GUI metadata writes preserve native archives and fail closed.
CX035_GUI_AUDIT_OUT sets output; canonical inputs are never modified.
"""
import FreeCAD as App
from pathlib import Path
from datetime import datetime,timezone
import os,sys,json,zipfile,tempfile,hashlib
source=Path(__file__).resolve();sys.path.insert(0,str(source.parent))
from native_gui import write_headless_view_state
root=source.parents[1]/'reference';out=Path(os.environ['CX035_GUI_AUDIT_OUT']);out.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rows=[]
for name,filename in [('mfx-1','mfx-1.FCStd'),('mfx-2','mfx-2.FCStd'),('mfx-3','mfx-3.FCStd'),('desk','desk-proto.FCStd')]:
    file=root/name/filename;doc=App.openDocument(str(file))
    with tempfile.TemporaryDirectory(prefix='cx035-gui-state-') as tmp:
        target=Path(tmp)/(name+'.FCStd')
        with zipfile.ZipFile(file) as src,zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED) as dst:
            for info in src.infolist():
                if info.filename!='GuiDocument.xml':dst.writestr(info,src.read(info.filename))
        with zipfile.ZipFile(target) as z:before={n:hashlib.sha256(z.read(n)).hexdigest() for n in z.namelist()}
        state=write_headless_view_state(doc,target)
        with zipfile.ZipFile(target) as z:
            assert set(z.namelist())==set(before)|{'GuiDocument.xml'}
            assert all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in before.items())
            gui_sha=hashlib.sha256(z.read('GuiDocument.xml')).hexdigest()
        first_sha=sha(target)
        refused=False
        try:write_headless_view_state(doc,target)
        except RuntimeError as exc:refused='existing GUI metadata' in str(exc)
        assert refused and first_sha==sha(target)
        rows.append({'fixture':name,'input_sha256':sha(file),'preserved_members':len(before),
                     'preserved_member_sha256':before,'gui_xml_sha256':gui_sha,
                     'existing_metadata_refused':refused,'archive_unchanged_after_refusal':True,'state':state})
    App.closeDocument(doc.Name)
data={'engine_version':App.Version(),'gui_up':App.GuiUp,'date':datetime.now(timezone.utc).isoformat(),
      'script_sha256':sha(source),'helper_sha256':sha(source.with_name('native_gui.py')),'cases':rows}
(out/'REFERENCE.json').write_text(json.dumps(data,indent=2)+'\n')
