"""@module mech.custom.freecad.native_runner
Native T-rider prototype for a +Y extrusion slot, travelling along local +Z.
Dimensions/clearances are explicit design knobs, not a standard rated product.
"""


def build(doc, group, p):
    """p supplies W, cw, t, L, clearance, head_width, head_thickness,
    shoe_width, shoe_thickness. Values are FreeCAD expression strings.
    The shoe starts clearance beyond the profile face; its inner head ends
    clearance below the slot lip. The stem connects those two regions.
    """
    def block(name, width, depth, x, y):
        obj=group.newObject('Part::Box',name)
        for key,value in [('Length',width),('Width',depth),('Height',p['L']),
                          ('Placement.Base.x',x),('Placement.Base.y',y)]:
            obj.setExpression(key,str(value))
        return obj
    W,cw,t,c,h,ht,s,st=[p[k] for k in ('W','cw','t','clearance','head_width','head_thickness','shoe_width','shoe_thickness')]
    head_top=f'({W})/2-({t})-({c})'
    head=block('RunnerHead',h,ht,f'-({h})/2',f'({head_top})-({ht})')
    stem=block('RunnerStem',f'({cw})-2*({c})',f'({t})+2*({c})',f'-(({cw})-2*({c}))/2',head_top)
    shoe=block('RunnerShoe',s,st,f'-({s})/2',f'({W})/2+({c})')
    result=group.newObject('Part::MultiFuse','RunnerSolid');result.Shapes=[head,stem,shoe];result.Refine=True
    doc.recompute()
    return result
