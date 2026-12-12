"""Experimental CPU mesh preview. No dependency on the legacy drawing engine."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image

from .volume_geometry import rotate_xyz, tube, torus, frustum
from .volume_curved_geometry import icosphere, bezier_tube
from .volume_polygon_geometry import polygon_solid, beveled_polygon_solid
from .volume_region_prism import region_prism
from .volume_boolean_prism import boolean_prism
from .volume_faceted import faceted
from .volume_validation import validate_recipe
from .volume_materials import settings, shade, ShadowMap, samples, base_color, surface_attributes, shade_attributes
from .volume_bevel_normals import rounded_corner_normals, interpolate

CONTRACT = "A7_VOLUMETRIC_V1"
MAX_FRAME_SIZE = 1024
# Preserve the previous maximum working raster (512 * 3). Large native
# frames are supported without silently allocating a 3072px supersampled raster.
MAX_RASTER_EDGE = 1536
DIRECTIONS = {"south": 0, "east": 90, "north": 180, "west": 270}


def sub(a, b):
    return tuple(x-y for x,y in zip(a,b))


def dot(a, b):
    return sum(x*y for x,y in zip(a,b))


def cross(a,b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def vector(v, n):
    if not isinstance(v, list) or len(v)!=n or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
        raise ValueError("Invalid numeric vector")
    return v


def mesh(recipe):
    recipe = validate_recipe(recipe)
    if recipe.get("contract") != CONTRACT:
        raise ValueError("Unsupported volume contract")
    materials = recipe["materials"]
    for name, rgb in materials.items():
        if not name.isidentifier():
            raise ValueError("Invalid material identifier")
        if any(not 0 <= x <= 255 or type(x) is not int for x in vector(rgb,3)):
            raise ValueError("Invalid RGB")
    settings(recipe)
    triangles = []
    ids = set()
    parts = recipe["parts"]
    if not 1 <= len(parts) <= 256:
        raise ValueError("Expected 1..256 parts")
    for part in parts:
        name = part["id"]
        if name in ids or not isinstance(name,str) or not name.isidentifier():
            raise ValueError("Invalid or duplicate part ID")
        ids.add(name)
        mat = part["material"]
        if not mat.isidentifier() or mat not in materials:
            raise ValueError("Unknown material")
        if part["kind"] == "tube":
            points = [vector(p,3) for p in part["points"]]
            if any(abs(v)>20 for p in points for v in p):
                raise ValueError("Tube coordinate outside bounds")
            vertices, faces = tube(points, part["radii"], part.get("sides",12))
            triangles.extend((name,mat,tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] == "booleanPrism":
            vertices,faces=boolean_prism(part["family"],part["program"],part["shapeBoolean"],part["meshResolution"],
                                          part["canvasTransform"],part["canvasOffset"],part["thickness"])
            depth=part.get("depthCenter",0)
            if depth:
                vertices=[(x,y+depth,z) for x,y,z in vertices]
            triangles.extend((name,mat,tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] == "regionPrism":
            vertices, faces = region_prism(part["cellsGrid"],part["canvasTransform"],
                                            part["canvasOffset"],part["thickness"])
            depth=part.get("depthCenter",0)
            if depth:
                vertices=[(x,y+depth,z) for x,y,z in vertices]
            triangles.extend((name,mat,tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] == "polygonSolid":
            if "bevel" in part:
                vertices, faces = beveled_polygon_solid(part["points"], part["thickness"],
                                                        part["bevel"], part.get("offset", 0),
                                                        part.get("bevelSegments", 1))
            else:
                vertices, faces = polygon_solid(part["points"], part["thickness"],
                                                part.get("offset", 0))
            angles = part.get("rotation", [0, 0, 0])
            center = part.get("center", [0, 0, 0])
            vertices = [tuple(c+t for c,t in zip(center,rotate_xyz(v,angles)))
                        for v in vertices]
            triangles.extend((name,mat,tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] == "bezierTube":
            vertices, faces = bezier_tube(part["points"], part["radii"],
                part["resolution"], part["bevelResolution"],
                fill_caps=part.get("fillCaps", True),
                left=part.get("leftHandles"), right=part.get("rightHandles"))
            triangles.extend((name, mat, tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] == "torus":
            vertices, faces = torus(part["majorRadius"], part["minorRadius"],
                                    part.get("majorSegments", 32), part.get("minorSegments", 12))
            center = part["center"]
            angles = part.get("rotation", [0, 0, 0])
            vertices = [tuple(c + t for c, t in zip(center, rotate_xyz(v, angles)))
                        for v in vertices]
            triangles.extend((name, mat, tuple(vertices[i] for i in face)) for face in faces)
            continue
        if part["kind"] in ("cylinder", "frustum"):
            bottom = part["radius"] if part["kind"] == "cylinder" else part["bottomRadius"]
            top = part["radius"] if part["kind"] == "cylinder" else part["topRadius"]
            vertices, faces = frustum(bottom, top, part["height"], part["sides"],
                                      part.get("phase", 0))
            scale = part.get("scale", [1, 1, 1])
            angles = part.get("rotation", [0, 0, 0])
            center = part["center"]
            vertices = [tuple(c + t for c, t in zip(center, rotate_xyz(
                tuple(x * s for x, s in zip(v, scale)), angles))) for v in vertices]
            triangles.extend((name, mat, tuple(vertices[i] for i in face)) for face in faces)
            continue
        center = vector(part["center"],3)
        radii = vector(part["radii"],3)
        if any(r<=0 or r>10 for r in radii) or any(abs(c)>20 for c in center):
            raise ValueError("Invalid part size or position")
        angles=vector(part.get("rotation",[0,0,0]),3)
        def transform(v):
            rotated=rotate_xyz(tuple(v[i]*radii[i] for i in range(3)),angles)
            return tuple(c+t for c,t in zip(center,rotated))
        if part["kind"] == "faceted":
            vertices, faces = faceted(part["rings"])
            vertices = [transform(v) for v in vertices]
            triangles.extend((name, mat, tuple(vertices[i] for i in face)) for face in faces)
        elif part["kind"] == "box":
            vertices=[transform(v) for v in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                                            (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
            faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
            for a,b,c,d in faces:
                triangles.extend([(name,mat,(vertices[a],vertices[b],vertices[c])),
                                  (name,mat,(vertices[a],vertices[c],vertices[d]))])
        elif part["kind"] == "icosphere":
            vertices, faces = icosphere(part["subdivisions"])
            vertices = [transform(v) for v in vertices]
            triangles.extend((name, mat, tuple(vertices[i] for i in face)) for face in faces)
        elif part["kind"] == "ellipsoid":
            def point(i,j):
                t=math.pi*i/12
                p=math.tau*j/24
                return transform((math.sin(t)*math.cos(p),math.sin(t)*math.sin(p),math.cos(t)))
            for i in range(12):
                for j in range(24):
                    a,b,c,d=point(i,j),point(i+1,j),point(i+1,j+1),point(i,j+1)
                    if i<11: triangles.append((name,mat,(a,b,c)))
                    if i>0: triangles.append((name,mat,(a,c,d)))
        else:
            raise ValueError("Unknown primitive")
    return triangles


def render(recipe, triangles, direction, size=144, *, supersample=1, shadow_map=None, return_part_ids=False, capture=None):
    if type(supersample) is not int or supersample not in (1,2,3):
        raise ValueError("Supersample must be 1, 2 or 3")
    if type(size) is not int or not 32<=size<=MAX_FRAME_SIZE:
        raise ValueError(f"Size outside 32..{MAX_FRAME_SIZE}")
    if size*supersample > MAX_RASTER_EDGE:
        raise ValueError(f"Supersampled raster exceeds {MAX_RASTER_EDGE}; reduce supersampling, not native frame size")
    if (return_part_ids or capture is not None) and supersample != 1:
        raise ValueError("Part ID maps require native resolution (supersample=1)")
    output_size=size
    size *= supersample
    camera=recipe["camera"]
    elevation=math.radians(camera["elevation"])
    span=camera["span"]
    if not 0 < elevation < math.pi/2 or not 0 < span <= 40:
        raise ValueError("Invalid orthographic camera")
    target=vector(camera["target"],3)
    az=math.radians(DIRECTIONS[direction])
    right=(math.cos(az),math.sin(az),0)
    toward=(math.sin(az)*math.cos(elevation),-math.cos(az)*math.cos(elevation),math.sin(elevation))
    up=cross(toward,right)
    scale=size/span
    def project(v):
        d=sub(v,target)
        return (size/2+dot(d,right)*scale,size/2-dot(d,up)*scale,dot(d,toward))
    # Greater depth means closer to camera. Rasterize both sides, opaque meshes only.
    depth=[-math.inf]*(size*size)
    pixels=[(0,0,0,0)]*(size*size)
    part_codes = {p['id']: i+1 for i,p in enumerate(recipe['parts'])} if return_part_ids else None
    owners = [0]*(size*size) if return_part_ids else None
    profiles,light,ambient,diffuse,specular,shadows=settings(recipe)
    if shadows and shadow_map is None:
        shadow_map=ShadowMap(triangles,light)
    colors = {name: base_color(rgb, profiles.get(name, {}).get("saturation", 1))
              for name, rgb in recipe["materials"].items()}
    smooth=rounded_corner_normals(recipe,triangles)
    for face_index,(part,mat,verts) in enumerate(triangles):
        corners=smooth.get(face_index)
        n=cross(sub(verts[1],verts[0]),sub(verts[2],verts[0]))
        length=math.sqrt(dot(n,n))
        if length<1e-10: continue
        flip=dot(n,toward)<0
        if flip: n=tuple(-v for v in n)
        n=tuple(v/length for v in n)
        rgb=colors[mat]
        profile=profiles.get(mat,{})
        a,b,c=map(project,verts)
        textured=profile.get("texture","plain")!="plain" and (profile.get("contrast",0)>0 or profile.get("mossCoverage",0)>0)
        relief=profile.get("reliefStrength",0)>0
        constant_attributes=surface_attributes(rgb,profile,(0,0,0),n) if capture is not None else None
        constant=(shade_attributes(constant_attributes,profile,light,toward,ambient,diffuse,specular,1)
                  if capture is not None else shade(rgb,profile,(0,0,0),n,light,toward,ambient,diffuse,specular,1))
        for x,y,u,v,w in samples(a,b,c,size):
            z=u*a[2]+v*b[2]+w*c[2]
            index=y*size+x
            if z>depth[index]:
                depth[index]=z
                if owners is not None:
                    owners[index] = part_codes[part]
                if textured or shadows or relief or corners is not None:
                    point=tuple(u*i+v*j+w*k for i,j,k in zip(*verts)) if textured or shadows or relief else (0,0,0)
                    # Shadow bias stays geometric, independent of shading normals.
                    visibility=shadow_map.visibility(point,n) if shadows else 1
                    shading_normal=interpolate(corners,u,v,w,flip) if corners is not None else n
                    if capture is not None:
                        attributes=surface_attributes(rgb,profile,point,shading_normal)
                        pixels[index]=shade_attributes(attributes,profile,light,toward,ambient,diffuse,specular,visibility)
                    else:
                        pixels[index]=shade(rgb,profile,point,shading_normal,light,toward,ambient,diffuse,specular,visibility)
                else:
                    pixels[index]=constant
                    attributes=constant_attributes
                if capture is not None:
                    pigment, final_normal, modulation = attributes
                    capture.write(index,z,part,mat,pigment,final_normal,modulation,
                                  profile.get("emission",0),right,up,toward)
    image=Image.new("RGBA",(size,size))
    image.putdata(pixels)
    if supersample>1:
        # Premultiplied alpha avoids colored fringes on transparent edges.
        image=image.convert("RGBa").resize((output_size,output_size),Image.Resampling.LANCZOS).convert("RGBA")
    if owners is not None:
        id_image = Image.new('RGB', (size,size))
        id_image.putdata([(code & 255, code >> 8, 0) for code in owners])
        return image, id_image
    return image


def export_obj(recipe, triangles, output):
    """Blender OBJ import: Z up, -Y forward; no rig or shader nodes in V1."""
    obj=["mtllib model.mtl"]
    mtl=[]
    for name,rgb in recipe["materials"].items():
        profile=recipe.get("materialProfiles",{}).get(name,{})
        rgb=base_color(rgb, profile.get("saturation", 1))
        rough=profile.get("roughness",.8)
        metal=profile.get("metallic",0)
        emission=profile.get("emission",0)
        mtl.extend([f"newmtl {name}","Kd "+" ".join(f"{v/255:.6f}" for v in rgb),
                    f"Pr {rough:.6f}",f"Pm {metal:.6f}",
                    "Ke "+" ".join(f"{v/255*emission:.6f}" for v in rgb),""])
    last=None
    index=1
    lookup={}
    for name,mat,verts in triangles:
        if (name,mat)!=last:
            obj.extend([f"o {name}",f"usemtl {mat}"])
            last=(name,mat)
            lookup={}
        indices=[]
        for point in verts:
            key=tuple(round(v,8) for v in point)
            if key not in lookup:
                lookup[key]=index
                obj.append("v "+" ".join(f"{v:.8f}" for v in key))
                index+=1
            indices.append(lookup[key])
        obj.append("f "+" ".join(map(str,indices)))
    (output/"model.obj").write_text("\n".join(obj)+"\n",encoding="utf-8")
    (output/"model.mtl").write_text("\n".join(mtl)+"\n",encoding="utf-8")


def run(recipe, output, size=144, *, supersample=2):
    triangles=mesh(recipe)
    profiles,light,_,_,_,shadows=settings(recipe)
    shadow_map=ShadowMap(triangles,light) if shadows else None
    frames={d:render(recipe,triangles,d,size,supersample=supersample,shadow_map=shadow_map) for d in DIRECTIONS}
    output=Path(output)
    output.mkdir(parents=True,exist_ok=True)
    for name,image in frames.items():
        image.save(output/f"{name}.png")
    export_obj(recipe,triangles,output)
    manifest={"contract":CONTRACT,"triangles":len(triangles),"size":size,
              "supersample":supersample,"shadows":shadows,
              "materialProfiles":profiles,
              "directions":{d:{"file":f"{d}.png","bounds":im.getbbox(),
                               "opaqueHeight":(lambda box: box[3]-box[1] if box else 0)(
                                   im.getchannel("A").point(lambda a: 255 if a>=128 else 0).getbbox())}
                            for d,im in frames.items()},
              "runtimePromotion":False,"artApproved":False}
    (output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recipe",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    parser.add_argument("--size",type=int,default=144)
    parser.add_argument("--supersample",type=int,choices=(1,2,3),default=2)
    args=parser.parse_args()
    print(json.dumps(run(json.loads(args.recipe.read_text(encoding="utf-8")),args.output,args.size,supersample=args.supersample),indent=2))


if __name__=="__main__":
    main()
