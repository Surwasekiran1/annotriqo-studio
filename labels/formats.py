"""Portable conversions. Unsupported annotations are rejected, never silently dropped."""
import io, json, math, zipfile, xml.etree.ElementTree as ET
from pathlib import PurePosixPath, Path
from django.core.exceptions import ValidationError
from .geometry import validate_annotations

FORMATS = ("native","coco","yolo","yolo-seg","voc")

def zip_bytes(files):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items(): z.writestr(n,b)
    return out.getvalue()

def read_zip(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            entries=[x for x in z.infolist() if not x.is_dir()]
            if len(entries)>10000 or sum(x.file_size for x in entries)>30*1024*1024: raise ValueError("archive limit exceeded")
            if any(x.flag_bits&1 for x in entries): raise ValueError("encrypted archive")
            names=[x.filename for x in entries]
            if len(names)!=len(set(names)) or any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n for n in names): raise ValueError("unsafe archive name")
            return {x.filename:z.read(x) for x in entries}
    except (zipfile.BadZipFile,RuntimeError,ValueError) as e: raise ValidationError(f"Invalid ZIP: {e}") from e

def dimensions(asset):
    if asset.kind!="image" or not asset.width or not asset.height: raise ValidationError("External formats require images with known dimensions; use native for other media")
    return asset.width,asset.height

def rect(poly):
    xs=[p[0] for p in poly]; ys=[p[1] for p in poly]
    return [min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)]

def polygon_area(ring):
    return abs(sum(x*y2-x2*y for (x,y),(x2,y2) in zip(ring,ring[1:]+ring[:1])))/2

def mask_bbox(g):
    w,h=g["width"],g["height"]; at=0; xs=[]; ys=[]
    for i,n in enumerate(g["counts"]):
        if i%2 and n:
            first,last=at,at+n-1
            lx,ly=divmod(first,h); rx,ry=divmod(last,h)
            xs.extend([lx,rx]); ys.extend([ly,ry] if lx==rx else [0,h-1])
        at+=n
    return [min(xs),min(ys),max(xs)-min(xs)+1,max(ys)-min(ys)+1]

