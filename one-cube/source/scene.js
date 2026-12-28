import * as T from 'three'
import body from './body.obj'
import tile from './tile.obj'
function geometry(src){
 let v=[],a=[]
 for(let l of src.split('\n')){let [op,...ar]=l.trim().split(/\s+/);if(op==='v')v.push(ar.map(Number));if(op==='f'){let ids=ar.map(s=>parseInt(s)-1);for(let i=2;i<ids.length;i++)a.push(...v[ids[0]],...v[ids[i-1]],...v[ids[i]])}}
 let g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(a,3));g.computeVertexNormals();return g
}
window.makeScene=(cv,colors)=>{
const renderer=new T.WebGLRenderer({canvas:cv,antialias:true,alpha:true,preserveDrawingBuffer:true})
const scene=new T.Scene(),camera=new T.PerspectiveCamera(26,1,.1,1500)
camera.position.z=280;scene.position.y=2.4
const group=new T.Group();scene.add(group)
const shell=geometry(body),cap=geometry(tile)
const dark=new T.MeshStandardMaterial({color:0x15161b,roughness:.49})
const mats=colors.map(c=>new T.MeshStandardMaterial({color:c,roughness:.56,metalness:.01}))
const blocks=[],caps=[]
for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)for(let k=-1;k<=1;k++){
 if(!i&&!j&&!k)continue
 let b=new T.Mesh(shell,dark);b.userData.coord=[i,j,k];group.add(b);blocks.push(b)
}
for(let i=0;i<54;i++){let b=new T.Mesh(cap,mats[0]);caps.push(b);group.add(b)}
scene.add(new T.HemisphereLight(0xefefff,0xc9bdff,1.34))
function lamp(c,p,x,y,z){let l=new T.DirectionalLight(c,p);l.position.set(x,y,z);scene.add(l);return l}
lamp(0xfffbf5,1.76,-4,7,5);lamp(0xb6d6ff,1.14,5,1,4);lamp(0xabacff,1.85,1,4,-5)
const front=new T.Vector3(0,0,1),tmp=new T.Vector3(),r=new T.Quaternion(),axis=new T.Vector3()
return (stickers,yaw,pitch,n,angle)=>{
 let w=cv.clientWidth,h=cv.clientHeight;if(!w||!h)return
 let d=Math.min(2.5,Math.max(1.5,devicePixelRatio))
 if(cv.width!==Math.floor(w*d)||cv.height!==Math.floor(h*d)){renderer.setPixelRatio(d);renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()}
 group.rotation.set(pitch,yaw,0,'XYZ')
 if(n)r.setFromAxisAngle(axis.fromArray(n),angle)
 function place(b,p){b.position.fromArray(p).multiplyScalar(19.25);if(n&&tmp.fromArray(p).dot(axis)===1){b.position.applyQuaternion(r);b.quaternion.premultiply(r)}}
 for(let b of blocks){b.quaternion.identity();place(b,b.userData.coord)}
 stickers.forEach((s,i)=>{let b=caps[i];b.material=mats[s.f];b.quaternion.setFromUnitVectors(front,tmp.fromArray(s.n));place(b,s.p);b.translateZ(9.96)})
 renderer.render(scene,camera)
}
}
import './desk.js'
