# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Antonio Clim

"""Generate the manuscript figures offline as editable SVG and greyscale PNG.

Coordinates, stroke widths and text sizes below are in print points. Each
primitive has a stable name. PNG uses the DejaVu Sans fonts distributed with
Matplotlib. SVG retains real text, requiring the same fonts for exact metrics.
Install the rendering dependencies listed in requirements-figures.txt.
"""
from __future__ import annotations

from functools import lru_cache
import math
import os
from pathlib import Path
import xml.etree.ElementTree as ET

import matplotlib
from PIL import Image, ImageDraw, ImageFont

DPI = 600
PX_W, PX_H = 3056, 1720
UNIT = DPI / 72
WIDTH, HEIGHT = PX_W / UNIT, PX_H / UNIT
DARK, MID, LIGHT, GRID = "#191919", "#484848", "#eeeeee", "#bcbcbc"
WHITE = "#ffffff"
XML = "http://www.w3.org/2000/svg"
ET.register_namespace("", XML)


def n(v):
    return f"{v:.5f}".rstrip("0").rstrip(".")


def xy(x, y):
    return round(x * UNIT), round(y * UNIT)


@lru_cache(None)
def font(size, bold):
    family = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype(
        str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / family),
        round(size * UNIT), layout_engine=ImageFont.Layout.BASIC,
    )


class Drawing:
    def __init__(self, title, explanation):
        self.svg = ET.Element(f"{{{XML}}}svg", {
            "width": f"{n(PX_W * 25.4 / DPI)}mm",
            "height": f"{n(PX_H * 25.4 / DPI)}mm",
            "viewBox": f"0 0 {n(WIDTH)} {n(HEIGHT)}",
            "role": "img", "aria-labelledby": "title desc",
        })
        self.group = self.svg
        self.names = set()
        self.image = Image.new("L", (PX_W, PX_H), WHITE)
        self.draw = ImageDraw.Draw(self.image)
        self.text_boxes = []
        self.elem("title", "title").text = title
        self.elem("desc", "desc").text = explanation
        self.box("paper", 0, 0, WIDTH, HEIGHT, WHITE, WHITE, 0)

    def elem(self, tag, name, **attrs):
        if name in self.names:
            raise ValueError(f"Duplicate identifier {name}")
        self.names.add(name)
        return ET.SubElement(self.group, f"{{{XML}}}{tag}", {
            "id": name, **{k.replace("_", "-"): v for k, v in attrs.items()}
        })

    def section(self, name):
        self.group = self.svg
        self.group = self.elem("g", name)

    def box(self, name, left, top, right, bottom, fill, ink, width=.72):
        self.elem("rect", name, x=n(left), y=n(top), width=n(right-left),
                  height=n(bottom-top), fill=fill, stroke=ink, stroke_width=n(width))
        self.draw.rectangle([xy(left, top), xy(right, bottom)], fill=fill,
                            outline=ink, width=round(width * UNIT))

    def text(self, name, x, y, value, size=8.64, bold=False, ink=DARK,
             align="start", bounds=None):
        f = font(size, bold)
        anchor = {"start": "ls", "end": "rs", "middle": "ms"}[align]
        pos = xy(x, y)
        a,b,c,d = self.draw.textbbox(pos, value, font=f, anchor=anchor)
        x1,y1,x2,y2 = bounds or (0, 0, WIDTH, HEIGHT)
        if not (x1*UNIT <= a < c <= x2*UNIT and y1*UNIT <= b < d <= y2*UNIT):
            raise ValueError(f"Text outside its bounds: {name}, "
                             f"{tuple(round(v/UNIT,1) for v in (a,b,c,d))}")
        for identifier,(l,t,r,k) in self.text_boxes:
            if l<c and r>a and t<d and k>b:
                raise ValueError(f"Overlapping text: {identifier}, {name}")
        self.text_boxes.append((name,(a,b,c,d)))
        self.elem("text", name, x=n(x), y=n(y), fill=ink, text_anchor=align,
                  font_family="DejaVu Sans, sans-serif", font_size=n(size),
                  font_weight="bold" if bold else "normal").text = value
        self.draw.text(pos, value, fill=ink, font=f, anchor=anchor)

    def line(self, name, a, b, ink=DARK, width=.8, dash=None):
        length = math.dist(a,b)
        if not length:
            raise ValueError(f"Empty line {name}")
        attrs = {"stroke_dasharray": " ".join(map(n,dash))} if dash else {}
        self.elem("line", name, x1=n(a[0]), y1=n(a[1]), x2=n(b[0]), y2=n(b[1]),
                  stroke=ink, stroke_width=n(width), **attrs)
        def position(s):
            return xy(*(z+(w-z)*s/length for z,w in zip(a,b)))
        on,off = dash or (length,0.)
        x = 0.
        while x < length:
            self.draw.line([position(x), position(min(x+on,length))],
                           fill=ink, width=round(width*UNIT))
            x += on+off

    def arrow(self, name, x1, x2, y):
        self.line(name+"-stem", (x1,y), (x2-4.2,y), DARK, .96)
        points = [(x2-5.0,y-2.55),(x2,y),(x2-5.0,y+2.55)]
        self.elem("polygon", name+"-head", fill=DARK,
                  points=" ".join(f"{n(a)},{n(b)}" for a,b in points))
        self.draw.polygon([xy(*p) for p in points], fill=DARK)

    def point(self, name, x, y, solid, r=3.25):
        ink, width = DARK, 1.24
        fill = ink if solid else WHITE
        self.elem("circle", name, cx=n(x), cy=n(y), r=n(r),
                  stroke=ink, stroke_width=n(width), fill=fill)
        radius = r + width/2
        self.draw.ellipse([xy(x-radius,y-radius),xy(x+radius,y+radius)],
                          fill=fill, outline=ink, width=round(width*UNIT))

    def save(self, out, stem):
        ET.indent(self.svg, space="  ")
        svg = ET.tostring(self.svg, encoding="utf-8", xml_declaration=True)
        (out/(stem+".svg")).write_bytes(svg + b"\n")
        self.image.save(out/(stem+".png"), dpi=(DPI,DPI), compress_level=9)
        print(f"{stem}: {len(self.text_boxes)} text lines, {PX_W} by {PX_H} pixels")


