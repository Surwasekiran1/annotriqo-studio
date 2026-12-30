/* Annotriqo's native geometry operations. All coordinates use the unit square. */
(function(root){
 "use strict";
 const clamp=(v,min=0,max=1)=>Math.max(min,Math.min(max,v));
 const boxCorners=b=>[[b[0],b[1]],[b[0]+b[2],b[1]],[b[0]+b[2],b[1]+b[3]],[b[0],b[1]+b[3]]];
 function vertices(a){
  if(a.type==="box")return boxCorners(a.geometry);
  if(a.type==="polygon")return a.geometry.flat();
  if(a.type==="keypoints")return a.geometry.filter(p=>p[2]>0);
  return [];
 }
 function insideRing(p,ring){
  let inside=false;
  for(let i=0,j=ring.length-1;i<ring.length;j=i++){
   const [x,y]=ring[i],[u,v]=ring[j];
   if((y>p[1])!==(v>p[1])&&p[0]<(u-x)*(p[1]-y)/(v-y)+x)inside=!inside;
  }
  return inside;
 }
 function near(p,q,tx,ty){return Math.abs(p[0]-q[0])<=tx&&Math.abs(p[1]-q[1])<=ty;}
 function hit(a,p,tx,ty){
  const g=a.geometry;
  if(a.type==="box")return p[0]>=g[0]-tx&&p[0]<=g[0]+g[2]+tx&&p[1]>=g[1]-ty&&p[1]<=g[1]+g[3]+ty;
  if(a.type==="polygon")return g.some(r=>insideRing(p,r)||r.some(q=>near(p,q,tx,ty)));
  if(a.type==="keypoints")return g.some(q=>q[2]>0&&near(p,q,tx,ty));
  return false;
 }
 function handle(a,p,tx,ty){
  if(a.type==="box"){const i=boxCorners(a.geometry).findIndex(q=>near(p,q,tx,ty));return i<0?null:[i];}
  if(a.type==="polygon")for(let ri=0;ri<a.geometry.length;ri++){const i=a.geometry[ri].findIndex(q=>near(p,q,tx,ty));if(i>=0)return [ri,i];}
  if(a.type==="keypoints"){const i=a.geometry.findIndex(q=>q[2]>0&&near(p,q,tx,ty));return i<0?null:[i];}
  return null;
 }
 function translate(a,dx,dy){
  const points=vertices(a);if(!points.length)return structuredClone(a);
  dx=clamp(dx,-Math.min(...points.map(p=>p[0])),1-Math.max(...points.map(p=>p[0])));
  dy=clamp(dy,-Math.min(...points.map(p=>p[1])),1-Math.max(...points.map(p=>p[1])));
  const out=structuredClone(a),g=out.geometry,move=p=>[clamp(p[0]+dx),clamp(p[1]+dy),...p.slice(2)];
  if(a.type==="box"){g[0]=clamp(g[0]+dx,0,1-g[2]);g[1]=clamp(g[1]+dy,0,1-g[3]);}
  if(a.type==="polygon")out.geometry=g.map(r=>r.map(move));
  if(a.type==="keypoints")out.geometry=g.map(p=>p[2]?move(p):p);
  return out;
 }
 function reshape(a,h,p,minX=.001,minY=.001){
  const out=structuredClone(a),g=out.geometry,x=clamp(p[0]),y=clamp(p[1]);
  if(a.type==="box"){
   const opposite=boxCorners(g)[(h[0]+2)%4],left=h[0]===0||h[0]===3,top=h[0]<2;
   const nx=left?Math.min(x,opposite[0]-minX):Math.max(x,opposite[0]+minX);
   const ny=top?Math.min(y,opposite[1]-minY):Math.max(y,opposite[1]+minY);
   const l=clamp(Math.min(nx,opposite[0])),t=clamp(Math.min(ny,opposite[1]));
   out.geometry=[l,t,Math.min(1-l,Math.abs(clamp(nx)-opposite[0])),Math.min(1-t,Math.abs(clamp(ny)-opposite[1]))];
  }else if(a.type==="polygon")g[h[0]][h[1]]=[x,y];
  else if(a.type==="keypoints")g[h[0]]=[x,y,g[h[0]][2]];
  return out;
 }
 const engine=Object.freeze({vertices,hit,handle,translate,reshape});
 if(typeof module!=="undefined"&&module.exports)module.exports=engine;
 else root.AnnotriqoEngine=engine;
})(globalThis);
