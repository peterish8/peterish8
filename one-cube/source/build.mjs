import fs from 'node:fs'
import {buildSync} from 'esbuild'
import {exportMesh} from 'sculta-3d'
import './cad.mjs'
for(const n of ['body','tile']) fs.writeFileSync(n+'.obj',await exportMesh(fs.readFileSync(n+'.sculta','utf8'),'obj',{strict:true}))
const js=buildSync({entryPoints:['scene.js'],loader:{'.obj':'text','.bin':'binary'},bundle:true,minify:true,write:false}).outputFiles[0].text
for(const file of ['demo','shared'])fs.writeFileSync(file+'-built.html',fs.readFileSync(file+'.html','utf8').replace('/* BUNDLE_HERE */',()=>js))
