import {HDRLoader} from 'three/addons/loaders/HDRLoader.js'
import sunsetBytes from './sunset.bin'
import roomUV from './room-uv.json'
import roomAO from './room-ao.bin'
import {studio} from './room.js'
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js'

import baked from './ao.bin'

import lookup from './uv.json'

import * as T from 'three'

import parts from './desk.json'

window.buildDesk=function(canvas){

const renderer=new T.WebGLRenderer({canvas,stencil:true,alpha:true,antialias:true,preserveDrawingBuffer:true})

renderer.shadowMap.enabled=true;renderer.shadowMap.type=T.PCFShadowMap
renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.05

renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true

const environmentCanvas=document.createElement('canvas')
environmentCanvas.width=1024;environmentCanvas.height=512
const ectx=environmentCanvas.getContext('2d')
let eg=ectx.createLinearGradient(0,0,0,512)
for(const [at,col] of [[0,'#2e3345'],[.38,'#4a4748'],[.52,'#82645a'],[.7,'#292e38'],[1,'#11151c']])eg.addColorStop(at,col)
ectx.fillStyle=eg;ectx.fillRect(0,0,1024,512)
let sun=ectx.createRadialGradient(245,215,5,245,215,180)
sun.addColorStop(0,'rgba(255,203,137,.92)');sun.addColorStop(.3,'rgba(248,134,75,.6)');sun.addColorStop(1,'rgba(223,92,56,0)')
ectx.fillStyle=sun;ectx.fillRect(40,15,410,400)
ectx.fillStyle='rgba(116,227,229,.35)';ectx.fillRect(695,135,30,185)
let environment=new T.CanvasTexture(environmentCanvas);environment.mapping=T.EquirectangularReflectionMapping;environment.colorSpace=T.SRGBColorSpace
const scene=new T.Scene()
const hdrBytes=sunsetBytes.buffer.slice(sunsetBytes.byteOffset,sunsetBytes.byteOffset+sunsetBytes.byteLength)
const hdrData=new HDRLoader().parse(hdrBytes)
const hdrTexture=new T.DataTexture(hdrData.data,hdrData.width,hdrData.height,T.RGBAFormat,hdrData.type)
hdrTexture.mapping=T.EquirectangularReflectionMapping;hdrTexture.colorSpace=T.LinearSRGBColorSpace
hdrTexture.minFilter=hdrTexture.magFilter=T.LinearFilter;hdrTexture.needsUpdate=true
scene.environment=hdrTexture;scene.environmentIntensity=.16
let camera=new T.OrthographicCamera(-585,585,323,-323,50,6500)

const geo={}

for(const [id,{v,a}] of Object.entries(parts)){

 let g=new T.BufferGeometry()

 g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex(a);g=g.toNonIndexed();g.computeVertexNormals()

 geo[id]=g

}

const mats={}

let seed=21

const rnd=()=>((seed=seed*16807%2147483647)/2147483647)

let grain=new Uint8Array(256*256)

for(let i=0;i<grain.length;i++)grain[i]=rnd()*255

const map=new T.DataTexture(grain,256,256,T.RedFormat);map.wrapS=map.wrapT=T.RepeatWrapping;map.magFilter=T.LinearFilter;map.minFilter=T.LinearFilter;map.needsUpdate=true

for(let g of Object.values(geo)){

 let a=g.attributes.position,uv=[]

 for(let i=0;i<a.count;i++)uv.push((a.getX(i)+a.getZ(i)*.73)/235,(a.getY(i)+a.getZ(i)*.4)/235)

 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))

}

function mat(name,color,roughness=.58,metalness=.03){

 let m=new T.MeshPhysicalMaterial({color,roughness,metalness,clearcoat:name==='desk'?.26:0,clearcoatRoughness:.24})

 if(!['screen','black','green','led'].includes(name)){m.bumpMap=map;m.bumpScale=name==='desk'?.045:.046}

 mats[name]=m;return m

}

mat('ivory',0xe4dbcb);mat('sand',0xaaa49e);mat('shadow',0x514e6d);mat('seam',0x28253b)

mat('black',0x0b0d17,.48);mat('graphite',0x27253c);mat('screen',0x0b1230,.16,.33)

