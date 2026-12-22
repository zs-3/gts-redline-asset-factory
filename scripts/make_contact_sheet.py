#!/usr/bin/env python3
"""Create an inspection contact sheet from individual vehicle renders."""
from PIL import Image, ImageOps, ImageDraw
from pathlib import Path
import sys, math

root=Path(sys.argv[1] if len(sys.argv)>1 else "output/realistic-vehicles-v1")
manifest=__import__("json").loads((root/"manifest.json").read_text(encoding="utf-8"))
names=[x["name"] for x in manifest]
thumb_w,thumb_h=520,390
label_h=42
cols=2
rows=math.ceil(len(names)/cols)
sheet=Image.new("RGB",(cols*thumb_w,rows*(thumb_h+label_h)),(34,38,43))
draw=ImageDraw.Draw(sheet)
for i,name in enumerate(names):
    src=root/("preview_"+name+".png")
    im=Image.open(src).convert("RGB")
    im.thumbnail((thumb_w-18,thumb_h-18),Image.Resampling.LANCZOS)
    tile=Image.new("RGB",(thumb_w,thumb_h),(225,228,230))
    tile.paste(im,((thumb_w-im.width)//2,(thumb_h-im.height)//2))
    x=(i%cols)*thumb_w;y=(i//cols)*(thumb_h+label_h)
    sheet.paste(tile,(x,y))
    draw.text((x+16,y+thumb_h+8),name.replace("_"," ").upper(),fill=(245,245,245))
sheet.save(root/"contact_sheet.png",quality=94)
print("Contact sheet created:",root/"contact_sheet.png")