def export_dataset(assets, classes, fmt):
    assets=list(assets)
    if fmt=="native":
        return json.dumps({"schema":"visionlabel/1","classes":classes,"assets":[{"name":a.name,"kind":a.kind,"width":a.width,"height":a.height,"point_count":a.point_count,"annotations":a.annotations} for a in assets]},indent=2).encode(),"application/json","visionlabel.json"
    if len({Path(a.name).stem for a in assets})!=len(assets) and fmt!="coco": raise ValidationError("Image stems must be unique for YOLO/VOC")
    images=[]; anns=[]; files={}
    for i,a in enumerate(assets,1):
        w,h=dimensions(a)
        images.append({"id":i,"file_name":a.name,"width":w,"height":h})
        lines=[]
        root=ET.Element("annotation"); ET.SubElement(root,"filename").text=a.name
        size=ET.SubElement(root,"size")
        for key,val in (("width",w),("height",h),("depth",3)): ET.SubElement(size,key).text=str(val)
        for obj in a.annotations:
            t=obj["type"]; g=obj["geometry"]; category=classes.index(obj["label"])
            if fmt=="coco":
                an={"id":len(anns)+1,"image_id":i,"category_id":category+1,"iscrowd":0,"segmentation":[]}
                if t=="box":
                    x,y,bw,bh=g; an.update(bbox=[x*w,y*h,bw*w,bh*h],area=bw*bh*w*h)
                elif t=="polygon":
                    rings=[[[x*w,y*h] for x,y in ring] for ring in g]
                    an.update(bbox=rect([p for r in rings for p in r]),segmentation=[[v for p in r for v in p] for r in rings],area=sum(polygon_area(r) for r in rings))
                elif t=="keypoints":
                    points=[[x*w,y*h,v] for x,y,v in g]; visible=[p[:2] for p in points if p[2]]
                    an.update(keypoints=[v for p in points for v in p],num_keypoints=len(visible),bbox=rect(visible) if visible else [0,0,0,0],area=0)
                elif t=="mask":
                    if (g["width"],g["height"])!=(w,h): raise ValidationError("Mask dimensions differ from source")
                    an.update(bbox=mask_bbox(g),segmentation={"size":[h,w],"counts":g["counts"]},area=sum(g["counts"][1::2]),iscrowd=1)
                else: raise ValidationError(f"COCO cannot represent {t}; export native instead")
                anns.append(an)
            elif fmt=="yolo" and t=="box":
                x,y,bw,bh=g
                lines.append(" ".join([str(category)]+[f"{v:.10f}" for v in (x+bw/2,y+bh/2,bw,bh)]))
            elif fmt=="yolo-seg" and t=="polygon" and len(g)==1:
                lines.append(" ".join([str(category)]+[f"{v:.10f}" for p in g[0] for v in p]))
            elif fmt=="voc" and t=="box":
                x,y,bw,bh=g; node=ET.SubElement(root,"object"); ET.SubElement(node,"name").text=obj["label"]
                box=ET.SubElement(node,"bndbox")
                for k,v in zip(("xmin","ymin","xmax","ymax"),(math.floor(x*w+1e-9)+1,math.floor(y*h+1e-9)+1,math.ceil((x+bw)*w-1e-9),math.ceil((y+bh)*h-1e-9))): ET.SubElement(box,k).text=str(v)
            else: raise ValidationError(f"{fmt} cannot represent {t}; export native instead")
        if fmt.startswith("yolo"): files[f"labels/{Path(a.name).stem}.txt"]="\n".join(lines)+("\n" if lines else "")
        elif fmt=="voc": files[f"Annotations/{Path(a.name).stem}.xml"]=ET.tostring(root,encoding="utf-8",xml_declaration=True)
    if fmt=="coco":
        return json.dumps({"images":images,"categories":[{"id":i+1,"name":c} for i,c in enumerate(classes)],"annotations":anns},indent=2).encode(),"application/json","coco.json"
    if fmt.startswith("yolo"):
        files["classes.txt"]="\n".join(classes)+"\n"
        files["data.yaml"]="path: .\ntrain: images\nval: images\nnames: "+json.dumps(classes,ensure_ascii=False)+"\n"
    return zip_bytes(files),"application/zip",fmt+".zip"

