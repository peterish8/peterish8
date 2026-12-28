import fs from 'node:fs'
import * as T from 'three'
const parts=JSON.parse(fs.readFileSync('desk.json'))
const src=fs.readFileSync('desk.js','utf8')
const scene=new T.Scene()
new Function('T','scene','parts',src.slice(src.indexOf('const geo='),src.indexOf('const atlas=')))(T,scene,parts)
scene.updateMatrixWorld()
fs.writeFileSync('instances.json',JSON.stringify(scene.children.map(m=>[m.userData.id,m.matrixWorld.elements])))
console.log(scene.children.length)