mat('desk',0xe25a25,.42,.13);mat('red',0x6f210f);mat('polish',0xe7e7ff,.41)

mat('key',0xeee3d6,.52);mat('green',0x16285c);mat('led',0x2d1660);mat('steel',0x8888ac,.26,.62)

let section=0

function part(id,material,x,y,z,sx=1,sy=1,sz=1){

 const m=new T.Mesh(geo[id],mats[material]);m.position.set(x,y,z);m.scale.set(sx,sy,sz);m.castShadow=m.receiveShadow=true;m.userData={id,section,material};scene.add(m);return m

}

const mesh=part

const X=5

mesh('desk','desk',18,-133,44,.896,1,1.36)

for(let i=-353;i<412;i+=73)mesh('trim','red',i,-135,391)

section=4

mesh('pc','sand',X,-6,-27)

mesh('panel','ivory',X,-6,190)

mesh('long','shadow',X-87,-6,198.4,.92,.52,1)

for(let i=0;i<18;i++)for(let y of [14,-24]){

 mesh('rib','seam',-143+i*6,y,198.2,1,1.1,1)

 mesh('rib','polish',-141+i*6,y,199,.45,1.08,.7)

}

mesh('dial','black',-18,-25,199)

mesh('drive','shadow',92,10,199)

mesh('drive','black',92,10,201,.963,.86,1)

mesh('slot','graphite',92,11,205,.92,1,1)

mesh('slot','black',92,11,207,.83,.38,1)

mesh('power','graphite',71,8,208,.77,1.24,.8)

mesh('power','black',71,9,210,.52,.9,.8)

for(let x of [51,133]){

 mesh('floppy','shadow',x,-29,198,1.1,1.1,1)

 mesh('floppy','black',x,-29,201)

 mesh('slot','graphite',x,-29,203,.38,.68,.7)

}

mesh('dial','led',-18,-25,202,.5,.5,.55)

section=2

mesh('plinth','shadow',6,51,-13,1,.92,1)

mesh('plinth','sand',6,60,-13)

mesh('cabinet','sand',6,227,-23)

section=3

mesh('frame','seam',6,227,128,1,.996,.26)

mesh('frame','ivory',6,227,142)

mesh('bezel','shadow',6,247,154,1.035,1.016,.54)

mesh('bezel','seam',6,247,158)

mesh('liner','black',6,247,163)

section=7

mesh('glass','screen',6,247,167)

section=3

mesh('lower','sand',6,87,149)

mesh('lower','ivory',6,87,153,.992,.91,.7)

for(let i=0;i<22;i++){

 mesh('rib','shadow',-143+i*4,88,160,.71,1,.54)

 mesh('rib','polish',-142+i*4,88,160,.3,1,.55)

}

mesh('badge','graphite',-3,87,161)

for(let i=0;i<4;i++)mesh('vent','steel',-9+i*4,87,164,.6,.35,.45)

for(let i=0;i<3;i++){mesh('dial','shadow',34+i*22,86,160);mesh('dial','sand',34+i*22,86,163,.8,.8,.95)}

mesh('power','shadow',118,87,161)

const power=mesh('power','ivory',118,87,165,.82,.82,1)

mesh('dial','green',118,105,161,.42,.42,.55)

mesh('dial','seam',96,87,161,.25,.25,.6)

section=2

for(let i=0;i<19;i++)mesh('rib','shadow',181.6,325,-134+i*10,.8,2.4,1)

section=5

const keyboard=mesh('base','sand',-48,-50,307,1,1,1);keyboard.rotation.x=.05

const keycaps=[]

for(let row=0;row<6;row++)for(let col=0;col<18;col++){

 if(row===5&&col>2&&col<9)continue

 let space=row===5&&col===2

 let x=-208+col*18+(col>13?11:0)+(space?45:0)+(row%2)*3

 const key=mesh(space?'space':'key',col>=14||row===0?'sand':'key',x,-36-row*1.18,251+row*21,1,1,1.13)

 key.rotation.x=.065;keycaps.push(key)

}

section=6

mesh('mouse','shadow',324,-37,298,1.11,1,1.05)

mesh('mouse','sand',324,-31,298,1.12,.83,1.04)

for(let x of [307,341])mesh('button','polish',x,-19,276,1.1,1,1)

