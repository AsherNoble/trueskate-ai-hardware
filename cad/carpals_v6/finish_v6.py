"""The final native edge finishes, after the contour changes."""
import math
import build_v6 as B
import root_blends_v6 as R
import refine_v6 as V

def middle_front():
 V.fillet(R.roots('middle','front'),'v6_middle_front_blend_r',.8,'v6 Middle palm to knuckle blend')



def remove_old_finishes():
 names=[f.name for f in sorted(B.root().features.filletFeatures,key=lambda f:f.timelineObject.index,reverse=True) if f.name.endswith('integrated root') or f.name in ['Thumb cavity mouth lead-in','Thumb shoulder transition','Palm crown perimeter edge finish','Secondary knuckle shoulder finish']]
 for n in names:B.root().features.filletFeatures.itemByName(n).deleteMe()

def middle_back():
 V.fillet(R.roots('middle','back'),'v6_middle_back_blend_r',1.2,'v6 Middle dorsal root blend')
