"use strict";
const $=id=>document.getElementById(id), data=JSON.parse($("job-data").textContent);
const editable=data.editable, label=$("label"), tool=$("tool"), canvas=$("canvas"), pc=$("point-canvas");
const ctx=canvas?.getContext("2d"), pctx=pc?.getContext("2d"), image=$("source-image"), video=$("source-video"), audio=$("source-audio");
const csrf=document.querySelector("#csrf-form input").value;
let items=data.annotations, revision=data.revision, dirty=false, selected=-1, saving=false;
let undo=[], redo=[], draft=[], start=null, current=null, brush=null, painting=false;
const engine=window.AnnotriqoEngine;
let manipulation=null, preview=null, pan=null, zoom=100;
const maskCache=new WeakMap();
let points=[], projected=[], pointDraft=new Set(), cloudCenter=[0,0,0], cloudScale=1;
const colors=["#4ed5b2","#f6bd60","#84a9ff","#f284c4","#c2ed74","#ff8c82","#caa4ff"];
const color=l=>colors[Math.max(0,data.classes.indexOf(l))%colors.length];
const tools={image:[["box","Box"],["select","Select / edit"],["polygon","Polygon"],["keypoints","Keypoints"],["mask","Brush mask"]],video:[["track","Box track"],["select","Select / edit"],["box","Box at timestamp"],["polygon","Polygon at timestamp"],["keypoints","Keypoints at timestamp"]],audio:[["segment","Audio interval"]],pointcloud:[["points3d","Point selection"]]};
for(const [value,title] of tools[data.kind]) tool.add(new Option(title,value));
const clone=v=>structuredClone(v);
const status=(s)=>{$("save-status").textContent=s;};
function checkpoint(){undo.push(clone(items)); if(undo.length>30)undo.shift(); redo=[]; dirty=true;}
function cancel(){manipulation=preview=null;draft=[];start=current=null;painting=false;brush=null;pointDraft.clear();draw();}
function refresh(){renderList();draw();$("undo").disabled=!editable||!undo.length;$("redo").disabled=!editable||!redo.length;}
function add(a){if(!editable)return;checkpoint();items.push(a);selected=items.length-1;cancel();refresh();status("Unsaved changes");}
function restore(from,to){if(!editable||!from.length)return;to.push(clone(items));items=from.pop();selected=-1;dirty=true;cancel();refresh();status("Unsaved changes");}
$("undo").onclick=()=>restore(undo,redo);$("redo").onclick=()=>restore(redo,undo);
$("clear-draft").onclick=cancel;
function typeHint(){
 const t=tool.value;
 const hints={select:"Click an object to select it. Drag its interior to move it, or drag a square handle to resize or edit a vertex.",box:"Drag a rectangle. Select an existing label to inspect or relabel it.",polygon:"Click vertices around the object, then Finish shape. Cancel draft to start over.",keypoints:"Click keypoints in the required order; then Finish shape. Visible points are stored as v=2.",mask:"Paint a silhouette; use Eraser to correct it, then Finish shape. Select a mask and choose Edit mask to resume.",track:"Pause video, enter a track ID, and drag a box. Seek to other timestamps and draw the same track ID. Linear interpolation previews between keyframes.",segment:"Choose start/end times or use the audio playback position. Finish shape saves the interval.",points3d:"Rotate the view, then click points or drag a selection rectangle. Finish shape assigns selected point indices. Click a selected point again to remove it."};
 $("tool-hint").textContent=hints[t]||"";
 $("options").hidden=!["track","mask"].includes(t);$("track-options").hidden=t!=="track";$("brush-options").hidden=t!=="mask";$("eraser-options").hidden=t!=="mask";
 $("finish").disabled=!editable||["box","track","select"].includes(t);
 cancel();
}
tool.onchange=typeHint;
function mediaTime(){return video?Math.round(video.currentTime*1000)/1000:0;}
function shape(type,geometry){const a={type,label:label.value,geometry};if(video&&["box","polygon","keypoints"].includes(type))a.time=mediaTime();return a;}
function pos(e,el=canvas){const r=el.getBoundingClientRect();return [Math.max(0,Math.min(1,(e.clientX-r.left)/r.width)),Math.max(0,Math.min(1,(e.clientY-r.top)/r.height))];}
function box(a,b){return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1])];}
const viewport=canvas?.closest(".canvas-viewport");
function setZoom(value){
 if(!viewport)return;
 zoom=Math.max(100,Math.min(400,value));canvas.parentElement.style.width=zoom+"%";
 $("zoom-level").textContent=zoom+"%";
 if(zoom===100){viewport.scrollLeft=0;viewport.scrollTop=0;}
}
if(viewport){
 $("zoom-in").onclick=()=>setZoom(zoom+25);$("zoom-out").onclick=()=>setZoom(zoom-25);
 $("fit-view").onclick=()=>setZoom(100);
 $("pan-view").onclick=()=>{cancel();const on=$("pan-view").getAttribute("aria-pressed")!=="true";$("pan-view").setAttribute("aria-pressed",String(on));viewport.classList.toggle("panning",on);};
 $("show-labels").onchange=draw;
}
function resizeCanvas(){
 if(!canvas)return;
 const w=image?.naturalWidth||video?.videoWidth||0,h=image?.naturalHeight||video?.videoHeight||0;
 if(!w||!h)return;
 const scale=Math.min(1,1400/w,1000/h);
 canvas.width=Math.max(1,Math.round(w*scale));canvas.height=Math.max(1,Math.round(h*scale));
 if(video)canvas.parentElement.style.aspectRatio=w+"/"+h;
 draw();
}
if(image){image.addEventListener("load",resizeCanvas);if(image.complete)resizeCanvas();}
if(video){
 video.addEventListener("loadedmetadata",resizeCanvas);
 for(const ev of ["seeked","loadeddata","timeupdate","pause","play"])video.addEventListener(ev,draw);
 $("frame-back").onclick=()=>{video.pause();video.currentTime=Math.max(0,video.currentTime-.1)};
 $("frame-next").onclick=()=>{video.pause();video.currentTime=Math.min(video.duration||1e9,video.currentTime+.1)};
}
if(audio){$("mark-start").onclick=()=>{$("start-time").value=audio.currentTime.toFixed(3)};$("mark-end").onclick=()=>{$("end-time").value=audio.currentTime.toFixed(3)};}
function decodedMask(g){
 if(maskCache.has(g))return maskCache.get(g);
 const c=document.createElement("canvas");c.width=g.width;c.height=g.height;
 const cx=c.getContext("2d"), pix=cx.createImageData(c.width,c.height);
 let at=0;g.counts.forEach((n,i)=>{if(i%2){for(let j=at;j<at+n;j++){const x=Math.floor(j/g.height),y=j%g.height,idx=(y*g.width+x)*4;pix.data[idx]=78;pix.data[idx+1]=213;pix.data[idx+2]=178;pix.data[idx+3]=255;}}at+=n;});
 cx.putImageData(pix,0,0);maskCache.set(g,c);return c;
}
function brushCanvas(){
 if(!brush){brush=document.createElement("canvas");brush.width=data.width;brush.height=data.height;brush.editIndex=-1;}
 return brush;
}
function paint(a,b){
 const c=brushCanvas(),cx=c.getContext("2d"), r=Number($("brush-size").value)*c.width/Math.max(1,canvas.width);
 cx.globalCompositeOperation=$("eraser").checked?"destination-out":"source-over";
 cx.strokeStyle=cx.fillStyle="#4ed5b2";cx.lineCap="round";cx.lineJoin="round";cx.lineWidth=r;
 if(a[0]===b[0]&&a[1]===b[1]){cx.beginPath();cx.arc(a[0]*c.width,a[1]*c.height,r/2,0,2*Math.PI);cx.fill();}
 else {cx.beginPath();cx.moveTo(a[0]*c.width,a[1]*c.height);cx.lineTo(b[0]*c.width,b[1]*c.height);cx.stroke();}
 draw();
}
function encodeMask(c){
 const px=c.getContext("2d").getImageData(0,0,c.width,c.height).data,counts=[];let prev=0,n=0,nonzero=0;
 for(let x=0;x<c.width;x++)for(let y=0;y<c.height;y++){const v=px[(y*c.width+x)*4+3]>127?1:0;nonzero+=v;if(v===prev)n++;else{counts.push(n);prev=v;n=1;}}
 counts.push(n);return nonzero?{width:c.width,height:c.height,counts}:null;
}
function drawBox(b,l,active=false){const w=canvas.width,h=canvas.height;ctx.strokeStyle=color(l);ctx.lineWidth=active?4:2;ctx.fillStyle=color(l)+"24";ctx.fillRect(b[0]*w,b[1]*h,b[2]*w,b[3]*h);ctx.strokeRect(b[0]*w,b[1]*h,b[2]*w,b[3]*h);ctx.font="bold 14px system-ui";ctx.fillStyle=color(l);if($("show-labels").checked)ctx.fillText(l,b[0]*w+3,Math.max(15,b[1]*h-4));}
function drawLine(r,l,closed=false){if(!r.length)return;const w=canvas.width,h=canvas.height;ctx.beginPath();ctx.moveTo(r[0][0]*w,r[0][1]*h);for(const p of r.slice(1))ctx.lineTo(p[0]*w,p[1]*h);if(closed){ctx.closePath();ctx.fillStyle=color(l)+"30";ctx.fill();}ctx.strokeStyle=color(l);ctx.lineWidth=2;ctx.stroke();for(const p of r){ctx.fillStyle=color(l);ctx.beginPath();ctx.arc(p[0]*w,p[1]*h,4,0,2*Math.PI);ctx.fill();}}
function trackAt(frames,time){
 if(time<frames[0].time||time>frames[frames.length-1].time){const match=frames.find(f=>Math.abs(f.time-time)<.055);return match?.box;}
 for(let i=0;i<frames.length;i++){if(Math.abs(frames[i].time-time)<.001)return frames[i].box;if(i&&time<frames[i].time){let a=frames[i-1],b=frames[i],r=(time-a.time)/(b.time-a.time);return a.box.map((v,j)=>v+(b.box[j]-v)*r);}}
 return frames.at(-1).box;
}
function visible(a){return !video||a.time===undefined||Math.abs(a.time-mediaTime())<=.055;}
function drawHandles(a){
 if(!a||!visible(a))return;
 ctx.fillStyle="#ffffff";ctx.strokeStyle="#152133";ctx.lineWidth=1.4;
 for(const p of engine.vertices(a)){const x=p[0]*canvas.width,y=p[1]*canvas.height;ctx.fillRect(x-4,y-4,8,8);ctx.strokeRect(x-4,y-4,8,8);}
}
function draw(){
 if(pc){drawCloud();return;}
 if(!canvas||!canvas.width)return;
 ctx.clearRect(0,0,canvas.width,canvas.height);
 if(image?.complete&&image.naturalWidth)ctx.drawImage(image,0,0,canvas.width,canvas.height);
 if(video&&video.readyState>=2){ctx.drawImage(video,0,0,canvas.width,canvas.height);$("frame-time").textContent=mediaTime().toFixed(3)+" s";}
 for(const [i,original] of items.entries()){
   const a=i===selected&&preview?preview:original;
   if(!visible(a))continue;
   const g=a.geometry;
   if(a.type==="box")drawBox(g,a.label,i===selected);
   if(a.type==="track"){const b=trackAt(g.frames,mediaTime());if(b)drawBox(b,a.label+" #"+g.id,i===selected);}
   if(a.type==="polygon")for(const r of g)drawLine(r,a.label,true);
   if(a.type==="keypoints"){for(const [j,p] of g.entries()){if(!p[2])continue;ctx.fillStyle=color(a.label);ctx.beginPath();ctx.arc(p[0]*canvas.width,p[1]*canvas.height,5,0,Math.PI*2);ctx.fill();ctx.font="14px system-ui";ctx.fillText(String(j+1),p[0]*canvas.width+7,p[1]*canvas.height-5);}}
   if(a.type==="mask"&&brush?.editIndex!==i){ctx.globalAlpha=i===selected?.6:.35;ctx.drawImage(decodedMask(g),0,0,canvas.width,canvas.height);ctx.globalAlpha=1;}
 }
 if(tool.value==="select"&&selected>=0)drawHandles(preview||items[selected]);
 if(start&&current&&["box","track"].includes(tool.value))drawBox(box(start,current),label.value,true);
 if(draft.length)drawLine(draft,label.value);
 if(brush){ctx.globalAlpha=.55;ctx.drawImage(brush,0,0,canvas.width,canvas.height);ctx.globalAlpha=1;}
}
if(canvas){
 canvas.addEventListener("pointerdown",e=>{
  if(e.button!==0)return;
  if(viewport&&$("pan-view").getAttribute("aria-pressed")==="true"){pan={x:e.clientX,y:e.clientY,l:viewport.scrollLeft,t:viewport.scrollTop};canvas.setPointerCapture(e.pointerId);return;}
  if(!editable)return;const p=pos(e);if(video&&!video.paused)video.pause();const t=tool.value;
  if(t==="select"){
   const r=canvas.getBoundingClientRect(),tx=9/r.width,ty=9/r.height;
   let h=selected>=0&&visible(items[selected])?engine.handle(items[selected],p,tx,ty):null;
   if(!h){selected=-1;for(let i=items.length-1;i>=0;i--)if(visible(items[i])&&engine.hit(items[i],p,tx,ty)){selected=i;break;}}
   if(selected>=0){const a=items[selected];h=engine.handle(a,p,tx,ty);manipulation={start:p,original:clone(a),handle:h};canvas.setPointerCapture(e.pointerId);}
   refresh();return;
  }
  if(t==="polygon"||t==="keypoints"){draft.push(p);draw();return;}
  canvas.setPointerCapture(e.pointerId);start=current=p;
  if(t==="mask"){painting=true;paint(p,p);}draw();
 });
 canvas.addEventListener("pointermove",e=>{
  if(pan){viewport.scrollLeft=pan.l+pan.x-e.clientX;viewport.scrollTop=pan.t+pan.y-e.clientY;return;}
  if(manipulation){const p=pos(e),m=manipulation;preview=m.handle?engine.reshape(m.original,m.handle,p,Math.min(.05,3/canvas.width),Math.min(.05,3/canvas.height)):engine.translate(m.original,p[0]-m.start[0],p[1]-m.start[1]);draw();return;}
  if(!start||!editable)return;let p=pos(e);if(painting)paint(current,p);current=p;draw();});
 canvas.addEventListener("pointerup",e=>{
  if(pan){pan=null;return;}
  if(manipulation){if(preview&&JSON.stringify(preview)!==JSON.stringify(manipulation.original)){checkpoint();items[selected]=preview;status("Unsaved geometry edits");}manipulation=preview=null;refresh();return;}
  if(!start||!editable)return;const b=box(start,pos(e)),t=tool.value;painting=false;start=current=null;
  if(b[2]*canvas.width>3&&b[3]*canvas.height>3){
    if(t==="box")add(shape("box",b));
    if(t==="track"){
      const id=$("track-id").value.trim();if(!id){status("Enter track ID");return;}
      const i=items.findIndex(a=>a.type==="track"&&a.geometry.id===id);
      if(i<0)add(shape("track",{id,frames:[{time:mediaTime(),box:b}]}));
      else {if(items[i].label!==label.value){status("Track ID already belongs to another class");draw();return;}
       checkpoint();const f=items[i].geometry.frames;const tm=mediaTime();items[i].geometry.frames=f.filter(k=>k.time!==tm).concat([{time:tm,box:b}]).sort((a,b)=>a.time-b.time);selected=i;refresh();status("Unsaved track keyframe");}
    }
  }draw();
 });
 canvas.addEventListener("pointercancel",()=>{painting=false;start=current=null;manipulation=preview=pan=null;draw();});
}
function drawCloud(){
 if(!points.length){pctx.fillStyle="#9cabc0";pctx.fillText("Loading points…",20,25);return;}
 const w=pc.width,h=pc.height,rx=Number($("rot-x").value)*Math.PI/180,ry=Number($("rot-y").value)*Math.PI/180,zoom=Number($("zoom").value)/100;
 const cy=Math.cos(ry),sy=Math.sin(ry),cx=Math.cos(rx),sx=Math.sin(rx),s=cloudScale*zoom;
 pctx.clearRect(0,0,w,h);
 projected=points.map((p,i)=>{let [x,y,z]=p.map((v,j)=>v-cloudCenter[j]);let X=x*cy+z*sy,Z=-x*sy+z*cy,Y=y*cx-Z*sx;return {i,x:w/2+X*s,y:h/2-Y*s,z:y*sx+Z*cx};});
 const mapping=new Map();for(const a of items)if(a.type==="points3d")for(const i of a.geometry)mapping.set(i,color(a.label));
 const sorted=projected.slice().sort((a,b)=>a.z-b.z);
 for(const p of sorted){pctx.fillStyle=pointDraft.has(p.i)?"#ffffff":mapping.get(p.i)||"#5e819d";pctx.fillRect(p.x-1.5,p.y-1.5,pointDraft.has(p.i)?5:3,pointDraft.has(p.i)?5:3);}
 if(start&&current){pctx.strokeStyle="#fff";const b=box(start,current);pctx.strokeRect(b[0]*w,b[1]*h,b[2]*w,b[3]*h);}
 pctx.fillStyle="#c6dce9";pctx.font="14px system-ui";pctx.fillText(points.length+" points · "+pointDraft.size+" selected",12,24);
}
if(pc){
 for(const id of ["rot-x","rot-y","zoom"])$(id).oninput=drawCloud;
 fetch("points/").then(r=>{if(!r.ok)throw Error("Unable to load cloud");return r.json()}).then(r=>{points=r.points;const mins=[Infinity,Infinity,Infinity],maxs=[-Infinity,-Infinity,-Infinity];for(const p of points)p.forEach((v,j)=>{mins[j]=Math.min(mins[j],v);maxs[j]=Math.max(maxs[j],v)});cloudCenter=mins.map((v,j)=>(v+maxs[j])/2);cloudScale=.7*Math.min(pc.width,pc.height)/Math.max(1e-9,...maxs.map((v,j)=>v-mins[j]));drawCloud();}).catch(e=>status(e.message));
 pc.onpointerdown=e=>{if(!editable)return;start=current=pos(e,pc);pc.setPointerCapture(e.pointerId);};
 pc.onpointermove=e=>{if(start){current=pos(e,pc);drawCloud();}};
 pc.onpointerup=e=>{if(!start)return;const p=pos(e,pc),b=box(start,p),w=pc.width,h=pc.height;start=current=null;
 if(b[2]*w>5||b[3]*h>5){for(const q of projected)if(q.x>=b[0]*w&&q.x<=(b[0]+b[2])*w&&q.y>=b[1]*h&&q.y<=(b[1]+b[3])*h)pointDraft.add(q.i);}
 else{let dist=100,closest=null;for(const q of projected){const d=(q.x-p[0]*w)**2+(q.y-p[1]*h)**2;if(d<dist){dist=d;closest=q.i;}}if(closest!==null){if(pointDraft.has(closest))pointDraft.delete(closest);else pointDraft.add(closest);}}
 drawCloud();};
}
$("finish").onclick=()=>{
 if(!editable)return;
 const t=tool.value;
 if(t==="polygon"&&draft.length>=3)add(shape(t,[clone(draft)]));
 else if(t==="keypoints"&&draft.length)add(shape(t,draft.map(p=>[...p,2])));
 else if(t==="mask"&&brush){const g=encodeMask(brush);if(!g){status("Paint a nonempty mask");return;}const idx=brush.editIndex;if(idx>=0){checkpoint();items[idx]={...items[idx],geometry:g};cancel();refresh();status("Unsaved mask edits");}else add(shape(t,g));}
 else if(t==="segment"){const a=Number($("start-time").value),b=Number($("end-time").value);if(Number.isFinite(a)&&Number.isFinite(b)&&a>=0&&b>a&&(!Number.isFinite(audio.duration)||b<=audio.duration+.001))add(shape(t,[a,b]));else status("Enter a valid start and end within audio duration");}
 else if(t==="points3d"&&pointDraft.size)add(shape(t,[...pointDraft].sort((a,b)=>a-b)));
 else status("Complete the draft first");
};
$("add-tag").onclick=()=>add(shape("tag",{}));
function renderList(){
 const host=$("annotations");host.replaceChildren();$("count").textContent=items.length;
 items.forEach((a,i)=>{
  const q=$("object-filter").value.trim().toLowerCase();if(q&&!(a.type+" "+a.label).toLowerCase().includes(q))return;
  const row=document.createElement("div");row.className="annotation-row"+(selected===i?" selected":"");
  const txt=document.createElement("span");
  txt.textContent=a.type+" · "+a.label+(a.time!==undefined?" @ "+a.time+"s":a.type==="track"?" #"+a.geometry.id+" ("+a.geometry.frames.length+" keyframes)":a.type==="segment"?" "+a.geometry.join("–")+"s":a.type==="points3d"?" ("+a.geometry.length+" points)":"");
  row.append(txt);row.onclick=()=>{selected=i;if(video&&a.time!==undefined){video.pause();video.currentTime=a.time;}if(video&&a.type==="track"){video.pause();video.currentTime=a.geometry.frames[0].time; $("track-id").value=a.geometry.id;label.value=a.label;}if(audio&&a.type==="segment")audio.currentTime=a.geometry[0];refresh();};
  if(editable){
    const sel=document.createElement("select");sel.setAttribute("aria-label","Relabel annotation "+(i+1));for(const c of data.classes)sel.add(new Option(c,c));sel.value=a.label;sel.onclick=e=>e.stopPropagation();sel.onchange=()=>{checkpoint();items[i].label=sel.value;refresh();status("Unsaved changes");};row.append(sel);
    if(a.type==="mask"){const b=document.createElement("button");b.textContent="Edit mask";b.className="ghost";b.onclick=e=>{e.stopPropagation();tool.value="mask";typeHint();selected=i;label.value=a.label;const c=brushCanvas();c.getContext("2d").drawImage(decodedMask(a.geometry),0,0);c.editIndex=i;draw();};row.append(b);}
    if(a.type==="track"){const b=document.createElement("button");b.textContent="Remove keyframe";b.className="ghost";b.onclick=e=>{e.stopPropagation();const time=mediaTime(),frames=a.geometry.frames;const idx=frames.findIndex(f=>Math.abs(f.time-time)<.055);if(idx<0){status("Seek to a keyframe to remove it");return;}checkpoint();frames.splice(idx,1);if(!frames.length)items.splice(i,1);refresh();};row.append(b);}
    const b=document.createElement("button");b.className="danger";b.textContent="×";b.setAttribute("aria-label","Delete annotation "+(i+1));b.onclick=e=>{e.stopPropagation();checkpoint();items.splice(i,1);selected=-1;cancel();refresh();status("Unsaved changes");};row.append(b);
  }
  host.append(row);
 });
}
$("object-filter").oninput=renderList;
function showWarnings(w){$("warnings").replaceChildren(...(w.length?w:["No basic QC warnings"]).map(s=>{const li=document.createElement("li");li.textContent=s;return li}));}
showWarnings(data.warnings);
async function request(path,body){const response=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf},body:JSON.stringify(body)});if(!response.ok&&response.status===403)throw Error("Access denied; refresh or sign in again");const r=await response.json();if(!response.ok)throw Error(r.error||"Request failed");return r;}
$("save").onclick=async()=>{
 if(!editable||saving)return;
 if(draft.length||brush||pointDraft.size||manipulation){status("Finish or cancel the current draft before saving");return;}
 saving=true;$("save").disabled=true;status("Saving…");
 const snapshot=clone(items);
 try{let r=await request("save/",{revision,annotations:snapshot});revision=r.revision;dirty=JSON.stringify(items)!==JSON.stringify(snapshot);showWarnings(r.warnings);status(dirty?"Saved earlier edits; more unsaved changes":"Saved · revision "+revision);}
 catch(e){status(e.message);}finally{saving=false;$("save").disabled=false;}
};
if($("suggest"))$("suggest").onclick=async()=>{if(!editable)return;status("Requesting suggestions");try{const r=await request("ai/",{});if(r.suggestions.length&&window.confirm("Add "+r.suggestions.length+" suggestions to your editable draft? Review before saving.")){checkpoint();items.push(...r.suggestions);refresh();status("Suggestions added; verify before saving");}else status("No suggestions added");}catch(e){status(e.message);}};
document.querySelectorAll(".workflow").forEach(f=>f.addEventListener("submit",e=>{if(dirty||saving||draft.length||brush||pointDraft.size||manipulation){e.preventDefault();status("Finish and save all edits before submitting");}}));
window.addEventListener("beforeunload",e=>{if(dirty||draft.length||brush||pointDraft.size||manipulation){e.preventDefault();e.returnValue="";}});
window.addEventListener("keydown",e=>{if(["INPUT","TEXTAREA","SELECT"].includes(e.target.tagName))return;if((e.ctrlKey||e.metaKey)&&e.key==="s"){e.preventDefault();$("save").click();}if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="z"){e.preventDefault();$(e.shiftKey?"redo":"undo").click();}if(e.key==="Escape")cancel();if(e.key.toLowerCase()==="v"&&editable&&canvas){tool.value="select";typeHint();}if(e.key.toLowerCase()==="b"&&editable&&canvas){tool.value="box";typeHint();}if(e.key==="Enter")$("finish").click();});
typeHint();
if(!editable){for(const id of ["tool","finish","undo","redo","clear-draft","add-tag","suggest"])if($(id))$(id).disabled=true;status("Read-only job");}
refresh();