const points=new T.CatmullRomCurve3([[324,-37,269],[371,-52,168],[469,-52,71],[416,-52,6],[180,-43,-10]].map(p=>new T.Vector3(...p))).getPoints(45)

for(let i=1;i<points.length;i++){

 let d=points[i].clone().sub(points[i-1]);let m=mesh('cable','black',...points[i].clone().lerp(points[i-1],.5).toArray(),1,1,d.length()/10+.04)

 m.quaternion.setFromUnitVectors(new T.Vector3(0,0,1),d.normalize())

}

section=4

// Rear I/O and recessed cooling grilles

mesh('panel','shadow',5,-6,-238,.97,.91,.36)

for(let i=0;i<6;i++){

 let x=-146+21*i

 mesh('slot','steel',x,-5,-242,.46,1.92,.6).rotation.z=Math.PI/2

 mesh('dial','black',x,21,-244,.42,.42,.62)

 mesh('slot','shadow',x,-9,-244,.25,.88,.55).rotation.z=Math.PI/2

}

for(let i=0;i<18;i++)mesh('vent','black',112+i*3.55,-7,-242,.55,2.6,1)

for(let i=0;i<8;i++)mesh('dial',i%2?'steel':'graphite',12+i*11,-4,-242,1,1,.9)

section=2

for(let i=0;i<43;i++){

 mesh('vent','seam',-133+i*6.6,318,-175,.97,2.4,1)

 mesh('vent','seam',-133+i*6.6,133,-175,.97,1.5,1)

}

mesh('badge','seam',6,224,-175,4,2.6,1)

for(let i=0;i<7;i++)mesh('long','sand',6,239-i*4,-178,.31,.38,.6)

for(let x of [-144,156])for(let y of [94,357]){

 mesh('dial','shadow',x,y,-175,.83,.83,1)

 mesh('dial','steel',x,y,-177,.55,.55,.66)

}

for(let i=0;i<19;i++)mesh('rib','shadow',-169.4,325,-134+i*10,.8,2.4,1)

section=3

for(let x of [-163,163])for(let y of [91,380]){

 mesh('dial','shadow',x,y,y>300?155:161,.54,.54,.45)

 mesh('dial','steel',x,y,y>300?156:162,.36,.36,.48)

 mesh('long','black',x,y,y>300?157.5:163.5,.016,.36,.28).rotation.z=rnd()*3

}

for(let i=0;i<3;i++)mesh('long','shadow',34+i*22,86,165,.025,.45,.5).rotation.z=i*.7

section=4

for(let i=0;i<8;i++)mesh('long','graphite',89,17+i*1.1,206,.64,.24,.6)

for(let i=0;i<24;i++)mesh('vent','shadow',188,-6,60-i*6,1,1.86,.77)

section=1

for(let i=0;i<4;i++){

 let x=-32+i*4

 mesh('disk','graphite',x,391+i*4,12,1.24,.78,1.1).rotation.y=(i%2-.5)*.42

 mesh('label','steel',x+24,393+i*4,48,.46,.82,.65).rotation.y=(i%2-.5)*.42

}

section=0

for(let x of [-334,350])for(let z of [-195,302])mesh('power','black',x,-350,z,2.5,13,8)



section=8

mat('board',0x203872,.48,.12);mat('copper',0x9373de,.28,.63);mat('tin',0xb7b9e2,.22,.7)

mesh('base','board',2,49,-13,.93,.27,2.4)

for(let i=0;i<26;i++){

 let x=-146+i*11

 mesh('long','copper',x,51,-78,.75,.14,.44).rotation.y=1.57

 for(let z of [32,66,100])mesh('power','graphite',x,54,z,.35,.21,2.78)

 for(let z of [24,40,58,74,92,108])mesh('power','tin',x,53,z,.45,.12,.22)

}

for(let i=0;i<4;i++){

 mesh('slot','sand',-53,57,-14-i*19,1.35,1.65,2.2)

 mesh('slot','black',-53,63,-14-i*19,1.29,.1,.9)

}

mesh('badge','steel',88,55,-43,3.6,.5,19)

for(let i=0;i<16;i++)mesh('rib','steel',52+i*4.75,66,-43,.64,.65,25)

