"""Joint-derived pinky end relief; preserves the approved ledge planes.

The upper end is parallel to the measured outer clevis side, offset by the
existing perimeter stock. Its lower return meets the original palm side with
that stock as clearance. No replacement corner coordinates are selected.
"""
import build_v7 as V
B=V.B

def setup():
 for n,v in [('palm_side_stock',1.2),('pinky_end_tool_span',60)]:B.param(n,v)
 B.des().userParameters.itemByName('palm_side_stock').expression='palm_edge_bevel'
 expressions={
  'pinky_end_side_x':'-cheek_r-palm_side_stock',
  'pinky_end_heel_w':'cheek_bottom',
  'pinky_end_return_w':'cheek_bottom-(abs(cheek_bottom)-clearance_r)',
  'palm_right_side_slope':'(outline_02_x-outline_01_x)/(outline_02_z-outline_01_z)',
 }
 for n,e in expressions.items():B.param(n,0,'' if n.endswith('slope') else 'mm').expression=e
 x,y,z=['pinky_rot_'+a for a in 'xyz'];s='palm_right_side_slope'
 for n,e in {
  'pinky_stock_ax':'cos(%s)*cos(%s)+%s*sin(%s)'%(z,y,s,y),
  'pinky_stock_aw':'cos(%s)*sin(%s)*sin(%s)-sin(%s)*cos(%s)-%s*cos(%s)*sin(%s)'%(z,y,x,z,x,s,y,x),
  'pinky_stock_at':'cos(%s)*sin(%s)*cos(%s)+sin(%s)*sin(%s)-%s*cos(%s)*cos(%s)'%(z,y,x,z,x,s,y,x),
 }.items():B.param(n,0,'').expression=e
 B.param('pinky_stock_b',0).expression='outline_01_x-palm_right_side_slope*outline_01_z-pinky_axis_x+palm_right_side_slope*pinky_axis_z'


def return_x(t):return '(pinky_stock_b-pinky_stock_aw*pinky_end_return_w-pinky_stock_at*('+t+'))/pinky_stock_ax-palm_side_stock'


def profile(name,position,coords):
 s,m,_=V.sketch_plane(name,'xz',position);V.polygon(s,[tuple('(%0.12g)*(%s)+(%0.12g)*(%s)'%(row[0],x,row[1],y) for row in m) for x,y in coords]);return s


def build():
 setup();span='pinky_end_tool_span';upper=[('-'+span,'-'+span),('pinky_end_side_x','-'+span),('pinky_end_side_x',span),('-'+span,span)]
 tool=V.prism('Pinky joint side envelope','xz','pinky_end_heel_w',upper,'-(pinky_end_tool_span-pinky_end_heel_w)')
 low=[('-'+span,'-'+span),(return_x('-'+span),'-'+span),(return_x(span),span),('-'+span,span)]
 a=profile('Pinky relief heel section','pinky_end_heel_w',upper);b=profile('Pinky relief return to palm','pinky_end_return_w',low);q=B.root().features.loftFeatures.createInput(B.NEW);q.loftSections.add(a.profiles.item(0));q.loftSections.add(b.profiles.item(0));q.isSolid=True;f=B.root().features.loftFeatures.add(q);f.name='Pinky end return between constrained sections';B.combine(tool,[f.bodies.item(0)],B.JOIN,'Unite joint-derived end relief');B.place('pinky',[tool]);B.combine(B.root().bRepBodies.itemByName('Palm'),[tool],B.CUT,'Trim palm to pinky side envelope');V.health()
