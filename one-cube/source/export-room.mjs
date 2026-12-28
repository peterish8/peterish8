import fs from 'node:fs'
import * as T from 'three'
import {studio} from './room.js'
const geo={}
for(let [id,{v,a}] of Object.entries(JSON.parse(fs.readFileSync('desk.json')))){
 let g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(v,3));g.setIndex(a);g=g.toNonIndexed();g.computeVertexNormals();geo[id]=g
}
globalThis.recordRoom=[]
studio(new T.Scene(),geo)
fs.writeFileSync('room-triangles.json',JSON.stringify(globalThis.recordRoom))