for(let i=0;i<15;i++){

 let x=-148+i*19

 mesh('dial','graphite',x,60,-131,1.36,1.36,3.5).rotation.x=Math.PI/2

 mesh('dial','tin',x,69,-131,1.14,1.14,.28).rotation.x=Math.PI/2

}

section=9

mesh('bell','graphite',6,247,51)

for(let i=0;i<12;i++)mesh('dial',i%2?'copper':'seam',6,247,-39+i*4,8+i*.19,8+i*.19,.76)

mesh('dial','steel',6,247,-73,4.5,4.5,14)

mesh('badge','board',6,247,-112,3,3,1.3)

for(let x of [-17,-3,11,25])mesh('power','graphite',x,247,-117,.37,1.6,.7)



const atlas=new T.DataTexture(baked,2048,2048,T.RedFormat)

atlas.minFilter=atlas.magFilter=T.LinearFilter;atlas.needsUpdate=true

const phosphor={value:1},separation={value:0}

const grainCanvas=document.createElement('canvas');grainCanvas.width=grainCanvas.height=1024

let gtx=grainCanvas.getContext('2d'),buf=gtx.createImageData(1024,1024)

for(let i=0;i<buf.data.length;i+=4){

 const n=133+(rnd()-.5)*140

 buf.data.set([n,n,n,255],i)

}

gtx.putImageData(buf,0,0)

for(let i=0;i<2200;i++){

 let x=rnd()*1024,y=rnd()*1024,l=rnd()**5*48

 gtx.beginPath();gtx.moveTo(x,y);gtx.lineTo(x+l,y+rnd()*l*.22);gtx.strokeStyle=rnd()>.52?'#ffffff50':'#00000055';gtx.lineWidth=rnd()*.9+.2;gtx.stroke()

}

const texture=new T.CanvasTexture(grainCanvas)

texture.wrapS=texture.wrapT=T.RepeatWrapping;texture.anisotropy=4

const pieces=scene.children.slice()

for(const [i,m] of pieces.entries()){

 m.userData.home=m.position.clone()

 const g=m.geometry=m.geometry.clone()

 g.computeBoundingBox()

 let pos=g.attributes.position,norm=g.attributes.normal,b=g.boundingBox,uv=[]

 for(let j=0;j<pos.count;j++){

 let n=[norm.getX(j),norm.getY(j),norm.getZ(j)],axis=n.map(Math.abs).indexOf(Math.max(...n.map(Math.abs))),face=axis+(n[axis]<0?3:0)

 let [x,y,w,h]=lookup[i][face]

 function coord(k){let r=k%3;return (pos.getComponent(j,r)-b.min.getComponent(r))/(b.max.getComponent(r)-b.min.getComponent(r))}

 uv.push((x+.5+(w-1)*coord(axis+1))/2048,(y+.5+(h-1)*coord(axis+2))/2048)

 }

 g.setAttribute('bakeUV',new T.Float32BufferAttribute(uv,2))

}

