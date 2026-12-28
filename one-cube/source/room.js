import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'
import lampAsset from './desk_lamp_arm_01.json'
import plantAsset from './potted_plant_01.json'
import cityAsset from './modular_urban_apartments_facade.json'
import booksAsset from './book_encyclopedia_set_01.json'
import maps from './surface-images.json'
import logos from './project-icons.json'
import * as T from 'three'
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js'

// All architectural dimensions share the workstation's millimetre coordinate system.
export function studio(scene,geo,roomUV=[],roomAO,hdrTexture){
 const group=()=>{let g=new T.Group();scene.add(g);return g}
 const rear=group(),left=group(),right=group(),floor=group(),city=group(),front=group()
 let root=rear,seed=234
 const rand=()=>((seed=seed*16807%2147483647)/2147483647)
 const loader=new T.TextureLoader()
 function sample(url,srgb){
  let map=loader.load(url)
  map.wrapS=map.wrapT=T.RepeatWrapping
  map.colorSpace=srgb?T.SRGBColorSpace:T.NoColorSpace
  map.anisotropy=4
  return map
 }
 const woodColor=sample(maps.albedo,true),woodRough=sample(maps.rough,false)
 const basic=new T.MeshBasicMaterial({vertexColors:true}),wood=new T.MeshStandardMaterial({vertexColors:true,roughness:.84})
 
 wood.onBeforeCompile=shader=>{
 shader.uniforms.woodColor={value:woodColor};shader.uniforms.woodRough={value:woodRough};shader.uniforms.roomAO={value:tex};shader.uniforms.wind=breeze
 shader.vertexShader='varying vec3 roomP;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n roomP=position;uvR=uvRoom;finish=kind;if(kind==5.){float tip=smoothstep(0.,130.,position.y-(position.x<0.?50.:447.));transformed.x+=tip*tip*(3.6*sin(wind*1.26+position.x*.012)+1.5*sin(wind*2.62+position.z*.035));}')
 shader.vertexShader='uniform float wind;attribute vec2 uvRoom;attribute float kind;varying vec2 uvR;varying float finish;\n'+shader.vertexShader
 shader.fragmentShader=`
 varying vec2 uvR;varying float finish;uniform sampler2D roomAO;uniform sampler2D woodColor;uniform sampler2D woodRough;
 float hashR(vec2 p){
 vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));a+=dot(a,a.yzx+33.33);return fract((a.x+a.y)*a.z);}
 float plaster(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hashR(i),hashR(i+vec2(1,0)),f.x),mix(hashR(i+vec2(0,1)),hashR(i+vec2(1)),f.x),f.y);}
 `+'varying vec3 roomP;\n'+shader.fragmentShader.replace('#include <roughnessmap_fragment>',`
 #include <roughnessmap_fragment>
 vec3 wp=roomP;
 vec3 side=abs(inverseTransformDirection(normalize(vNormal),viewMatrix));
 vec2 st=side.z>.65?wp.xy:side.x>.65?wp.zy:wp.xz;
 float speckle=plaster(st*.43)-.5;
 float grainL=plaster(st*.019)-.5;
 float tooth=0.;
 if(finish<1.5){
   if(side.y<.5&&abs(wp.x)>455.)st=st.yx;
   float ring=st.y+8.*grainL+2.*sin(.023*st.x);
   float knot=plaster(vec2(st.x*.009,ring*.125));
   float late=.5+.5*sin(ring*.92+5.*knot);
   tooth=(knot-.5)*.53+(late-.5)*.11+speckle*.16;
   vec3 timber=texture2D(woodColor,st/390.).rgb;
   float mappedRough=texture2D(woodRough,st/390.).r;
   diffuseColor.rgb*=mix(vec3(1.),clamp(timber*1.55,vec3(.43),vec3(1.45)),.65);
   roughnessFactor=clamp(.38+mappedRough*.42,.38,.82);
 }else if(finish<2.5){
   tooth=grainL*.12+speckle*.24+.13*(plaster(st*.11)-.5);
   roughnessFactor=.92;
 }else if(finish<3.5){
   float weave=sin(st.x*.95)*cos(st.y*.97);
   tooth=weave*.16+speckle*.26+grainL*.16;
   roughnessFactor=.97;
 }else if(finish<4.5){
   tooth=speckle*.14;roughnessFactor=.36;
   if(wp.x< -630.&&wp.z< -110.&&wp.z> -131.) {tooth+=.17*sin(st.x*.97)*sin(st.y*.97);roughnessFactor=.81;}
 }else if(finish<5.5){
   tooth=grainL*.24+speckle*.04;roughnessFactor=.43;
 }else{
   tooth=grainL*.25+speckle*.1;roughnessFactor=.71;
 }
 diffuseColor.rgb*=max(.2,1.+tooth);
 `).replace('#include <normal_fragment_maps>',`
 #include <normal_fragment_maps>
 vec3 dp1=dFdx(-vViewPosition),dp2=dFdy(-vViewPosition);
 vec3 r1=cross(dp2,normal),r2=cross(normal,dp1);
 float determinant=dot(dp1,r1);
 float relief=(finish<1.5?.23:finish<2.5?.16:finish<3.5?.11:.06);
 if(abs(determinant)>.00001){
  vec3 gradient=(r1*dFdx(tooth)+r2*dFdy(tooth))/determinant;
  normal=normalize(normal-gradient*relief);
 }
 `).replace('#include <opaque_fragment>',`
 vec3 p=roomP;
 float grain=fract(sin(dot(floor(p.xy+p.z*vec2(.51,.13)),vec2(24.653,31.621)))*35023.56);
 float x=p.x-.62*(p.z+530.);
 float y=p.y+.47*(p.z+530.);
 float sun=(1.-smoothstep(235.,370.,abs(x+605.)))*(1.-smoothstep(240.,350.,abs(y-310.)))*smoothstep(14.,29.,abs(x+606.));
 float shade=.24+.46*smoothstep(-500.,350.,p.y);
 float warm=exp(-length((p.xy-vec2(-515.,270.))*vec2(.0022,.002)));
 float glow=exp(-length((p.xy-vec2(400.,202.))*vec2(.007,.002)))*smoothstep(200.,500.,-p.z);
 float bounce=exp(-length((p.xz-vec2(-300.,230.))*vec2(.002,.0015)));
 float ao=1.-.56*exp(-length((p.xz-vec2(0.,78.))*vec2(.002,.003)))*step(p.y,-475.);
 outgoingLight*=ao*(.94+.12*grain)*(shade+sun*2.2+warm*.19+bounce*.14);
 outgoingLight+=vec3(.005,.083,.101)*glow+vec3(.055,.012,.001)*warm;
 float cavity=texture2D(roomAO,uvR).r;if(finish==5.)cavity=.72+.24*cavity;
 outgoingLight*=.19+.81*pow(cavity,1.6);
 #include <opaque_fragment>`)
 }
 
 const tex=new T.DataTexture(roomAO||new Uint8Array([255]),roomAO?1536:1,roomAO?1536:1,T.RedFormat)
 tex.minFilter=tex.magFilter=T.LinearFilter;tex.needsUpdate=true
 const batches=new Map()
 let serial=0

 const surface=(g,kind)=>{
  g.computeBoundingBox()
  const lo=g.boundingBox.min,hi=g.boundingBox.max
  const pos=g.attributes.position,n=g.attributes.normal,uv=[],types=[]
  if(globalThis.recordRoom)globalThis.recordRoom.push(Array.from(pos.array))
  const rects=roomUV[serial++]
  for(let i=0;i<pos.count;i++){
   let a=0,j=i-i%3
   for(let k=1;k<3;k++)if(Math.abs(n.getComponent(j,k))>Math.abs(n.getComponent(j,a)))a=k
   const face=a+(n.getComponent(j,a)<0?3:0)
   let [x,y,w,h]=rects?.[face]||[0,0,1,1]
   const ratio=j=>(pos.getComponent(i,j)-lo.getComponent(j))/Math.max(.001,hi.getComponent(j)-lo.getComponent(j))
   uv.push((x+.5+(w-1)*ratio((a+1)%3))/1536,(y+.5+(h-1)*ratio((a+2)%3))/1536)
   types.push(kind)
  }
  g.setAttribute('uvRoom',new T.Float32BufferAttribute(uv,2))
  g.setAttribute('kind',new T.Float32BufferAttribute(types,1))
 }
 function item(shape,c,x,y,z,w,h,d,rx=0,ry=0,rz=0,lit=true){
  let mesh=new T.Mesh(shape,lit?wood:basic)
  mesh.position.set(x,y,z);mesh.rotation.set(rx,ry,rz);mesh.scale.set(w,h,d);mesh.updateMatrix()
  let g=shape.index?shape.toNonIndexed():shape.clone()
  g.deleteAttribute('uv');g.deleteAttribute('bakeUV')
  g.applyMatrix4(mesh.matrix)
  if(lit){
   let kind=1
   if(w>1000&&h>500||c===wall||c===0x424452)kind=2
   if(y<-475&&y>-500||c===0x954b33)kind=3
   if(c===dark||shape===tube&&z<-90)kind=4
   if(shape===orb)kind=5
   if(h>85&&h<160&&d===100)kind=6
   surface(g,kind)
  }
  const col=new T.Color(c),n=g.attributes.position.count,cols=new Float32Array(n*3)
  for(let i=0;i<n;i++)col.toArray(cols,3*i)
  g.setAttribute('color',new T.BufferAttribute(cols,3))
  let key=root.id+'-'+lit
  if(!batches.has(key))batches.set(key,{root,mat:mesh.material,arr:[]})
  batches.get(key).arr.push(g)
 }
 const box=new T.BoxGeometry(),orb=new T.SphereGeometry(1,12,9),tube=new T.CylinderGeometry(1,1,1,20)
 const block=(...p)=>item(box,...p),round=(c,x,y,z,w,h,d,...p)=>item(geo.joinery,c,x,y,z,w/100,h/100,d/100,...p)
 const unlit=(...p)=>block(...p,0,0,0,false)
 const beam=(c,x,y,z,w,h,d,...p)=>item(geo.sash,c,x,y,z,w/30,h/600,d/44,...p)
 const dark=0x1f2129,oak=0x965136,wall=0x263844
 // Recessed double sash and deep timber reveal
 block(wall,356,140,-578,1288,1280,66)
 block(wall,-957,140,-578,86,1280,66)
 block(0x424452,-601,-254,-578,626,492,66)
 block(wall,-601,700,-578,626,160,66)
 for(let x of [-914,-288,-606]) {
  beam(0x482920,x,309,-529,34,658,85)
  beam(0xb56a3c,x+9,309,-484,7,662,9)
  beam(0x251a20,x-13,309,-487,6,662,7)
 }
 for(let y of [-6,492,624]){
  round(0x542e26,-601,y,-528,660,23,79)
  round(0xbe764c,-601,y+9,-485,667,6,12)
 }
 round(oak,-601,-22,-487,707,35,202)
 round(0x281922,-601,-45,-502,678,10,129)
 const slats=[]
 const bamboo=new T.MeshStandardMaterial({color:0x724332})
 for(let i=0;i<21;i++){
  let m=new T.Mesh(geo.blind,bamboo);rear.add(m);slats.push(m)
 }
 const drop={value:0}
 const breeze={value:0}
 wood.onBeforeCompile=((original)=>shader=>{original(shader);shader.uniforms.drop=drop;shader.fragmentShader='uniform float drop;\n'+shader.fragmentShader.replace('float shade=.24','sun*=1.-.9*drop;float shade=.24').replace('warm*.19','warm*.19*(1.-drop)')})(wood.onBeforeCompile)
 for(let x of [-869,-342])block(0x302126,x,563,-433,3,129,3)
 const cord=new T.Group()
 cord.position.set(-321,616,-422);rear.add(cord)
 const line=new T.Mesh(new T.CylinderGeometry(1.5,1.5,416,6),new T.MeshStandardMaterial({color:0x49342c}))
 line.position.y=-208;cord.add(line)
 const knob=new T.Mesh(orb,new T.MeshStandardMaterial({color:0xb76635}));knob.scale.set(7,15,7);knob.position.y=-416;cord.add(knob)
 // Distant sky, drifting atmospheric layers and the sunset disc
 root=city
 let sky=new T.Mesh(new T.PlaneGeometry(6900,4000),new T.ShaderMaterial({
 uniforms:{clock:{value:0},skyMap:{value:hdrTexture}},vertexShader:`varying vec2 p;void main(){p=position.xy;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
 fragmentShader:`varying vec2 p;uniform float clock;uniform sampler2D skyMap;
 void main(){
  vec3 d=normalize(vec3((p.x+580.)/1000.,(p.y-180.)/950.,-1.));
  vec2 uv=vec2(atan(d.z,d.x)*.15915494+.5,1.-(asin(clamp(d.y,-1.,1.))*.31830989+.5));
  vec3 c=texture2D(skyMap,uv).rgb;
  gl_FragColor=vec4(c,1.);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
 }
 `}))
 sky.position.z=-1660;city.add(sky)
 for(let x of [-952,-415]){
  unlit(0x261e29,x,-25,-718,8,392,9)
  for(let y of [124,158])unlit(0x251a25,x,y,-718,67,5,9)
 }
 for(let j=0;j<3;j++){
  let pts=[]
  for(let i=0;i<51;i++){let t=i/50;pts.push(new T.Vector3(-952+t*537,158-j*16-49*Math.sin(t*Math.PI),-718))}
  city.add(new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(pts),40,1.1,4,false),new T.MeshBasicMaterial({color:0x271b24})))
 }
 root=rear
 // A small potted plant with a separate stem for each blade
 function plant(x,y,z,s){
  item(geo.pot,0xbc5631,x,y,z,s,s,s,-Math.PI/2)
  item(tube,0x37211f,x,y+68*s,z,47*s,3,47*s)
  for(let i=0;i<19;i++){
   let a=rand()*6.28,b=(rand()-.5)*2.5,len=(56+rand()*62)*s
   let v=new T.Vector3(Math.sin(b)*Math.cos(a),Math.cos(b),Math.sin(b)*Math.sin(a))
   let r=new T.Euler().setFromQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),v))
   item(orb,[0x265039,0x548341,0x1b4a3e,0x9a913f][i%4],x+v.x*len,y+65*s+v.y*len,z+v.z*len,13*s,len,7*s,r.x,r.y,r.z)
  }
 }
 // Plant is added as a textured glTF below.
 // Floorboards, skirting and woven rug
 root=floor
 for(let i=0;i<21;i++)block([0x774638,0x734232,0x794439][i%3],0,-510,-550+i*92,2000,34,91)
 round(0x3d2627,0,-491,187,1340,5,975)
 round(0x814334,0,-487,187,1294,4,927)
 round(0x28343a,0,-484,187,1247,3,878)
 for(let i=0;i<4;i++)for(let side of [-1,1])block(i===2?0x975640:0x43565b,0,-481,187+side*(411-i*13),1220,1,5)
 for(let x of [-334,350])for(let z of [-195,302])round(dark,x,-491,z,62,18,58)
 for(let x of [-334,350])round(dark,x,-431,55,28,26,505)
 for(let x of [-334,350])round(0x142129,x,-479,55,61,2,526)
 root=left;block(0x623e36,-1016,140,356,34,1280,1820)
 root=right;block(0x23404b,1016,140,356,34,1280,1820)
 root=front;block(0x26333e,0,140,1278,2040,1280,40)
 root=rear;block(0x522d26,0,-455,-536,2000,72,28)
 for(let i=0;i<30;i++)block(0x2a3136,-980+i*67,-295,-540,3,323,11)
 round(oak,0,-131,-530,2000,19,40)
 // Record cabinet and book spines
 const inks=[0x944a31,0xbba474,0x18394b,0x587577,0x48282d,0xb87532]
 function books(x,y,z,n){
  for(let i=0;i<n;i++){
   let w=13+rand()*26,h=89+rand()*65
   round(inks[i%6],x+w/2,y+h/2,z,w-1,h,100)
   for(let yy of [12,20,h-16])block(0xd2aa72,x+w/2,y+yy,z+50,w*.68,3,2)
   x+=w
  }
 }
 for(let x of [506,925])round(oak,x,-50,-373,28,878,311)
 for(let y of [-467,-253,-41,167,376])round(0x85452d,714,y,-375,431,28,315)
 for(let y of [-452,-239,181])books(530,y,-300,11)
 books(530,-27,-300,4)
 for(let i=0;i<5;i++)round(inks[5-i],779,-15+i*23,-307,172-i*9,22,124)
 for(let i=0;i<5;i++)round(0xd5b78d,779,-15+i*23,-244,159-i*9,13,3)
 // A glass digital clock references the Clockit project.
 const clockCanvas=document.createElement('canvas');clockCanvas.width=768;clockCanvas.height=384
 const cx=clockCanvas.getContext('2d'),clockTexture=new T.CanvasTexture(clockCanvas)
 clockTexture.colorSpace=T.SRGBColorSpace;clockTexture.anisotropy=4
 round(0x1a2024,-107,492,-526,252,140,25)
 round(0x303a3b,-107,492,-510,244,132,9)
 const clockFace=new T.Mesh(new T.PlaneGeometry(228,116),new T.MeshBasicMaterial({map:clockTexture}))
 clockFace.position.set(-107,492,-503);rear.add(clockFace)
 let clockMinute=-1
 function updateClock(){
  const now=new Date();let minute=Math.floor(now.getTime()/60000)
  if(minute===clockMinute)return
  clockMinute=minute
  cx.fillStyle='#101e21';cx.fillRect(0,0,768,384)
  let g=cx.createLinearGradient(0,0,768,384);g.addColorStop(0,'#243f3e');g.addColorStop(1,'#101a1f');cx.fillStyle=g;cx.fillRect(0,0,768,384)
  cx.fillStyle='#a5cec2';cx.font='500 42px sans-serif';cx.fillText('clockit',45,62)
  cx.fillStyle='#f4f7ee';cx.font='500 174px sans-serif'
  cx.fillText(now.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}),40,230)
  cx.fillStyle='#b9d0c7';cx.font='36px sans-serif';cx.fillText(now.toLocaleDateString([],{weekday:'long',month:'short',day:'numeric'}),45,308)
  clockTexture.needsUpdate=true
 }
 updateClock()
  // Plant is added as a textured glTF below.
 // Analogue speaker and a second stack of LPs
 round(0x6d3b2d,-786,-308,-283,287,369,310)
 round(dark,-786,-308,-125,266,345,14)
 for(let [y,r] of [[-215,46],[-378,88]]){
  for(let [z,f,c] of [[-114,1,0x626064],[-108,.91,0x15181c],[-103,.74,0x363333],[-98,.37,0x141318]])item(tube,c,-786,y,z,r*f,9,r*f,Math.PI/2)
 }
 books(-915,-122,-211,7)
 // Framed graphic print on the wall and a real neon tube
 round(dark,208,358,-526,315,397,30)
 round(0xd1af86,208,358,-509,289,369,6)
 // A physical glazed frame containing a miniature, dark project board.
 const art=document.createElement('canvas');art.width=1024;art.height=1280
 const q=art.getContext('2d')
 const image=(url)=>new Promise(resolve=>{let i=new Image();i.onload=()=>resolve(i);i.onerror=()=>resolve(null);i.src=url})
 function drawProjectArt(ims){
  q.fillStyle='#10191e';q.fillRect(0,0,1024,1280)
  let grad=q.createLinearGradient(0,0,1024,1280);grad.addColorStop(0,'#17282e');grad.addColorStop(1,'#0b1117');q.fillStyle=grad;q.fillRect(0,0,1024,1280)
  q.fillStyle='#b4d8d2';q.font='500 48px sans-serif';q.fillText('SELECTED WORK',80,122)
  q.fillStyle='#f6f3e9';q.font='600 82px sans-serif';q.fillText('Things I build',80,218)
  q.strokeStyle='#536166';q.beginPath();q.moveTo(80,265);q.lineTo(944,265);q.stroke()
  let data=[['Prodit','Productivity',ims[0]],['Rosit','Personal journal',ims[1]],['ProtoPen','Creative tools',null],['Allegra','Music experience',null]]
  data.forEach(([name,subtitle,img],i)=>{
   let x=80+(i%2)*445,y=318+Math.floor(i/2)*430
   q.fillStyle='#1c2b30';q.beginPath();q.roundRect(x,y,397,375,22);q.fill()
   q.fillStyle='#293c3d';q.beginPath();q.roundRect(x+25,y+25,105,105,23);q.fill()
   if(img)q.drawImage(img,x+27,y+27,101,101)
   else if(name==='ProtoPen'){q.strokeStyle='#c8ebff';q.lineWidth=9;q.lineCap='round';q.beginPath();q.moveTo(x+55,y+97);q.bezierCurveTo(x+45,y+52,x+95,y+46,x+99,y+73);q.bezierCurveTo(x+102,y+91,x+75,y+100,x+76,y+76);q.stroke()}
   else {q.fillStyle='#e5b691';q.font='700 70px serif';q.fillText('A',x+52,y+107)}
   q.fillStyle='#f1eee8';q.font='600 44px sans-serif';q.fillText(name,x+27,y+205)
   q.fillStyle='#9aafb0';q.font='32px sans-serif';q.fillText(subtitle,x+27,y+259)
  })
 }
 const artTexture=new T.CanvasTexture(art);artTexture.colorSpace=T.SRGBColorSpace;artTexture.anisotropy=4
 drawProjectArt([null,null])
 Promise.all([image(logos.prodit),image(logos.rosit)]).then(img=>{drawProjectArt(img);artTexture.needsUpdate=true})
 const board=new T.Mesh(new T.PlaneGeometry(248,320),new T.MeshBasicMaterial({map:artTexture}))
 board.position.set(208,358,-500);rear.add(board);window.projectBoard=board
 const boardGlass=new T.Mesh(new T.PlaneGeometry(248,320),new T.MeshPhysicalMaterial({color:0xd4ece6,transparent:true,opacity:.075,roughness:.17,clearcoat:.8,depthWrite:false}))
 boardGlass.position.set(208,358,-498);rear.add(boardGlass)
  round(dark,401,197,-500,23,470,19)
 unlit(0x6efffa,400,197,-488,10,451,8)
 // Low stool beside the desk
 root=floor
 for(let x of [565,720])for(let z of [235,395])round(0x7a4125,x,-357,z,25,277,25)
 item(tube,0x412723,643,-223,315,148,25,148)
 item(tube,0x954b33,643,-199,315,146,32,146)
 for(let {root,mat,arr} of batches.values()){
  const g=mergeGeometries(arr);let m=new T.Mesh(g,mat);root.add(m)
  for(let a of arr)a.dispose()
 }
 
 // Subtle reflected room light on the window, leaving the city visible.
 const glassMaterial=new T.MeshPhysicalMaterial({color:0xc2d7d6,metalness:0,roughness:.12,clearcoat:.8,clearcoatRoughness:.15,transparent:true,opacity:.12,depthWrite:false,side:T.DoubleSide,envMapIntensity:.7})
 const glazing=new T.Mesh(new T.PlaneGeometry(618,610),glassMaterial)
 glazing.position.set(-601,308,-550);glazing.renderOrder=3;rear.add(glazing)

 // Photographed-material glTF assets are embedded in the HTML for local use.
 const assetLoader=new GLTFLoader()
 window.roomAssetStatus={pending:4,loaded:[],errors:[]}
 function model(asset,name,placements,parent,cityMask=false){
  assetLoader.parse(JSON.stringify(asset),'',result=>{
   let original=result.scene
   original.updateMatrixWorld(true)
   let box=new T.Box3().setFromObject(original),size=new T.Vector3(),center=new T.Vector3()
   box.getSize(size);box.getCenter(center)
   if(!size.y||!Number.isFinite(size.y)){window.roomAssetStatus.errors.push(name+': empty bounds');window.roomAssetStatus.pending--;return}
   for(const [x,y,z,height,rotation] of placements){
    let object=original.clone(true),wrap=new T.Group(),scale=height/size.y
    object.position.set(-center.x*scale,-box.min.y*scale,-center.z*scale)
    object.scale.setScalar(scale)
    wrap.position.set(x,y,z);wrap.rotation.y=rotation
    wrap.add(object)
    object.traverse(m=>{
     if(!m.isMesh)return
     m.castShadow=true;m.receiveShadow=true
     if(cityMask){
      m.material=m.material.clone()
      Object.assign(m.material,{stencilWrite:true,stencilRef:1,stencilFunc:T.EqualStencilFunc})
     }
    })
    parent.add(wrap)
   }
   window.roomAssetStatus.loaded.push(name);window.roomAssetStatus.pending--;window.requestDeskRedraw?.()
  },error=>{window.roomAssetStatus.errors.push(name+': '+String(error));window.roomAssetStatus.pending--})
 }
 model(plantAsset,'plant',[[-807,-1,-454,178,.12],[765,390,-330,195,-.3]],rear)
 model(lampAsset,'lamp',[[-314,-53,134,300,-.4]],rear)
 model(booksAsset,'books',[[658,388,-355,120,.2]],rear)
 model(cityAsset,'city',[[-1080,-410,-1120,700,.04],[-700,-410,-1100,700,0],[-320,-410,-1140,700,-.04]],city,true)
 // A compact sleeping corner, kept as real geometry in the same room.
 const bed=new T.Group();floor.add(bed)
 function bedPart(c,x,y,z,w,h,d,r=.72){
  let m=new T.Mesh(geo.joinery,new T.MeshStandardMaterial({color:c,roughness:r}))
  m.position.set(x,y,z);m.scale.set(w/100,h/100,d/100);m.castShadow=m.receiveShadow=true;bed.add(m);return m
 }
 bedPart(0x573628,-715,-425,735,410,105,670)
 for(let x of [-885,-545])for(let z of [445,1025])bedPart(0x3c2923,x,-473,z,48,55,45)
 bedPart(0x714a35,-715,-300,408,430,310,48)
 bedPart(0xd3c8b2,-715,-351,735,392,85,635,.96)
 bedPart(0x8a9a90,-715,-299,790,396,38,488,.94)
 bedPart(0xe5d9c8,-715,-284,486,340,49,126,.98)
 bedPart(0x856b59,-715,-274,944,398,25,130,.98)
 // A side table, drawer face and warm night lamp.
 bedPart(0x684533,-425,-410,955,180,145,190)
 bedPart(0x997259,-425,-354,1053,158,58,8)
 bedPart(0x171b1a,-425,-352,1060,26,8,5,.35)
 const lampBulb=new T.PointLight(0xffc27d,24000,520,2);lampBulb.position.set(-425,-260,955);floor.add(lampBulb)
 const shade=new T.Mesh(new T.CylinderGeometry(35,64,95,24,1,true),new T.MeshStandardMaterial({color:0xe5c8a1,roughness:.92,side:T.DoubleSide,emissive:0x754124,emissiveIntensity:.25}))
 shade.position.set(-425,-269,955);floor.add(shade)
 bedPart(0x434036,-425,-328,955,14,64,14,.4)
 bedPart(0x5b4b3c,-425,-359,955,63,8,63,.4)
  // Limit the exterior to the window opening at every camera angle.
 const opening=new T.Mesh(new T.PlaneGeometry(627,630),new T.MeshBasicMaterial({colorWrite:false,depthWrite:false,stencilWrite:true,stencilRef:1,stencilFunc:T.AlwaysStencilFunc,stencilZPass:T.ReplaceStencilOp}))
 opening.position.set(-601,308,-553);opening.renderOrder=-10;rear.add(opening)
 const flock=[]
 for(let j=0;j<0;j++){
  const bird=new T.Group()
  for(let k of [-1,1]){
   let wing=new T.Mesh(new T.ConeGeometry(1.65,15,4).rotateZ(-Math.PI*.5).translate(7.5,0,0),new T.MeshBasicMaterial({color:0x492936}))
   wing.scale.x=k;bird.add(wing)
  }
  city.add(bird);flock.push(bird)
 }
 city.traverse(m=>{if(m.isMesh){m.material=m.material.clone();Object.assign(m.material,{stencilWrite:true,stencilRef:1,stencilFunc:T.EqualStencilFunc})}})
 return (az,time,closed,walk=false)=>{
  drop.value=closed;breeze.value=time
  for(let [j,bird] of flock.entries()){
   const phase=time*.85+j*1.1
   bird.position.set(-1160+(time*55+290)%1150-j*31,244+Math.sin(phase)*9+Math.abs(j-2)*17,-1120-j*14)
   const flap=.25+.52*Math.sin(phase*6.3)*(.5+.5*Math.sin(time*1.1+j))
   bird.children[0].rotation.z=-flap;bird.children[1].rotation.z=flap
  }
  cord.rotation.z=.008*Math.sin(time*1.15)+.035*Math.sin(6*closed)*Math.sin(Math.PI*closed)
  cord.scale.y=1-.23*closed
  updateClock()
  for(let [i,m] of slats.entries()){
   m.position.set(-602,625-i*(6.2+23.8*closed),-454);m.rotation.x=.018+1.1*closed
  }
  sky.material.uniforms.clock.value=time
  rear.visible=city.visible=walk||Math.cos(az)>.025
  front.visible=walk||Math.cos(az)<-.025
  left.visible=walk||Math.sin(az)>-.13
  right.visible=walk||Math.sin(az)<.13
 }
}
