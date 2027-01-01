"""
@module motors.custom.freecad.gang_block_solids

The motor block of motors.custom.gang_block as solids, run by FreeCAD's own python, not by Polari:
    GANG_BLOCK_DIR=<folder holding block.json> freecadcmd gang_block_solids.py
block.json: {"g": gang_block.geo(...), "block": gang_block.block(...)}. Writes a STEP of each different part and of the whole beside it, and prints every pair of pieces that overlaps; only the tie rods in their tapped holes should.
"""
# flake8: noqa
import FreeCAD,Part,json,math
V=FreeCAD.Vector; import os; OUT=os.path.join(os.environ['GANG_BLOCK_DIR'],''); J=json.load(open(OUT+'block.json')); N=J['block']['count']; g,b=J['g'],J['block']
P={p['part'].split(' 8 x')[0]:p for p in b['parts']}; Z=V(0,0,1); cyl=lambda r,h,z=0,x=0,y=0:Part.makeCylinder(r,h,V(x,y,z),Z)
ring=lambda ro,ri,h,z=0:cyl(ro,h,z).cut(cyl(ri,h+2,z-1))
def sector(ro,ri,arc,h,z,at): 
    s=Part.makeCylinder(ro,h,V(0,0,z),Z,arc).cut(cyl(ri,h+2,z-1)); s.rotate(V(0,0,0),Z,at-arc/2); return s
def holes(s,n,circle,d,z,h,at=0):
    for i in range(n):
        a=math.radians(at+360./n*i); s=s.cut(cyl(d/2,h,z,circle/2*math.cos(a),circle/2*math.sin(a)))
    return s
CASE,DISC=b['across_mm'],P['stator disc']['od']; L=b['long_mm']; one,step=b['one_mm'],b['step_mm']
# parts at their own zero
sh=cyl(4,L-3.3-0).fuse(cyl(2.5,7,-7)).fuse(cyl(6,P['shaft']['collar'][1],10)).fuse(cyl(3,5.3,L-3.3)).removeSplitter(); z1=10+P['shaft']['collar'][1]; sh=sh.cut(Part.makeBox(10,10,L-10-z1,V(4-.7,-5,z1)))
IN,ROD=b['inside_mm']/2,b['rod_circle_mm']
hubl=P['hub']['long']; fl=2.6
def hub():
    # flange in the rotor's plane, the sleeve runs to the next hub
    h=cyl(10,hubl).fuse(cyl(14.5,fl)).removeSplitter(); bore=cyl(4.02,hubl+2,-1).cut(Part.makeBox(10,10,hubl+2,V(4-.66,-5,-1))); h=holes(h.cut(bore),16,24.,2.2,-1,fl+2)
    for i in range(16):
        a=math.radians(22.5*i); h=h.cut(Part.makeCone(1.9,1.1,.8,V(12*math.cos(a),12*math.sin(a),0),Z))
    return h
def spider():
    s=ring(g['ro']+1.2,10.05,g['tr']).cut(cyl(14.6,fl+.0))                                  # the flange lies in it, flush
    for i in range(4): s=s.cut(sector(g['ro']+.05,g['ri']-.05,g['segment_arc']+.3,g['tr']+2,-1,90*i))
    return holes(s,12,24.,1.6,-1,g['tr']+2)
seg=lambda i:sector(g['ro'],g['ri'],g['segment_arc'],g['tr'],0,90*i)
disc=holes(ring(DISC/2,P['stator disc']['bore']/2,g['tb']),6,ROD,3.3,-1,g['tb']+2,30)
tooth=lambda i,z:sector(g['ro'],g['ri'],g['tooth_arc'],g['ht'],z,60*i)
def coil(i,z):
    # wound round the tooth with round corners, as wire lies
    t=sector(g['ro'],g['ri'],g['tooth_arc'],1.,z,0); w=max((f for f in t.Faces if abs(f.CenterOfMass.z-z)<1e-6),key=lambda f:f.Area).OuterWire
    a,o=Part.Face(w.makeOffset2D(.42,0)),Part.Face(w.makeOffset2D(4.02,0)); h=V(0,0,g['ch']); c=o.extrude(h).cut(a.extrude(h)); c.rotate(V(0,0,0),Z,60*i); return c