for(const [name,m] of Object.entries(mats)){

 let lacquer=name==='desk',lit=['green','led','screen'].includes(name)

 if(lit)continue

 m.bumpMap=texture;m.bumpScale=lacquer?.018:.009

 m.customProgramCacheKey=()=>lacquer?'paint':'plastic'

 m.onBeforeCompile=shader=>{

 shader.uniforms.occlusion={value:atlas};shader.uniforms.filmGrain={value:texture};shader.uniforms.explode=separation;shader.uniforms.phosphor=phosphor

 shader.vertexShader='attribute vec2 bakeUV;varying vec2 coords;varying vec3 surface;varying vec3 worldP;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n coords=bakeUV;surface=position;worldP=(modelMatrix*vec4(position,1.)).xyz;')

 shader.fragmentShader='uniform sampler2D occlusion;uniform sampler2D filmGrain;uniform float explode;uniform float phosphor;varying vec2 coords;varying vec3 surface;varying vec3 worldP;\n'+shader.fragmentShader.replace('#include <color_fragment>',`#include <color_fragment>

 float oc=texture2D(occlusion,coords).r;

 vec2 local=surface.xy+surface.z*vec2(.56,.74);

 float grit=texture2D(filmGrain,local/570.).r-.5;

 float grime=texture2D(filmGrain,local/8200.).r-.5;

 float bakedContact=mix(.23+.77*pow(oc,1.5),1.,.67*explode);

 diffuseColor.rgb*=bakedContact*(1.+grit*${lacquer?'.29':'.13'}+grime*.18);

 diffuseColor.rgb*=mix(vec3(.78,.84,1.),vec3(1.),oc);
 ${lacquer?'diffuseColor.rgb*=mix(vec3(1.05,1.35,1.1),vec3(.78,.76,.68),smoothstep(-415.,395.,surface.x));':''}

 `).replace('#include <roughnessmap_fragment>','#include <roughnessmap_fragment>\n roughnessFactor=clamp(roughnessFactor+.18*grit,.15,.95);').replace('#include <lights_fragment_begin>', `
// The sun passes through the window. The opposite softbox and monitor stay independent.
float slat=worldP.y+.49*worldP.x+.166*worldP.z;
float pane=1.-smoothstep(52.,90.,abs(slat-161.));
float bar=1.-smoothstep(5.,20.,abs(slat-180.));
float edge=1.-smoothstep(14.,35.,abs(slat-44.));
float sunlight=mix(.17+1.12*pane*(1.-.87*bar)+.89*edge+.71*(1.-smoothstep(23.,55.,abs(slat+124.)))+.58*smoothstep(246.,319.,slat),.83,.72*explode);
`+T.ShaderChunk.lights_fragment_begin.replace('getDirectionalLightInfo( directionalLight, directLight );',
 '$&\n if(directLight.color.r>directLight.color.b) directLight.color*=sunlight;')).replace('#include <opaque_fragment>',`
vec3 eyeRay=normalize(cameraPosition-worldP);
float fres=pow(1.-max(0.,dot(eyeRay,inverseTransformDirection(normal,viewMatrix))),3.);
outgoingLight+=mix(vec3(.26,.088,.018),vec3(.01,.11,.13),smoothstep(-120.,140.,worldP.x))*fres*oc;
${lacquer?`
float streak=exp(-pow(abs(worldP.x+20.)/178.,2.));
float topFace=max(0.,inverseTransformDirection(normal,viewMatrix).y);
outgoingLight*=vec3(.84,.83,.84);
outgoingLight+=topFace*oc*streak*phosphor*vec3(.015,.038,.108);
outgoingLight+=topFace*vec3(.25,.064,.009)*oc*(edge+.45*(1.-smoothstep(-290.,-75.,worldP.x)));
` : ''}
#include <opaque_fragment>`)

 }

}

function lettering(str,w,h,size,x,y,z,sec,color='#2b274d',rot=0){

 const c=document.createElement('canvas');c.width=512;c.height=128;let l=c.getContext('2d')

 l.fillStyle=color;l.textAlign='center';l.textBaseline='middle';l.font='bold '+size+'px Consolas';l.fillText(str,256,64,500)

 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace

 let m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshBasicMaterial({map:tex,transparent:true,depthWrite:false}))

 m.position.set(x,y,z);m.rotation.x=rot;m.userData={section:sec,home:m.position.clone()};scene.add(m);pieces.push(m)

}


// Printed vinyl on the bezel. Both inks move with the front panel.
function decal(w,h,x,y,z,section,angle,paint){
 const c=document.createElement('canvas');c.width=w*8;c.height=h*8
 const p=c.getContext('2d');p.scale(8,8);paint(p)
 const tex=new T.CanvasTexture(c);tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4
 const m=new T.Mesh(new T.PlaneGeometry(w,h),new T.MeshStandardMaterial({map:tex,transparent:true,roughness:.61,depthWrite:false,emissiveMap:tex,emissive:0x53536c}))
 m.position.set(x,y,z);m.rotation.z=angle;m.userData={section,home:m.position.clone()};scene.add(m);pieces.push(m);return m
}
function cat(awake){
 return decal(32,26,-39,87,160.45,3,.09,p=>{
 p.lineJoin='round';p.lineWidth=3;p.strokeStyle='#fcfaff';p.fillStyle='#161632'
 const head=new Path2D('M3 19L4 3L12 8L20 8L28 3L29 19L23 23H9Z');p.stroke(head);p.fill(head)
 p.fillStyle='#a5a0ff';p.fillRect(6,8,3,3);p.fillRect(23,8,3,3)
 p.fillStyle='#98fbff'
 for(let x of [9,20])p.fillRect(x,awake?12:16,awake?3:4,awake?6:1.5)
 p.fillStyle='#eebaff';p.fillRect(15,17,2,2)
 })
}
const sleepy=cat(false),alertCat=cat(true)
decal(48,19,-15,11,198.45,4,-.09,p=>{
 p.fillStyle='#16183a';p.beginPath();p.roundRect(1,1,46,17,2);p.fill()
 for(let i=0;i<3;i++){p.fillStyle=['#4fcfff','#6565ff','#bf89ff'][i];p.fillRect(3,4+i*4,12,3)}
 p.fillStyle='#e2e9ff';p.font='bold 8px monospace';p.fillText('p8/01',18,12)
})
lettering('P8',18,12,117,-3,87,166,3,'#ecebff')

