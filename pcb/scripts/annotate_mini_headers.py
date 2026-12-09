"""Add deterministic typography and projected callouts to Blender renders."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'renders/mini-headers'
FONT='/System/Library/Fonts/Supplemental/Arial.ttf'
def font(s):return ImageFont.truetype(FONT,s)
def txt(d,p,t,s=28,c='#142238'):d.text(p,t,font=font(s),fill=c)
sheet=Image.new('RGB',(2250,850),'#f4f6f9');d=ImageDraw.Draw(sheet)
txt(d,(45,22),'SimpleFOC Mini v1.0 — soldered male headers',40)
for i,(file,label) in enumerate([('01-component-perspective','Component side'),('02-underside','Underside'),('03-side-profile','Side profile')]):
 im=Image.open(OUT/(file+'.png')).convert('RGB').resize((750,600));sheet.paste(im,(750*i,90));txt(d,(750*i+30,715),label,32)
txt(d,(45,780),'Blender / Cycles • outline and 15 contact centres from verified source geometry • component bodies simplified',26)
sheet.save(OUT/'mini-three-angles.png')
P=json.loads((OUT/'projections.json').read_text())
def annotated(file,title,items,footer):
 im=Image.new('RGB',(1900,1390),'#f4f6f9');d=ImageDraw.Draw(im)
 txt(d,(35,25),title,42)
 im.paste(Image.open(OUT/(file+'.png')).convert('RGB'),(0,105))
 for i,(key,heading,lines) in enumerate(items):
  x,y=P[file][key];y+=105
  # Number is anchored to a world-space model point, not hand-positioned.
  d.ellipse((x-22,y-22,x+22,y+22),fill='#167fa3',outline='white',width=3)
  d.text((x,y),str(i+1),font=font(25),fill='white',anchor='mm')
  yy=150+i*205
  txt(d,(1530,yy),str(i+1)+'. '+heading,28)
  for j,line in enumerate(lines):txt(d,(1530,yy+45+j*36),line,24)
 txt(d,(35,1325),footer,25)
 im.save(OUT/(file+'-annotated.png'))
annotated('04-exploded','How the Mini plugs into the carrier — exploded view',[
 ('control','Control header',['2 rows × 5 male pins','2.54 mm pitch','Female socket below']),
 ('phase','Motor phases',['1 row × 3 male pins','2.54 mm pitch','Opposite control edge']),
 ('power','VIN + GND',['Two separate pins','4.953 mm apart','Individual receptacles']),
 ('female','Carrier sockets',['Soldered to carrier','All contacts aligned','to the Mini footprint']),
 ('carrier','Carrier PCB crop',['Mini inserts vertically','All 15 contacts mate','in one insertion'])],
 'Exact outline/contact centres; connector envelopes and insertion height illustrative pending final mating-part selection.')
annotated('05-seated','Mini installed in the carrier — seated view',[
 ('solder','Soldered on Mini',['Short tails on top','Long male ends below']),
 ('control','Male pin headers',['Plastic spacers below','the Mini PCB']),
 ('female','Female sockets',['Receive male pins','Module is removable']),
 ('power','Power connection',['Separate VIN/GND','pins and receptacles']),
 ('bottom','Carrier soldering',['Socket tails pass','through the carrier','Solder on underside'])],
 'Blender mesh render; carrier shown as a local substrate crop. Component packages and final connector heights are simplified.')