def rim(c):
    for a in (255,285):
        q=math.radians(a); c=c.cut(Part.makeCylinder(1.25,9,V((DISC/2+1)*math.cos(q),(DISC/2+1)*math.sin(q),5),V(-math.cos(q),-math.sin(q),0)))
    return c
def cap(front):
    c=cyl(DISC/2,10)
    if front:
        c=c.fuse(cyl(15,2,-2)).removeSplitter().cut(cyl(11.01,7.02,2.98)).cut(cyl(5.5,16,-3)); c=holes(c,6,ROD,2.5,2,9,30); return rim(holes(c,6,64.,2.5,-.01,9.01,0))
    c=c.cut(cyl(11.03,7.52,-.01)).cut(cyl(6.5,12,-1)); return rim(holes(c,6,ROD,3.3,-1,12,30))
dist=ring(DISC/2,IN,P['distance ring']['long']); btw=ring(DISC/2,IN,4.)
_h=P['distance ring']['long']/2; _q=Part.makeBox(6,8,4,V(DISC/2-4,-4,_h-2)); _q.rotate(V(0,0,0),Z,75); dist=dist.cut(_q)
A=[]; put=lambda n,s,z,rot=0,who='':A.append((n,who,(lambda q:(q.rotate(V(0,0,0),Z,rot),q.translate(V(0,0,z)),q)[2])(s.copy())))
put('front cap',cap(True),0); put('back cap',cap(False),L-10); put('ball bearing',ring(11,4.01,7),3); put('ball bearing',ring(11,4.01,6.98),L-9.99,0,'b'); put('shaft',sh,0); put('wave washer',ring(10.75,7.5,.5),L-3); put('back nut',ring(5,3.02,4.8),L-2.8)
for q in range(6): put('tie rod',cyl(1.5,L-2+4,2,ROD/2*math.cos(math.radians(30+60*q)),ROD/2*math.sin(math.radians(30+60*q))),0,0,str(q))
H,Sp=hub(),spider()
for i,m in enumerate(b['rotors_mid_mm']):
    t=7.5*i; w='%d'%(i+1); z0=m-g['tr']/2
    hh=H.copy()
    last=i==len(b['rotors_mid_mm'])-1
    if last: hh=H.cut(cyl(20,60,P['last hub']['long']))
    put('last hub' if last else 'hub',hh,z0,0,w); put('rotor spider',Sp,z0,t,w)
    for s in range(4): put('rotor segment',seg(s),z0,t,w+str(s))
    f=m-one/2; r=m+one/2-g['tb']
    put('stator disc',disc,f,0,w+'f'); put('stator disc',disc,r,0,w+'r')
    for s in range(6):
        put('stator tooth',tooth(s,0),f+g['tb'],0,w+'f%d'%s); put('stator tooth',tooth(s,0),r-g['ht'],0,w+'r%d'%s); put('coil',coil(s,0),f+g['tb'],0,w+'f%d'%s); put('coil',coil(s,0),r-g['ch'],0,w+'r%d'%s)
    put('distance ring',dist,m-dist.BoundBox.ZLength/2,0,w)
    if i<N-1: put('ring between motors',btw,m+one/2,0,w)
bad=[]
for i,(n,w,s) in enumerate(A):
    for m,x,q in A[i+1:]:
        if s.BoundBox.intersect(q.BoundBox):
            v=s.common(q).Volume
            if v>.05: bad.append((round(v,2),n+w,m+x))
print('coil reaches',round(max(math.hypot(v.X,v.Y) for v in coil(0,0).Vertexes),2),'ring from',DISC/2-2); print('parts',len(A),'valid',all(s.isValid() for _,_,s in A),'OVERLAPS',len(bad)); seen={}
for v,a_,c in sorted(bad,reverse=True): 
    k=(''.join(x for x in a_ if not x.isdigit()),''.join(x for x in c if not x.isdigit())); seen.setdefault(k,[0,v]); seen[k][0]+=1
for k,v in seen.items(): print('   ',k,v)
done=set()
for n,w,s in A:
    if n not in done: done.add(n); s.exportStep(OUT+n.replace(' ','_')+'.step')
Part.makeCompound([s for _,_,s in A]).exportStep(OUT+'whole_block_of_%d.step'%N)
print('written', len(done))