def support():
    d=Drawing("Linear support with two criteria",
              "A feasible candidate is tested over a specified domain. An exact "
              "global comparison may confirm support. Incompatible restrictions "
              "can exclude support. A search without either proof is inconclusive.")
    d.section("question")
    d.box("question-frame", .6,.6,WIDTH-.6,29.3,DARK,DARK)
    d.text("candidate", WIDTH/2,11.9,
           "Fix the feasible candidate, two criteria and the verification domain.",
           8.88,True,WHITE,"middle")
    d.text("weights", WIDTH/2,23.2,
           "Set all multipliers to zero. Use non-negative weights summing to one.",
           8.88,False,WHITE,"middle")
    left, right, divider, end = 17.,161.,180.,WIDTH-.65
    d.section("column-headings")
    d.text("evidence",left+.2,42.4,"Evidence",9.48,True)
    d.text("conclusion",divider+.2,42.4,"Conclusion",9.48,True)
    data=[
        ("confirmed",47.6,97.8,
         ["At the proposed weights,", "no rival has a lower score", "in the entire domain."],
         ["Linear support confirmed", "Positive weights imply efficiency.",
          "If a weight is zero, check feasible", "ties for dominance."]),
        ("excluded",103.2,153.4,
         ["One or two rivals rule out", "every admissible pair", "of weights."],
         ["Linear support excluded", "This holds on the stated domain",
          "with zero multipliers. Test Pareto", "efficiency separately."]),
        ("unresolved",158.8,HEIGHT-.65,
         ["The search stops without", "proof of either outcome."],
         ["Inconclusive", "Keep the search trace. Check the",
          "scores and weight bounds exactly."]),
    ]
    d.section("branches")
    d.line("common-stem",(4.2,29.3),(4.2,(data[-1][1]+data[-1][2])/2),DARK,.96)
    for name,top,bottom,evidence,outcome in data:
        mid=(top+bottom)/2
        d.section(name)
        d.arrow(name+"-branch",4.2,left-.65,mid)
        d.arrow(name+"-implication",right+.2,divider-.65,mid)
        d.box(name+"-observation",left,top,right,bottom,LIGHT,MID)
        d.box(name+"-verdict",divider,top,end,bottom,WHITE,MID)
        for group,x1,x2,lines,leading in [
                ("test",left,right,evidence,11.2),
                ("result",divider,end,outcome,10.45)]:
            for i,text in enumerate(lines):
                head = group=="result" and i==0
                offset=(i-(len(lines)-1)/2)*leading
                d.text(f"{name}-{group}-{i+1}",x1+8,mid+offset+3,
                       text,8.88 if head else 8.64,head,
                       bounds=(x1+4,top+2,x2-4,bottom-2))
    return d


