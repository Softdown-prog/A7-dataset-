"""Static fantasy game projectile sprites with optional fading energy trails."""
import math

from . import drawing_lab as dl
from .drawing_material import tone

SCHEMA = "A7_DRAWING_PROJECTILE_V1"
FIELDS = {"schema","prefix","style","tip","direction","size","color",
          "opacity","glow","trail_length","trail_width","trail_opacity"}
STYLES = ("arrow", "energy")


def parameters(recipe):
    if not isinstance(recipe,dict) or set(recipe)!=FIELDS or recipe["schema"]!=SCHEMA:
        raise ValueError("invalid projectile recipe")
    prefix=recipe["prefix"]
    if not isinstance(prefix,str) or not dl.ID.fullmatch(prefix) or len(prefix)>40:
        raise ValueError("invalid projectile prefix")
    if recipe["style"] not in STYLES:
        raise ValueError("unknown projectile style")
    dl.pair(recipe["tip"])
    dx,dy=dl.pair(recipe["direction"])
    if math.hypot(dx,dy)<.001:
        raise ValueError("projectile direction must be nonzero")
    length,width=dl.pair(recipe["size"])
    if not 6<=length<=192 or not 2<=width<=64 or width>length:
        raise ValueError("invalid projectile sprite size")
    dl.rgb(recipe["color"])
    for key in ("opacity","glow","trail_opacity"):
        if not 0<=dl.number(recipe[key])<=1:
            raise ValueError("projectile alpha or glow outside 0 to 1")
    if not 0<=dl.number(recipe["trail_length"])<=256 or not .5<=dl.number(recipe["trail_width"])<=64:
        raise ValueError("invalid projectile trail dimensions")
    return recipe


def make_layers(recipe):
    parameters(recipe)
    x,y=recipe["tip"]
    dx,dy=recipe["direction"]
    norm=math.hypot(dx,dy)
    ux,uy=dx/norm,dy/norm
    length,width=recipe["size"]
    color=recipe["color"]
    rgb=dl.rgb(color)
    prefix=recipe["prefix"]
    opacity=recipe["opacity"]
    glow=recipe["glow"]
    layers=[]

    def point(u,v):
        return [round(x+ux*u-uy*v,6),round(y+uy*u+ux*v,6)]

    def shape(name,points,fill,alpha=opacity,**style):
        return {"id":prefix+"_"+name,"kind":"polygon","group":prefix,
                "points":[point(u,v) for u,v in points],"fill":fill,
                "opacity":alpha,"visible":True,**style}

    def gradient(a,b,stops):
        return {"start":point(*a),"end":point(*b),"stops":stops}

    trail=recipe["trail_length"]
    if trail and recipe["trail_opacity"]:
        half=recipe["trail_width"]/2
        left=[]
        right=[]
        for i in range(17):
            t=i/16
            u=-length-trail*(1-t)
            v=half*(.04+.96*t**.75)
            left.append((u,-v))
            right.append((u,v))
        ink=tone(rgb,True,.28*glow)
        layers.append(shape("trail",left+list(reversed(right)),ink,
                            round(opacity*recipe["trail_opacity"],6),
                            gradient=gradient((-length-trail,0),(-length,0),[
                                {"offset":0,"color":color,"alpha":0},
                                {"offset":.4,"color":color,"alpha":.35},
                                {"offset":1,"color":ink,"alpha":1}])))

    h=width/2
    if recipe["style"]=="arrow":
        # Deliberately simplified fantasy icon proportions, not a physical design.
        # One connected silhouette with broad tip and decorative tail.
        outline=[(0,0),(-.28*length,-h),(-.28*length,-.16*h),
                 (-.72*length,-.16*h),(-.92*length,-.75*h),
                 (-length,-.30*h),(-.94*length,0),
                 (-length,.30*h),(-.92*length,.75*h),
                 (-.72*length,.16*h),(-.28*length,.16*h),
                 (-.28*length,h)]
        layers.append(shape("body",outline,color,gradient=gradient((-.5*length,-h),(-.5*length,h),[
            {"offset":0,"color":tone(rgb,False,.38)},
            {"offset":.42,"color":tone(rgb,True,.45)},
            {"offset":1,"color":tone(rgb,False,.28)}])))
    else:
        # Smooth tapered bolt, with a front-biased width profile.
        outline=[]
        for i in range(32):
            t=i/31
            u=-length+length*t
            v=h*math.sin(math.pi*t)**.65*(.35+.65*t)
            outline.append((u,-v))
        for i in range(30,0,-1):
            t=i/31
            outline.append((-length+length*t,h*math.sin(math.pi*t)**.65*(.35+.65*t)))
        bright=tone(rgb,True,.48)
        layers.append(shape("body",outline,color,gradient=gradient((-length,0),(0,0),[
            {"offset":0,"color":color,"alpha":.45},
            {"offset":.55,"color":color,"alpha":1},
            {"offset":.82,"color":bright,"alpha":1},
            {"offset":1,"color":bright,"alpha":.65}])))
    if glow:
        ink=tone(rgb,True,.85)
        core=[(-.84*length,0),(-.45*length,-.12*h),
              (-.16*length,0),(-.45*length,.12*h)]
        layers.append(shape("core",core,ink,round(opacity*glow,6),
                            clips=[{"id":prefix+"_body","mode":"intersect"}],
                            gradient=gradient((-.84*length,0),(-.16*length,0),[
                                {"offset":0,"color":ink,"alpha":0},
                                {"offset":.65,"color":ink,"alpha":1},
                                {"offset":1,"color":ink,"alpha":.8}])))
    return layers


def plan(scene,recipe):
    dl.validate(scene)
    layers=make_layers(recipe)
    dl.validate({**scene,"layers":[*scene["layers"],*layers]})
    return [{"op":"add","layer":layer} for layer in layers]
