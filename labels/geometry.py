import math
from django.core.exceptions import ValidationError

def number(v,lo=0,hi=1):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and lo<=v<=hi

def point(p):
    return isinstance(p,list) and len(p)==2 and all(number(v) for v in p)

def bbox(b):
    return isinstance(b,list) and len(b)==4 and all(number(v) for v in b) and b[2]>0 and b[3]>0 and b[0]+b[2]<=1.000000001 and b[1]+b[3]<=1.000000001

def validate_annotations(items,kind,classes,point_count=0):
    if not isinstance(items,list) or len(items)>10000: raise ValidationError("Expected at most 10,000 annotations")
    for i,a in enumerate(items):
        try:
            if not isinstance(a,dict) or a.get("label") not in classes: raise ValueError("unknown class")
            t=a.get("type"); g=a.get("geometry")
            if t=="tag":
                if g!={}: raise ValueError("tag must have empty geometry")
            elif t=="box" and kind in {"image","video"}:
                if not bbox(g): raise ValueError("invalid box")
            elif t=="polygon" and kind in {"image","video"}:
                if not isinstance(g,list) or not g or any(not isinstance(r,list) or len(r)<3 or len(r)>10000 or not all(point(p) for p in r) for r in g): raise ValueError("invalid polygon")
            elif t=="keypoints" and kind in {"image","video"}:
                if not isinstance(g,list) or not g or len(g)>1000 or not all(isinstance(p,list) and len(p)==3 and point(p[:2]) and type(p[2]) is int and p[2] in (0,1,2) for p in g): raise ValueError("invalid keypoints")
            elif t=="mask" and kind=="image":
                if not isinstance(g,dict): raise ValueError("invalid mask")
                w,h=g.get("width"),g.get("height"); runs=g.get("counts")
                if type(w) is not int or type(h) is not int or w<1 or h<1 or w*h>20_000_000 or not isinstance(runs,list) or not runs or any(type(n) is not int or n<0 for n in runs) or sum(runs)!=w*h: raise ValueError("invalid RLE mask")
                if sum(runs[1::2])==0: raise ValueError("empty mask")
            elif t=="track" and kind=="video":
                if not isinstance(g,dict) or not isinstance(g.get("id"),str) or not 1<=len(g["id"])<=100 or not isinstance(g.get("frames"),list) or not g["frames"]: raise ValueError("invalid track")
                times=[]
                for f in g["frames"]:
                    if not isinstance(f,dict) or not number(f.get("time"),0,864000) or not bbox(f.get("box")): raise ValueError("invalid track keyframe")
                    times.append(f["time"])
                if times!=sorted(set(times)): raise ValueError("track times must be unique and increasing")
            elif t=="segment" and kind=="audio":
                if not isinstance(g,list) or len(g)!=2 or not all(number(v,0,864000) for v in g) or g[0]>=g[1]: raise ValueError("invalid audio interval")
            elif t=="points3d" and kind=="pointcloud":
                if not isinstance(g,list) or not g or len(g)!=len(set(g)) or any(type(n) is not int or not 0<=n<point_count for n in g): raise ValueError("invalid point indices")
            else: raise ValueError("tool not supported for this media")
            if kind=="video" and t in {"box","polygon","keypoints"} and not number(a.get("time"),0,864000): raise ValueError("video shape needs timestamp")
            if t=="track" and sum(1 for q in items if isinstance(q,dict) and q.get("type")=="track" and isinstance(q.get("geometry"),dict) and q["geometry"].get("id")==g["id"])>1: raise ValueError("duplicate track ID")
        except (TypeError,ValueError,KeyError) as ex:
            raise ValidationError(f"Annotation {i+1}: {ex}") from ex
    return items

def qc(items):
    import json
    seen=set(); warnings=[]
    for i,a in enumerate(items):
        k=json.dumps(a,sort_keys=True)
        if k in seen: warnings.append(f"Duplicate annotation #{i+1}")
        seen.add(k)
        if a["type"]=="box" and a["geometry"][2]*a["geometry"][3]<0.0001: warnings.append(f"Very small box #{i+1}")
    if not items: warnings.append("No annotations; confirm an intentional negative sample")
    return warnings
