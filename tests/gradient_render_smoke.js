// Run with node tests/gradient_render_smoke.js. No browser or CSP profile required.
'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const vm=require('node:vm')
const source=fs.readFileSync(path.join(__dirname,'../ui/app.js'),'utf8')
const code=source.slice(source.indexOf('function createMixer('),source.indexOf('function rampStyle('))
const {colorRamp,renderGradient}=vm.runInNewContext(code+'\n;({colorRamp,renderGradient})')
const stops=[{pos:0,ref:1,alpha:1,curve:[]},{pos:1,ref:2,alpha:1,curve:[]}]
const ramp=a=>colorRamp(a,[0,0,0],[255,255,255])
const origin={x:8.5,y:8.5},edge={x:16.5,y:8.5}

function draw(settings={},end=edge,shift=false,lut=ramp(stops),width=25,height=25){
 const pixels=new Uint8ClampedArray(width*height*4)
 const ctx={
   canvas:{width,height},
   createImageData(w,h){
     assert.ok(w*h*4<=1024*1024)
     return {data:new Uint8ClampedArray(w*h*4)}
   },
   putImageData(tile,x,y,sx,sy,w,h){
     assert.deepEqual([x,sx,sy,w],[0,0,0,width])
     pixels.set(tile.data.subarray(0,w*h*4),y*width*4)
   }
 }
 const changed=renderGradient(ctx,{shape:0,repeat:0,center:true,...settings},lut,origin,end,shift)
 const pixel=(x,y=8)=>Array.from(pixels.slice((y*width+x)*4,(y*width+x+1)*4))
 return {pixel,changed,pixels,red:(x,y)=>pixel(x,y)[0],alpha:(x,y)=>pixel(x,y)[3]}
}

const linear=draw()
const perceptual=colorRamp(stops,[38,99,216],[242,204,46],8,1,3)
assert.deepEqual(Array.from(perceptual.slice(0,4)),[38,99,216,255])
assert.deepEqual(Array.from(perceptual.slice(-4)),[242,204,46,255])
assert.ok(perceptual[17]>perceptual[16]&&perceptual[17]>perceptual[18])
const flat=colorRamp(stops,[40,90,190],[40,90,190],8,1,3)
assert.deepEqual(Array.from(flat.slice(16,20)),[40,90,190,255])
const fade=colorRamp([stops[0],{...stops[1],alpha:0}],[21,48,175],[0,0,0],2,1,3)
assert.deepEqual(Array.from(fade.slice(4,8)),[21,48,175,128])
assert.deepEqual([linear.red(0),linear.red(12,0),linear.red(12,24),linear.red(24)],[0,128,128,255])
assert.equal(draw({},origin).changed,false)
const tile=draw({repeat:1}),mirror=draw({repeat:2}),clip=draw({repeat:3})
assert.deepEqual([tile.red(6),tile.red(14),tile.red(22)],[191,191,191])
assert.deepEqual([mirror.red(6),mirror.red(10),mirror.red(22)],[64,64,64])
assert.deepEqual([clip.alpha(7),clip.alpha(8),clip.alpha(16),clip.alpha(17)],[0,255,255,0])
const stripe=draw({repeat:1},edge,false,ramp([
 {...stops[0],curve:[[0,0],[1,0]]},{...stops[1],pos:.5}
]))
assert.deepEqual([stripe.red(11),stripe.red(12),stripe.red(15),stripe.red(16)],[0,255,255,0])
const circle=draw({shape:1})
assert.deepEqual([circle.red(8),circle.red(12,8),circle.red(8,4),circle.red(8,16)],[0,128,128,255])
const corner=draw({shape:1,center:false},{x:16.5,y:16.5})
assert.deepEqual([corner.red(12,12),corner.red(12,8),corner.red(16,12)],[0,255,255])
const diagonal={x:16.5,y:12.5}
const ellipse=draw({shape:2},diagonal),rotated=draw({shape:2,rotation:Math.PI/2},diagonal)
assert.deepEqual([ellipse.red(12,8),ellipse.red(8,12),rotated.red(12,8),rotated.red(8,12)],[128,255,255,128])
const constrained=draw({shape:2},diagonal,true)
assert.equal(constrained.red(12,8),constrained.red(8,12))
for(const snap of [true,false]){
 const locked=draw({snap,angleStep:45},{x:16.5,y:9.5},!snap)
 assert.equal(locked.red(12,0),locked.red(12,20))
}
const noisy=draw({dither:true})
assert.deepEqual(noisy.pixels,draw({dither:true}).pixels)
assert.notDeepEqual(noisy.pixels,linear.pixels)
const large=draw({repeat:3},{x:8.5,y:100.5},false,ramp(stops),1024,517)
assert.equal(large.alpha(10,12),255)
assert.equal(large.alpha(10,268),0)
assert.equal(large.alpha(10,516),0)
console.log('Gradient shapes, repeat modes, snap, dither, stripe transitions and strip bounds passed.')
