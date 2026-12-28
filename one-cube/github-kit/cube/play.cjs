const fs=require('node:fs')
const read=file=>JSON.parse(fs.readFileSync(file,'utf8'))
const state=read('cube/state.json')
const keys='RUFLDB',colors=['#e92722','#fffef9','#00b56a','#ff7011','#ffdb16','#176aed']
const axis=[[1,0,0],[0,1,0],[0,0,1],[-1,0,0],[0,-1,0],[0,0,-1]],right=[axis[5],axis[0],axis[0],axis[2],axis[0],axis[3]],up=[axis[1],axis[5],axis[1],axis[1],axis[2],axis[1]]
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),add=(...a)=>a.reduce((s,b)=>s.map((x,i)=>x+b[i])),mul=(a,k)=>a.map(x=>x*k)
function rot(p,n,a){let [x,y,z]=p,[i,j,k]=n,c=Math.cos(a);return add(mul(p,c),mul([j*z-k*y,k*x-i*z,i*y-j*x],Math.sin(a)),mul(n,dot(p,n)*(1-c)))}
let stickers=[],turns=[],round=0,yaw=-.68,pitch=.49,busy=false,instant=false,chosen,won=false
function reset(){stickers=[];turns=[];round++;won=false;axis.forEach((n,f)=>{for(let x=-1;x<=1;x++)for(let y=-1;y<=1;y++)stickers.push({n,p:add(n,mul(right[f],x),mul(up[f],y)),f})})}
function apply(m,user){const n=axis[keys.indexOf(m[0])],r=v=>rot(v,n,(m.length>1?1:-1)*Math.PI/2).map(Math.round);for(let s of stickers)if(dot(s.p,n)===1){s.p=r(s.p);s.n=r(s.n)}turns.push({m,user});won=stickers.every(s=>dot(s.n,axis[s.f])===1)}
function view(p){return rot(rot(p,axis[1],yaw),axis[0],pitch)}

function load(){reset();for(let m of state.moves)apply(m,'')}
load()
if(process.env.GITHUB_EVENT_PATH){
 const {issue}=read(process.env.GITHUB_EVENT_PATH)
 const match=/^One Cube \/ (\d+) \/ ([RUFLDB]'?)$/.exec(issue.title)
 if(!match||Number(match[1])!==state.revision)return
 const m=match[2]
 apply(m,'');state.moves.push(m);state.revision++
 state.last={move:m,player:issue.user.login,issue:issue.number}
 if(won){
 state.solver=state.last;state.round++
 state.moves=['U','R',"F'",'D','B',"R'"];load()
 }
 fs.writeFileSync('cube/state.json',JSON.stringify(state,null,2)+'\n')
 fs.appendFileSync(process.env.GITHUB_OUTPUT,'valid=yes\n')
}
let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 340"><rect width="840" height="340" fill="#101327" rx="16"/><g fill="#e0e6ff"><text x="36" y="58" font-family="monospace" font-size="15">ONE CUBE / ROUND '+state.round+' / TURN '+state.revision+'</text><text x="33" y="147" font-family="Georgia" font-size="62">Your move.</text><text x="36" y="206" font-family="sans-serif" font-size="18">Rotate the cube and propose a turn ↗</text>'
if(state.last)svg+='<text x="36" y="280" font-family="monospace" font-size="15">Last: '+state.last.move+' by @'+state.last.player.replace(/[^A-Za-z0-9_-]/g,'')+'</text>'
for(let s of stickers){
if(view(s.n)[2]<0)continue
const f=axis.findIndex(n=>dot(n,s.n)===1)
const pts=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y])=>{let [i,j]=view(add(s.p,mul(s.n,.5),mul(right[f],x*.5),mul(up[f],y*.5)));return [642+i*55,169-j*55].join(',')})
svg+='<polygon points="'+pts.join(' ')+'" fill="'+colors[s.f]+'" stroke="#0b0e21" stroke-width="4" stroke-linejoin="round"/>'
}
fs.writeFileSync('cube/board.svg',svg+'</g></svg>')