lettering('◀   ◐    ☼',68,8,100,55,75,164,3)

lettering('SYSTEM  386',47,7,108,25,-4,207,4,'#c7c7eb')

lettering('POWER',23,6,104,118,74,163,3)

lettering('OS / 01',40,10,110,-7,406,59,1,'#151212',-Math.PI/2)

for(const [i,k] of keycaps.entries()){

 const [x,y,z]=k.position.toArray()

 let name=['ESC  F1 F2 F3 F4 F5 F6 F7 F8 F9 F10 F11 F12 INS HOME END DEL','~ 1 2 3 4 5 6 7 8 9 0 - + ← 7 8 9 /','TAB Q W E R T Y U I O P [ ] | 4 5 6 *','CAP A S D F G H J K L : @ # ENT 1 2 3 -','⇧ Z X C V B N M , . ? ⇧ ↑ ^ 0 . + ↵','CTL ALT _ ALT ← ↓ →'].map(s=>s.split(/ +/))[Math.floor(i/18)][i%18]

 if(name&&name!=='_')lettering(name,8,7,104,x-1,y+5.18,z,5,'#292727',-Math.PI/2+.065)

}

const crtCanvas=document.createElement('canvas');crtCanvas.width=600;crtCanvas.height=460

const crtTex=new T.CanvasTexture(crtCanvas);crtTex.colorSpace=T.SRGBColorSpace

const glassGeo=new T.PlaneGeometry(296,229,36,28)

let glassPos=glassGeo.attributes.position

for(let i=0;i<glassPos.count;i++){

 let a=glassPos.getX(i)/148,b=glassPos.getY(i)/114.5

 glassPos.setXYZ(i,148*a*(1-.026*b*b),114.5*b*(1-.036*a*a),9.5*(1-a*a)*(1-b*b))

}

const tubeMesh=new T.Mesh(glassGeo,new T.MeshBasicMaterial({map:crtTex,toneMapped:false}))

tubeMesh.position.set(6,247,175.2);tubeMesh.userData={section:7,home:tubeMesh.position.clone()};scene.add(tubeMesh);pieces.push(tubeMesh)

function crt(level){

 const g=crtCanvas.getContext('2d'),c=document.getElementById('cube')

 const radial=g.createRadialGradient(265,210,10,300,230,380);radial.addColorStop(0,'#3468ee');radial.addColorStop(1,'#292397');g.fillStyle=radial;g.fillRect(0,0,600,460)

 if(c.width&&c.height)g.drawImage(c,0,0,600,460)

 const gl=g.createLinearGradient(15,0,542,183);gl.addColorStop(0,'#ffffff08');gl.addColorStop(.21,'#ffffff21');gl.addColorStop(.25,'#ffffff04');gl.addColorStop(.97,'#00092621');g.fillStyle=gl;g.fillRect(0,0,600,460)

 g.fillStyle='#020a251f';for(let i=0;i<460;i+=4)g.fillRect(0,i,600,1)

 crtTex.needsUpdate=true;tubeMesh.material.color.setScalar(level)

}

// Static hardware is batched by material and movable assembly.

const batches=new Map()