def import_dataset(raw, assets, classes, fmt):
    lookup={a.name:a for a in assets}; result={}
    def asset(name):
        if name not in lookup: raise ValidationError(f"Upload the matching asset first: {name}")
        return lookup[name]
    def place(a,items):
        if a.pk in result: raise ValidationError(f"Duplicate record for {a.name}")
        validate_annotations(items,a.kind,classes,a.point_count)
        for item in items:
            if item["type"]=="mask" and (item["geometry"]["width"],item["geometry"]["height"])!=(a.width,a.height): raise ValidationError("Mask dimensions differ from source")
        result[a.pk]=items
    try:
        if fmt=="native":
            doc=json.loads(raw)
            if doc["schema"]!="visionlabel/1" or doc["classes"]!=classes: raise ValidationError("Native schema/classes mismatch")
            for rec in doc["assets"]:
                a=asset(rec["name"])
                if rec["kind"]!=a.kind or (rec["width"],rec["height"],rec["point_count"])!=(a.width,a.height,a.point_count): raise ValidationError("Media metadata mismatch")
                place(a,rec["annotations"])
        elif fmt=="coco":
            doc=json.loads(raw)
            cats={c["id"]:c["name"] for c in doc["categories"]}
            if not set(cats.values())<=set(classes): raise ValidationError("COCO classes must exist in project")
            im={}
            for item in doc["images"]:
                a=asset(PurePosixPath(item["file_name"]).name); w,h=dimensions(a)
                if (w,h)!=(item["width"],item["height"]) or item["id"] in im: raise ValidationError("COCO dimensions or ID mismatch")
                im[item["id"]]=(a,[])
            for an in doc["annotations"]:
                a,items=im[an["image_id"]]; w,h=dimensions(a); label=cats[an["category_id"]]
                seg=an.get("segmentation")
                if an.get("keypoints"):
                    flat=an["keypoints"]
                    if len(flat)%3: raise ValidationError("Incomplete keypoint")
                    if seg: raise ValidationError("Combined keypoints/segmentation require native conversion")
                    t="keypoints"; g=[[flat[i]/w,flat[i+1]/h,flat[i+2]] for i in range(0,len(flat),3)]
                elif isinstance(seg,dict):
                    if seg.get("size")!=[h,w] or not isinstance(seg.get("counts"),list): raise ValidationError("Only uncompressed COCO RLE masks are supported")
                    t="mask"; g={"width":w,"height":h,"counts":seg["counts"]}
                elif seg:
                    if any(len(r)%2 for r in seg): raise ValidationError("Incomplete polygon")
                    t="polygon"; g=[[[r[i]/w,r[i+1]/h] for i in range(0,len(r),2)] for r in seg]
                else:
                    t="box"; x,y,bw,bh=an["bbox"]; g=[x/w,y/h,bw/w,bh/h]
                items.append({"type":t,"label":label,"geometry":g})
            for a,items in im.values(): place(a,items)
        elif fmt.startswith("yolo"):
            files=read_zip(raw)
            listed=files.get("classes.txt",b"").decode().splitlines()
            if listed!=classes: raise ValidationError("classes.txt must match the project's ordered classes")
            stems={}
            for a in assets:
                if Path(a.name).stem in stems: raise ValidationError("Duplicate image stems")
                stems[Path(a.name).stem]=a
            for n,b in files.items():
                if not n.endswith(".txt") or n=="classes.txt": continue
                a=stems[PurePosixPath(n).stem]; dimensions(a); items=[]
                for line in b.decode().splitlines():
                    if not line.strip(): continue
                    parts=line.split(); c=int(parts[0]); vals=list(map(float,parts[1:]))
                    if not 0<=c<len(classes): raise ValidationError("Unknown YOLO class")
                    if fmt=="yolo" and len(vals)==4:
                        x,y,w,h=vals; t="box"; g=[max(0,x-w/2) if x-w/2>-1e-9 else x-w/2,max(0,y-h/2) if y-h/2>-1e-9 else y-h/2,w,h]
                    elif fmt=="yolo-seg" and len(vals)>=6 and len(vals)%2==0: t="polygon"; g=[[vals[i:i+2] for i in range(0,len(vals),2)]]
                    else: raise ValidationError("Wrong YOLO row format")
                    items.append({"type":t,"label":classes[c],"geometry":g})
                place(a,items)
        elif fmt=="voc":
            for n,b in read_zip(raw).items():
                if not n.lower().endswith(".xml"): continue
                if b"<!DOCTYPE" in b.upper() or b"<!ENTITY" in b.upper(): raise ValidationError("XML declarations with DTD/entities are prohibited")
                root=ET.fromstring(b); a=asset(root.findtext("filename")); w,h=dimensions(a)
                if (int(root.findtext("size/width")),int(root.findtext("size/height")))!=(w,h): raise ValidationError("VOC size mismatch")
                items=[]
                for ob in root.findall("object"):
                    x1,y1,x2,y2=[int(ob.findtext("bndbox/"+x)) for x in ("xmin","ymin","xmax","ymax")]
                    items.append({"type":"box","label":ob.findtext("name"),"geometry":[(x1-1)/w,(y1-1)/h,(x2-x1+1)/w,(y2-y1+1)/h]})
                place(a,items)
        else: raise ValidationError("Unknown format")
    except (KeyError,TypeError,ValueError,AttributeError,IndexError,ET.ParseError,UnicodeError,OverflowError) as e: raise ValidationError(f"Malformed dataset: {e}") from e
    if not result: raise ValidationError("No matching annotations in import")
    return result
