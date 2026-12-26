// Exercise the production geometry with no canvas, OS fonts or installed profile.
'use strict'
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm')
const src=fs.readFileSync(path.join(__dirname,'../ui/app.js'),'utf8')
const body=src.slice(src.indexOf('function createDrawingGeometry('),src.indexOf('function createAreaEngine('))
const geo=vm.runInNewContext(body+'\ncreateDrawingGeometry()')
const p=(x,y)=>({x,y})
const box=[p(10,10),p(210,10),p(210,110),p(10,110)]
const old=JSON.stringify(box)
assert.ok(geo.inside(box,p(50,40)))
assert.ok(!geo.inside(box,p(5,40)))
assert.equal(geo.nearest(box,p(12,35),true).d,2)
const line=geo.intersect(p(0,0),p(8,8),p(8,0),p(0,8))
assert.equal(line.x,4)
assert.equal(line.y,4)
assert.equal(geo.intersect(p(0,0),p(8,8),p(2,0),p(10,8)),null)
assert.equal(geo.divide(box,p(100,20),p(100,120),8,12),null)
assert.equal(geo.divide(box,p(10,0),p(10,120),8,12),null)
const a=geo.divide(box,p(110,0),p(110,120),8,12)
assert.equal(a.length,2)
assert.equal(geo.rect(a[0]).r,106)
assert.equal(geo.rect(a[1]).l,114)
const b=geo.divide(box,p(0,60),p(220,60),8,12)
assert.equal(geo.rect(b[0]).t,66)
assert.equal(geo.rect(b[1]).b,54)
const slant=geo.divide(box,p(30,-20),p(170,150),12,12)
assert.equal(slant.length,2)
for(const poly of slant)assert.ok(!geo.inside(poly,p(100,65)))
assert.equal(geo.tail(box,p(2,4),p(25,22),12),null)
assert.equal(geo.tail(box,p(25,20),p(75,20),12),null)
for(const end of [p(320,50),p(110,200),p(-50,65),p(110,-120),p(260,140)]){
 const start=p(110,60),tail=geo.tail(box,start,end,20)
 assert.ok(tail)
 assert.ok(geo.inside(tail.points,start))
 assert.ok(geo.inside(tail.points,geo.mix(tail.edge,end,.8)))
 assert.ok(!geo.inside(tail.points,geo.mix(tail.edge,end,1.2)))
 assert.ok(!geo.inside(tail.points,p(-100,-120)))
}
assert.equal(JSON.stringify(box),old)
const canvas={w:540,h:500}
const stream=(options={},seed=7)=>geo.streams([p(40,50),p(40,250)],false,false,
 {angle:0,interval:10,length:100,base:1,...options},4,seed,canvas)
let speed=stream()
assert.equal(speed.length,20)
for(const {a,b,size} of speed){
 assert.equal(a.y,b.y);assert.equal(a.x,-10);assert.equal(b.x,90);assert.equal(size,4)
}
assert.equal(stream({limit:4}).length,4)
assert.ok(stream({group:3,gap:5}).length<20)
const rnd={intervalVar:.5,sizeVar:.2,start:5}
assert.deepEqual(stream(rnd),stream(rnd))
assert.notDeepEqual(stream(rnd,2),stream(rnd,1))
const rays=geo.streams(box,true,true,{degrees:15,angular:true,length:60,base:0},2,9,canvas)
assert.equal(rays.length,24)
for(const {a,b} of rays){
 const c=geo.rect(box)
 assert.ok(Math.abs(geo.distance(c,b)-geo.distance(c,a)-60)<.001)
}
console.log('PASS frame gutters, shape bounds, hit tests, joined tails, grouping, deterministic speed and focus lines')