for(const m of pieces){

 if(!m.userData.id||m===power||keycaps.includes(m)||m.userData.id==='cable'||m===tubeMesh)continue

 const id=m.userData.section+'-'+m.userData.material

 if(!batches.has(id))batches.set(id,[])

 batches.get(id).push(m)

}

for(const group of batches.values()){

 if(group.length<2)continue

 const combined=mergeGeometries(group.map(m=>{m.updateMatrix();return m.geometry.clone().applyMatrix4(m.matrix)}))

 const batch=new T.Mesh(combined,group[0].material)

 batch.userData={section:group[0].userData.section,home:new T.Vector3()};batch.castShadow=batch.receiveShadow=true

 for(let m of group){scene.remove(m);pieces.splice(pieces.indexOf(m),1)}

 scene.add(batch);pieces.push(batch)

}

const offsets=[[0,0,0],[-110,187,-315],[0,182,-305],[0,160,224],[0,58,0],[-86,103,54],[65,68,80],[0,165,427],[0,99,10],[0,167,25]]

const orbitCamera=camera
const walkingCamera=new T.PerspectiveCamera(62,1,2,6500)
const walker=window.walkState={active:false,x:0,z:940,yaw:0,pitch:0}
window.pickRoom=(clientX,clientY)=>{
 const rect=canvas.getBoundingClientRect(),point=new T.Vector2((clientX-rect.left)/rect.width*2-1,1-(clientY-rect.top)/rect.height*2)
 const ray=new T.Raycaster();ray.setFromCamera(point,camera)
 return !!window.projectBoard&&ray.intersectObject(window.projectBoard).length>0
}
function animateDesk(x,y,level,hit,idx,time){

 const u=window.viewRig||{open:0,az:0,el:0,split:0,zoom:1},o=u.open,e=u.split

 const az=.22+x*.035+(u.az-.22-x*.035)*o,el=.048+y*.018+(u.el-.048-y*.018)*o

 const focus=148+e*77-105*o*(u.room||0)
 drawRoom(az,time,u.closed||0,walker.active);light.intensity=6.8-5.85*(u.closed||0);desk.intensity=128000-106000*(u.closed||0)

 const k=1+o*((canvas.clientWidth/canvas.clientHeight<1.3?.55:.76)*u.zoom-1)-e*(canvas.clientWidth/canvas.clientHeight<1.3?.135:.204)

 camera=walker.active?walkingCamera:orbitCamera
 if(walker.active){
  camera.aspect=canvas.clientWidth/canvas.clientHeight;camera.zoom=1;camera.position.set(walker.x,-125,walker.z);
  camera.lookAt(walker.x+Math.sin(walker.yaw)*Math.cos(walker.pitch)*500,-125+Math.sin(walker.pitch)*500,walker.z-Math.cos(walker.yaw)*Math.cos(walker.pitch)*500);camera.updateProjectionMatrix();camera.updateMatrixWorld()
 }else{
 camera.left=-323*canvas.clientWidth/canvas.clientHeight;camera.right=-camera.left;camera.zoom=k;camera.updateProjectionMatrix()

 camera.position.set(1900*Math.sin(az)*Math.cos(el),focus+1900*Math.sin(el),1900*Math.cos(az)*Math.cos(el))

 camera.lookAt(0,focus,0);camera.updateMatrixWorld()
 }

 separation.value=e;phosphor.value=level*(1+hit*.85)

 tubeMesh.visible=o>.01

 if(tubeMesh.visible)crt(level)

 for(let m of pieces){

 let {section,home,id}=m.userData,offset=offsets[section]

 m.position.copy(home)

 m.position.x+=offset[0]*e;m.position.y+=offset[1]*e;m.position.z+=offset[2]*e

 if(id==='cable')m.visible=e<.2; if(section>=8)m.visible=e>.015

 }

 power.position.z-=level>0?1:-1

 keycaps[40+idx].position.y-=hit*5;alertCat.visible=level>.3&&hit>.15;sleepy.visible=!alertCat.visible

 if(Math.abs((scene.userData.prev||0)-e)>.04||e===0&&scene.userData.prev||e===1&&scene.userData.prev!==1){renderer.shadowMap.needsUpdate=true;scene.userData.prev=e}

 tube.position.set(6,206+160*e,245+400*e)

}

