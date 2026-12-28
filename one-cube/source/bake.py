import sys,json,numpy as np
from pathlib import Path
sys.path.insert(0,'../bakepkg')
from embreex.rtcore_scene import EmbreeScene
from embreex.mesh_construction import TriangleMesh
from scipy.ndimage import gaussian_filter
def read(n):return json.loads(Path(n+'.json').read_text())
parts,inst=read('desk'),read('instances')
tris=[];rects=[];lookup=[]
for idx,(name,trans) in enumerate(inst):
 m=np.array(trans).reshape(4,4).T
 v=np.array(parts[name]['v']).reshape(-1,3);w=v@m[:3,:3].T+m[:3,3]
 tris.append(w[np.array(parts[name]['a']).reshape(-1,3)])
 size=np.ptp(v,axis=0)*np.linalg.norm(m[:3,:3],axis=0)
 lookup.append([])
 for face in range(6):
  axis=face%3;u=(axis+1)%3;b=(axis+2)%3
  res=.48 if name=='desk' else .74 if face<3 else .29
  W,H=[int(np.ceil(s*res))+1 for s in (size[u],size[b])]
  lookup[-1].append(None)
  rects.append((H,W,idx,face,m,v.min(0),v.max(0)))
scene=EmbreeScene();mesh=TriangleMesh(scene,np.concatenate(tris).astype('f'))
x=y=row=0;N=2048
atlas=np.ones((N,N),dtype='f')
P=[];D=[];chunks=[]
for h,w,i,f,m,lo,hi in sorted(rects,key=lambda r:-r[0]):
 if x+w+6>N:x=0;y+=row;row=0
 row=max(row,h+6);assert y+h+6<N
 u=(f+1)%3;b=(f+2)%3;a=f%3
 lookup[i][f]=[x+3,y+3,w,h]
 p=np.zeros((h,w,3));p[:,:,u]=np.linspace(lo[u],hi[u],w)[None,:];p[:,:,b]=np.linspace(lo[b],hi[b],h)[:,None];p[:,:,a]=hi[a] if f<3 else lo[a]
 n=m[:3,a]/np.linalg.norm(m[:3,a])*(1 if f<3 else -1)
 P.append(p.reshape(-1,3)@m[:3,:3].T+m[:3,3]+n*.22)
 D.append(np.tile(n,(h*w,1)));chunks.append((x,y,h,w));x+=w+6
P=np.concatenate(P).astype('f');D=np.concatenate(D).astype('f');out=np.zeros(len(P))
print('baking',len(P),'texels',flush=True)
rng=np.random.default_rng(5)
for start in range(0,len(P),65536):
 sl=slice(start,start+65536);p=P[sl];d=D[sl];count=32
 for k in range(count):
  z=2*(k+.5)/count-1;theta=k*2.39996;v=np.sqrt(1-z*z)
  ray=d+np.array([np.cos(theta)*v,np.sin(theta)*v,z],dtype='f')
  ray/=np.maximum(.0001,np.linalg.norm(ray,axis=1)[:,None])
  dist=scene.run(p,ray,query='DISTANCE')
  out[sl]+=1-np.exp(-dist/34)
out/=count
j=0
for x,y,h,w in chunks:
 patch=out[j:j+w*h].reshape(h,w);j+=w*h
 atlas[y:y+h+6,x:x+w+6]=np.pad(gaussian_filter(patch,.52),3,mode='edge')
Path('uv.json').write_text(json.dumps(lookup))
Path('ao.bin').write_bytes(np.round(atlas*255).astype('uint8').tobytes())
print('done',atlas.min(),atlas.mean())
