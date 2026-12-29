from pathlib import Path
from PIL import Image, UnidentifiedImageError
import math
from django.conf import settings
from django.core.exceptions import ValidationError
IMAGE = {".jpg",".jpeg",".png",".webp"}
VIDEO = {".mp4",".webm",".ogv"}
AUDIO = {".wav",".mp3",".ogg",".m4a",".flac"}
CLOUD = {".xyz",".ply"}
MIME = {".jpg":"image/jpeg",".jpeg":"image/jpeg",".png":"image/png",".webp":"image/webp",".mp4":"video/mp4",".webm":"video/webm",".ogv":"video/ogg",".wav":"audio/wav",".mp3":"audio/mpeg",".ogg":"audio/ogg",".m4a":"audio/mp4",".flac":"audio/flac",".xyz":"text/plain",".ply":"text/plain"}
MAX_POINTS = 100000

def parse_points(stream, suffix):
    # Only ASCII XYZ or ASCII PLY with vertex x/y/z properties; reject binary
    # and unbounded payloads. Ignore optional RGB and nonvertex elements.
    raw = stream.read(min(settings.VISIONLABEL_MAX_FILE, 20*1024*1024)+1)
    if len(raw)>20*1024*1024: raise ValidationError("Point cloud exceeds 20 MiB")
    try: lines=raw.decode("ascii").splitlines()
    except UnicodeDecodeError: raise ValidationError("Point cloud must be ASCII")
    count=None; indices=[0,1,2]
    if suffix == ".ply":
        if not lines or lines[0].strip()!="ply": raise ValidationError("Invalid PLY header")
        props=[]; element=None; ascii_format=False
        for i,line in enumerate(lines[1:1001],1):
            tok=line.split()
            if tok[:2]==["format","ascii"]: ascii_format=True
            if len(tok)==3 and tok[0]=="element":
                element=tok[1]
                if element=="vertex":
                    try: count=int(tok[2])
                    except ValueError: raise ValidationError("Invalid vertex count")
            if tok and tok[0]=="property" and element=="vertex":
                if len(tok)!=3: raise ValidationError("Unsupported vertex property")
                props.append(tok[-1])
            if tok==["end_header"]: break
        else: raise ValidationError("Missing end_header")
        if not ascii_format or count is None or not 0<count<=MAX_POINTS or not all(x in props for x in "xyz"):
            raise ValidationError("Only ASCII PLY with 1–100,000 XYZ vertices")
        indices=[props.index(x) for x in "xyz"]
        lines=lines[i+1:i+1+count]
        if len(lines)!=count: raise ValidationError("Incomplete PLY vertex data")
    result=[]
    for line in lines:
        if suffix==".xyz" and (not line.strip() or line.lstrip().startswith("#")): continue
        try: p=[float(line.split()[i]) for i in indices]
        except (ValueError,IndexError): raise ValidationError("Invalid point coordinates")
        if any(not math.isfinite(x) or abs(x)>1e12 for x in p): raise ValidationError("Invalid point coordinates")
        result.append(p)
        if len(result)>MAX_POINTS: raise ValidationError("Maximum 100,000 points")
    if not result: raise ValidationError("Empty point cloud")
    return result

def inspect_upload(file):
    suffix=Path(file.name).suffix.lower()
    if file.size<=0 or file.size>settings.VISIONLABEL_MAX_FILE: raise ValidationError("File must be 1 byte to 150 MiB")
    width=height=points=0
    if suffix in IMAGE:
        try:
            with Image.open(file) as im:
                width,height=im.size
                if width*height>20_000_000: raise ValidationError("Images limited to 20 megapixels")
                if im.format not in {"JPEG","PNG","WEBP"}: raise ValidationError("Unsupported image contents")
                im.verify()
        except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as ex: raise ValidationError("Invalid image") from ex
        kind="image"
    elif suffix in VIDEO or suffix in AUDIO:
        sig=file.read(24)
        checks={".mp4":sig[4:8]==b"ftyp",".m4a":sig[4:8]==b"ftyp",
            ".webm":sig[:4]==bytes.fromhex("1a45dfa3"),".ogv":sig[:4]==b"OggS",".ogg":sig[:4]==b"OggS",
            ".flac":sig[:4]==b"fLaC",".wav":sig[:4] in (b"RIFF",b"RF64") and sig[8:12]==b"WAVE",
            ".mp3":sig[:3]==b"ID3" or (len(sig)>1 and sig[0]==255 and sig[1]&224==224)}
        if not checks.get(suffix): raise ValidationError("File header does not match its extension")
        kind="video" if suffix in VIDEO else "audio"
    elif suffix in CLOUD: kind="pointcloud"; points=len(parse_points(file,suffix))
    else: raise ValidationError("Unsupported file extension")
    file.seek(0)
    return dict(kind=kind,width=width,height=height,point_count=points)