window.requestDeskRedraw=()=>renderer.render(scene,camera);const drawRoom=studio(scene,geo,roomUV,roomAO,hdrTexture)
const sky=new T.HemisphereLight(0x8bc5da,0xff7040,.47);scene.add(sky)

const light=new T.DirectionalLight(0xffad6a,6.8);light.position.set(-770,302,450);scene.add(light)

light.castShadow=true;light.shadow.mapSize.set(1536,1536);Object.assign(light.shadow.camera,{left:-570,right:570,top:570,bottom:-570,near:5,far:1900});light.shadow.camera.updateProjectionMatrix();light.shadow.normalBias=.6;light.shadow.bias=-.00013;light.shadow.radius=4

const rim=new T.PointLight(0x51ecef,266000,910,2);rim.position.set(400,362,-285);scene.add(rim)

const tube=new T.PointLight(0x449cff,0,550,2);tube.position.set(6,206,245);scene.add(tube)

const desk=new T.PointLight(0xff7331,128000,670,2);desk.position.set(-365,22,485);scene.add(desk)

const fill=new T.PointLight(0x26dbe8,12600,610,2);fill.position.set(300,135,308);scene.add(fill)

const tmp=new T.Vector3()

function project(x,y,z){tmp.set(x,y,z).project(camera);return [(tmp.x+1)*585,(1-tmp.y)*323]}

let oldW=0,oldH=0

return (x,y,level,hit,idx,time)=>{

 const w=canvas.clientWidth,h=canvas.clientHeight

 if(!w||!h)return

 if(w!==oldW||h!==oldH){oldW=w;oldH=h;renderer.setPixelRatio(Math.min(1.6,Math.max(devicePixelRatio,1300/w)));renderer.setSize(w,h,false)}

 animateDesk(x,y,level,hit,idx,time)

 mats.green.emissive.setRGB(.10*level,.54*level,1.8*level)

 mats.led.emissive.setRGB(.35+hit,.06,.8+hit*1.4)

 tube.intensity=(22600+hit*16500)*level

 fill.intensity=14900+Math.sin(time)*650+hit*7500

 renderer.render(scene,camera)

 return [project(6,247,176),project(118,105,165),project(-18,-25,205),project(118,87,166),project(-170,388,151),project(182,66,151)]

}

}

import instances from './instances.json'

window.softwareDesk=function(canvas){

 const ctx=canvas.getContext('2d')

 const list=instances.map(([id,transform])=>{

 let points=parts[id].v,box=new T.Box3().setFromArray(points),mat=new T.Matrix4().fromArray(transform)

 return {id,verts:Array.from({length:8},(_,i)=>new T.Vector3(...['x','y','z'].map((k,j)=>box[(i>>j)&1?'max':'min'][k])).applyMatrix4(mat))}

 })

 return (x,y,level)=>{

 let w=canvas.clientWidth,h=canvas.clientHeight;canvas.width=w;canvas.height=h

 ctx.scale(w/1170,h/646)

 let camera=new T.OrthographicCamera(-585,585,323,-323,50,6500)

 camera.position.set(436+x*38,270+y*23,1950);camera.lookAt(0,148,0);camera.updateMatrixWorld()

 function point(v){let p=v.clone().project(camera);return [(p.x+1)*585,(1-p.y)*323,p.z]}

 let items=[]

 for(let {id,verts} of list){

 let ps=verts.map(point)

 let rgb=id==='desk'?[214,77,29]:['cable','drive','slot','liner','bezel','glass','badge','floppy','rib','vent','trim','disk'].includes(id)?[32,30,64]:[203,206,236]

 for(let [ix,b] of [[[1,3,7,5],.42],[[2,6,7,3],1.08],[[4,5,7,6],.95]]){

 let f=ix.map(i=>ps[i]);items.push([Math.max(...f.map(v=>v[2])),f,rgb.map(k=>k*b)])

 }}

 for(const [,f,c] of items.sort((a,b)=>b[0]-a[0])){ctx.fillStyle='rgb('+c+')';ctx.beginPath();for(let p of f)ctx.lineTo(p[0],p[1]);ctx.closePath();ctx.fill()}

 return [[6,247,176],[118,105,165],[-18,-25,205],[118,87,166]].map(v=>point(new T.Vector3(...v)))

 }

}

