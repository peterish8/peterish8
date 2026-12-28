import {exportMesh,evalPipe} from "sculta-3d"
import fs from "node:fs"
const parts={},sources={},checks=[]
async function part(name,expr){
 let s='part = '+expr
 const obj=new TextDecoder().decode(await exportMesh(s,'obj',{strict:true}))
 let v=[],a=[]
 for(let l of obj.split('\n')){let [op,...ar]=l.trim().split(/\s+/);if(op==='v')v.push(ar.map(x=>+Number(x).toFixed(4)));if(op==='f'){let ids=ar.map(s=>parseInt(s)-1);for(let i=2;i<ids.length;i++)a.push(ids[0],ids[i-1],ids[i])}}
 if(!a.length)throw Error(name)
 parts[name]={v:v.flat(),a};sources[name]=s
 checks.push([name,v.length,a.length/3])
}
for(let [name,w,h,d,r] of [
 ['cabinet',350,324,303,8],['frame',352,324,23,5],['bezel',328,272,15,6],['liner',318,263,15,6],['glass',303,237,15,7],['lower',349,40,19,3],['plinth',316,16,250,5],
 ['pc',365,99,422,5],['panel',366,101,16,3],['drive',151,40,9,2],['slot',144,7,4,1],['floppy',64,16,7,2],['power',22,22,7,2],['badge',23,21,4,1],['rib',3,30,3,.65],['base',353,13,144,4],['key',16,10,16,2.5],['space',104,10,16,2],['mouse',65,42,99,17],['button',30,12,52,5],['desk',924,151,510,10],['trim',1.6,131,2,.4],['disk',117,4,108,1],['label',79,1,41,.3],['vent',3,22,3,1],['long',202,2,2,.4]]){
 await part(name,'box('+[w,h,d]+') | bevel(all, '+r+', segs='+(name==='mouse'?7:3)+')')
}
await part('bell','revolve([(0,-79),(22,-79),(26,-50),(35,-43),(47,-27),(105,36),(111,46),(112,58),(108,65),(0,65)], segs=48)')
await part('dial','cyl(5, 5, segs=24) | bevel(top_rim, 0.65, segs=2)')
await part('cable','cyl(2.3, 10, segs=10)')
await part('joinery','box(100,100,100) | bevel(all, 3, segs=2)')
await part('sash','box(30,600,44) | bevel(all, 2, segs=2)')
await part('blind','box(666,6,53) | bevel(all, 2, segs=2)')
await part('pot','revolve([(0,0),(35,0),(48,55),(53,55),(53,69),(46,69),(42,56),(0,56)], segs=32)')
fs.writeFileSync('desk.json',JSON.stringify(parts));fs.writeFileSync('parts.json',JSON.stringify(sources,null,2));console.log(checks)
