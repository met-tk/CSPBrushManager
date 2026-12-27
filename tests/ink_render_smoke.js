// Run with node tests/ink_render_smoke.js. All samples are synthetic color patches.
'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const source=fs.readFileSync(path.join(__dirname,'../ui/app.js'),'utf8')
const code=source.slice(source.indexOf('function inkNeedsGround('),source.indexOf('function createPaintPad('))
const {compositeInk,inkNeedsGround}=vm.runInNewContext(code+'\n;({compositeInk,inkNeedsGround})')

// CSP 5.1.0. Same underlying color, 100% and 41% layer coverage, then
// a different color at 65% brush density and 60% stroke opacity.
const tests=[
 {bottom:[70,176,206,255],ink:[185,79,154,255],opacity:.70,rows:[
  [0,151,108,170,255],
  [1,70,108,170,255],
  [2,57,90,149,255],
  [3,21,53,184,255],
  [4,21,53,135,255],
  [5,21,121,98,255],
  [6,151,108,170,255],
  [7,151,176,206,255],
  [8,164,193,227,255],
  [9,200,231,240,255],
  [10,142,224,255,255],
  [11,200,231,240,255],
  [12,200,231,255,255],
  [13,70,176,206,255],
  [14,92,154,214,255],
  [15,90,161,210,255],
  [16,128,129,214,255],
  [17,111,142,240,255],
  [18,151,108,240,255],
  [19,102,163,206,255],
  [20,21,231,240,255],
  [21,102,121,98,255],
  [22,128,155,139,255],
  [23,183,120,196,255],
  [24,81,171,196,255],
  [25,170,128,189,255],
  [26,50,156,186,255],
  [27,70,176,206,76],
  [29,70,176,206,255],
  [31,185,79,154,179],
  [32,39,145,175,255],
  [33,101,207,237,255],
  [34,70,176,206,255]]},
 {bottom:[70,176,206,105],ink:[185,79,154,255],opacity:.70,rows:[
  [0,168,94,162,210],
  [1,163,94,162,210],
  [2,121,84,151,210],
  [3,21,53,184,105],
  [4,103,65,145,210],
  [5,10,148,100,210],
  [6,151,108,170,105],
  [7,151,176,206,105],
  [8,164,193,227,105],
  [9,200,231,240,105],
  [10,142,224,255,105],
  [11,200,231,240,105],
  [12,200,231,255,105],
  [13,70,176,206,105],
  [14,92,154,214,105],
  [15,90,161,210,105],
  [16,192,144,234,210],
  [17,111,142,240,105],
  [18,151,108,240,105],
  [19,102,163,206,105],
  [20,21,231,240,105],
  [21,16,148,100,210],
  [22,99,165,120,210],
  [23,183,120,196,105],
  [24,81,171,196,105],
  [25,170,128,189,105],
  [26,46,152,182,210],
  [27,70,176,206,31],
  [29,128,128,180,210],
  [31,185,79,154,179],
  [32,39,145,175,105],
  [33,101,207,237,105],
  [34,185,79,154,179]]},
 {bottom:[74,96,35,105],ink:[42,187,235,166],opacity:.60,rows:[
  [0,54,152,157,163],
  [1,54,152,114,163],
  [2,46,122,105,163],
  [3,45,74,28,105],
  [4,29,112,101,163],
  [5,113,39,14,163],
  [6,74,96,35,105],
  [7,74,131,113,105],
  [8,86,141,114,105],
  [9,79,158,121,105],
  [10,78,134,54,105],
  [11,90,158,121,105],
  [12,90,169,127,105],
  [13,62,131,113,105],
  [14,55,114,47,105],
  [15,60,107,54,105],
  [16,65,172,161,163],
  [17,45,129,108,105],
  [18,45,142,119,105],
  [19,74,105,105,105],
  [20,45,158,121,105],
  [21,113,39,57,163],
  [22,128,97,73,163],
  [23,64,96,64,105],
  [24,72,100,21,105],
  [25,45,102,80,105],
  [26,114,136,75,163],
  [27,74,96,35,64],
  [29,63,129,107,163],
  [31,51,163,181,136],
  [32,65,87,26,105],
  [33,83,105,44,105],
  [34,74,96,35,105]]}
]
for(const {bottom,ink,opacity,rows} of tests){
 for(const [mode,...sample] of rows){
   const pixels=new Uint8ClampedArray([...bottom,...bottom])
   compositeInk(mode,pixels,new Uint8ClampedArray([...ink,100,0,0,0]),opacity)
   for(let i=0;i<4;i++)assert.ok(Math.abs(pixels[i]-sample[i])<=2,JSON.stringify({mode,bottom,ink,actual:Array.from(pixels.slice(0,4)),sample}))
   assert.deepEqual(Array.from(pixels.slice(4)),bottom)
   const clear=new Uint8ClampedArray(4)
   compositeInk(mode,clear,ink,opacity)
   assert.equal(clear[3]===0,inkNeedsGround(mode)||mode===27,'transparent layer, mode '+mode)
 }
}
for(const [opacity,step] of [[1,64],[.5,16],[.25,4]]){
 for(const [mode,sign] of [[32,-1],[33,1]]){
   const pixels=new Uint8ClampedArray([70,176,206,105])
   compositeInk(mode,pixels,[40,62,71,255],opacity)
   assert.deepEqual(Array.from(pixels),[70+sign*step,176+sign*step,Math.min(255,206+sign*step),105])
 }
}
console.log('PASS 33 brush ink modes on opaque, translucent and clear layers, including density and burn')