def price():
    # The ordinary catalogue with G. Bid C fails the capacity screen.
    # Among faster bids, G and B generate the two active obstructions.
    d=Drawing("Adjustment threshold for bid D with bid G",
              "The infimum is unattained for price caps from EUR 15,000 to "
              "below EUR 15,750 and from EUR 16,750 to below EUR 17,250. "
              "The minimum on the cent grid is EUR 750 at a cap of EUR 16,500 "
              "and EUR 750.01 at a cap of EUR 16,750.")
    left,right=32.,WIDTH-18.
    top,bottom=45.,148.
    def x(c):
        return left+(c-14000)*(right-left)/4000
    def y(r):
        return bottom-r*(bottom-top)/1250
    d.section("axes")
    d.text("ordinate",1.3,9.3,"Adjustment per bid (€)",9.24,True)
    d.text("catalogue",WIDTH-1.3,9.3,"Bids A, B, D, E and G",8.88,False,MID,"end")
    d.text("abscissa", (left+right)/2,179.6,
           "Price cap reapplied after adjustment (€)",9.0,True,align="middle")
    caps=(14000,15000,15750,16750,17250,18000)
    for r in (0,750,1250):
        d.line(f"level-{r}", (left,y(r)), (right,y(r)), GRID,.6)
        d.text(f"amount-{r}",left-6,y(r)+3,f"{r:,}",8.64,align="end")
    for c in caps:
        d.line(f"grid-{c}",(x(c),top-4),(x(c),bottom+5),GRID,.48)
        d.text(f"cap-{c}",x(c),bottom+16,f"{c:,}",8.64,align="middle")
    d.section("legend")
    d.line("key-flat",(2,25),(29,25),DARK,1.95)
    d.point("key-closed",15.5,25,True,2.95)
    d.text("attained",36,28.1,"Minimum attained",8.76)
    d.line("key-rising",(171,25),(198,25),MID,1.95,(4.,2.3))
    d.point("key-open",184.5,25,False,2.95)
    d.text("unattained",205,28.1,"Infimum unattained",8.76)
    d.section("threshold")
    for start,stop,r,s in [(14000,15000,0,0),(15000,15750,0,750),
                           (15750,16750,750,750),(16750,17250,750,1250),
                           (17250,18000,1250,1250)]:
        d.line(f"profile-{start}-{stop}", (x(start),y(r)), (x(stop),y(s)),
               DARK if r==s else MID,2.15,None if r==s else (5.0,2.8))
    # Callouts are placed on opposite sides of the common threshold.
    d.section("minimum-in-cents")
    d.box("backdrop-16500",x(16500)-116,48.5,x(16500)-17,71.5,WHITE,WHITE,0)
    d.box("backdrop-16750",x(16750)+15,99,x(16750)+111,126,WHITE,WHITE,0)
    d.line("leader-16500",(x(16500),y(750)),(x(16500)-15,68.8),MID,.95)
    d.line("leader-16750",(x(16750),y(750)),(x(16750)+14,106),MID,.95)
    d.text("case-A-cap",x(16500)-20,56.7,"Cap €16,500",8.64,align="end")
    d.text("case-A-minimum",x(16500)-20,68.6,
           "Minimum €750.00",8.88,True,align="end")
    d.text("case-B-cap",x(16750)+17,110,"Cap €16,750",8.64)
    d.text("case-B-minimum",x(16750)+17,121.9,"Minimum €750.01",8.88,True)
    d.text("cent-grid",WIDTH/2,200.8,
           "Callouts give the minimum on a one-cent price grid.",
           8.64,False,MID,"middle")
    d.section("boundaries")
    for c,r,attained in [(15000,0,False),(15750,750,True),(16500,750,True),
                         (16750,750,False),(17250,1250,True)]:
        d.point(f"cap-marker-{c}",x(c),y(r),attained)
    return d


if __name__=="__main__":
    folder=Path(os.environ.get("PARETO_CERT_FIGURE_DIR", Path(__file__).resolve().parent))
    folder.mkdir(parents=True,exist_ok=True)
    support().save(folder,"Fig1")
    price().save(folder,"Fig2")
