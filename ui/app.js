// Compose inverse displacements over a stroke. Resampling the original colors
// avoids blurring the same translucent edge on every overlapping dab.
function createLiquifyWarp(source,{mode=0,hardness=.5,antiAlias=true,referDragged=false}={}){
 const {width:w,height:h,data:src}=source
 const image=new ImageData(src.slice(),w,h),dst=image.data
 const input=new Uint32Array(src.buffer,src.byteOffset,w*h),output=new Uint32Array(dst.buffer)
 const rows=[],zero=new Float32Array(w*2),area=referDragged?[]:null
 const feather=1-.90*Math.min(1,Math.max(0,hardness))
 let next=new Float32Array(0),spans=new Int32Array(0)
 function sample(i,x,y){
   // The editing-area option restricts donors, including each bilinear tap.
   if(!antiAlias){
     const a=Math.round(x),b=Math.round(y)
     if(area&&!area[b]?.[a])return false
     output[i]=input[b*w+a]
     return true
   }
   const x0=Math.floor(x),y0=Math.floor(y),x1=Math.min(w-1,x0+1),y1=Math.min(h-1,y0+1)
   const a=4*(y0*w+x0),b=4*(y0*w+x1),c=4*(y1*w+x0),d=4*(y1*w+x1)
   // Opaque flats and unpainted paper make up most of a typical brush disk.
   if(!area){
     const value=input[a/4]
     if(value===input[b/4]&&value===input[c/4]&&value===input[d/4]){
       output[i]=value
       return true
     }
   }
   const u=x-x0,v=y-y0
   let wa=(1-u)*(1-v),wb=u*(1-v),wc=(1-u)*v,wd=u*v,total=1
   if(area){
     if(!area[y0]?.[x0])wa=0
     if(!area[y0]?.[x1])wb=0
     if(!area[y1]?.[x0])wc=0
     if(!area[y1]?.[x1])wd=0
     total=wa+wb+wc+wd
     if(!total)return false
   }
   wa*=src[a+3];wb*=src[b+3];wc*=src[c+3];wd*=src[d+3]
   const sum=wa+wb+wc+wd,p=i*4
   dst[p+3]=sum/total
   if(!dst[p+3])output[i]=0
   else for(let j=0;j<3;j++)dst[p+j]=(wa*src[a+j]+wb*src[b+j]+wc*src[c+j]+wd*src[d+j])/sum
   return true
 }
 function dab(x,y,dx,dy,radius,strength,invert=false){
   if(![x,y,dx,dy,radius,strength].every(Number.isFinite)||radius<=0||strength<=0)return null
   const shift=mode===0||mode===3||mode===4,travel=Math.hypot(dx,dy)
   if(shift&&!travel&&!area)return null
   // Map canvas coordinates to indices whose integer positions are pixel centers.
   x-=.5;y-=.5
   const left=Math.max(0,Math.ceil(x-radius)),right=Math.min(w,Math.floor(x+radius)+1)
   const top=Math.max(0,Math.ceil(y-radius)),bottom=Math.min(h,Math.floor(y+radius)+1)
   if(left>=right||top>=bottom)return null
   const gain=(invert?-1:1)*Math.min(1,strength)
   const drag=gain*Math.min(1,radius*.45/(travel||1))
   const mx=drag*(mode===3?dy:mode===4?-dy:dx),my=drag*(mode===3?-dx:mode===4?dx:dy)
   const step=gain*(travel?Math.min(.3,travel/radius):.09)*(mode===2||mode===6?-1:1)
   const length=2*(right-left)*(bottom-top)
   if(next.length<length)next=new Float32Array(length)
   if(spans.length<2*(bottom-top))spans=new Int32Array(2*(bottom-top))
   for(let py=top;py<bottom;py++){
     const extent=Math.sqrt(Math.max(0,radius*radius-(py-y)**2)),j=(py-top)*2
     const start=spans[j]=Math.max(left,Math.ceil(x-extent))
     const end=spans[j+1]=Math.min(right,Math.floor(x+extent)+1)
     rows[py]??=new Float32Array(w*2)
     if(area)(area[py]??=new Uint8Array(w)).fill(1,start,end)
   }
   if(shift&&!travel)return null
   let l=w,t=h,r=0,b=0,k=0
   for(let py=top;py<bottom;py++){
     const j=(py-top)*2,ry=py-y
     for(let px=spans[j];px<spans[j+1];px++){
       const rx=px-x,f=Math.min(1,Math.max(0,(1-Math.sqrt(rx*rx+ry*ry)/radius)/feather))
       const weight=f*f*(3-2*f)
       let sx=px,sy=py
       if(shift){
         sx-=weight*mx;sy-=weight*my
       }else if(mode===1||mode===2){
         const scale=Math.exp(-weight*step)
         sx=x+scale*rx;sy=y+scale*ry
       }else{
         const theta=weight*step,co=Math.cos(theta),sn=Math.sin(theta)
         sx=x+rx*co+ry*sn;sy=y+ry*co-rx*sn
       }
       sx=Math.min(w-1,Math.max(0,sx));sy=Math.min(h-1,Math.max(0,sy))
       // The previous map stays immutable until every pixel in this dab is evaluated.
       const ax=Math.floor(sx),ay=Math.floor(sy),u=sx-ax,v=sy-ay
       const i0=ax*2,i1=Math.min(w-1,ax+1)*2,a=rows[ay]||zero,c=rows[ay+1]||zero
       const wa=(1-u)*(1-v),wb=u*(1-v),wc=(1-u)*v,wd=u*v
       sx+=a[i0]*wa+a[i1]*wb+c[i0]*wc+c[i1]*wd
       sy+=a[i0+1]*wa+a[i1+1]*wb+c[i0+1]*wc+c[i1+1]*wd
       sx=Math.min(w-1,Math.max(0,sx));sy=Math.min(h-1,Math.max(0,sy))
       const index=py*w+px,old=output[index]
       if(sample(index,sx,sy)){
         next[k++]=sx-px;next[k++]=sy-py
         if(old!==output[index]){
           l=Math.min(l,px);t=Math.min(t,py);r=Math.max(r,px+1);b=Math.max(b,py+1)
         }
       }else{
         next[k++]=rows[py][px*2];next[k++]=rows[py][px*2+1]
       }
     }
   }
   k=0
   for(let py=top;py<bottom;py++){
     const j=(py-top)*2,start=spans[j],n=2*(spans[j+1]-start)
     if(n>0){rows[py].set(next.subarray(k,k+n),start*2);k+=n}
   }
   return l<r?[l,t,r,b]:null
 }
 return {image,dab}
}

const paths={
 workshop:'M13 4 5 12l-1.5 7.5L11 18l8-8-6-6Zm-6 9 3 3m-6 4 4-4M15 3l2-1 5 5-2 2M19 14v8m-4-4h8',
 marquee:'M3 8V4h4m4 0h2m4 0h4v4m0 3v2m0 3v4h-4m-4 0h-2m-4 0H3v-4m0-3v-2',
 selEllipse:'M4 8q2-3 5-3m5 0q4 0 6 3m1 4v1m-1 3q-2 3-6 3m-5 0q-4 0-5-3m-1-3v-1',
 selAdd:'M4 8V4h5m4 0h4v6M4 12v5h6m6-1h6m-3-3v6',
 selRemove:'M4 8V4h5m4 0h4v6M4 12v5h6m5-1h7',
 selIntersect:'M10 10h5v5h-5zM7 15H3V3h12v4m2 3h4v11H10v-4',
 selInvert:'M3 4h18v16H3zM7 8h10v8H7zM3 8l4-4M3 13l4-4m-4 9 4-4m0 6 4-4m1-8 4-4m1 4 4-4m-4 9 4-4m-5 11 5-5',
 selDrop:'M3 7V4h4m5 0h3m5 3V4M3 12v3m0 3v2h3m5 0h2M21 11v2m-6 2 6 6m0-6-6 6',
 selExpand:'M9 9h6v6H9zM4 9V4h5m6 0h5v5m0 6v5h-5M9 20H4v-5',
 selContract:'M4 4h16v16H4zM7 10h3V7m4 0v3h3m0 4h-3v3m-4 0v-3H7',
 selCut:'M4 4l15 16m0-16L4 20M6 7a2.5 2.5 0 1 0-4 2 2.5 2.5 0 0 0 4-2M6 17a2.5 2.5 0 1 1-4-2 2.5 2.5 0 0 1 4 2',
 selOutside:'M7 8h10v8H7zM2 8V3h5m10 0h5v5m0 8v5h-5M7 21H2v-5M18 6l4-4M2 22l4-4',
 nodePath:'M3 17h4v4H3zM10 3h4v4h-4zM17 15h4v4h-4zM6 17l5-10m2 0 5 8',
 magnet:'M3 6h5v7a4 4 0 1 0 8 0V6h5v7a9 9 0 1 1-18 0zM3 10h5m8 0h5',
 gap:'M9 5H4v14h16V5h-5M8 9l3-4-3-3m8 7-3-4 3-3',
 connected:'M10 7H8a5 5 0 0 0 0 10h2m4-10h2a5 5 0 0 1 0 10h-2M8 12h8',
 narrow:'M4 4l7 16h2l7-16M9 4l3 8 3-8',
 layerNew:'M3 3h14v8M3 3v14h8m6-5v10m-5-5h10',
 layerBelow:'M3 4h16v9H3zM5 17h6m6-2v7m-3-3h6',
 hiddenEye:'M3 3l18 18M5 7q-2 2-3 5 7 10 15 5m-7-12q7-2 12 7l-2 3M9 10q-2 5 4 5',
 reference:'M6 22V3m0 1q4-3 8 0t7 0v10q-4 3-7 0t-8 0',
 softEdge:'M2 18h5v-5h5V8h5V3h5M4 22Q20 20 22 6',
 targetTone:'M4 5h16v14H4zM12 5v14M8 8v8m8-8v8',
 contour:'M2 8q5-6 10-2t10-2M2 14q5-6 10-2t10-2M2 20q5-6 10-2t10-2',
 push:'M3 12h17m-6-6 6 6-6 6M3 5v14',
 grow:'M9 9 3 3m0 6V3h6m6 12 6 6m0-6v6h-6M15 9l6-6m-6 0h6v6M9 15l-6 6m6 0H3v-6',
 pinch:'M3 3l6 6m0-6v6H3m18 12-6-6m0 6v-6h6M21 3l-6 6m0-6v6h6M3 21l6-6m0 6v-6H3',
 pushLeft:'M15 21V3m-4 4 4-4 4 4M3 12h8m-4-4-4 4 4 4',
 pushRight:'M9 21V3M5 7l4-4 4 4m0 5h8m-4-4 4 4-4 4',
 clockwise:'M20 10a8 8 0 1 0 0 5M20 4v6h-6',
 counterClockwise:'M4 10a8 8 0 1 1 0 5M4 4v6h6',
 gradLine:'M4 20 20 4M4 14v6h6M14 4h6v6',
 gradCircle:'M21 12a9 9 0 1 0-18 0 9 9 0 1 0 18 0M12 12h9',
 gradEllipse:'M22 12a10 6 0 1 0-20 0 10 6 0 1 0 20 0M12 12h10',
 gradHold:'M2 18h6l8-12h6',gradRepeat:'m2 18 10-12v12L22 6',gradMirror:'m2 18 10-12 10 12',gradClip:'M6 4v16M18 4v16M6 18 18 6',
 pad:'M4 4h11m5 8v8H4V4m4 11 4-1L22 4l-3-3L9 11zM16 4l3 3M7 17h5',
 grip:'M9 5v.25m0 6.5V12m0 6.75V19M15 5v.25m0 6.5V12m0 6.75V19',
 resize:'M5 20 20 5m-8 15 8-8m-2 8 2-2',
 expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
 shrink:'M10 4v6H4m16 0h-6V4m0 16v-6h6M4 14h6v6',
 dynamics:'M3 20h18M3 20V4m2 13c13 0 5-12 15-12M17 5a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0',
 pressSize:'M4 19c8 0 5-14 16-14-6 4-2 14-16 14Z',
 sliders:'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M7 4h4v4H7zM14 10h4v4h-4zM8 16h4v4H8z',
 update:'M4 12a8 8 0 1 1 3 6.2M4 17v4h4M12 7v10m-4-4 4 4 4-4',
 chevronLeft:'M15 5 8 12l7 7',
 restart:'M5 8a8 8 0 1 1-1 7M5 3v5h5M12 9v6m-3-3 3-3 3 3',
 pencil:'m3 21 2-6L17 3q1-1 2 0l2 2q1 1 0 2L9 19zM5 15l4 4m6-14 4 4M7 17 17 7',
 marker:'m4 16 3-1 10-12 4 4L9 17l-1 3-5 1zM7 15l2 2M14 7l3 3',
 flat:'m3 13 6-6 3 1 6-6 4 4-6 6 1 3-6 6zM7 9l8 8M5 15l3-3m0 6 2-2',
 blend:'M12 2c1 6 7 8 7 13a7 7 0 1 1-14 0c0-5 6-8 7-13ZM9 14q-1 4 3 4',
 sparkle:'M11 2q0 10 9 10-9 0-9 10 0-10-9-10 9 0 9-10ZM19 3v5m-2.5-2.5h5',
 lasso:'M9 18c-5 0-7-3-6-6 1-5 8-9 14-8 7 1 4 10-3 13-7 3-9-2-5-3 5-1 3 7 10 7',
 eyedrop:'m14 6 3-3a3 3 0 0 1 4 4l-3 3m-6-6 8 8M13 7 4 16l-1 5 5-1 9-9M7 14h6',
 bucket:'m3 12 9-9 8 8-9 9a2 2 0 0 1-3 0l-5-5a2 2 0 0 1 0-3ZM6 2l8 8M3 13h15m3 2q-4 6 0 6t0-6',
 stamp:'M5 19h14m-16-3v-1q0-3 5-3 2 0 1-3c-4-9 10-9 6 0q-1 3 1 3 5 0 5 3v1z',
 rule:'M3 3v18L21 3zM7 7v5l5-5zM3 10h1m-1 4h1M15 3v1',
 type:'M4 20 12 3l8 17m-13-6h10',
 shape:'M5 18 18 5M2 18a3 3 0 1 1 6 0 3 3 0 1 1-6 0M16 5a3 3 0 1 1 6 0 3 3 0 1 1-6 0M10 12a2 2 0 1 1 4 0 2 2 0 1 1-4 0',
 hand:'M7 12V6a1.5 1.5 0 0 1 3 0v5-7a1.5 1.5 0 0 1 3 0v7-6a1.5 1.5 0 0 1 3 0v7-4a1.5 1.5 0 0 1 3 0v7a7 7 0 0 1-13 4l-4-6q0-3 3-1l2 2z',
 transform:'M12 2v20M2 12h20M9 5l3-3 3 3M5 9l-3 3 3 3m4 4 3 3 3-3m4-10 3 3-3 3',
 box:'M3 4h18v16H3zM10 4v16M10 11l11-4',
 bubble:'M8 4h8a6 6 0 0 1 0 12h-5l-6 5 1-5a6 6 0 0 1 2-12Z',
 wand:'M3 21 15 9m-4 4 3 3M18 2v4m-2-2h4m-2 9v4m-2-2h4M7 4v4M5 6h4',
 swirl:'M12 12q3-3 4 0c1 5-7 6-9 1C4 4 17 1 20 9c4 13-15 17-17 4Q2 5 10 2',
 gridview:'M3 4h8v6H3zM14 4h7v6h-7zM3 14h8v6H3zM14 14h7v6h-7z',
 listview:'M8 5h13M8 12h13M8 19h13M3 5h1m-1 7h1m-1 7h1',
 search:'M11 4a7 7 0 1 0 0 14 7 7 0 0 0 0-14M16 16l5 5',
 undo:'M8 4 3 9l5 5M4 9h11a5 5 0 0 1 0 10H8',redo:'m16 4 5 5-5 5M20 9H9a5 5 0 0 0 0 10h7',
 refresh:'M20 9a8 8 0 1 0 0 6M20 4v5h-5',
 tray:'M3 13l3-9h12l3 9v6H3zM3 13h5l2 3h4l2-3h5',
 archive:'M3 4h18v4H3zM5 8v12h14V8m-7 3v6m-3-3 3 3 3-3',
 verify:'M12 3 4 6v5q0 6 8 10 8-4 8-10V6zM8.5 12l2.5 2.5 4.5-5',
 stop:'M6 6h12v12H6z',
 save:'M4 4h13l3 3v13H4zM8 4v6h7V4M8 20v-6h8v6',
 check:'m4 12 5 5L20 6',x:'M6 6l12 12M18 6 6 18',
 vectorNew:'M3 16Q4 4 16 3M2 15h4v4H2zm12-14h4v4h-4zm2 11v10m-5-5h10',
 toneDots:'M7 5a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0M15 5a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0M11 12a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0M7 19a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0M18 12v10m-5-5h10',
 quickMask:'M3 4h18v16H3zM17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M4 10l5-5m6 14 5-5',
 resizeBox:'M3 3h4v4H3zM17 3h4v4h-4zM3 17h4v4H3zM17 17h4v4h-4zM7 5h10M5 7v10M19 7v10M7 19h10M9 15l6-6m0 4V9h-4',
 lightSheet:'M4 8 12 3l8 5-8 5zM4 12l8 5 8-5M4 16l8 5 8-5',
 prevCel:'M5 5v14M18 5l-9 7 9 7z',nextCel:'M19 5v14M6 5l9 7-9 7z',
 flipVertical:'M2 12h20M6 8l10-6v6zm0 8 10 6v-6z',
 ruleMark:'M3 15 15 3l6 6L9 21zM7 11l3 3m0-6 2 2m1-5 3 3',
 symLine:'M12 2v20M8 6 2 16h6zm8 0 6 10h-6z',net:'M4 4h16v16H4zM4 12h16M12 4v16',
 arrowType:'M4 5h9M8.5 5v13M6 18h5M18 5v14m-3-3 3 3 3-3',
 boldType:'M6 4h7a4 4 0 0 1 0 8H6zM6 12h8a4 4 0 0 1 0 8H6zM8 4v16',
 italicType:'M10 4h9M5 20h9M15 4 9 20',flipType:'M4 8h16l-4-4m4 12H4l4 4',
 wrapType:'M3 5h18M3 11h14a4 4 0 1 1 0 8h-4l3-3m-3 3 3 3M3 17h5',
 left:'M3 4h18v16H3zM9 4v16',right:'M3 4h18v16H3zM15 4v16',
 folder:'M3 6v13h18V7h-9l-2-3H3z',
 externalLink:'M14 4h6v6M20 4 10 14M10 5H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5',
 folderadd:'M12 19H3V5h7l2 3h9v4M18 14v8m-4-4h8',
 move:'M3 19h9M3 19V5h7l2 3h9v4M13 17h9m-4-4 4 4-4 4',
 write:'M4 20l5-1L21 7l-4-4L5 15zM14 6l4 4',
 rename:'M3 17l5-12 5 12M5 13h6M16 5h5m-5 14h5M18.5 5v14',
 next:'m9 6 6 6-6 6',open:'m6 9 6 6 6-6',
 collapse:'m7 4 5 5 5-5M7 20l5-5 5 5',
 show:'M2 12q10-15 20 0-10 15-20 0M15 12a3 3 0 1 0-6 0 3 3 0 1 0 6 0',
 up:'M12 20V4m-6 6 6-6 6 6',down:'M12 4v16m-6-6 6 6 6-6',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3',
 all:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
 pen:'m3 21 3-11 11-6 3 3-6 11zM3 21l7-7M14 6l4 4M12 13a1.5 1.5 0 1 0-3 0 1.5 1.5 0 1 0 3 0',
 brush:'M9 13 18 3q4-2 3 2l-9 11M4 15q3-5 7-1 3 4-1 6-4 2-8 0 3-1 2-5Z',
 spray:'M4 19l1-7h8l1 7zM8 12V8h4m-2-3 2-1m4 3h.1m3-3h.1m0 6h.1M16 15h.1m4 3h.1',
 eraser:'m3 14 10-11 8 7-9 10H9zM8 9l8 7M12 20h9',
 layers:'m3 7 9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4',
 dot:'M12 4v16M4 12h16M6.5 6.5l11 11m0-11-11 11',
 filter:'M3 5h18l-7 8v6l-4 2v-8z',sort:'M5 5h10M5 10h7M5 15h4M18 8v12m-3-3 3 3 3-3',
 trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
 copy:'M8 8h12v13H8zM4 16V3h12',export:'M12 3v12m-5-5 5 5 5-5M4 14v6h16v-6',
 restore:'M4 10a8 8 0 1 1 0 5M4 5v5h5m3-3v5l4 2',
 contrast:'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 3v18m3-16v14m3-12v10',
 warning:'M12 4 2 21h20zM12 10v4m0 3v.2',change:'M4 7h16m-4-4 4 4-4 4M20 17H4m4-4-4 4 4 4',
 target:'M12 2v4m0 12v4M2 12h4m12 0h4M20 12a8 8 0 1 0-16 0 8 8 0 0 0 16 0M12 11v2',
 grid:'M4 6h16M4 12h16M4 18h16',front:'M4 4h16M12 20V8m-5 5 5-5 5 5',
 back:'M4 20h16M12 4v12m-5-5 5 5 5-5',
 winMin:'M5 12h14',
 winMax:'M5 5h14v14H5z',
 winRestore:'M8 5h11v11M5 8h11v11H5z',
 swap:'M7 7h10l-3-3m3 13H7l3 3',
 trans:'M4 4h16v16H4zM4 12h16M12 4v16M7 7h2v2H7zM15 15h2v2h-2z',
 viewReset:'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5M9 12h6M12 9v6'
}

'use strict'
const $=id=>document.getElementById(id)
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const icon=id=>'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+paths[id]+'"/></svg>'
const btn=(i,label,act,disabled=false,cls='')=>'<button type="button" aria-label="'+esc(label)+'" data-tip="'+esc(label)+'" data-act="'+act+'" class="'+cls+'" '+(disabled?'disabled':'')+'>'+icon(i)+'</button>'
const sep='<span class="sep"></span>'
const I18N=window.I18N||{
 LANGUAGES:['zh-CN','ja','en','ko'],
 NATIVE_NAMES:{'zh-CN':'简体中文',ja:'日本語',en:'English',ko:'한국어'},
 lang:'zh-CN',
 t:k=>k,
 has:()=>false,
 setLang:async l=>l,
 onChange:()=>()=>{},
 applyDom:()=>{},
 localeTag:()=>'zh-CN'
}
const tr=(key,vars)=>I18N.t(key,vars)
const trBe=text=>I18N.translateBackend?I18N.translateBackend(text):text
const trHtml=(key,slots,vars)=>{
 let s=esc(tr(key,vars))
 for(const [k,html] of Object.entries(slots))s=s.replaceAll('{'+k+'}',html)
 return s
}
const categoryKeys=['basic','mask','tex','multi','ribbon','space','dual','spray','dot','no-tip','unknown']
const categoryLabel=k=>k&&categoryKeys.includes(k)?tr('app.category.'+k):''
const toolTypeKeys=[
 'hand','rotate','zoom','eyedropper','clone','gradient','liquify',
 'eraser','blend','blur','smudge','pixel','watercolor',
 'line','curve','rectangle','ellipse','polygon','shape',
 'polyline','spline','bezier','quadratic','selection','selectionPen',
 'lassoSelect','polySelect','magneticSelect','shrinkSelect','dustSelect',
 'moveTone','moveGrid','removeDust','dustPen',
 'selectionEraser','autoSelect','fill','encloseFill','fillPen',
 'lassoFill','contourFill','moveLayer','selectLayer','object',
 'frame','balloon','balloonTail','divideFrame','focusLines',
 'speedLines','text','vector','ruler','lightTable','timeline'
]
const toolName=k=>k&&toolTypeKeys.includes(k)?tr('app.tool.'+k):''
const toolAliases={gradient:'渐变 渐层 漸層 gradient',clone:'复制贴图 复制图章 仿制图章 stamp clone',
 liquify:'液化 歪斜 扭曲 liquify',hand:'抓手 平移 hand',rotate:'旋转 旋轉 rotate',eyedropper:'取色 滴管',
 fill:'填充 桶 油漆桶 填色 塗滿 bucket fill',lassoFill:'套索填涂 套索填充 套索涂抹 套索塗抹 lasso fill',
 encloseFill:'围住涂抹 围住填充 围绕填涂 閉合區域 填色 enclose fill',fillPen:'补漏笔 塗抹剩餘部分 涂抹剩余部分 间隙填充笔 leftover pen',
 selectionPen:'选区笔 选择画笔 selection pen',selectionEraser:'选区橡皮擦 选择橡皮 擦除选区',
 lassoSelect:'套索选区 自由选择 lasso select',magneticSelect:'沿着线稿选择 磁性套索 磁力选区 magnetic lasso',
 autoSelect:'魔棒 自动选区 自动选择 wand auto select',polySelect:'折线选区 多边形选区 polygon select',
 shrinkSelect:'缩小选择 收缩选区 shrink selection',dustSelect:'选择灰尘 选择杂点 选区',
 contourFill:'等高线填充 自由渐变 自由渐层 freeform gradient',dustPen:'补漏 填补缝隙 填充剩余',removeDust:'除尘 去除灰尘 畚斗',
 balloon:'对白框 对话框 气泡 台词框 speech balloon',balloonTail:'对白框尾部 气泡尾巴 balloon tail',frame:'分镜 分格边框 frame',
 divideFrame:'分割分镜 分格切割 divide frame',object:'物件 对象 操作 object',focusLines:'放射线 集中线 效果线 focus lines',
 speedLines:'速度线 流线 动感线 speed lines',text:'文字 文本 圆形文字 圓形文字 text',
 moveTone:'移动网点 移動網點 网点图案 tone pattern',lightTable:'透光桌 拷贝台 light table',timeline:'编辑时间轴 时间线 timeline',
 ruler:'尺子 尺規 标尺 ruler',moveGrid:'移动网格 移動網格 grid',vector:'矢量线 向量線 线条修正 vector correct line'}
const selectionTools=['selection','lassoSelect','polySelect','shrinkSelect','magneticSelect','autoSelect','selectionPen','selectionEraser','dustSelect']
const shapeLabel=kind=>tr('app.shape.'+(['rectangle','ellipse','polygon'].includes(kind)?kind:'rectangle'))
function areaTerms(n){
 const shape=n.toolType==='selection'?shapeLabel(n.selectShape)+' '+({rectangle:'矩形选择 矩形选区 长方形选择 ',ellipse:'椭圆选择 椭圆选区 ',polygon:'多边形选择 多边形选区 '}[n.selectShape]||'矩形选择 矩形选区 '):''
 return shape+(selectionTools.includes(n.toolType)?' 选区 选择 選區 選擇 selection':'')
}
const canPaint=n=>!!n&&(n.kind==='brush'||n.paintable===true)
const style=n=>n.toolType==='selection'?tr('app.style.selectionShape',{shape:shapeLabel(n.selectShape)}):toolName(n.toolType)||categoryLabel(n.style)||(n.kind==='other'?tr('app.style.other'):tr('app.style.brush'))
const source=n=>n.native?tr('app.source.native'):n.style||n.toolType==='gradient'?tr('app.source.approx'):canPaint(n)?tr('app.source.paintable'):tr('app.source.viewOnly')
const fmt=n=>n.toLocaleString(I18N.localeTag())
const lower=s=>String(s).normalize('NFKC').toLowerCase()
const short=n=>n.length>32?n.slice(0,32)+'…':n
// Geometry is in document CSS pixels. The renderer closes the final segment.
function figurePath(toolType,geometry,start,end,bend,shift){
 const g=geometry||{},pi=Math.PI
 const limit=(v,lo,hi,fallback)=>Number.isFinite(v)?Math.min(hi,Math.max(lo,v)):fallback
 const valid=p=>p&&Number.isFinite(p.x)&&Number.isFinite(p.y)&&Math.max(Math.abs(p.x),Math.abs(p.y))<=131072
 const empty={points:[],closed:false,stroke:false,fill:false}
 if(!valid(start)||!valid(end))return empty
 const a={x:start.x,y:start.y},b={x:end.x,y:end.y}
 const step=limit(g.angleStep,1,360,45)*pi/180
 const snap=angle=>shift||g.lockAngle?Math.round(angle/step)*step:angle
 let dx=b.x-a.x,dy=b.y-a.y
 if(toolType==='line'||toolType==='curve'){
   if(shift||g.lockAngle){
     const theta=snap(Math.atan2(dy,dx)),length=Math.hypot(dx,dy)
     b.x=a.x+length*Math.cos(theta);b.y=a.y+length*Math.sin(theta)
   }
   const points=[a]
   if(toolType==='curve'&&valid(bend)){
     // For a quadratic passing through bend at t=.5, the departure from
     // its chord is 4t(1-t) times the midpoint offset. Use even subdivisions.
     const ox=bend.x-(a.x+b.x)/2,oy=bend.y-(a.y+b.y)/2
     const n=Math.min(256,2*Math.ceil(Math.sqrt(Math.hypot(ox,oy))))
     for(let i=1;i<n;i++){
       const t=i/n,k=4*t*(1-t)
       points.push({x:a.x+(b.x-a.x)*t+ox*k,y:a.y+(b.y-a.y)*t+oy*k})
     }
   }
   points.push(b)
   return {points,closed:false,stroke:true,fill:false}
 }
 if(!['rectangle','ellipse','polygon'].includes(toolType))return empty
 if(g.fixedSize){
   dx=(dx<0?-1:1)*g.fixedSize[0]*(g.center ? .5 : 1)
   dy=(dy<0?-1:1)*g.fixedSize[1]*(g.center ? .5 : 1)
 }else if(shift||g.lockAspect){
   const ratio=g.lockAspect?limit(g.aspect,.001,1000,1):1
   const h=Math.min(131072,131072/ratio,Math.max(Math.abs(dy),Math.abs(dx)/ratio))
   dx=(dx<0?-1:1)*h*ratio;dy=(dy<0?-1:1)*h
 }
 const cx=g.center?a.x:a.x+dx/2,cy=g.center?a.y:a.y+dy/2
 const rx=Math.abs(dx)*(g.center?1:.5),ry=Math.abs(dy)*(g.center?1:.5)
 let points=[]
 // A quarter-pixel chord tolerance keeps large ellipses smooth at normal zoom.
 const arcCount=(radius,angle)=>Math.ceil(angle*Math.sqrt(radius/2))
 if(toolType==='ellipse'){
   const n=4*Math.min(64,Math.max(3,arcCount(Math.max(rx,ry),pi/2)))
   for(let i=0;i<n;i++){
     const angle=i*2*pi/n
     points.push({x:cx+rx*Math.cos(angle),y:cy+ry*Math.sin(angle)})
   }
 }else{
   const corners=[]
   if(toolType==='rectangle'){
     corners.push({x:cx-rx,y:cy-ry},{x:cx+rx,y:cy-ry},{x:cx+rx,y:cy+ry},{x:cx-rx,y:cy+ry})
   }else{
     const n=Math.round(limit(g.vertices,3,100,6))
     for(let i=0;i<n;i++){
       const angle=i*2*pi/n
       corners.push({x:cx+rx*Math.sin(angle),y:cy-ry*Math.cos(angle)})
     }
   }
   const radius=limit(g.roundRadius,0,131072,0)||Math.min(rx,ry)*limit(g.roundRate,0,1,0)
   if(!radius||!rx||!ry)points=corners
   else for(let i=0,n=corners.length;i<n;i++){
     // Clip the tangents at adjacent edge midpoints so corners never overlap.
     const p=corners[i],prev=corners[(i+n-1)%n],next=corners[(i+1)%n]
     const l=Math.hypot(prev.x-p.x,prev.y-p.y),r=Math.hypot(next.x-p.x,next.y-p.y)
     if(Math.min(l,r)<.001){points.push(p);continue}
     const ux=(prev.x-p.x)/l,uy=(prev.y-p.y)/l,vx=(next.x-p.x)/r,vy=(next.y-p.y)/r
     const dot=limit(ux*vx+uy*vy,-1,1,0)
     if(Math.abs(dot)>.999999){points.push(p);continue}
     const tangent=Math.sqrt((1-dot)/(1+dot)),cut=Math.min(l/2,r/2,radius/tangent)
     const x=p.x+(ux+vx)*cut/(1+dot),y=p.y+(uy+vy)*cut/(1+dot)
     const arc=Math.acos(-dot),begin=Math.atan2(p.y+uy*cut-y,p.x+ux*cut-x)
     const count=Math.max(1,Math.min(Math.floor(256/n),arcCount(cut*tangent,arc)))
     for(let j=0;j<=count;j++){
       const t=begin+arc*j/count
       points.push({x:x+cut*tangent*Math.cos(t),y:y+cut*tangent*Math.sin(t)})
     }
   }
 }
 if(g.rotateAfter&&valid(bend)){
   const angle=snap(Math.atan2(bend.y-cy,bend.x-cx)-Math.atan2(a.y+dy-cy,a.x+dx-cx))
   const c=Math.cos(angle),s=Math.sin(angle)
   points=points.map(p=>({x:cx+c*(p.x-cx)-s*(p.y-cy),y:cy+s*(p.x-cx)+c*(p.y-cy)}))
 }
 return {points,closed:true,stroke:g.paintMode!==0,fill:g.paintMode===0||g.paintMode===2}
}

function createMixer(){
 const clamp=(v,min=0,max=1)=>Math.min(max,Math.max(min,v))
 // Precomputed sRGB <-> linear and Kubelka-Munk K/S tables for fast perceptual pigment mixing.
 const S2L=new Float32Array(256),KS=new Float32Array(256),L2S=new Uint8Array(1025)
 for(let i=0;i<256;i++){
   const lin=Math.max(.008,Math.pow(i/255,2.2))
   S2L[i]=lin;KS[i]=(1-lin)*(1-lin)/(2*lin)
 }
 for(let i=0;i<=1024;i++)L2S[i]=Math.round(Math.pow(i/1024,1/2.2)*255)
 function mixRgb(r1,g1,b1,r2,g2,b2,t,perceptual,linearity){
   r1=clamp(Math.round(r1),0,255);g1=clamp(Math.round(g1),0,255);b1=clamp(Math.round(b1),0,255)
   r2=clamp(Math.round(r2),0,255);g2=clamp(Math.round(g2),0,255);b2=clamp(Math.round(b2),0,255)
   if(t<=0)return [r1,g1,b1]
   if(t>=1)return [r2,g2,b2]
   const u=1-t
   if(!perceptual)return [Math.round(r1*u+r2*t),Math.round(g1*u+g2*t),Math.round(b1*u+b2*t)]
   const a1=S2L[r1],a2=S2L[g1],a3=S2L[b1],c1=S2L[r2],c2=S2L[g2],c3=S2L[b2]
   const k1=KS[r1]*u+KS[r2]*t,k2=KS[g1]*u+KS[g2]*t,k3=KS[b1]*u+KS[b2]*t
   const km1=1+k1-Math.sqrt(k1*k1+2*k1),km2=1+k2-Math.sqrt(k2*k2+2*k2),km3=1+k3-Math.sqrt(k3*k3+2*k3)
   const l1=a1*u+c1*t,l2=a2*u+c2*t,l3=a3*u+c3*t
   const lumT=(.2126*a1+.7152*a2+.0722*a3)*u+(.2126*c1+.7152*c2+.0722*c3)*t
   const lumK=.2126*km1+.7152*km2+.0722*km3
   const corr=clamp(.5+.14*(linearity||0),.35,.85)
   const boost=lumK>.005?Math.pow(lumT/lumK,corr):1
   const o1=clamp(km1*boost*.82+l1*.18,0,1),o2=clamp(km2*boost*.82+l2*.18,0,1),o3=clamp(km3*boost*.82+l3*.18,0,1)
   return [L2S[Math.round(o1*1024)],L2S[Math.round(o2*1024)],L2S[Math.round(o3*1024)]]
 }
 return mixRgb
}
const mixRgb=createMixer()

// Sample the left stop's mixing curve. Interpolate premultiplied colors so a
// transparent stop never leaves a black fringe around the drawing color.
function colorRamp(stops,fg,bg,steps=1024,mixing=0,brightness=0){
 const colors=stops.map(s=>({...s,rgb:s.ref===1?fg:s.ref===2?bg:s.rgb}))
 const lut=new Uint8ClampedArray(4*(steps+1))
 if(!colors.length)return lut
 for(let i=0,j=0;i<=steps;i++){
   const t=i/steps
   while(j+1<colors.length&&t>=colors[j+1].pos)j++
   const a=colors[j],b=colors[j+1]||a
   let u=b.pos>a.pos?Math.max(0,(t-a.pos)/(b.pos-a.pos)):0
   const curve=a.curve
   if(curve?.length&&t>a.pos){
     let k=1
     while(k<curve.length&&curve[k][0]<u)k++
     const [x,y]=curve[k-1],[xx,yy]=curve[k]||curve[k-1]
     u=xx>x?y+(yy-y)*Math.max(0,(u-x)/(xx-x)):y
   }
   const wa=(1-u)*a.alpha,wb=u*b.alpha,alpha=wa+wb
   if(mixing===1&&wa&&wb&&a.rgb.some((c,k)=>c!==b.rgb[k])){
     lut.set(mixRgb(...a.rgb,...b.rgb,wb/alpha,true,brightness),4*i)
   }else{
     for(let k=0;k<3;k++)lut[4*i+k]=alpha?(a.rgb[k]*wa+b.rgb[k]*wb)/alpha:0
   }
   lut[4*i+3]=255*alpha
 }
 return lut
}
function renderGradient(ctx,settings,lut,start,end,shift){
 const {width,height}=ctx.canvas
 const dx=end.x-start.x,dy=end.y-start.y,length=Math.hypot(dx,dy)
 if(!width||!height||!Number.isFinite(length)||length<.5||!lut.length)return false
 const {shape,repeat,dither,center}=settings
 const step=(settings.angleStep||45)*Math.PI/180
 const snap=a=>(settings.snap||shift)?Math.round(a/step)*step:a
 let cx=start.x,cy=start.y,xx,xy,yx=0,yy=0
 if(!shape){
   const angle=snap(Math.atan2(dy,dx))
   xx=Math.cos(angle)/length
   xy=Math.sin(angle)/length
 }else{
   // A centered circle uses the drag radius. Without a center anchor CSP
   // uses opposite corners of the bounding box, just like the ellipse.
   const circle=shape===1||(shift&&settings.rotation==null)
   const side=Math.max(Math.abs(dx),Math.abs(dy))
   const w=circle?Math.sign(dx||1)*side:dx,h=circle?Math.sign(dy||1)*side:dy
   if(!center){cx+=w/2;cy+=h/2}
   const rx=circle&&center?length:Math.max(.5,Math.abs(w)*(center?1:.5))
   const ry=circle?rx:Math.max(.5,Math.abs(h)*(center?1:.5))
   const angle=circle?0:snap(settings.rotation||0)
   xx=Math.cos(angle)/rx;xy=Math.sin(angle)/rx
   yx=-Math.sin(angle)/ry;yy=Math.cos(angle)/ry
 }
 // Copy packed RGBA pixels using a reusable strip of at most 1 MiB.
 const rows=Math.min(height,Math.max(1,Math.floor(262144/width)))
 const tile=ctx.createImageData(width,rows)
 const dst=new Uint32Array(tile.data.buffer,tile.data.byteOffset,tile.data.length/4)
 const colors=new Uint32Array(lut.buffer,lut.byteOffset,lut.length/4),last=colors.length-1
 for(let top=0;top<height;top+=rows){
   const bottom=Math.min(height,top+rows)
   let index=0
   for(let y=top;y<bottom;y++){
     const u0=(.5-cx)*xx+(y+.5-cy)*xy,v0=(.5-cx)*yx+(y+.5-cy)*yy
     for(let x=0;x<width;x++){
       const u=u0+x*xx,v=v0+x*yx
       let t=shape?Math.sqrt(u*u+v*v):u
       // The period spans the whole drag. A final stop at .5 (stripes)
       // holds its color for the remaining half of the period.
       if(repeat===1)t-=Math.floor(t)
       else if(repeat===2)t=1-Math.abs(t-2*Math.floor(t/2)-1)
       else if(repeat===3&&(t<0||t>1)){dst[index++]=0;continue}
       if(t<=0){dst[index++]=colors[0];continue}
       if(t>=1){dst[index++]=colors[last];continue}
       if(dither){
         // Pixel-anchored noise keeps the live preview and the commit stable.
         let n=Math.imul(x,374761393)+Math.imul(y,668265263)
         n=Math.imul(n^(n>>>13),1274126177)
         t=Math.max(0,Math.min(1,t+((n>>>16)/65536-.5)/255))
       }
       dst[index++]=colors[Math.round(t*last)]
     }
   }
   ctx.putImageData(tile,0,top,0,0,width,bottom-top)
 }
 return true
}
function rampStyle(n){
 const lut=colorRamp(n.gradientStops,[37,41,50],[245,243,237],64,n.gradientMixing,n.gradientBrightness)
 const colors=[]
 for(let i=0;i<lut.length;i+=4)colors.push('rgba('+lut[i]+','+lut[i+1]+','+lut[i+2]+','+lut[i+3]/255+')')
 return 'linear-gradient(to right,'+colors.join(',')+')'
}
const hasPreview=n=>n.native||n.style||n.gradientStops?.length
let available
let S,by,kids,counts,group,focusId,anchor,visible=[],selected=new Set(),expanded=new Set()
let allTools=false,busy=false,polling=false,q='',filter='',light=false,drag,toastClock,confirmFn,offline=false
let follow=false, reviewing=false, pendingWrite=''
function toast(s){
 clearTimeout(toastClock);$('toast').textContent=s;$('toast').hidden=false
 toastClock=setTimeout(()=>$('toast').hidden=true,4200)
}
function busyOn(v){busy=v;document.body.classList.toggle('busy',v)}
async function api(cmd,args={}){
 // A confirmation may have been left open when the process state changed.
 // Recheck against the current revision without refreshing or applying a draft.
 if(['commit','restore','native_plan','native_apply'].includes(cmd)){
   const rev=S.rev
   const current=await api('poll')
   if(current.nodes){accept(current);render()}
   else updateShort(current)
   if(S.writeBlock||rev!==current.rev||!!current.running!==cmd.startsWith('native_')||
      S.conflict||S.test&&cmd.startsWith('native_')){
     throw Object.assign(Error(S.writeBlock||tr('app.err.stateChanged')),{writeBlocked:true})
   }
 }
 let res=await fetch('api',{method:'POST',headers:{'Content-Type':'application/json','X-Brush':'1'},
   body:JSON.stringify({cmd,rev:S?.rev,...args})})
 let j=await res.json()
 if(!res.ok||j.error&&!cmd.startsWith('update_'))throw Object.assign(Error(j.error||tr('app.err.requestFailed')),{serverStatus:res.status})
 return j
}
function indexData(data){
 S=data;by=new Map();kids=new Map();counts=new Map();available=new Map()
 for(const n of data.nodes){
   by.set(n.id,n);kids.set(n.id,[]);counts.set(n.id,n.kind==='brush'?1:0)
   available.set(n.id,canPaint(n)?1:0)
   if(n.parent)kids.get(n.parent).push(n)
 }
 for(const n of [...S.nodes].reverse())if(n.parent){
   counts.set(n.parent,counts.get(n.parent)+counts.get(n.id))
   available.set(n.parent,available.get(n.parent)+available.get(n.id))
 }
}
function chooseStart(){
 let n=by.get(S.current)
 if(!canPaint(n))n=S.nodes.find(n=>n.kind==='group'&&n.name==='鉛筆')||S.nodes.find(canPaint)
 const g=canPaint(n)?by.get(n.parent):n
 group=g?.id||S.root
 if(g)expanded.add(g.parent)
 focusId=g?.selected;anchor=focusId
}
function accept(data,initial=false){
 indexData(data)
 if(initial||!by.has(group))chooseStart()
 selected=new Set([...selected].filter(id=>by.has(id)))
 expanded=new Set([...expanded].filter(id=>by.has(id)))
 offline=false
}
function notifyError(e){
 const msg=e.message==='Failed to fetch'?tr('app.err.serviceLost'):e.message
 if($('dialog').open)$('problem').textContent=msg
 else toast(msg)
}
async function action(cmd,extra={},after){
 if(busy||!S)return
 busyOn(true)
 try{
   let data=await api(cmd,extra)
   accept(data)
   if($('dialog').open)$('dialog').close()
   if(after)after(data)
   render()
   if(data.notice||data.matched)toast(data.notice||data.matched)
   if(data.result)resultDialog(cmd,data.result)
 }catch(e){notifyError(e)}finally{busyOn(false)}
}
function edit(ops,label,after){
 if(!ops.length)return notifyError(Error(tr('app.err.noChanges')))
 return action('edit',{ops,label},after)
}
function nativeReady(){
 return !!(S?.running&&!S.writeBlock&&!offline&&!S.conflict&&S.steps.length&&!S.test)
}
function updateShort(data){
 const block=data.writeBlock||''
 if(S.running!==data.running||S.writeBlock!==block||offline){
   S.running=data.running;S.writeBlock=block;offline=false;renderBar()
 }
}
let nativeBusy=false
function nativeFailure(error,started){
 if(error.writeBlocked)return review()
 const desc=error?.message==='Failed to fetch'?tr('native.err.serviceLost'):error?.message||tr('native.err.noResult')
 modal(tr(started?'native.fail.startedTitle':'native.fail.notStartedTitle'),
   '<p role="alert">'+esc(desc)+'</p><p>'+esc(tr(started?'native.fail.startedBody':'native.fail.notStartedBody'))+'</p>',
   btn('x',tr('dialog.closeAndRefresh'),'close',false,'main'))
 $('dialogbuttons').firstElementChild.focus()
}
async function nativePlan(){
 if(busy||!reviewing||!$('dialog').open||!nativeReady())return
 const rev=S.rev
 busyOn(true)
 modal(tr('native.plan.checkingTitle'),'<p class="nativeProgress" role="status">'+esc(tr('native.plan.checkingBody'))+'</p>')
 try{
   const plan=await api('native_plan')
   if(!$('dialog').open)return
   if(!nativeReady()||rev!==S.rev||typeof plan.token!=='string'||!plan.token||
       !Number.isSafeInteger(plan.count)||plan.count<1||!Array.isArray(plan.targets)||
       plan.targets.some(t=>!t||typeof t.label!=='string'||typeof t.key!=='string')){
     throw Error(tr('native.plan.invalid'))
   }
   const detail=Array.isArray(plan.instructions)?plan.instructions.join(' '):plan.instructions
   const list=plan.targets.map(item=>'<li>'+icon(item.kind==='group'?'folder':'pen')+'<span>'+esc(item.label)+'</span></li>').join('')
   modal(tr('native.plan.title',{count:fmt(plan.count)}),
     '<p>'+trHtml('native.plan.intro',{f8:'<kbd>F8</kbd>',esc:'<kbd>Esc</kbd>'})+'</p>'+
     (list?'<ul class="nativeTargets" aria-label="'+esc(tr('native.plan.targetsAria'))+'" tabindex="0">'+list+'</ul>':'')+
     (detail?'<small class="nativeHint">'+esc(detail)+'</small>':'')+
     '<p>'+esc(tr('native.plan.warning'))+'</p>'+
     '<label class="nativeConsent"><input id="nativeAck" type="checkbox">'+esc(tr('native.plan.consent'))+'</label>',
     btn('undo',tr('native.plan.back'),'review')+btn('check',tr('native.plan.confirm'),'ok',true,'main'),
     ()=>{if($('nativeAck')?.checked&&$('dialog').open)nativeApply(plan.token,rev)})
   pendingWrite='native_apply'
   $('nativeAck').onchange=()=>{$('dialogbuttons').querySelector('[data-act="ok"]').disabled=!$('nativeAck').checked||!nativeReady()}
 }catch(e){if($('dialog').open)nativeFailure(e,false)}
 finally{busyOn(false)}
}
async function nativeApply(token,rev){
 if(busy||!nativeReady()||S.rev!==rev)return
 nativeBusy=true;busyOn(true)
 modal(tr('native.apply.title'),
   '<p role="status" class="nativeProgress">'+trHtml('native.apply.progress',{f8:'<kbd>F8</kbd>',esc:'<kbd>Esc</kbd>'})+'</p><small>'+esc(tr('native.apply.wait'))+'</small>')
 $('close').replaceChildren()
 try{
   const data=await api('native_apply',{confirm:'native_apply',token})
   const r=data?.nativeResult
   if(!Array.isArray(data?.nodes)||!r||typeof r.complete!=='boolean'||!Number.isSafeInteger(r.verified)||
      !Number.isSafeInteger(r.total)||r.verified<0||r.total<1||r.verified>r.total)throw Error(tr('native.apply.incomplete'))
   accept(data);render()
   const done=r.complete&&r.verified===r.total&&!S.conflict&&!S.steps.length
   modal(tr(done?'native.apply.doneTitle':'native.apply.stoppedTitle'),
     '<p class="nativeSummary" role="status">'+icon(done?'check':'warning')+esc(tr('native.apply.verified',{verified:fmt(r.verified),total:fmt(r.total)}))+'</p>'+
     (r.message||data.notice?'<p>'+esc(r.message||data.notice)+'</p>':'')+
     (done?'':'<p>'+esc(tr('native.apply.stoppedHint'))+'</p>')+
     (r.backup?'<small>'+esc(tr('native.apply.backupNote'))+'</small><p class="file" id="filename">'+esc(r.backup)+'</p>':''),
     (r.backup?btn('copy',tr('native.apply.copyBackup'),'copy'):'')+btn('check',tr('dialog.closeAndRefresh'),'close',false,'main'))
   $('dialogbuttons').lastElementChild.focus()
 }catch(e){nativeFailure(e,true)}
 finally{nativeBusy=false;busyOn(false)}
}
let offlineError=''
function renderOffline(){
 $('rows').innerHTML='<div class="waiting">'+esc(trBe(offlineError))+'<br>'+esc(tr('app.offlineRetry'))+'</div>'
 $('bar').innerHTML=btn('archive',tr('app.bar.snapshot'),'snapshot')+btn('workshop',tr('app.bar.workshop'),'workshop')+paintPad.trigger()
}
async function poll(force=false){
 if(busy||polling||($('dialog').open&&!reviewing&&!pendingWrite)||drag)return
 polling=true
 const rev=S?.rev,prevCurrent=S?.current,wasRunning=S?.running,wasBlocked=S?.writeBlock||''
 try{
   let data=await api(force?'refresh':S?'poll':'load')
   if(busy||S?.rev!==rev||($('dialog').open&&!reviewing&&!pendingWrite)||drag)return
   if(data.nodes){
     const initial=!S
     accept(data,initial);render()
     if(follow&&prevCurrent!==S.current&&editable(by.get(S.current))&&!selected.size&&!q)
       openGroup(by.get(S.current).parent,S.current)
     if(data.matched)toast(data.matched)
     if(initial){
       revealNav()
       document.querySelector('.row.active')?.scrollIntoView({block:'nearest'})
     }else if(force)toast(tr('app.toast.refreshed'))
   }else updateShort(data)
   if((reviewing||pendingWrite)&&$('dialog').open&&((reviewing&&data.nodes)||rev!==S.rev||
       wasRunning!==data.running||wasBlocked!==(S.writeBlock||''))){
     const scroll=$('content').scrollTop
     const opened=[...$('content').querySelectorAll('details')].map(x=>x.open)
     review()
     $('content').querySelectorAll('details').forEach((x,i)=>x.open=!!opened[i])
     $('content').scrollTop=scroll
   }
 }catch(e){
   offline=true
   if(!S){
     offlineError=e.message
     $('rows').innerHTML='<div class="waiting">'+esc(e.message)+'<br>'+esc(tr('app.offlineRetry'))+'</div>'
     if(!$('bar').querySelector('[data-act="snapshot"]'))$('bar').innerHTML=btn('archive',tr('app.bar.snapshot'),'snapshot')+btn('workshop',tr('app.bar.workshop'),'workshop')+paintPad.trigger()
   }
   else renderBar()
   if(force)notifyError(e)
 }finally{polling=false}
}
const toolIcons={1:'search',2:'hand',3:'refresh',101:'pen',102:'pencil',103:'marker',104:'brush',
 105:'spray',106:'eraser',109:'blend',110:'flat',111:'sparkle',112:'brush',113:'marker',114:'stamp',
 202:'lasso',300:'eyedrop',301:'transform',302:'layers',350:'target',401:'wand',403:'contrast',
 500:'type',600:'box',601:'box',610:'bubble',611:'bubble',800:'rule',900:'layers',910:'grid',1000:'swirl'}
function ico(n){
 const glyph={hand:'hand',zoom:'search',rotate:'refresh',eyedropper:'eyedrop',clone:'stamp',
   selection:n.selectShape==='ellipse'?'selEllipse':'marquee',polySelect:'nodePath',lassoSelect:'lasso',magneticSelect:'magnet',
   shrinkSelect:'selContract',autoSelect:'wand',selectionPen:'selAdd',selectionEraser:'selRemove',dustSelect:'dot',
   lassoFill:'lasso',encloseFill:'bucket',fill:'bucket',fillPen:'narrow',contourFill:'contour',moveLayer:'transform',selectLayer:'layers',
   moveTone:'toneDots',moveGrid:'net',vector:'vectorNew',object:'transform',ruler:'ruleMark',text:'type',
   frame:'box',divideFrame:'box',balloon:'bubble',balloonTail:'bubble',lightTable:'lightSheet',timeline:'nextCel',
   gradient:'contrast',liquify:'swirl',eraser:'eraser',blur:'blend',smudge:'blend'}[n.toolType]
 if(glyph)return glyph
 const id=n.icon
 if(toolIcons[id])return toolIcons[id]
 if(id>=120&&id<=130||id>=620&&id<=622)return 'sparkle'
 if(id>=200&&id<=205)return 'lasso'
 if(id>=210&&id<=218||id>=700&&id<=705)return 'shape'
 if(id>=400&&id<=407)return 'bucket'
 if(!id&&by.has(n.selected))return ico(by.get(n.selected))
 if(/铅笔|鉛筆/.test(n.name))return 'pencil'
 if(/噴|喷/.test(n.name))return 'spray'
 if(/橡皮/.test(n.name))return 'eraser'
 if(/装饰|纹理|物品/.test(n.name))return 'dot'
 if(/线|畫|鉛|笔/.test(n.name))return 'pen'
 return counts.get(n.id)?'brush':'layers'
}
function toolGlyph(n){
 const color=/^#[a-f0-9]{6}$/i.test(n.iconColor)?n.iconColor:''
 const mark=icon(n.kind==='root'?'all':ico(n))
 if(!color)return mark
 const [r,g,b]=color.slice(1).match(/../g).map(x=>parseInt(x,16))
 const ink=r*299+g*587+b*114>142000?'#262529':'#fff'
 return mark.replace('<path','<rect x="0" y="0" width="24" height="24" rx="2" fill="'+color+'" stroke="none"/><path transform="translate(2 2) scale(.8333)" stroke="'+ink+'"')
}
function currentTool(){
 const n=by.get(group)
 return n.kind==='group'?by.get(n.parent):n
}
function openTool(id){
 const t=by.get(id)
 if(!t||t.kind==='root')return openGroup(S.root)
 const preferred=kids.get(id).find(g=>g.id===t.selected&&(!g.hidden||available.get(g.id)))
 const first=preferred||kids.get(id).find(g=>!g.hidden||available.get(g.id))
 openGroup(first?.id||id)
}
function renderPalette(){
 const tool=currentTool(),rail=$('rail'),shelf=$('shelf')
 const list=[by.get(S.root),...kids.get(S.root).filter(n=>!n.hidden||available.get(n.id))]
 rail.innerHTML=list.map(item=>{
   const on=!q&&tool.id===item.id,label=esc(item.name||tr('app.allBrushes'))
   return '<button data-tool="'+item.id+'" aria-label="'+label+'" aria-pressed="'+on+'" data-tip="'+label+
    '" data-detail="'+esc(tr('app.palette.paintableCount',{count:fmt(available.get(item.id))}))+'" class="'+(on?'on':'')+'">'+toolGlyph(item)+'</button>'
 }).join('')
 const groups=tool.kind!=='tool'||q?[]:kids.get(tool.id).filter(g=>!g.hidden||available.get(g.id)||g.id===group)
 const changed=shelf.dataset.tool!==tool.id
 shelf.dataset.tool=tool.id
 shelf.hidden=!groups.length
 shelf.innerHTML=groups.map(g=>{
   const active=g.id===group
   return '<div role="tab" tabindex="'+(active||group===tool.id&&g===groups[0]?0:-1)+'" aria-selected="'+active+
    '" aria-controls="rows" data-nav="'+g.id+'" data-tip="'+esc(g.name)+'" data-detail="'+esc(tr('app.palette.paintableCount',{count:fmt(available.get(g.id))}))+
    '" class="group'+(active?' current':'')+'" draggable="'+(!g.hidden&&!S.conflict)+'">'+
    toolGlyph(g)+'<span>'+esc(g.name)+'</span></div>'
 }).join('')
 if(changed)shelf.scrollTop=0
 shelf.querySelector('.current')?.scrollIntoView({block:'nearest'})
 rail.querySelector('.on')?.scrollIntoView({block:'nearest'})
}
function path(n){
 let a=by.get(n.parent),b=by.get(a?.parent)
 return [b?.name,a?.name,n.name].filter(Boolean).join(' / ')
}
function editable(n){return n?.kind==='brush'&&!n.hidden}
function targets(){
 return selected.size?visible.filter(n=>selected.has(n.id)):[]
}
function activeGroup(){return by.get(group)?.kind==='group'&&!q&&!filter}
function navItem(n,level){
 const count=available.get(n.id),isTool=n.kind==='tool',op=expanded.has(n.id)
 const current=n.id===group&&!q
 return '<div class="navitem '+(current?'current ':'')+level+'" tabindex="0" role="treeitem" aria-selected="'+current+'" '+(isTool?'aria-expanded="'+op+'"':'')+
 ' data-nav="'+n.id+'" '+(n.kind==='group'&&!n.hidden?'draggable="true"':'')+'>'+
 (isTool?'<span class="arrow">'+icon(op?'open':'next')+'</span>':'')+
 (isTool||level==='all'?toolGlyph(n):icon('folder'))+'<span>'+esc(n.name||tr('app.allBrushes'))+'</span><small>'+fmt(count)+'</small></div>'
}
function renderTree(){
 renderPalette()
 let nav=navItem(by.get(S.root),'all')
 for(const item of kids.get(S.root)){
   if(!available.get(item.id)&&!allTools&&item.id!==currentTool().id)continue
   nav+=navItem(item,'tool')
   if(expanded.has(item.id))for(const g of kids.get(item.id)){
     if(available.get(g.id)||allTools||g.id===group)nav+=navItem(g,'group')
   }
 }
 $('tree').innerHTML=nav
 $('folders').innerHTML=btn('target',tr(follow?'app.tree.unfollow':'app.tree.follow'),'locate',false,follow?'on':'')+
 btn('show',tr(allTools?'app.tree.paintableGroupsOnly':'app.tree.allGroups'),'more',false,allTools?'on':'')+
 btn('collapse',tr('app.tree.collapse'),'collapse')+btn('x',tr('app.tree.close'),'left')
}
function renderBar(){
 const dirty=S.steps.length>0
 $('sync').className=offline||S.conflict?'bad':S.running?'watch':'ready'
 $('sync').lastElementChild.textContent=tr(offline?'app.sync.offline':S.conflict?'app.sync.conflict':S.test?'app.sync.test':S.running?'app.sync.running':'app.sync.exited')
 $('sync').dataset.tip=tr(offline?'app.sync.tip.offline':S.conflict?'app.sync.tip.conflict':S.test?'app.sync.tip.test':S.running?'app.sync.tip.running':'app.sync.tip.exited')
 if(S.writeBlock){
   $('sync').className='bad restricted'
   $('sync').dataset.tip=$('sync').lastElementChild.textContent+' · '+trBe(S.writeBlock)
   $('sync').lastElementChild.textContent=tr('app.sync.restricted')
 }
 $('bar').innerHTML=btn('undo',tr('app.bar.undo'),'undo',!dirty||S.conflict)+btn('redo',tr('app.bar.redo'),'redo',!S.redo||S.conflict)+sep+
 btn('refresh',tr('app.bar.refresh'),'refresh')+
 btn('archive',tr('app.bar.snapshot'),'snapshot',false,snapshotActive()?'on':'')+
 btn('tray',tr('app.bar.review'),'review',false,dirty?'has':'')+
 btn('save',tr(S.writeBlock?'app.bar.saveBlocked':S.conflict?'app.bar.saveConflict':S.running?'app.bar.saveRunning':'app.bar.saveApply'),'review',!dirty&&!S.conflict,'main')+sep+
 btn('workshop',tr('app.bar.workshop'),'workshop')+paintPad.trigger()+btn('right',tr('app.bar.toggleRight'),'right')
 $('pending').textContent=S.conflict?tr('app.pending.conflict'):dirty?tr('app.pending.saved',{count:S.steps.length}):tr('app.pending.none')
 $('pending').className=dirty?'dirty':''
 $('warning').hidden=!S.conflict&&!S.warnings.length
 $('warning').innerHTML=S.conflict?esc(tr('app.warning.conflict'))+btn('tray',tr('app.warning.reviewDraft'),'review'):esc(S.warnings.map(trBe).join(' · '))
}
function renderActions(){
 const n=targets().length,disabled=!n||S.conflict,sort=!activeGroup()||S.conflict
 $('actions').innerHTML=btn('rename',tr('app.actions.rename'),'rename',disabled)+btn('move',tr('app.actions.move'),'move',disabled)+
 btn('folderadd',tr('app.actions.group'),'group',disabled)+sep+btn('up',tr('app.actions.up'),'up',sort||!n)+btn('down',tr('app.actions.down'),'down',sort||!n)+
 btn('sort',tr('app.actions.sort'),'sort',sort||visible.filter(editable).length<2)+sep+
 btn('filter',tr('app.actions.filter'),'filter',false,filter?'on':'')
 $('selection').textContent=n?tr('app.footer.selected',{count:fmt(n)}):''
 $('total').textContent=tr('app.footer.total',{count:fmt(counts.get(S.root))})
 const size=visible.filter(editable).length
 const selectAllTip=esc(tr('app.actions.selectAll'))
 $('allBox').innerHTML='<input type="checkbox" aria-label="'+selectAllTip+'" data-tip="'+selectAllTip+'" data-key="Ctrl A" id="checkAll" '+(!size?'disabled':'')+'>'
 $('checkAll').checked=n>0&&size===n;$('checkAll').indeterminate=n>0&&n<size
 const tiles=document.body.classList.contains('tiles')
 $('viewbar').innerHTML=btn('contrast',tr(light?'app.view.darkPreview':'app.view.lightPreview'),'light',false,light?'on':'')+sep+
  btn('gridview',tr('app.view.tiles'),'tiles',false,tiles?'on':'')+btn('listview',tr('app.view.list'),'list',false,tiles?'':'on')
 $('viewbar').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.classList.contains('on')))
}
function crumb(){
 const n=by.get(group),g=n.kind==='group'
 const title=q?tr('app.crumb.searchResults'):n.name||tr('app.allBrushes')
 const info=tr('app.crumb.info',{total:fmt(visible.length),brushes:fmt(visible.filter(x=>x.kind==='brush').length)})
 $('crumb').innerHTML=btn('left',tr('app.crumb.toggleLeft'),'left')+
 (g&&!q?'<span class="anc">'+esc(by.get(n.parent).name)+icon('next')+'</span>':'')+
 '<b data-tip="'+esc(title)+'">'+esc(title)+'</b><small data-tip="'+esc(info)+'">'+fmt(visible.length)+'</small>'+
 (g&&!q?btn('write',tr('app.crumb.renameGroup'),'renamegroup',S.conflict):'')+
 (filter?btn('x',tr('app.crumb.clearFilter'),'clearfilter'):'')
}
function findRows(){
 const words=lower(q).split(/\s+/)
 return S.nodes.filter(n=>{
   if(!['brush','other'].includes(n.kind))return false
   if(!canPaint(n)&&(q||group===S.root)&&!allTools)return false
   if(filter==='native'?!n.native:filter==='estimate'?n.native||!hasPreview(n):filter&&n.style!==filter&&n.toolType!==filter)return false
   if(q){
     const value=lower([path(n),...(n.refs||[]).flat(),style(n),categoryLabel(n.style),toolAliases[n.toolType],areaTerms(n)].join(' '))
     return words.every(w=>value.includes(w))
   }
   return group===S.root||n.parent===group||by.get(n.parent).parent===group
 })
}
function photo(n,large=false){
 if(!n.native&&n.gradientStops?.length)return '<span class="ramp" data-ramp="'+esc(n.id)+'"></span>'
 if(!hasPreview(n))return '<span class="noimg">'+toolGlyph(n)+'</span>'
 return '<img draggable="false" width="191" height="35" '+(large?'':'loading="lazy"')+' alt="" src="img/'+S.preview+'/'+n.id+'">'
}
function showRamps(container){
 for(const bar of container.querySelectorAll('[data-ramp]'))bar.style.backgroundImage=rampStyle(by.get(bar.dataset.ramp))
}
function renderRows(reset=false){
 visible=findRows()
 const keep=new Set(visible.map(n=>n.id))
 selected=new Set([...selected].filter(i=>keep.has(i)))
 if(!keep.has(focusId))focusId=visible.find(n=>selected.has(n.id))?.id||visible[0]?.id
 if(!keep.has(anchor))anchor=focusId
 const nested=q||by.get(group).kind!=='group'
 const html=visible.map(n=>{
   const id=n.id, writable=editable(n),sel=selected.has(id),par=by.get(n.parent)
   return '<div class="row grid '+(id===focusId?'active ':'')+(sel?'picked ':'')+(writable?'':'other')+'" id="r'+id+'" role="option" aria-selected="'+sel+'" data-id="'+id+'" draggable="'+(writable&&!S.conflict)+'">'+
    '<span class="cell">'+(writable?'<input type="checkbox" tabindex="-1" aria-label="'+esc(tr('app.row.select',{name:n.name}))+'" '+(sel?'checked':'')+'>':icon('layers'))+'</span>'+
    '<div class="sample">'+photo(n)+'</div><div class="names" data-tip="'+esc(path(n))+'"><span>'+esc(n.name)+'</span>'+
    (nested?'<small>'+esc(by.get(par.parent).name+' / '+par.name)+'</small>':'')+'</div>'+
    '<span class="styleCol">'+esc(style(n))+'</span><span class="marks">'+(n.locked?icon('lock'):'')+
    (hasPreview(n)?'<i data-tip="'+esc(source(n))+'" class="'+(n.native?'':'approx')+'"></i>':'')+'</span></div>'
 }).join('')
 $('rows').innerHTML=html||'<div class="waiting">'+icon('search')+esc(tr('app.rows.empty'))+
   (q||filter?btn('x',tr('app.rows.resetSearch'),'resetSearch'):'')+'</div>'
 showRamps($('rows'))
 if(reset)$('rows').scrollTop=0
 $('rows').setAttribute('aria-activedescendant',focusId?'r'+focusId:'')
}
function render(reset=false){renderTree();renderBar();renderRows(reset);crumb();renderActions();inspect()}
function revealNav(){$('tree').querySelector('.current')?.scrollIntoView({block:'nearest'})}
function openGroup(id,focus,select=false){
 group=id;q='';filter='';$('query').value=''
 let n=by.get(id)
 if(n.kind==='group')expanded.add(n.parent)
 if(n.kind==='tool')expanded.add(n.id)
 focusId=focus||n.selected
 anchor=focusId;selected.clear()
 if(select&&editable(by.get(focus)))selected.add(focus)
 render(true);revealNav()
 if(focus)$('r'+focus)?.scrollIntoView({block:'nearest'})
 if(window.innerWidth<840)document.body.classList.remove('leftOpen')
}
function inspect(){
 const n=by.get(focusId)
 paintPad.selection(n)
 $('inspectbar').innerHTML=btn('workshop',tr('inspect.copyToWorkshop'),'workshop')+btn('target',tr(follow?'app.tree.unfollow':'app.tree.follow'),'locate',!by.has(S.current),follow?'on':'')+btn('x',tr('inspect.close'),'right')
 if(!n){$('inspector').innerHTML='<div class="waiting">'+icon('brush')+esc(tr('inspect.empty'))+'</div>';return}
 const fact=(label,v,pct)=>'<div class="fact"><span>'+esc(label)+'</span>'+
   (pct==null?'':'<meter min="0" max="100" aria-label="'+esc(label)+'" value="'+esc(pct)+'"></meter>')+'<b>'+esc(v)+'</b></div>'
 let html='<div class="detail"><h2>'+toolGlyph(n)+'<span>'+esc(n.name)+'</span></h2><small>'+esc(path(n).split(' / ').slice(0,2).join(' / '))+'</small>'+
 '<div class="large '+(light?'light':'')+'">'+photo(n,true)+'</div><div class="meta">'+esc(style(n))+'<span><i class="'+(n.native?'':'approx')+'"></i>'+esc(source(n))+'</span></div></div>'
 if(n.style){
  html+='<div class="facts">'+fact(tr('inspect.fact.size'),n.size?n.size+' '+n.unit:'—')+fact(tr('inspect.fact.opacity'),n.opacity==null?'—':n.opacity+'%',n.opacity)+fact(tr('inspect.fact.flow'),n.flow==null?'—':n.flow+'%',n.flow)+fact(tr('inspect.fact.dual'),tr(n.dual?'inspect.enabled':'inspect.disabled'))+'</div>'
  for(const [slot,refs] of (n.refs||[]).entries()){
    if(!refs.length&&slot>0)continue
    html+='<div class="material"><h3>'+esc(tr('inspect.slot.'+slot))+' <small>'+refs.length+'</small></h3>'
    if(!refs.length)html+='<small>'+esc(tr(n.style==='no-tip'?'inspect.noTipRef':'inspect.builtinTip'))+'</small>'
    html+='<div class="refs">'+refs.map((name,i)=>'<button data-act="material" data-slot="'+slot+'" data-index="'+i+'" aria-label="'+esc(name)+'" data-tip="'+esc(name)+'"><img loading="lazy" alt="" src="img/'+S.preview+'/'+n.id+'/'+slot+'/'+i+'"></button>').join('')+'</div>'
    if(refs.length===1)html+='<small>'+esc(refs[0])+'</small>'
    html+='</div>'
  }
 }else if(!canPaint(n))html+='<div class="facts">'+esc(tr('app.source.viewOnly'))+'</div>'
 $('inspector').innerHTML=html;showRamps($('inspector'));$('inspector').scrollTop=0
}

function modal(title,html,buttons='',ok=null){
 hideTip()
 reviewing=false;pendingWrite=''
 $('title').textContent=title
 $('close').innerHTML=settingsDraft?btn('chevronLeft',tr('dialog.backToSettings'),'update_back'):btn('x',tr('dialog.close'),'close')
 $('content').innerHTML=html+'<div id="problem" role="alert"></div>'
 $('dialogbuttons').innerHTML=buttons
 $('dialogbuttons').hidden=!buttons
 confirmFn=ok
 if(!$('dialog').open)$('dialog').showModal()
 $('content').scrollTop=0
 const first=$('content').querySelector('input,select')
 if(first){first.focus();if(first.type==='text')first.select()}
}
const okBtn=(tip=tr('dialog.ok'),cls='main')=>btn('check',tip,'ok',false,cls)
const field=(id,label,value='',ph='')=>'<label>'+esc(label)+'<input type="text" maxlength="128" autocomplete="off" id="'+id+'" value="'+esc(value)+'" placeholder="'+esc(ph)+'"></label>'
function rename(list){
 if(!list.length)return
 let one=list.length===1
 const html=one?field('newName',tr('dialog.rename.name'),list[0].name):
 '<div class="pair">'+field('prefix',tr('dialog.rename.prefix'))+field('suffix',tr('dialog.rename.suffix'))+field('find',tr('dialog.rename.find'),'',tr('dialog.rename.findPlaceholder'))+field('replace',tr('dialog.rename.replace'))+
 field('format',tr('dialog.rename.format'),'{name}',tr('dialog.rename.formatPlaceholder'))+'<label>'+esc(tr('dialog.rename.startNumber'))+'<input id="number" type="number" min="0" max="99999" value="1"></label></div><small>'+esc(tr('dialog.rename.templateHint'))+'</small><div class="changes" id="renames"></div>'
 let ops=[]
 modal(one?tr('dialog.rename.title'):tr('dialog.rename.batchTitle',{count:list.length}),html,okBtn(tr('dialog.rename.confirm')),()=>edit(ops,one?tr('dialog.rename.stepOne',{from:short(list[0].name),to:short(ops[0]?.name||'')}):tr('dialog.rename.stepBatch',{count:ops.length})))
 function update(){
   ops=list.map((n,i)=>{
     let name=n.name
     if(one)name=$('newName').value
     else{
       if($('find').value)name=name.split($('find').value).join($('replace').value)
       const num=String((Number($('number').value)||0)+i)
       name=[$('prefix').value,$('format').value,$('suffix').value].join('').replace(/\{(name|n{1,6})\}/g,(_,k)=>k==='name'?name:num.padStart(k.length,'0'))
     }
     return {op:'rename',id:n.id,name}
   }).filter(o=>o.name!==by.get(o.id).name)
   if(!one)$('renames').innerHTML=ops.map(o=>'<div>'+esc(by.get(o.id).name)+icon('next')+'<b>'+esc(o.name)+'</b></div>').join('')
 }
 $('content').querySelectorAll('input').forEach(el=>el.oninput=update)
 update()
}
function moveOps(list,parent,before=null,extra=[]){
 const ids=list.map(n=>n.id)
 if(!ids.length||ids.includes(before))return
 const from=list[0].parent
 const same=ids.every(i=>by.get(i).parent===parent)
 let dest=by.get(parent)?.name||extra[0]?.name
 if(list[0].kind==='group'){
   return edit([{op:'move',ids,parent,before}],tr('dialog.move.stepGroupOrder',{name:list[0].name}),()=>openGroup(list[0].id))
 }
 return edit([...extra,{op:'move',ids,parent,before}],tr(same?'dialog.move.stepReorder':'dialog.move.stepMove',{dest,count:ids.length}),()=>{
   if(!same||from!==group||!activeGroup())openGroup(parent,ids[0])
   focusId=ids[0];selected=new Set(ids);anchor=ids[0]
   requestAnimationFrame(()=>$('r'+focusId)?.scrollIntoView({block:'nearest'}))
 })
}
function destination(create=false){
 const list=targets();if(!list.length)return
 const parent=by.get(list[0].parent)
 const tools=kids.get(S.root).filter(item=>!item.hidden)
 const options=tools.map(item=>create?'<option value="'+item.id+'" '+(item.id===parent.parent?'selected':'')+'>'+esc(item.name)+'</option>':
 '<optgroup label="'+esc(item.name)+'">'+kids.get(item.id).filter(g=>!g.hidden).map(g=>'<option value="'+g.id+'" '+(g.id===parent.id?'selected':'')+'>'+esc(item.name+' / '+g.name)+'</option>').join('')+'</optgroup>').join('')
 modal(tr(create?'dialog.move.titleCreate':'dialog.move.titleMove',{count:list.length}),
 '<label>'+esc(tr(create?'dialog.move.parentTool':'dialog.move.targetGroup'))+'<select id="dest">'+options+'</select></label>'+
 (create?field('gname',tr('dialog.move.newGroupName')):'<label>'+esc(tr('dialog.move.insertPos'))+'<select id="place"><option value="last">'+esc(tr('dialog.move.posLast'))+'</option><option value="first">'+esc(tr('dialog.move.posFirst'))+'</option></select></label>')+
 '<div class="mini">'+list.slice(0,6).map(n=>'<span>'+esc(n.name)+'</span>').join('')+(list.length>6?'…':'')+'</div>',
 btn(create?'move':'folderadd',tr(create?'dialog.move.switchToMove':'dialog.move.switchToCreate'),create?'move':'group')+okBtn(tr('dialog.move.confirm')),()=>{
  const d=$('dest').value
  if(create){
    const id=crypto.randomUUID().replaceAll('-','')
    return moveOps(list,id,null,[{op:'group',parent:d,id,name:$('gname').value}])
  }
  const first=kids.get(d).find(n=>!selected.has(n.id))?.id
  return moveOps(list,d,$('place').value==='first'?first||null:null)
 })
 if(create)$('gname').focus()
}
function nudge(delta){
 if(!activeGroup()||!selected.size)return
 let order=kids.get(group).slice()
 let ops=[]
 for(let j=0;j<order.length;j++){
    const i=delta===1?order.length-1-j:j,n=order[i],neighbor=order[i+delta]
    if(!selected.has(n.id)||!neighbor||selected.has(neighbor.id))continue
    ops.push({op:'move',ids:[n.id],parent:group,before:delta<0?neighbor.id:order[i+2]?.id||null})
    order[i+delta]=n;order[i]=neighbor
 }
 if(ops.length)edit(ops,tr('dialog.nudge.step',{name:by.get(group).name}),()=>requestAnimationFrame(()=>$('r'+focusId)?.scrollIntoView({block:'nearest'})))
}
function sortDialog(){
 let list=visible.filter(editable)
 if(list.length<2)return
 modal(tr('dialog.sort.title',{name:by.get(group).name}),'<label>'+esc(tr('dialog.sort.orderLabel'))+'<select id="order"><option>'+esc(tr('dialog.sort.nameAsc'))+'</option><option>'+esc(tr('dialog.sort.nameDesc'))+'</option><option>'+esc(tr('dialog.sort.brushType'))+'</option><option>'+esc(tr('dialog.sort.reverse'))+'</option></select></label><small>'+esc(tr('dialog.sort.note',{count:list.length}))+'</small>',okBtn(tr('dialog.sort.confirm')),()=>{
   const compare=new Intl.Collator(I18N.localeTag(),{numeric:true}).compare
   let k=$('order').selectedIndex
   if(k===3)list.reverse()
   else list.sort((a,b)=>k===2?compare(style(a),style(b)):compare(a.name,b.name)*(k===0?1:-1))
   let ops=[],cursor=0,after=null
   const ordered=kids.get(group).map(n=>editable(n)?list[cursor++]:n)
   for(const n of ordered.reverse()){
     if(editable(n))ops.push({op:'move',ids:[n.id],parent:group,before:after})
     after=n.id
   }
   edit(ops,tr('dialog.sort.title',{name:by.get(group).name}))
 })
}
function filterDialog(){
 const types=Object.fromEntries(toolTypeKeys.filter(k=>S.nodes.some(n=>n.toolType===k&&canPaint(n))).map(k=>[k,toolName(k)]))
 const cats=Object.fromEntries(categoryKeys.map(k=>[k,categoryLabel(k)]))
 modal(tr('dialog.filter.title'),'<label>'+esc(tr('dialog.filter.scopeLabel'))+'<select id="type">'+Object.entries({'':tr('dialog.filter.all'),native:tr('app.source.native'),estimate:tr('app.source.approx'),...types,...cats}).map(([k,v])=>'<option value="'+k+'" '+(k===filter?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>',okBtn(tr('dialog.filter.confirm')),()=>{
   filter=$('type').value;$('dialog').close();selected.clear();render(true)
 })
}
function review(){
 const conflict=S.conflict,blocked=offline||S.running||conflict||!!S.writeBlock
 let text=tr(conflict?'dialog.review.conflictText':
   S.running?(S.test?'dialog.review.runningTestText':S.steps.length?'dialog.review.runningStepsText':'dialog.review.runningIdleText'):
   S.steps.length?'dialog.review.exitedStepsText':'dialog.review.exitedIdleText')
 let rows=S.steps.map((b,i)=>'<details><summary>'+String(i+1).padStart(2,'0')+'　'+esc(b.label)+'</summary>'+
   b.ops.map(o=>'<p>'+esc(o.op==='move'?tr('dialog.review.opMove',{dest:by.get(o.parent)?.name||tr('dialog.review.newGroup'),items:o.ids.map(id=>by.get(id)?.name||id).join(tr('dialog.review.listSep')),pos:o.before?tr('dialog.review.beforeTarget',{target:by.get(o.before)?.name||tr('dialog.review.target')}):tr('dialog.review.atEnd')}):o.op==='group'?tr('dialog.review.opGroup',{name:o.name}):tr('dialog.review.opRename',{from:b.names?.[o.id]||tr('dialog.review.originalName'),to:o.name}))+'</p>').join('')+'</details>').join('')
 const restriction=S.writeBlock?'<p class="writeLimit" role="alert">'+icon('warning')+'<span>'+esc(trBe(S.writeBlock))+'</span></p>':''
 modal(tr('dialog.review.title'),restriction+'<div class="changes">'+rows+'</div>'+(!restriction||conflict?'<p>'+esc(text)+'</p>':'')+
   (S.restore?'<small>'+esc(tr('dialog.review.backupBeforeWrite',{path:S.restore}))+'</small>':'')+'<p class="file">'+esc(S.source)+'</p>',
   btn('trash',tr('dialog.review.discard'),'discard',!S.steps.length&&!S.redo,'danger')+
   btn('restore',tr('dialog.review.restore'),'restore',blocked||!S.restore||!!S.steps.length||!!S.redo)+
   btn('export',tr('dialog.review.export'),'export',conflict||offline)+
   '<span class="grow"></span>'+
   (conflict?btn('change',tr('dialog.review.rebase'),'rebase',!S.steps.length,'main'):
    (S.running?btn('target',tr('dialog.review.native'),'native',!nativeReady(),'main'):
     btn('save',tr('dialog.review.commit'),'commit',blocked||!S.steps.length,'main'))))
 reviewing=true
}
let writing=false
async function applyLibrary(cmd){
 if(busy||!S||!$('dialog').open||!['commit','restore'].includes(cmd))return
 if(S.writeBlock||S.running||offline||S.conflict)return review()
 const warn=e=>{e.preventDefault();e.returnValue=''}
 writing=true;busyOn(true)
 window.addEventListener('beforeunload',warn)
 modal(tr('dialog.write.progressTitle.'+cmd),
   '<p class="writeProgress" role="status">'+icon('refresh')+'<span id="writeStatus">'+esc(tr('dialog.write.status'))+'</span><span id="writeTime" aria-hidden="true">'+esc(tr('dialog.write.elapsed',{seconds:fmt(0)}))+'</span></p>'+
   '<small>'+esc(tr('dialog.write.caution'))+'</small>')
 $('close').replaceChildren()
 const start=performance.now()
 let slowShown=false
 const timer=setInterval(()=>{
   const seconds=Math.floor((performance.now()-start)/1000)
   $('writeTime').textContent=tr('dialog.write.elapsed',{seconds:fmt(seconds)})
   if(seconds>=15&&!slowShown){slowShown=true;$('writeStatus').textContent=tr('dialog.write.slowStatus')}
 },1000)
 try{
   const data=await api(cmd,{confirm:cmd})
   if(!Array.isArray(data?.nodes)||!data.nodes.length||!Array.isArray(data.steps)||
       typeof data.result!=='string'||!data.result)throw Error(tr('dialog.write.incomplete'))
   accept(data);render()
   resultDialog(cmd,data.result)
 }catch(e){
   if(e.writeBlocked)return review()
   const desc=e.message==='Failed to fetch'?tr('dialog.write.connectionLost'):e.message
   modal(tr('dialog.write.verifyTitle.'+cmd),
     '<p>'+esc(tr(e.serverStatus===409?'dialog.write.conflictHint':'dialog.write.uncertainHint'))+'</p>',
     btn('x',tr('dialog.closeAndRefresh'),'close',false,'main'))
   $('problem').textContent=desc||tr('dialog.write.noResult')
 }finally{
   clearInterval(timer)
   window.removeEventListener('beforeunload',warn)
   writing=false;busyOn(false)
   $('dialogbuttons').lastElementChild?.focus()
 }
}
function confirmAction(cmd){
 if(['commit','restore'].includes(cmd)&&S.writeBlock)return review()
 const vars=cmd==='commit'?{count:S.steps.length}:cmd==='restore'?{backup:S.restore}:undefined
 modal(tr('dialog.confirm.'+cmd+'.title'),'<p>'+esc(tr('dialog.confirm.'+cmd+'.body',vars))+'</p>'+(['commit','restore'].includes(cmd)?'<p class="file">'+esc(S.source)+'</p>':''),
  btn('undo',tr('dialog.back'),'review')+okBtn(tr('dialog.confirm.'+cmd+'.ok'),cmd==='rebase'?'main':'danger solid'),
  ()=>['commit','restore'].includes(cmd)?applyLibrary(cmd):action(cmd,{confirm:cmd}))
 if(['commit','restore'].includes(cmd))pendingWrite=cmd
}
function resultDialog(cmd,p){
 modal(tr('dialog.result.title.'+cmd),'<p>'+esc(tr(cmd==='export'?'dialog.result.body.export':'dialog.result.body.applied'))+'</p><p class="file" id="filename">'+esc(p)+'</p>',btn('copy',tr('dialog.result.copyPath'),'copy')+(cmd!=='export'&&S.launchable?btn('pen',tr('dialog.result.launchCsp'),'launch'):'')+btn('check',tr('dialog.done'),'close',false,'main'))
}

// Snapshot paths always come from the server's inventory. A lost reply can only trigger a status read.
let snapshotData,snapshotTimer,snapshotPending=false,snapshotSeq=0,snapshotName='',snapshotPlanId='',restoredJob=''
const snapshotOpen=()=>$('dialog').open&&!!$('snapshotPanel')
const snapshotActive=()=>snapshotData?.job?.state==='busy'
const snapshotHistory=data=>(data?.history??(data?.latest?[data.latest]:[])).filter(item=>
 typeof item?.name==='string'&&!/[\\/:]/.test(item.name)&&item.name.endsWith('.zip'))
const snapshotChosen=()=>snapshotHistory(snapshotData).find(item=>item.name===snapshotName)
const snapshotActionName=a=>tr('snap.action.'+a)
function snapshotSize(bytes){
 const unit=bytes>=1e9?3:bytes>=1e6?2:bytes>=1e3?1:0
 return (bytes/1000**unit).toLocaleString(I18N.localeTag(),{maximumFractionDigits:2})+' '+['B','KB','MB','GB'][unit]
}
function snapshotLabel(item){
 const date=item.name.match(/^CSP-Brushes-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-\d{6}-([a-f0-9]{8})\.zip$/)
 const text=date?date[1]+'-'+date[2]+'-'+date[3]+'  '+date[4]+':'+date[5]+':'+date[6]+' · '+date[7]:item.name
 return esc(text)+' · '+snapshotSize(item.size)
}
function snapshotMessage(job){
 const action=snapshotActionName(job.action)
 if(job.state==='cancelled')return tr('snap.msg.cancelled',{action})
 if(job.state!=='done'||!job.result)return tr('snap.msg.incomplete',{action})
 if(job.result.missing)return tr('snap.msg.missingMaterials')
 return tr('snap.msg.done.'+job.action)
}
function snapshotBlock(){
 if(snapshotData.running)return tr('snap.block.running')
 if(S?.steps.length||S?.redo||S?.conflict)return tr('snap.block.drafts')
 return trBe(S?.writeBlock||'')
}
function snapshotProgress(job){
 const title=tr('snap.progress.title.'+job.action)
 if(!$('snapshotProgress')||$('title').textContent!==title){
   modal(title,'<div id="snapshotPanel"><p class="snapshotLine"><span id="snapshotPhase" role="status"></span><span id="snapshotPercent"></span></p>'+
     '<progress id="snapshotProgress" aria-labelledby="snapshotPhase" max="100"></progress>'+
     '<small id="snapshotHint"></small></div>',
     btn('stop',tr('snap.progress.cancel',{action:snapshotActionName(job.action)}),'snapshot_cancel',false,'danger'))
   $('close').firstElementChild.focus()
 }
 $('snapshotPhase').textContent=job.phase
 $('snapshotPercent').textContent=Math.floor(job.percent)+'%'
 $('snapshotProgress').value=job.percent
 $('dialogbuttons').firstElementChild.disabled=job.cancellable===false
 $('snapshotHint').textContent=tr(job.cancellable===false?'snap.progress.hint.writing':
   job.action==='restore'?'snap.progress.hint.restore':'snap.progress.hint.default')
 $('problem').textContent=''
}
function snapshotConfirm(job){
 const r=job.result,blocked=snapshotBlock()
 const canRestore=!blocked&&!r.missing&&r.token&&(r.change||r.add)
 modal(tr('snap.confirm.title'),'<div id="snapshotPanel">'+
   '<p class="file">'+esc(r.name)+'</p><small>'+esc(tr('snap.confirm.summary',{brushes:fmt(r.brushes),materials:fmt(r.materials)}))+'</small>'+
   '<dl class="snapshotDiff">'+[['replace',r.change],['add',r.add],['unchanged',r.unchanged]].map(([key,n])=>
     '<div><dt>'+esc(tr('snap.confirm.diff.'+key))+'</dt><dd>'+esc(tr('snap.confirm.files',{count:fmt(n)}))+'</dd></div>').join('')+'</dl>'+
   (r.warning?'<p class="caution">'+esc(r.warning)+'</p>':'')+
   (r.missing?'<p class="caution">'+esc(tr('snap.confirm.missing',{count:fmt(r.missing)}))+'</p>':'')+
   (blocked?'<p class="caution">'+esc(blocked)+'</p>':'')+
   (canRestore?'<small>'+esc(tr('snap.confirm.keepClosed'))+'</small>'+
     '<label class="nativeConsent"><input id="snapshotAck" type="checkbox">'+esc(tr('snap.confirm.consent'))+'</label>':
     !r.change&&!r.add?'<p>'+esc(tr('snap.confirm.noDiff'))+'</p>':'')+'</div>',
   btn('undo',tr('snap.confirm.back'),'snapshot_back')+
   (canRestore?btn('restore',tr('snap.confirm.restore'),'snapshot_restore',true,'danger solid'):''))
 if(canRestore)$('snapshotAck').onchange=()=>{
   $('dialogbuttons').querySelector('[data-act="snapshot_restore"]').disabled=!$('snapshotAck').checked||!!snapshotBlock()
 }
 $('dialogbuttons').firstElementChild.focus()
}
function snapshotView(finished){
 const {folder,running,job}=snapshotData,history=snapshotHistory(snapshotData)
 if(snapshotActive())return snapshotProgress(job)
 const result=job?.state==='done'?job.result:null
 if(finished&&result?.name&&history.some(item=>item.name===result.name))snapshotName=result.name
 if(!snapshotChosen())snapshotName=history[0]?.name||''
 const current=snapshotChosen(),matches=result&&result.name===snapshotName
 if(job?.action==='plan'&&matches&&job.id===snapshotPlanId)return snapshotConfirm(job)
 const restored=job?.action==='restore'&&result&&(finished||matches)
 const showResult=restored||matches&&job.action!=='plan'
 const warning=job?.state==='error'||showResult&&result.missing
 const notice=job&&(showResult||job.state!=='done')?
   '<p class="snapshotNote '+(warning?'caution':'')+'" role="status">'+icon(warning?'warning':result?'check':'stop')+
     esc(snapshotMessage(job))+'</p>':''
 const stats=restored?'<small>'+esc(tr('snap.view.restoredStats',{change:fmt(result.change),add:fmt(result.add)}))+'</small>':
   showResult?'<small>'+esc(tr('snap.view.resultStats',{brushes:fmt(result.brushes),materials:fmt(result.materials),files:fmt(result.files),size:snapshotSize(result.size)}))+'</small>'+
   (result.missing?'<p class="caution">'+esc(tr('snap.view.missingDetail',{count:fmt(result.missing)}))+'</p>':''):''
 const picker=history.length?'<label>'+esc(tr('snap.view.historyLabel'))+'<select id="snapshotHistory" aria-label="'+esc(tr('snap.view.historyAria'))+'" title="'+esc(current?.name)+'">'+
   history.map((item,i)=>'<option value="'+i+'" '+(item===current?'selected':'')+'>'+snapshotLabel(item)+'</option>').join('')+
   '</select></label>':''
 const path=restored?result.rollback:showResult?result.path:folder
 const blocked=snapshotBlock()
 const buttons=btn('folder',tr('snap.view.openFolder'),'snapshot_folder',!current)+
   (showResult&&path?btn('copy',tr(restored?'snap.view.copyRollback':'snap.view.copyBackup'),'copy'):'')+
   btn('verify',tr('snap.view.verify'),'snapshot_verify',!current)+
   btn('restore',tr('snap.view.plan'),'snapshot_plan',!current||!!blocked||!!(matches&&result.missing))+'<span class="grow"></span>'
 const done=finished&&showResult
 modal(tr('snap.view.title'),'<div id="snapshotPanel">'+picker+
   (done?'':'<p>'+esc(tr('snap.view.intro'))+'</p>')+
   notice+stats+(restored&&path?'<small>'+esc(tr('snap.view.rollbackLabel'))+'</small>':'')+
   (path?'<p class="file" id="filename">'+esc(path)+'</p>':'')+
   (blocked&&(running||current)?'<p class="caution">'+esc(blocked)+'</p>':!done?'<small>'+esc(tr('snap.view.keepClosed'))+'</small>':'')+
   '</div>',buttons+(done?btn('check',tr('dialog.done'),'close',false,'main'):
      btn('archive',tr('snap.view.create'),'snapshot_start',running,'main')))
 if($('snapshotHistory'))$('snapshotHistory').onchange=e=>{
   snapshotName=history[e.target.selectedIndex]?.name||''
   snapshotView(false)
 }
 if(job?.state==='error')$('problem').textContent=job.error
 if(finished)$('close').firstElementChild.focus()
}
async function snapshotRequest(cmd='snapshot_status'){
 if(snapshotPending)return
 const status=cmd==='snapshot_status',prior=snapshotData?.job
 const args={}
 if(cmd==='snapshot_start')args.confirm=cmd
 if(cmd==='snapshot_cancel'){
   if(!snapshotActive()||prior.cancellable===false)return
   args.job=prior.id
 }
 if(['snapshot_plan','snapshot_verify','snapshot_restore'].includes(cmd)){
   if(!snapshotChosen()||cmd!=='snapshot_verify'&&snapshotBlock())return
   args.name=snapshotName
 }
 if(cmd==='snapshot_restore'){
   if(!$('snapshotAck')?.checked||prior?.action!=='plan'||prior.state!=='done'||prior.id!==snapshotPlanId||
      prior.result?.name!==snapshotName||!prior.result.token||prior.result.missing)return
   args.confirm=cmd;args.token=prior.result.token
   snapshotPlanId=''
   $('snapshotAck').disabled=true
   $('dialogbuttons').querySelector('[data-act="snapshot_restore"]').disabled=true
 }
 clearTimeout(snapshotTimer)
 const id=++snapshotSeq
 snapshotPending=!status
 const wasActive=snapshotActive()
 try{
   const data=await api(cmd,args)
   if(id!==snapshotSeq)return
   const finished=wasActive||['snapshot_start','snapshot_verify','snapshot_plan','snapshot_restore'].includes(cmd)
   const refresh=!status||wasActive||data.job?.id!==prior?.id||data.running!==snapshotData?.running||
     JSON.stringify(data.history)!==JSON.stringify(snapshotData?.history)||data.latest?.name!==snapshotData?.latest?.name||
     !$('snapshotPanel')?.children.length
   snapshotData=data
   if(cmd==='snapshot_plan'&&data.job?.action==='plan')snapshotPlanId=data.job.id
   $('bar').querySelector('[data-act="snapshot"]')?.classList.toggle('on',snapshotActive())
   if(snapshotOpen()){
     if(refresh||snapshotActive())snapshotView(finished)
   }else if(finished&&data.job&&!snapshotActive())toast(snapshotMessage(data.job))
   if(data.job?.action==='restore'&&data.job.state==='done'&&data.job.id!==restoredJob){
     restoredJob=data.job.id
     try{
       const state=await api('refresh')
       accept(state,true);render(true);revealNav()
     }catch(e){notifyError(Error(tr('snap.err.restoreReloadFailed')))}
   }
 }catch(e){
   if(id!==snapshotSeq)return
   snapshotPlanId=''
   if(snapshotOpen()){
     modal(tr('snap.err.statusTitle'),'<div id="snapshotPanel"><p>'+esc(tr('snap.err.statusBody'))+'</p></div>',
       btn('refresh',tr('snap.err.statusReload'),'snapshot_reload',false,'main'))
     notifyError(e)
   }else toast(tr('snap.err.noResultToast'))
   return
 }finally{if(id===snapshotSeq)snapshotPending=false}
 if(snapshotActive()||snapshotOpen())snapshotTimer=setTimeout(()=>snapshotRequest(),snapshotActive()?550:2400)
}
function snapshotDialog(){
 if(snapshotPending)return
 modal(tr('snap.view.title'),'<div id="snapshotPanel" role="status">'+esc(tr('snap.loading'))+'</div>')
 snapshotRequest()
}
let updateData,updateTimer,updatePending=false,updateSeq=0
const updateOpen=()=>$('dialog').open&&!!$('updatePanel')
function updateBadge(){
 const d=updateData,ready=['available','ready'].includes(d?.phase)
 const label=ready?tr('update.badge.ready',{version:d.version}):d?.phase==='downloading'?tr('update.badge.downloading'):tr('update.title')
 $('updates').innerHTML=(d?.current?'<small>v'+esc(d.current)+'</small>':'')+
   btn('update',label,'updates',false,ready?'has':'')
}
function updateView(d){
 const {phase,current,version,notes,received,total,canInstall}=d
 const statusText=phase==='error'?trBe(d.error):tr('update.status.'+phase,{version})
 const loading=phase==='checking'||phase==='downloading',canDownload=version&&(phase==='available'||phase==='error')
 const locked=snapshotActive()||snapshotPending
 const progress=phase==='downloading'?'<progress max="'+esc(total)+'" value="'+esc(received)+'" aria-label="'+esc(tr('update.progressAria'))+'"></progress>'+
   '<small id="downloadSize">'+snapshotSize(received)+' / '+snapshotSize(total)+'</small>':''
 const hint=phase==='ready'&&locked?tr('update.waitBackup'):trBe(d.installBlock)
 const channelKey=['installed','portable','development'].includes(d.channel)?d.channel:'portable'
 const channel=tr('update.channel.'+channelKey)
 const source=['github','manifest','mirrors'].includes(d.source)?tr('update.source.'+d.source):''
 const html='<div id="updatePanel"><div class="updateLine"><span>'+esc(tr('app.title'))+' · '+esc(channel)+'</span><b>v'+esc(current)+'</b></div>'+
  '<p role="status" class="'+(d.error?'error':'')+'">'+esc(statusText)+'</p>'+progress+
  (source?'<small>'+esc(source)+' · '+snapshotSize(total)+'</small>':'')+
  (notes?'<div class="notes">'+esc(notes)+'</div>':'')+
  (hint?'<small>'+esc(hint)+'</small>':'')+
  '<label class="nativeConsent"><input id="autoUpdate" type="checkbox" '+(d.auto?'checked ':'')+
  (phase==='installing'?'disabled':'')+'>'+esc(tr('update.autoCheck'))+'</label>'+
  '<label class="nativeConsent" title="'+esc(tr('update.mirrorsTitle'))+'">'+
  '<input id="mirrorUpdate" type="checkbox" '+(d.mirrors?'checked ':'')+
  (loading||phase==='ready'||phase==='installing'?'disabled':'')+'>'+esc(tr('update.allowMirrors'))+'</label></div>'
 let buttons=loading?btn('stop',tr(phase==='checking'?'update.btn.stopCheck':'update.btn.cancelDownload'),'update_cancel',false,'danger'):
  phase==='ready'?btn('trash',tr('update.btn.removePackage'),'update_cancel',false,'danger')+'<span class="grow"></span>'+
    btn('restart',tr('update.btn.installRestart'),'update_install',!canInstall||locked,'main'):
  phase==='installing'?'':btn('refresh',tr('update.btn.check'),'update_check',false,canDownload?'':'main')+
   (canDownload?btn('export',tr('update.btn.download'),'update_download',!canInstall,'main'):'')
 const focus=document.activeElement?.dataset.act
 modal(tr('update.title'),html,buttons)
 $('autoUpdate').onchange=e=>updateRequest('update_auto',{enabled:e.target.checked})
 $('mirrorUpdate').onchange=e=>updateRequest('update_mirrors',{enabled:e.target.checked})
 if(phase==='installing')$('close').replaceChildren()
 else if(focus)$('dialog').querySelector('[data-act="'+focus+'"]')?.focus()
}
async function updateRequest(cmd='update_status',args={}){
 if(updatePending||updateData?.phase==='installing')return
 clearTimeout(updateTimer)
 const id=++updateSeq,status=cmd==='update_status'
 updatePending=!status
 if(cmd==='update_install'){
   modal(tr('update.title'),'<div id="updatePanel" class="writeProgress" role="status">'+icon('refresh')+esc(tr('update.preparing'))+'</div>')
   $('close').replaceChildren()
 }
 try{
   const d=await api(cmd,args)
   if(id!==updateSeq)return
   const prev=updateData
   updateData=d
   if(prev?.phase!==d.phase||prev?.current!==d.current||prev?.version!==d.version)updateBadge()
   if(updateOpen()){
     if(status&&prev?.phase==='downloading'&&d.phase==='downloading'&&$('downloadSize')){
       $('updatePanel').querySelector('progress').value=d.received
       $('downloadSize').textContent=snapshotSize(d.received)+' / '+snapshotSize(d.total)
     }else if(!$('autoUpdate')||!status||JSON.stringify(prev)!==JSON.stringify(d))updateView(d)
   }
 }catch(e){
   if(id!==updateSeq)return
   if(updateOpen()){
     if(updateData)updateView(updateData)
     else modal(tr('update.title'),'<div id="updatePanel"></div>',btn('refresh',tr('update.btn.retry'),'updates'))
     notifyError(e)
   }
 }finally{
   if(id===updateSeq){
     updatePending=false
     const active=['checking','downloading'].includes(updateData?.phase)
     if(updateData?.phase!=='installing')updateTimer=setTimeout(()=>updateRequest(),active?500:updateOpen()?3500:30000)
   }
 }
}
function updateAction(act){
 if(act==='update_back'&&settingsDraft)return restoreSettings()
 if(act==='updates'){
   modal(tr('update.title'),'<div id="updatePanel" role="status">'+esc(tr('update.readingVersion'))+'</div>')
   return updateRequest()
 }
 if(!updateOpen()||!updateData||updatePending)return
 if(act==='update_install'&&(snapshotActive()||snapshotPending))return updateView(updateData)
 if(['update_download','update_install'].includes(act))return updateRequest(act,{version:updateData.version})
 if(['update_check','update_cancel'].includes(act))return updateRequest(act)
}
window.addEventListener('beforeunload',e=>{
 if(snapshotActive()||snapshotPending){e.preventDefault();e.returnValue=''}
})
function syncPick(){
 const elements=$('rows').querySelectorAll('.row')
 for(const r of elements){
   const key=r.dataset.id,on=selected.has(key)
   r.classList.toggle('picked',on);r.classList.toggle('active',key===focusId)
   r.setAttribute('aria-selected',String(on))
   let check=r.querySelector('input');if(check)check.checked=on
 }
 $('rows').setAttribute('aria-activedescendant',focusId?'r'+focusId:'')
 renderActions();inspect()
}
function pick(id,more=false,range=false){
 if(id===focusId&&!more&&!range)paintPad.reselect()
 focusId=id
 if(range&&anchor){
   if(!more)selected.clear()
   const a=visible.findIndex(n=>n.id===anchor),b=visible.findIndex(n=>n.id===id)
   for(const n of visible.slice(Math.max(0,Math.min(a,b)),Math.max(a,b)+1))if(editable(n))selected.add(n.id)
 }else{
   anchor=id
   if(!more)selected.clear()
   if(editable(by.get(id)))selected.has(id)?selected.delete(id):selected.add(id)
 }
 syncPick()
}
function pickAll(v){
 selected=new Set(v?visible.filter(editable).map(n=>n.id):[])
 syncPick()
}
let workshopModule,workshopPanel
async function openWorkshop(){
 if(busy||workshopPanel?.active)return
 try{
   if(!workshopModule){
     workshopModule=import('./workshop.js')
     const style=document.createElement('link')
     style.rel='stylesheet';style.href='workshop.css';document.head.append(style)
   }
   const module=await workshopModule
   workshopPanel??=module.mount({pad:paintPad,api,btn,paths,icon,esc,toast,
     library:()=>({nodes:S?.nodes||[],current:focusId,selected:[...selected],preview:S?.preview})})
   await workshopPanel.open()
 }catch(err){workshopModule=null;toast(err.message||tr('app.err.workshopLoadFailed'))}
}
const themeKeys=['graphite','ocean','forest','system','paper','mist','sage','rose']
const themeName=k=>tr('settings.theme.'+k)
const langGlyphs={
 'zh-CN':'M16 9h16v8H16zM24 4.5v17',
 ja:'M17.5 5.5h13v15h-13zM17.5 13h13',
 en:'M17 20.5L24 5.5L31 20.5M19.3 15.5h9.4',
 ko:'M15.5 7.5h8c0 5-1.5 9.5-7 12.5M28.5 5.5v15M28.5 13h4.5'
}
const systemLight=matchMedia('(prefers-color-scheme: light)')
let savedTheme='graphite',savedLang='zh-CN',settingsPending=false,settingsOpening=false,settingsDraft=null,settingsState=null
function applyTheme(name){
 const theme=name==='system'?(systemLight.matches?'paper':'graphite'):name
 document.documentElement.dataset.theme=theme
 const css=getComputedStyle(document.documentElement)
 const token=key=>css.getPropertyValue('--'+key).trim()
 const scheme=css.colorScheme
 document.querySelector('meta[name="color-scheme"]').content=scheme
 document.querySelector('meta[name="theme-color"]').content=token('panel')
 windowHost.theme(scheme,token('panel'),token('base'),token(scheme==='light'?'line':'subtle'))
}
systemLight.addEventListener('change',()=>applyTheme($('dialog').open&&($('preferencesPanel')?.dataset.theme||settingsDraft?.theme)||savedTheme))
function previewTheme(name){
 const panel=$('preferencesPanel')
 panel.dataset.theme=name
 applyTheme(name)
 for(const swatch of panel.querySelectorAll('[data-choice]'))
   swatch.setAttribute('aria-pressed',String(swatch.dataset.choice===name))
}
async function previewLang(code){
 const panel=$('preferencesPanel')
 if(!panel||!I18N.LANGUAGES.includes(code))return
 panel.dataset.lang=code
 for(const choice of panel.querySelectorAll('[data-lang-choice]'))
   choice.setAttribute('aria-pressed',String(choice.dataset.langChoice===code))
 try{
   await I18N.setLang(code)
 }catch(e){
   notifyError(e)
 }
 if(panel.isConnected&&panel.dataset.lang===code){
   for(const choice of panel.querySelectorAll('[data-lang-choice]'))
     choice.setAttribute('aria-pressed',String(choice.dataset.langChoice===code))
 }
}
function settingPath(state,key,label,file){
 const custom=state[key],detected=state.detected[key]
 return `<div class="prefPath"><div class="prefLabel"><label for="pref-${key}">${esc(label)}</label>
   <small>${esc(file)}</small><span id="status-${key}"></span></div>
   <div class="prefEntry"><input type="text" autocomplete="off" spellcheck="false" id="pref-${key}"
     value="${esc(custom)}" placeholder="${esc(detected)}" aria-describedby="status-${key}">
     ${btn('folder',tr('settings.path.browse',{file}),'pref-browse-'+key)}
     ${btn('target',tr('settings.path.reveal',{label}),'pref-reveal-'+key,!state.found[key])}
     ${btn('refresh',tr('settings.path.auto',{label}),'pref-auto-'+key)}</div></div>`
}
function pathStatus(state,key){
 const field=$('pref-'+key),status=$('status-'+key)
 const value=field.value.trim(),pending=value!==state[key]||!value&&key==='database'&&state.source!==state.detected.database
 status.textContent=tr(pending?(value?'settings.path.status.verifyOnSave':'settings.path.status.redetect'):!state.found[key]?'settings.path.status.notFound':value?'settings.path.status.custom':'settings.path.status.auto')
 status.classList.toggle('missing',!pending&&!state.found[key])
 field.title=value||field.placeholder
}
function relocalizeSettings(){
 const panel=$('preferencesPanel')
 if(!panel||!$('dialog').open)return
 const setBtn=(el,lbl)=>{if(el){el.setAttribute('aria-label',lbl);el.dataset.tip=lbl}}
 $('title').textContent=tr('settings.title')
 const ver=$('prefVersion')
 if(ver)ver.dataset.tip=tr('settings.versionTip')
 setBtn($('close').querySelector('[data-act="pref-updates"]'),tr('settings.checkUpdates'))
 setBtn($('close').querySelector('[data-act="close"]'),tr('dialog.close'))
 const themeHeading=$('prefThemeHeading')
 if(themeHeading)themeHeading.textContent=tr('settings.theme.heading')
 const pal=panel.querySelector('.prefPalette')
 if(pal)pal.setAttribute('aria-label',tr('settings.theme.heading'))
 for(const swatch of panel.querySelectorAll('[data-choice]')){
   const name=themeName(swatch.dataset.choice)
   setBtn(swatch,name)
   if(swatch.nextElementSibling)swatch.nextElementSibling.textContent=name
 }
 const langHeading=$('prefLangHeading')
 if(langHeading)langHeading.textContent=tr('settings.lang.heading')
 const followText=$('prefFollowText')
 if(followText)followText.textContent=tr('settings.follow')
 for(const [key,labelKey,file] of [['database','settings.path.database','EditImageTool.todb'],['program','settings.path.program','CLIPStudioPaint.exe']]){
   const lbl=tr(labelKey)
   const lblEl=panel.querySelector('label[for="pref-'+key+'"]')
   if(lblEl)lblEl.textContent=lbl
   setBtn(panel.querySelector('[data-act="pref-browse-'+key+'"]'),tr('settings.path.browse',{file}))
   setBtn(panel.querySelector('[data-act="pref-reveal-'+key+'"]'),tr('settings.path.reveal',{label:lbl}))
   setBtn(panel.querySelector('[data-act="pref-auto-'+key+'"]'),tr('settings.path.auto',{label:lbl}))
   if(settingsState)pathStatus(settingsState,key)
 }
 const hintEl=$('prefPathHint')
 if(hintEl)hintEl.textContent=tr('settings.path.hint')
 const credit=$('creatorCredit')
 if(credit)credit.dataset.tip=tr('settings.creatorTip')
 const prob=$('problem')
 if(prob&&prob.textContent)prob.textContent=trBe(prob.textContent)
 setBtn($('dialogbuttons').querySelector('[data-act="pref-save"]'),tr('settings.save'))
}
function checkFromSettings(panel){
 if(settingsDraft||updatePending)return
 // Keep the live inputs, path validation and save token until the user comes back.
 const parts=['title','close','content','dialogbuttons'].map(id=>[$(id),[...$(id).childNodes]])
 settingsDraft={parts,scroll:$('content').scrollTop,theme:panel.dataset.theme,lang:panel.dataset.lang,state:settingsState}
 modal(tr('update.title'),'<div id="updatePanel" role="status">'+esc(tr('update.checking'))+'</div>')
 const active=['checking','downloading','ready'].includes(updateData?.phase)
 return updateRequest(active?'update_status':'update_check')
}
function restoreSettings(){
 hideTip()
 const {parts,scroll,state}=settingsDraft
 settingsDraft=null
 settingsState=state||settingsState
 for(const [container,nodes] of parts)container.replaceChildren(...nodes)
 $('dialogbuttons').hidden=false
 $('content').scrollTop=scroll
 relocalizeSettings()
 $('close').querySelector('[data-act="pref-updates"]').focus({preventScroll:true})
}
async function showSettings(){
 if(settingsOpening||$('dialog').open||workshopPanel?.active)return
 settingsOpening=true
 try{
   const state=await api('settings',{detect:true})
   if(busy||$('dialog').open||workshopPanel?.active)return
   savedTheme=state.theme
   savedLang=I18N.LANGUAGES.includes(state.lang)?state.lang:I18N.lang
   settingsState=state
   const palette=themeKeys.map(key=>{
     const name=themeName(key)
     return `<div>
     <button type="button" data-choice="${key}" data-act="pref-theme-${key}" data-tip="${esc(name)}" aria-label="${esc(name)}">
      <svg aria-hidden="true" viewBox="0 0 84 46"><rect width="84" height="46" rx="4"/>
       <path d="M0 11h84M23 11v35"/><path d="M7 6h10M6 19h11M6 25h8M6 31h10"/>
       <path d="M32 34C49 2 51 49 75 21"/></svg>
     </button><span>${esc(name)}</span></div>`
   }).join('')
   const langs=I18N.LANGUAGES.map(code=>{
     const name=I18N.NATIVE_NAMES[code]||code
     return `<div>
     <button type="button" data-lang-choice="${code}" data-act="pref-lang-${code}" data-tip="${esc(name)}" aria-label="${esc(name)}" aria-pressed="${code===savedLang}">
      <svg aria-hidden="true" viewBox="0 0 48 26"><path d="${langGlyphs[code]}"/></svg>
     </button><span>${esc(name)}</span></div>`
   }).join('')
   modal(tr('settings.title'),`<section id="preferencesPanel"><div id="appearance">
     <div class="prefLabel" id="prefThemeHeading">${esc(tr('settings.theme.heading'))}</div><div class="prefPalette" role="group" aria-label="${esc(tr('settings.theme.heading'))}">${palette}</div>
     <div class="prefLabel" id="prefLangHeading">${esc(tr('settings.lang.heading'))}</div><div class="prefLangs" role="group" aria-labelledby="prefLangHeading">${langs}</div>
     <label id="prefFollowRow"><input type="checkbox" id="prefFollow" ${state.follow?'checked':''}><span id="prefFollowText">${esc(tr('settings.follow'))}</span></label></div>
     ${settingPath(state,'database',tr('settings.path.database'),'EditImageTool.todb')}
     ${settingPath(state,'program',tr('settings.path.program'),'CLIPStudioPaint.exe')}
     <small id="prefPathHint">${esc(tr('settings.path.hint'))}</small>
     </section>`,`<a id="creatorCredit" href="${esc(state.creatorUrl)}" target="_blank" rel="noopener noreferrer"
       data-tip="${esc(tr('settings.creatorTip'))}">AI-driven by Taketo${icon('externalLink')}</a>`+
       btn('check',tr('settings.save'),'pref-save',false,'main'))
   $('close').insertAdjacentHTML('afterbegin','<small id="prefVersion" data-tip="'+esc(tr('settings.versionTip'))+'">v'+esc(state.current)+'</small>'+
     btn('update',tr('settings.checkUpdates'),'pref-updates')+sep)
   $('creatorCredit').onclick=e=>{
     e.preventDefault()
     if(!settingsPending)api('settings_creator').catch(notifyError)
   }
   previewTheme(state.theme)
   const panel=$('preferencesPanel')
   panel.dataset.lang=savedLang
   panel.dataset.token=state.token
   $('problem').textContent=state.warning
   for(const key of ['database','program']){
     $('pref-'+key).oninput=()=>{pathStatus(state,key);$('problem').textContent=''}
     pathStatus(state,key)
   }
   panel.querySelector('.prefPalette [aria-pressed=true]').focus({preventScroll:true})
   $('content').scrollTop=0
 }catch(e){notifyError(e)}
 finally{settingsOpening=false}
}
async function settingAction(act){
 const panel=$('preferencesPanel')
 if(!panel||!$('dialog').open||settingsPending)return
 const parts=act.split('-'),op=parts[1],key=parts.slice(2).join('-')
 if(op==='theme')return previewTheme(key)
 if(op==='lang')return previewLang(key)
 if(op==='updates')return checkFromSettings(panel)
 const field=$('pref-'+key)
 if(op==='auto'){field.value='';field.oninput();field.focus();return}
 settingsPending=true
 $('problem').textContent=''
 const controls=[...$('dialog').querySelectorAll('button:enabled,input:enabled')]
 controls.forEach(el=>el.disabled=true)
 try{
   if(op==='reveal'){await api('settings_reveal',{key});return}
   if(op==='browse'){
     const browseLang=I18N.LANGUAGES.includes(panel.dataset.lang)?panel.dataset.lang:I18N.lang
     const result=await api('settings_browse',{key,lang:browseLang})
     if(result.path){field.value=result.path;field.oninput()}
     return
   }
   const prevLang=savedLang
   const chosenLang=I18N.LANGUAGES.includes(panel.dataset.lang)?panel.dataset.lang:I18N.lang
   const settings={theme:panel.dataset.theme,lang:chosenLang,follow:$('prefFollow').checked,
     database:$('pref-database').value,program:$('pref-program').value}
   const r=await api('settings_save',{settings,token:panel.dataset.token})
   savedTheme=r.theme
   savedLang=I18N.LANGUAGES.includes(r.lang)?r.lang:chosenLang
   follow=r.follow
   if(I18N.lang!==savedLang)await I18N.setLang(savedLang)
   if(r.changed){
     selected.clear();expanded.clear();group=focusId=anchor=null
     q=filter=$('query').value=''
     accept(r.library,true);render(true);revealNav()
   }
   $('dialog').close()
   if(S&&!r.changed){
     renderTree();renderBar();inspect()
     if(savedLang!==prevLang){
       api('load').then(data=>{if(data?.nodes){accept(data);render()}}).catch(()=>{})
     }
   }
   toast(tr(r.changed?'settings.switchedLibrary':'settings.saved'))
 }catch(e){notifyError(e);$('problem').scrollIntoView({block:'nearest'})}
 finally{
   controls.forEach(el=>el.disabled=false)
   settingsPending=false
   if(field)field.focus()
 }
}
function startup(){
 const config=document.documentElement.dataset
 savedTheme=config.theme||'graphite'
 savedLang=I18N.LANGUAGES.includes(config.lang)?config.lang:I18N.lang
 follow=config.follow==='1'
 applyTheme(savedTheme)
 if(config.configError==='1')toast(tr('settings.configError'))
 poll()
}
function doAct(act,el){
 if(act.startsWith('win'))return windowHost.action(act)
 if(updateData?.phase==='installing')return
 if(!busy&&act==='settings')return showSettings()
 if(act.startsWith('pref-'))return settingAction(act)
 if(settingsPending)return
 if(!busy&&act==='workshop')return openWorkshop()
 if(!busy&&act.startsWith('paint'))return paintPad.action(act,el)
 if(!busy&&(act==='updates'||act.startsWith('update_')))return updateAction(act)
 if(act==='close'&&!nativeBusy&&!writing&&$('dialog').open&&!confirmFn)return $('dialog').close()
 if(busy||!S&&!act.startsWith('snapshot')&&act!=='copy')return
 switch(act){
 case 'snapshot':case 'snapshot_reload':return snapshotDialog()
 case 'snapshot_back':
   if(snapshotOpen()&&!snapshotPending){snapshotPlanId='';snapshotView(false)}
   return
 case 'snapshot_plan':case 'snapshot_restore':
 case 'snapshot_start':case 'snapshot_verify':case 'snapshot_cancel':case 'snapshot_folder':
   if(snapshotOpen())return snapshotRequest(act)
   return
 case 'refresh':return poll(true)
 case 'more':allTools=!allTools;render();break
 case 'left':document.body.classList.toggle('leftOpen');revealNav();break
 case 'right':document.body.classList.toggle(innerWidth<1080?'rightOpen':'rightOff');break
 case 'collapse':expanded.clear();renderTree();break
 case 'locate':{
   follow=!follow
   if(!follow){renderTree();inspect();toast(tr('app.toast.followStopped'));return}
   const n=by.get(S.current);if(!editable(n))allTools=true
   toast(tr('app.toast.followStarted'))
   return openGroup(n.parent,n.id)
 }
 case 'undo':case 'redo':return action(act)
 case 'review':return review()
 case 'native':return nativePlan()
 case 'commit':case 'restore':case 'discard':case 'rebase':return confirmAction(act)
 case 'close':return $('dialog').close()
 case 'launch':case 'export':return action(act)
 case 'ok':return confirmFn?.()
 case 'copy':return navigator.clipboard.writeText($('filename').textContent).then(()=>{$('problem').textContent=tr('dialog.pathCopied')})
 case 'rename':return rename(targets())
 case 'renamegroup':return rename([by.get(group)])
 case 'group':case 'move':return destination(act==='group')
 case 'up':case 'down':return nudge(act==='up'?-1:1)
 case 'filter':return filterDialog()
 case 'resetSearch':filter='';$('query').value='';$('query').oninput();$('query').focus();return
 case 'clearfilter':filter='';return render(true)
 case 'sort':return sortDialog()
 case 'light':
   light=!light;document.body.classList.toggle('lightPaper',light);inspect();renderActions()
   return $('viewbar').querySelector('[data-act="light"]').focus({preventScroll:true})
 case 'tiles':case 'list':
   document.body.classList.toggle('tiles',act==='tiles');renderActions()
   $('r'+focusId)?.scrollIntoView({block:'nearest'})
   return $('viewbar').querySelector('[data-act="'+act+'"]').focus({preventScroll:true})
 case 'material':{
   const {slot,index}=el.dataset
   const name=by.get(focusId).refs[slot][index]
   return modal(name,'<div class="zoom"><img alt="'+esc(name)+'" src="img/'+S.preview+'/'+focusId+'/'+slot+'/'+index+'"></div>')
 }
 }
}
function activateNav(tree,arrow){
 const id=tree.dataset.nav,n=by.get(id)
 if(!n)return
 if(n.kind==='tool'&&(arrow||expanded.has(id))){
   expanded.has(id)?expanded.delete(id):expanded.add(id)
   renderTree()
 }else openGroup(id)
}
let navPress=null,navRecent=null
document.addEventListener('pointerdown',e=>{
 if(e.button!==0||!S||busy)return
 const tree=e.target.closest('[data-nav]')
 if(!tree)return
 navPress={id:tree.dataset.nav,x:e.clientX,y:e.clientY,moved:0,arrow:!!e.target.closest('.arrow'),pen:e.pointerType==='pen',dragged:false}
},true)
document.addEventListener('pointermove',e=>{
 if(!navPress)return
 const d=Math.hypot(e.clientX-navPress.x,e.clientY-navPress.y)
 if(d>navPress.moved)navPress.moved=d
},true)
document.addEventListener('pointerup',e=>{
 if(e.button!==0||!navPress)return
 const p=navPress;navPress=null
 if(!S||busy||drag||p.dragged)return
 const tree=e.target.closest('[data-nav]')
 if(!tree||tree.dataset.nav!==p.id)return
 if(p.moved>12)return
 navRecent={id:p.id,at:performance.now()}
 hideTip()
 activateNav(tree,p.arrow)
},true)
document.addEventListener('pointercancel',()=>{navPress=null},true)
document.addEventListener('click',e=>{
 hideTip()
 const el=e.target.closest('[data-act]')
 if(el){if(!el.disabled)doAct(el.dataset.act,el);return}
 if(!S||busy)return
 const tool=e.target.closest('[data-tool]')
 if(tool)return openTool(tool.dataset.tool)
 const tree=e.target.closest('[data-nav]')
 if(tree){
   if(navRecent&&navRecent.id===tree.dataset.nav&&performance.now()-navRecent.at<400){
     navRecent=null;return
   }
   activateNav(tree,!!e.target.closest('.arrow'))
   return
 }
 const r=e.target.closest('.row')
 if(r){
    pick(r.dataset.id,e.ctrlKey||e.metaKey||!!e.target.closest('.cell'),e.shiftKey)
    $('rows').focus({preventScroll:true})
 }
 if(e.target.id==='checkAll')pickAll(e.target.checked)
 if(innerWidth<840&&!e.target.closest('#left'))document.body.classList.remove('leftOpen')
 if(innerWidth<1080&&!e.target.closest('#right')&&r)document.body.classList.remove('rightOpen')
})
$('rows').ondblclick=e=>{
 const r=e.target.closest('.row')
 if(r&&!e.target.closest('.cell')){
   const n=by.get(r.dataset.id)
   if(q||group!==n.parent)return openGroup(n.parent,n.id,true)
   if(editable(n)&&!S.conflict)rename([n])
 }
}
$('query').oninput=()=>{
 q=$('query').value.trim()
 if(!S)return
 selected.clear();focusId=null;render(true)
}
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'&&!$('tooltip').hidden&&!$('dialog').open){e.preventDefault();hideTip();return}
 if(!e.isComposing&&!busy&&!$('dialog').open){
   if((e.ctrlKey||e.metaKey)&&e.key===','){e.preventDefault();if(!e.repeat)showSettings();return}
   if(workshopPanel?.active&&workshopPanel.shortcut(e))return
   if((e.ctrlKey||e.metaKey)&&e.shiftKey&&e.key.toLowerCase()==='b'){
     e.preventDefault();if(!e.repeat)openWorkshop();return
   }
   if(paintPad.shortcut(e)||workshopPanel?.active)return
 }
 if(!S||e.isComposing||busy)return
 const k=e.key.toLowerCase(),ctrl=e.metaKey||e.ctrlKey
 if($('dialog').open){
   if(k==='enter'&&e.target.tagName==='INPUT'&&e.target.type!=='checkbox'&&confirmFn){e.preventDefault();confirmFn()}
   return
 }
 if(ctrl&&k==='f'){e.preventDefault();$('query').focus();$('query').select();return}
 if(k==='escape'){
   if(q||filter){filter='';$('query').value='';$('query').oninput()}
   else pickAll(false)
   $('rows').focus();return
 }
 if(ctrl&&k==='s'){e.preventDefault();return review()}
 if(k==='f5'){e.preventDefault();return poll(true)}
 if(e.target.matches('input[type=text],input[type=search],select'))return
 if(e.target.closest('#rail')&&['arrowup','arrowdown','home','end'].includes(k)){
   e.preventDefault()
   const el=e.target.closest('button')
   const next=k==='home'?$('rail').firstElementChild:k==='end'?$('rail').lastElementChild:
    k==='arrowup'?el.previousElementSibling:el.nextElementSibling
   next?.focus();return
 }
 if(ctrl&&k==='a'){e.preventDefault();return pickAll(true)}
 const tree=e.target.closest('[data-nav]')
 if(tree){
   const tab=tree.closest('#shelf')
   if(k==='enter'||k===' '){e.preventDefault();tree.click();$(tab?'shelf':'tree').querySelector('[data-nav="'+tree.dataset.nav+'"]')?.focus();return}
   if(tab&&k.startsWith('arrow')){
     e.preventDefault()
     const cols=getComputedStyle(tab).gridTemplateColumns.split(' ').length
     const shift={arrowup:-cols,arrowdown:cols,arrowleft:-1,arrowright:1}[k]
     const el=tab.children[Array.from(tab.children).indexOf(tree)+shift]
     if(el){el.click();tab.querySelector('.current')?.focus()}
     return
   }
   if(k==='arrowup'||k==='arrowdown'){
     e.preventDefault();(k==='arrowup'?tree.previousElementSibling:tree.nextElementSibling)?.focus();return
   }
 }
 if(!S.conflict){
   if(ctrl&&k==='z'){e.preventDefault();return e.shiftKey?S.redo&&action('redo'):S.steps.length&&action('undo')}
   if(ctrl&&k==='y'){e.preventDefault();return S.redo&&action('redo')}
   if(ctrl&&k==='m'){e.preventDefault();return destination()}
   if(k==='f2'){e.preventDefault();return rename(targets())}
   if(e.altKey&&['arrowup','arrowdown'].includes(k)){e.preventDefault();return nudge(k==='arrowup'?-1:1)}
 }
 if(e.target.tagName==='BUTTON')return
 if(k===' '&&focusId){e.preventDefault();return pick(focusId,true)}
 if(['arrowup','arrowdown','arrowleft','arrowright','home','end'].includes(k)&&visible.length){
   e.preventDefault()
   let idx=visible.findIndex(n=>n.id===focusId)
   const cols=document.body.classList.contains('tiles')?getComputedStyle($('rows')).gridTemplateColumns.split(' ').length:1
   const shift={arrowup:-cols,arrowdown:cols,arrowleft:-1,arrowright:1}[k]
   idx=k==='home'?0:k==='end'?visible.length-1:Math.min(visible.length-1,Math.max(0,idx+shift))
   pick(visible[idx].id,ctrl,e.shiftKey);$('r'+focusId).scrollIntoView({block:'nearest'})
 }
})
document.addEventListener('dragstart',e=>{
 const r=e.target.closest('[draggable=true]')
 if(!r||S.conflict||busy){e.preventDefault();return}
 // Prevent accidental micro-drags (especially with a stylus/pen) from swallowing group tab clicks.
 if(r.dataset.nav&&navPress&&navPress.id===r.dataset.nav&&
    navPress.moved<(navPress.pen?10:6)){
   e.preventDefault();return
 }
 if(navPress)navPress.dragged=true
 const id=r.dataset.id||r.dataset.nav
 if(r.dataset.id&&!selected.has(id))pick(id)
 drag={nodes:r.dataset.id?targets():[by.get(id)],group:!!r.dataset.nav,
   startX:e.clientX,startY:e.clientY,dropped:false}
 e.dataTransfer.effectAllowed='move'
 e.dataTransfer.setData('text/plain',String(drag.nodes.length))
})
function dropPlace(e){
 if(!drag)return null
 const row=e.target.closest('.row'),g=e.target.closest('.group')
 if(drag.group){
   if(g&&by.get(g.dataset.nav).parent===drag.nodes[0].parent)return [g,drag.nodes[0].parent,g.dataset.nav]
   return null
 }
 if(g)return [g,g.dataset.nav,null]
 if(row&&activeGroup())return [row,group,row.dataset.id]
 if(e.target.id==='rows'&&activeGroup())return [e.target,group,null]
 return null
}
function clearMark(){
 document.querySelectorAll('.above,.into,.below').forEach(e=>e.classList.remove('above','into','below'))
}
function lowerHalf(e,r){
 const box=r.getBoundingClientRect()
 if(r.closest('#shelf')||r.matches('.tiles .row'))return e.clientX>box.left+box.width/2
 return e.clientY>box.top+box.height/2
}
let hoverKey,hoverTimer
function hoverOpen(key){
 if(key===hoverKey)return
 clearTimeout(hoverTimer);hoverKey=key
 if(key)hoverTimer=setTimeout(()=>{
   if(!drag||drag.group)return
   if(key==='drawer')document.body.classList.add('leftOpen')
   else{expanded.add(key);document.body.classList.add('leftOpen');renderTree()
     $('tree').querySelector('[data-nav="'+key+'"]')?.scrollIntoView({block:'center'})}
 },450)
}
document.addEventListener('dragover',e=>{
 clearMark()
 const rail=e.target.closest('[data-tool]')?.dataset.tool
 const tool=rail||e.target.closest('.tool')?.dataset.nav
 const drawer=innerWidth<840&&e.clientX<32&&!document.body.classList.contains('leftOpen')
 hoverOpen(drag&&!drag.group?(tool&&tool!==S.root&&(rail||!expanded.has(tool))?tool:drawer?'drawer':null):null)
 const pos=dropPlace(e)
 if(!pos)return
 e.preventDefault();e.dataTransfer.dropEffect='move'
 const [r,parent,id]=pos
 r.classList.add(id?(lowerHalf(e,r)?'below':'above'):'into')
 const sc=r.closest('nav,#rows,#shelf'),bb=sc.getBoundingClientRect()
 if(e.clientY>bb.bottom-25)sc.scrollTop+=14
 if(e.clientY<bb.top+25)sc.scrollTop-=14
})
document.addEventListener('drop',e=>{
 const pos=dropPlace(e);clearMark();hoverOpen(null)
 if(!pos){drag=null;return}
 e.preventDefault()
 const [r,parent,id]=pos,list=drag.nodes,moved=new Set(list.map(n=>n.id))
 let before=id
 if(id){
    const siblings=kids.get(parent)
    let idx=siblings.findIndex(n=>n.id===id)+(lowerHalf(e,r)?1:0)
    before=siblings.slice(idx).find(n=>!moved.has(n.id))?.id||null
 }
   if(drag)drag.dropped=true
 drag=null;moveOps(list,parent,before)
})
document.addEventListener('dragend',e=>{
 const d=drag
 hoverOpen(null);clearMark();drag=null;navPress=null
 // If a group drag ended right where it started without dropping, treat it as a click to switch group.
 if(d&&d.group&&!d.dropped&&d.nodes[0]?.kind==='group'&&
    Math.hypot((e.clientX||0)-d.startX,(e.clientY||0)-d.startY)<12){
   openGroup(d.nodes[0].id)
 }
})
const tipDetailActs=new Set([
 'paint','paintSwatch','paintPick','paintMix','paintTrans','paintSwap','paintViewReset',
 'paintEraser','paintReset','paintForce','paintClear','paintExpand',
 'winMin','winMax','winClose','move','group','rename','snapshot','refresh','sort',
 'locate','review','left','light','tiles','list','updates','update_install',
 'update_download','undo','redo','discard'
])
let tipTime,tipOwner,leaveTime
function hideTip(){
 clearTimeout(tipTime);clearTimeout(leaveTime)
 if(tipOwner?.getAttribute('aria-describedby')==='tooltip')tipOwner.removeAttribute('aria-describedby')
 tipOwner=null;$('tooltip').hidden=true
}
function tipDetail(el){
 const act=el.dataset.act
 if(el.dataset.detail)return el.dataset.detail
 if(el.disabled){
   if(S?.conflict&&['rename','group','move','sort','up','down'].includes(act))return tr('app.disabled.conflict')
   if(['rename','group','move','up','down'].includes(act)&&!selected.size)return tr('app.disabled.selectBrush')
   if(['up','down','sort'].includes(act))return tr('app.disabled.enterGroup')
   if(act==='review')return tr('app.disabled.noPending')
   if(act==='undo'||act==='redo')return tr(act==='undo'?'app.disabled.noUndo':'app.disabled.noRedo')
   if(act==='update_download')return updateData?.installBlock
 }
 if(act==='rename'&&selected.size===1)return tr('app.tipDetail.renameOne')
 return tipDetailActs.has(act)?tr('app.tipDetail.'+act):undefined
}
function hint(e){
 if(e.target.closest('#tooltip')){clearTimeout(leaveTime);return}
 const el=e.target.closest('[data-tip]')
 if(!el||!el.dataset.tip||drag)return
 if(el===tipOwner){clearTimeout(leaveTime);return}
 const focus=e.type==='focusin'
 if(focus&&!el.matches(':focus-visible'))return
 const recent=!$('tooltip').hidden
 hideTip()
 tipOwner=el
 tipTime=setTimeout(()=>{
   if(!el.isConnected||drag||tipOwner!==el)return
   const tip=$('tooltip')
   const host=el.closest('[popover]')||($('dialog').open?$('dialog'):document.body)
   if(tip.parentElement!==host)host.appendChild(tip)
   const [label,keys]=el.dataset.act?el.dataset.tip.split(/\s{2,}(?=Ctrl |Alt |F\d+$)/):[el.dataset.tip]
   const key=el.dataset.key||keys,detail=tipDetail(el)
   tip.innerHTML='<div class="tipHead"><span>'+esc(label)+'</span>'+(key?'<kbd>'+esc(key)+'</kbd>':'')+'</div>'+
    (detail?'<small>'+esc(detail)+'</small>':'')
   el.setAttribute('aria-describedby','tooltip')
   tip.style.left='0px';tip.style.top='0px';tip.hidden=false
   const b=el.getBoundingClientRect()
   const side=el.closest('#rail'),w=tip.offsetWidth,h=tip.offsetHeight
   const x=side?b.right+9:b.left+(b.width-w)/2
   const y=side?b.top+(b.height-h)/2:b.bottom+h+16>innerHeight?b.top-h-8:b.bottom+8
   tip.style.left=Math.max(7,Math.min(innerWidth-w-7,x))+'px'
   tip.style.top=Math.max(7,Math.min(innerHeight-h-7,y))+'px'
 },focus?190:recent?90:360)
}
for(const type of ['pointerover','focusin'])document.addEventListener(type,hint)
document.addEventListener('pointerout',e=>{
 if(!tipOwner||tipOwner.contains(e.relatedTarget)||$('tooltip').contains(e.relatedTarget))return
 if(!tipOwner.contains(e.target)&&!$('tooltip').contains(e.target))return
 if($('tooltip').hidden)return hideTip()
 clearTimeout(leaveTime);leaveTime=setTimeout(hideTip,120)
},true)
for(const type of ['focusout','scroll','dragstart','pointerdown'])document.addEventListener(type,hideTip,true)
for(const type of ['blur','resize'])window.addEventListener(type,hideTip)
$('dialog').oncancel=e=>{
 if(settingsPending||nativeBusy||writing||updateData?.phase==='installing'||updatePending&&!$('close').childElementCount)e.preventDefault()
 else if(settingsDraft){e.preventDefault();restoreSettings()}
}
$('dialog').onclose=()=>{
 if($('dialog').open)return
 const prefPanel=$('preferencesPanel')
 if(prefPanel||settingsDraft){
   const draftLang=prefPanel?.dataset.lang||settingsDraft?.lang
   settingsDraft=null;settingsState=null
   applyTheme(savedTheme)
   if(I18N.lang!==savedLang||draftLang&&draftLang!==savedLang)I18N.setLang(savedLang).catch(()=>{})
   $('content').replaceChildren()
 }
 if(!snapshotActive()||snapshotData.job.action!=='plan')snapshotPlanId=''
 confirmFn=null;reviewing=false;pendingWrite='';hideTip();document.body.appendChild($('tooltip'))
 if(!nativeBusy&&!busy)poll()
}
document.addEventListener('error',e=>{
 const img=e.target
 if(img.tagName==='IMG'&&img.closest('.sample,.large,.refs,.zoom')){
   img.parentElement.innerHTML='<span class="noimg" data-tip="'+esc(tr('app.previewUnavailable'))+'">'+icon('warning')+'</span>'
 }
},true)
function createWindowHost(){
 const host=window.chrome?.webview
 const bar=$('winControls')
 const header=document.querySelector('header')
 let maximized=false,dragStart=null
 const send=msg=>{if(host)try{host.postMessage(msg)}catch{}}
 function syncMax(on){
   maximized=!!on
   document.body.classList.toggle('maximized',maximized)
   const maxBtn=bar.querySelector('[data-act="winMax"]')
   if(maxBtn){
     const label=tr(maximized?'app.win.restore':'app.win.maximize')
     maxBtn.innerHTML=icon(maximized?'winRestore':'winMax')
     maxBtn.setAttribute('aria-label',label)
     maxBtn.dataset.tip=label
   }
 }
 function relocalize(){
   if(!host||!bar||bar.hidden)return
   const set=(act,key)=>{
     const b=bar.querySelector('[data-act="'+act+'"]')
     if(!b)return
     const lbl=tr(key);b.setAttribute('aria-label',lbl);b.dataset.tip=lbl
   }
   set('winMin','app.win.minimize')
   set('winMax',maximized?'app.win.restore':'app.win.maximize')
   set('winClose','app.win.close')
 }
 function action(act){
   if(act==='winMin')send('win:min')
   else if(act==='winMax')send('win:max')
   else if(act==='winClose')send('win:close')
 }
 if(host&&bar&&header){
   document.body.classList.add('frameless')
   bar.hidden=false
   bar.innerHTML=btn('winMin',tr('app.win.minimize'),'winMin')+btn('winMax',tr('app.win.maximize'),'winMax')+btn('x',tr('app.win.close'),'winClose')
   host.addEventListener('message',e=>{
     if(e.data?.type==='win')syncMax(e.data.maximized)
   })
   header.addEventListener('pointerdown',e=>{
     if(e.button!==0||e.target.closest('button,input,label,select,a,[data-act]'))return
     dragStart={id:e.pointerId,x:e.clientX,y:e.clientY}
   })
   window.addEventListener('pointermove',e=>{
     if(dragStart&&dragStart.id===e.pointerId){
       if(!(e.buttons&1)){dragStart=null;return}
       if(Math.hypot(e.clientX-dragStart.x,e.clientY-dragStart.y)>=4){
         dragStart=null;send('win:drag')
       }
     }
   })
   window.addEventListener('pointerup',()=>{dragStart=null})
   window.addEventListener('blur',()=>{dragStart=null})
   header.addEventListener('dblclick',e=>{
     if(e.target.closest('button,input,label,select,a,[data-act]'))return
     send('win:max')
   })
   send('win:ready')
 }
 return {action,relocalize,theme:(scheme,panel,base,edge)=>send(['win','theme',scheme,panel,base,edge].join(':')),title:text=>send('win:title:'+text)}
}
const windowHost=createWindowHost()
function syncAppTitle(){
 const titleEl=document.querySelector('title')
 if(titleEl)titleEl.dataset.i18n='app.title'
 const title=tr('app.title')
 document.title=title
 windowHost.title(title)
}
function relocalizeApp(){
 hideTip()
 syncAppTitle()
 windowHost.relocalize()
 if(S)render()
 else if(offline)renderOffline()
 updateBadge()
 paintPad.relocalize()
 if($('dialog').open){
   if($('preferencesPanel'))relocalizeSettings()
   else if($('updatePanel')&&updateData)updateView(updateData)
   else if($('snapshotPanel')&&snapshotData)snapshotView(false)
   else if(reviewing&&S)review()
 }
}

// Geometry shared by the comic tools, hit testing, rulers and the object tool.
// Points are in document coordinates. View rotation, pan and screen DPI must
// not change the geometry or the line spacing of a previously created object.
function createDrawingGeometry(){
 const sq=(a,b)=>(a.x-b.x)**2+(a.y-b.y)**2
 const distance=(a,b)=>Math.hypot(a.x-b.x,a.y-b.y)
 const mix=(a,b,t)=>({x:a.x+(b.x-a.x)*t,y:a.y+(b.y-a.y)*t})
 const move=(p,x,y)=>({...p,x:p.x+x,y:p.y+y})
 function rect(points){
   let l=Infinity,t=Infinity,r=-Infinity,b=-Infinity
   for(const p of points){l=Math.min(l,p.x);t=Math.min(t,p.y);r=Math.max(r,p.x);b=Math.max(b,p.y)}
   return {l,t,r,b,x:(l+r)*.5,y:(t+b)*.5,w:r-l,h:b-t}
 }
 function nearest(points,p,close=false){
   let best=Infinity,result=null
   const end=points.length-(close?0:1)
   for(let i=0;i<end;i++){
     const a=points[i],b=points[(i+1)%points.length],dx=b.x-a.x,dy=b.y-a.y
     const t=Math.max(0,Math.min(1,((p.x-a.x)*dx+(p.y-a.y)*dy)/(dx*dx+dy*dy||1)))
     const q=mix(a,b,t),d=sq(p,q)
     if(d<best){best=d;result={...q,index:i,t,d:Math.sqrt(d)}}
   }
   return result
 }
 function inside(points,p){
   let hit=false
   for(let i=0,j=points.length-1;i<points.length;j=i++){
     const a=points[i],b=points[j]
     if((a.y>p.y)!==(b.y>p.y)&&p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x)hit=!hit
   }
   return hit
 }
 function intersect(a,b,c,d,lines=false){
   const dx=b.x-a.x,dy=b.y-a.y,sx=d.x-c.x,sy=d.y-c.y
   const det=dx*sy-dy*sx
   if(Math.abs(det)<1e-8)return null
   const t=((c.x-a.x)*sy-(c.y-a.y)*sx)/det,u=((c.x-a.x)*dy-(c.y-a.y)*dx)/det
   if(!lines&&(t<0||t>1||u<0||u>1))return null
   return {...mix(a,b,t),t,u}
 }
 // Clip against the two parallel gutter edges. Ignore strokes that stop
 // inside the frame, only graze its edge, or leave an empty sliver.
 function divide(points,a,b,gapX,gapY){
   const len=distance(a,b)
   if(len<1||inside(points,a)||inside(points,b))return null
   const nx=(b.y-a.y)/len,ny=(a.x-b.x)/len
   const half=(Math.abs(nx)>Math.abs(ny)?gapX:gapY)*.5
   let cuts=0
   for(let i=0;i<points.length;i++)if(intersect(a,b,points[i],points[(i+1)%points.length]))cuts++
   if(cuts<2)return null
   const pieces=[]
   for(const side of [-1,1]){
     const signed=p=>side*((p.x-a.x)*nx+(p.y-a.y)*ny)-half
     const out=[]
     let prev=points.at(-1),old=signed(prev)
     for(const p of points){
       const cur=signed(p)
       if((old<0)!==(cur<0))out.push(mix(prev,p,old/(old-cur)))
       if(cur>=0)out.push(p)
       prev=p;old=cur
     }
     if(out.length<3||Math.min(rect(out).w,rect(out).h)<1)return null
     pieces.push(out)
   }
   return pieces
 }
 // Insert the two sides of a tapered tail into the original contour. This
 // removes the short section of outline at its base without erasing the fill.
 function tail(points,start,end,width){
   if(!inside(points,start)||inside(points,end))return null
   const len=distance(start,end)
   if(len<1)return null
   const nx=(end.y-start.y)/len,ny=(start.x-end.x)/len
   function crossing(offset){
     const a=move(start,nx*offset,ny*offset),b=move(end,nx*offset,ny*offset)
     let best=null
     for(let i=0;i<points.length;i++){
       const q=intersect(a,b,points[i],points[(i+1)%points.length])
       if(q&&(!best||q.t<best.t))best={x:q.x,y:q.y,t:q.t,i,pos:i+q.u}
     }
     return best
   }
   const center=crossing(0)
   if(!center)return null
   for(let r=width/2;r>=.25;r*=.5){
     const a=crossing(-r),b=crossing(r)
     if(!a||!b)continue
     const n=points.length,mod=t=>(t%n+n)%n
     const [first,last]=mod(center.pos-a.pos)<mod(b.pos-a.pos)?[a,b]:[b,a]
     const out=[{x:first.x,y:first.y},end,{x:last.x,y:last.y}]
     const stop=first.pos+(first.pos<last.pos?n:0)
     for(let i=Math.floor(last.pos)+1;i<=stop;i++)out.push(points[i%n])
     if(out.length>=4)return {points:out,edge:{x:center.x,y:center.y}}
   }
   return null
 }
 // Generate marks along an arc-length parameterized reference curve. A seed
 // lives with the artwork so a preview, resize and undo use the same pattern.
 function streams(points,closed,focus,s,width,seed,page){
   if(points.length<2)return []
   const rand=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)
   const random=n=>(rand()*2-1)*(n||0)
   const box=rect(points),center={x:box.x,y:box.y}
   const lengths=[0],nodes=closed?points.concat(points[0]):points
   for(let i=1;i<nodes.length;i++)lengths.push(lengths[i-1]+distance(nodes[i-1],nodes[i]))
   const total=lengths.at(-1),lines=[]
   if(total<1)return lines
   const angle=-(s.angle||0)*Math.PI/180,ux=Math.cos(angle),uy=Math.sin(angle)
   const diagonal=2*Math.hypot(page.w,page.h)
   const interval=focus&&s.angular?total*(s.degrees||2)/360:s.interval||10
   const placement=s.base??(focus?0:1)
   let j=1,pos=0,left=0
   const count=Math.min(4096,Math.max(1,s.limit||1024))
   while(pos<total&&lines.length<count){
     while(j<lengths.length-1&&lengths[j]<pos)j++
     const f=(pos-lengths[j-1])/(lengths[j]-lengths[j-1]||1)
     const p=mix(nodes[j-1],nodes[j],f),radius=distance(p,center)||1
     const vx=focus?(p.x-center.x)/radius:ux,vy=focus?(p.y-center.y)/radius:uy
     const size=Math.max(.1,width*(1+random(s.sizeVar)))
     const length=Math.max(.5,Math.min(diagonal,(s.length??500)*(1+random(s.lengthVar))))
     const jag=s.jag?(1-Math.abs((pos/total*s.jag%1)*2-1))*(s.jagLength||0):0
     const base=random(s.start)+jag
     let from=base-length*placement/2,to=from+length
     if(s.extend){
       if(placement!==2)to=diagonal
       if(placement!==0)from=-diagonal
     }
     if(focus){from=Math.max(-radius,from);to=Math.max(from+.5,to)}
     lines.push({a:move(p,from*vx,from*vy),b:move(p,to*vx,to*vy),size})
     if(left<1)left=Math.max(1,Math.round((s.group||1)*(1+random(s.groupVar))))
     const gap=--left===0&&s.group>1?Math.max(1,s.gap||1):1
     pos+=Math.max(.25,interval*gap*(1+random(s.intervalVar)))
   }
   return lines
 }
 function project(p,origin,dx,dy){
   const t=((p.x-origin.x)*dx+(p.y-origin.y)*dy)/(dx*dx+dy*dy||1)
   return move(origin,dx*t,dy*t)
 }
 function transform(m,p){
   return {x:m.a*p.x+m.c*p.y+m.e,y:m.b*p.x+m.d*p.y+m.f}
 }
 function symmetry(origin,angle,n,reflect){
   const list=[]
   for(let i=0;i<n;i++){
     const flip=reflect&&n%2===0&&i%2===1
     const theta=flip?2*(angle+(i-1)*Math.PI/n):2*Math.PI*i/n
     const a=Math.cos(theta),b=Math.sin(theta),c=flip?b:-b,d=flip?-a:a
     list.push({a,b,c,d,e:origin.x-a*origin.x-c*origin.y,f:origin.y-b*origin.x-d*origin.y})
   }
   return list
 }
 // Once chosen, the nearest ordinary ruler stays attached for this stroke.
 // Special rulers instead define a family of paths through the initial point.
 function constrain(r,start){
   const [a,b]=r.points,dx=b.x-a.x,dy=b.y-a.y
   switch(r.kind){
     case 'parallel':return p=>project(p,start,dx,dy)
     case 'radial':return p=>project(p,a,start.x-a.x,start.y-a.y)
     case 'guide':return p=>project(p,a,dx,dy)
     case 'concentric':{
       const c=Math.cos(r.angle||0),s=Math.sin(r.angle||0)
       const rx=Math.max(1,Math.abs(dx)),ry=Math.max(1,Math.abs(dy))
       const axis=p=>({x:((p.x-a.x)*c+(p.y-a.y)*s)/rx,y:((p.y-a.y)*c-(p.x-a.x)*s)/ry})
       const q=axis(start),radius=Math.hypot(q.x,q.y)
       return p=>{
         const v=axis(p),k=radius/(Math.hypot(v.x,v.y)||1)
         return move(a,(v.x*c*rx-v.y*s*ry)*k,(v.x*s*rx+v.y*c*ry)*k)
       }
     }
     case 'parallelCurve':case 'multipleCurve':{
       const hit=nearest(r.points,start)
       if(!hit)return p=>p
       const ox=start.x-hit.x,oy=start.y-hit.y
       if(r.kind==='multipleCurve')return p=>move(nearest(r.points,move(p,-ox,-oy)),ox,oy)
       const d=Math.hypot(ox,oy)
       return p=>{
         const q=nearest(r.points,p),k=d/(q.d||1)
         return move(q,(p.x-q.x)*k,(p.y-q.y)*k)
       }
     }
     case 'radialCurve':{
       const angle=Math.atan2(start.y-a.y,start.x-a.x)-Math.atan2(dy,dx)
       const c=Math.cos(angle),s=Math.sin(angle)
       const path=r.points.map(p=>move(a,c*(p.x-a.x)-s*(p.y-a.y),s*(p.x-a.x)+c*(p.y-a.y)))
       return p=>nearest(path,p)
     }
     case 'perspective':{
       let dir=null
       const dirs=r.vanishing.map(q=>({x:q.x-start.x,y:q.y-start.y}))
       if(dirs.length===1)dirs.push({x:1,y:0})
       if(dirs.length<3)dirs.push({x:0,y:1})
       return p=>{
         if(!dir&&distance(p,start)>1.5){
           let best=Infinity
           for(const v of dirs){
             const d=sq(project(p,start,v.x,v.y),p)
             if(d<best){best=d;dir=v}
           }
         }
         return dir?project(p,start,dir.x,dir.y):start
       }
     }
     default:return p=>nearest(r.points,p,r.closed)||p
   }
 }
 return {sq,distance,mix,move,rect,nearest,inside,intersect,divide,tail,streams,project,transform,symmetry,constrain}
}

// Vector tools operate on centerlines. Width is stored at each point, so
// scaling, pressure, a pinch and an intersection erase can all be undone
// without tracing the rendered bitmap or altering unrelated lines.
function createVectorGeometry(geo){
 const {distance,nearest,mix,sq,intersect}=geo
 const blend=(a,b,t)=>{
   const q={...mix(a,b,t),w:a.w+(b.w-a.w)*t}
   // Width edits and inserted control points must retain color dynamics.
   if(a.p!=null||b.p!=null)for(const k of ['p','tilt','speed','azimuth','twist']){
     const x=a[k]??b[k],y=b[k]??x
     if(x!=null)q[k]=x+(y-x)*t
   }
   return q
 }
 function sample(points,step=3){
   if(points.length<2)return points
   const out=[points[0]]
   for(let i=1;i<points.length&&out.length<16384;i++){
     const a=points[i-1],b=points[i],n=Math.min(2048,Math.ceil(distance(a,b)/step))
     for(let j=1;j<n&&out.length<16384;j++)out.push(blend(a,b,j/n))
     out.push(b)
   }
   return out
 }
 // Iterative Ramer-Douglas-Peucker with a separate width error term. Without
 // that term, a straight pressure taper would collapse to two equal endpoints.
 function simplify(points,tol){
   if(points.length<3||tol<=0)return points
   const keep=new Uint8Array(points.length),stack=[0,points.length-1]
   keep[0]=keep[points.length-1]=1
   let budget=2000000
   while(stack.length){
     const end=stack.pop(),start=stack.pop(),a=points[start],b=points[end]
     const dx=b.x-a.x,dy=b.y-a.y,dd=dx*dx+dy*dy||1
     let idx=-1,max=tol*tol
     for(let i=start+1;i<end;i++){
       if(--budget<0)return points
       const p=points[i],x=p.x-a.x,y=p.y-a.y,t=Math.max(0,Math.min(1,(x*dx+y*dy)/dd))
       const dist=(x-dx*t)**2+(y-dy*t)**2+((p.w??1)-(a.w??1)-((b.w??1)-(a.w??1))*t)**2*.25
       if(dist>max||p.corner){idx=i;max=dist;if(p.corner)break}
     }
     if(idx>start){keep[idx]=1;stack.push(start,idx,idx,end)}
   }
   return points.filter((_,i)=>keep[i])
 }
 function smoothMarked(points,selected,amount,corner){
   const out=[]
   for(let i=0;i<points.length;){
     if(!selected(points[i])){out.push(points[i++]);continue}
     const a=i
     while(i<points.length&&selected(points[i]))i++
     const part=simplify(points.slice(a,i),amount)
     for(let k=0;k<part.length;k++){
       const p=part[k]
       if(corner&&k&&k+1<part.length&&!p.corner){
         const q=blend(part[k-1],part[k+1],.5)
         out.push(blend(p,q,.25))
       }else out.push(p)
     }
   }
   return out
 }
 function held(trace,p,r){
   if(trace.length===1)return distance(trace[0],p)<=r
   return nearest(trace,p)?.d<=r
 }
 function connected(lines,trace,opts,radius){
   const candidates=[]
   for(let i=0;i<lines.length;i++){
     const o=lines[i]
     if(o.closed||o.type!=='vector')continue
     for(const reverse of [false,true]){
       const p=o.points.at(reverse?-1:0)
       if(p&&held(trace,p,radius))candidates.push({o,i,p,reverse})
     }
     if(candidates.length>1024)break
   }
   let best=null,d=Math.max(1,opts.link*3)
   for(let i=0;i<candidates.length;i++)for(let j=0;j<i;j++){
     const a=candidates[i],b=candidates[j]
     if(a.i===b.i||!opts.different&&(a.o.style.line!==b.o.style.line||a.o.style.size!==b.o.style.size))continue
     const len=distance(a.p,b.p)
     if(len<=d){best={a,b};d=len}
   }
   if(!best)return lines
   const {a,b}=best
   const left=a.reverse?a.o.points:a.o.points.slice().reverse()
   const right=b.reverse?b.o.points.slice().reverse():b.o.points
   const points=left.concat(d<.01?right.slice(1):right)
   const joined={...a.o,points}
   return lines.map((o,i)=>i===a.i?joined:o).filter((o,i)=>i!==b.i)
 }
 function spliceLine(o,trace,fix){
   const start=nearest(o.points,trace[0]),end=nearest(o.points,trace.at(-1))
   if(!start||!end||trace.length<2)return o
   const rev=start.index+start.t>end.index+end.t
   const a=rev?end:start,b=rev?start:end
   const path=rev?trace.slice().reverse():trace.slice(),p=o.points
   const first=blend(p[a.index],p[a.index+1],a.t),last=blend(p[b.index],p[b.index+1],b.t)
   const middle=path.map((q,i)=>({...q,w:first.w+(last.w-first.w)*i/(path.length-1)}))
   if(fix!==2||a.index>0)middle[0]=first
   if(fix===0||b.index<p.length-2)middle[middle.length-1]=last
   const left=fix===2&&a.index===0?[]:p.slice(0,a.index+1)
   const right=fix!==0&&b.index===p.length-2?[]:p.slice(b.index+1)
   return {...o,points:simplify(left.concat(middle,right),.28)}
 }
 function bend(o,start,end,radius,pressure,fix){
   const dx=(end.x-start.x)*pressure,dy=(end.y-start.y)*pressure
   const nodes=sample(o.points,Math.max(2,radius/12))
   const points=nodes.map((p,i)=>{
     if(!o.closed&&(!i&&fix!==2||i===nodes.length-1&&fix===0))return p
     const t=Math.max(0,1-distance(p,start)/radius)
     const weight=t*t*(3-2*t)
     return {...p,x:p.x+dx*weight,y:p.y+dy*weight}
   })
   return {...o,points:simplify(points,.24)}
 }
 function resize(o,trace,radius,s){
   const points=sample(o.points,Math.max(1,radius/4))
   let touched=false
   const changed=points.map(p=>{
     const q=trace.length===1?{d:distance(trace[0],p),index:0,t:0}:nearest(trace,p)
     if(!s.whole&&(!q||q.d>radius+p.w/2))return p
     touched=true
     let w
     if(s.mode==='redrawWidth'){
       const a=trace[q.index],b=trace[q.index+1]||a
       w=a.w+(b.w-a.w)*q.t
     }else{
       const mode=s.widthMode,value=s.widths[mode]
       w=mode===0?p.w+value:mode===1?p.w-value:mode===4?value:p.w*value
     }
     return {...p,w:Math.max(s.keep?1:0,Math.min(300,w))}
   })
   return touched?{...o,points:simplify(changed,.12)}:o
 }
 // Split along parameterized segments, not a rectangular pixel erasure.
 // Endpoints of retained pieces share the exact intersection coordinate.
 function erase(o,trace,rad,mode,refs){
   const p=o.closed?o.points.concat(o.points[0]):o.points
   const nodes=sample(p,Math.max(.6,Math.min(4,rad/2)))
   const removed=nodes.map(v=>held(trace,v,rad+v.w/2))
   if(!removed.includes(true))return [o]
   if(mode===2)return []
   function piecesOf(points,skip){
     const pieces=[]
     let run=[]
     function flush(){
       if(run.length>=2)pieces.push({...o,points:simplify(run,.12),closed:false})
       run=[]
     }
     points.forEach((v,i)=>{if(skip[i])flush();else run.push(v)})
     flush();return pieces
   }
   if(mode!==1)return piecesOf(nodes,removed)
   const cuts=[0,p.length-1]
   let budget=2000000
   for(const other of refs){
     if(other===o)continue
     const b=other.closed?other.points.concat(other.points[0]):other.points
     for(let i=1;i<p.length;i++)for(let j=1;j<b.length;j++){
       if(--budget<0)return piecesOf(nodes,removed)
       const q=intersect(p[i-1],p[i],b[j-1],b[j])
       if(q)cuts.push(i-1+q.t)
     }
   }
   cuts.sort((a,b)=>a-b)
   const at=v=>v>=p.length-1?p.at(-1):blend(p[Math.floor(v)],p[Math.floor(v)+1],v%1)
   const parts=[]
   for(let i=1;i<cuts.length;i++){
     const a=cuts[i-1],b=cuts[i]
     if(b-a<1e-6)continue
     const run=[at(a),...p.slice(Math.floor(a)+1,Math.ceil(b)),at(b)]
     if(!sample(run,Math.max(.6,Math.min(4,rad/2))).some(v=>held(trace,v,rad+v.w/2)))
       parts.push({...o,closed:false,points:run})
   }
   return parts
 }
 return {blend,sample,simplify,held,smoothMarked,connected,spliceLine,bend,resize,erase}
}

// 8-bit coverage in backing-store coordinates. Geometry is converted from
// paper coordinates exactly once by the caller. No DOM or layer mutations here.
function createAreaEngine(){
 function bounds(a,w,h){
   let l=w,r=0,t=h,b=0
   for(let y=0,i=0;y<h;y++,i+=w){
     let x=0
     while(x<w&&!a[i+x])x++
     if(x===w)continue
     if(l>x)l=x
     if(t>y)t=y
     b=y+1
     x=w
     while(x>r&&!a[i+x-1])x--
     if(r<x)r=x
   }
   return l<r?[l,t,r,b]:null
 }
 function combine(old,added,mode){
   if(!mode||!old&&mode===1)return added
   const out=new Uint8Array(added.length)
   if(!old)return out
   for(let i=0;i<added.length;i++){
     const a=old[i],b=added[i]
     out[i]=mode===1?Math.max(a,b):mode===2?Math.max(0,a-b):Math.min(a,b)
   }
   return out
 }
 // Return a new mask so a change can share the previous, immutable mask
 // across paint history, layer switches and panel resizes.
 function relocate(src,sw,sh,w,h,dx=0,dy=0){
   if(sw===w&&sh===h&&!dx&&!dy)return src
   const out=new Uint8Array(w*h),left=Math.max(0,-dx),right=Math.min(sw,w-dx)
   if(right>left)for(let y=Math.max(0,-dy);y<Math.min(sh,h-dy);y++)
     out.set(src.subarray(y*sw+left,y*sw+right),(y+dy)*w+left+dx)
   return out
 }
 // Separable distance transform. The row pass measures distance to a feature.
 // Round scaling uses the lower envelope of squared-distance parabolas in
 // the column pass. Rectangular scaling uses a rolling minimum instead.
 function scale(a,w,h,amount,kind=1,reference=null){
   const grow=amount>0,r=Math.min(Math.max(w,h),Math.round(Math.abs(amount)))
   if(!r||!a.length)return a
   const dst=new Uint8Array(a.length),d=new Uint32Array(a.length),inf=w+h+1
   for(let y=0;y<h;y++){
     const off=y*w
     let x0=-inf
     for(let x=0;x<w;x++){
       if((a[off+x]>=128)===grow)x0=x
       d[off+x]=x-x0
     }
     x0=w+inf
     for(let x=w-1;x>=0;x--){
       if(!d[off+x])x0=x
       else if(x0-x<d[off+x])d[off+x]=x0-x
     }
   }
   if(kind===0){
     for(let x=0;x<w;x++){
       let last=-inf
       for(let y=0;y<h;y++){
         const i=y*w+x
         if(d[i]<=r)last=y
         if(y-last<=r)dst[i]=255
       }
       last=h+inf
       for(let y=h-1;y>=0;y--){
         const i=y*w+x
         if(d[i]<=r)last=y
         if(last-y<=r)dst[i]=255
       }
     }
   }else{
     const loc=new Int32Array(h),cut=new Float64Array(h+1)
     for(let x=0;x<w;x++){
       let end=-1
       for(let y=0;y<h;y++){
         const f=d[y*w+x]
         if(f>r)continue
         let z=-Infinity
         while(end>=0){
           const v=loc[end],g=d[v*w+x]
           z=(f*f-g*g)/(2*(y-v))+(y+v)*.5
           if(z>cut[end])break
           end--
         }
         loc[++end]=y
         cut[end]=end?z:-Infinity
       }
       if(end<0)continue
       let head=0
       for(let y=0;y<h;y++){
         while(head<end&&cut[head+1]<y)head++
         const v=loc[head],f=d[v*w+x]
         if(f*f+(y-v)*(y-v)<=r*r)dst[y*w+x]=255
       }
     }
   }
   if(!grow)for(let i=0;i<a.length;i++)dst[i]=255-dst[i]
   if(kind===2&&grow&&reference){
     // Advance out from the selected interior only while ink gets denser.
     // A descending alpha or a lighter tone is the far side of the line.
     const data=reference.data,queue=new Int32Array(a.length)
     let head=0,tail=0
     const weight=i=>{
       const j=i*4
       return data[j+3]*(1-(data[j]+data[j+1]+data[j+2])/1530)
     }
     function advance(i,min){
       if(dst[i]!==255||a[i]>=128||weight(i)<=min)return
       dst[i]=1;queue[tail++]=i
     }
     function step(i){
       const x=i%w,v=weight(i)
       if(x>0)advance(i-1,v)
       if(x+1<w)advance(i+1,v)
       if(i>=w)advance(i-w,v)
       if(i+w<a.length)advance(i+w,v)
     }
     for(let i=0;i<a.length;i++)if(a[i]>=128)step(i)
     while(head<tail)step(queue[head++])
     for(let i=0;i<a.length;i++)dst[i]=a[i]>=128||dst[i]===1?255:0
   }
   return dst
 }
 // Three separable box filters give a soft selection edge without a
 // per-pixel loop over the blur radius. Extend the mask at the paper boundary.
 function feather(src,w,h,radius){
   if(!(radius>0)||!w||!h)return src
   const a=Float32Array.from(src),b=new Float32Array(src.length)
   const r=Math.max(1,Math.min(Math.max(w,h),Math.round(radius*.5)))
   function pass(input,output,n,count,stride,step){
     const last=(n-1)*stride,k=1/(2*r+1)
     for(let line=0,start=0;line<count;line++,start+=step){
       let sum=input[start]*(r+1)
       for(let j=1;j<=r;j++)sum+=input[start+Math.min(j,n-1)*stride]
       for(let i=0,off=0;i<n;i++,off+=stride){
         output[start+off]=sum*k
         sum+=input[start+Math.min(last,off+(r+1)*stride)]-input[start+Math.max(0,off-r*stride)]
       }
     }
   }
   for(let i=0;i<3;i++){
     pass(a,b,w,h,1,w);pass(b,a,h,w,w,1)
   }
   return Uint8Array.from(a,Math.round)
 }
 function smooth(a,w,h){
   // Preserve straight, pixel-aligned sides and single-pixel details.
   const out=a.slice()
   for(let y=1;y<h-1;y++)for(let i=y*w+1,end=i+w-2;i<end;i++){
     const n=a[i-1]+a[i+1]+a[i-w]+a[i+w]
     if(n!==510)continue
     if(a[i-1]===a[i+1]||a[i-w]===a[i+w])continue
     out[i]=a[i]?223:32
   }
   return out
 }
 // Walk horizontal runs, seeding each neighboring run once. The source mask
 // remains immutable, including when the fill is cancelled or a drag adds seeds.
 function flood(open,w,h,seeds,block=null){
   const out=new Uint8Array(open.length),stack=[]
   function enter(i){
     if(!open[i]||out[i]||block?.[i])return i+1
     let l=i,r=i+1
     const row=i-i%w,end=row+w
     while(l>row&&open[l-1]&&!out[l-1]&&!block?.[l-1])l--
     while(r<end&&open[r]&&!out[r]&&!block?.[r])r++
     out.fill(255,l,r);stack.push(l,r)
     return r
   }
   function row(l,r){
     for(let i=l;i<r;)i=open[i]&&!out[i]&&!block?.[i]?enter(i):i+1
   }
   for(const i of seeds)if(i>=0&&i<open.length)enter(i)
   while(stack.length){
     const r=stack.pop(),l=stack.pop()
     if(l>=w)row(l-w,r-w)
     if(r<=open.length-w)row(l+w,r+w)
   }
   return out
 }
 // Mark narrow passages between two actual walls, never between a wall
 // and the edge of the document. Check both straight and diagonal strokes.
 function necks(open,w,h,gap){
   const stops=new Uint8Array(open.length)
   function line(i,step,n,k){
     let start=-1
     for(let j=0;j<n;j++,i+=step){
       if(open[i])continue
       if(start>=0&&j-start<=k)for(let a=start;a<j;a++)stops[i+(a-j)*step]=1
       start=j+1
     }
   }
   for(let y=0;y<h;y++)line(y*w,1,w,gap)
   for(let x=0;x<w;x++)line(x,w,h,gap)
   const k=Math.floor(gap/Math.SQRT2)
   if(k){
     for(let x=0;x<w;x++){
       line(x,w+1,Math.min(h,w-x),k);line(x,w-1,Math.min(h,x+1),k)
     }
     for(let y=1;y<h;y++){
       const n=Math.min(w,h-y)
       line(y*w,w+1,n,k);line((y+1)*w-1,w-1,n,k)
     }
   }
   return stops.includes(1)?stops:null
 }
 function connected(open,w,h,seeds,settings,ratio){
   if(!open.includes(0))return open
   const gap=settings.close?Math.round(settings.gap*ratio):0
   if(!gap)return flood(open,w,h,seeds)
   const stop=necks(open,w,h,gap)
   if(!stop)return flood(open,w,h,seeds)
   // Seed taps landing in a narrow pocket are still valid. Find their nearest
   // open core before growing tails, without opening a passage to the far side.
   let extra=null
   for(const i of seeds)if(stop[i]){
     if(!extra)extra=new Set()
     extra.add(i)
   }
   const visit=(i,fn)=>{
     const x=i%w
     if(x)fn(i-1)
     if(x+1<w)fn(i+1)
     if(i>=w)fn(i-w)
     if(i+w<open.length)fn(i+w)
   }
   const q=extra||settings.narrow?new Int32Array(open.length):null
   if(extra){
     let head=0,tail=0
     for(const i of extra){q[tail++]=i;stop[i]=2}
     const start=j=>{
       if(!open[j]||stop[j]>=2)return
       if(!stop[j])extra.add(j)
       else{stop[j]=2;q[tail++]=j}
     }
     while(head<tail){
       const end=tail,count=extra.size
       while(head<end)visit(q[head++],start)
       if(extra.size!==count)break
     }
   }
   const hit=flood(open,w,h,seeds,stop)
   if(extra){
     const nearby=flood(open,w,h,extra,stop)
     for(let i=0;i<open.length;i++)if(nearby[i]||stop[i]===2)hit[i]=255
   }
   if(!settings.narrow)return hit
   // Flood competing fronts back into the blocked runs. An enclosed tapered
   // tip is recovered, but the large room on the opposite side stays untouched.
   let head=0,tail=0
   function extend(j){
     if(stop[j]!==1)return
     stop[j]=3;hit[j]=value;q[tail++]=j
   }
   let value=0
   for(let i=0;i<open.length;i++)if(stop[i]===1){
     // Only the blocked runs can receive a wave. Checking them directly
     // avoids four callbacks per background pixel on a large blank page.
     const x=i%w
     let seed=-1
     if(i>=w&&open[i-w]&&stop[i-w]%2===0)seed=i-w
     else if(x&&open[i-1]&&stop[i-1]%2===0)seed=i-1
     else if(x+1<w&&open[i+1]&&stop[i+1]%2===0)seed=i+1
     else if(i+w<open.length&&open[i+w]&&stop[i+w]%2===0)seed=i+w
     if(seed>=0){value=hit[seed];extend(i)}
   }
   while(head<tail){const i=q[head++];value=hit[i];visit(i,extend)}
   return hit
 }
 function scaled(mask,image,settings,ratio){
   const {width:w,height:h}=image
   if(!mask.includes(255)||!mask.includes(0))return mask
   const out=settings.expand?scale(mask,w,h,settings.amount*ratio,settings.scaling,image):mask
   return settings.antiAlias?smooth(out,w,h):out
 }
 // Canvas exposes straight RGB. Bulk and single-pixel readback can round
 // the same translucent ink differently. Compare its stored 8-bit value.
 function pigment(v,a){return a===255?v:Math.round(v*a/255)}
 function straight(v,a){return a===255?v:a?Math.round(pigment(v,a)*255/a):0}
 // A drag keeps the original image, tolerance and selection. Crossing an
 // outline should only add a seed after it reaches another compatible island.
 function bucket(image,seeds,settings,ratio=1,limit=null,gesture=null){
   const {width:w,height:h,data:p}=image
   const open=gesture?.open||new Uint8Array(w*h),s=seeds[0]
   if(gesture?.open){
     let changed=false
     for(let i=gesture.count;i<seeds.length;i++){
       const idx=seeds[i]
       if(open[idx]&&!gesture.base[idx]){changed=true;break}
     }
     gesture.count=seeds.length
     if(!changed)return gesture.cover
   }else{
     if(s==null||s<0||s>=open.length||limit&&!limit[s])return open
     const j=s*4,a=p[j+3],r=pigment(p[j],a),g=pigment(p[j+1],a),b=pigment(p[j+2],a)
     const t=Math.round(settings.margin*2.55),ignore=settings.ignore
     if(ignore&&a===255&&ignore.every((v,i)=>v===p[j+i]))return open
     // Compare premultiplied color and alpha against the original tap.
     // Fully transparent pixels do not have a meaningful RGB value.
     if(!a){
       for(let i=0;i<open.length;i++)if((!limit||limit[i])&&p[i*4+3]<=t)open[i]=255
     }else for(let i=0,k=0;i<open.length;i++,k+=4){
       if(limit&&!limit[i])continue
       const z=p[k+3]
       if(Math.abs(z-a)<=t&&Math.abs(pigment(p[k],z)-r)<=t&&Math.abs(pigment(p[k+1],z)-g)<=t&&
          Math.abs(pigment(p[k+2],z)-b)<=t)open[i]=255
     }
   }
   const base=settings.connected?connected(open,w,h,seeds,settings,ratio):open
   const cover=scaled(base,image,settings,ratio)
   if(gesture)Object.assign(gesture,{base,open,cover,count:seeds.length})
   return cover
 }
 function enclosed(image,cover,settings,ratio=1,gesture=null){
   const {width:w,height:h,data:p}=image,n=w*h
   const t=Math.min(254,Math.round(settings.margin*2.55)),target=settings.target
   function closed(open){
     // Only components entirely inside the gesture count. The lasso itself
     // is a search boundary, never an artificial stroke closing an open shape.
     const seeds=[]
     for(let i=0;i<n;i++){
       if(!open[i])continue
       const border=i<w||i>=n-w||i%w===0||i%w===w-1
       if(!cover[i]){open[i]=0;continue}
       if(border&&!settings.frame||
          i>=w&&!cover[i-w]||i<n-w&&!cover[i+w]||
          i%w&&!cover[i-1]||i%w!==w-1&&!cover[i+1])seeds.push(i)
     }
     if(!seeds.length){
       // A region against the edge is valid when the image border is a
       // reference, but an empty scan must not select the entire paper.
       if(!open.includes(0))return new Uint8Array(n)
       return open
     }
     const outside=connected(open,w,h,seeds,{...settings,narrow:true},ratio)
     for(let i=0;i<n;i++)if(outside[i])open[i]=0
     return open
   }
   const base=new Uint8Array(n)
   for(let i=0,j=0;i<n;i++,j+=4){
     const alpha=p[j+3],clear=alpha<=t,black=alpha>=255-t&&Math.max(p[j],p[j+1],p[j+2])<=t
     const white=clear||Math.min(p[j],p[j+1],p[j+2])>=255-t
     const use=target===3?black:target===4?!black:target===5?white:target===6?!white:
       target===2||target===8?!clear:target===7?alpha<255&&alpha<=Math.max(127,t):clear
     if(use)base[i]=255
   }
   const out=closed(base)
   if(target===9||target===0){
     const solid=new Uint8Array(n)
     for(let i=0;i<n;i++)if(p[i*4+3]>t)solid[i]=255
     const shapes=closed(solid)
     for(let i=0;i<n;i++)if(shapes[i])out[i]=255
     if(target===0){
       // A flat region of color may be closed by another opaque color.
       const seen=new Uint8Array(n),span=new Int32Array(n)
       for(let start=0;start<n;start++){
         if(!cover[start]||seen[start]||p[start*4+3]<=t)continue
         const j=start*4,a=p[j+3],red=straight(p[j],a),green=straight(p[j+1],a),blue=straight(p[j+2],a)
         let l=0,r=1,ok=true
         span[0]=start;seen[start]=1
         function visit(i){
           if(!cover[i]){ok=false;return}
           if(seen[i])return
           const k=i*4,z=p[k+3]
           if(Math.abs(z-a)>t||Math.abs(straight(p[k],z)-red)>t||Math.abs(straight(p[k+1],z)-green)>t||
              Math.abs(straight(p[k+2],z)-blue)>t)return
           seen[i]=1;span[r++]=i
         }
         while(l<r){
           const i=span[l++],x=i%w
           if(!settings.frame&&(!x||x===w-1||i<w||i>=n-w))ok=false
           if(x)visit(i-1)
           if(x+1<w)visit(i+1)
           if(i>=w)visit(i-w)
           if(i+w<n)visit(i+w)
         }
         if(ok)for(let a=0;a<r;a++)out[span[a]]=255
       }
     }
   }
   if(gesture)gesture.base=out
   return scaled(out,image,settings,ratio)
 }
 function dust(image,cover,settings,ratio=1){
   const {width:w,height:h,data:p}=image,n=w*h
   const size=Math.max(1,Math.round(settings.size*ratio)),mode=settings.mode
   const seen=new Uint8Array(n),out=new Uint8Array(n),queue=new Int32Array(n)
   const rgba=mode===2?new Uint8ClampedArray(n*4):null
   for(let i=0,j=0;i<n;i++,j+=4){
     const a=p[j+3]
     const isDust=mode===0?a>0:mode===1?a>0&&Math.min(p[j],p[j+1],p[j+2])<255:a<255
     if(!isDust)seen[i]=2
   }
   let head=0,tail=0,ok=false
   const colors=new Map()
   function visit(i){
     if(seen[i]===2){
       if(ok&&rgba){
         const j=i*4,v=(p[j]<<16)|(p[j+1]<<8)|p[j+2]
         colors.set(v,(colors.get(v)||0)+1)
       }
     }else if(!seen[i]){
       seen[i]=1;queue[tail++]=i
     }
   }
   for(let i=0;i<n;i++){
     if(seen[i]||!cover[i])continue
     ok=true;head=0;tail=1;queue[0]=i;seen[i]=1;colors.clear()
     let left=w,right=0,top=h,bottom=0
     while(head<tail){
       const k=queue[head++],x=k%w,y=(k-x)/w
       left=Math.min(left,x);right=Math.max(right,x);top=Math.min(top,y);bottom=Math.max(bottom,y)
       if(!cover[k]||right-left>=size||bottom-top>=size||!x||x===w-1||!y||y===h-1)ok=false
       if(x)visit(k-1)
       if(x+1<w)visit(k+1)
       if(y)visit(k-w)
       if(y+1<h)visit(k+w)
       if(mode<2){
         if(y&&x)visit(k-w-1)
         if(y&&x+1<w)visit(k-w+1)
         if(y+1<h&&x)visit(k+w-1)
         if(y+1<h&&x+1<w)visit(k+w+1)
       }
     }
     if(!ok)continue
     let best=0,max=0
     for(const [value,count] of colors)if(count>max){max=count;best=value}
     for(let j=0;j<tail;j++){
       const k=queue[j]
       out[k]=255
       if(rgba){
         rgba[k*4]=best>>16;rgba[k*4+1]=(best>>8)&255;rgba[k*4+2]=best&255;rgba[k*4+3]=255
       }
     }
   }
   return {mask:out,rgba}
 }
 // Propagate the two nearest distinct boundary colors through the region.
 // Never sample newly written colors. The two distance fields also allow
 // non-parallel contours and saved shade curves without axial assumptions.
 function contour(image,region,settings,fg){
   const {width:w,height:h,data:p}=image,n=w*h
   const a=new Uint32Array(n),b=new Uint32Array(n),da=new Uint32Array(n),db=new Uint32Array(n)
   const queue=new Int32Array(2*n),rgb=new Uint8ClampedArray(n*4)
   const colors=new Map(),values=[null],curve=settings.curve
   let head=0,tail=0
   function put(i,id,distance){
     if(!region[i]||b[i]||id===a[i])return
     if(!a[i]){a[i]=id;da[i]=distance;queue[tail++]=i}
     else{b[i]=id;db[i]=distance;queue[tail++]=~i}
   }
   function edge(i,j){
     if(region[j])return
     const k=j*4,alpha=p[k+3]
     const rule=alpha===0?settings.clear:Math.max(p[k],p[k+1],p[k+2])<4?settings.black:1
     if(rule===0)return
     const c=rule===2?[...fg,255]:[p[k],p[k+1],p[k+2],alpha]
     const key=(c[0]<<24)|(c[1]<<16)|(c[2]<<8)|c[3]
     if(!colors.has(key)){colors.set(key,values.length);values.push(c)}
     put(i,colors.get(key),1)
   }
   for(let i=0;i<n;i++)if(region[i]){
     const x=i%w
     if(x)edge(i,i-1)
     if(x+1<w)edge(i,i+1)
     if(i>=w)edge(i,i-w)
     if(i+w<n)edge(i,i+w)
   }
   while(head<tail){
     const item=queue[head++],i=item<0?~item:item,x=i%w
     const id=item<0?b[i]:a[i],dist=(item<0?db[i]:da[i])+1
     if(x)put(i-1,id,dist)
     if(x+1<w)put(i+1,id,dist)
     if(i>=w)put(i-w,id,dist)
     if(i+w<n)put(i+w,id,dist)
   }
   const tone=c=>(c[0]*.299+c[1]*.587+c[2]*.114)*c[3]/255
   for(let i=0;i<n;i++)if(region[i]){
     if(!a[i]){region[i]=0;continue}
     let first=values[a[i]],last=values[b[i]]||first,u=b[i]?da[i]/(da[i]+db[i]):0
     if(tone(first)>tone(last)){const swap=first;first=last;last=swap;u=1-u}
     if(curve?.length>2){
       let j=1
       while(j<curve.length-1&&curve[j][0]<u)j++
       const [x0,y0]=curve[j-1],[x1,y1]=curve[j]
       u=y0+(u-x0)/(x1-x0)*(y1-y0)
     }
     const x=first[3]*(1-u),y=last[3]*u
     for(let k=0;k<3;k++)rgb[4*i+k]=(first[k]*x+last[k]*y)/(x+y||1)
     rgb[4*i+3]=x+y
   }
   return rgb
 }
 // Spatial index of visible transitions. Strong nearby edges attract the
 // magnetic lasso, with a small continuity bias toward the previous stroke.
 function magnet(image,radius,fallback=null){
   const {width:w,height:h,data:p}=image
   const cells=new Map(),cols=Math.ceil(w/16)
   function diff(a,b){
     const z=p[a+3],v=p[b+3]
     return Math.max(Math.abs(z-v),Math.abs(p[a]*z-p[b]*v)/255,
       Math.abs(p[a+1]*z-p[b+1]*v)/255,Math.abs(p[a+2]*z-p[b+2]*v)/255)
   }
   for(let y=0;y<h;y++)for(let x=0;x<w;x++){
     const i=(y*w+x)*4,contrast=Math.max(x?diff(i,i-4):0,y?diff(i,i-4*w):0)
     if(contrast<24)continue
     const id=(y>>4)*cols+(x>>4)
     if(!cells.has(id))cells.set(id,[])
     cells.get(id).push(x,y,contrast/255)
   }
   const r=Math.max(0,Math.min(Math.max(w,h),radius))
   return (x,y,prev)=>{
     let best=r*r,bx=x,by=y
     const l=Math.max(0,Math.floor((x-r)/16)),right=Math.min(cols-1,Math.floor((x+r)/16))
     const t=Math.max(0,Math.floor((y-r)/16)),bottom=Math.min((h-1)>>4,Math.floor((y+r)/16))
     for(let j=t;j<=bottom;j++)for(let i=l;i<=right;i++){
       const items=cells.get(j*cols+i)
       if(!items)continue
       for(let a=0;a<items.length;a+=3){
         const xx=items[a],yy=items[a+1]
         const distance=((x-xx)**2+(y-yy)**2)/(items[a+2]*.8+.2)
         const cost=distance+(prev ? .15*((prev.x-xx)**2+(prev.y-yy)**2):0)
         if(cost<best){best=cost;bx=xx;by=yy}
       }
     }
     if(fallback&&best===r*r)return fallback(x,y,prev)
     return {x:bx,y:by}
   }
 }
 // Interpolate the original and edited layers in premultiplied RGBA.
 // Works for replacement operations (liquify, mixing, erasing) as well as
 // ordinary source-over strokes, including feathered selection boundaries.
 function clip(before,after,alpha,offset,stride,w,h){
   const old=new Uint32Array(before.buffer,before.byteOffset,w*h)
   const dst=new Uint32Array(after.buffer,after.byteOffset,w*h)
   for(let y=0,i=0;y<h;y++,offset+=stride)for(let x=0;x<w;x++,i++){
     const m=alpha[offset+x]
     if(m===255||old[i]===dst[i])continue
     if(!m){dst[i]=old[i];continue}
     const k=i*4,u=before[k+3]*(255-m),v=after[k+3]*m
     if(!u&&!v){dst[i]=0;continue}
     for(let j=0;j<3;j++)after[k+j]=(before[k+j]*u+after[k+j]*v)/(u+v)
     after[k+3]=(u+v)/255
   }
 }
 return {bounds,combine,relocate,scale,feather,smooth,bucket,enclosed,dust,contour,magnet,clip}
}

// CSP's Ink mode acts on the whole stroke after texture and dual coverage.
// Some operations preserve the alpha of the existing layer. Others use
// the layer color over white, then deposit new coverage (CSP 5.1 taps).
function inkNeedsGround(mode){
 return mode===3||mode>=6&&mode<=15||mode>=17&&mode<=20||mode>=23&&mode<=25||mode===32||mode===33
}
function compositeInk(mode,base,ink,opacity){
 const clamp=x=>Math.min(1,Math.max(0,x))
 const burn=(b,s)=>b>=1?1:s<=0?0:Math.max(0,1-(1-b)/s)
 const dodge=(b,s)=>!b?0:s>=1?1:Math.min(1,b/(1-s))
 const light=(b,s)=>s<=.5?2*b*s:1-2*(1-b)*(1-s)
 const lum=(r,g,b)=>.299*r+.587*g+.114*b
 const locks=inkNeedsGround(mode)
 function channel(b,s,a){
   switch(mode){
     case 1:return Math.min(b,s)
     case 2:return b*s
     case 3:return burn(b,s)
     case 4:return Math.max(0,b+s-1)
     case 5:return Math.max(0,b-s)
     case 7:return Math.max(b,s)
     case 8:return b+s-b*s
     case 9:return dodge(b,s)
     case 10:return dodge(b,s*a)
     case 11:return Math.min(1,b+s)
     case 12:return Math.min(1,b+s*a)
     case 14:return light(s,b)
     case 15:return s<=.5?b-(1-2*s)*b*(1-b):b+(2*s-1)*((b<=.25?((16*b-12)*b+4)*b:Math.sqrt(b))-b)
     case 16:return light(b,s)
     case 17:return s<.5?burn(b,2*s):dodge(b,2*s-1)
     case 18:return clamp(b+2*s-1)
     case 19:return s<.5?Math.min(b,2*s):Math.max(b,2*s-1)
     case 20:return b+s>1||b+s===1&&s<.5?1:0
     case 21:return Math.abs(b-s)
     case 22:return b+s-2*b*s
     case 32:return clamp(b-a*a*.25)
     case 33:return clamp(b+a*a*.25)
     default:return s
   }
 }
 for(let i=0;i<base.length;i+=4){
   const a=ink[i+3]/255*opacity,b=base[i+3]/255
   if(!ink[i+3]||!a&&mode!==31||locks&&!b)continue
   // Replace alpha weights old coverage by the unpainted fraction of
   // the tip, independently of the stroke opacity.
   const alpha=locks?b:mode===31?a+b*(1-ink[i+3]/255):b+(1-b)*a
   if(!alpha){base[i+3]=0;continue}
   if(mode===27){base[i+3]*=1-a;continue}
   if(mode===34){
     if(a<=b)continue
     for(let k=i;k<i+3;k++)base[k]=ink[k]
     base[i+3]=a*255;continue
   }
   const w=mode===10||mode===12||mode===32||mode===33?1:mode===29?a*(1-b)/alpha:locks?a:a/alpha
   let r=base[i]/255,g=base[i+1]/255,c=base[i+2]/255
   let x=ink[i]/255,y=ink[i+1]/255,z=ink[i+2]/255
   if(mode===6||mode===13){
     if((lum(r,g,c)>lum(x,y,z))!==(mode===6))continue
   }else if(mode>=23&&mode<=26){
     const level=mode===26?lum(x,y,z):lum(r,g,c)
     if(mode===23||mode===24){
       const src=Math.max(x,y,z)-Math.min(x,y,z),back=Math.max(r,g,c)-Math.min(r,g,c)
       const ratio=mode===23?(src?back/src:0):(back?src/back:0)
       if(mode===24){x=r;y=g;z=c}
       x*=ratio;y*=ratio;z*=ratio
     }else if(mode===26){x=r;y=g;z=c}
     const offset=level-lum(x,y,z)
     x+=offset;y+=offset;z+=offset
     const low=Math.min(x,y,z),high=Math.max(x,y,z)
     const k=Math.min(low<0?level/(level-low):1,high>1?(1-level)/(high-level):1)
     x=level+(x-level)*k;y=level+(y-level)*k;z=level+(z-level)*k
   }else{
     x=channel(locks?r:b*r+1-b,x,a)
     y=channel(locks?g:b*g+1-b,y,a)
     z=channel(locks?c:b*c+1-b,z,a)
   }
   base[i]=(r+(x-r)*w)*255;base[i+1]=(g+(y-g)*w)*255;base[i+2]=(c+(z-c)*w)*255
   base[i+3]=alpha*255
 }
}

// Keep the pad in the same asset as the library so 1.5 portable installations
// can load the new UI through their existing, fixed update manifest.
function createPaintPad(){
 const panel=$('paintPanel'),canvas=$('paintCanvas'),paper=$('paintPaper'),stage=$('paintStage')
 const cursor=$('penCursor'),hud=$('penHud'),pop=$('paintColorPop')
 const svCanvas=$('paintSv'),hueCanvas=$('paintHue'),svPin=$('paintSvPin'),huePin=$('paintHuePin')
 const hexInput=$('paintHex')
 const make=(w=1,h=1)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c}
 const clamp=(v,min=0,max=1)=>Math.min(max,Math.max(min,v))
 const line=[[0,0],[1,1]]
 const basic={size:16,opacity:1,flow:1,hardness:1,spacing:.08,thickness:1,rotation:0,
  mix:false,mixMode:0,mixAmount:.62,mixDensity:.8,mixStretch:.62,mixBlur:0,mixPerceptual:true,mixLinearity:1,
  pressure:{size:line}}
 const fallback={source:'linear',status:'missing',points:line,brush:null}
 const scale=clamp(window.devicePixelRatio||1,1,2)
 // Standard 2D context avoids Chromium DComp desynchronized overlay blackouts when cursor overlays toggle.
 const onScreen=canvas.getContext('2d',{willReadFrequently:true})
 const marks=make(),mask=make(),plain=make(256,256),stamp=make(128,128)
 const ink=marks.getContext('2d'),stampCtx=stamp.getContext('2d',{willReadFrequently:true})
 let past=[],future=[]
 const presets=['#252932','#f5f3ed','#d93b3b','#f2cc2e','#2663d8','#2fa16a','#e89e7c','#8c52c9']
 function hexToRgb(hex){
   const m=/^#([a-f0-9]{2})([a-f0-9]{2})([a-f0-9]{2})$/i.exec(hex||'')
   return m?[parseInt(m[1],16),parseInt(m[2],16),parseInt(m[3],16)]:[37,41,50]
 }
 function rgbToHex(r,g,b){
   return '#'+[r,g,b].map(v=>clamp(Math.round(v),0,255).toString(16).padStart(2,'0')).join('')
 }
 function rgbToHsv(r,g,b){
   r/=255;g/=255;b/=255
   const max=Math.max(r,g,b),min=Math.min(r,g,b),d=max-min
   let h=0
   if(d>0){
     if(max===r)h=((g-b)/d+(g<b?6:0))/6
     else if(max===g)h=((b-r)/d+2)/6
     else h=((r-g)/d+4)/6
   }
   return [h*360,max?d/max:0,max]
 }
 function hsvToRgb(h,s,v){
   h=((h%360)+360)%360
   const c=v*s,x=c*(1-Math.abs((h/60)%2-1)),m=v-c
   const [r,g,b]=h<60?[c,x,0]:h<120?[x,c,0]:h<180?[0,c,x]:h<240?[0,x,c]:h<300?[x,0,c]:[c,0,x]
   return [Math.round((r+m)*255),Math.round((g+m)*255),Math.round((b+m)*255)]
 }

 let sheet=make(),record=null,gesture=null,frame=0,placement=null,timer=0,requestID=0
 let profile=fallback,brush=basic,applied='',loading=false,assets={tips:[],texture:null,texAlpha:null}
 let calibrated=true,forceSize=false,erase=false,transparentInk=false,eyedropMode=false
 let mixOverride=null,dark=false,visibleInk=false,device='',hoveringPad=false
 let fgColor='#252932',bgColor='#f5f3ed',hsv=rgbToHsv(37,41,50)
 let editingSub=false
 let view={x:0,y:0,zoom:1,angle:0},spaceDown=false,altDown=false,ctrlDown=false,hudTimer=0
 let clonePoint=null,cloneOffset=null,clonePick=false,lastPen=null,curveDraft=null
 let navOverride='',liquifyMode=0,reverseGradient=false,gradShape=0,gradRepeat=0
 const area=createAreaEngine(),edge=$('paintEdges'),guide=$('paintGuide'),launcher=$('areaLauncher')
 const above=$('paintAbove'),below=$('paintBelow'),layerBox=$('padLayers')
 const guideCtx=guide.getContext('2d'),edgeCtx=edge.getContext('2d')
 const areaPens=['selectionPen','selectionEraser','fillPen','dustPen']
 const buckets=['fill','autoSelect','contourFill']
 const areaTools=[...selectionTools,'fill','lassoFill','encloseFill','fillPen','contourFill','removeDust','dustPen']
 const multipoint=['polyline','spline','quadratic','bezier']
 const selModeName=i=>tr('pad.selMode.'+i)
 const modeIcons=['marquee','selAdd','selRemove','selIntersect']
 const layerLimit=8
 let serial=1,layers=[{id:1,bitmap:sheet,shown:true,ref:false,ink:false}],active=layers[0]
 let marquee=null,previousMask=null,chain=null,selectionMode=0,layerClip=null
 let launchAt=null,launcherDrag=null,outlinePath=null,antFrame=0,lastAnt=0
 let tempFill={},tempRef={},tempDust={},tempLasso={},areaAA=true,linkImage=false
 let opSize=2,opCorner=1,opBlur=6,layerMovesCopy=false,tempContour={}
 const selecting=t=>selectionTools.includes(t)
 const isArea=t=>areaTools.includes(t)
 const isPath=t=>multipoint.includes(t)||t==='polySelect'||(drawings.includes(t)||t==='ruler')&&brush.input==='path'
 const noDiameter=t=>['moveLayer','selectLayer','balloonTail','divideFrame','object','ruler','moveGrid','moveTone','timeline','lightTable'].includes(t)||
   t==='vector'&&['control','redraw','pinch'].includes(brush.vector?.mode)||isArea(t)&&!areaPens.includes(t)
 const defaultMode=t=>t==='selectionEraser'?2:t==='selectionPen'?1:0
 const dxToPixel=point=>({x:point.x*scale,y:point.y*scale})
 const layerCtx=()=>sheet.getContext('2d',{willReadFrequently:true})
 const activeAt=()=>layers.indexOf(active)
 function setLayer(layer){
   active.ink=visibleInk
   active=layer;sheet=layer.bitmap;visibleInk=layer.ink
   redraw();redrawLayers();controls()
 }
 function virtualLayer(id=++serial){
   const bitmap=make(sheet.width,sheet.height)
   bitmap.getContext('2d',{willReadFrequently:true})
   return {id,bitmap,shown:true,ref:false,ink:false}
 }
 // Retained art is re-rendered after a geometric edit. Never re-sample a
 // transformed bitmap into the next one. New edits replace the model, so
 // layer undo can restore the previous shape along with its pixels.
 const geo=createDrawingGeometry()
 const drawings=['frame','balloon','speedLines','focusLines']
 const artTools=[...drawings,'balloonTail','divideFrame','object','text','ruler','moveGrid','moveTone','timeline','lightTable','vector']
 let objectFocus=null
 const isArtwork=t=>artTools.includes(t)
 const resolveColor=v=>v==='sub'?bgColor:v==='main'||!v?fgColor:v
 function styleFor(b){
   const line=resolveColor(b.colors?.line),fill=resolveColor(b.colors?.fill||'sub')
   const tips=['frame','balloon'].includes(b.toolType)?assets.tips.map(t=>tint(t,line)):[]
   return {line,fill,tips,size:Number($('paintSize').value),spacing:b.spacing||.15,opacity:b.opacity??1,
     fillOpacity:b.balloon?.opacity??1,paint:b.geometry?.paintMode??(b.toolType==='balloon'?2:1)}
 }
 function strokePath(g,o,extra=1){
   const {points,style:s,closed}=o,sz=s.size*extra
   if(points.length<2||!sz)return
   g.save();g.strokeStyle=s.line;g.lineWidth=sz;g.lineJoin=g.lineCap='round'
   if(!s.tips?.length){
     g.stroke(pathFrom(points,closed))
   }else{
     let offset=0,index=0
     const step=clamp(sz*s.spacing,.45,500),count=points.length-(closed?0:1)
     for(let i=0;i<count&&index<20000;i++){
       const a=points[i],b=points[(i+1)%points.length],len=geo.distance(a,b)
       if(len<.001)continue
       const angle=Math.atan2(b.y-a.y,b.x-a.x)
       while(offset<len&&index<20000){
         const tip=s.tips[index++%s.tips.length]
         const p=geo.mix(a,b,offset/len),w=sz*tip.width/Math.max(tip.width,tip.height),h=sz*tip.height/Math.max(tip.width,tip.height)
         g.save();g.translate(p.x,p.y);g.rotate(angle);g.drawImage(tip,-w/2,-h/2,w,h);g.restore()
         offset+=step
       }
       offset-=len
     }
   }
   g.restore()
 }
 function drawStreams(g,o){
   const s=o.stream,focus=o.type==='focusLines'
   const lines=geo.streams(o.points,o.closed,focus,s,o.style.size,o.seed,{w:canvas.width/scale,h:canvas.height/scale})
   if(s.fill>0){
     g.save();g.globalAlpha*=s.fill;g.fillStyle=o.style.fill;g.fill(pathFrom(o.points,true));g.restore()
   }
   const start=s.taperIn??.3,end=s.taperOut??(focus?0:.3)
   g.fillStyle=o.style.line
   g.beginPath()
   for(const {a,b,size} of lines){
     const k=size*.5/(geo.distance(a,b)||1),nx=(a.y-b.y)*k,ny=(b.x-a.x)*k
     const p=geo.mix(a,b,Math.min(start,1-end*.5)),q=geo.mix(a,b,Math.max(start*.5,1-end))
     g.moveTo(a.x,a.y)
     g.lineTo(p.x+nx,p.y+ny);g.lineTo(q.x+nx,q.y+ny);g.lineTo(b.x,b.y)
     g.lineTo(q.x-nx,q.y-ny);g.lineTo(p.x-nx,p.y-ny);g.closePath()
   }
   g.fill()
 }
 function drawObject(g,o){
   g.save();g.globalAlpha*=o.style.opacity
   if(o.type==='vector')vectorLine(g,o)
   else if(o.text)drawText(g,o)
   else if(o.stream)drawStreams(g,o)
   else{
     if(o.style.paint!==1){
       g.save();g.globalAlpha*=o.style.fillOpacity
       g.fillStyle=o.style.fill;g.fill(pathFrom(o.points,true),'evenodd');g.restore()
     }
     if(o.style.paint!==0)strokePath(g,o)
   }
   g.restore()
 }
 function renderObjects(g,list){
   // On one balloon layer, merge the outlines where opaque balloons overlap.
   const merge=list.filter(o=>o.type==='balloon'&&o.style.paint===2&&o.style.fillOpacity===1&&!o.style.tips.length)
   if(merge.length>1){
     for(const o of merge)strokePath(g,o,2)
     for(const o of merge){g.fillStyle=o.style.fill;g.fill(pathFrom(o.points,true),'evenodd')}
   }
   for(const o of list)if(merge.length<2||!merge.includes(o))drawObject(g,o)
 }
 function surfaceObjects(list){
   const c=make(sheet.width,sheet.height),g=c.getContext('2d',{willReadFrequently:true})
   g.scale(scale,scale);renderObjects(g,list)
   return c
 }
 function newArtLayer(base=null){
   const l=virtualLayer(base?.id)
   if(base){l.ref=base.ref;l.draft=base.draft;l.locked=base.locked;l.shown=base.shown;l.vector=base.vector}
   return l
 }
 function publish(l,base=null){
   if(base?.locked)return null
   if(!base&&layers.length>=layerLimit){showHud(tr('pad.hud.layersFull'),paper.clientWidth/2,10,true);return null}
   rememberState(layerSnapshot())
   if(base)layers[layers.indexOf(base)]=l
   else layers.splice(activeAt()+1,0,l)
   setLayer(l)
   return l
 }
 function saveObjects(list,base=null){
   const layer=newArtLayer(base)
   layer.objects=list;layer.ink=!!list.length
   const g=layer.bitmap.getContext('2d')
   // Appending to a vector layer does not invalidate any earlier stamps.
   if(base?.vector&&list.length>base.objects.length&&base.objects.every((o,i)=>o===list[i])){
     g.drawImage(base.bitmap,0,0);list=list.slice(base.objects.length)
   }
   g.save();g.scale(scale,scale);renderObjects(g,list);g.restore()
   return publish(layer,base)
 }
 function makeObject(t,points,b,style,closed,seed){
   return {type:t,points,style,closed,seed,stream:b.stream?{...b.stream}:null}
 }
 function commitObject(o,b){
   if(o.type==='frame')return createFrame(o,b)
   // A selection may clip the middle of a path. Store only its visible
   // pixels in that case, so future transforms cannot reveal erased areas.
   if(marquee)return insertArtwork(surfaceObjects([o]))
   let base=null
   if(active.objects?.some(item=>item.type===o.type)&&
      (o.type==='balloon'?b.balloon?.add!==false:b.stream?.layer===2))base=active
   if(o.type==='balloon'&&b.balloon?.joinText!==false&&active.objects?.some(item=>
      item.type==='text'&&geo.inside(o.points,geo.rect(item.points))))return saveObjects([o,...active.objects],active)
   return saveObjects([...(base?.objects||[]),o],base)
 }
 function frameLayer(parts,base=null){
   const l=newArtLayer(base),back=make(sheet.width,sheet.height),front=make(sheet.width,sheet.height)
   const bg=back.getContext('2d'),fg=front.getContext('2d')
   bg.scale(scale,scale);fg.scale(scale,scale)
   for(const o of parts){
     bg.fillStyle='#fff';bg.fill(pathFrom(o.points,true),'evenodd')
     if(o.stroke)strokePath(fg,o)
   }
   const a=new Uint8Array(back.width*back.height),p=bg.getImageData(0,0,back.width,back.height).data
   for(let i=0;i<a.length;i++)a[i]=p[4*i+3]
   l.frame={parts,back,front,mask:{a,w:back.width,h:back.height}}
   if(base){
     const g=l.bitmap.getContext('2d')
     g.drawImage(base.bitmap,0,0);g.globalCompositeOperation='destination-in'
     g.drawImage(back,0,0);g.globalCompositeOperation='source-over';l.ink=base.ink
   }
   if(parts.some(o=>!o.fill)){
     bg.clearRect(0,0,back.width/scale,back.height/scale)
     for(const o of parts)if(o.fill)bg.fill(pathFrom(o.points,true),'evenodd')
   }
   return l
 }
 function createFrame(o,b){
   const base=b.frame?.add&&active.frame?active:null
   const part={...o,fill:b.frame?.fill!==false,stroke:b.frame?.stroke!==false}
   return publish(frameLayer([...(base?.frame.parts||[]),part],base),base)
 }
 function divideFrames(r){
   const opt=r.b.divider||{}
   for(const layer of [active,...layers.slice().reverse().filter(l=>l!==active)]){
     if(!layer.shown||layer.locked||!layer.frame)continue
     const first=[],other=[]
     for(const part of layer.frame.parts){
       const cuts=geo.divide(part.points,r.start,r.last,opt.gapX??8,opt.gapY??15)
       if(!cuts)first.push(part)
       else{
         first.push({...part,points:cuts[0]})
         other.push({...part,points:cuts[1]})
       }
     }
     if(!other.length)continue
     if(opt.separate===false)return publish(frameLayer([...first,...other],layer),layer)
     if(layers.length>=layerLimit){showHud(tr('pad.hud.layersFull'),paper.clientWidth/2,10,true);return}
     rememberState(layerSnapshot())
     const a=frameLayer(first,layer),b=frameLayer(other,layer);b.id=++serial
     layers.splice(layers.indexOf(layer),1,a,b);setLayer(a);return
   }
   showHud(tr('pad.hud.divideFrameOutside'),paper.clientWidth/2,10,true)
 }
 function composeLayer(g,l,x=0,y=0){
   if(l.frame)g.drawImage(l.frame.back,x,y)
   g.drawImage(l.bitmap,x,y)
   if(l.frame)g.drawImage(l.frame.front,x,y)
 }
 function paintLimit(){
   const a=maskAt()
   if(!active.frame)return a
   const f=maskAt(active.frame.mask)
   if(!a)return f
   const prev=active.frame.combined
   if(prev?.a===a&&prev.f===f)return prev.cover
   const cover=area.combine(a,f,3)
   active.frame.combined={a,f,cover};return cover
 }
 // Rulers and grid are document guides. A stroke locks to a path at
 // pointer-down; changing the zoom or undoing a ruler must not bake the line.
 const ruleLayer=$('paintRulers')
 const ordinary=new Set(['line','pen','curve','figure','guide'])
 const ruleModeKeys=new Set(['line','pen','curve','figure','guide','parallel','parallelCurve','multipleCurve','radial','radialCurve','concentric','perspective','symmetry'])
 const ruleModeName=k=>k&&ruleModeKeys.has(k)?tr('pad.ruler.'+k):''
 let rules=[],grid=null,firstRay=null,rulesShown=true,snapSimple=true,snapSpecial=true,snapGrid=false
 const activeRules=()=>rules.filter(r=>!r.owner||active.shown&&r.owner===active.id)
 const specialRule=()=>rulesShown&&snapSpecial?activeRules().reverse().find(r=>!ordinary.has(r.kind)):null
 function symmetryForStroke(){
   const r=specialRule()
   return r?.kind==='symmetry'?geo.symmetry(r.points[0],r.angle,r.number,r.reflect):null
 }
 function strokeGuide(start){
   if(!rulesShown)return null
   const g=grid
   if(snapGrid&&g)return p=>({x:g.x+Math.round((p.x-g.x)/g.step)*g.step,y:g.y+Math.round((p.y-g.y)/g.step)*g.step})
   let nearest=null,d=12/view.zoom
   if(snapSimple)for(const r of activeRules()){
     if(!ordinary.has(r.kind))continue
     const q=r.kind==='guide'?geo.constrain(r,start)(start):geo.nearest(r.points,start,r.closed)
     const dist=q?geo.distance(q,start):Infinity
     if(dist<d){nearest=r;d=dist}
   }
   const r=nearest||specialRule()
   return r&&r.kind!=='symmetry'?geo.constrain(r,start):null
 }
 function recordGuides(next,net=grid){
   rememberState({guides:{rules,grid}})
   rules=next;grid=net;rulesShown=true;firstRay=null;redrawRules();controls()
 }
 function toggleSnap(n){
   if(n===1)snapSimple=!snapSimple
   else if(n===2)snapSpecial=!snapSpecial
   else{
     snapGrid=!snapGrid
     if(snapGrid&&!grid)grid={x:0,y:0,step:32}
   }
   const state=[false,snapSimple,snapSpecial,snapGrid][n]
   if(state)rulesShown=true
   redrawRules()
   showHud(tr(state?'pad.hud.snapOn':'pad.hud.snapOff',{target:tr('pad.hud.snapTarget.'+n)}),paper.clientWidth/2,10,true)
 }
 function removeRule(){
   if(firstRay){firstRay=null;redrawRules();return}
   const last=activeRules().at(-1)
   if(last)recordGuides(rules.filter(x=>x!==last))
 }
 function longLine(g,a,b){
   const d=geo.distance(a,b)
   if(d<.001)return
   const k=(Math.hypot(canvas.width,canvas.height)/scale+Math.hypot(a.x,a.y))/d
   g.stroke(pathFrom([geo.mix(a,b,-k),geo.mix(a,b,k)],false))
 }
 function rulerLine(g,r){
   const [a,b]=r.points,s=1/view.zoom
   if(!b)return
   g.save();g.lineWidth=1.1*s;g.strokeStyle='#7444c0';g.fillStyle='#7544ba'
   if(r.kind==='symmetry'){
     for(let i=0;i<r.number;i++){
       const angle=r.angle+i*Math.PI*2/r.number
       const len=2*Math.hypot(canvas.width,canvas.height)/scale
       g.stroke(pathFrom([a,geo.move(a,len*Math.cos(angle),len*Math.sin(angle))],false))
     }
   }else if(r.kind==='concentric'){
     g.beginPath();g.ellipse(a.x,a.y,Math.abs(a.x-b.x),Math.abs(a.y-b.y),r.angle||0,0,2*Math.PI);g.stroke()
   }else if(r.kind==='radial'){
     for(let i=0;i<8;i++){
       const angle=i*Math.PI/4
       g.stroke(pathFrom([a,geo.move(a,22*s*Math.cos(angle),22*s*Math.sin(angle))],false))
     }
   }else if(r.kind==='perspective'&&r.rays){
     g.strokeStyle='#536cc5'
     for(const [a,b] of r.rays)longLine(g,a,b)
     if(r.vanishing.length>1){g.strokeStyle='#248e78';longLine(g,...r.vanishing.slice(0,2))}
     for(const p of r.vanishing){g.beginPath();g.arc(p.x,p.y,4*s,0,Math.PI*2);g.fill()}
   }else if(['guide','parallel','perspective'].includes(r.kind)){
     if(r.kind==='guide')g.strokeStyle='#18859f'
     longLine(g,a,b)
   }else g.stroke(pathFrom(r.points,r.closed))
   if(!r.closed){
     for(const p of [a,r.points.at(-1)])g.fillRect(p.x-2*s,p.y-2*s,4*s,4*s)
   }
   g.restore()
 }
 function redrawRules(preview=null){
   const list=activeRules(),net=preview||grid||(tool()==='moveGrid'?{x:0,y:0,step:32}:null)
   const btn=control('Rulers')
   if(btn){
     btn.hidden=!(list.length||net||firstRay)
     pressed(btn,rulesShown);label(btn,tr(rulesShown?'pad.win.hideRulers':'pad.win.showRulers'))
   }
   ruleLayer.hidden=!rulesShown||panel.hidden||!(list.length||net||firstRay)
   if(ruleLayer.hidden)return
   if(ruleLayer.width!==canvas.width||ruleLayer.height!==canvas.height){
     ruleLayer.width=canvas.width;ruleLayer.height=canvas.height
   }
   const g=ruleLayer.getContext('2d'),w=ruleLayer.width/scale,h=ruleLayer.height/scale
   g.setTransform(scale,0,0,scale,0,0);g.clearRect(0,0,w,h)
   if(net){
     g.beginPath();g.lineWidth=1/view.zoom;g.strokeStyle='#4873b84a'
     for(let x=net.x%net.step;x<w;x+=net.step){g.moveTo(x,0);g.lineTo(x,h)}
     for(let y=net.y%net.step;y<h;y+=net.step){g.moveTo(0,y);g.lineTo(w,y)}
     g.stroke()
   }
   const activeSpecial=specialRule()
   for(const r of list){
     g.globalAlpha=(ordinary.has(r.kind)?snapSimple:r===activeSpecial) ? .83 : .32
     rulerLine(g,r)
   }
   g.globalAlpha=1
   if(firstRay)rulerLine(g,{kind:'perspective',points:firstRay})
 }
 function makeRule(b,points,angle){
   const opt=b.ruler||{},kind=opt.kind||'line'
   if(points.length<2)return null
   const [a,p]=points
   if(kind==='guide')points=[a,Math.abs(p.x-a.x)>Math.abs(p.y-a.y)?{x:p.x,y:a.y}:{x:a.x,y:p.y}]
   const closed=kind==='figure'||!!b.poly?.close
   return {...opt,kind,points,closed,owner:opt.local?active.id:null,
     angle:angle??(kind==='symmetry'?Math.atan2(p.y-a.y,p.x-a.x):0)}
 }
 function addRule(b,points,angle){
   const rule=makeRule(b,points,angle)
   if(!rule)return
   const {kind}=rule
   if(kind==='perspective'){
     if(!firstRay){firstRay=points;redrawRules();showHud(tr('pad.hud.perspectiveSecondRay'),paper.clientWidth/2,10,true);return}
     const vp=geo.intersect(...firstRay,...points,true)
     if(!vp||Math.max(Math.abs(vp.x),Math.abs(vp.y))>1000000){
       showHud(tr('pad.hud.perspectiveMustIntersect'),paper.clientWidth/2,10,true);return
     }
     const prev=activeRules().at(-1)
     const old=prev?.kind===kind&&prev.vanishing.length<3?prev:null
     rule.vanishing=[...(old?.vanishing||[]),vp]
     rule.rays=[...(old?.rays||[]),firstRay,points]
     snapSpecial=true;firstRay=null
     recordGuides([...rules.filter(x=>x!==old),rule]);return
   }
   if(ordinary.has(kind))snapSimple=true
   else snapSpecial=true
   recordGuides([...rules,rule])
 }
 function rulePoint(r,p,shift){
   const opt=r.b.ruler||{}
   if(r.art==='moveGrid'){
     const old=grid||{x:0,y:0,step:32}
     r.net=geo.move(old,p.x-r.start.x,p.y-r.start.y);return
   }
   if(opt.kind==='figure'){
     r.points=figurePath(r.b.selectShape||'ellipse',r.b.geometry,r.start,p,r.bend,shift).points
   }else if(opt.kind==='pen'){
     if(geo.distance(p,r.points.at(-1))*view.zoom>.65&&r.points.length<8192)r.points.push(p)
   }else{
     const end=figurePath('line',{lockAngle:opt.lock,angleStep:opt.step},r.start,p,null,shift).points.at(-1)||p
     r.points=[r.start,end];r.last=end
   }
 }
 function finishRuler(r){
   if(r.art==='moveGrid'){if(r.net)recordGuides(rules,r.net);return}
   if(geo.distance(r.start,r.last)<1&&r.b.ruler?.kind!=='radial')return
   if(r.b.ruler?.rotate||r.b.geometry?.rotateAfter&&r.b.ruler?.kind==='figure'){
     chain={rotation:r};artPreview(r);return
   }
   addRule(r.b,r.points)
 }
 function turnDraft(r,p,shift){
   if(r.b.ruler?.kind==='concentric'){
     const v=Math.atan2(p.y-r.start.y,p.x-r.start.x)-Math.atan2(r.last.y-r.start.y,r.last.x-r.start.x)
     r.angle=shift?Math.round(v*4/Math.PI)*Math.PI/4:v
   }else{
     r.bend=p;r.points=figurePath(r.kind||r.b.selectShape,r.b.geometry,r.start,r.last,p,shift).points
   }
 }

 const typeBox=$('padType'),typeField=$('padTypeInput')
 let editing=null
 function renderTypeActions(){
   $('padTypeActions').innerHTML=btn('check',tr('pad.type.confirm'),'paintTypeDone',false,'main')+
     btn('x',tr('pad.type.cancel'),'paintTypeCancel')
 }
 renderTypeActions()
 const glyphs=s=>{
   if(typeof Intl.Segmenter==='function')return Array.from(new Intl.Segmenter(I18N.localeTag(),{granularity:'grapheme'}).segment(s),part=>part.segment)
   return Array.from(s)
 }
 function fontFor(s){
   const family=s.font?'"'+s.font+'",':''
   return (s.italic?'italic ':'')+(s.bold?'bold ':'')+s.px+'px '+family+'"Microsoft YaHei UI","Meiryo",sans-serif'
 }
 function typeset(value,s){
   const measure=plain.getContext('2d')
   measure.save();measure.font=fontFor(s)
   const lines=[],lineH=s.px*s.leading,box=s.frame,pad=2+(s.edge?s.edgeWidth:0)
   const available=box&&s.wrap?(s.vertical?box.h:box.w)-2*pad:Infinity
   for(const line of value.split('\n')){
     let text='',span=0
     for(const ch of glyphs(line)){
       const adv=s.vertical?s.px:measure.measureText(ch).width
       if(text&&span+adv>available){lines.push({text,span});text='';span=0}
       text+=ch;span+=adv
     }
     lines.push({text,span})
   }
   measure.restore()
   const max=Math.max(s.px,...lines.map(l=>l.span))
   let w=box?.w||2*pad+(s.vertical?lines.length*lineH:max)
   let h=box?.h||2*pad+(s.vertical?max:lines.length*lineH)
   if(s.circular)w=h=2*s.radius+s.px+2*pad
   return {w,h,pad,lines,lineH}
 }
 function drawText(g,o){
   const s=o.text,{w,h,pad,lines,lineH}=o.layout,[p,q,,r]=o.points
   g.save()
   g.transform((q.x-p.x)/w,(q.y-p.y)/w,(r.x-p.x)/h,(r.y-p.y)/h,p.x,p.y)
   g.beginPath();g.rect(0,0,w,h);g.clip()
   if(s.bg){g.save();g.globalAlpha*=s.bgAlpha;g.fillStyle=s.bg;g.fillRect(0,0,w,h);g.restore()}
   g.font=fontFor(s);g.fillStyle=o.style.line;g.textBaseline='middle'
   if(s.edge){g.strokeStyle=s.edge;g.lineWidth=2*s.edgeWidth;g.lineJoin='round'}
   const draw=(text,x,y)=>{
     if(s.edge)g.strokeText(text,x,y)
     g.fillText(text,x,y)
   }
   if(s.circular){
     const sign=s.reverse?-1:1,chars=glyphs(s.value.replaceAll('\n',' '))
     const angles=chars.map(c=>Math.max(.01,g.measureText(c).width/s.radius))
     const total=angles.reduce((a,b)=>a+b,0)
     let at=-Math.min(total,Math.PI*2)/2,used=0
     g.textAlign='center'
     for(let i=0;i<chars.length&&used<Math.PI*2;i++){
       const theta=sign*(at+angles[i]/2)
       g.save();g.translate(w/2+s.radius*Math.sin(theta),h/2-s.radius*Math.cos(theta))
       g.rotate(theta+(sign<0?Math.PI:0));draw(chars[i],0,0);g.restore()
       at+=angles[i];used+=angles[i]
     }
   }else{
     for(let i=0;i<lines.length;i++){
       const {text,span}=lines[i],slack=(s.vertical?h:w)-2*pad-span
       const offset=pad+Math.max(0,slack)*(s.align===2 ? .5 :s.align===1?1:0)
       const inset=pad+lineH*(i+.5)
       if(s.vertical){
         g.textAlign='center'
         let y=offset+s.px*.5
         for(const ch of glyphs(text)){draw(ch,w-inset,y);y+=s.px}
       }else draw(text,offset,inset)
     }
   }
   g.restore()
 }
 function typePreview(){
   if(!editing)return
   const r=editing,s={...r.text,value:typeField.value},layout=typeset(s.value,s)
   const {w,h}=layout,old=r.hit?.o
   const anchor=r.start
   let points
   if(old){
     const [a,b,,d]=old.points
     const u=geo.mix(a,b,w/old.layout.w),v=geo.mix(a,d,h/old.layout.h)
     points=[a,u,geo.move(v,u.x-a.x,u.y-a.y),v]
   }else{
     const x=anchor.x-(s.circular?w/2:0),y=anchor.y-(s.circular?h/2:0)
     points=[{x,y},{x:x+w,y},{x:x+w,y:y+h},{x,y:y+h}]
   }
   r.object={type:'text',text:s,style:r.style,points,closed:true,layout}
   const g=prepareGuide()
   drawObject(g,r.object)
   g.save();g.lineWidth=1/view.zoom;g.strokeStyle='#2374ce'
   g.setLineDash([4/view.zoom,3/view.zoom]);g.stroke(pathFrom(points,true))
   if(s.circular){
     const rect=geo.rect(points)
     g.beginPath();g.arc(rect.x,rect.y,s.radius,0,Math.PI*2);g.stroke()
   }
   g.restore()
   const {l,t,b}=geo.rect(points),x=view.x+view.zoom*(l*Math.cos(view.angle)-t*Math.sin(view.angle))
   const y=view.y+view.zoom*(l*Math.sin(view.angle)+b*Math.cos(view.angle))
   const bh=typeBox.offsetHeight,above=view.y+view.zoom*t-bh-7
   typeBox.style.left=clamp(x,4,Math.max(4,paper.clientWidth-typeBox.offsetWidth-4))+'px'
   typeBox.style.top=clamp(y+bh+7<paper.clientHeight?y+7:above,4,Math.max(4,paper.clientHeight-bh-4))+'px'
 }
 function beginType(r){
   const dragged=geo.distance(r.start,r.last)*view.zoom>=5
   const hit=!dragged?hitArt(r.start,'text'):null
   const span=geo.rect([r.start,r.last])
   const s={font:'',align:0,leading:1.2,wrap:true,circular:false,radius:100,...r.b.text,px:r.style.size}
   if(dragged){
     if(s.circular)s.radius=clamp(geo.distance(r.start,r.last),4,2048)
     else{s.frame={w:Math.max(s.px,span.w),h:Math.max(s.px*s.leading+4,span.h)};r.start={x:span.l,y:span.t}}
   }
   if(hit){
     if(hit.l!==active)setLayer(hit.l)
     onScreen.clearRect(0,0,canvas.width,canvas.height)
     onScreen.save();onScreen.scale(scale,scale)
     renderObjects(onScreen,hit.l.objects.filter(o=>o!==hit.o))
     onScreen.restore()
   }
   editing={start:r.start,hit,text:hit?.o.text||s,style:hit?.o.style||{...r.style,line:resolveColor(s.color)}}
   typeBox.hidden=false;launcher.hidden=true;cursor.hidden=true
   typeField.value=hit?.o.text.value||''
   typePreview()
   typeField.focus({preventScroll:true})
   if(hit)typeField.select()
 }
 function finishType(accept,focus=true){
   if(!editing)return
   const {object:o,hit}=editing
   editing=null;typeBox.hidden=true;typeField.value=''
   if(accept&&o.text.value.trim()){
     if(hit){
       if(hit.o.text.value!==o.text.value)changedArt(hit,o)
     }else if(marquee)insertArtwork(surfaceObjects([o]))
     else{
       const balloon=hitArt(o.points[0],'balloon')||hitArt(geo.rect(o.points),'balloon')
       const base=balloon?.l
       saveObjects([...(base?.objects||[]),o],base)
     }
   }
   endGuide();controls()
   if(focus)canvas.focus({preventScroll:true})
 }
 typeField.oninput=typePreview
 typeBox.onpointerdown=e=>e.stopPropagation()
 typeBox.onpointermove=e=>e.stopPropagation()
 typeBox.onkeydown=e=>{
   e.stopPropagation()
   if(e.isComposing)return
   if(e.key==='Escape'||e.key==='Enter'&&(e.ctrlKey||e.metaKey)){
     e.preventDefault();finishType(e.key!=='Escape')
   }
 }
 document.addEventListener('pointerdown',e=>{
   if(!editing||typeBox.contains(e.target)||e.button!==0)return
   const canvasHit=paper.contains(e.target)
   finishType(true,canvasHit)
   if(canvasHit){e.preventDefault();e.stopPropagation()}
 },true)

 const vectors=createVectorGeometry(geo)
 const vectorModeKeys=new Set(['control','simplify','connect','pinch','width','redrawWidth','redraw'])
 const vectorModeName=k=>k&&vectorModeKeys.has(k)?tr('pad.vectorMode.'+k):''
 const isVectorEdit=t=>t==='vector'||t==='vectorDraw'||t==='vectorErase'
 const vectorMarks=make(),vectorMask=make()
 function vectorInk(b,images,sub,first){
   // Retain the loaded material and both swatches with the vector. Replay
   // from the same seed when an object is moved, edited, or redrawn.
   // Nodes already store the pressure-adjusted width.
   const pen={...b,pressure:{...b.pressure,size:null}}
   return (g,o)=>{
     if(vectorMarks.width!==g.canvas.width||vectorMarks.height!==g.canvas.height){
       vectorMarks.width=g.canvas.width;vectorMarks.height=g.canvas.height
     }
     const out=vectorMarks.getContext('2d',{willReadFrequently:true})
     let seed=first
     const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
     const r=prepareInk(pen,images,o.style.line,out,o.style.size,random,true,sub)
     addSecondary(r,images)
     const nodes=o.closed?o.points.concat(o.points[0]):o.points
     if(b.taper||r.second?.b.taper){
       r.totalLength=0
       for(let i=1;i<nodes.length;i++)r.totalLength+=geo.distance(nodes[i-1],nodes[i])
       if(r.second)r.second.totalLength=r.totalLength
     }
     for(let i=0;i<nodes.length;i++){
       const a=nodes[i-1],z=nodes[i]
       // A sparse edited segment can span very different endpoint widths.
       const n=i?clamp(Math.ceil(Math.abs(z.w-a.w)),1,1024):1
       for(let j=1;j<=n;j++){
         const q=j===n?z:vectors.blend(a,z,j/n)
         r.size=q.w;r.speed=q.speed;r.tilt=q.tilt;r.azimuth=q.azimuth;r.twist=q.twist
         plot(r,q.x,q.y,q.p??1)
       }
     }
     if(!r.bounds)return
     const [x,y,right,bottom]=r.bounds,w=right-x,h=bottom-y
     const {surface,sx,sy}=materialSurface(r,x,y,w,h,vectorMask)
     g.drawImage(surface,sx,sy,w,h,x/scale,y/scale,w/scale,h/scale)
     out.clearRect(x,y,w,h)
   }
 }
 function vectorLine(g,o){
   if(o.style.tips?.length)return strokePath(g,o)
   const nodes=o.points,w=p=>Math.max(0,(p.w??o.style.size)/2)
   if(o.closed&&o.style.paint!==1){g.fillStyle=o.style.fill;g.fill(pathFrom(nodes,true),'evenodd')}
   if(o.style.paint===0)return
   if(o.style.ink)return o.style.ink(g,o)
   g.fillStyle=o.style.line
   // Assemble the stroke as a single coverage path. A translucent stroke
   // should not accumulate at every joint or self-crossing of the centerline.
   g.beginPath()
   for(let i=0;i<nodes.length;i++){
     const p=nodes[i],r=w(p)
     if(r>0){g.moveTo(p.x+r,p.y);g.arc(p.x,p.y,r,0,2*Math.PI);g.closePath()}
     if(!i&&!o.closed)continue
     const a=nodes.at(i-1),d=geo.distance(p,a)
     if(d<.001)continue
     const nx=(a.y-p.y)/d,ny=(p.x-a.x)/d,q=w(a)
     g.moveTo(a.x-q*nx,a.y-q*ny);g.lineTo(p.x-r*nx,p.y-r*ny)
     g.lineTo(p.x+r*nx,p.y+r*ny);g.lineTo(a.x+q*nx,a.y+q*ny);g.closePath()
   }
   g.fill()
 }
 function vectorObject(points,s,closed=false){
   return {type:'vector',closed,style:s,points:points.map(p=>({...p,w:p.w??s.size}))}
 }
 function vectorCopies(o,mirrors){
   return mirrors?mirrors.map(m=>({...o,points:o.points.map(p=>({...p,...geo.transform(m,p)}))})):[o]
 }
 function appendVector(points,s,closed,mirrors){
   if(!points.length)return
   const o=vectorObject(points,s,closed)
   return saveObjects([...active.objects,...vectorCopies(o,mirrors)],active)
 }
 function lineHit(p,opts,margin){
   const layersInOrder=opts.allLayers?layers.slice().reverse():[active]
   let best=null
   for(const l of layersInOrder){
     if(!l.shown||l.locked||!l.vector)continue
     for(let i=l.objects.length-1;i>=0;i--){
       const o=l.objects[i]
       const q=geo.nearest(o.points,p,o.closed)
       if(q&&q.d<margin+o.style.size/2&&(!best||q.d<best.q.d))best={o,l,i,q}
     }
   }
   return best
 }
 function vectorStart(r,e){
   const t=r.art,opt=r.opt={...r.b.vector}
   if(t==='vectorDraw'){
     r.style.paint=1
     r.style.size=drawingSize(r.b)
     if(r.b.jitter?.tip||r.b.jitter?.stroke||assets.tips.some(t=>t.colored||t.duotone))
       r.style.ink=vectorInk(r.b,assets,bgColor,r.seed)
     else if(assets.tips.length)r.style.tips=assets.tips.map(t=>tint(t,r.style.line))
     if(r.b.snap!==false){r.trace=strokeGuide(r.start);r.mirrors=symmetryForStroke()}
   }else if(t==='vector'){
     if(['control','redraw','pinch'].includes(opt.mode)){
       r.hit=lineHit(r.start,opt,(opt.mode==='pinch'?opt.radius:12)/view.zoom)
       if(!r.hit){
         showHud(tr(layers.some(l=>l.vector)?'pad.hud.startOnVector':'pad.hud.needNewVectorLayer'),r.start.x,r.start.y,true)
         return false
       }
       if(r.hit.l!==active)setLayer(r.hit.l)
     }else if(!active.vector){
       showHud(tr('pad.hud.selectVectorLayer'),r.start.x,r.start.y,true);return false
     }
     if(opt.mode==='control'){
       if(e.altKey)opt.point=2
       const {o,q}=r.hit,n=o.points.length
       let i=(q.index+(q.t>.5?1:0))%n
       const near=geo.distance(o.points[i],r.start)*view.zoom<7
       if(!near&&[1,6].includes(opt.point)){
         const p=o.points.slice()
         i=q.index+1
         p.splice(i,0,vectors.blend(p[q.index],p[i%n],q.t))
         r.original={...o,points:p}
       }else r.original=o
       r.index=i
     }
   }
   r.points=[];r.pen=e.pointerType==='pen';r.force=forceSize
   r.curve=calibrated?profile.points:line
   vectorPoint(r,r.start,e)
   return true
 }
 function vectorPoint(r,point,e){
   const pt=r.trace?r.trace(point):point
   const p=r.pen?(e.pressure>0?clamp(response(r.curve,e.pressure)):r.p??.5):1
   r.p=p;r.last=pt
   const w=r.style.size*(r.force||r.opt.mode==='redrawWidth'?p:response(r.b.pressure.size,p))
   if(!r.points.length||geo.distance(pt,r.points.at(-1))*view.zoom>.35){
     if(r.points.length<8192){
       const q={x:pt.x,y:pt.y,w}
       if(r.style.ink){
         sampleDevice(r,e,pt.x,pt.y)
         Object.assign(q,{p,speed:r.speed,tilt:r.tilt,azimuth:r.azimuth,twist:r.twist})
       }
       r.points.push(q)
     }
   }
   if(r.opt.mode==='control'||r.opt.mode==='pinch'||r.opt.mode==='redraw')r.proposal=editSingle(r)
 }
 function editSingle(r){
   const {o}=r.hit,opts=r.opt
   if(opts.mode==='pinch'){
     const extent=Math.max(4,opts.radius*(.45+opts.strength*.17))
     return vectors.bend(o,r.hit.q,r.last,extent,opts.pressure?r.p:1,opts.fix)
   }
   if(opts.mode==='redraw')return vectors.spliceLine(o,r.points,opts.fix)
   const points=r.original.points.slice(),i=r.index,p=points[i]
   const dx=r.last.x-r.start.x,dy=r.last.y-r.start.y
   let style=o.style
   if(opts.point===2)points.splice(i,1)
   else if(opts.point===3)points[i]={...p,corner:!p.corner}
   else if(opts.point===4)points[i]={...p,w:clamp(p.w+dx*.25,.1,300)}
   else if(opts.point===5)style={...style,opacity:clamp(style.opacity+dx/100)}
   else if(opts.point!==6)points[i]=geo.move(p,dx,dy)
   return {...o,points,style}
 }
 function vectorPreview(r){
   const g=prepareGuide()
   if(r.art==='vectorDraw'){
     for(const o of vectorCopies(vectorObject(r.points,r.style),r.mirrors))drawObject(g,o)
   }else if(r.proposal){
     const o=r.proposal,s=1/view.zoom
     g.save();g.strokeStyle='#096ebc';g.lineWidth=1.3*s;g.fillStyle='#f3faff'
     g.stroke(pathFrom(o.points,o.closed))
     for(const p of o.points){
       g.beginPath()
       if(p.corner)g.rect(p.x-3*s,p.y-3*s,6*s,6*s)
       else g.arc(p.x,p.y,3*s,0,Math.PI*2)
       g.fill();g.stroke()
     }
     g.restore()
   }else{
     g.save();g.strokeStyle=r.art==='vectorErase'?'#ce392e66':'#339bde66';g.lineWidth=r.style.size
     g.stroke(pathFrom(r.points,false));g.restore()
   }
 }
 function vectorEnd(r){
   const opts=r.opt,s=r.style,rad=s.size*.5
   // A straight line can still have pressure, tilt or velocity changes.
   const trace=s.ink&&(r.pen||r.b.dynamics||r.b.secondary?.dynamics)?r.points:vectors.simplify(r.points,.32)
   if(r.art==='vectorDraw'){
     if(trace.length===1)trace.push(geo.move(trace[0],.01,0))
     appendVector(trace,s,false,r.mirrors)
     return
   }
   const list=active.objects
   if(r.hit){
     const next=r.proposal
     if(!next)return
     if(opts.mode==='control'&&opts.point===6){
       const i=r.index
       if(i>0&&i<next.points.length-1){
         const objects=list.slice()
         objects.splice(r.hit.i,1,{...next,closed:false,points:next.points.slice(0,i+1)},
            {...next,closed:false,points:next.points.slice(i)})
         saveObjects(objects,active)
       }
     }else if(next.points.length<2)changedArt(r.hit,null)
     else if(JSON.stringify(next)!==JSON.stringify(r.hit.o))changedArt(r.hit,next)
     return
   }
   let result=list
   if(r.art==='vectorErase'){
     const refs=r.b.eraseReferAll?layers.filter(l=>l.shown&&l.vector).flatMap(l=>l.objects):list
     result=list.flatMap(o=>vectors.erase(o,trace,rad,r.b.eraseVector??0,refs))
   }else if(opts.mode==='connect')result=vectors.connected(list,trace,opts,rad)
   else{
     result=[]
     for(const o of list){
       const hit=p=>vectors.held(trace,p,rad+o.style.size/2)
       if(!vectors.sample(o.points,Math.max(1,rad)).some(hit)){result.push(o);continue}
       if(opts.mode==='simplify'){
         const points=vectors.smoothMarked(o.points,p=>opts.whole||hit(p),opts.tolerance*.36,opts.corner)
         if(opts.dust&&geo.rect(points).w+geo.rect(points).h<opts.dust)continue
         result.push({...o,points})
       }else result.push(vectors.resize(o,trace,rad,opts))
     }
   }
   if(result!==list&&JSON.stringify(result)!==JSON.stringify(list))saveObjects(result,active)
 }

 function hitArt(p,type=null){
   for(let j=layers.length-1;j>=0;j--){
     const l=layers[j]
     if(!l.shown||l.locked)continue
     const list=l.objects||l.frame?.parts||[]
     for(let i=list.length-1;i>=0;i--){
       const o=list[i]
       if(type&&o.type!==type)continue
       if(o.closed&&geo.inside(o.points,p)||geo.nearest(o.points,p,o.closed)?.d<Math.max(o.style.size/2+2,7/view.zoom))
         return {l,i,o}
     }
   }
   return null
 }
 function changedArt(hit,next,copy=false){
   const {l,i}=hit,list=(l.objects||l.frame.parts).slice()
   if(copy)list.push(next)
   else list.splice(i,1,...(next?[next]:[]))
   let layer
   if(l.frame&&list.length)layer=publish(frameLayer(list,l),l)
   else layer=saveObjects(list,l)
   return next&&layer?{l:layer,i:copy?list.length-1:i,o:next}:null
 }
 function addTail(r){
   const hit=hitArt(r.start,'balloon')
   if(!hit){showHud(tr('pad.hud.dragOutBalloon'),paper.clientWidth/2,10,true);return}
   const o=hit.o,opt=r.b.tail||{},width=opt.width??20
   const tail=geo.tail(o.points,r.start,r.last,width)
   if(!tail)return
   if(opt.round){
     const list=hit.l.objects.slice()
     for(let i=0;i<3;i++){
       const c=geo.mix(tail.edge,r.last,[.27,.65,.956][i]),radius=width*[.44,.28,.16][i]
       const path=figurePath('ellipse',{center:true},c,geo.move(c,radius,radius))
       list.push({...o,points:path.points,style:{...o.style,size:Math.min(o.style.size,radius*.45)}})
     }
     saveObjects(list,hit.l)
   }else changedArt(hit,{...o,points:tail.points})
 }
 function handles(o){
   const {l,t,r,b,x,y}=geo.rect(o.points)
   return [{x:l,y:t},{x:r,y:t},{x:r,y:b},{x:l,y:b},{x,y:t-22/view.zoom},{x,y}]
 }
 function objectGuide(o=objectFocus?.o,g=null){
   if(!o)return
   g=g||prepareGuide()
   const a=handles(o),z=1/view.zoom
   g.save();g.lineWidth=z;g.strokeStyle='#146dcc';g.fillStyle='#f5fcff'
   g.stroke(pathFrom(a.slice(0,4),true));g.stroke(pathFrom([{x:a[4].x,y:a[0].y},a[4]]))
   for(const p of a.slice(0,5)){
     g.beginPath();g.arc(p.x,p.y,4*z,0,2*Math.PI);g.fill();g.stroke()
   }
   g.restore()
 }
 function dropObject(){
   if(!objectFocus)return
   objectFocus=null;endGuide()
 }
 function objectTransform(r,p,shift){
   const o=r.hit.o,a=r.handles,i=r.handle
   let map,angle=0
   if(i===4){
     const c=a[5]
     angle=Math.atan2(p.y-c.y,p.x-c.x)-Math.atan2(r.start.y-c.y,r.start.x-c.x)
     if(shift)angle=Math.round(angle*4/Math.PI)*Math.PI/4
     const cs=Math.cos(angle),sn=Math.sin(angle)
     map=q=>({...q,x:c.x+cs*(q.x-c.x)-sn*(q.y-c.y),y:c.y+sn*(q.x-c.x)+cs*(q.y-c.y)})
   }else if(i>=0){
     const c=a[(i+2)%4]
     let sx=(p.x-c.x)/(a[i].x-c.x||1),sy=(p.y-c.y)/(a[i].y-c.y||1)
     if(shift)sx=sy=Math.abs(sx)>Math.abs(sy)?sx:sy
     map=q=>({...q,x:c.x+sx*(q.x-c.x),y:c.y+sy*(q.y-c.y)})
   }else{
     const offset=figurePath('line',{},r.start,p,null,shift).points.at(-1)||p
     map=q=>geo.move(q,offset.x-r.start.x,offset.y-r.start.y)
   }
   const stream=o.stream&&angle?{...o.stream,angle:o.stream.angle-angle*180/Math.PI}:o.stream
   return {...o,points:o.points.map(map),stream}
 }
 // A tone is a repeating screen inside a fixed, possibly soft, mask.
 // Phase belongs to the pattern. Moving the entire layer also moves its mask.
 let toneDefaults={pattern:0,density:35,step:12,angle:45}
 let toneStencil=null
 function toneTile(t){
   const n=96,c=make(n,n),g=c.getContext('2d'),v=t.density/100
   g.fillStyle=t.color
   if(t.pattern===2)g.fillRect(0,n*(1-v)/2,n,n*v)
   else if(t.pattern===1){
     const width=n*Math.sqrt(v)
     g.fillRect((n-width)/2,(n-width)/2,width,width)
   }else{
     // Beyond pi / 4, adjacent dots overlap. Subtract the four circular
     // segments outside the cell when converting coverage to a radius.
     let lo=0,hi=Math.SQRT1_2
     for(let i=0;i<18;i++){
       const r=(lo+hi)/2,s=r>.5?r*r*Math.acos(.5/r)-.5*Math.sqrt(r*r-.25):0
       if(Math.PI*r*r-4*s<v)lo=r
       else hi=r
     }
     g.beginPath();g.arc(n/2,n/2,n*hi,0,Math.PI*2);g.fill()
   }
   return c
 }
 function drawTone(ctx,t){
   const {width:w,height:h}=ctx.canvas,cell=toneTile(t),pattern=ctx.createPattern(cell,'repeat')
   pattern.setTransform(new DOMMatrix().translate(t.x*scale,t.y*scale).rotate(t.angle).scale(t.step*scale/cell.width))
   ctx.save();ctx.clearRect(0,0,w,h)
   ctx.imageSmoothingQuality='high';ctx.fillStyle=pattern;ctx.fillRect(0,0,w,h)
   if(t.cover){
     if(toneStencil?.source!==t.cover){
       const {w:mw,h:mh,a}=t.cover,c=make(mw,mh),g=c.getContext('2d'),im=g.createImageData(mw,mh)
       for(let i=0;i<a.length;i++)im.data[i*4+3]=a[i]
       g.putImageData(im,0,0);toneStencil={source:t.cover,c}
     }
     ctx.globalCompositeOperation='destination-in'
     ctx.drawImage(toneStencil.c,0,0)
   }
   ctx.restore()
 }
 function saveTone(t,base=active){
   const layer=newArtLayer(base)
   layer.tone=t;layer.ink=true
   drawTone(layer.bitmap.getContext('2d'),t)
   return publish(layer,base)
 }
 function addTone(){
   const a=paintLimit(),cover=a?selectionFor(a):null
   if(a&&!cover)return
   saveTone({...toneDefaults,color:fgColor,x:0,y:0,cover},null)
 }
 function moveToneLayer(dx,dy){
   const t=active.tone,w=sheet.width,h=sheet.height
   const original=maskAt(t.cover,w,h)||new Uint8Array(w*h).fill(255)
   const cover=selectionFor(area.relocate(original,w,h,w,h,dx,dy),w,h)
   if(cover)saveTone({...t,cover,x:t.x+dx/scale,y:t.y+dy/scale})
   else commitPreview([0,0,canvas.width,canvas.height],false,true)
 }
 function tonePoint(r,p,shift){
   let dx=p.x-r.start.x,dy=p.y-r.start.y
   if(shift){if(Math.abs(dx)>Math.abs(dy))dy=0;else dx=0}
   const t=r.tone
   r.updated=dx||dy?{...t,x:t.x+dx,y:t.y+dy}:null
 }

 // Animation frames hold independent artwork and selections. Stepping the
 // playhead is navigation. Undo targets the frame where the edit was made.
 const frameBox=$('padFrames'),celLimit=12
 let cel={},cels=[cel]
 const celIndex=()=>cels.indexOf(cel)
 const celCount=()=>(celIndex()+1)+' / '+cels.length
 function persistCel(){
   active.ink=visibleInk
   Object.assign(cel,{layers,active,marquee,previousMask,rules,grid})
 }
 function switchCel(next){
   if(!next||next===cel)return
   persistCel();cel=next
   const w=sheet.width,h=sheet.height
   layers=next.layers;active=next.active
   for(const l of layers)ensureSize(l,w,h)
   sheet=active.bitmap;visibleInk=active.ink
   marquee=next.marquee;previousMask=next.previousMask;launchAt=null
   rules=next.rules;grid=next.grid;firstRay=null;objectFocus=null
   clonePoint=cloneOffset=null
   redraw();redrawLayers();refreshEdges();display()
 }
 function stepCel(i){
   switchCel(cels[clamp(i,0,cels.length-1)])
 }
 function frameControls(){
   const i=celIndex()
   frameBox.hidden=cels.length===1&&tool()!=='timeline'
   if(frameBox.hidden)return
   frameBox.querySelector('output').textContent=celCount()
   control('PrevCel').disabled=i<=0
   control('NextCel').disabled=i>=cels.length-1
 }
 function editCels(act){
   if(act==='paintNextCel'||act==='paintPrevCel'){
     stepCel(celIndex()+(act==='paintNextCel'?1:-1));return
   }
   const i=celIndex(),drop=act==='paintDropCel',copy=act==='paintCopyCel'
   if(drop?cels.length<2:cels.length>=celLimit)return
   persistCel()
   if(!drop){
     // Limit backing-store growth for expanded, high DPI pads.
     const total=cels.reduce((n,c)=>n+c.layers.reduce((m,l)=>m+l.bitmap.width*l.bitmap.height,0),0)
     if(total+(copy?layers.length:1)*sheet.width*sheet.height>64*1024*1024){
       showHud(tr('pad.hud.memoryFull'),paper.clientWidth/2,10,true);return
     }
   }
   rememberState({sequence:cels})
   cels=cels.slice()
   if(drop){
     cels.splice(i,1);stepCel(i)
   }else{
     const stack=copy?layers.map(l=>{
       const result=virtualLayer(l.id)
       result.bitmap.getContext('2d').drawImage(l.bitmap,0,0)
       return {...l,bitmap:result.bitmap}
     }):[virtualLayer()]
     const next={layers:stack,active:stack[copy?activeAt():0],marquee:copy?marquee:null,
       previousMask:copy?previousMask:null,rules:copy?rules:[],grid:copy?grid:null}
     cels.splice(i+1,0,next);switchCel(next)
   }
 }
 function scrub(r,e){
   const delta=e.clientX-r.clientX
   r.offset=Math.abs(delta)<5?0:Math.sign(delta)*(1+Math.floor((Math.abs(delta)-5)/64))*(r.b.timeline?.rightNext===false?-1:1)
   if(r.offset)r.scrubbed=true
 }
 function timelineEnd(r,commit){
   if(!commit)stepCel(r.origin)
   else if(!r.scrubbed&&cels.length===1){
     showHud(tr('pad.hud.timelineAddCel'),paper.clientWidth/2,12,true)
     // Opening inside pointerup would be dismissed by the same click.
     requestAnimationFrame(()=>{
       if(!panel.hidden&&tool()==='timeline'&&cels.length===1&&!optionBox.matches(':popover-open'))optionBox.showPopover()
     })
   }else stepCel(r.origin+(r.scrubbed?r.offset:r.b.timeline?.forward===false?-1:1))
 }

 // Light-table images live behind the current cel on their own surface.
 // They are never part of a fill reference, a stamp or a clipboard capture.
 const lightSurface=$('paintLight')
 let light=null
 function newLight(previous=false){
   const source=previous?cels[celIndex()-1]?.layers:visibleInk||active.frame?[active]:null
   if(!source)return null
   const image=make(sheet.width,sheet.height),g=image.getContext('2d',{willReadFrequently:true})
   for(const l of source)if(!previous||l.shown)composeLayer(g,l)
   return resetLight({image,opacity:light?.opacity??.35})
 }
 function resetLight(s){
   return {...s,m:new DOMMatrix(),pivot:{x:canvas.width/(2*scale),y:canvas.height/(2*scale)},zoom:1,shown:true}
 }
 function drawLight(s=light){
   const c=lightSurface
   c.hidden=!s?.shown
   if(c.hidden)return
   if(c.width!==canvas.width||c.height!==canvas.height){c.width=canvas.width;c.height=canvas.height}
   const g=c.getContext('2d',{willReadFrequently:true}),m=s.m
   g.clearRect(0,0,c.width,c.height);g.save()
   g.setTransform(m.a,m.b,m.c,m.d,m.e*scale,m.f*scale)
   g.globalAlpha=s.opacity;g.drawImage(s.image,0,0);g.restore()
 }
 function saveLight(next){
   if(next===light)return
   rememberState({light});light=next
   drawLight();controls()
 }
 function shiftLight(s,dx,dy){
   return {...s,pivot:geo.move(s.pivot,dx,dy),m:new DOMMatrix().translate(dx,dy).multiply(s.m)}
 }
 function transformLight(s,angle=0,zoom=s.zoom,flipX=1,flipY=1){
   const {x,y}=s.pivot,k=zoom/s.zoom
   const m=new DOMMatrix().translate(x,y).rotate(angle).scale(k*flipX,k*flipY).translate(-x,-y).multiply(s.m)
   return {...s,m,zoom}
 }
 function lightPoint(r,p,shift){
   const s=r.source,d=geo.distance(r.start,p)*view.zoom
   r.updated=null
   if(d<2)return
   if(r.b.light?.rotate){
     const c=s.pivot,angle=q=>Math.atan2(q.y-c.y,q.x-c.x)
     let degrees=(angle(p)-angle(r.start))*180/Math.PI
     if(shift)degrees=15*Math.round(degrees/15)
     r.updated=transformLight(s,degrees)
   }else{
     let dx=p.x-r.start.x,dy=p.y-r.start.y
     if(shift){if(Math.abs(dx)>Math.abs(dy))dy=0;else dx=0}
     r.updated=shiftLight(s,dx,dy)
   }
 }
 function previewLight(r){
   const s=r.updated||r.source
   drawLight(s)
   if(!r.b.light?.rotate&&!r.b.light?.pivot)return
   const g=prepareGuide(),{x,y}=s.pivot,u=6/view.zoom
   g.strokeStyle='#2786d8';g.beginPath();g.arc(x,y,u,0,Math.PI*2)
   g.moveTo(x-u*1.5,y);g.lineTo(x+u*1.5,y)
   g.moveTo(x,y-u*1.5);g.lineTo(x,y+u*1.5);g.stroke()
 }
 function lightAction(act){
   if(act==='paintRegisterLight')saveLight(newLight())
   else if(act==='paintPrevLight')saveLight(newLight(true))
   else if(light){
     if(act==='paintResetLight')saveLight(resetLight(light))
     if(act==='paintFlipLight')saveLight(transformLight(light,0,light.zoom,-1,1))
     if(act==='paintFlipYLight')saveLight(transformLight(light,0,light.zoom,1,-1))
     if(act==='paintDropLight')saveLight(null)
     if(act==='paintShowLight'){light={...light,shown:!light.shown};drawLight()}
   }
 }
 // A single touch never paints or starts a gesture. Two contacts on the
 // light table affect the registered reference only, using the CSP preset.
 const lightContacts=new Map()
 function lightTouchDown(e){
   if(tool()!=='lightTable'||!light?.shown||e.target!==canvas||loading||record||gesture||placement)return
   if(lightContacts.size>=2)return
   lightContacts.set(e.pointerId,clientToCanvas(e.clientX,e.clientY))
   try{canvas.setPointerCapture(e.pointerId)}catch{}
   if(lightContacts.size===2){
     const [a,b]=lightContacts.values()
     record={art:'lightTouch',source:light,b:brush,a,b0:b}
     launcher.hidden=true
   }
 }
 function lightTouchMove(e){
   const r=record
   if(!lightContacts.has(e.pointerId))return
   lightContacts.set(e.pointerId,clientToCanvas(e.clientX,e.clientY))
   if(r?.art!=='lightTouch')return
   const [a,b]=lightContacts.values(),s=r.source,mode=r.b.light?.touch??2
   if(mode===0)r.updated=shiftLight(s,(a.x+b.x-r.a.x-r.b0.x)/2,(a.y+b.y-r.a.y-r.b0.y)/2)
   else if(mode===1)r.updated=transformLight(s,0,clamp(s.zoom*geo.distance(a,b)/Math.max(1,geo.distance(r.a,r.b0)),.1,8))
   else{
     const angle=(a,b)=>Math.atan2(b.y-a.y,b.x-a.x)
     r.updated=transformLight(s,(angle(a,b)-angle(r.a,r.b0))*180/Math.PI)
   }
   drawLight(r.updated)
 }
 function endLightTouch(e){
   if(e&&!lightContacts.has(e.pointerId))return false
   const r=record
   if(!lightContacts.size)return false
   const ids=[...lightContacts.keys()]
   lightContacts.clear()
   for(const id of ids)if(canvas.hasPointerCapture(id))canvas.releasePointerCapture(id)
   if(r?.art!=='lightTouch')return false
   record=null
   if(e?.type==='pointerup'&&r.updated)saveLight(r.updated)
   else drawLight()
   positionLauncher();return true
 }

 function artStart(t,pt,box,e){
   hideHud();device=e.pointerType;feedback()
   const r={art:t,start:pt,last:pt,id:e.pointerId,box,b:brush,points:[pt],style:styleFor(brush),seed:(Math.random()*4294967296)>>>0}
   if(t==='timeline'){
     r.origin=celIndex();r.clientX=e.clientX;r.offset=0
     if(e.altKey)r.b={...r.b,timeline:{...r.b.timeline,forward:r.b.timeline?.forward===false}}
   }
   if(t==='lightTable'){
     if(e.altKey||e.ctrlKey)r.b={...r.b,light:{...r.b.light,rotate:!!r.b.light?.rotate!==e.altKey,pivot:!!r.b.light?.pivot!==e.ctrlKey}}
     r.source=light?{...light,shown:true}:newLight()
     if(!r.source){showHud(tr('pad.hud.lightNeedSource'),e.clientX-box.left,e.clientY-box.top,true);return}
   }
   if(t==='moveTone'){
     if(!active.tone){showHud(tr('pad.hud.toneNeedLayer'),e.clientX-box.left,e.clientY-box.top,true);return}
     r.tone=active.tone
   }
   if(isVectorEdit(t)&&!vectorStart(r,e))return
   if(t==='object'){
     const which=objectFocus&&handles(objectFocus.o).slice(0,5).findIndex(p=>geo.distance(p,pt)*view.zoom<=8)
     r.handle=which??-1
     r.hit=r.handle>=0?objectFocus:hitArt(pt)
     dropObject()
     if(!r.hit)return
     if(active!==r.hit.l)setLayer(r.hit.l)
     r.handles=handles(r.hit.o);r.copy=e.altKey&&r.handle===-1;objectFocus=r.hit
     objectGuide()
   }
   record=r;launcher.hidden=true;cursor.hidden=true
   try{canvas.setPointerCapture(e.pointerId)}catch{}
   if(isVectorEdit(t))vectorPreview(r)
 }
 function artPoint(r,p,shift,e){
   if(r.art==='timeline'){scrub(r,e);return}
   if(r.art==='lightTable'){lightPoint(r,p,shift);return}
   if(r.art==='moveTone'){tonePoint(r,p,shift);return}
   if(isVectorEdit(r.art)){vectorPoint(r,p,e);return}
   r.last=p
   if(r.art==='ruler'||r.art==='moveGrid')rulePoint(r,p,shift)
   else if(r.art==='object'){
     if(geo.distance(r.start,p)*view.zoom>1||r.object)r.object=objectTransform(r,p,shift)
   }else if(r.b.input==='pen'){
     if(geo.distance(p,r.points.at(-1))*view.zoom>.45&&r.points.length<32768)r.points.push(p)
   }else if(drawings.includes(r.art)){
     const shape=r.b.selectShape||(r.art==='focusLines'?'ellipse':'rectangle')
     r.points=figurePath(shape,r.b.geometry,r.start,p,r.bend,shift).points
   }else{
     r.last=figurePath('line',{},r.start,p,null,shift).points.at(-1)||p
     r.points=[r.start,r.last]
   }
 }
 function artPreview(r){
   if(r.art==='timeline'){stepCel(r.origin+r.offset);return}
   if(r.art==='lightTable'){previewLight(r);return}
   if(r.art==='moveTone'){if(r.updated)drawTone(onScreen,r.updated);else redraw();return}
   if(isVectorEdit(r.art)){vectorPreview(r);return}
   if(r.art==='moveGrid'){redrawRules(r.net);return}
   if(r.art==='ruler'){
     const q=makeRule(r.b,r.points,r.angle)
     if(q)rulerLine(prepareGuide(),q)
     return
   }
   if(r.art==='text'){
     const o=figurePath(r.b.text?.circular?'ellipse':'rectangle',{center:r.b.text?.circular},r.start,r.last,null,r.b.text?.circular)
     regionOutline(o.points,true);return
   }
   if(r.art==='object'){
     const g=prepareGuide()
     if(r.object){
       g.save();g.globalAlpha=.65;drawObject(g,r.object);g.restore()
     }
     objectGuide(r.object||r.hit.o,g);return
   }
   if(!drawings.includes(r.art)||r.b.input==='pen'){
     regionOutline(r.points,false)
     return
   }
   const o=makeObject(r.art,r.points,r.b,r.style,true,r.seed),g=prepareGuide()
   if(r.art==='frame')o.style={...o.style,paint:1}
   drawObject(g,o)
   if(o.stream){g.lineWidth=1/view.zoom;g.strokeStyle='#2786d8';g.stroke(pathFrom(r.points,true))}
 }
 function artEnd(r,e){
   if(frame)cancelAnimationFrame(frame)
   frame=0;record=null
   if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
   if(e?.type!=='pointerup'){
     if(r.art==='lightTable')drawLight()
     if(r.art==='timeline')timelineEnd(r,false)
   }
   if(e?.type==='pointerup'){
     const p=clientToCanvas(e.clientX,e.clientY)
     artPoint(r,p,e.shiftKey,e)
     if(r.art==='timeline'){timelineEnd(r,true);endGuide();controls();return}
     if(r.art==='lightTable'){
       const pivot=!r.updated&&r.b.light?.pivot
       if(r.updated||pivot||!light?.shown)saveLight(r.updated||(pivot?{...r.source,pivot:p}:r.source))
       else drawLight()
       endGuide();controls();return
     }
     if(r.art==='moveTone'){if(r.updated)saveTone(r.updated);endGuide();controls();return}
     if(isVectorEdit(r.art)){vectorEnd(r);endGuide();feedback();controls();return}
     if(r.art==='text'){beginType(r);return}
     if(r.art==='ruler'||r.art==='moveGrid'){
       finishRuler(r)
       if(!chain)endGuide()
       return
     }
     if(r.art==='object'){
       if(r.object)objectFocus=changedArt(r.hit,r.object,r.copy)
     }else if(r.art==='balloonTail')addTail(r)
     else if(r.art==='divideFrame')divideFrames(r)
     else if(r.points.length>=3&&geo.rect(r.points).w>.5&&geo.rect(r.points).h>.5){
       if(r.b.geometry?.rotateAfter&&r.b.input==='figure'){
         chain={rotation:r};artPreview(r);return
       }
       commitObject(makeObject(r.art,r.points,r.b,r.style,true,r.seed),r.b)
     }
   }
   endGuide();controls()
   if(r.art==='moveGrid')redrawRules()
   if(objectFocus)objectGuide()
 }

 function excludedLayer(l,opts={}){
   return opts.excludeLocked&&l.locked||opts.excludeDraft&&l.draft||opts.excludeTone&&l.tone||
     opts.excludeText&&l.objects?.some(o=>o.type==='text'||o.type==='balloon')
 }
 function layerAtPixel(x,y,options){
   x=Math.floor(x*scale);y=Math.floor(y*scale)
   if(x<0||y<0||x>=canvas.width||y>=canvas.height)return
   for(let i=layers.length-1;i>=0;i--){
     const item=layers[i]
     if(item.shown&&!excludedLayer(item,options)&&(item.bitmap.getContext('2d').getImageData(x,y,1,1).data[3]||
        item.frame&&maskAt(item.frame.mask)[y*canvas.width+x]))return item
   }
 }
 function redrawLayers(){
   canvas.style.opacity=active.shown?'':'0'
   const index=activeAt()
   for(const [dest,list] of [[below,layers.slice(0,index)],[above,layers.slice(index+1)]]){
     dest.hidden=!list.some(l=>l.shown)&&!(active.frame&&active.shown)
     if(dest.hidden)continue
     if(dest.width!==canvas.width||dest.height!==canvas.height){
       dest.width=canvas.width;dest.height=canvas.height
     }
     const ctx=dest.getContext('2d')
     ctx.clearRect(0,0,dest.width,dest.height)
     if(active.shown&&active.frame&&dest===above)ctx.drawImage(active.frame.front,0,0)
     for(const l of list)if(l.shown)composeLayer(ctx,l)
     if(active.shown&&active.frame&&dest===below)ctx.drawImage(active.frame.back,0,0)
   }
   if(layerBox.matches(':popover-open'))renderLayers()
   redrawRules();drawLight()
   updatePaperCursorMode()
 }
 function referenceImage(options={},toggle=false){
   const w=canvas.width,h=canvas.height
   // Hidden layers are absent even when every marked reference is hidden.
   // Without layer folders, selected-layer and folder modes both use the active layer.
   const single=!!options.multiple===!!toggle
   if(single&&active.shown&&!(active.vector&&options.vectorCenter))return layerCtx().getImageData(0,0,w,h)
   const useRefs=options.layers===1&&layers.some(l=>l.ref)
   const candidates=single||options.layers>=2?[active]:layers
   const refs=candidates.filter(l=>l.shown&&(single||(!useRefs||l.ref)&&
     (!options.excludeCurrent||l!==active)&&!excludedLayer(l,options)))
   if(refs.length===1&&!refs[0].frame&&!(refs[0].vector&&options.vectorCenter)&&options.excludePaper!==false)
     return refs[0].bitmap.getContext('2d').getImageData(0,0,w,h)
   const tmp=make(w,h),ctx=tmp.getContext('2d',{willReadFrequently:true})
   if(!single&&options.excludePaper===false){ctx.fillStyle=dark?'#26282e':'#efeee9';ctx.fillRect(0,0,w,h)}
   for(const layer of refs){
     if(options.vectorCenter&&layer.vector){
       ctx.save();ctx.scale(scale,scale);ctx.lineWidth=1.5/scale;ctx.lineCap=ctx.lineJoin='round'
       for(const o of layer.objects){ctx.strokeStyle=o.style.line;ctx.stroke(pathFrom(o.points,o.closed))}
       ctx.restore()
     }else composeLayer(ctx,layer)
   }
   return ctx.getImageData(0,0,w,h)
 }
 function renderLayers(){
   if(layerBox.contains($('tooltip')))document.body.appendChild($('tooltip'))
   let html=''
   for(let i=layers.length-1;i>=0;i--){
     const l=layers[i],type=l.tone?tr('pad.layer.type.tone'):l.vector?tr('pad.layer.type.vector'):l.frame?tr('pad.layer.type.frame'):toolName(l.objects?.[0]?.type)||''
     const name=type?tr('pad.layer.typedName',{type,id:l.id}):tr('pad.layer.defaultName',{id:l.id})
     html+='<div class="layerLine'+(active===l?' active':'')+'">'+
       btn(l.shown?'show':'hiddenEye',tr(l.shown?'pad.layer.hide':'pad.layer.show',{name}),'paintVisible'+i)+
       '<button type="button" class="layerPick" data-act="paintLayer'+i+'" aria-pressed="'+(active===l)+'" aria-label="'+esc(name)+'" data-tip="'+esc(name)+'" data-detail="'+esc(tr('pad.layer.pickDetail'))+'"><canvas width="132" height="56" aria-hidden="true"></canvas>'+icon(active===l?'check':'layers')+'</button>'+
       btn('pencil',tr(l.draft?'pad.layer.undraft':'pad.layer.draft',{name}),'paintDraft'+i,false,l.draft?'on':'')+
       btn('lock',tr(l.locked?'pad.layer.unlock':'pad.layer.lock',{name}),'paintLock'+i,false,l.locked?'on':'')+
       btn('reference',tr(l.ref?'pad.layer.unref':'pad.layer.ref',{name}),'paintReference'+i,false,l.ref?'on':'')+'</div>'
   }
   const cap=layers.length>=layerLimit
   layerBox.innerHTML=html+'<div class="tools layerRow">'+
     btn('layerNew',tr('pad.layer.addAbove'),'paintAddLayer',cap)+btn('layerBelow',tr('pad.layer.addBelow'),'paintUnderLayer',cap)+
     btn('vectorNew',tr('pad.layer.newVector'),'paintVectorLayer',cap)+
     btn('toneDots',tr('pad.area.newToneLayer'),'paintToneLayer',cap)+
     btn('copy',tr('pad.layer.duplicate'),'paintDuplicateLayer',cap)+btn('up',tr('pad.layer.moveUp'),'paintUpLayer',activeAt()===layers.length-1)+
     btn('down',tr('pad.layer.moveDown'),'paintDownLayer',activeAt()===0)+btn('trash',tr('pad.layer.delete'),'paintDropLayer',layers.length===1,'danger')+'</div>'
   layerBox.querySelectorAll('.layerLine').forEach((el,j)=>{
     const layer=layers[layers.length-1-j],c=el.querySelector('canvas')
     const s=Math.min(c.width/canvas.width,c.height/canvas.height),w=canvas.width*s,h=canvas.height*s
     const ctx=c.getContext('2d')
     ctx.translate((c.width-w)/2,(c.height-h)/2);ctx.scale(s,s);composeLayer(ctx,layer)
     el.firstElementChild.setAttribute('aria-pressed',String(layer.shown))
     el.querySelector('[data-act^="paintDraft"]').setAttribute('aria-pressed',String(!!layer.draft))
     el.querySelector('[data-act^="paintLock"]').setAttribute('aria-pressed',String(!!layer.locked))
     el.lastElementChild.setAttribute('aria-pressed',String(layer.ref))
   })
 }
 function placePopover(popover,anchor){
   const a=anchor.getBoundingClientRect(),b=popover.getBoundingClientRect()
   popover.style.left=clamp(a.left,6,innerWidth-b.width-6)+'px'
   popover.style.top=(a.bottom+b.height+8<innerHeight?a.bottom+5:Math.max(6,a.top-b.height-5))+'px'
 }
 // A quick mask borrows the ordinary drawing pipeline on an isolated top
 // layer. Its local history is discarded when alpha becomes one mask edit.
 let quick=null
 const quickAllowed=t=>!selecting(t)&&!isArtwork(t)&&!['selectLayer','moveLayer'].includes(t)
 function enterQuick(){
   if(quick)return
   if(optionBox.matches(':popover-open'))optionBox.hidePopover()
   if(layerBox.matches(':popover-open'))layerBox.hidePopover()
   active.ink=visibleInk
   const l=virtualLayer(-1)
   quick={layers,active,past,future,marquee,previousMask,launchAt,clip:layerClip}
   past=[];future=[];layerClip=null
   if(marquee){
     l.bitmap.getContext('2d').drawImage(alphaSurface(maskAt(marquee,sheet.width,sheet.height),sheet.width,sheet.height),0,0)
     l.ink=true
   }
   marquee=previousMask=launchAt=null;layers=[...layers,l]
   paper.classList.add('quickMask');setLayer(l);refreshEdges()
   if(!quickAllowed(tool())){
     const pen=by.get(lastPen)||S.nodes.find(n=>editable(n)&&n.toolType!=='eraser')
     if(pen)openGroup(pen.parent,pen.id)
     else{navOverride='brush';erase=eyedropMode=false}
   }
   canvas.focus({preventScroll:true});display()
 }
 function leaveQuick(accept){
   if(!quick)return
   const old=quick,w=sheet.width,h=sheet.height
   const result=accept?selectionFor(alphaOf(layerCtx(),true,w,h),w,h):null
   quick=null;paper.classList.remove('quickMask')
   layers=old.layers;past=old.past;future=old.future;layerClip=old.clip
   marquee=old.marquee;previousMask=old.previousMask;launchAt=old.launchAt
   setLayer(old.active)
   if(accept)replaceMask(result)
   refreshEdges();display()
 }
 function selectLayerAlpha(i,mode){
   const l=layers[i]
   if(!l)return
   const w=canvas.width,h=canvas.height,c=make(w,h),g=c.getContext('2d',{willReadFrequently:true})
   composeLayer(g,l);newMask(alphaOf(g),mode)
   layerBox.hidePopover();canvas.focus({preventScroll:true})
 }
 layerBox.addEventListener('click',e=>{
   const el=e.target.closest('.layerPick')
   if(!el||!e.ctrlKey&&!e.metaKey||quick)return
   e.preventDefault();e.stopPropagation()
   selectLayerAlpha(Number(el.dataset.act.at(-1)),e.altKey?e.shiftKey?3:2:e.shiftKey?1:0)
 })
 layerBox.addEventListener('toggle',()=>{
   if(layerBox.matches(':popover-open')){renderLayers();placePopover(layerBox,control('Layers'))}
 })
 function layerSnapshot(){
   active.ink=visibleInk
   return {stack:layers.map(l=>({l,shown:l.shown,ref:l.ref,draft:l.draft,locked:l.locked})),owner:active,selection:maskSnapshot()}
 }
 function insertArtwork(source,opacity=1){
   if(layers.length>=layerLimit){
     showHud(tr('pad.hud.layersFull'),paper.clientWidth/2,10,true)
     redraw();return null
   }
   const layer=virtualLayer(),g=layer.bitmap.getContext('2d')
   g.save();g.globalAlpha=clamp(opacity);g.drawImage(source,0,0);g.restore()
   if(marquee){
     const a=maskAt(),image=g.getImageData(0,0,canvas.width,canvas.height)
     for(let i=0;i<a.length;i++)image.data[i*4+3]*=a[i]/255
     g.putImageData(image,0,0)
   }
   layer.ink=true
   rememberState(layerSnapshot())
   layers.splice(activeAt()+1,0,layer)
   setLayer(layer)
   return layer
 }
 function layerAction(act){
   const i=Number(act.at(-1)),pos=activeAt()
   if(/^paintLayer\d$/.test(act)){
     if(layers[i])setLayer(layers[i])
     layerBox.hidePopover();canvas.focus({preventScroll:true});return
   }
   let next=active
   if(/^paint(Visible|Reference|Draft|Lock)\d$/.test(act)){
     if(!layers[i])return
     rememberState(layerSnapshot())
     const key={paintVisible:'shown',paintReference:'ref',paintDraft:'draft',paintLock:'locked'}[act.slice(0,-1)]
     layers[i][key]=!layers[i][key]
   }else if(['paintAddLayer','paintUnderLayer','paintDuplicateLayer','paintVectorLayer'].includes(act)){
     if(layers.length>=layerLimit)return
     rememberState(layerSnapshot())
     next=virtualLayer()
     if(act==='paintVectorLayer'){next.vector=true;next.objects=[]}
     if(act==='paintDuplicateLayer'){
       next.bitmap.getContext('2d').drawImage(sheet,0,0);next.ink=visibleInk
       next.objects=active.objects;next.frame=active.frame;next.vector=active.vector;next.tone=active.tone;next.draft=active.draft
     }
     layers.splice(pos+(act==='paintUnderLayer'?0:1),0,next)
   }else if(act==='paintDropLayer'){
     if(layers.length===1)return
     rememberState(layerSnapshot());layers.splice(pos,1);next=layers[Math.min(pos,layers.length-1)]
   }else if(act==='paintUpLayer'||act==='paintDownLayer'){
     const to=pos+(act==='paintUpLayer'?1:-1)
     if(to<0||to>=layers.length)return
     rememberState(layerSnapshot());layers.splice(pos,1);layers.splice(to,0,active)
   }else return
   setLayer(next)
   if(layerBox.matches(':popover-open')){
     placePopover(layerBox,control('Layers'))
     layerBox.querySelector('[data-act="'+act+'"]:enabled')?.focus({preventScroll:true})
   }
 }

 const viewTools=['zoom','hand','rotate']
 const figures=['line','curve','rectangle','ellipse','polygon']
 const effects=['gradient','liquify','clone','moveLayer','selectLayer',...figures,...areaTools,...multipoint,...artTools]
 const warpName=i=>tr('pad.warp.'+i)
 const tool=()=>navOverride||(eyedropMode?'eyedropper':erase?'eraser':brush.toolType||'brush')
 const hasSize=()=>!viewTools.includes(tool())&&!['gradient','eyedropper'].includes(tool())&&!noDiameter(tool())&&(!brush.pixel||erase)
 let movingSelection=false
 const control=act=>panel.querySelector('[data-act="paint'+act+'"]')
 const popControl=act=>pop.querySelector('[data-act="paint'+act+'"]')
 const pressed=(el,v)=>{if(el){el.classList.toggle('on',v);el.setAttribute('aria-pressed',String(v))}}
 function label(el,text){if(el){el.dataset.tip=text;el.setAttribute('aria-label',text)}}
 const trigger=()=>btn('pad',tr('pad.trigger'),'paint',false,panel.hidden?'':'on')
 let studio=null
 const current=()=>studio?.node||by?.get(focusId)
 const key=()=>[S?.preview,current()?.id].join('/')
 const full=()=>panel.classList.contains('expanded')
 const mixActive=()=>!brush.eraser&&!erase&&!transparentInk&&!viewTools.includes(tool())&&!effects.includes(tool())&&tool()!=='eyedropper'&&(mixOverride!==null?mixOverride:!!brush.mix)
 const viewChanged=()=>Math.abs(view.angle)>.00001||Math.abs(view.zoom-1)>.0001||Math.abs(view.x)>.01||Math.abs(view.y)>.01
 const paperRgb=()=>dark?[38,40,46]:[239,238,233]
 function sampleDevice(r,e,x,y){
   if(e.release)return
   // A missing tilt channel (notably a mouse) must not suppress the stroke.
   if(r.pen&&e.twist!=null)r.twist=e.twist*Math.PI/180
   if(r.pen&&(e.tiltX||e.tiltY||r.tilt!=null)){
     const ax=Math.tan((e.tiltX||0)*Math.PI/180),ay=Math.tan((e.tiltY||0)*Math.PI/180)
     r.tilt=clamp(Math.atan(Math.hypot(ax,ay))*2/Math.PI)
     r.azimuth=Math.atan2(ay,ax)
   }
   const prev=r.motion,now=e.timeStamp
   if(prev&&now>prev.time){
     const instant=Math.hypot(x-prev.x,y-prev.y)*1000/Math.max(1,now-prev.time)
     const gain=r.b.correctVelocity===false?1:1-Math.exp(-(now-prev.time)/24)
     r.speed=(r.speed||0)*(1-gain)+instant*gain
   }
   if(!prev||now>prev.time)r.motion={x,y,time:now}
 }
 function influence(r,name,p){
   const extra=r.b.dynamics?.[name]
   let value=response(r.b.pressure?.[name],p)
   const floor=r.b.taper?.floors[name]
   if(floor!=null&&r.edge!=null)value*=r.b.taper.mode===2?Math.max(floor,r.edge):floor+(1-floor)*r.edge
   if(!extra)return value
   if(extra.tilt&&r.tilt!=null){
     const {points,amount}=extra.tilt
     value*=1-amount*(1-response(points,r.tilt))
   }
   if(extra.velocity){
     const {points,minimum,speed}=extra.velocity
     // Use a continuous bounded input. Hard clipping a fast sample to 1
     // wipes out all subsequent dabs on a descending zero-minimum graph.
     const velocity=r.speed||0
     value*=minimum+(1-minimum)*response(points,velocity/(velocity+speed*3))
   }
   if(extra.random!=null)value*=extra.random+(1-extra.random)*(r.random||Math.random)()
   return clamp(value,extra.random<0?-1:0,1)
 }
 function response(points,p){
   if(!points?.length)return 1
   if(p<=points[0][0])return points[0][1]
   for(let i=1;i<points.length;i++){
     const [x,y]=points[i],[x0,y0]=points[i-1]
     if(p<=x)return x>x0?y0+(y-y0)*(p-x0)/(x-x0):y
   }
   return points.at(-1)[1]
 }
 function applyView(){
   if(!viewChanged()){
     stage.style.transform=''
   }else{
     stage.style.transform=`translate(${view.x}px,${view.y}px) rotate(${view.angle}rad) scale(${view.zoom})`
   }
   const vr=control('ViewReset')
   if(vr)vr.hidden=!viewChanged()
   updateCloneMarker()
   redrawRules()
   positionLauncher()
   if(deform)previewTransform()
 }
 function resetView(){view={x:0,y:0,zoom:1,angle:0};applyView()}
 function sheetPoint(x,y){
   const co=Math.cos(view.angle),sn=Math.sin(view.angle)
   x-=view.x;y-=view.y
   return {x:(x*co+y*sn)/view.zoom,y:(y*co-x*sn)/view.zoom}
 }
 function rotateView(angle){
   const cx=paper.clientWidth/2,cy=paper.clientHeight/2,center=sheetPoint(cx,cy)
   const co=Math.cos(angle)*view.zoom,sn=Math.sin(angle)*view.zoom
   view.angle=Math.atan2(Math.sin(angle),Math.cos(angle))
   view.x=cx-center.x*co+center.y*sn;view.y=cy-center.x*sn-center.y*co
   applyView()
 }
 function setZoom(nextZoom,anchorX,anchorY){
   const z=clamp(nextZoom,.5,6)
   const px=(anchorX-view.x)/view.zoom,py=(anchorY-view.y)/view.zoom
   view.zoom=z
   view.x=anchorX-px*z;view.y=anchorY-py*z
   applyView()
 }
 function clientToCanvas(clientX,clientY){
   const box=paper.getBoundingClientRect()
   return sheetPoint(clientX-box.left,clientY-box.top)
 }
 function updateCloneMarker(at){
   const marker=$('cloneMarker')
   if(marker.toggleAttribute('hidden',panel.hidden||tool()!=='clone'||!clonePoint))return
   const delta=record?.clone||cloneOffset
   const p=at&&delta?{x:at.x+delta.x,y:at.y+delta.y}:clonePoint
   const co=Math.cos(view.angle)*view.zoom,sn=Math.sin(view.angle)*view.zoom
   marker.style.left=(view.x+p.x*co-p.y*sn)+'px'
   marker.style.top=(view.y+p.x*sn+p.y*co)+'px'
 }
 function showHud(text,x,y,autoHide=false){
   clearTimeout(hudTimer)
   hud.textContent=text
   hud.style.left=clamp(x,34,Math.max(34,paper.clientWidth-34))+'px'
   hud.style.top=clamp(y,8,Math.max(8,paper.clientHeight-32))+'px'
   hud.hidden=false
   if(autoHide)hudTimer=setTimeout(()=>{hud.hidden=true},750)
 }
 function hideHud(){clearTimeout(hudTimer);hud.hidden=true}
 function updatePaperCursorMode(){
   const dragging=!!gesture
   const t=tool()
   const sizing=gesture?.kind==='size'||(hasSize()&&ctrlDown&&altDown&&!spaceDown)
   const zooming=gesture?.kind==='zoom'||(spaceDown&&(ctrlDown||altDown))||t==='zoom'
   const panning=gesture?.kind==='pan'||(spaceDown&&!ctrlDown&&!altDown)||(!spaceDown&&((t==='hand'&&!altDown)||(t==='rotate'&&altDown)))
   const picking=gesture?.kind==='pick'||(!sizing&&!zooming&&!panning&&(t==='eyedropper'||(altDown&&!ctrlDown&&!selecting(t)&&!isPath(t)&&!['clone','liquify','hand','moveLayer','object','selectLayer','timeline','lightTable','vector'].includes(t))))
   paper.classList.toggle('moving',['lightTable','moveTone','timeline'].includes(t)||t==='moveLayer'||t==='object'||selecting(t)&&ctrlDown)
   paper.classList.toggle('blocked',(!active.shown||active.locked)&&!selecting(t)&&!viewTools.includes(t)&&!['eyedropper','selectLayer','lightTable','timeline','object'].includes(t))
   paper.classList.toggle('sizing',sizing)
   paper.classList.toggle('zooming',zooming)
   paper.classList.toggle('zoomOut',zooming&&((brush.zoomExpand===false)!==altDown))
   paper.classList.toggle('rotating',gesture?.kind==='rotate'||!panning&&(t==='rotate'||t==='hand'))
   paper.classList.toggle('panning',panning)
   paper.classList.toggle('picking',picking)
   paper.classList.toggle('typing',t==='text')
   paper.classList.toggle('dragging',dragging)
   updateCloneMarker()
 }
 function renderSwatchIcon(){
   const btnEl=control('Swatch')
   if(!btnEl)return
   for(const [name,hex] of [['MainInk',fgColor],['SubInk',bgColor]]){
     const swatch=popControl(name)
     if(!swatch)continue
     swatch.querySelector('rect').setAttribute('fill',hex)
     pressed(swatch,editingSub===(name==='SubInk'))
   }
   const fg=transparentInk?'url(#padTransCheck)':fgColor
   btnEl.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+
    '<defs><pattern id="padTransCheck" width="4" height="4" patternUnits="userSpaceOnUse">'+
    '<rect width="4" height="4" fill="#d6d9df"/><rect width="2" height="2" fill="#8f949e"/>'+
    '<rect x="2" y="2" width="2" height="2" fill="#8f949e"/></pattern></defs>'+
    '<rect x="9.5" y="9.5" width="11" height="11" rx="2.5" fill="'+bgColor+'" stroke="#18191b" stroke-width="1.3"/>'+
    '<rect x="9.5" y="9.5" width="11" height="11" rx="2.5" fill="none" stroke="#9aa0aa" stroke-width=".8"/>'+
    '<rect x="3.5" y="3.5" width="12" height="12" rx="2.5" fill="'+fg+'" stroke="#18191b" stroke-width="1.4"/>'+
    '<rect x="3.5" y="3.5" width="12" height="12" rx="2.5" fill="none" stroke="'+(transparentInk?'#b7d5ff':'#f2f4f8')+'" stroke-width=".9"/></svg>'
 }
 function setFg(hex,keepHsv=false){
   if(!/^#[a-f0-9]{6}$/i.test(hex))return
   fgColor=hex.toLowerCase()
   $('paintColor').value=fgColor
   syncPicker(keepHsv)
   studio?.onColorChange?.()
 }
 function syncPicker(keepHsv=false){
   const color=editingSub?bgColor:fgColor
   if(!keepHsv)hsv=rgbToHsv(...hexToRgb(color))
   if(document.activeElement!==hexInput)hexInput.value=color.toUpperCase()
   renderSwatchIcon();drawPicker()
 }
 function editSwatch(sub){
   editingSub=sub
   hexInput.setAttribute('aria-label',tr(sub?'pad.hex.sub':'pad.hex.main'))
   syncPicker()
 }
 function setPickerColor(hex,keepHsv=false){
   if(!editingSub)return setFg(hex,keepHsv)
   bgColor=hex.toLowerCase()
   syncPicker(keepHsv)
   studio?.onColorChange?.()
 }
 function swapColors(){
   const tmp=fgColor;fgColor=bgColor;bgColor=tmp
   transparentInk=false;erase=false
   setFg(fgColor);display()
 }
 function drawHueBar(){
   const g=hueCanvas.getContext('2d'),w=hueCanvas.width,h=hueCanvas.height
   const grad=g.createLinearGradient(0,0,w,0)
   for(let i=0;i<=6;i++)grad.addColorStop(i/6,`hsl(${i*60},100%,50%)`)
   g.fillStyle=grad;g.fillRect(0,0,w,h)
 }
 function drawPicker(){
   const g=svCanvas.getContext('2d'),w=svCanvas.width,h=svCanvas.height
   const [hr,hg,hb]=hsvToRgb(hsv[0],1,1)
   g.fillStyle=`rgb(${hr},${hg},${hb})`;g.fillRect(0,0,w,h)
   const white=g.createLinearGradient(0,0,w,0)
   white.addColorStop(0,'#fff');white.addColorStop(1,'#ffffff00')
   g.fillStyle=white;g.fillRect(0,0,w,h)
   const black=g.createLinearGradient(0,0,0,h)
   black.addColorStop(0,'#00000000');black.addColorStop(1,'#000')
   g.fillStyle=black;g.fillRect(0,0,w,h)
   svPin.style.left=(hsv[1]*100)+'%'
   svPin.style.top=((1-hsv[2])*100)+'%'
   huePin.style.left=clamp(hsv[0]/360*hueCanvas.width,3,hueCanvas.width-3)+'px'
 }
 function positionPopover(){
   const anchor=control('Swatch')
   if(!anchor)return
   const a=anchor.getBoundingClientRect(),w=214,h=214
   const left=clamp(a.left,8,Math.max(8,innerWidth-w-8))
   const top=a.bottom+h+10>innerHeight?Math.max(8,a.top-h-6):a.bottom+6
   pop.style.left=left+'px';pop.style.top=top+'px'
 }
 function toggleColorPop(){
   if(!pop.showPopover)return $('paintColor').click()
   if(pop.matches(':popover-open'))pop.hidePopover()
   else pop.showPopover()
 }
 const resetDiameter=()=>studio?.resetSize??brush.size
 const freeDiameter=()=>!!studio||['brush','watercolor','blend','blur','smudge','eraser'].includes(brush.toolType)
 function drawingSize(b=brush){
   const slider=Number($('paintSize').value)
   return slider/(b.fixedViewSize?view.zoom:1)
 }
 function editSize(size,done=false){
   sizes(size)
   studio?.onSize?.(Number($('paintSize').value),done)
 }
 function stepSize(up){
   const current=Number($('paintSize').value)
   // Default CSP pixel stops. A typed size between stops goes to its neighbour.
   const stops=[.1,.2,.3,.4,.5,.6,.7,.8,.9,1,1.5,2,2.5,3,3.5,4,5,6,7,8,10,12,15,17,20,
     25,30,40,50,60,70,80,100,120,150,170,200,250,300,400,500,600,700,800,1000,1200,
     1500,1700,2000,2500,3000,4000,5000,6000,7000,8000,10000]
   const value=up?stops.find(n=>n>current):stops.findLast(n=>n<current)
   if(value!=null)editSize(value,true)
 }
 function sizes(size){
   const slider=$('paintSize')
   slider.max=freeDiameter()?Math.max(300,Math.ceil(brush.size),Math.ceil(resetDiameter()),Math.min(10000,Math.ceil(size))):300
   slider.min=freeDiameter() ? .1 : .5
   const rounded=brush.pixel&&!erase?1:Math.round(clamp(size,+slider.min,+slider.max)*10)/10
   slider.value=rounded
   $('paintSizeValue').textContent=slider.value+' px'
   slider.setAttribute('aria-valuetext',tr('pad.sizeValueText',{value:slider.value}))
   control('Reset').disabled=Math.abs(slider.value-clamp(resetDiameter(),+slider.min,+slider.max))<.06
 }
 function feedback(p=0){
   const mouse=device==='mouse'
   $('paintPressure').value=mouse?0:p
   $('paintPercent').textContent=mouse?tr('pad.mouse'):Math.round(p*100)+'%'
 }
 const optionBox=$('toolOptions')
 const warpIcons=['push','grow','pinch','pushLeft','pushRight','clockwise','counterClockwise']
 const shapeName=i=>tr('pad.gradShape.'+i),repeatName=i=>tr('pad.gradRepeat.'+i)
 let warpStrength=.7,warpHardness=.5,aligned=true,warpAA=true,warpLimit=false
 let gradCenter=false,gradDither=false,gradSnap=false,gradLayer=false
 function areaOptions(t){
   const activeFlag=(i,h,k,v,off=false)=>btn(i,h,'paintOpt'+k,off,v?'on':'')
   const row=html=>'<div class="areaMode">'+html+'</div>'
   const range=(id,name,value,min,max,step=1,suffix='')=>
     '<label>'+esc(name)+'<input type="range" data-tune="'+id+'" aria-label="'+esc(name)+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+value+'"><output class="param" data-suffix="'+suffix+'">'+Number(value.toFixed(1))+suffix+'</output></label>'
   let html=''
   if(selecting(t)){
     html+=row(modeIcons.map((ic,i)=>activeFlag(ic,selModeName(i),'Mode'+i,selectionMode===i)).join('')+
        sep+activeFlag('transform',tr('pad.opt.linkImage'),'Link',linkImage)+
        '<span class="spacer"></span>'+btn('selDrop',tr('pad.area.deselect'),'paintDeselect',!marquee)+
        btn('restore',tr('pad.area.reselect'),'paintReselect',!previousMask))
   }
   if(t==='moveLayer'){
     html+=row(activeFlag('copy',tr('pad.opt.keepOriginal'),'Keep',layerMovesCopy)+
       activeFlag('target',tr('pad.opt.clickLayer'),'Clicked',!!brush.move?.clicked)+
       activeFlag('marquee',tr('pad.opt.selectionOnly'),'SelectionOnly',movingSelection, !marquee))
   }
   const byClick=t==='selectLayer',dust=['dustSelect','dustPen','removeDust'].includes(t)
   if(byClick||dust||buckets.includes(t)||['encloseFill','fillPen','shrinkSelect'].includes(t)){
     const ref=byClick?brush.pickLayer||{}:tempRef,off=!byClick&&!ref.multiple
     const skip=(icon,key)=>activeFlag(icon,tr('pad.opt.skip',{target:tr('pad.opt.skipTarget.'+key)}),'Skip'+key,ref['exclude'+key],off)
     html+=row((byClick?'':activeFlag('layers',tr('pad.opt.refMultiple'),'Multiple',ref.multiple)+
       activeFlag('reference',tr('pad.opt.refMarked'),'Refs',ref.layers===1,off)+sep+
       activeFlag('hiddenEye',tr('pad.opt.excludeCurrent'),'Exclude',ref.excludeCurrent,off))+
       skip('pencil','Draft')+skip('type','Text')+skip('lock','Locked')+
       (byClick?skip('toneDots','Tone'):skip('contrast','Paper')))
   }
   if(buckets.includes(t)||['encloseFill','fillPen','shrinkSelect'].includes(t)){
     html+=row((buckets.includes(t)?activeFlag('connected',tr('pad.opt.connected'),'Connected',tempFill.connected):'')+
       activeFlag('gap',tr('pad.opt.closeGap'),'Close',tempFill.close)+activeFlag('narrow',tr('pad.opt.narrow'),'Narrow',tempFill.narrow,!tempFill.close)+
       activeFlag('selExpand',tr('pad.opt.expand'),'Expand',tempFill.expand)+activeFlag('softEdge',tr('pad.opt.antiAlias'),'Smooth',tempFill.antiAlias)+
       (!buckets.includes(t)?activeFlag('marquee',tr('pad.opt.borderFrame'),'Border',tempFill.frame):'')+
       (layers.some(l=>l.vector)?activeFlag('nodePath',tr('pad.opt.vectorCenter'),'VectorCenter',tempRef.vectorCenter):''))
     html+=range('margin',tr('pad.opt.colorMargin'),tempFill.margin,0,100,.1)
     if(tempFill.close)html+=range('gap',tr('pad.opt.closeGap'),tempFill.gap,0,Math.max(50,tempFill.gap),.5,' px')
     if(tempFill.expand){
       html+=range('amount',tr('pad.opt.expand'),tempFill.amount,Math.min(-40,tempFill.amount),Math.max(40,tempFill.amount),.5,' px')
       html+=row(['marquee','selEllipse','contrast'].map((ic,i)=>
         activeFlag(ic,tr('pad.opt.scale.'+i),'Scale'+i,tempFill.scaling===i)).join(''))
     }
     if(!buckets.includes(t)){
       const targets=Array.from({length:10},(_,i)=>tr('pad.opt.target.'+i))
       html+='<label>'+esc(tr('pad.opt.targetColor'))+'<select data-tune="target" aria-label="'+esc(tr('pad.opt.targetColor'))+'">'+targets.map((v,i)=>
         '<option value="'+i+'"'+(i===tempFill.target?' selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>'
     }
     if(t==='contourFill'){
       for(const key of ['black','clear']){
         const name=tr('pad.opt.contour.'+key)
         html+='<label>'+esc(name)+'<select data-tune="'+key+'" aria-label="'+esc(tr('pad.opt.contour.aria',{name}))+'">'+
           [0,1,2].map(i=>'<option value="'+i+'"'+(tempContour[key]===i?' selected':'')+'>'+esc(tr('pad.opt.contourMode.'+i))+'</option>').join('')+'</select></label>'
       }
     }
   }
   if(['dustSelect','dustPen','removeDust'].includes(t)){
     html+=range('dust',tr('pad.opt.dustSize'),tempDust.size,1,Math.max(50,tempDust.size),1,' px')
     const dustKeys=t==='dustSelect'?[0,1,2].map(i=>'pad.opt.dustSelect.'+i):[0,1,2,3].map(i=>'pad.opt.dustRemove.'+i)
     html+='<label>'+esc(tr('pad.opt.dustMode'))+'<select data-tune="dustMode" aria-label="'+esc(tr('pad.opt.dustMode'))+'">'+dustKeys.map((k,i)=>
       '<option value="'+i+'"'+(i===tempDust.mode?' selected':'')+'>'+esc(tr(k))+'</option>').join('')+'</select></label>'
   }
   if(['lassoSelect','lassoFill','magneticSelect','encloseFill','shrinkSelect'].includes(t)){
     html+=row(activeFlag('magnet',tr('pad.opt.magnet'),'Magnet',tempLasso.magnet)+
       activeFlag('nodePath',tr('pad.opt.multiPath'),'MultiPath',tempLasso.multiple)+
       activeFlag('softEdge',tr('pad.opt.outlineAA'),'AA',areaAA))
     if(tempLasso.magnet)html+=range('snap',tr('pad.opt.snapRadius'),tempLasso.radius,1,Math.max(200,tempLasso.radius),1,' px')
   }else if(['selection','polySelect','selectionPen','selectionEraser'].includes(t)){
     html+=row(activeFlag('softEdge',tr('pad.opt.antiAlias'),'AA',areaAA)+
       (t==='selection'?activeFlag('target',tr('pad.opt.fromCenter'),'Center',!!brush.geometry?.center)+
         activeFlag('refresh',tr('pad.opt.rotateAfter'),'Rotate',!!brush.geometry?.rotateAfter):''))
   }
   if(multipoint.includes(t)){
     html+=row(activeFlag('nodePath',tr('pad.opt.closeLine'),'Closed',!!brush.poly?.close)+
       activeFlag('lock',tr('pad.opt.lockAngle'),'Angle',!!brush.geometry?.lockAngle))
   }
   if(t==='vector'){
     const v=brush.vector||{}
     const choices=(key,name,items,value)=>'<label>'+esc(name)+'<select data-tune="'+key+'" aria-label="'+esc(name)+'">'+
       items.map((s,i)=>'<option value="'+i+'"'+(i===value?' selected':'')+'>'+esc(s)+'</option>').join('')+'</select></label>'
     html+=row(btn('vectorNew',tr('pad.layer.newVector'),'paintVectorLayer',layers.length>=layerLimit)+
       (['width','simplify'].includes(v.mode)?activeFlag('nodePath',tr('pad.opt.wholeLine'),'WholeLine',v.whole):'')+
       (v.mode==='connect'?activeFlag('layers',tr('pad.opt.connectDifferent'),'ConnectDifferent',v.different):'')+
       (v.mode==='width'?activeFlag('lock',tr('pad.opt.vectorKeep'),'VectorKeep',v.keep):''))
     if(v.mode==='control')html+=choices('nodeMode',tr('pad.opt.nodeMode'),Array.from({length:7},(_,i)=>tr('pad.opt.nodeAction.'+i)),v.point??1)
     else if(v.mode==='width'){
       const index=v.widthMode??0
       html+=choices('lineMode',tr('pad.opt.lineMode'),Array.from({length:5},(_,i)=>tr('pad.opt.widthAction.'+i)),index)
       html+=range('widthValue',tr('pad.opt.widthAmount'),v.widths[index],index===2?1:0,index===3?1:index===2?10:100,.1,[2,3].includes(index)?'':' px')
     }else if(v.mode==='pinch')html+=range('pinchRange',tr('pad.opt.pinchRange'),v.radius,1,Math.max(300,v.radius),1,' px')+range('pinchPower',tr('pad.opt.pinchPower'),v.strength,1,20)
     else if(v.mode==='simplify')html+=range('lineTolerance',tr('pad.opt.simplifyLevel'),v.tolerance,0,20)
     else if(v.mode==='connect')html+=range('lineLink',tr('pad.opt.connectStrength'),v.link,0,20)
   }else if(t==='ruler'){
     const s=brush.ruler||{}
     html+=row(activeFlag('layers',tr('pad.opt.ruleLocal'),'RuleLocal',s.local)+
       activeFlag('ruleMark',tr('pad.opt.snapRule'),'SnapRule',snapSimple)+
       activeFlag('symLine',tr('pad.opt.snapSpecial'),'SnapSpecial',snapSpecial)+sep+
       btn('trash',tr('pad.opt.dropRule'),'paintDropRule',!activeRules().length,'danger'))
     if(s.kind==='symmetry'){
       html+=row(activeFlag('symLine',tr('pad.opt.reflect'),'Reflect',s.reflect,s.number%2!==0))
       html+=range('rays',tr('pad.opt.rays'),s.number,2,16)
     }
     const special=['parallel','parallelCurve','multipleCurve','radial','radialCurve','concentric']
     if(special.includes(s.kind)){
       html+='<label>'+esc(tr('pad.opt.ruleType'))+'<select data-tune="ruleKind" aria-label="'+esc(tr('pad.opt.ruleTypeAria'))+'">'+special.map(v=>
         '<option value="'+v+'"'+(v===s.kind?' selected':'')+'>'+esc(ruleModeName(v))+'</option>').join('')+'</select></label>'
     }
     if(s.kind==='concentric')html+=row(activeFlag('refresh',tr('pad.opt.rotateAfter'),'RuleRotate',s.rotate))
   }else if(t==='lightTable'){
     const s=brush.light||{},none=!light
     html+=row(btn('lightSheet',tr('pad.opt.registerLight'),'paintRegisterLight',!visibleInk&&!active.frame)+
       btn('prevCel',tr('pad.opt.prevLight'),'paintPrevLight',celIndex()===0)+sep+
       activeFlag('transform',tr('pad.opt.lightMove'),'LightMove',!s.rotate)+activeFlag('clockwise',tr('pad.opt.lightRotate'),'LightRotate',s.rotate)+
       activeFlag('target',tr('pad.opt.lightPivot'),'LightPivot',s.pivot)+
       '<span class="spacer"></span>'+btn('trash',tr('pad.opt.dropLight'),'paintDropLight',none,'danger'))
     if(light){
       html+=row(btn('restore',tr('pad.opt.resetLight'),'paintResetLight')+
         btn('symLine',tr('pad.opt.flipLightX'),'paintFlipLight')+btn('flipVertical',tr('pad.opt.flipLightY'),'paintFlipYLight'))
       html+=range('lightAlpha',tr('pad.opt.opacity'),100*light.opacity,0,100,1,'%')+range('lightScale',tr('pad.opt.scale'),100*light.zoom,10,800,1,'%')
     }
     html+='<label>'+esc(tr('pad.opt.lightTouch'))+'<select data-tune="lightTouch" aria-label="'+esc(tr('pad.opt.lightTouch'))+'">'+
       [0,1,2].map(i=>'<option value="'+i+'"'+(i===(s.touch??2)?' selected':'')+'>'+esc(tr('pad.opt.lightTouch.'+i))+'</option>').join('')+'</select></label>'
   }else if(t==='timeline'){
     const s=brush.timeline||{},full=cels.length>=celLimit
     html+=row(btn('layerNew',tr('pad.opt.addCel'),'paintAddCel',full)+btn('copy',tr('pad.opt.copyCel'),'paintCopyCel',full)+
       '<output class="frameCount" aria-label="'+esc(tr('pad.frames.countAria'))+'">'+celCount()+'</output>'+
       btn('trash',tr('pad.opt.dropCel'),'paintDropCel',cels.length<=1,'danger'))
     html+=row(activeFlag('prevCel',tr('pad.opt.celBack'),'CelBack',s.forward===false)+
       activeFlag('nextCel',tr('pad.opt.celForward'),'CelForward',s.forward!==false)+sep+
       activeFlag('flipType',tr('pad.opt.celReverse'),'CelReverse',s.rightNext===false))
   }else if(t==='moveTone'){
     const s=active.tone||toneDefaults
     html+=row(btn('toneDots',tr('pad.area.newToneLayer'),'paintToneLayer',layers.length>=layerLimit)+
       btn('restore',tr('pad.opt.resetTone'),'paintToneReset',active.locked||!active.shown||!active.tone||!(s.x||s.y)))
     html+='<label>'+esc(tr('pad.opt.tonePattern'))+'<select data-tune="tonePattern" aria-label="'+esc(tr('pad.opt.tonePattern'))+'">'+
       [0,1,2].map(i=>'<option value="'+i+'"'+(i===s.pattern?' selected':'')+'>'+esc(tr('pad.opt.toneShape.'+i))+'</option>').join('')+'</select></label>'
     html+=range('toneDensity',tr('pad.opt.toneDensity'),s.density,1,99,1,'%')+range('toneStep',tr('pad.opt.toneStep'),s.step,3,48,1,' px')+
       range('toneAngle',tr('pad.opt.angle'),s.angle,-180,180,1,'°')
   }else if(t==='moveGrid'){
     html+=row(activeFlag('net',tr('pad.opt.snapGrid'),'SnapGrid',snapGrid)+btn('trash',tr('pad.opt.dropGrid'),'paintDropGrid',!grid,'danger'))
     html+=range('gridStep',tr('pad.opt.gridStep'),grid?.step||32,4,200,1,' px')
   }else if(t==='text'){
     const s=brush.text||{}
     html+=row(activeFlag('selEllipse',tr('pad.opt.circularText'),'Circular',s.circular)+activeFlag('arrowType',tr('pad.opt.verticalText'),'Vertical',s.vertical,s.circular)+
       activeFlag('boldType',tr('pad.opt.bold'),'Bold',s.bold)+activeFlag('italicType',tr('pad.opt.italic'),'Italic',s.italic)+sep+
       activeFlag('flipType',tr('pad.opt.reverseOrder'),'TypeReverse',s.reverse,!s.circular)+activeFlag('wrapType',tr('pad.opt.wrapInBox'),'Wrap',s.wrap,s.circular))
     if(s.circular)html+=range('typeRadius',tr('pad.opt.radius'),s.radius??100,4,Math.max(512,s.radius||0),1,' px')
   }else if(drawings.includes(t)){
     const s=brush.stream
     let flags=brush.input==='figure'?activeFlag('target',tr('pad.opt.fromCenter'),'Center',!!brush.geometry?.center)+
       activeFlag('refresh',tr('pad.opt.rotateAfter'),'Rotate',!!brush.geometry?.rotateAfter):''
     if(brush.input==='path')flags+=activeFlag('lock',tr('pad.opt.lockAngle'),'Angle',!!brush.geometry?.lockAngle)
     if(s)flags+=activeFlag('expand',tr('pad.opt.extendEdge'),'Extend',s.extend)+
       activeFlag('layers',tr('pad.opt.appendStream'),'Append',s.layer===2)
     if(t==='balloon')flags+=activeFlag('layers',tr('pad.opt.appendBalloon'),'BalloonAdd',brush.balloon?.add!==false)
     if(t==='frame')flags+=activeFlag('layers',tr('pad.opt.appendFrame'),'FrameAdd',!!brush.frame?.add)+
        activeFlag('nodePath',tr('pad.opt.drawBorder'),'FrameStroke',brush.frame?.stroke!==false)+activeFlag('bucket',tr('pad.opt.whiteBack'),'FrameFill',brush.frame?.fill!==false)
     if(flags)html+=row(flags)
     if(t==='balloon')html+=range('balloonOpacity',tr('pad.opt.innerOpacity'),100*(brush.balloon?.opacity??1),0,100,1,'%')
     if(s){
       if(t==='speedLines')html+=range('angle',tr('pad.opt.direction'),s.angle??0,-180,180,1,'°')
       html+=s.angular?range('degrees',tr('pad.opt.degreeInterval'),s.degrees??2,.1,90,.1,'°'):
         range('interval',tr('pad.opt.lineInterval'),s.interval??10,.5,Math.max(100,s.interval||0),.5,' px')
       html+=range('start',tr('pad.opt.startOffset'),s.start??0,0,Math.max(300,s.start||0),1,' px')
       if(!s.extend)html+=range('length',tr('pad.opt.length'),s.length??500,1,Math.max(1200,s.length||0),1,' px')
     }
   }else if(t==='balloonTail'){
     html+=row(activeFlag('selEllipse',tr('pad.opt.roundTail'),'Bubble',!!brush.tail?.round))
     html+=range('tailWidth',tr('pad.opt.tailWidth'),brush.tail?.width??20,1,200,1,' px')
   }else if(t==='divideFrame'){
     html+=row(activeFlag('layers',tr('pad.opt.separateLayers'),'Separate',brush.divider?.separate!==false))
     html+=range('gapX',tr('pad.opt.gapX'),brush.divider?.gapX??8,0,100,1,' px')+range('gapY',tr('pad.opt.gapY'),brush.divider?.gapY??15,0,100,1,' px')
   }
   if(['fill','autoSelect'].includes(t)&&specialRule()?.kind==='symmetry')
     html+=row(activeFlag('symLine',tr('pad.opt.snapSymmetry'),'SnapFill',brush.snapSymmetry))
   if(selecting(t)){
     html+=row(activeFlag('marquee',tr('pad.opt.cornerSharp'),'CornerSharp',opCorner===0)+activeFlag('selEllipse',tr('pad.opt.cornerRound'),'CornerRound',opCorner===1)+
       btn('selExpand',tr('pad.area.expand'),'paintExpandMask',!marquee)+btn('selContract',tr('pad.area.contract'),'paintShrinkMask',!marquee)+sep+
       btn('softEdge',tr('pad.opt.blurEdge'),'paintBlurMask',!marquee)+btn('quickMask',tr('pad.opt.editQuickMask'),'paintQuick'))
     html+=range('distance',tr('pad.opt.expand'),opSize,1,50,1,' px')+range('maskBlur',tr('pad.opt.maskBlur'),opBlur,1,100,1,' px')
   }
   return html
 }
 function areaOption(act){
   if(!act.startsWith('paintOpt'))return false
   const key=act.slice(8)
   if(key.startsWith('Mode'))selectionMode=Number(key.at(-1))
   else if(key.startsWith('Scale'))tempFill.scaling=Number(key.at(-1))
   else switch(key){
     case 'LightMove':case 'LightRotate':brush.light={...brush.light,rotate:key==='LightRotate'};break
     case 'LightPivot':brush.light={...brush.light,pivot:!brush.light?.pivot};break
     case 'CelBack':case 'CelForward':brush.timeline={...brush.timeline,forward:key==='CelForward'};break
     case 'CelReverse':brush.timeline={...brush.timeline,rightNext:brush.timeline?.rightNext===false};break
     case 'CornerSharp':opCorner=0;break
     case 'CornerRound':opCorner=1;break
     case 'Link':linkImage=!linkImage;break
     case 'Keep':layerMovesCopy=!layerMovesCopy;break
     case 'Clicked':brush.move={...brush.move,clicked:!brush.move?.clicked};break
     case 'SelectionOnly':movingSelection=!movingSelection;break
     case 'Connected':tempFill.connected=!tempFill.connected;break
     case 'Close':tempFill.close=!tempFill.close;break
     case 'Narrow':tempFill.narrow=!tempFill.narrow;break
     case 'Expand':tempFill.expand=!tempFill.expand;break
     case 'Smooth':tempFill.antiAlias=!tempFill.antiAlias;break
     case 'Multiple':tempRef.multiple=!tempRef.multiple;break
     case 'Border':tempFill.frame=!tempFill.frame;break
     case 'SkipDraft':case 'SkipLocked':case 'SkipText':case 'SkipPaper':case 'SkipTone':{
       const field='exclude'+key.slice(4)
       if(tool()==='selectLayer')brush.pickLayer={...brush.pickLayer,[field]:!brush.pickLayer?.[field]}
       else tempRef[field]=!tempRef[field]
       break
     }
     case 'Refs':tempRef.layers=tempRef.layers===1?0:1;break
     case 'Exclude':tempRef.excludeCurrent=!tempRef.excludeCurrent;break
     case 'Magnet':tempLasso.magnet=!tempLasso.magnet;break
     case 'MultiPath':tempLasso.multiple=!tempLasso.multiple;break
     case 'AA':areaAA=!areaAA;break
     case 'Center':brush.geometry={...brush.geometry,center:!brush.geometry?.center};break
     case 'Rotate':brush.geometry={...brush.geometry,rotateAfter:!brush.geometry?.rotateAfter};break
     case 'Closed':brush.poly={...brush.poly,close:!brush.poly?.close};break
     case 'Angle':brush.geometry={...brush.geometry,lockAngle:!brush.geometry?.lockAngle};break
     case 'Extend':brush.stream={...brush.stream,extend:!brush.stream.extend};break
     case 'Append':brush.stream={...brush.stream,layer:brush.stream.layer===2?1:2};break
     case 'BalloonAdd':brush.balloon={...brush.balloon,add:brush.balloon?.add===false};break
     case 'FrameAdd':brush.frame={...brush.frame,add:!brush.frame?.add};break
     case 'FrameStroke':brush.frame={...brush.frame,stroke:brush.frame?.stroke===false};break
     case 'FrameFill':brush.frame={...brush.frame,fill:brush.frame?.fill===false};break
     case 'Bubble':brush.tail={...brush.tail,round:!brush.tail?.round};break
     case 'Separate':brush.divider={...brush.divider,separate:brush.divider?.separate===false};break
     case 'RuleLocal':brush.ruler={...brush.ruler,local:!brush.ruler.local};break
     case 'RuleRotate':brush.ruler={...brush.ruler,rotate:!brush.ruler.rotate};break
     case 'Reflect':brush.ruler={...brush.ruler,reflect:!brush.ruler.reflect};break
     case 'SnapRule':toggleSnap(1);break
     case 'SnapSpecial':toggleSnap(2);break
     case 'SnapGrid':toggleSnap(3);break
     case 'SnapFill':brush.snapSymmetry=!brush.snapSymmetry;break
     case 'VectorCenter':tempRef.vectorCenter=!tempRef.vectorCenter;break
     case 'WholeLine':brush.vector={...brush.vector,whole:!brush.vector.whole};break
     case 'VectorKeep':brush.vector={...brush.vector,keep:!brush.vector.keep};break
     case 'ConnectDifferent':brush.vector={...brush.vector,different:!brush.vector.different};break
     case 'Bold':case 'Italic':case 'TypeReverse':case 'Vertical':case 'Wrap':case 'Circular':{
       const prop=key==='TypeReverse'?'reverse':key.toLowerCase()
       brush.text={...brush.text,[prop]:!brush.text?.[prop]};break
     }
   }
   display()
   if(key.startsWith('Mode')){optionBox.hidePopover();canvas.focus({preventScroll:true})}
   else{
     optionsPanel();placePopover(optionBox,control('Options'))
     optionBox.querySelector('[data-act="'+act+'"]')?.focus({preventScroll:true})
   }
   return true
 }
 function tuneArea(el){
   const key=el.dataset.tune,value=Number(el.value)
   if(['margin','gap','amount','target'].includes(key))tempFill[key]=value
   else if(key==='lightTouch')brush.light={...brush.light,touch:value}
   else if(key==='lightAlpha'&&light)drawLight({...light,opacity:value/100})
   else if(key==='lightScale'&&light)drawLight(transformLight(light,0,value/100))
   else if(key.startsWith('tone')){
     const prop=key[4].toLowerCase()+key.slice(5)
     toneDefaults={...toneDefaults,[prop]:value}
     if(active.tone&&active.shown&&!active.locked)drawTone(onScreen,{...active.tone,[prop]:value})
   }
   else if(key==='dust')tempDust.size=value
   else if(key==='dustMode')tempDust.mode=value
   else if(key==='snap')tempLasso.radius=value
   else if(key==='distance')opSize=value
   else if(key==='maskBlur')opBlur=value
   else if(key==='black'||key==='clear')tempContour[key]=value
   else if(['degrees','interval','start','length','angle'].includes(key))brush.stream={...brush.stream,[key]:value}
   else if(['gapX','gapY'].includes(key))brush.divider={...brush.divider,[key]:value}
   else if(key==='tailWidth')brush.tail={...brush.tail,width:value}
   else if(key==='balloonOpacity')brush.balloon={...brush.balloon,opacity:value/100}
   else if(key==='typeRadius')brush.text={...brush.text,radius:value}
   else if(tool()==='vector'){
     const fields={nodeMode:'point',lineMode:'widthMode',pinchRange:'radius',pinchPower:'strength',lineTolerance:'tolerance',lineLink:'link'}
     const v=brush.vector
     if(key==='widthValue')brush.vector={...v,widths:v.widths.map((n,i)=>i===v.widthMode?value:n)}
     else if(fields[key])brush.vector={...v,[fields[key]]:value}
     if(key==='lineMode'){optionsPanel();placePopover(optionBox,control('Options'));return}
   }
   else if(key==='rays'){
     brush.ruler={...brush.ruler,number:value}
     optionBox.querySelector('[data-act="paintOptReflect"]').disabled=value%2!==0
   }else if(key==='gridStep'){
     grid={x:0,y:0,...grid,step:value};redrawRules()
   }else if(key==='ruleKind'){
     const kind=el.value,curve=kind.includes('Curve')
     brush.ruler={...brush.ruler,kind,rotate:kind==='concentric'}
     brush.input=curve?'path':kind
     if(curve)brush.poly={kind:1,close:false}
     optionsPanel();placePopover(optionBox,control('Options'));return
   }
   const output=el.nextElementSibling
   if(output)output.value=value+(output.dataset.suffix||'')
 }

 function optionsPanel(){
   const t=tool()
   if(optionBox.contains($('tooltip')))document.body.appendChild($('tooltip'))
   function choices(action,icons,names,value){
     return '<div class="tools">'+icons.map((id,i)=>btn(id,names[i],action+i,false,value===i?'on':'')).join('')+'</div>'
   }
   function slider(id,name,v){
     return '<label>'+esc(name)+'<input type="range" id="'+id+'" aria-label="'+esc(name)+'" min="0" max="100" value="'+Math.round(100*v)+'"><output>'+Math.round(100*v)+'</output></label>'
   }
   if(t==='liquify'){
     optionBox.innerHTML=choices('paintWarp',warpIcons,warpIcons.map((_,i)=>warpName(i)),liquifyMode)+
       btn('blend',tr('pad.opt.antiAlias'),'paintSmooth',false,warpAA?'on':'')+
       btn('target',tr('pad.opt.referDragged'),'paintLimit',false,warpLimit?'on':'')+
       slider('warpStrength',tr('pad.opt.strength'),warpStrength)+slider('warpHardness',tr('pad.opt.hardness'),warpHardness)
   }else if(t==='gradient'){
     optionBox.innerHTML=choices('paintShape',['gradLine','gradCircle','gradEllipse'],[0,1,2].map(shapeName),gradShape)+
       choices('paintEdge',['gradHold','gradRepeat','gradMirror','gradClip'],[0,1,2,3].map(repeatName),gradRepeat)+
       '<div class="tools">'+btn('swap',tr('pad.opt.reverseGradient'),'paintGradReverse',false,reverseGradient?'on':'')+
       btn('target',tr('pad.opt.fromCenter'),'paintGradCenter',gradShape===0,gradCenter?'on':'')+
       btn('spray',tr('pad.opt.dither'),'paintGradDither',false,gradDither?'on':'')+
       btn('lock',tr('pad.opt.lockAngle'),'paintGradSnap',gradShape===1,gradSnap?'on':'')+
       btn('layers',tr('pad.opt.gradientNewLayer'),'paintGradLayer',false,gradLayer?'on':'')+'</div>'
   }else if(t==='clone'){
     optionBox.innerHTML=btn('target',tr('pad.opt.clonePick'),'paintClonePick',false,clonePick?'on':'')+btn('move',tr('pad.opt.cloneAligned'),'paintAlign',false,aligned?'on':'')
   }else optionBox.innerHTML=areaOptions(t)
   for(const b of optionBox.querySelectorAll('button'))if(!['paintDeselect','paintReselect'].includes(b.dataset.act))
     b.setAttribute('aria-pressed',String(b.classList.contains('on')))
 }
 optionBox.oninput=e=>{
   if(e.target.dataset.tune)return tuneArea(e.target)
   const value=Number(e.target.value)/100
   if(e.target.id==='warpStrength')warpStrength=value
   else if(e.target.id==='warpHardness')warpHardness=value
   e.target.nextElementSibling.value=e.target.value
 }
 optionBox.onchange=e=>{
   const {tune}=e.target.dataset
   if(tune==='lightAlpha'&&light){saveLight({...light,opacity:Number(e.target.value)/100});return}
   if(tune==='lightScale'&&light){saveLight(transformLight(light,0,Number(e.target.value)/100));return}
   if(!tune?.startsWith('tone')||active.locked||!active.tone||!active.shown)return
   const prop=tune[4].toLowerCase()+tune.slice(5),value=Number(e.target.value)
   if(active.tone[prop]!==value)saveTone({...active.tone,[prop]:value})
 }
 optionBox.addEventListener('toggle',()=>{
   if(!optionBox.matches(':popover-open'))return
   optionsPanel()
   placePopover(optionBox,control('Options'))
 })
 function controls(){
   frameControls()
   control('ShowLight').hidden=!light
   pressed(control('ShowLight'),!!light?.shown)
   label(control('ShowLight'),tr(light?.shown?'pad.win.hideLight':'pad.win.showLight'))
   control('Undo').disabled=!past.length
   control('Redo').disabled=!future.length
   control('Clear').disabled=!visibleInk
   const t=tool(),special=['clone','gradient','liquify','moveLayer','selectLayer'].includes(t)||isArea(t)||isPath(t)||isArtwork(t)&&t!=='object'
   control('Mix').hidden=special
   control('Mix').disabled=brush.eraser||viewTools.includes(t)||t==='eyedropper'||figures.includes(t)||isArtwork(t)
   const options=control('Options')
   options.hidden=!special
   if(special){
     options.innerHTML=icon(t==='clone'?'stamp':t==='liquify'?warpIcons[liquifyMode]:t==='gradient'?['gradLine','gradCircle','gradEllipse'][gradShape]:
       selecting(t)?modeIcons[selectionMode]:t==='moveLayer'?'transform':isPath(t)?'nodePath':'sliders')
     label(options,tr('pad.bar.toolOptionsTitle',{tool:toolName(t)}))
   }
   $('paintSize').disabled=control('Force').disabled=!hasSize()
   const slider=$('paintSize')
   control('Reset').disabled=!hasSize()||Math.abs(slider.value-clamp(resetDiameter(),+slider.min,+slider.max))<.06
   $('paintSizeValue').hidden=!hasSize()&&!brush.pixel
   pressed(control('Pick'),t==='eyedropper')
   pressed(control('Mix'),mixActive())
   pressed(control('Eraser'),t==='eraser')
   pressed(control('Paper'),dark)
   pressed(control('Pressure'),calibrated)
   pressed(control('Force'),forceSize)
   pressed(control('Link'),movingSelection&&t==='moveLayer')
   pressed(control('Quick'),!!quick)
   label(control('Quick'),tr(quick?'pad.win.quickMaskCommit':'pad.win.quickMask'))
   control('Quick').dataset.detail=tr(quick?'pad.win.quickMaskDetailActive':'pad.win.quickMaskDetailIdle')
   control('Layers').disabled=!!quick
   control('SelectionTone').disabled=layers.length>=layerLimit
   if(control('CopyLayer')){
     control('CopyLayer').disabled=layers.length>=layerLimit||!active.shown
     control('CutLayer').disabled=control('CopyLayer').disabled||!!active.locked
     for(const id of ['Inside','Outside','Flood'])control(id).disabled=!active.shown||!!active.locked
   }
   control('Clear').disabled=!visibleInk||!active.shown||!!active.locked
   control('Layers').dataset.detail=tr('pad.win.layersDetail',{current:active.id,total:layers.length})
   positionLauncher()
   pressed(popControl('Trans'),transparentInk)
   label(control('Paper'),tr(dark?'pad.bar.paperLight':'pad.bar.paperDark'))
   label(control('Mix'),tr(mixActive()?'pad.bar.mixOff':'pad.bar.mixOn'))
   label(control('Expand'),tr(full()?'pad.win.restore':'pad.win.expand'))
   control('Expand').innerHTML=icon(full()?'shrink':'expand')
   const el=document.querySelector('[data-act="paint"]')
   if(el){pressed(el,!panel.hidden);el.setAttribute('aria-expanded',String(!panel.hidden))}
   renderSwatchIcon()
   updatePaperCursorMode()
 }
 const padHintTools=new Set([
   'fill','autoSelect','lassoFill','encloseFill','fillPen','contourFill','removeDust','dustPen',
   'dustSelect','shrinkSelect','magneticSelect','polySelect','moveLayer','selectLayer','balloon',
   'balloonTail','frame','divideFrame','focusLines','speedLines','object','text','ruler','moveGrid',
   'lightTable','timeline','moveTone','vector','clone','liquify','gradient','hand','rotate','zoom',
   'eyedropper','curve','eraser'
 ])
 function display(){
   const n=current(),sync=calibrated&&profile.source==='csp'
   const t=tool()
   $('paintName').textContent=navOverride?toolName(t):n?.name||tr('pad.defaultName')
   $('paintName').dataset.tip=$('paintName').textContent
   const missing=brush.tips>assets.tips.length||brush.texture&&!assets.texture
   const approximation=brush.dual||brush.jitter?.tip||brush.jitter?.stroke||brush.ribbon||missing
   const hint=padHintTools.has(t)?tr('pad.hint.'+t):''
   const detail=hint||tr(selecting(t)?'pad.hint.selecting':
    isPath(t)?'pad.hint.path':
    n&&!canPaint(n)?'pad.hint.viewOnly':!profile.brush?'pad.hint.basicRound':approximation?'pad.hint.approx':'pad.hint.simulated')
   $('paintName').dataset.detail=tr('pad.hint.noWriteNote',{detail})
   const curve=$('paintCurve')
   curve.dataset.source=!calibrated?'raw':profile.source
   const pts=calibrated?profile.points:line
   curve.querySelector('path').setAttribute('d','M3 3v18h18M'+pts.map(([x,y])=>(4+16*x)+' '+(20-16*y)).join('L'))
   const statusKey=profile.status==='synced'?'synced':profile.status==='default'?'default':'linear'
   const source=$('paintSource')
   source.textContent=loading?tr('pad.pressure.loading'):calibrated?tr('pad.pressure.status.'+statusKey):tr('pad.pressure.raw')
   source.classList.toggle('fallback',calibrated&&!sync&&!loading)
   const noteKeys=new Set(['synced','default','missing','busy','unsupported','offline'])
   source.dataset.tip=source.textContent
   source.dataset.detail=calibrated?(noteKeys.has(profile.status)?tr('pad.pressure.note.'+profile.status):''):tr('pad.pressure.note.raw')
   label(control('Pressure'),tr(calibrated?'pad.bar.compareRawPressure':'pad.bar.syncPressure'))
   control('Pressure').dataset.detail=source.dataset.detail
   const linked=Object.values(brush.pressure||{}).some(c=>c?.length)
   const kind=$('paintKind')
   kind.textContent=tr(eyedropMode?'pad.kind.eyedrop':erase?'pad.kind.eraser':transparentInk?'pad.kind.transparent':forceSize?'pad.kind.forceSize':mixActive()?(brush.mixAmount===0&&brush.mixDensity===0&&mixOverride===null?'pad.kind.smudgeMix':'pad.kind.colorMix'):!profile.brush?'pad.kind.basicRound':!linked?'pad.kind.unlinked':approximation?'pad.kind.approx':'pad.kind.simulated')
   if(n&&!canPaint(n)&&!navOverride&&!erase&&!eyedropMode)kind.textContent=tr('app.source.viewOnly')
   else if(t==='clone')kind.textContent=tr(clonePick||!clonePoint?'pad.hud.clonePickHint':aligned?'pad.kind.cloneAligned':'pad.kind.cloneOrigin')
   else if(t==='liquify')kind.textContent=warpName(liquifyMode)
   else if(t==='gradient')kind.textContent=brush.eraser?tr('pad.kind.gradientErase'):tr('pad.kind.gradientShape',{shape:shapeName(gradShape)})
   else if(selecting(t))kind.textContent=selModeName(selectionMode)
   else if(t==='moveLayer'&&movingSelection)kind.textContent=tr('pad.kind.moveSelection')
   else if(t==='ruler')kind.textContent=ruleModeName(brush.ruler?.kind)||toolName('ruler')
   else if(t==='vector')kind.textContent=vectorModeName(brush.vector?.mode)||toolName('vector')
   else if(active.vector&&t==='brush')kind.textContent=tr('pad.kind.vectorLayer')
   else if(toolName(t)&&!['watercolor','blend','smudge','blur'].includes(t))kind.textContent=toolName(t)
   if(!visibleInk&&!erase&&!transparentInk&&inkNeedsGround(brush.compositeMode)&&t==='brush'&&!mixActive())kind.textContent=tr('pad.kind.needsGround')
   if(quick)kind.textContent=tr('pad.kind.quickMask')
   kind.dataset.tip=kind.textContent
   kind.dataset.detail=hint||(!linked&&!forceSize&&!mixActive()&&hasSize()?tr('pad.kind.unlinkedDetail'):detail)
   $('paintReadout').dataset.detail=tr(device==='mouse'?'pad.pressure.readoutMouse':'pad.pressure.readoutPen')
   controls()
 }
 // Convert the library's same-origin thumbnails to alpha masks once per selection.
 async function material(base,slot,index,reverse=false,channel=null,edge=384){
   const img=new Image()
   img.src=Array.isArray(base)?base[slot][index]:base+'/'+slot+'/'+index
   await img.decode()
   const f=Math.min(1,edge/Math.max(img.naturalWidth,img.naturalHeight))
   const c=make(Math.max(1,Math.round(img.naturalWidth*f)),Math.max(1,Math.round(img.naturalHeight*f)))
   const ctx=c.getContext('2d',{willReadFrequently:true})
   ctx.drawImage(img,0,0,c.width,c.height)
   const image=ctx.getImageData(0,0,c.width,c.height),d=image.data
   let colored=0,weight=0
   for(let i=0;i<d.length;i+=4){
     weight+=d[i+3]
     if(Math.max(d[i],d[i+1],d[i+2])-Math.min(d[i],d[i+1],d[i+2])>12)colored+=d[i+3]
   }
   // Keep native RGB tips intact. The preview PNG has no expression-color
   // tag. An opaque, hard black/white image can itself be a color material.
   if(slot%2===0){
     if(colored>weight*.0025){c.colored=true;return c}
     let light=0,opaque=0,black=0,white=0
     for(let i=0;i<d.length;i+=4){
       if(d[i+3]>240)opaque++
       if(d[i]>8)light+=d[i+3]
       if(d[i]<4)black+=d[i+3]
       if(d[i]>251)white+=d[i+3]
     }
     if(weight&&opaque>c.width*c.height*.975&&black>weight*.15&&white>weight*.15&&
         black+white>weight*.985){c.colored=true;return c}
     if(weight&&light>weight*.0025){
       const main=make(c.width,c.height),sub=make(c.width,c.height)
       const primary=ctx.createImageData(c.width,c.height),secondary=ctx.createImageData(c.width,c.height)
       for(let i=0;i<d.length;i+=4){
         const a=d[i+3],s=Math.round(a*d[i]/255)
         primary.data[i+3]=a-s;secondary.data[i+3]=s
       }
       main.getContext('2d').putImageData(primary,0,0)
       sub.getContext('2d').putImageData(secondary,0,0)
       c.duotone={main,sub}
     }
     return c
   }
   // Contrast uses reciprocal scaling above zero and a linear range below.
   // CSP adjusts lightness before reversing the material density.
   const contrast=(channel?.textureContrast||0)/100,brightness=(channel?.textureBrightness||0)/200
   const slope=contrast<0?1+contrast:1/Math.max(1/255,1-contrast)
   for(let i=0;i<d.length;i+=4){
     const tone=(d[i]+d[i+1]+d[i+2])/765
     // White and transparent areas both have zero paper pigment.
     const pigment=(1-tone)*d[i+3]/255
     const adjusted=clamp((pigment-.5)*slope+.5-brightness)
     d[i+3]=255*(reverse?1-adjusted:adjusted)
     d[i]=d[i+1]=d[i+2]=255
   }
   ctx.putImageData(image,0,0)
   return c
 }
 async function sequenceImages(b,base,slot){
   // Repeated positions share a decoded image. Bound both concurrent decodes
   // and total pixels for a full 256-tip native sequence in each channel.
   const refs=Array.from({length:Math.min(256,b.tips||0)},(_,i)=>Array.isArray(base)?base[slot][i]:i)
   const jobs=new Map()
   refs.forEach((ref,i)=>{if(!jobs.has(ref))jobs.set(ref,i)})
   const pending=[...jobs],edge=Math.min(384,Math.floor(384*Math.sqrt(64/Math.max(1,jobs.size))))
   const worker=async()=>{
     while(pending.length){
       const [ref,i]=pending.shift()
       const img=await material(base,slot,i,false,null,edge).catch(()=>null)
       jobs.set(ref,img)
     }
   }
   await Promise.all(Array.from({length:Math.min(8,pending.length)},worker))
   return refs.map(key=>jobs.get(key)).filter(Boolean)
 }
 async function loadAssets(b,base,start=0){
   const tips=sequenceImages(b,base,start)
   const texture=b.texture?material(base,start+1,0,b.textureReverse,b).catch(()=>null):null
   const tex=await texture
   let texAlpha=null
   if(tex){
     const td=tex.getContext('2d',{willReadFrequently:true}).getImageData(0,0,tex.width,tex.height).data
     const arr=new Uint8Array(tex.width*tex.height)
     for(let i=0,j=3;i<arr.length;i++,j+=4)arr[i]=td[j]
     texAlpha={w:tex.width,h:tex.height,data:arr}
   }
   const secondary=start===0&&b.dual&&b.secondary?await loadAssets(b.secondary,base,2):null
   return {tips:await tips,texture:tex,texAlpha,secondary}
 }
 async function readSettings(){
   clearTimeout(timer)
   if(panel.hidden||studio)return
   const id=++requestID,desired=key(),n=current(),uid=canPaint(n)?n.id:null
   const change=applied!==desired
   if(change){loading=true;canvas.setAttribute('aria-busy','true');display()}
   try{
     const data=await api('paint_settings',{uid})
     if(id!==requestID||panel.hidden||desired!==key())return
     const b=data.brush?{...basic,...data.brush,pressure:{...data.brush.pressure}}:basic
     const changed=change||JSON.stringify(profile.brush)!==JSON.stringify(data.brush)
     const images=changed?await loadAssets(b,'img/'+S?.preview+'/'+uid):assets
     if(id!==requestID||panel.hidden||desired!==key())return
     if(changed){
       if(quick&&!quickAllowed(b.toolType))leaveQuick(true)
       brush=b;assets=images;sizes(b.size)
       selectionMode=b.selection?.mode??defaultMode(b.toolType);linkImage=!!b.selection?.moveImage
       tempFill={connected:true,margin:10,close:false,gap:2,narrow:true,expand:false,amount:0,scaling:2,
         antiAlias:true,frame:true,target:b.toolType==='shrinkSelect'?8:7,...b.fill}
       tempRef={multiple:false,excludePaper:true,layers:0,...b.reference}
       tempDust={mode:b.toolType==='dustPen'?2:0,size:4,...b.dust}
       tempLasso={multiple:false,magnet:b.toolType==='magneticSelect',radius:10,...b.lasso}
       tempContour={black:0,clear:0,...b.contour}
       areaAA=b.antiAlias!==0;layerMovesCopy=!!b.move?.copy;movingSelection=!!b.move?.inSelection
       liquifyMode=b.liquifyMode??0;warpStrength=b.liquifyStrength??.7;warpHardness=b.liquifyDensity??.5
       warpAA=b.liquifyAntiAlias!==false;warpLimit=!!b.liquifyReferDragged
       aligned=b.cloneAligned!==false;clonePick=!!b.cloneSourceMode;cloneOffset=null
       reverseGradient=false;gradShape=b.gradient?.shape??0;gradRepeat=b.gradient?.repeat??0
       gradCenter=!!b.gradient?.center;gradDither=!!b.gradient?.dither;gradSnap=!!b.gradient?.snap
       gradLayer=!!b.gradient?.makeLayer
       if(change){
         erase=false;mixOverride=null;navOverride='';eyedropMode=false
         if(n?.kind==='brush'&&!b.eraser)lastPen=n.id
         if(optionBox.matches(':popover-open'))optionBox.hidePopover()
       }
     }
     applied=desired;profile=data
   }catch{
     if(id!==requestID||panel.hidden)return
     profile={...fallback,status:'offline'}
     if(change){brush=basic;assets={tips:[],texture:null,texAlpha:null};sizes(basic.size);mixOverride=null}
     applied=''
   }finally{
     if(id===requestID&&!panel.hidden){
       loading=false;canvas.removeAttribute('aria-busy');display();if(change)redrawRules()
       timer=setTimeout(readSettings,2500)
     }
   }
 }
 function reselect(){
   if(panel.hidden||record||gesture)return
   navOverride='';erase=false;eyedropMode=false;movingSelection=false
 }
 function selection(n){
   if(panel.hidden||studio)return
   if(deform&&applied!==key())finishTransform(false)
   if(editing&&applied!==key())finishType(true,false)
   if(applied!==key()&&firstRay){firstRay=null;redrawRules()}
   if(applied!==key()){dropObject();cancelDraft();cancelChain();if(record||gesture)finish()}
   if(applied!==key()||loading)readSettings()
   else display()
 }
 function redraw(){
   onScreen.clearRect(0,0,canvas.width,canvas.height)
   onScreen.drawImage(sheet,0,0)
 }
 function sizePaper(){
   if(panel.hidden)return
   const w=Math.max(1,Math.round(paper.clientWidth*scale)),h=Math.max(1,Math.round(paper.clientHeight*scale))
   if(canvas.width===w&&canvas.height===h)return
   if(deform)finishTransform(false)
   cancelDraft();cancelChain();finish()
   const width=Math.max(w,sheet.width),height=Math.max(h,sheet.height)
   for(const l of layers)ensureSize(l,width,height)
   sheet=active.bitmap
   canvas.width=marks.width=guide.width=edge.width=w;canvas.height=marks.height=guide.height=edge.height=h
   redraw();redrawLayers();refreshEdges()
   if(editing)typePreview()
 }
 function ensureSize(layer,w,h){
   const old=layer.bitmap
   if(old.width>=w&&old.height>=h)return
   const next=make(Math.max(w,old.width),Math.max(h,old.height))
   next.getContext('2d',{willReadFrequently:true}).drawImage(old,0,0)
   layer.bitmap=next
 }
 // Paint, selection, layer order and interlocked moves share one bounded,
 // reversible history. Layer selection itself is navigation and stays out of it.
 function maskSnapshot(){return {current:marquee,previous:previousMask}}
 function maskAt(item=marquee,w=canvas.width,h=canvas.height){
   if(!item)return null
   if(item.w===w&&item.h===h)return item.a
   if(item.view?.w!==w||item.view?.h!==h)item.view={w,h,a:area.relocate(item.a,item.w,item.h,w,h)}
   return item.view.a
 }
 function selectionFor(a,w=canvas.width,h=canvas.height){
   if(!a)return null
   const rect=area.bounds(a,w,h)
   return rect?{a,w,h,rect}:null
 }
 function replaceMask(item,rememberChange=true){
   if(item===marquee||item&&marquee&&item.w===marquee.w&&item.h===marquee.h&&item.a.every((v,i)=>v===marquee.a[i]))return
   if(rememberChange)rememberState({selection:maskSnapshot()})
   if(marquee)previousMask=marquee
   marquee=item;launchAt=null;refreshEdges();controls()
 }
 function patch(x,y,w,h,layer=active){
   // Keep history in the same software-backed, premultiplied representation.
   // Unpremultiplying with getImageData and then premultiplying again on
   // putImageData may otherwise round semi-transparent color channels twice.
   const bitmap=make(w,h)
   bitmap.getContext('2d',{willReadFrequently:true}).drawImage(layer.bitmap,x,y,w,h,0,0,w,h)
   return {x,y,w,h,bitmap,owner:layer,objects:layer.objects,vector:layer.vector,tone:layer.tone,ink:layer===active?visibleInk:layer.ink}
 }
 function rememberState(item){
   future.length=0
   item.cel=cel
   past.push(item)
   let bytes=0
   const seen=new Set()
   function charge(value,n){if(value&&!seen.has(value)){seen.add(value);bytes+=n}}
   for(let i=past.length-1;i>=0;i--){
     const e=past[i]
     if(e.light)charge(e.light.image,e.light.image.width*e.light.image.height*4)
     if(e.sequence)for(const old of e.sequence)if(!cels.includes(old))
       for(const l of old.layers)charge(l,l.bitmap.width*l.bitmap.height*4)
     if(e.bitmap)bytes+=e.w*e.h*4
     if(e.selection)for(const m of [e.selection.current,e.selection.previous])if(m)charge(m,m.a.byteLength)
     if(e.stack)for(const {l} of e.stack){
       charge(l,l.bitmap.width*l.bitmap.height*4)
       if(l.tone?.cover)charge(l.tone.cover,l.tone.cover.a.byteLength)
       if(l.frame)charge(l.frame,l.frame.mask.a.byteLength*9)
     }
     if(past.length-i>40||bytes>64*1024*1024&&i<past.length-1){past.splice(0,i+1);break}
   }
 }
 function remember(rect,withMask=false){
   const item=patch(...rect)
   if(withMask)item.selection=maskSnapshot()
   rememberState(item)
 }
 function history(from,to){
   if(!from.length)return
   const e=from.pop()
   let rev={}
   active.ink=visibleInk
   if(e.sequence){
     rev={sequence:cels,cel};cels=e.sequence;switchCel(e.cel)
     to.push(rev);controls();return
   }
   switchCel(e.cel)
   if('light' in e){rev.light=light;light=e.light}
   if(e.stack){
     rev=layerSnapshot()
     layers=e.stack.map(({l,shown,ref,draft,locked})=>{
       l.shown=shown;l.ref=ref;l.draft=draft;l.locked=locked
       ensureSize(l,sheet.width,sheet.height);return l
     })
     active=e.owner;sheet=active.bitmap;visibleInk=active.ink
   }else if(e.bitmap){
     const {x,y,w,h,owner}=e
     rev=patch(x,y,w,h,owner)
     const ctx=owner.bitmap.getContext('2d')
     ctx.clearRect(x,y,w,h);ctx.drawImage(e.bitmap,x,y)
     active=owner;sheet=owner.bitmap;owner.ink=visibleInk=e.ink;owner.objects=e.objects
     owner.vector=e.vector;owner.tone=e.tone
   }
   if(e.guides){
     rev.guides={rules,grid};rules=e.guides.rules;grid=e.guides.grid;firstRay=null
   }
   if(e.selection){
     rev.selection=maskSnapshot()
     marquee=e.selection.current;previousMask=e.selection.previous;launchAt=null
   }
   rev.cel=cel
   to.push(rev)
   redraw();redrawLayers();refreshEdges()
 }
 function clippedRegion(x,y,w,h){
   const limit=paintLimit()
   if(!limit)return
   const after=onScreen.getImageData(x,y,w,h),before=layerCtx().getImageData(x,y,w,h)
   area.clip(before.data,after.data,limit,y*canvas.width+x,canvas.width,w,h)
   onScreen.putImageData(after,x,y)
 }
 function eraseThrough(r){
   // Use one mask and one stack entry across all the visible layers.
   // Hidden layers remain byte-identical. Empty intersections are no-ops.
   const [x,y,x1,y1]=r.bounds,w=x1-x,h=y1-y
   const stencil=ink.getImageData(x,y,w,h).data,a=maskAt(),before=layerSnapshot()
   let changed=false
   const updated=layers.map(l=>{
     if(!l.shown||l.locked)return l
     const slice=l.bitmap.getContext('2d').getImageData(x,y,w,h)
     let touched=false
     for(let j=0,k=3;j<h;j++)for(let i=0;i<w;i++,k+=4){
       const old=slice.data[k]
       if(!old||!stencil[k])continue
       slice.data[k]*=1-stencil[k]/255*r.b.opacity*(a?a[(y+j)*canvas.width+x+i]/255:1)
       if(old!==slice.data[k])touched=true
     }
     if(!touched)return l
     const layer=virtualLayer(l.id),g=layer.bitmap.getContext('2d')
     g.drawImage(l.bitmap,0,0);g.putImageData(slice,x,y)
     layer.ink=true;layer.ref=l.ref;layer.draft=l.draft;layer.frame=l.frame;changed=true
     return layer
   })
   if(!changed){redraw();return}
   const index=activeAt()
   rememberState(before);layers=updated;setLayer(layers[index])
 }

 function commitPreview(rect,withMask=false,forceCompare=false){
   if(!rect||active.locked)return false
   const [x,y,x1,y1]=rect,w=x1-x,h=y1-y,ctx=layerCtx()
   if(w<=0||h<=0)return false
   if(forceCompare||marquee||active.frame){
     const before=new Uint32Array(ctx.getImageData(x,y,w,h).data.buffer)
     const after=new Uint32Array(onScreen.getImageData(x,y,w,h).data.buffer)
     let same=true
     for(let i=0;i<before.length;i++)if(before[i]!==after[i]){same=false;break}
     if(same)return false
   }
   remember([x,y,w,h],withMask)
   active.objects=null;active.vector=false;active.tone=null
   ctx.clearRect(x,y,w,h);ctx.drawImage(canvas,x,y,w,h,x,y,w,h)
   // Use the same representation for the first display and the restored patch.
   onScreen.clearRect(x,y,w,h);onScreen.drawImage(sheet,x,y,w,h,x,y,w,h)
   visibleInk=true
   if(layerBox.matches(':popover-open'))renderLayers()
   return true
 }
 // The outline and the gesture preview are separate from every editable
 // bitmap. Neither is sampled by the color picker, a stamp or a fill.
 function drawAnts(t){
   if(!outlinePath||panel.hidden||document.hidden)return
   const c=edgeCtx,s=scale/Math.max(.5,view.zoom)
   c.clearRect(0,0,edge.width,edge.height)
   c.save();c.lineWidth=Math.max(1,s*1.25);c.strokeStyle='#171a20';c.stroke(outlinePath)
   c.strokeStyle='#fff';c.setLineDash([4*s,4*s]);c.lineDashOffset=-Math.floor(t/125)*s
   c.stroke(outlinePath);c.restore()
 }
 function tickAnts(t){
   antFrame=0
   if(!outlinePath||panel.hidden||document.hidden||edge.hidden)return
   if(t-lastAnt>=125){drawAnts(t);lastAnt=t}
   antFrame=requestAnimationFrame(tickAnts)
 }
 function refreshEdges(){
   if(deform)return
   if(antFrame)cancelAnimationFrame(antFrame)
   antFrame=0;outlinePath=null;edge.hidden=true;launcher.hidden=true
   if(!marquee||panel.hidden)return
   const a=maskAt(),w=canvas.width,h=canvas.height
   const b=area.bounds(a,w,h)
   if(!b)return
   const [x0,y0,x1,y1]=b,path=new Path2D()
   const threshold=a.some(v=>v>127)?128:1
   // Coalesce runs along horizontal and vertical edges. Large rectangles draw
   // as four segments instead of one segment for every pixel on their border.
   let segments=0
   for(let y=y0;y<=y1;y++){
     let start=-1
     for(let x=x0,i=y*w+x0;x<=x1;x++,i++){
       const on=x<x1&&((y>0&&a[i-w]>=threshold)!==(y<h&&a[i]>=threshold))
       if(on&&start<0)start=x
       if(!on&&start>=0){
         const v=clamp(y,.5,h-.5)
         path.moveTo(start,v);path.lineTo(x,v);start=-1;segments++
       }
     }
   }
   for(let x=x0;x<=x1;x++){
     let start=-1
     for(let y=y0,i=y0*w+x;y<=y1;y++,i+=w){
       const on=y<y1&&((x>0&&a[i-1]>=threshold)!==(x<w&&a[i]>=threshold))
       if(on&&start<0)start=y
       if(!on&&start>=0){
         const v=clamp(x,.5,w-.5)
         path.moveTo(v,start);path.lineTo(v,y);start=-1;segments++
       }
     }
   }
   outlinePath=path;edge.hidden=false;drawAnts(performance.now())
   if(segments<15000&&!matchMedia('(prefers-reduced-motion: reduce)').matches)antFrame=requestAnimationFrame(tickAnts)
   positionLauncher()
 }
 function projectedRect(){
   const [l,t,r,b]=marquee.rect,c=Math.cos(view.angle)*view.zoom/scale,s=Math.sin(view.angle)*view.zoom/scale
   const xs=[],ys=[]
   for(const x of [l,r])for(const y of [t,b]){
     xs.push(view.x+c*x-s*y);ys.push(view.y+s*x+c*y)
   }
   return [Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]
 }
 function positionLauncher(){
   launcher.hidden=!!deform||!marquee||edge.hidden||!!record||!!chain||!!gesture||panel.hidden
   if(launcher.hidden)return
   const [l,t,r,b]=projectedRect(),pw=paper.clientWidth,ph=paper.clientHeight
   const w=launcher.offsetWidth,h=launcher.offsetHeight
   if(!launchAt&&(r<0||b<0||l>pw||t>ph)){launcher.hidden=true;return}
   const x=launchAt?.x??((l+r-w)/2),y=launchAt?.y??(b+h+9<=ph?b+6:t>h+8?t-h-6:ph-h-4)
   launcher.style.left=clamp(x,3,Math.max(3,pw-w-3))+'px'
   launcher.style.top=clamp(y,3,Math.max(3,ph-h-3))+'px'
 }
 function makeLauncher(){
   launcher.innerHTML=btn('grip',tr('pad.area.grip'),'paintAreaGrip')+
     btn('selDrop',tr('pad.area.deselect'),'paintDeselect')+btn('selInvert',tr('pad.area.invert'),'paintInvert')+
     btn('selExpand',tr('pad.area.expand'),'paintExpandMask')+btn('selContract',tr('pad.area.contract'),'paintShrinkMask')+sep+
     btn('trash',tr('pad.area.clearInside'),'paintInside',false,'danger')+btn('selOutside',tr('pad.area.clearOutside'),'paintOutside')+
     btn('selCut',tr('pad.area.cutLayer'),'paintCutLayer')+btn('copy',tr('pad.area.copyLayer'),'paintCopyLayer')+
     btn('transform',tr('pad.area.moveContent'),'paintLink')+btn('resizeBox',tr('pad.area.scaleRotate'),'paintScaleRotate')+
     btn('bucket',tr('pad.area.floodFill'),'paintFlood')+
     btn('toneDots',tr('pad.area.newToneLayer'),'paintSelectionTone')
   const grip=control('AreaGrip')
   launcher.onpointerdown=e=>e.stopPropagation()
   grip.onpointerdown=e=>{
     if(e.button!==0)return
     e.preventDefault();grip.setPointerCapture(e.pointerId)
     launcherDrag={x:e.clientX-launcher.offsetLeft,y:e.clientY-launcher.offsetTop}
   }
   grip.onpointermove=e=>{
     if(!launcherDrag||!grip.hasPointerCapture(e.pointerId))return
     launchAt={x:e.clientX-launcherDrag.x,y:e.clientY-launcherDrag.y};positionLauncher()
   }
   grip.onlostpointercapture=()=>{launcherDrag=null}
   grip.ondblclick=()=>{launchAt=null;positionLauncher()}
   grip.onkeydown=e=>{
     const d={ArrowUp:[0,-8],ArrowDown:[0,8],ArrowLeft:[-8,0],ArrowRight:[8,0]}[e.key]
     if(!d)return
     e.preventDefault();e.stopPropagation()
     launchAt={x:launcher.offsetLeft+d[0],y:launcher.offsetTop+d[1]};positionLauncher()
   }
 }
 // Scale/Rotate keeps the cutout, the residual layer and the original
 // selection immutable. Every preview starts from those same pixels.
 const transformBar=$('padTransform')
 let deform=null
 function alphaSurface(a,w,h){
   const c=make(w,h),g=c.getContext('2d',{willReadFrequently:true}),im=g.createImageData(w,h)
   for(let i=0;i<a.length;i++)im.data[i*4+3]=a[i]
   g.putImageData(im,0,0);return c
 }
 function startTransform(){
   if(deform||panel.hidden||editing||record||gesture)return
   const w=canvas.width,h=canvas.height,mask=maskAt()
   const only=!active.shown||active.locked||!visibleInk
   const bounds=mask?area.bounds(mask,w,h):only?null:area.bounds(alphaOf(layerCtx()),w,h)
   if(!bounds){showHud(tr('pad.hud.nothingToTransform'),paper.clientWidth/2,12,true);return}
   const [l,t,r,b]=bounds.map(x=>x/scale),x=(l+r)/2,y=(t+b)/2
   const handles=[[l,t],[x,t],[r,t],[r,y],[r,b],[x,b],[l,b],[l,y]].map(([x,y])=>({x,y}))
   const s=deform={l,t,r,b,handles,c:{x,y},m:new DOMMatrix(),only,boundary:only,keep:false,
     split:!!mask,mask:mask?alphaSurface(mask,w,h):null,w,h}
   if(!only){
     if(!mask){
       if(active.vector)s.vectors=active.objects
       s.part=sheet
     }else{
       s.base=make(w,h);s.part=make(w,h)
       for(const c of [s.base,s.part]){
         const g=c.getContext('2d',{willReadFrequently:true})
         g.drawImage(sheet,0,0)
         g.globalCompositeOperation=c===s.base?'destination-out':'destination-in';g.drawImage(s.mask,0,0)
       }
     }
     if(active.frame)s.clip=alphaSurface(maskAt(active.frame.mask),w,h)
   }
   if(antFrame)cancelAnimationFrame(antFrame)
   antFrame=0;edge.hidden=launcher.hidden=cursor.hidden=true
   paper.classList.add('transforming');transformBar.hidden=false
   control('TransformMask').disabled=!!only||!mask
   canvas.focus({preventScroll:true});previewTransform()
 }
 function drawTransformed(ctx,m,image){
   ctx.save();ctx.setTransform(m.a,m.b,m.c,m.d,m.e*scale,m.f*scale)
   ctx.imageSmoothingQuality='high';ctx.drawImage(image,0,0);ctx.restore()
 }
 function transformedVectors(s){
   const {m}=s,ratio=Math.sqrt(Math.abs(m.a*m.d-m.b*m.c))
   return s.vectors.map(o=>({...o,style:{...o.style,size:o.style.size*ratio},
     points:o.points.map(p=>{
       const {x,y}=m.transformPoint(p)
       return {...p,x,y,w:p.w==null?undefined:p.w*ratio}
     })}))
 }
 function transformPixels(s){
   if(s.boundary||s.m.isIdentity){redraw();return}
   onScreen.clearRect(0,0,s.w,s.h)
   if(s.vectors){
     onScreen.save();onScreen.scale(scale,scale);renderObjects(onScreen,transformedVectors(s));onScreen.restore()
     return
   }
   if(s.base)onScreen.drawImage(s.base,0,0)
   drawTransformed(onScreen,s.m,s.part)
   if(s.clip){
     onScreen.save();onScreen.globalCompositeOperation='destination-in';onScreen.drawImage(s.clip,0,0);onScreen.restore()
   }
 }
 function previewTransform(){
   const s=deform
   if(!s)return
   transformPixels(s)
   const {m,c}=s,g=prepareGuide(),p=s.handles.map(q=>m.transformPoint(q)),u=1/view.zoom
   const v=m.transformPoint(c)
   if(outlinePath&&s.mask){
     g.save();g.setTransform(m.a,m.b,m.c,m.d,m.e*scale,m.f*scale)
     g.lineWidth=scale*u/Math.max(.01,Math.sqrt(Math.abs(m.a*m.d-m.b*m.c)))
     g.strokeStyle='#252b39';g.stroke(outlinePath)
     g.setLineDash([4*g.lineWidth,3*g.lineWidth]);g.strokeStyle='white';g.stroke(outlinePath);g.restore()
   }
   const box=pathFrom(p,true)
   g.strokeStyle='#f4f8ffd9';g.lineWidth=3*u;g.stroke(box)
   g.strokeStyle='#166bc2';g.lineWidth=1.2*u;g.stroke(box)
   g.fillStyle='#fff'
   for(const q of p){
     g.fillRect(q.x-3*u,q.y-3*u,6*u,6*u);g.strokeRect(q.x-3*u,q.y-3*u,6*u,6*u)
   }
   g.beginPath();g.arc(v.x,v.y,5*u,0,Math.PI*2)
   g.moveTo(v.x-8*u,v.y);g.lineTo(v.x+8*u,v.y);g.moveTo(v.x,v.y-8*u);g.lineTo(v.x,v.y+8*u)
   g.lineWidth=3*u;g.strokeStyle='white';g.stroke()
   g.lineWidth=1.3*u;g.strokeStyle='#166bc2';g.stroke()
   pressed(control('TransformKeep'),s.keep)
   pressed(control('TransformMask'),s.boundary)
   const co=Math.cos(view.angle)*view.zoom,sn=Math.sin(view.angle)*view.zoom
   const rect=geo.rect(p.map(a=>({x:view.x+a.x*co-a.y*sn,y:view.y+a.x*sn+a.y*co})))
   const w=transformBar.offsetWidth,h=transformBar.offsetHeight,pw=paper.clientWidth,ph=paper.clientHeight
   transformBar.style.left=clamp(rect.x-w/2,3,Math.max(3,pw-w-3))+'px'
   transformBar.style.top=clamp(rect.b+h+14<ph?rect.b+10:rect.t>h+14?rect.t-h-10:ph-h-4,3,ph-h-3)+'px'
 }
 function finishTransform(accept){
   const s=deform
   if(!s)return
   deform=null
   if(s.drag&&canvas.hasPointerCapture(s.drag.id))canvas.releasePointerCapture(s.drag.id)
   transformBar.hidden=true;paper.classList.remove('transforming');paper.style.removeProperty('--transform-cursor')
   if(accept&&!s.m.isIdentity){
     let painted=false
     if(!s.boundary){
       if(s.vectors)saveObjects(transformedVectors(s),active)
       else painted=commitPreview([0,0,s.w,s.h],s.split,true)
     }
     if(s.mask){
       const c=make(s.w,s.h),g=c.getContext('2d',{willReadFrequently:true})
       drawTransformed(g,s.m,s.mask)
       replaceMask(selectionFor(alphaOf(g)),!painted)
     }
   }
   endGuide();refreshEdges();display()
 }
 function transformHit(s,p){
   const idx=s.handles.findIndex(q=>geo.distance(p,s.m.transformPoint(q))*view.zoom<=7)
   if(idx>=0)return idx
   if(geo.distance(p,s.m.transformPoint(s.c))*view.zoom<=6)return 'pivot'
   const q=s.m.inverse().transformPoint(p)
   return q.x>=s.l&&q.x<=s.r&&q.y>=s.t&&q.y<=s.b?'move':'rotate'
 }
 function transformDown(e){
   const s=deform
   if(e.button!==0||s.drag)return
   e.preventDefault();canvas.focus({preventScroll:true})
   const p=clientToCanvas(e.clientX,e.clientY),kind=transformHit(s,p)
   if(e.altKey&&typeof kind!=='number'){
     s.c=s.m.inverse().transformPoint(p);previewTransform();return
   }
   s.drag={id:e.pointerId,m:s.m,c:s.c,p,kind,origin:s.m.transformPoint(s.c)}
   try{canvas.setPointerCapture(e.pointerId)}catch{}
 }
 function transformMove(e){
   const s=deform,d=s.drag,p=clientToCanvas(e.clientX,e.clientY)
   if(!d){
     const k=transformHit(s,p)
     const name=typeof k==='number'?['nwse-resize','ns-resize','nesw-resize','ew-resize'][k%4]:
       k==='move'?'move':k==='rotate'?'alias':'crosshair'
     paper.style.setProperty('--transform-cursor',name);return
   }
   if(e.pointerId!==d.id)return
   const {m,c,kind,origin}=d
   let dx=p.x-d.p.x,dy=p.y-d.p.y
   if(kind==='move'||kind==='pivot'){
     if(e.shiftKey){
       const a=Math.round(Math.atan2(dy,dx)*4/Math.PI)*Math.PI/4,len=Math.hypot(dx,dy)
       dx=Math.cos(a)*len;dy=Math.sin(a)*len
     }
     dx=Math.round(dx*scale)/scale;dy=Math.round(dy*scale)/scale
     if(kind==='move')s.m=new DOMMatrix().translate(dx,dy).multiply(m)
     else s.c=m.inverse().transformPoint(geo.move(origin,dx,dy))
   }else if(kind==='rotate'){
     const angle=p=>Math.atan2(p.y-origin.y,p.x-origin.x)
     let delta=(angle(p)-angle(d.p))*180/Math.PI
     if(e.shiftKey)delta=Math.round(delta/45)*45
     s.m=new DOMMatrix().translate(origin.x,origin.y).rotate(delta).translate(-origin.x,-origin.y).multiply(m)
   }else{
     const a=e.altKey?c:s.handles[(kind+4)%8],b=s.handles[kind]
     const local=m.inverse(),to=local.transformPoint(p),from=local.transformPoint(d.p)
     const x=kind===1||kind===5?0:b.x-a.x,y=kind===3||kind===7?0:b.y-a.y
     const k=r=>Math.sign(r||1)*clamp(Math.abs(r),.001,100)
     let sx=x?k(1+(to.x-from.x)/x):1,sy=y?k(1+(to.y-from.y)/y):1
     if(e.shiftKey||s.keep){
       const uniform=x&&y?k((x*x*sx+y*y*sy)/(x*x+y*y)):x?sx:sy
       sx=sy=uniform
     }
     s.m=m.translate(a.x,a.y).scale(sx,sy).translate(-a.x,-a.y)
   }
   previewTransform()
 }
 function transformUp(e){
   const s=deform,d=s?.drag
   if(!d||e&&d.id!==e.pointerId)return false
   if(e?.type==='pointerup')transformMove(e)
   else{s.m=d.m;s.c=d.c;previewTransform()}
   s.drag=null
   if(canvas.hasPointerCapture(d.id))canvas.releasePointerCapture(d.id)
   return true
 }
 function transformAction(act){
   const s=deform
   if(!s)return
   const a=s.m.transformPoint(s.c)
   switch(act){
     case 'paintTransformKeep':s.keep=!s.keep;break
     case 'paintTransformMask':if(!s.only&&s.mask)s.boundary=!s.boundary;break
     case 'paintTransformReset':s.m=new DOMMatrix();s.c={x:(s.l+s.r)/2,y:(s.t+s.b)/2};break
     case 'paintTransformFlipX':case 'paintTransformFlipY':
       s.m=new DOMMatrix().translate(a.x,a.y).scale(act.endsWith('X')?-1:1,act.endsWith('Y')?-1:1)
         .translate(-a.x,-a.y).multiply(s.m);break
     case 'paintTransformApply':case 'paintTransformCancel':
       finishTransform(act==='paintTransformApply');canvas.focus({preventScroll:true});return
   }
   previewTransform()
 }
 function transformKey(e,k,ctrl){
   if(!deform||!padActive(e.target))return false
   if(k==='tab'||k==='shift'||k==='alt'||k==='control')return true
   if((k==='enter'||k===' ')&&transformBar.contains(e.target))return true
   if(k==='escape'||ctrl&&k==='z')transformAction('paintTransformCancel')
   else if(k==='enter')transformAction('paintTransformApply')
   else if(k===' ')spaceDown=true
   else if(!deform.drag&&k.startsWith('arrow')){
     const d=(e.shiftKey?10:1)/scale
     const dx=k==='arrowright'?d:k==='arrowleft'?-d:0,dy=k==='arrowdown'?d:k==='arrowup'?-d:0
     deform.m=new DOMMatrix().translate(dx,dy).multiply(deform.m);previewTransform()
   }
   e.preventDefault();return true
 }

 function newMask(a,mode=0){
   const w=Math.max(canvas.width,marquee?.w||0),h=Math.max(canvas.height,marquee?.h||0)
   const result=area.combine(maskAt(marquee,w,h),area.relocate(a,canvas.width,canvas.height,w,h),mode)
   replaceMask(selectionFor(result,w,h))
 }
 function wholeMask(){return new Uint8Array(canvas.width*canvas.height).fill(255)}
 function paintRegion(coverage,color,{opacity=1,erase=false,rgba=null,replace=false,constrain=true,under=null}={}){
   const w=canvas.width,h=canvas.height,rect=area.bounds(coverage,w,h)
   if(!rect||active.locked||!active.shown||!opacity)return false
   const [l,t,r,b]=rect,width=r-l,height=b-t
   const src=layerCtx().getImageData(l,t,width,height),p=src.data
   const limit=constrain?paintLimit():active.frame?maskAt(active.frame.mask):null
   const rgb=hexToRgb(color)
   for(let y=t,k=0;y<b;y++)for(let x=l,i=y*w+l;x<r;x++,i++,k+=4){
     const m=opacity*coverage[i]/255*(limit?limit[i]/255:1)
     if(!m)continue
     // Overfill up to the densest line pixel on a backing layer. On the
     // drawing layer, composite that extra band behind existing line art.
     const behind=under&&!under[i]&&!erase
     const f=erase?0:m*(rgba?rgba[i*4+3]/255:1)*(behind?1-p[k+3]/255:1)
     const g=p[k+3]/255*(behind?1:1-(replace||erase?m:f))
     const sum=f+g
     if(!sum){p[k]=p[k+1]=p[k+2]=p[k+3]=0;continue}
     for(let j=0;j<3;j++)p[k+j]=(g*p[k+j]+f*(rgba?rgba[i*4+j]:rgb[j]))/sum
     p[k+3]=sum*255
   }
   onScreen.putImageData(src,l,t)
   return commitPreview(rect,false,true)
 }
 function maskCommand(act){
   const a=maskAt()
   switch(act){
     case 'paintDeselect':replaceMask(null);break
     case 'paintReselect':if(previousMask)replaceMask(previousMask);break
     case 'paintSelectAll':newMask(wholeMask());break
     case 'paintInvert':newMask(a?a.map(v=>255-v):wholeMask());break
     case 'paintBlurMask':if(a)newMask(area.feather(a,canvas.width,canvas.height,opBlur*scale));break
     case 'paintExpandMask':case 'paintShrinkMask':
       if(a)newMask(area.scale(a,canvas.width,canvas.height,(act==='paintExpandMask'?1:-1)*opSize*scale,opCorner))
       break
     case 'paintInside':if(a)paintRegion(a,fgColor,{erase:true,constrain:false});break
     case 'paintOutside':if(a)paintRegion(a.map(v=>255-v),fgColor,{erase:true,constrain:false});break
     case 'paintFlood':paintRegion(a||wholeMask(),fgColor,{erase:transparentInk,constrain:false});break
     case 'paintLink':
       if(marquee){navOverride='moveLayer';movingSelection=true;display()}
       break
     case 'paintCopyLayer':case 'paintCutLayer':
       if(marquee)copyToLayer(act==='paintCutLayer')
       break
   }
   canvas.focus({preventScroll:true});controls()
 }
 function clipboardImage(){
   if(!active.shown)return
   const a=maskAt(),w=canvas.width,h=canvas.height
   const image=layerCtx().getImageData(0,0,w,h)
   if(a)for(let i=0;i<a.length;i++)image.data[i*4+3]*=a[i]/255
   return image
 }
 function copyToLayer(cut=false,fromClip=false){
   if(cut&&active.locked||layers.length>=layerLimit)return
   const image=fromClip?layerClip:clipboardImage()
   if(!image)return
   const snapshot=layerSnapshot(),l=virtualLayer()
   if(cut){
     // Keep the pre-cut layer in the stack snapshot. Undo needs only a
     // single exchange to restore both pixels and layer structure.
     const base=virtualLayer(active.id),ctx=base.bitmap.getContext('2d')
     base.ref=active.ref;base.ink=visibleInk;base.frame=active.frame;base.draft=active.draft
     ctx.drawImage(sheet,0,0)
     const original=ctx.getImageData(0,0,canvas.width,canvas.height),a=maskAt()
     for(let i=0;i<canvas.width*canvas.height;i++)original.data[i*4+3]*=a?1-a[i]/255:0
     ctx.putImageData(original,0,0)
     layers[activeAt()]=base;active=base;sheet=base.bitmap
   }
   rememberState(snapshot)
   l.bitmap.getContext('2d').putImageData(image,0,0);l.ink=true
   layers.splice(activeAt()+1,0,l)
   setLayer(l)
   if(fromClip)replaceMask(null,false)
 }

 // The soft falloff can extend beyond the nominal radius. The two
 // quadratic halves and the fixed-pixel AA widths are fitted to taps
 // on a transparent canvas in CSP 5.1, across 1–100% hardness.
 function roundProfile(b,diameter){
   const soft=1-clamp(b.hardness??1),outer=1+.495*soft
   const aa=([0,1.5,2.5,3.5][b.antiAlias]??1.5)
   const fade=Math.max(1.294*soft*outer,Math.min(1,2*aa/Math.max(.01,diameter)))
   return {outer,fade,smooth:soft>0}
 }
 function roundAlpha(profile,dist){
   const {outer,fade,smooth}=profile
   if(dist>=outer)return 0
   if(dist<=outer-fade)return 1
   const t=(outer-dist)/fade
   return !smooth?t:t<.5?2*t*t:1-2*(1-t)*(1-t)
 }
 function drawRound(g,r,color,w,h,profile){
   if(r.b.pixel){g.fillStyle=color;g.fillRect(-w/2,-h/2,w,h);return}
   const {outer,fade,smooth}=profile
   if(!fade){
     // No AA must stay binary, including the edge of a rotated stamp.
     if(!plain.ready){
       // Padding keeps Canvas from antialiasing the fractional image bounds.
       const ctx=plain.getContext('2d'),center=plain.width/2,n=center/2
       for(let y=-n;y<n;y++){
         const half=Math.round(Math.sqrt(n*n-(y+.5)**2))
         ctx.fillRect(center-half,center+y,2*half,1)
       }
       plain.ready=true
     }
     if(r.diskColor!==color){r.disk=tint(plain,color,r.disk);r.diskColor=color}
     g.imageSmoothingEnabled=false;g.drawImage(r.disk,-w,-h,2*w,2*h);return
   }
   if(Math.max(w,h)<1.5){
     g.fillStyle=color;g.beginPath();g.ellipse(0,0,w/2,h/2,0,0,Math.PI*2);g.fill();return
   }
   // The gradient is in normalized tip coordinates so elliptical tips
   // rotate together with their falloff. Reuse it along constant-size paths.
   if(r.rampColor!==color||r.rampFade!==fade){
     const start=Math.max(0,outer-fade),steps=smooth?16:1
     const gradient=g.createRadialGradient(0,0,start,0,0,outer)
     for(let i=0;i<=steps;i++){
       const u=i/steps,a=roundAlpha(profile,start+(outer-start)*u)
       gradient.addColorStop(u,color+Math.round(a*255).toString(16).padStart(2,'0'))
     }
     r.rampColor=color;r.rampFade=fade;r.ramp=gradient
   }
   g.scale(w/2,h/2);g.fillStyle=r.ramp
   // The gradient already reaches zero. Keep the rectangle's extra
   // pixel coverage outside that edge to avoid applying AA twice.
   const ex=outer+2/w,ey=outer+2/h
   g.fillRect(-ex,-ey,2*ex,2*ey)
 }
 function dabFlow(b,density,ratio){
   return b.adjustFlow?density*Math.min(1,3*ratio):density
 }
 function tint(tip,color,c=make(tip.width,tip.height)){
   if(c.width!==tip.width||c.height!==tip.height){c.width=tip.width;c.height=tip.height}
   const g=c.getContext('2d')
   g.globalCompositeOperation='copy';g.drawImage(tip,0,0);g.globalCompositeOperation='source-in'
   g.fillStyle=color;g.fillRect(0,0,c.width,c.height)
   return c
 }
 // Grayscale artwork stores two independent quantities, its coverage
 // and the interpolation between the main (black) and sub (white) ink.
 // Combine premultiplied masks with additive compositing to keep the alpha
 // independent of the chosen colors, including at antialiased edges.
 function twoTone(tip,color,sub,c=make(tip.width,tip.height)){
   if(c.width!==tip.width||c.height!==tip.height){c.width=tip.width;c.height=tip.height}
   if(c.lastTip===tip&&c.mainInk===color&&c.subInk===sub)return c
   const g=c.getContext('2d')
   tint(tip.duotone.main,color,c)
   c.helper=tint(tip.duotone.sub,sub,c.helper)
   g.globalCompositeOperation='lighter';g.drawImage(c.helper,0,0)
   g.globalCompositeOperation='source-over'
   c.lastTip=tip;c.mainInk=color;c.subInk=sub;c.colored=true
   return c
 }
 function stampInk(r,tip,pair){
   if(tip.colored||r.erase)return tip
   if(tip.duotone)return r.duoBuffer=twoTone(tip,pair.color,pair.sub,r.duoBuffer)
   return r.tintBuffer=tint(tip,pair.color,r.tintBuffer)
 }
 function tintSequence(items,color,allowColor=false,sub=bgColor){
   const seen=new Map()
   return items.map(tip=>{
     if(allowColor&&tip.colored)return tip
     if(!seen.has(tip))seen.set(tip,allowColor&&tip.duotone?twoTone(tip,color,sub):tint(tip,color))
     return seen.get(tip)
   })
 }
 function bounds(a,x0,y0,x1,y1){
   if(!a)return [x0,y0,x1,y1]
   return [Math.min(x0,a[0]),Math.min(y0,a[1]),Math.max(x1,a[2]),Math.max(y1,a[3])]
 }
 function samplePaperColor(cx,cy){
   const sx=Math.floor(cx*scale),sy=Math.floor(cy*scale)
   if(sx<0||sy<0||sx>=canvas.width||sy>=canvas.height)return fgColor
   const layer=brush.pickSource===0||brush.pickNoPaper
   const radius=clamp(Math.round((brush.pickRadius||0)*scale/2),0,128)
   const x0=Math.max(0,sx-radius),y0=Math.max(0,sy-radius)
   const w=Math.min(canvas.width,sx+radius+1)-x0,h=Math.min(canvas.height,sy+radius+1)-y0
   let ctx=onScreen
   if(brush.pickSource!==0&&(layers.length>1||active.frame)){
     ctx=make(w,h).getContext('2d',{willReadFrequently:true})
     for(const item of layers)if(item.shown)composeLayer(ctx,item,-x0,-y0)
   }
   const px=ctx.getImageData(ctx===onScreen?x0:0,ctx===onScreen?y0:0,w,h).data
   const paper=paperRgb(),sum=[0,0,0]
   let weight=0
   for(let i=0;i<px.length;i+=4){
     const a=px[i+3]/255
     weight+=layer?a:1
     for(let c=0;c<3;c++)sum[c]+=px[i+c]*a+(layer?0:paper[c]*(1-a))
   }
   return weight?rgbToHex(...sum.map(v=>v/weight)):fgColor
 }
 function cancelDraft(){
   if(!curveDraft)return
   curveDraft=null;redraw();hideHud()
 }
 function fillShape(r,points,color){
   const path=pathFrom(points,true)
   ink.save();ink.scale(scale,scale);ink.fillStyle=color
   if(r.mirrors)for(const m of r.mirrors){
     ink.save();ink.transform(m.a,m.b,m.c,m.d,m.e,m.f);ink.fill(path,'evenodd');ink.restore()
   }else ink.fill(path,'evenodd')
   ink.restore()
   r.dirty=r.bounds=[0,0,marks.width,marks.height]
 }
 function renderDrag(r){
   const {start,end,bend,shift}=r.drag
   ink.clearRect(0,0,marks.width,marks.height)
   redraw();r.dirty=r.bounds=null
   if(r.gradient){
     const px=p=>({x:p.x*scale,y:p.y*scale})
     if(bend){
       const cx=r.gradient.center?start.x:(start.x+end.x)/2
       const cy=r.gradient.center?start.y:(start.y+end.y)/2
       r.gradient.rotation=Math.atan2(bend.y-cy,bend.x-cx)-Math.atan2(end.y-cy,end.x-cx)
     }
     if(renderGradient(ink,r.gradient,r.lut,px(start),px(end),shift)){
       r.dirty=r.bounds=[0,0,marks.width,marks.height]
     }
     return
   }
   if(Math.hypot(end.x-start.x,end.y-start.y)<.25)return
   const shape=figurePath(r.b.toolType,r.b.geometry,start,end,bend,shift)
   if(!shape.points.length)return
   if(shape.fill)fillShape(r,shape.points,shape.stroke?bgColor:fgColor)
   if(shape.stroke){
     r.index=0;r.last=null
     for(const pt of shape.points)plot(r,pt.x,pt.y,r.p)
     if(shape.closed)plot(r,shape.points[0].x,shape.points[0].y,r.p)
   }
 }
 function warpDab(r,x,y,dx,dy,p,invert){
   const diameter=r.size*(r.force?p:response(r.b.pressure.size,p))
   const strength=r.strength*response(r.b.pressure.liquifyStrength,p)
   const dirty=r.warp.dab(x*scale,y*scale,dx*scale,dy*scale,diameter*scale*.5,strength,invert)
   if(!dirty)return
   r.dirty=bounds(r.dirty,...dirty);r.bounds=bounds(r.bounds,...dirty)
 }
 function holdWarp(r){
   if(record!==r)return
   if(performance.now()-r.moved>=38){
     warpDab(r,r.last.x,r.last.y,0,0,r.p,altDown)
     if(r.dirty&&!frame)frame=requestAnimationFrame(present)
   }
   r.timer=setTimeout(()=>holdWarp(r),42)
 }
 // The workshop strip and the live pad use the same coverage, distance
 // resampling and pressure functions. Each channel keeps its own dab cursor.
 // Texture and tip are two independent density fields. These formulae
 // follow same-position, same-pixel samples from the CSP 5.1 texture modes.
 function textureCoverage(mode,a,grain,strength){
   if(!a)return 0
   const t=1-strength*(1-grain)
   switch(mode){
     case 0:return clamp(a*(.5+t))
     case 1:return a*t
     case 2:return Math.max(0,a+t-1)
     case 3:return Math.min(a,t)
     case 4:return clamp(a*(1+strength)+t-1)
     case 5:return dualCoverage(7,a,t)
     case 6:return dualCoverage(8,a,t)
     case 7:return dualCoverage(9,a,t)
     case 8:return dualCoverage(11,a,t)
     case 9:return clamp(10*a*strength-grain)
     default:return a*t
   }
 }
 function textureField(b,a){
   const angle=-(b.textureRotation||0)*Math.PI/180
   const scaleBy=1/(clamp(b.textureScale||1,.01,100)*scale)
   return {texAlpha:a.texAlpha,texCos:Math.cos(angle),texSin:Math.sin(angle),texInv:scaleBy}
 }
 function grainAt(r,x,y){
   const t=r.texAlpha
   const u=Math.floor((x*r.texCos-y*r.texSin)*r.texInv)%t.w
   const v=Math.floor((x*r.texSin+y*r.texCos)*r.texInv)%t.h
   const grain=t.data[(v<0?v+t.h:v)*t.w+(u<0?u+t.w:u)]/255
   return r.b.textureEmphasis?clamp((grain-.52)*9+.5):grain
 }
 function texturedDab(mode,tip,flow,grain,strength){
   // With "Apply by each plot", Height works on the image mask before
   // the brush density is applied. Subtract and Outline include the flow.
   return mode===9?textureCoverage(mode,tip,grain,strength)*flow:
     textureCoverage(mode,tip*flow,grain,strength)
 }
 function grainPatch(r,g,x,y,w,h,strength,flow=1){
   const im=g.getImageData(0,0,w,h),d=im.data
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
     const k=(j*w+i)*4+3
     if(d[k])d[k]=255*texturedDab(r.b.textureMode,d[k]/255,flow,grainAt(r,i+x,j+y),strength)
   }
   g.putImageData(im,0,0)
 }
 // Perceptual sub-color blending is separate from the fast canvas mixer.
 // Use a weighted geometric mean in LMS, with a small toe so a trace of
 // pure black cannot zero every channel. The five transfer exponents are
 // an approximation calibrated against CSP 5.1, not its proprietary model.
 function blendSwatches(b,main,sub,t){
   if(t<=0||main===sub)return main
   if(t>=1)return sub
   const a=hexToRgb(main),z=hexToRgb(sub)
   if(!b.mixPerceptual)return rgbToHex(...mixRgb(...a,...z,t,false))
   const power=1+.3*clamp(b.mixLinearity??0,0,4)
   const lms=rgb=>{
     const [r,g,b]=rgb.map(c=>(c/255)**power)
     return [.31399022*r+.63951294*g+.04649755*b,
       .15537241*r+.75789446*g+.08670142*b,.01775239*r+.10944209*g+.87256922*b]
   }
   const left=lms(a),right=lms(z),toe=.003
   const [l,m,s]=left.map((v,i)=>(v+toe)**(1-t)*(right[i]+toe)**t-toe)
   const encode=x=>255*clamp(x)**(1/power)
   return rgbToHex(encode(5.47221206*l-4.6419601*m+.16963708*s),
     encode(-1.1252419*l+2.29317094*m-.1678952*s),encode(.02980165*l-.19318073*m+1.16364789*s))
 }
 // A stroke has one palette. Each imprint derives its colors from that
 // palette, never from the previous imprint or a newly selected swatch.
 function shiftPalette(b,pair,values){
   const [hue,saturation,value,blend]=values,target=b.jitter?.target??1
   const change=hex=>{
     if(!hue&&!saturation&&!value)return hex
     const [h,s,v]=rgbToHsv(...hexToRgb(hex))
     return rgbToHex(...hsvToRgb(h+hue,clamp(s+saturation/100),clamp(v+value/100)))
   }
   let main=target===2?pair.color:change(pair.color)
   const sub=target===1?pair.sub:change(pair.sub)
   if(blend)main=blendSwatches(b,main,sub,clamp(blend/100))
   return {color:main,sub}
 }
 function strokePalette(b,color,sub,random){
   const pair={color,sub},values=b.jitter?.stroke
   if(!values?.some(Boolean))return pair
   // Unlike the per-tip controls, these four sliders are random amplitudes.
   return shiftPalette(b,pair,values.map((n,i)=>n*(n?(i===3?random():2*random()-1):0)))
 }
 function tipPalette(r,fx){
   const v=r.b.jitter?.tip
   if(!v||r.erase||r.clone)return r
   return shiftPalette(r.b,r,[v[0]&&v[0]*fx('hue'),v[1]&&v[1]*fx('saturation'),
     v[2]&&v[2]*fx('value'),v[3]&&v[3]*fx('subColor')])
 }
 function prepareInk(b,a,color,output,size,random=Math.random,allowColor=true,sub=bgColor){
   const pair=strokePalette(b,color,sub,random)
   const vary=!!b.jitter?.tip?.some(Boolean)
   const tips=!a.tips.length?[plain]:vary?a.tips:tintSequence(a.tips,pair.color,allowColor,pair.sub)
   const pattern=!!a.texAlpha
   return {b,tips,...textureField(b,a),colored:tips.some(t=>t.colored||t.duotone),
     ...pair,vary,index:0,pattern,size,output,random,p:1}
 }
 function addSecondary(r,a,preview=false){
   if(!r.b.dual||!r.b.secondary||!a.secondary||r.drag||r.clone||r.warp)return
   const b=r.b.secondary,target=r.output?.canvas||canvas
   const surface=make(target.width,target.height)
   const factor=(r.b.dualSync||preview)?r.size/Math.max(.1,r.b.size):1
   const size=clamp(b.size*factor,.1,10000)
   r.second=prepareInk(b,a.secondary,r.color||fgColor,surface.getContext('2d'),size,r.random,r.b.dualColor,r.sub)
   r.second.mirrors=r.mirrors
   if(r.mixImage)r.coverage??=new Uint8ClampedArray(r.mixImage.width*r.mixImage.height)
 }
 // Coverage, not RGB. Verified with pairs of crossed elliptical stamps
 // at 100/100, 60/35 and intermediate flow settings in CSP 5.1.
 function dualCoverage(mode,a,b){
   switch(mode){
     case 0:case 6:return a+b-a*b
     case 1:return a*b
     case 2:return Math.min(1,a+b)
     case 3:return Math.max(0,a-b)
     case 4:return Math.min(a,b)
     case 5:return Math.max(a,b)
     case 7:return a<.5?2*a*b:1-2*(1-a)*(1-b)
     case 8:return !a?0:b>=1?1:Math.min(1,a/(1-b))
     case 9:return a>=1?1:!b?0:Math.max(0,1-(1-a)/b)
     case 10:return Math.max(0,a+b-1)
     case 11:return clamp(2*a+b-1)
     case 12:return a<.5?2*a*(1-b):1-2*(1-a)*b
     default:return a*b
   }
 }
 function materialSurface(r,x,y,w,h,target){
   const surface=r.output?.canvas||marks
   if(r.ribbonImage)(r.output||ink).putImageData(r.ribbonImage,0,0,x,y,w,h)
   if((!r.pattern||r.b.texturePerDab)&&!r.clone&&!r.second)return {surface,sx:x,sy:y}
   if(target.width<w)target.width=w
   if(target.height<h)target.height=h
   const g=target.getContext('2d',{willReadFrequently:true})
   g.save();g.clearRect(0,0,w,h);g.drawImage(surface,x,y,w,h,0,0,w,h)
   if(r.pattern&&!r.b.texturePerDab)grainPatch(r,g,x,y,w,h,clamp(r.b.textureDensity*(r.textureResponse??1)))
   if(r.second){
     const other=materialSurface(r.second,x,y,w,h,r.second.mask??=make())
     const mode=r.b.dualMode
     if(mode===1&&!r.b.dualColor){
       g.globalAlpha=1;g.globalCompositeOperation='destination-in'
       g.drawImage(other.surface,other.sx,other.sy,w,h,0,0,w,h)
     }else{
       const top=g.getImageData(0,0,w,h),primary=top.data
       const secondary=other.surface.getContext('2d').getImageData(other.sx,other.sy,w,h).data
       for(let i=3;i<primary.length;i+=4){
         const a=primary[i]/255,b=secondary[i]/255
         if(!a&&!b)continue
         if(!a||r.b.dualColor&&b>a)for(let j=i-3;j<i;j++)primary[j]=secondary[j]
         primary[i]=255*dualCoverage(mode,a,b)
       }
       g.putImageData(top,0,0)
     }
   }
   if(r.clone){
     g.globalAlpha=1;g.globalCompositeOperation='source-in'
     g.drawImage(sheet,-x-Math.round(r.clone.x*scale),-y-Math.round(r.clone.y*scale))
   }
   g.restore()
   return {surface:target,sx:0,sy:0}
 }
 function mergeMixed(r,ctx,x,y,w,h,background){
   const partial=r.nativeMix&&r.b.opacity!==1
   if(!r.second&&!partial&&!r.smear){ctx.putImageData(r.mixImage,0,0,x,y,w,h);return}
   const other=r.second&&materialSurface(r.second,x,y,w,h,r.second.mask??=make())
   const m=other&&other.surface.getContext('2d').getImageData(other.sx,other.sy,w,h).data
   const out=background.getContext('2d').getImageData(x,y,w,h),pixels=r.mixImage.data
   if(r.smear){
     // The smear method deposits a separate coat. Ink modes act on this
     // coat once, never on the already composited document.
     const top=ctx.createImageData(w,h).data
     for(let j=0;j<h;j++){
       const start=((y+j)*r.mixImage.width+x)*4
       top.set(r.smear.subarray(start,start+4*w),j*w*4)
       if(!m)continue
       for(let i=0;i<w;i++){
         const d=(j*w+i)*4,a=top[d+3]/255,b=m[d+3]/255
         if(!a&&!b)continue
         if(!a||r.b.dualColor&&b>a)for(let k=0;k<3;k++)top[d+k]=r.b.dualColor?m[d+k]:r.fgRgb[k]
         top[d+3]=255*dualCoverage(r.b.dualMode,a,b)
         if(r.finalizing&&r.b.waterEdge)r.coverage[(start>>2)+i]=top[d+3]
       }
     }
     compositeInk(r.b.compositeMode,out.data,top,r.b.opacity)
     ctx.putImageData(out,x,y)
     return
   }
   for(let j=0;j<h;j++)for(let i=0;i<w;i++){
     const dst=(j*w+i)*4,src=((y+j)*r.mixImage.width+x+i)*4
     const cover=m?r.coverage[src>>2]/255:1,goal=m?dualCoverage(r.b.dualMode,cover,m[dst+3]/255):1
     if(m&&r.finalizing&&r.b.waterEdge)r.coverage[src>>2]=255*goal
     const amount=(partial?r.b.opacity:1)*(cover>0?Math.min(1,goal/cover):0)
     const a=out.data[dst+3]*(1-amount),b=pixels[src+3]*amount
     if(a+b>0)for(let c=0;c<3;c++)out.data[dst+c]=(a*out.data[dst+c]+b*pixels[src+c])/(a+b)
     out.data[dst+3]=a+b
     if(goal>cover&&r.mix.density>.001){
       // Extend beyond the first tip without painting a second coat on its overlap.
       const extra=clamp((goal-cover)/(1-cover)*r.b.opacity*r.mix.density)
       const under=out.data[dst+3]/255*(1-extra),alpha=under+extra
       if(alpha>0)for(let c=0;c<3;c++){
         const channel=r.b.dualColor?m[dst+c]:r.fgRgb[c]
         out.data[dst+c]=(out.data[dst+c]*under+channel*extra)/alpha
       }
       out.data[dst+3]=alpha*255
     }
   }
   ctx.putImageData(out,x,y)
 }
 function prepareMix(b,a,color,size,image,native=true,random=Math.random){
   const pair=strokePalette(b,color,bgColor,random)
   const mix={amount:native?b.mixAmount:.62,density:native?b.mixDensity:.8,
     stretch:native?b.mixStretch:.62,blur:native?b.mixBlur:0,
     perceptual:native?b.mixPerceptual:true,linearity:native?b.mixLinearity:1}

   const running=native&&b.mixMode===1&&b.toolType!=='smudge'
   const nativeMix=native&&(running||b.mixMode===2||mix.amount>.001||mix.density>.001)
   return {b,random,mix,nativeMix,running,mixImage:image,fgRgb:hexToRgb(pair.color),carry:{init:false,r:0,g:0,b:0,a:0},
     smear:nativeMix&&b.mixMode===2?new Uint8ClampedArray(image.data.length):null,
     coverage:b.waterEdge?new Uint8ClampedArray(image.width*image.height):null,
     rawTips:a.tips.length?a.tips:null,
     ...textureField(b,a),
     index:0,size,...pair,p:1}
 }
 // Watercolor edge is measured from the stroke, never from the outline of
 // older paint on the sheet. Use a two-pass chamfer distance in device pixels.
 function watercolorEdge(r,ctx,x,y,w,h,source){
   const edge=r.b.waterEdge
   if(!edge||r.erase||r.clone||r.drag||r.warp||!edge.radius||!edge.opacity&&!edge.darkness)return
   const radius=Math.min(edge.radius*scale,Math.max(w,h))
   const image=source?source.surface.getContext('2d').getImageData(source.sx,source.sy,w,h):
     ctx.getImageData(x,y,w,h)
   const d=image.data,dist=new Float32Array(w*h),diag=Math.SQRT2
   if(!source&&!r.coverage)return
   const visible=clamp(r.b.opacity*(r.mix?.density??1))
   if(!visible)return
   for(let j=0,k=0;j<h;j++)for(let i=0;i<w;i++,k++){
     if(!source)d[k*4+3]=r.coverage[(y+j)*r.mixImage.width+x+i]
     if(d[k*4+3]<2)continue
     dist[k]=Math.min(i?dist[k-1]+1:1,j?dist[k-w]+1:1,
       i&&j?dist[k-w-1]+diag:diag,i<w-1&&j?dist[k-w+1]+diag:diag)
   }
   for(let j=h-1,k=w*h-1;j>=0;j--)for(let i=w-1;i>=0;i--,k--){
     const off=k*4,a=d[off+3]/255
     if(!dist[k]){d[off+3]=0;continue}
     const depth=dist[k]=Math.min(dist[k],i<w-1?dist[k+1]+1:1,j<h-1?dist[k+w]+1:1,
       i&&j<h-1?dist[k+w-1]+diag:diag,i<w-1&&j<h-1?dist[k+w+1]+diag:diag)
     const overlap=clamp(radius+1-depth,0,radius)
     if(!overlap){d[off+3]=0;continue}
     const tone=clamp(edge.darkness*overlap)
     const target=clamp(a*(1+edge.opacity*overlap))*visible
     const extra=(target-a*visible)/Math.max(1/255,1-a*visible)
     for(let c=off;c<off+3;c++)d[c]*=1-tone
     d[off+3]=255*Math.max(extra,tone*a*visible)
   }
   const layer=r.edgeLayer??=make(w,h)
   if(layer.width<w)layer.width=w
   if(layer.height<h)layer.height=h
   layer.getContext('2d').putImageData(image,0,0)
   ctx.save();ctx.globalAlpha=1;ctx.globalCompositeOperation='source-over'
   ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip()
   if(edge.after&&edge.blur)ctx.filter='blur('+clamp(edge.blur*scale/3,.1,32)+'px)'
   ctx.drawImage(layer,0,0,w,h,x,y,w,h);ctx.restore()
 }
 function endEffects(r){
   if(!r.b?.waterEdge||!r.bounds||r.erase||r.warp||r.drag||r.clone)return
   const [x,y,x1,y1]=r.bounds,pad=Math.ceil(scale*Math.min(96,r.b.waterEdge.blur||0))
   r.bounds=[Math.max(0,x-pad),Math.max(0,y-pad),Math.min(canvas.width,x1+pad),Math.min(canvas.height,y1+pad)]
   r.dirty=r.bounds.slice();r.finalizing=true
 }
 function compositeStroke(ctx,r,x,y,w,h,source,background){
   const {surface,sx,sy}=source
   const mode=r.erase?27:r.b.compositeMode||0
   const opacity=clamp(r.b.opacity)
   if(mode===0||mode===27||mode===29){
     ctx.save();ctx.clearRect(x,y,w,h)
     if(background)ctx.drawImage(background,x,y,w,h,x,y,w,h)
     ctx.globalCompositeOperation=mode===27?'destination-out':mode===29?'destination-over':'source-over'
     ctx.globalAlpha=opacity;ctx.drawImage(surface,sx,sy,w,h,x,y,w,h);ctx.restore()
   }else{
     const image=background?background.getContext('2d').getImageData(x,y,w,h):ctx.createImageData(w,h)
     const top=surface.getContext('2d').getImageData(sx,sy,w,h)
     compositeInk(mode,image.data,top.data,opacity)
     ctx.putImageData(image,x,y)
   }
 }
 function present(){
   if(frame)cancelAnimationFrame(frame)
   frame=0
   const r=record
   if(r?.art){artPreview(r);return}
   if(r?.region){previewRegion(r);return}
   if(r?.drag?.changed){r.drag.changed=false;renderDrag(r)}
   if(!r?.dirty)return
   const showEdge=r.b?.waterEdge&&(r.finalizing||!r.b.waterEdge.after)
   // Rebuild from the stroke coverage to avoid borders at dirty tile seams.
   const [x,y,x1,y1]=showEdge&&r.bounds?r.bounds:r.dirty,w=x1-x,h=y1-y
   r.dirty=null
   if(r.mixImage){
     mergeMixed(r,onScreen,x,y,w,h,sheet)
     if(showEdge)watercolorEdge(r,onScreen,x,y,w,h)
     clippedRegion(x,y,w,h)
     return
   }
   // A solid coat removes RGB rounding seams without flattening color jitter.
   if(r.color&&!r.colored&&!r.erase&&!r.drag&&!r.clone&&!r.b.jitter?.tip){
     ink.save();ink.globalCompositeOperation='source-atop';ink.fillStyle=r.color
     ink.fillRect(x,y,w,h);ink.restore()
   }
   const source=materialSurface(r,x,y,w,h,mask)
   compositeStroke(onScreen,r,x,y,w,h,source,sheet)
   if(showEdge)watercolorEdge(r,onScreen,x,y,w,h,source)
   clippedRegion(x,y,w,h)
 }
 function tipAt(r){
   const tips=r.rawTips||r.tips,n=tips.length,i=r.index++,k=r.b.patternOrder
   if(n===1&&tips[0]===plain)return plain
   if((k===4||k===5)&&i>=n)return null
   if(n===1)return tips[0]
   if(k===1){const j=i%(2*n-2);return tips[j<n?j:2*n-2-j]}
   if(k===2)return tips[Math.min(i,n-1)]
   if(k===3)return tips[Math.floor((r.random||Math.random)()*n)]
   if(k===5){
     if(!r.order){
       r.order=tips.slice()
       for(let j=n-1;j>0;j--){
         const a=Math.floor((r.random||Math.random)()*(j+1)),tmp=r.order[a]
         r.order[a]=r.order[j];r.order[j]=tmp
       }
     }
     return r.order[i]
   }
   return tips[i%n]
 }
 function brushAngle(b,r,angle){
   const offset=b.rotation+(b.rotationRandom?((r.random||Math.random)()*2-1)*b.rotationRandom:0)
   const orient=b.towardCenter?(r.sprayAngle??0)+Math.PI:
     b.stylusDirection&&r.azimuth!=null?r.azimuth:b.stylusRotation&&r.twist!=null?r.twist:b.followDirection?angle:0
   return offset*Math.PI/180+orient
 }
 function tipTransform(g,r,angle){
   const b=r.b,n=(r.rawTips||r.tips)?.length||1
   const reverse=b.patternOrder===1&&n>1&&(r.index-1)%(2*n-2)>=n
   const flip=k=>k===1||k===2&&(r.random||Math.random)()<.5||k===3&&reverse?-1:1
   g.rotate(brushAngle(b,r,angle)+(r.sprayTurn||0))
   if(b.flipX||b.flipY)g.scale(flip(b.flipX),flip(b.flipY))
   g.imageSmoothingEnabled=!b.pixel
 }
 function spraySpan(r,fx){
   const b=r.b
   return clamp(b.spraySize*(b.spraySync?r.size/Math.max(.1,b.size):1)*fx('spraySize'),.1,10000)
 }
 function scatter(b,width,random=Math.random){
   return width*scale*.5*Math.pow(random(),.5*Math.pow(2,(b.sprayBias||0)/65))
 }
 function pigmentByte(error,i,value){
   // Signed sub-byte carry, local to this stroke. The backing image stays
   // in 8-bit format so compositing and undo see the same rounded pixels.
   if(!error)return Math.round(value)
   const exact=value+error[i]/254,next=clamp(Math.round(exact),0,255)
   error[i]=Math.round((exact-next)*254)
   return next
 }
 // Running color samples each pixel's neighborhood before depositing the dab.
 // Slide premultiplied column sums across the unmodified source. This avoids a
 // radius-squared inner loop and disallows RGB leaking out of transparent pixels.
 function runningGround(r,x0,y0,w,h,radius){
   const {width,height,data}=r.mixImage
   const left=Math.max(0,x0-radius),right=Math.min(width,x0+w+radius)
   const top=Math.max(0,y0-radius),bottom=Math.min(height,y0+h+radius)
   const count=4*(right-left)
   if(!(r.blurColumns?.length>=count))r.blurColumns=new Float64Array(count)
   if(!(r.blurPixels?.length>=w*h*4))r.blurPixels=new Float32Array(w*h*4)
   const col=r.blurColumns,out=r.blurPixels
   col.fill(0,0,count)
   const row=(y,sign)=>{
     for(let k=0,j=4*(y*width+left);k<count;k+=4,j+=4){
       const a=sign*data[j+3]
       col[k]+=data[j]*a;col[k+1]+=data[j+1]*a;col[k+2]+=data[j+2]*a;col[k+3]+=a
     }
   }
   let lo=top,hi=top
   for(let y=y0,i=0;y<y0+h;y++){
     while(hi<bottom&&hi<=y+radius)row(hi++,1)
     while(lo<y-radius)row(lo++,-1)
     let red=0,green=0,blue=0,alpha=0,start=0,end=0
     for(let x=x0;x<x0+w;x++,i+=4){
       while(end<count&&end<4*(x+radius+1-left)){
         red+=col[end];green+=col[end+1];blue+=col[end+2];alpha+=col[end+3];end+=4
       }
       while(start<4*(x-radius-left)){
         red-=col[start];green-=col[start+1];blue-=col[start+2];alpha-=col[start+3];start+=4
       }
       out[i]=alpha?red/alpha:0;out[i+1]=alpha?green/alpha:0;out[i+2]=alpha?blue/alpha:0
       out[i+3]=4*alpha/((end-start)*(hi-lo)*255)
     }
   }
   return out
 }
 function dabMix(r,x,y,p,angle,ribbon=null){
   const b=r.b,fx=name=>influence(r,name,p)
   const pressureSize=r.force?p:fx('size')
   const width=Math.max(b.minPixel?1:0,r.size*pressureSize)
   const thick=clamp(b.thickness*fx('thickness'),.01,10)
   const span=b.spray?spraySpan(r,fx):width
   const ratio=ribbon?1:b.spacing*fx('spacing')
   const spacing=ribbon?ribbon.length:Math.max(1,span*ratio)
   const density=ribbon?1:clamp(b.flow*fx('flow')*fx('opacity'))
   const amount=b.spray?clamp(Math.round(b.sprayDensity*fx('sprayDensity')),1,100):1
   if(!ribbon&&span<.2||density<=0)return spacing
   const mixAmount=clamp(r.mix.amount*fx('mixAmount'),0,1)
   const mixDensity=clamp(r.mix.density*fx('mixDensity'),0,1)
   const mixStretch=clamp(r.mix.stretch,0,1)
   const pureSmudge=!r.nativeMix&&r.mix.amount<=.001&&r.mix.density<=.001
   const blurRadius=r.running?Math.round((b.mixBlurAuto?width*.15:r.mix.blur*fx('mixBlur'))*scale):0
   const stepRatio=clamp(spacing/Math.max(1,span),.05,1)
   const alpha=ribbon?1:dabFlow(b,density,spacing/Math.max(.01,span))
   const profile=ribbon||r.rawTips?null:roundProfile(b,span)
   const mixStep=clamp(stepRatio*(.85+1.9*mixAmount),.05,.65)
   const opacity=clamp(b.opacity,0,1)
   const buf=r.mixImage.data,cw=r.mixImage.width,ch=r.mixImage.height
   // Keep the fractional coverage within the current stroke. With narrow
   // gaps a low-flow wash can add less than half an 8-bit step per dab.
   if(!pureSmudge&&!r.mixError&&alpha*opacity*mixDensity<.04&&mixDensity>0)
     r.mixError=new Int8Array(buf.length)
   const error=r.mixError
   const tex=!ribbon&&r.texAlpha
   const texStrength=tex?clamp(b.textureDensity*fx('texture'),0,1):0

   for(let i=0;i<amount;i++){
     const tip=!ribbon&&r.rawTips?tipAt(r):null
     if(!ribbon&&r.rawTips&&!tip)break
     const pair=ribbon||tip?.colored?r:tipPalette(r,fx)
     const [fgR,fgG,fgB]=ribbon?.rgb??(pair===r?r.fgRgb:hexToRgb(pair.color))
     const sourceRGB=ribbon?.colored||tip?.colored||tip?.duotone
     let x0,y0,x1,y1,bw,bh,dx,dy,maskData=null,analyticCircle=false
     if(ribbon){
       ;({x0,y0,x1,y1,mask:maskData}=ribbon)
       bw=x1-x0;bh=y1-y0
     }else{
       let w=span*scale,h=span*scale
       if(tip){
         const s=span*scale/Math.max(tip.width,tip.height)
         w=tip.width*s*(!b.vertical?thick:1);h=tip.height*s*(!b.vertical?1:thick)
       }else{
         if(!b.vertical)w*=thick;else h*=thick
       }
       dx=x*scale;dy=y*scale
       if(b.spray){
         const az=(r.random||Math.random)()*Math.PI*2,dist=scatter(b,width,r.random)
         r.sprayAngle=az;dx+=Math.cos(az)*dist;dy+=Math.sin(az)*dist
       }
       const radius=Math.ceil(Math.hypot(w,h)*.5*(profile?.outer??1))+2
       x0=Math.max(0,Math.floor(dx-radius));y0=Math.max(0,Math.floor(dy-radius))
       x1=Math.min(cw,Math.ceil(dx+radius));y1=Math.min(ch,Math.ceil(dy+radius))
       bw=x1-x0;bh=y1-y0
       if(bw<=0||bh<=0)continue

       analyticCircle=!tip&&!b.pixel&&Math.abs(thick-1)<.02
       if(!analyticCircle){
         if(stamp.width<bw)stamp.width=bw
         if(stamp.height<bh)stamp.height=bh
         stampCtx.clearRect(0,0,bw,bh)
         stampCtx.save();stampCtx.translate(dx-x0,dy-y0)
         tipTransform(stampCtx,r,angle)
         if(tip)stampCtx.drawImage(tip.duotone?stampInk(r,tip,pair):tip,-w/2,-h/2,w,h)
         else drawRound(stampCtx,r,'#ffffff',w,h,profile)
         stampCtx.restore()
         maskData=stampCtx.getImageData(0,0,bw,bh).data
       }
     }

     const rad=Math.max(.5,span*scale*.5)
     // Pass 1: weighted sample of existing ground color under the dab.
     let sumR=0,sumG=0,sumB=0,sumW=0,sumTip=0
     for(let py=0;py<bh;py++){
       const sy=y0+py,rowOff=(sy*cw+x0)*4,mRow=py*bw*4
       const oy=sy+.5-dy
       for(let px=0;px<bw;px++){
         let tipA
         if(analyticCircle){
           tipA=roundAlpha(profile,Math.hypot(x0+px+.5-dx,oy)/rad)
           if(tipA<=0)continue
         }else{
           tipA=maskData[mRow+px*4+3]/255
           if(tipA<=.004)continue
         }
         sumTip+=tipA
         const di=rowOff+px*4,da=buf[di+3]/255
         if(da>.002){
           const wt=tipA*da
           sumR+=buf[di]*wt;sumG+=buf[di+1]*wt;sumB+=buf[di+2]*wt;sumW+=wt
         }
       }
     }
     if(sumTip<=.001)continue
     const groundCov=clamp(sumW/sumTip,0,1)
     const hasGround=sumW>.001
     if(pureSmudge&&!hasGround&&!r.carry.init)continue
     const gR=hasGround?sumR/sumW:fgR,gG=hasGround?sumG/sumW:fgG,gB=hasGround?sumB/sumW:fgB

     // Pass 2: update brush loaded pigment (carry) according to CSP paint amount & color stretch.
     const carry=r.carry
     const local=r.running&&blurRadius>0&&(mixAmount<1||mixDensity<1)?
       runningGround(r,x0,y0,bw,bh,blurRadius):null
     const retained=r.running&&carry.init?mixStretch*(1-mixAmount)*(.8+.2*mixStretch):0
     const oldR=carry.r,oldG=carry.g,oldB=carry.b
     if(r.nativeMix){
       const type=b.mixMode
       const share=type===0?mixAmount*mixAmount:type===2?mixAmount**2.5:mixAmount
       // Use the alpha-weighted ground color. On a transparent area a
       // reduced amount of paint still carries the original pigment.
       const input=share+(1-share)*groundCov
       const pick=input>0?(1-share)*groundCov/input:0
       const [red,green,blue]=mixRgb(fgR,fgG,fgB,gR,gG,gB,pick,r.mix.perceptual,r.mix.linearity)
       const hold=carry.init?mixStretch*(1-share)*(.8+.2*mixStretch):0
       const load=type===2?1:mixDensity+(1-mixDensity)*groundCov
       if(hold){
         const [rr,gg,bb]=mixRgb(red,green,blue,carry.r,carry.g,carry.b,hold,r.mix.perceptual,r.mix.linearity)
         carry.r=rr;carry.g=gg;carry.b=bb;carry.a=load+(carry.a-load)*hold
       }else{
         carry.r=red;carry.g=green;carry.b=blue;carry.a=load
       }
       carry.init=true
     }else if(!carry.init){
       carry.init=true
       if(pureSmudge){
         carry.r=gR;carry.g=gG;carry.b=gB;carry.a=groundCov
       }else{
         carry.r=fgR;carry.g=fgG;carry.b=fgB;carry.a=Math.max(mixDensity,.12)
         if(hasGround){
           const pick=clamp((1-mixAmount*.82)*groundCov*.75,0,.92)
           const [mr,mg,mb]=mixRgb(carry.r,carry.g,carry.b,gR,gG,gB,pick,r.mix.perceptual,r.mix.linearity)
           carry.r=mr;carry.g=mg;carry.b=mb
         }
       }
     }else if(pureSmudge){
       if(hasGround){
         const absorb=clamp((1-mixStretch*.86)*groundCov*.65+.08*groundCov,0,1)
         const [mr,mg,mb]=mixRgb(carry.r,carry.g,carry.b,gR,gG,gB,absorb,r.mix.perceptual,r.mix.linearity)
         carry.r=mr;carry.g=mg;carry.b=mb
         carry.a=Math.max(carry.a*(.85+mixStretch*.14),groundCov)
       }else{
         carry.a*=clamp(.72+mixStretch*.265,.5,.985)
       }
     }else{
       if(hasGround){
         const absorb=clamp((1-mixStretch*.7)*(1-mixAmount*.45)*groundCov*clamp(stepRatio*3.4,.12,.68),0,.75)
         const [mr,mg,mb]=mixRgb(carry.r,carry.g,carry.b,gR,gG,gB,absorb,r.mix.perceptual,r.mix.linearity)
         carry.r=mr;carry.g=mg;carry.b=mb
       }
       const reload=clamp(mixAmount*(1-mixStretch*.76)*clamp(stepRatio*2.2,.06,.45),0,.65)
       if(reload>.001){
         const [mr,mg,mb]=mixRgb(carry.r,carry.g,carry.b,fgR,fgG,fgB,reload,r.mix.perceptual,r.mix.linearity)
         carry.r=mr;carry.g=mg;carry.b=mb
       }
       carry.a=Math.max(mixDensity,.12)
     }
     if(pureSmudge&&carry.a<.005&&!hasGround)continue

     // Pass 3: blend loaded pigment onto pixels in the dab bounding box.
     const baseR=Math.round(carry.r),baseG=Math.round(carry.g),baseB=Math.round(carry.b)
     const pigment=sourceRGB?(hasGround?mixAmount:1):0
     const running=r.running
     for(let py=0;py<bh;py++){
       const sy=y0+py,rowOff=(sy*cw+x0)*4,mRow=py*bw*4
       const oy=sy+.5-dy
       for(let px=0;px<bw;px++){
         let tipA
         if(analyticCircle){
           tipA=roundAlpha(profile,Math.hypot(x0+px+.5-dx,oy)/rad)
           if(tipA<=0)continue
         }else{
           tipA=maskData[mRow+px*4+3]/255
           if(tipA<=.004)continue
         }
         const deposited=!tex?tipA*alpha:b.texturePerDab?
           texturedDab(b.textureMode,tipA,alpha,grainAt(r,x0+px,sy),texStrength):
           textureCoverage(b.textureMode,tipA*alpha,grainAt(r,x0+px,sy),texStrength)
         if(deposited<=0)continue
         const m=clamp(deposited*opacity,0,1)
         const di=rowOff+px*4,dstA=buf[di+3]/255
         if(r.coverage){const i=di>>2;r.coverage[i]+=(255-r.coverage[i])*clamp(deposited)}
         const sample=mRow+px*4
         let cr=pigment?clamp(baseR+(maskData[sample]-fgR)*pigment,0,255):baseR
         let cg=pigment?clamp(baseG+(maskData[sample+1]-fgG)*pigment,0,255):baseG
         let cb=pigment?clamp(baseB+(maskData[sample+2]-fgB)*pigment,0,255):baseB
         let coverage=groundCov
         if(running){
           coverage=local?local[sample+3]:dstA
           const weight=(1-mixAmount)*coverage
           const pick=weight/Math.max(.000001,mixAmount+weight)
           const under=local||buf,k=local?sample:di
           cr=sourceRGB?maskData[sample]:fgR;cg=sourceRGB?maskData[sample+1]:fgG;cb=sourceRGB?maskData[sample+2]:fgB
           if(pick&&r.mix.perceptual){
             ;[cr,cg,cb]=mixRgb(cr,cg,cb,under[k],under[k+1],under[k+2],pick,true,r.mix.linearity)
           }else if(pick){
             cr+=(under[k]-cr)*pick;cg+=(under[k+1]-cg)*pick;cb+=(under[k+2]-cb)*pick
           }
           if(retained){
             cr+=(oldR-cr)*retained;cg+=(oldG-cg)*retained;cb+=(oldB-cb)*retained
           }
         }
         if(r.smear){
           const layer=r.smear,coverage=deposited*carry.a,previous=layer[di+3]*(1-coverage)/255
           const result=previous+coverage
           if(result<=0)continue
           layer[di]=(previous*layer[di]+coverage*cr)/result
           layer[di+1]=(previous*layer[di+1]+coverage*cg)/result
           layer[di+2]=(previous*layer[di+2]+coverage*cb)/result
           layer[di+3]=pigmentByte(error,di+3,255*result)
         }else if(r.nativeMix){
           // Color mixing weights the two pigments before applying stroke
           // opacity. Density controls alpha separately from the RGB ratio.
           const load=running?mixDensity+(1-mixDensity)*(.5*coverage+.5*dstA):carry.a
           const add=deposited*load
           const next=pigmentByte(error,di+3,255*(dstA*(1-deposited)+add))
           if(!next){buf[di+3]=0;continue}
           const tint=add/Math.max(.00001,add+dstA)
           if(!dstA){
             buf[di]=cr;buf[di+1]=cg;buf[di+2]=cb
           }else if(r.mix.perceptual){
             const [red,green,blue]=mixRgb(buf[di],buf[di+1],buf[di+2],cr,cg,cb,tint,true,r.mix.linearity)
             buf[di]=red;buf[di+1]=green;buf[di+2]=blue
           }else{
             buf[di]=pigmentByte(error,di,buf[di]+(cr-buf[di])*tint)
             buf[di+1]=pigmentByte(error,di+1,buf[di+1]+(cg-buf[di+1])*tint)
             buf[di+2]=pigmentByte(error,di+2,buf[di+2]+(cb-buf[di+2])*tint)
           }
           buf[di+3]=next
         }else if(pureSmudge){
           const pull=clamp(m*carry.a*(.38+.54*mixStretch),0,1)
           if(pull<=.002)continue
           if(dstA<=.002){
             if(mixStretch>.04){
               buf[di]=cr;buf[di+1]=cg;buf[di+2]=cb;buf[di+3]=Math.round(pull*255)
             }
           }else{
             const outA=dstA+pull*(1-dstA)
             const bt=clamp(pull/Math.max(.001,outA),0,1)
             const [mr,mg,mb]=mixRgb(buf[di],buf[di+1],buf[di+2],cr,cg,cb,bt,r.mix.perceptual,r.mix.linearity)
             buf[di]=mr;buf[di+1]=mg;buf[di+2]=mb;buf[di+3]=Math.round(outA*255)
           }
         }else{
           if(!m)continue
           const next=pigmentByte(error,di+3,buf[di+3]+m*mixDensity*(255-buf[di+3]))
           if(!next)continue
           if(!dstA){
             buf[di]=cr;buf[di+1]=cg;buf[di+2]=cb
           }else{
             const bt=clamp(tipA*opacity*Math.max(.12,mixDensity)*Math.min(alpha,mixStep)/(next/255),0,.85)
             if(error&&!r.mix.perceptual){
               buf[di]=pigmentByte(error,di,buf[di]+(cr-buf[di])*bt)
               buf[di+1]=pigmentByte(error,di+1,buf[di+1]+(cg-buf[di+1])*bt)
               buf[di+2]=pigmentByte(error,di+2,buf[di+2]+(cb-buf[di+2])*bt)
             }else{
               const [mr,mg,mb]=mixRgb(buf[di],buf[di+1],buf[di+2],cr,cg,cb,bt,r.mix.perceptual,r.mix.linearity)
               buf[di]=mr;buf[di+1]=mg;buf[di+2]=mb
             }
           }
           buf[di+3]=next
         }
       }
     }
     r.dirty=bounds(r.dirty,x0,y0,x1,y1)
     r.bounds=bounds(r.bounds,x0,y0,x1,y1)
   }
   return spacing
 }
 function dab(r,x,y,p,angle){
   if(!r.mirrors)return singleDab(r,x,y,p,angle)
   // Keep each reflected tip in the same position of the material sequence.
   // Mixing uses an independent paint load for each direction.
   const index=r.index
   let spacing=1
   for(let i=0;i<r.mirrors.length;i++){
     const m=r.mirrors[i],pt=geo.transform(m,{x,y})
     r.index=index
     if(r.carries)r.carry=r.carries[i]
     const theta=Math.atan2(m.b*Math.cos(angle)+m.d*Math.sin(angle),m.a*Math.cos(angle)+m.c*Math.sin(angle))
     r.flip=m.a*m.d-m.b*m.c<0
     spacing=singleDab(r,pt.x,pt.y,p,theta)
   }
   return spacing
 }
 function singleDab(r,x,y,p,angle){
   if(r.b.sprayDirection)r.sprayTurn=brushAngle(r.b.sprayDirection,r,angle)
   if(r.mixImage)return dabMix(r,x,y,p,angle)
   const output=r.output||ink
   const b=r.b,fx=name=>influence(r,name,p)
   if(r.pattern)r.textureResponse=fx('texture')
   const pressureSize=r.force?p:fx('size')
   const width=Math.max(b.minPixel?1:0,r.size*pressureSize)
   const thick=clamp(b.thickness*fx('thickness'),.01,10)
   const span=b.spray?spraySpan(r,fx):width
   const spacing=Math.max(1,span*b.spacing*fx('spacing'))
   const density=clamp(b.flow*fx('flow')*fx('opacity'))
   const amount=b.spray?clamp(Math.round(b.sprayDensity*fx('sprayDensity')),1,100):1
   if(span<.01||density<=0)return spacing
   const alpha=dabFlow(b,density,spacing/Math.max(.01,span))
   const profile=r.tips[0]===plain?roundProfile(b,span):null
   for(let i=0;i<amount;i++){
     const tip=tipAt(r)
     if(!tip)break
     const size=span*scale/Math.max(tip.width,tip.height)
     let w=tip.width*size*(!b.vertical?thick:1),h=tip.height*size*(!b.vertical?1:thick)
     let dx=x*scale,dy=y*scale
     if(b.spray){
       const azimuth=(r.random||Math.random)()*Math.PI*2,dist=scatter(b,width,r.random)
       r.sprayAngle=azimuth;dx+=Math.cos(azimuth)*dist;dy+=Math.sin(azimuth)*dist
     }
     if(b.pixel){dx=Math.round(dx);dy=Math.round(dy);w=Math.max(1,Math.round(w));h=Math.max(1,Math.round(h))}
     const radius=Math.ceil(Math.hypot(w,h)*.5*(profile?.outer??1))+2
     const x0=Math.max(0,Math.floor(dx-radius)),y0=Math.max(0,Math.floor(dy-radius))
     const x1=Math.min(output.canvas.width,Math.ceil(dx+radius)),y1=Math.min(output.canvas.height,Math.ceil(dy+radius))
     if(x1<=x0||y1<=y0)continue
     const patch=!!(r.pattern&&b.texturePerDab||b.darken)
     const bw=x1-x0,bh=y1-y0
     let g=output
     if(patch){
       if(stamp.width<bw)stamp.width=bw
       if(stamp.height<bh)stamp.height=bh
       g=stampCtx;g.clearRect(0,0,bw,bh)
     }
     g.save();g.translate(dx-(patch?x0:0),dy-(patch?y0:0))
     tipTransform(g,r,angle)
     if(r.flip)g.scale(1,-1)
     const paperFirst=r.pattern&&b.texturePerDab&&b.textureMode===9
     g.globalAlpha=paperFirst?1:alpha
     const vary=r.vary&&!tip.colored&&!r.erase&&!r.clone
     const pair=vary?tipPalette(r,fx):r
     if(profile)drawRound(g,r,pair.color,w,h,profile)
     else{
       const mark=vary?stampInk(r,tip,pair):tip
       g.drawImage(mark,-w/2,-h/2,w,h)
     }
     g.restore()
     if(patch){
       if(r.pattern&&b.texturePerDab)grainPatch(r,g,x0,y0,bw,bh,clamp(b.textureDensity*r.textureResponse),paperFirst?alpha:1)
       if(b.darken){
         const incoming=g.getImageData(0,0,bw,bh).data
         const under=output.getImageData(x0,y0,bw,bh),dst=under.data
         for(let j=3;j<dst.length;j+=4)if(incoming[j]){
           for(let k=j-3;k<j;k++)dst[k]=dst[j]?Math.min(dst[k],incoming[k]):incoming[k]
           dst[j]=Math.max(dst[j],incoming[j])
         }
         output.putImageData(under,x0,y0)
       }else output.drawImage(stamp,0,0,bw,bh,x0,y0,bw,bh)
     }
     r.dirty=bounds(r.dirty,x0,y0,x1,y1)
     r.bounds=bounds(r.bounds,x0,y0,x1,y1)
   }
   return spacing
 }
 // Use unfiltered pen positions to retain deliberate turns and pen lift.
 // Feeding the stabilized path back into these tests rounds off the corner
 // and invents motion after the stylus has stopped moving.
 function freehandInput(r,e,x,y,p){
   const prev=r.input
   if(!prev){r.input={x,y,p,time:e.timeStamp};return}
   const dx=x-prev.x,dy=y-prev.y,len=Math.hypot(dx,dy)
   if(len<.01)return
   const ux=dx/len,uy=dy/len
   if(r.b.sharpenCorner&&Math.min(prev.len,len)*view.zoom>=1&&prev.ux*ux+prev.uy*uy<.1){
     if(Math.hypot(r.last.x-prev.x,r.last.y-prev.y)>.01)plot(r,prev.x,prev.y,prev.p)
     if(r.trail?.length)r.trail.at(-1).corner=true
   }
   const elapsed=e.timeStamp-prev.time
   if(elapsed>0){
     const speed=len*1000/elapsed
     if(r.b.taper?.speed||r.second?.b.taper?.speed){
       r.startSpeed??=speed;r.endSpeed=speed
       if(r.second){r.second.startSpeed=r.startSpeed;r.second.endSpeed=speed}
     }
     if(r.pen&&r.b.stickness){
       const drop=prev.p-p
       r.flick=drop>0&&elapsed<=100?{ux,uy,speed,drop:drop+(r.flick?.drop||0)}:null
     }
   }
   r.input={x,y,p,time:e.timeStamp,ux,uy,len}
 }
 function taperLift(r,e){
   const f=r.flick
   if(!f||f.drop<.03||e.timeStamp-r.input.time>100||!(e.clientX||e.clientY))return
   // Estimate the travel of a flexible nib for at most 40 ms. Shrink the
   // footprint along that distance, without feeding zero to inverted curves.
   const distance=Math.min(96,3*r.size+10,f.speed*.04)*r.b.stickness/100
   const {x,y,p}=r.last
   const to={x:x+distance*f.ux,y:y+distance*f.uy}
   const end=r.trace?r.trace(to):to,length=Math.hypot(end.x-x,end.y-y)
   if(length<.1||length>distance*1.5)return
   for(const tip of r.second?[r,r.second]:[r])
     tip.lift={size:tip.size,start:tip.distance,length}
   if(r.trail?.length)r.trail.at(-1).corner=true
   plot(r,end.x,end.y,p)
 }
 function sample(r,e){
   const pt=sheetPoint(e.clientX-r.box.left,e.clientY-r.box.top)
   const {x,y}=r.trace?r.trace(pt):pt
   sampleDevice(r,e,x,y)
   const raw=r.pen?clamp(e.pressure):1
   const p=r.pen?clamp(response(r.curve,raw)):1
   r.p=p;r.raw=raw
   if(r.drag){
     r.drag.end={x,y};r.drag.shift=e.shiftKey;r.drag.changed=true
   }else if(r.warp){
     const prev=r.last
     if(prev){
       const dx=x-prev.x,dy=y-prev.y,len=Math.hypot(dx,dy)
       if(len>.001){
         const width=r.size*(r.force?p:response(r.b.pressure.size,p))
         const count=clamp(Math.ceil(len/Math.max(.75,width*.065)),1,512)
         for(let i=1;i<=count;i++){
           const f=i/count
           warpDab(r,prev.x+dx*f,prev.y+dy*f,dx/count,dy/count,prev.p+(p-prev.p)*f,e.altKey)
         }
         r.moved=performance.now()
       }
     }else warpDab(r,x,y,0,0,p,e.altKey)
     r.last={x,y,p}
   }else{
     if(!e.release&&(r.b.sharpenCorner||r.pen&&r.b.stickness||r.b.taper?.speed||r.second?.b.taper?.speed))
       freehandInput(r,e,x,y,p)
     if(r.last&&r.b.stabilization&&!e.release){
       const velocity=Math.min(1,(r.speed||0)/1600)
       let strength=r.b.stabilization
       if(r.b.stabilizeBySpeed){
         if(r.b.stabilizeMode)strength*=1-.7*velocity
         else if(strength<30)strength=Math.min(30,strength*(1+.65*(1-velocity)))
       }
       const gain=1/(1+strength*.022)
       plot(r,r.last.x+(x-r.last.x)*gain,r.last.y+(y-r.last.y)*gain,p)
     }else plot(r,x,y,p)
   }
 }
 // Measured from isolated CSP stamps at 5% minimum. The pen-up pass
 // knows the complete path, so percentages and the end distance are exact.
 function taperAt(r,distance){
   if(r.lift)r.size=r.lift.size*clamp(1-(distance-r.lift.start)/r.lift.length)
   const t=r.b.taper
   if(!t)return
   const length=r.totalLength
   if(length==null||length<.1){r.edge=1;return}
   // Slow movement weakens the effect. Use independent endpoint velocities
   // so that speeding up halfway through a stroke cannot redraw its start.
   const weight=speed=>t.speed?clamp((speed??r.speed??1000)/1000):1
   if(t.mode===2){r.edge=t.end?clamp(1-distance/t.end*weight(r.startSpeed)):1;return}
   const scaleBy=t.mode===1?length:1
   const start=t.start?distance/(t.start*scaleBy):1
   const end=t.end?(length-distance)/(t.end*scaleBy):1
   const ramp=(fraction,speed)=>1-(1-Math.sin(Math.PI*.5*clamp(fraction)))*weight(speed)
   r.edge=Math.min(ramp(start,r.startSpeed),ramp(end,r.endSpeed))
 }
 function beginReplay(r){
   if(r.drag||r.warp||r.clone||r.b.continuous||r.second?.b.continuous||!(r.b.taper||r.second?.b.taper||r.b.correction))return
   r.trail=[]
   const first=(Math.random()*4294967296)>>>0
   let seed=first
   r.rewind=()=>{seed=first}
   r.random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
   if(r.second)r.second.random=r.random
 }
 function correctedTrail(points,c){
   if(!c?.amount||points.length<3)return points
   const span=clamp(Math.round(c.amount*.13),1,13),power=c.amount/100
   return points.map((pt,i)=>{
     if(!i||i===points.length-1||pt.corner)return pt
     let radius=Math.min(i,span,points.length-1-i)
     for(let k=1;k<radius;k++)if(points[i-k].corner||points[i+k].corner){radius=k;break}
     let x=0,y=0,total=0
     for(let j=-radius;j<=radius;j++){
       const w=c.bezier?radius+1-Math.abs(j):1
       x+=points[i+j].x*w;y+=points[i+j].y*w;total+=w
     }
     const amount=clamp(power*(c.bySpeed?1+Math.min(1,(pt.speed||0)/1300):1)*(c.byScale?1/Math.sqrt(view.zoom):1))
     return {...pt,x:pt.x+(x/total-pt.x)*amount,y:pt.y+(y/total-pt.y)*amount}
   })
 }
 function replayStroke(r,background){
   if(!r.trail||r.trail.length<2)return
   const points=correctedTrail(r.trail,r.b.correction)
   r.trail=null
   let length=0
   for(let i=1;i<points.length;i++)length+=Math.hypot(points[i].x-points[i-1].x,points[i].y-points[i-1].y)
   if(length<.1)return
   // The union with the original bounds removes any discarded wet preview.
   if(r.bounds)r.dirty=r.bounds.slice()
   r.rewind()
   for(const tip of r.second?[r,r.second]:[r]){
     if(tip.mixImage){
       const {width,height}=tip.mixImage
       tip.mixImage=background.getContext('2d').getImageData(0,0,width,height)
       tip.mixError=null;tip.coverage?.fill(0);tip.smear?.fill(0)
       tip.carry={init:false,r:0,g:0,b:0,a:0}
       if(tip.carries)tip.carries=tip.carries.map(()=>({...tip.carry}))
     }else{
       const g=tip.output||ink
       g.clearRect(0,0,g.canvas.width,g.canvas.height)
     }
     tip.index=0;tip.last=null;tip.distance=0;tip.totalLength=length
     if(tip.lift)tip.lift.start=length-tip.lift.length
     tip.order=null;tip.ribbonPoint=null;tip.ribbonTile=null;tip.ribbonEnded=false
     tip.ribbonImage=null
   }
   for(const q of points){
     r.speed=q.speed;r.tilt=q.tilt;r.azimuth=q.azimuth;r.twist=q.twist
     plot(r,q.x,q.y,q.p)
   }
 }
 function continueSpray(r){
   if(r!==record||!r.last)return
   for(const tip of r.second?[r,r.second]:[r]){
     if(!tip.b.continuous||tip.b.ribbon||!tip.last)continue
     const {x,y,p}=tip.last
     dab(tip,x,y,p,tip.lineAngle||0)
     if(tip!==r&&tip.dirty){
       r.dirty=bounds(r.dirty,...tip.dirty)
       r.bounds=bounds(r.bounds,...tip.dirty);tip.dirty=null
     }
   }
   if(r.dirty&&!frame)frame=requestAnimationFrame(present)
   r.timer=setTimeout(()=>continueSpray(r),36)
 }
 // A ribbon advances by distance along its centreline. Two triangles share
 // each pair of cross-sections. Half-open scanlines keep seams from receiving
 // two coats, including at piece boundaries and on reflected rulers.
 function ribbonTile(r,p,turn){
   const raw=tipAt(r)
   if(!raw)return null
   const b=r.b,n=(r.rawTips||r.tips).length,fx=k=>influence(r,k,p)
   const pair=raw.colored?r:tipPalette(r,fx)
   const tip=raw.duotone?stampInk(r,raw,pair):raw
   const cache=r.ribbonTips??=new WeakMap()
   if(raw.duotone||!cache.has(tip)){
     const g=tip.getContext('2d',{willReadFrequently:true})
     cache.set(tip,g.getImageData(0,0,tip.width,tip.height).data)
   }
   const back=b.patternOrder===1&&n>1&&(r.index-1)%(2*n-2)>=n
   const flip=k=>k===1||k===2&&(r.random||Math.random)()<.5||k===3&&back
   return {pixels:cache.get(tip),w:tip.width,h:tip.height,colored:!!tip.colored,
     rgb:hexToRgb(pair.color),flipX:flip(b.flipX),flipY:flip(b.flipY),turn,
     aspect:turn%2?tip.width/tip.height:tip.height/tip.width,phase:0}
 }
 function ribbonSection(r,x,y,p,turn){
   const b=r.b,fx=k=>influence(r,k,p)
   const size=Math.max(b.minPixel?1:0,r.size*(r.force?p:fx('size')))*scale
   const thickness=clamp(b.thickness*fx('thickness'),.01,10)
   const across=!!b.vertical===!!(turn%2)
   const texture=r.texAlpha?fx('texture'):1
   r.textureResponse=texture
   return {x:x*scale,y:y*scale,p,width:size*(across?thickness:1),
     unit:Math.max(.2,size*(across?1:thickness)),texture,
     flow:clamp(b.flow*fx('flow')*fx('opacity'))}
 }
 function ribbonLine(r,x,y,p){
   const turn=((Math.round((r.b.rotation||0)/90)%4)+4)%4
   const prev=r.ribbonPoint
   const length=prev?Math.hypot(x*scale-prev.x,y*scale-prev.y):0
   if(prev&&length<.001)return
   r.distance=(r.distance||0)+length/scale
   taperAt(r,r.distance)
   const next=ribbonSection(r,x,y,p,turn)
   r.last={x,y,p};r.ribbonPoint=next
   if(!prev||r.ribbonEnded)return
   const nx=(next.y-prev.y)/length,ny=(prev.x-next.x)/length
   if(prev.nx==null||prev.nx*nx+prev.ny*ny<-.25){prev.nx=nx;prev.ny=ny}
   next.nx=nx;next.ny=ny
   const startWidth=prev.width/2,endWidth=next.width/2
   const vertex=(t,side,phase)=>{
     const a=(1-t)*startWidth*side,b=t*endWidth*side
     return {x:prev.x+(next.x-prev.x)*t+a*prev.nx+b*nx,
       y:prev.y+(next.y-prev.y)*t+a*prev.ny+b*ny,
       u:(side+1)*.5,v:phase,flow:prev.flow+(next.flow-prev.flow)*t,
       texture:prev.texture+(next.texture-prev.texture)*t}
   }
   // Integrate ds / brush size. A pressure change stretches the design
   // continuously instead of resetting the tile at an input event.
   const slope=(next.unit-prev.unit)/length,logRatio=Math.log(next.unit/prev.unit)
   const advance=Math.abs(logRatio)<1e-5?length/prev.unit:logRatio/slope
   let t=0,dist=0
   for(let part=0;part<8192&&dist<advance-1e-8;part++){
     const tile=r.ribbonTile??=ribbonTile(r,p,turn)
     if(!tile){r.ribbonEnded=true;return}
     const period=Math.max(tile.aspect,.35*advance/length)
     const take=Math.min(advance-dist,(1-tile.phase)*period)
     const end=Math.min(1,tile.phase+take/period)
     dist+=take
     const stop=clamp(Math.abs(logRatio)<1e-5?dist/advance:
       Math.expm1(slope*dist)*prev.unit/(next.unit-prev.unit))
     const quad=[vertex(t,-1,tile.phase),vertex(t,1,tile.phase),vertex(stop,1,end),vertex(stop,-1,end)]
     if(r.mirrors){
       for(let i=0;i<r.mirrors.length;i++){
         const m=r.mirrors[i]
         if(r.carries)r.carry=r.carries[i]
         ribbonPiece(r,tile,quad.map(q=>({...q,x:m.a*q.x+m.c*q.y+m.e*scale,
           y:m.b*q.x+m.d*q.y+m.f*scale})),length*(stop-t),p)
       }
     }else ribbonPiece(r,tile,quad,length*(stop-t),p)
     tile.phase=end
     if(end>=1-1e-8)r.ribbonTile=null
     t=stop
   }
 }
 function ribbonPiece(r,tile,points,length,p){
   const b=r.b,g=r.output||ink,dest=r.mixImage||g.canvas
   const xs=points.map(k=>k.x),ys=points.map(k=>k.y)
   const x0=Math.max(0,Math.floor(Math.min(...xs))),x1=Math.min(dest.width,Math.ceil(Math.max(...xs)))
   const y0=Math.max(0,Math.floor(Math.min(...ys))),y1=Math.min(dest.height,Math.ceil(Math.max(...ys)))
   if(x1<=x0||y1<=y0)return
   const bw=x1-x0,bh=y1-y0,src=tile.pixels,sw=tile.w,sh=tile.h
   let pixels
   if(r.mixImage){
     if(!r.ribbonMask||r.ribbonMask.length<bw*bh*4)r.ribbonMask=new Uint8ClampedArray(bw*bh*4)
     pixels=r.ribbonMask;pixels.fill(0,0,bw*bh*4)
   }else{
     r.ribbonImage??=g.createImageData(dest.width,dest.height)
     pixels=r.ribbonImage.data
   }
   let hit=false
   const paint=(x,y,u,v,flow,texture)=>{
     let a=u,c=v
     if(tile.turn===1){a=v;c=1-u}
     else if(tile.turn===2){a=1-u;c=1-v}
     else if(tile.turn===3){a=1-v;c=u}
     const tx=clamp((tile.flipX?1-a:a)*sw-.5,0,sw-1)
     const ty=clamp((tile.flipY?1-c:c)*sh-.5,0,sh-1)
     const ix=Math.floor(tx),iy=Math.floor(ty),fx=tx-ix,fy=ty-iy
     const i=(iy*sw+ix)*4,j=ix+1<sw?i+4:i,d=iy+1<sh?sw*4:0
     const a0=src[i+3]*(1-fx)*(1-fy),a1=src[j+3]*fx*(1-fy)
     const a2=src[i+d+3]*(1-fx)*fy,a3=src[j+d+3]*fx*fy
     const total=a0+a1+a2+a3
     if(total<.5)return
     const alpha=(r.texAlpha&&(b.texturePerDab||r.mixImage))?
       texturedDab(b.textureMode,total/255,flow,grainAt(r,x,y),clamp(b.textureDensity*texture)):total*flow/255
     if(alpha<.5/255)return
     hit=true
     if(r.mixImage){
       const k=((y-y0)*bw+x-x0)*4
       pixels[k+3]=alpha*255
       if(tile.colored)for(let n=0;n<3;n++)pixels[k+n]=(src[i+n]*a0+src[j+n]*a1+src[i+d+n]*a2+src[j+d+n]*a3)/total
       return
     }
     const k=(y*dest.width+x)*4,under=pixels[k+3]/255
     const out=b.darken?Math.max(under,alpha):alpha+under*(1-alpha)
     for(let n=0;n<3;n++){
       const color=tile.colored?(src[i+n]*a0+src[j+n]*a1+src[i+d+n]*a2+src[j+d+n]*a3)/total:tile.rgb[n]
       pixels[k+n]=!under?color:b.darken?Math.min(pixels[k+n],color):
         (color*alpha+pixels[k+n]*under*(1-alpha))/out
     }
     pixels[k+3]=out*255
   }
   const triangle=(a,b,c)=>{
     if(b.y<a.y)[a,b]=[b,a]
     if(c.y<b.y)[b,c]=[c,b]
     if(b.y<a.y)[a,b]=[b,a]
     const bottom=Math.min(y1,Math.ceil(c.y-.5))
     for(let y=Math.max(y0,Math.ceil(a.y-.5));y<bottom;y++){
       const center=y+.5
       const s=center<b.y?a:b,t=center<b.y?b:c
       const k=(center-a.y)/(c.y-a.y),q=(center-s.y)/(t.y-s.y)
       const xA=a.x+(c.x-a.x)*k,xB=s.x+(t.x-s.x)*q
       const left=Math.max(x0,Math.ceil(Math.min(xA,xB)-.5))
       const right=Math.min(x1,Math.ceil(Math.max(xA,xB)-.5))
       if(right<=left)continue
       const u=a.u+(c.u-a.u)*k,v=a.v+(c.v-a.v)*k
       const flow=a.flow+(c.flow-a.flow)*k,texture=a.texture+(c.texture-a.texture)*k
       const du=s.u+(t.u-s.u)*q-u,dv=s.v+(t.v-s.v)*q-v
       const df=s.flow+(t.flow-s.flow)*q-flow,dt=s.texture+(t.texture-s.texture)*q-texture
       for(let x=left;x<right;x++){
         const m=(x+.5-xA)/(xB-xA)
         paint(x,y,u+du*m,v+dv*m,flow+df*m,texture+dt*m)
       }
     }
   }
   triangle(points[0],points[1],points[2]);triangle(points[0],points[2],points[3])
   if(!hit)return
   if(r.mixImage)dabMix(r,0,0,p,0,{x0,y0,x1,y1,mask:pixels,rgb:tile.rgb,colored:tile.colored,length:length/scale})
   else{
     r.dirty=bounds(r.dirty,x0,y0,x1,y1)
     r.bounds=bounds(r.bounds,x0,y0,x1,y1)
   }
 }
 function plot(r,x,y,p){
   if(r.trail){
     if(r.trail.length<65536)r.trail.push({x,y,p,speed:r.speed,tilt:r.tilt,azimuth:r.azimuth,twist:r.twist})
     else r.trail=null
   }
   r.p=p
   if(r.second){
     r.second.tilt=r.tilt;r.second.speed=r.speed;r.second.azimuth=r.azimuth;r.second.twist=r.twist
     plot(r.second,x,y,p)
     if(r.second.dirty){
       r.dirty=bounds(r.dirty,...r.second.dirty)
       r.bounds=bounds(r.bounds,...r.second.dirty)
       r.second.dirty=null
     }
   }
   if(r.b.ribbon&&!r.drag&&!r.clone&&(r.rawTips||r.tips)?.length)return ribbonLine(r,x,y,p)
   const prev=r.last
   if(!prev){r.distance=0;taperAt(r,0);r.until=dab(r,x,y,p,0)}
   else{
     const dx=x-prev.x,dy=y-prev.y,len=Math.hypot(dx,dy),angle=Math.atan2(dy,dx)
     // Resample by distance, including across batches of coalesced pen input.
     // Keep the fractional gap instead of adding a new dot for every event.
     if(len>0){
       r.lineAngle=angle
       for(let step=0;r.until<=len&&step<8192;step++){
         taperAt(r,r.distance+r.until)
         const t=r.until/len
         r.until+=dab(r,prev.x+dx*t,prev.y+dy*t,prev.p+(p-prev.p)*t,angle)
       }
       r.until=Math.max(0,r.until-len)
       r.distance+=len
     }else if(Math.abs(prev.p-p)>.001)dab(r,x,y,p,angle)
   }
   r.last={x,y,p}
 }
 function selectModeFor(e){
   return e.shiftKey&&e.altKey?3:e.altKey?2:e.shiftKey?1:selectionMode
 }
 function indexAt(p){
   const x=Math.floor(p.x*scale),y=Math.floor(p.y*scale)
   return x>=0&&x<canvas.width&&y>=0&&y<canvas.height?x+y*canvas.width:-1
 }
 function addFillSeed(r,p){
   const i=indexAt(p)
   if(i>=0&&i!==r.lastSeed){
     r.seeds.push(i);r.lastSeed=i
     if(r.mirrors)for(let k=1;k<r.mirrors.length;k++){
       const v=indexAt(geo.transform(r.mirrors[k],p))
       if(v>=0&&v!==i)r.seeds.push(v)
     }
   }
 }
 function prepareGuide(){
   guide.hidden=false
   const g=guideCtx
   g.setTransform(1,0,0,1,0,0);g.clearRect(0,0,guide.width,guide.height)
   g.scale(scale,scale);g.lineWidth=1/view.zoom
   g.lineCap=g.lineJoin='round'
   return g
 }
 function endGuide(){
   guide.hidden=true;edge.style.transform='';redraw();positionLauncher()
 }
 function pathFrom(points,close){
   const path=new Path2D()
   if(points.length){
     path.moveTo(points[0].x,points[0].y)
     for(let i=1;i<points.length;i++)path.lineTo(points[i].x,points[i].y)
     if(close)path.closePath()
   }
   return path
 }
 function regionOutline(points,close,subtract=false){
   const g=prepareGuide(),path=pathFrom(points,close)
   if(points.length<2)return
   g.save()
   g.fillStyle=subtract?'#ff735326':'#42cd9b2b';g.fill(path,'evenodd')
   g.strokeStyle='#182923eb';g.lineWidth=2/view.zoom;g.stroke(path)
   g.lineWidth=1/view.zoom;g.strokeStyle='#fff';g.setLineDash([4/view.zoom,3/view.zoom]);g.stroke(path)
   g.restore()
 }
 function alphaOf(c,aa=true,w=canvas.width,h=canvas.height){
   const p=c.getImageData(0,0,w,h).data
   const a=new Uint8Array(w*h)
   for(let i=0;i<a.length;i++)a[i]=aa?p[i*4+3]:p[i*4+3]>=128?255:0
   return a
 }
 function pathMask(points,aa=true){
   ink.clearRect(0,0,marks.width,marks.height)
   ink.save();ink.scale(scale,scale);ink.fillStyle='#fff'
   ink.fill(pathFrom(points,true),'evenodd');ink.restore()
   return alphaOf(ink,aa)
 }
 function snapped(r,pt,prev,freehand){
   if(!r.snap||freehand&&r.snapOff===1||!freehand&&r.snapOff===2)return pt
   const p=r.snap(pt.x*scale,pt.y*scale,prev&&dxToPixel(prev))
   return {x:p.x/scale,y:p.y/scale}
 }
 function makeMagnet(){
   const radius=Math.min(200,Math.max(1,tempLasso.radius))*scale
   const read=multiple=>referenceImage({multiple,layers:1,excludePaper:true,vectorCenter:tempLasso.vectorCenter})
   const marked=layers.some(l=>l.ref&&l.shown&&l!==active)
   if(!marked)return area.magnet(read(false),radius)
   let local
   return area.magnet(read(true),radius,(x,y,prev)=>{
     if(!local)local=area.magnet(read(false),radius)
     return local(x,y,prev)
   })
 }
 function areaStart(t,e,pt,box){
   const b=brush,pen=areaPens.includes(t),tap=buckets.includes(t)
   const r={id:e.pointerId,box,region:t,b,pen:e.pointerType==='pen',mode:selectModeFor(e),tap,penMask:pen,
     start:pt,last:pt,points:[],shift:e.shiftKey,alt:e.altKey,ctrl:e.ctrlKey,force:forceSize,size:drawingSize(b),
     curve:calibrated?profile.points:line,p:1,index:0,erase:!!(b.eraser||transparentInk),fg:fgColor}
   if(tap){
     const index=indexAt(pt)
     if(index<0)return
     r.seeds=[];r.bucket={};r.fill={...tempFill}
     if(r.b.snapSymmetry)r.mirrors=symmetryForStroke()
     addFillSeed(r,pt)
     r.ref=referenceImage(tempRef,t==='autoSelect'?e.ctrlKey:e.shiftKey)
   }else if(pen){
     Object.assign(r,prepareInk(b,assets,'#ffffff',ink,r.size,Math.random,false))
     addSecondary(r,assets)
     r.last=null
     ink.clearRect(0,0,marks.width,marks.height)
   }else if(t==='selection'||t==='removeDust'){
     r.fixed=true;r.kind=b.selectShape||'rectangle'
   }else if(tempLasso.magnet){
     r.snap=makeMagnet();r.snapOff=tempLasso.snapOff
   }
   record=r;device=e.pointerType
   try{canvas.setPointerCapture(e.pointerId)}catch{}
   areaSample(r,e,pt);previewRegion(r);display();positionCursor(e)
 }
 function areaSample(r,e,pt){
   const p=pt||sheetPoint(e.clientX-r.box.left,e.clientY-r.box.top)
   if(r.penMask){
     if(e.timeStamp!=null)sampleDevice(r,e,p.x,p.y)
     const raw=r.pen?clamp(e.pressure??r.raw??1):1
     r.raw=raw;r.p=r.pen?clamp(response(r.curve,raw)):1
     plot(r,p.x,p.y,r.p)
   }else if(r.tap){
     const dx=p.x-r.last.x,dy=p.y-r.last.y
     const n=Math.min(8192,Math.ceil(Math.max(Math.abs(dx),Math.abs(dy))*scale))
     for(let i=1;i<=n&&r.seeds.length<262144;i++){
       addFillSeed(r,{x:r.last.x+dx*i/n,y:r.last.y+dy*i/n})
     }
     r.last=p
   }else if(r.fixed){
     r.last=p
     const lock=e.shiftKey&&(!r.shift||!marquee||r.mode===0)
     r.points=figurePath(r.kind,r.b.geometry,r.start,p,r.bend,lock).points
   }else{
     const prev=r.points.at(-1)
     const v=snapped(r,p,prev,true)
     if(!prev||Math.hypot(prev.x-v.x,prev.y-v.y)*view.zoom>.28)r.points.push(v)
     r.last=p
   }
 }
 function regionMask(r){
   // Area pens use the same prepared mask for the green/red overlay and
   // for the committed selection. This includes ribbons and the second tip.
   return materialSurface(r,0,0,marks.width,marks.height,mask).surface
 }
 function previewRegion(r){
   if(r.tap){
     if(r.previewCount===r.seeds.length)return
     r.previewCount=r.seeds.length
     const next=area.bucket(r.ref,r.seeds,r.fill,scale,selecting(r.region)?null:paintLimit(),r.bucket)
     if(next===r.cover)return
     r.cover=next
     const g=prepareGuide(),p=new ImageData(canvas.width,canvas.height)
     const rgb=selecting(r.region)?[64,210,145]:r.erase?[240,98,67]:hexToRgb(r.fg)
     for(let i=0,k=0;i<r.cover.length;i++,k+=4)if(r.cover[i]){
       p.data[k]=rgb[0];p.data[k+1]=rgb[1];p.data[k+2]=rgb[2];p.data[k+3]=r.cover[i]*.42
     }
     g.putImageData(p,0,0)
   }else if(r.penMask){
     const g=prepareGuide()
     g.save();g.setTransform(1,0,0,1,0,0);g.drawImage(regionMask(r),0,0)
     g.globalCompositeOperation='source-in'
     g.fillStyle=r.mode===2?'#ff674788':'#27c88f88';g.fillRect(0,0,guide.width,guide.height);g.restore()
   }else regionOutline(r.points,r.fixed,r.mode===2)
 }
 function applyRegion(r){
   const t=r.region
   if(r.tap)previewRegion(r)
   let coverage=r.tap?r.cover:r.penMask?alphaOf(regionMask(r).getContext('2d'),areaAA):pathMask(r.points,areaAA)
   if(!coverage)return
   const exclude=r.erase&&t==='encloseFill'&&layers.length===1
   if(['shrinkSelect','encloseFill','fillPen'].includes(t)){
     const ref=referenceImage(exclude?{multiple:false}:tempRef,!selecting(t)&&r.shift)
     r.bucket={}
     coverage=area.enclosed(ref,coverage,tempFill,scale,r.bucket)
   }
   let rgba=null,erase=r.erase,color=r.fg
   if(['dustPen','dustSelect','removeDust'].includes(t)){
     const dust=area.dust(referenceImage(tempRef,!selecting(t)&&r.shift),coverage,tempDust,scale)
     coverage=dust.mask;rgba=dust.rgba;erase=tempDust.mode===0
     if(tempDust.mode===1)color='#ffffff'
   }
   if(selecting(t)){
     if(t==='selection'&&Math.hypot(r.last.x-r.start.x,r.last.y-r.start.y)<.5&&!r.b.geometry?.fixedSize){
       if(!r.mode)replaceMask(null)
       return
     }
     newMask(coverage,r.mode)
   }else{
     if(t==='contourFill'&&!erase)rgba=area.contour(r.ref,coverage,tempContour,hexToRgb(r.fg))
     const f=r.fill||tempFill
     const under=f.expand&&f.amount>0&&f.scaling===2&&t!=='contourFill'?r.bucket?.base:null
     paintRegion(coverage,color,{opacity:r.b.opacity,erase,rgba,replace:t==='contourFill',under})
   }
 }
 function endRegion(r,e){
   if(frame)cancelAnimationFrame(frame)
   frame=0
   if(e?.type==='pointerup'){
     const pt=sheetPoint(e.clientX-r.box.left,e.clientY-r.box.top)
     if(!r.penMask||!r.last||Math.hypot(pt.x-r.last.x,pt.y-r.last.y)>.01)
       areaSample(r,{shiftKey:e.shiftKey,pressure:r.raw},pt)
     if(r.fixed&&r.b.geometry?.rotateAfter&&Math.hypot(pt.x-r.start.x,pt.y-r.start.y)>.5){
       chain={rotation:r};previewRegion(r)
     }else if(r.tap||r.penMask||r.fixed||r.points.length>=3)applyRegion(r)
     else if(selecting(r.region)&&!r.mode)replaceMask(null)
   }
   record=null
   if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
   if(!chain)endGuide()
   feedback();cursor.hidden=true;controls()
 }
 function moveStart(e,pt,box,t){
   if(t==='selectLayer'){
     const target=layerAtPixel(pt.x,pt.y,brush.pickLayer)
     if(target){setLayer(target);showHud(tr('pad.layer.defaultName',{id:target.id}),e.clientX-box.left,e.clientY-box.top,true)}
     return
   }
   if(t==='moveLayer'&&brush.move?.clicked){
     const target=layerAtPixel(pt.x,pt.y)
     if(!target)return
     setLayer(target)
   }
   const mask=t==='moveLayer'&&!movingSelection?null:maskAt(),image=t==='moveLayer'||linkImage||e.ctrlKey
   if(image&&(!active.shown||active.locked))return
   const w=canvas.width,h=canvas.height
   const r={id:e.pointerId,moveArea:true,box,start:pt,last:pt,dx:0,dy:0,image,copy:t==='moveLayer'&&(e.altKey||layerMovesCopy),
     ctrlWand:t==='autoSelect'&&e.ctrlKey,original:marquee,mask}
   if(image){
     const selected=mask?clipboardImage():layerCtx().getImageData(0,0,w,h),base=layerCtx().getImageData(0,0,w,h)
     if(!r.copy)for(let i=0;i<w*h;i++)base.data[4*i+3]*=mask?(1-mask[i]/255):0
     r.base=base;r.moving=make(w,h);r.moving.getContext('2d').putImageData(selected,0,0)
   }
   record=r;launcher.hidden=true;cursor.hidden=true
   try{canvas.setPointerCapture(e.pointerId)}catch{}
 }
 function moveSample(r,pt,shift){
   let dx=pt.x-r.start.x,dy=pt.y-r.start.y
   if(shift){
     const theta=Math.round(Math.atan2(dy,dx)/(Math.PI/4))*Math.PI/4,len=Math.hypot(dx,dy)
     dx=Math.cos(theta)*len;dy=Math.sin(theta)*len
   }
   r.dx=Math.round(dx*scale);r.dy=Math.round(dy*scale)
   if(r.image){
     onScreen.putImageData(r.base,0,0);onScreen.drawImage(r.moving,r.dx,r.dy)
     if(active.frame){
       const pixels=onScreen.getImageData(0,0,canvas.width,canvas.height),mask=maskAt(active.frame.mask)
       for(let i=0;i<mask.length;i++)pixels.data[i*4+3]*=mask[i]/255
       onScreen.putImageData(pixels,0,0)
     }
   }
   if(r.mask)edge.style.transform='translate('+r.dx/scale+'px,'+r.dy/scale+'px)'
 }
 function endMove(r,e){
   record=null
   if(e?.type==='pointerup'){
     moveSample(r,clientToCanvas(e.clientX,e.clientY),e.shiftKey)
     if(r.ctrlWand&&!r.dx&&!r.dy){
       // Ctrl-click temporarily inverts the reference scope. Only a drag
       // moves the selected pixels with the outline.
       const i=indexAt(r.start)
       if(i>=0)newMask(area.bucket(referenceImage(tempRef,true),[i],tempFill,scale),selectModeFor(e))
     }
     if(r.dx||r.dy){
       const w=canvas.width,h=canvas.height
       let painted=false
       if(r.image&&!r.mask&&active.tone&&!r.copy)moveToneLayer(r.dx,r.dy)
       else if(r.image&&!r.mask&&active.objects){
         const shifted=active.objects.map(o=>({...o,points:o.points.map(p=>geo.move(p,r.dx/scale,r.dy/scale))}))
         saveObjects(r.copy?active.objects.concat(shifted):shifted,active)
       }else if(r.image)painted=commitPreview([0,0,w,h],!!r.mask,true)
       if(r.mask){
         const a=area.relocate(r.mask,w,h,w,h,r.dx,r.dy)
         replaceMask(selectionFor(a),!painted)
       }
     }
   }
   if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
   endGuide();controls()
 }
 function nudgeSelection(dx,dy,image){
   const w=canvas.width,h=canvas.height,a=maskAt()
   if(!a||image&&(!active.shown||active.locked))return
   const shift=area.relocate(a,w,h,w,h,dx,dy)
   let painted=false
   if(image){
     const old=clipboardImage(),base=layerCtx().getImageData(0,0,w,h)
     for(let i=0;i<w*h;i++)base.data[4*i+3]*=1-a[i]/255
     const src=make(w,h);src.getContext('2d').putImageData(old,0,0)
     onScreen.putImageData(base,0,0);onScreen.drawImage(src,dx,dy)
     painted=commitPreview([0,0,w,h],true,true)
   }
   replaceMask(selectionFor(shift),!painted)
 }
 // A click path is pending until the user closes it, double-clicks or
 // presses Enter. Rebuilding its preview never touches the committed sheet.
 function cancelChain(){
   if(!chain)return
   const id=chain.pointer
   chain=null
   if(id!=null&&canvas.hasPointerCapture(id))canvas.releasePointerCapture(id)
   endGuide();hideHud()
 }
 function chainPoint(c,p,e,freehand=false){
   const prev=c.nodes.at(-1)
   const q=snapped(c,p,prev,freehand)
   if(prev&&(e.shiftKey&&!c.selecting||c.b.geometry?.lockAngle)){
     const dx=q.x-prev.x,dy=q.y-prev.y,length=Math.hypot(dx,dy)
     const step=(c.b.geometry?.angleStep||45)*Math.PI/180
     const angle=Math.round(Math.atan2(dy,dx)/step)*step
     q.x=prev.x+Math.cos(angle)*length;q.y=prev.y+Math.sin(angle)*length
   }
   return q
 }
 function curvePoints(nodes,kind,closed){
   if(!kind||nodes.length<2)return nodes
   const pts=[nodes[0]],n=nodes.length,length=closed?n:n-1
   const mid=(a,b)=>({x:(a.x+b.x)/2,y:(a.y+b.y)/2})
   if(kind===2){
     let from=nodes[0]
     for(let i=1;i<n;i++){
       const a=nodes[i],end=i===n-1||a.corner?a:mid(a,nodes[i+1])
       const steps=clamp(Math.ceil(Math.sqrt(Math.hypot(a.x-from.x,a.y-from.y)+Math.hypot(end.x-a.x,end.y-a.y))*2),4,128)
       for(let j=1;j<=steps;j++){
         const t=j/steps,u=1-t
         pts.push({x:u*u*from.x+2*u*t*a.x+t*t*end.x,y:u*u*from.y+2*u*t*a.y+t*t*end.y})
       }
       from=end
     }
     return pts
   }
   for(let i=0;i<length;i++){
     const a=nodes[i],b=nodes[(i+1)%n]
     const prev=nodes[i-1]||(closed?nodes[n-1]:a),next=nodes[i+2]||(closed?nodes[(i+2)%n]:b)
     const x1=a.x+(a.corner?0:kind===1?(b.x-prev.x)/6:a.hx||0)
     const y1=a.y+(a.corner?0:kind===1?(b.y-prev.y)/6:a.hy||0)
     const x2=b.x-(b.corner?0:kind===1?(next.x-a.x)/6:b.hx||0)
     const y2=b.y-(b.corner?0:kind===1?(next.y-a.y)/6:b.hy||0)
     const steps=clamp(Math.ceil(2*Math.sqrt(Math.hypot(b.x-a.x,b.y-a.y)+Math.hypot(x2-x1,y2-y1))),4,128)
     for(let j=1;j<=steps;j++){
       const t=j/steps,u=1-t
       pts.push({x:u*u*u*a.x+3*u*u*t*x1+3*u*t*t*x2+t*t*t*b.x,
         y:u*u*u*a.y+3*u*u*t*y1+3*u*t*t*y2+t*t*t*b.y})
     }
   }
   return pts
 }
 function previewChain(){
   const c=chain
   if(!c)return
   if(c.rotation){c.rotation.art?artPreview(c.rotation):previewRegion(c.rotation);return}
   const list=c.hover?[...c.nodes,c.hover]:c.nodes
   const points=curvePoints(list,c.kind,false)
   regionOutline(points,false,c.mode===2)
   const g=guideCtx,s=1/view.zoom
   if(c.b.stream&&points.length>1){
     g.save();g.globalAlpha=.6
     drawObject(g,makeObject(c.region,points,c.b,c.style,!!c.b.poly?.close,c.seed));g.restore()
   }
   g.save();g.lineWidth=1.3*s;g.strokeStyle='#16314c';g.fillStyle='#def2ff'
   for(const node of c.nodes){
     if(node.hx||node.hy){
       const hx=node.hx||0,hy=node.hy||0
       g.beginPath();g.moveTo(node.x-hx,node.y-hy);g.lineTo(node.x+hx,node.y+hy);g.stroke()
       g.fillRect(node.x-hx-2*s,node.y-hy-2*s,4*s,4*s);g.fillRect(node.x+hx-2*s,node.y+hy-2*s,4*s,4*s)
     }
     if(node.free)continue
     g.beginPath();g.arc(node.x,node.y,(node===c.nodes[0]?4:2.5)*s,0,2*Math.PI);g.fill();g.stroke()
   }
   g.restore()
 }
 function paintPath(c,points,closed){
   const b=c.b,mode=b.geometry?.paintMode??1
   if(active.vector&&!marquee&&!transparentInk)return appendVector(points,styleFor(b),closed,b.snap===false?null:symmetryForStroke())
   ink.clearRect(0,0,marks.width,marks.height)
   const r={box:paper.getBoundingClientRect(),b,index:0,p:1,force:false,size:Number($('paintSize').value),
     tips:assets.tips.length?tintSequence(assets.tips,fgColor):[plain],color:fgColor,erase:b.eraser||transparentInk}
   if(b.snap!==false)r.mirrors=symmetryForStroke()
   if(mode!==1)fillShape(r,points,mode===2?bgColor:fgColor)
   if(mode!==0){
     for(const p of points)plot(r,p.x,p.y,1)
     if(closed)plot(r,points[0].x,points[0].y,1)
   }
   record=r;present();record=null
   commitPreview(r.bounds,false,true)
 }
 function confirmChain(close=false){
   const c=chain
   if(!c)return
   if(c.rotation){
     const r=c.rotation
     if(r.art==='ruler')addRule(r.b,r.points,r.angle)
     else if(r.art)commitObject(makeObject(r.art,r.points,r.b,r.style,true,r.seed),r.b)
     else applyRegion(r)
     cancelChain();controls();return
   }
   if(c.nodes.length<(c.area?3:2)){cancelChain();return}
   const closed=close||c.area||c.b.poly?.close
   const points=curvePoints(c.nodes,c.kind,closed)
   if(c.area)applyRegion({...c,points,start:points[0],last:points.at(-1)})
   else if(c.region==='ruler')addRule(c.b,points)
   else if(c.style)commitObject(makeObject(c.region,points,c.b,c.style,!!closed,c.seed),c.b)
   else paintPath(c,points,closed)
   cancelChain();controls()
 }
 function chainBack(){
   if(!chain)return
   if(chain.rotation){cancelChain();return}
   chain.nodes.pop()
   while(chain.nodes.at(-1)?.free)chain.nodes.pop()
   if(!chain.nodes.length)cancelChain()
   else previewChain()
 }
 function chainDown(t,pt,e){
   if(chain?.rotation){
     const r=chain.rotation
     turnDraft(r,pt,e.shiftKey)
     confirmChain();return
   }
   if(!chain){
     chain={region:t,b:brush,selecting:selecting(t),area:isArea(t),mode:selectModeFor(e),fg:fgColor,
       erase:brush.eraser||transparentInk,shift:e.shiftKey,kind:brush.poly?.kind??({spline:1,bezier:3,quadratic:2}[t]||0),
       multiple:!isPath(t),nodes:[],hover:null,pointer:null,snap:tempLasso.magnet?makeMagnet():null,snapOff:tempLasso.snapOff}
     if(drawings.includes(t)){chain.style=styleFor(brush);chain.seed=(Math.random()*4294967296)>>>0}
     launcher.hidden=true
   }
   const c=chain,prev=c.nodes.at(-1),first=c.nodes[0],p=chainPoint(c,pt,e)
   const near=q=>q&&Math.hypot(q.x-p.x,q.y-p.y)*view.zoom<6
   if(c.nodes.length>=3&&near(first)){confirmChain(true);return}
   if(near(prev)&&c.nodes.length>1){
     if(performance.now()-c.lastDown<520)confirmChain(false)
     else chainBack()
     return
   }
   c.nodes.push({...p,corner:!c.selecting&&e.altKey})
   c.pointer=e.pointerId;c.lastDown=performance.now();c.hover=null;c.pressed=pt;c.dragPoint=null
   try{canvas.setPointerCapture(e.pointerId)}catch{}
   previewChain()
 }
 function chainMove(pt,e){
   const c=chain
   if(c.rotation){
     const r=c.rotation
     turnDraft(r,pt,e.shiftKey)
   }else if(c.pointer===e.pointerId){
     const n=c.nodes.at(-1)
     if(c.region==='speedLines'&&geo.distance(pt,c.pressed)*view.zoom>3){
       if(!c.dragPoint){c.dragPoint={};c.nodes.push(c.dragPoint)}
       Object.assign(c.dragPoint,pt)
     }else if(c.multiple){
       const p=chainPoint(c,pt,e,true)
       if(Math.hypot(n.x-p.x,n.y-p.y)*view.zoom>1)c.nodes.push({...p,free:true})
     }else if(c.kind===3){
       n.hx=pt.x-c.pressed.x;n.hy=pt.y-c.pressed.y
     }
   }else c.hover=chainPoint(c,pt,e)
   previewChain()
 }
 function chainUp(e){
   if(!chain||chain.pointer!==e.pointerId)return false
   if(e.type==='pointercancel'){cancelChain();return true}
   const c=chain,last=c.nodes.at(-1),first=c.nodes[0]
   c.pointer=null
   if(canvas.hasPointerCapture(e.pointerId))canvas.releasePointerCapture(e.pointerId)
   if(c.multiple&&last.free&&c.nodes.length>=3&&Math.hypot(last.x-first.x,last.y-first.y)*view.zoom<=7)confirmChain(true)
   return true
 }

 function begin(e){
   if(e.pointerType==='touch'){e.preventDefault();if(!deform)lightTouchDown(e);return}
   if(typeBox.contains(e.target))return
   if(transformBar.contains(e.target)||launcher.contains(e.target))return
   if(chain&&e.button===2){e.preventDefault();chainBack();return}
   if(pop.matches?.(':popover-open'))pop.hidePopover()
   const rubber=e.pointerType==='pen'&&(e.button===5||!!(e.buttons&32))
   const mid=e.button===1
   if(record||gesture||placement||loading||(!mid&&e.button!==0&&!rubber))return
   if(deform&&!mid&&!spaceDown)return transformDown(e)
   e.preventDefault();hideTip();sizePaper()
   canvas.focus({preventScroll:true})

   const box=paper.getBoundingClientRect()
   const px=e.clientX-box.left,py=e.clientY-box.top
   const pt=sheetPoint(px,py),t=rubber?'eraser':tool()
   if(curveDraft&&!mid&&!spaceDown){
     record=curveDraft;curveDraft=null;record.id=e.pointerId;record.confirmed=true
     record.drag.bend=pt;record.drag.shift=e.shiftKey;record.drag.changed=true
     finish();hideHud();return
   }
   altDown=e.altKey;ctrlDown=e.ctrlKey
   // CSP Ctrl+Alt + Drag: dynamic brush size adjustment.
   if(e.ctrlKey&&e.altKey&&!spaceDown&&e.button===0&&hasSize()){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     const startSize=Number($('paintSize').value)
     gesture={kind:'size',id:e.pointerId,startX:e.clientX,anchorX:px,anchorY:py,startSize}
     cursor.className='sizing';cursor.hidden=false
     cursor.style.left=px+'px';cursor.style.top=py+'px'
     cursor.style.width=cursor.style.height=Math.max(3,drawingSize()*view.zoom)+'px'
     showHud(startSize+' px',px,py+Math.max(14,drawingSize()*view.zoom*.5))
     updatePaperCursorMode();return
   }
   // View-only gestures never enter the bitmap history. Keep them available
   // over the margins as well, so a panned sheet can always be brought back.
   if(mid||spaceDown||viewTools.includes(t)){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     const kind=mid?'pan':spaceDown?(e.ctrlKey||e.altKey?'zoom':e.shiftKey?'rotate':'pan'):
       t==='zoom'?'zoom':(t==='rotate')!==e.altKey?'rotate':'pan'
     gesture={kind,id:e.pointerId,startX:e.clientX,startY:e.clientY,vx:view.x,vy:view.y,
       anchorX:px,anchorY:py,startZoom:view.zoom,angle:view.angle,box,
       zoomIn:spaceDown?!e.altKey:(brush.zoomExpand!==false)!==e.altKey,
       rectangle:!spaceDown&&brush.zoomDragType===2,
       startAngle:Math.atan2(py-box.height/2,px-box.width/2)}
     cursor.hidden=true;updatePaperCursorMode();return
   }
   if(e.target!==canvas)return
   if(chain){
     if(chain.pointer==null)chainDown(t,pt,e)
     return
   }
   if(!quick&&e.ctrlKey&&e.shiftKey&&!e.altKey&&!selecting(t))return moveStart(e,pt,box,'selectLayer')
   if(!quick&&e.ctrlKey&&!e.altKey&&!selecting(t)&&!isArtwork(t)&&!['selectLayer','moveLayer','liquify'].includes(t)){
     if(hitArt(pt))return artStart('object',pt,box,e)
     if(active.shown&&!active.locked)return moveStart(e,pt,box,'moveLayer')
     return
   }
   if(t==='clone'&&(clonePick||e.altKey&&!e.ctrlKey)){
     clonePoint=pt;cloneOffset=null;clonePick=false
     updateCloneMarker();display();return
   }
   // CSP Alt + Click/Drag or Eyedropper tool: live dual-ring color picker.
   if((t==='eyedropper'||(e.altKey&&!e.ctrlKey&&!selecting(t)&&!isPath(t)&&!['moveLayer','selectLayer','liquify','object','timeline','lightTable','vector'].includes(t)))&&e.button===0){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     const oldColor=fgColor
     gesture={kind:'pick',id:e.pointerId,oldColor,temp:!eyedropMode}
     const pt=clientToCanvas(e.clientX,e.clientY)
     const picked=samplePaperColor(pt.x,pt.y)
     transparentInk=false;setFg(picked)
     cursor.className='eyedrop';cursor.hidden=false
     cursor.style.left=px+'px';cursor.style.top=py+'px'
     cursor.style.setProperty('--pick-old',oldColor)
     cursor.style.setProperty('--pick-new',picked)
     updatePaperCursorMode();display();return
   }

   const toolErase=erase||rubber
   if(!toolErase&&!navOverride&&current()&&(!canPaint(current())||!profile.brush)){
     showHud(tr(canPaint(current())?'pad.hud.toolNotReady':'app.source.viewOnly'),px,py,true);return
   }
   if((!active.shown||active.locked)&&!selecting(t)&&!['moveLayer','selectLayer','object','lightTable','timeline'].includes(t)){
     showHud(tr(active.locked?'pad.hud.layerLocked':'pad.hud.layerHidden'),px,py,true);return
   }
   if(t==='moveLayer'||t==='selectLayer')return moveStart(e,pt,box,t)
   if(selecting(t)&&marquee){
     const hit=maskAt()[indexAt(pt)]>0
     if(hit&&(e.ctrlKey||!areaPens.includes(t)&&t!=='autoSelect'&&selectModeFor(e)===0))
       return moveStart(e,pt,box,t)
   }
   if(isPath(t)||isArea(t)&&tempLasso.multiple)return chainDown(t,pt,e)
   if(isArtwork(t))return artStart(t,pt,box,e)
   if(isArea(t))return areaStart(t,e,pt,box)
   if(active.vector&&!marquee&&!brush.eraseAll&&!figures.includes(t)&&!['clone','gradient','liquify'].includes(t))
     return artStart(toolErase||brush.eraser||transparentInk?'vectorErase':'vectorDraw',pt,box,e)
   if(t==='clone'&&!clonePoint){showHud(tr('pad.hud.clonePickHint'),px,py,true);return}
   if(t==='gradient'&&!brush.gradient?.stops?.length){showHud(tr('pad.hud.gradientNoStops'),px,py,true);return}
   try{canvas.setPointerCapture(e.pointerId)}catch{}
   const erasing=toolErase||brush.eraser||transparentInk&&t!=='clone'&&t!=='liquify'
   const b=toolErase?basic:brush
   const useMix=!erasing&&mixActive()
   device=e.pointerType

   if(t==='liquify'){
     const warp=createLiquifyWarp(onScreen.getImageData(0,0,canvas.width,canvas.height),{
       mode:liquifyMode,hardness:warpHardness,antiAlias:warpAA,referDragged:warpLimit})
     record={id:e.pointerId,pen:device==='pen',box,b,warp,mixImage:warp.image,
       force:forceSize,strength:warpStrength,curve:calibrated?profile.points:line,
       size:Number($('paintSize').value),moved:performance.now()}
     if([1,2,5,6].includes(liquifyMode))holdWarp(record)
   }else if(useMix){
     const sheetCtx=sheet.getContext('2d',{willReadFrequently:true})
     const mixImage=sheetCtx.getImageData(0,0,canvas.width,canvas.height)
     const size=drawingSize(b)
     record={id:e.pointerId,pen:device==='pen',erase:false,force:forceSize,box,
       ...prepareMix(b,assets,fgColor,size,mixImage,brush.mix&&mixOverride===null),
       curve:calibrated?profile.points:line}
   }else{
     const source=toolErase?{tips:[]}:assets
     ink.clearRect(0,0,marks.width,marks.height)
     record={id:e.pointerId,pen:device==='pen',erase:erasing,force:forceSize,box,
       ...prepareInk(b,source,fgColor,ink,drawingSize(b)),curve:calibrated?profile.points:line}
     if(t==='clone'){
       record.clone=cloneOffset||{x:clonePoint.x-pt.x,y:clonePoint.y-pt.y}
       if(aligned)cloneOffset=record.clone
     }else if(t==='gradient'||figures.includes(t)){
       record.drag={start:pt,end:pt,shift:e.shiftKey}
       if(t==='gradient'){
         record.gradient={...b.gradient,shape:gradShape,repeat:gradRepeat,center:gradCenter,dither:gradDither,snap:gradSnap,makeLayer:gradLayer}
         record.lut=colorRamp(b.gradient.stops,hexToRgb(fgColor),hexToRgb(bgColor),1024,b.gradient.mixing,b.gradient.brightness)
         if(reverseGradient)new Uint32Array(record.lut.buffer).reverse()
       }
     }
   }
   if(b.snap!==false&&!record.warp&&!record.gradient&&!record.clone){
     if(!record.drag)record.trace=strokeGuide(pt)
     record.mirrors=symmetryForStroke()
     if(record.mirrors&&record.carry)record.carries=record.mirrors.map(()=>({...record.carry}))
   }
   if(!toolErase)addSecondary(record,assets)
   if(!toolErase&&!record.drag&&!record.warp&&!record.clone){
     beginReplay(record)
     if(b.continuous||record.second?.b.continuous){
       const live=record
       live.timer=setTimeout(()=>continueSpray(live),45)
     }
   }
   sample(record,e);feedback(record.p);present();positionCursor(e);display()
 }
 function positionCursor(e){
   if(e.pointerType==='touch'||panel.hidden)return
   if(gesture&&gesture.kind!=='pick')return
   const box=record?.box||paper.getBoundingClientRect()
   const x=e.clientX-box.left,y=e.clientY-box.top
   const inside=x>=0&&x<=box.width&&y>=0&&y<=box.height
   if(!inside&&!gesture){cursor.hidden=true;return}
   if(gesture?.kind==='pick'){
     cursor.className='eyedrop';cursor.hidden=false
     cursor.style.left=x+'px';cursor.style.top=y+'px'
     return
   }
   if(tool()==='clone')updateCloneMarker(sheetPoint(x,y))
   if(spaceDown||!hasSize()||tool()==='clone'&&(clonePick||altDown||!clonePoint)){cursor.hidden=true;return}
   cursor.className=ctrlDown&&altDown?'sizing':''
   cursor.hidden=!inside
   cursor.style.left=x+'px';cursor.style.top=y+'px'
   const f=record&&record.p!=null?(record.force?record.p:response(record.b.pressure.size,record.p)):1
   cursor.style.width=cursor.style.height=Math.max(3,drawingSize()*f*view.zoom)+'px'
 }
 function move(e){
   if(e.pointerType==='touch')return lightTouchMove(e)
   if(deform&&!gesture&&!transformBar.contains(e.target))return transformMove(e)
   if(launcherDrag||launcher.contains(e.target)&&!record&&!gesture)return
   if(ctrlDown!==e.ctrlKey||altDown!==e.altKey){
     ctrlDown=e.ctrlKey;altDown=e.altKey;updatePaperCursorMode()
   }
   if(gesture&&e.pointerId===gesture.id){
     if(!(e.buttons&37)){finish(e);return}
     if(gesture.kind==='size'){
       const dx=e.clientX-gesture.startX
       const factor=Math.max(.32,gesture.startSize*.012)
       const next=clamp(gesture.startSize+dx*factor,freeDiameter() ? .1 : .5,freeDiameter()?10000:300)
       editSize(next)
       const d=Math.max(3,drawingSize()*view.zoom)
       cursor.style.width=cursor.style.height=d+'px'
       showHud($('paintSize').value+' px',gesture.anchorX,gesture.anchorY+Math.max(14,d*.5))
       return
     }
     if(gesture.kind==='pan'){
       view.x=gesture.vx+(e.clientX-gesture.startX)
       view.y=gesture.vy+(e.clientY-gesture.startY)
       applyView();return
     }
     if(gesture.kind==='rotate'){
       const g=gesture,cx=g.box.width*.5,cy=g.box.height*.5
       const x=e.clientX-g.box.left-cx,y=e.clientY-g.box.top-cy
       let angle=g.angle+Math.atan2(y,x)-g.startAngle
       if(Math.hypot(g.anchorX-cx,g.anchorY-cy)<5)angle=g.angle+(e.clientX-g.startX)*Math.PI/180
       if(brush.rotateLock||e.shiftKey&&!spaceDown){
         const step=(brush.rotateStep||45)*Math.PI/180
         angle=Math.round(angle/step)*step
       }
       rotateView(angle);showHud(Math.round(view.angle*180/Math.PI)+'°',x+cx,y+cy);return
     }
     if(gesture.kind==='zoom'){
       const dx=e.clientX-gesture.startX,dy=e.clientY-gesture.startY
       if(Math.hypot(dx,dy)<3&&!gesture.dragged)return
       gesture.dragged=true
       if(gesture.rectangle){
         const outline=$('zoomBox')
         gesture.dx=dx;gesture.dy=dy;outline.hidden=false
         Object.assign(outline.style,{left:gesture.anchorX+Math.min(dx,0)+'px',top:gesture.anchorY+Math.min(dy,0)+'px',
           width:Math.abs(dx)+'px',height:Math.abs(dy)+'px'})
         return
       }
       setZoom(gesture.startZoom*Math.pow(2,dx/160),gesture.anchorX,gesture.anchorY)
       showHud(Math.round(view.zoom*100)+'%',gesture.anchorX,gesture.anchorY)
       return
     }
     if(gesture.kind==='pick'){
       const pt=clientToCanvas(e.clientX,e.clientY)
       const picked=samplePaperColor(pt.x,pt.y)
       setFg(picked)
       cursor.style.setProperty('--pick-new',picked)
       positionCursor(e);return
     }
   }
   if(record&&e.pointerId!==record.id)return
   if(chain&&!gesture){
     chainMove(clientToCanvas(e.clientX,e.clientY),e);return
   }
   if(record?.art){
     if(!(e.buttons&33)){finish();return}
     const samples=isVectorEdit(record.art)?e.getCoalescedEvents?.():null
     if(samples?.length)for(const sample of samples)artPoint(record,clientToCanvas(sample.clientX,sample.clientY),sample.shiftKey,sample)
     else artPoint(record,clientToCanvas(e.clientX,e.clientY),e.shiftKey,e)
     if(isVectorEdit(record.art))feedback(record.p)
     if(!frame)frame=requestAnimationFrame(present)
     return
   }
   if(record?.moveArea){
     moveSample(record,clientToCanvas(e.clientX,e.clientY),e.shiftKey);return
   }
   if(record?.region){
     if(!(e.buttons&33)){finish();return}
     const events=e.getCoalescedEvents?.()
     if(events?.length&&!record.fixed)for(const point of events)areaSample(record,point)
     else areaSample(record,e)
     if(record.penMask)feedback(record.p)
     if(!frame)frame=requestAnimationFrame(present)
     positionCursor(e);return
   }
   if(curveDraft&&!gesture){
     curveDraft.drag.bend=clientToCanvas(e.clientX,e.clientY)
     curveDraft.drag.shift=e.shiftKey;curveDraft.drag.changed=true
     if(!frame)frame=requestAnimationFrame(()=>{
       frame=0
       if(!curveDraft||record)return
       record=curveDraft;present();record=null
     })
     return
   }
   if(record){
     if(!(e.buttons&33)){finish();return}
     const events=e.getCoalescedEvents?.()
     if(events?.length&&!record.drag)for(const point of events)sample(record,point)
     else sample(record,e)
     feedback(record.p)
     if(!frame)frame=requestAnimationFrame(present)
   }
   positionCursor(e)
 }
 function finish(e){
   if(transformUp(e))return
   if(endLightTouch(e))return
   if(e&&chainUp(e))return
   if(gesture&&(!e||e.pointerId===gesture.id)){
     const g=gesture;gesture=null
     if(g.kind==='size')studio?.onSize?.(Number($('paintSize').value),true)
     if(g.kind==='zoom'){
       $('zoomBox').hidden=true
       if(e?.type==='pointerup'){
         if(!g.dragged)setZoom(g.startZoom*(g.zoomIn?1.25:.8),g.anchorX,g.anchorY)
         else if(g.rectangle&&Math.abs(g.dx)>1&&Math.abs(g.dy)>1){
           const x=g.anchorX+g.dx/2,y=g.anchorY+g.dy/2
           setZoom(g.startZoom*Math.min(g.box.width/Math.abs(g.dx),g.box.height/Math.abs(g.dy)),x,y)
           view.x+=g.box.width/2-x;view.y+=g.box.height/2-y;applyView()
         }
       }
     }
     if(canvas.hasPointerCapture(g.id))canvas.releasePointerCapture(g.id)
     cursor.className='';cursor.hidden=true;hideHud()
     updatePaperCursorMode();display();return
   }
   const r=record
   if(!r||e&&e.pointerId!==r.id)return
   if(r.art)return artEnd(r,e)
   if(r.region)return endRegion(r,e)
   if(r.moveArea)return endMove(r,e)
   clearTimeout(r.timer)
   if(r.drag&&!r.confirmed&&e?.type!=='pointerup'){
     record=null;redraw();feedback();cursor.hidden=true
     if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
     return
   }
   if(e?.type==='pointerup'&&(r.last||r.drag)){
     const {x:curX,y:curY}=sheetPoint(e.clientX-r.box.left,e.clientY-r.box.top)
     if(r.drag){
       r.drag.end={x:curX,y:curY};r.drag.changed=true;r.drag.shift=e.shiftKey
     }else
     if(Math.abs(curX-r.last.x)>.01||Math.abs(curY-r.last.y)>.01){
       // A button release reports zero pressure. Don't turn it into a pressure
       // spike on inverted curves, or bridge a lost device to a synthetic (0,0).
       if(e.clientX||e.clientY)sample(r,{clientX:e.clientX,clientY:e.clientY,pressure:r.raw,release:true,altKey:e.altKey})
     }
   }
   if(e?.type==='pointerup'&&r.pen&&r.flick)taperLift(r,e)
   if(r.trail)replayStroke(r,sheet)
   endEffects(r)
   present();record=null
   if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
   if(r.drag&&!r.confirmed&&r.bounds&&(r.b.toolType==='curve'||r.b.geometry?.rotateAfter||r.gradient?.shape===2)){
     curveDraft=r
     showHud(tr(r.b.toolType==='curve'?'pad.hud.clickConfirmCurve':'pad.hud.clickConfirmAngle'),paper.clientWidth/2,10,true)
     return
   }
   if(!quick&&r.bounds&&r.erase&&r.b.eraseAll&&layers.length>1)eraseThrough(r)
   else if(active.vector&&r.drag&&!r.gradient&&!r.erase&&r.bounds&&!marquee){
     const {start,end,bend,shift}=r.drag
     const shape=figurePath(r.b.toolType,r.b.geometry,start,end,bend,shift)
     appendVector(shape.points,styleFor(r.b),shape.closed,r.mirrors)
   }else if(!quick&&r.gradient?.makeLayer&&!r.erase&&r.bounds)insertArtwork(marks,r.b.opacity)
   else commitPreview(r.bounds,false,!!(r.clone||r.erase||r.mixImage||r.second||r.b.compositeMode||!r.b.opacity))
   feedback();cursor.hidden=true;controls()
 }
 function setPaper(){
   paper.classList.toggle('dark',dark)
   if(['#252932','#f5f3ed'].includes(fgColor))setFg(dark?'#f5f3ed':'#252932')
   if(['#252932','#f5f3ed'].includes(bgColor))bgColor=dark?'#252932':'#f5f3ed'
   studio?.onColorChange?.()
   renderSwatchIcon()
 }
 function fit(x,y,w,h){
   w=clamp(w,Math.min(innerWidth-12,306),innerWidth-12)
   h=clamp(h,Math.min(innerHeight-12,230),innerHeight-12)
   Object.assign(panel.style,{left:clamp(x,6,innerWidth-w-6)+'px',top:clamp(y,6,innerHeight-h-6)+'px',
     width:w+'px',height:h+'px',bottom:'auto',right:'auto'})
 }
 function reposition(){
   if(panel.hidden||full()||!panel.style.left)return
   const b=panel.getBoundingClientRect()
   fit(b.left,b.top,b.width,b.height)
 }
 function dragHandle(handle,resizing){
   handle.onpointerdown=e=>{
     if(e.button!==0||placement||record||gesture||studio||full())return
     e.preventDefault()
     handle.setPointerCapture(e.pointerId)
     placement={id:e.pointerId,x:e.clientX,y:e.clientY,box:panel.getBoundingClientRect()}
   }
   handle.onpointermove=e=>{
     if(!placement||placement.id!==e.pointerId)return
     const {x,y,box:b}=placement,dx=e.clientX-x,dy=e.clientY-y
     if(resizing)fit(b.left,b.top,Math.min(b.width+dx,innerWidth-b.left-6),Math.min(b.height+dy,innerHeight-b.top-6))
     else fit(b.left+dx,b.top+dy,b.width,b.height)
   }
   handle.onlostpointercapture=()=>{placement=null}
 }
 function action(act,el){
   if(studio&&['paint','paintClose','paintExpand'].includes(act)){workshopPanel.close();return}
   if(act.startsWith('paintTransform')){transformAction(act);return}
   if(deform&&!['paintViewReset','paintPressure'].includes(act)){
     finishTransform(false)
     if(act==='paintUndo'||act==='paintRedo')return
   }
   if(act==='paintTypeDone'||act==='paintTypeCancel'){finishType(act==='paintTypeDone');return}
   if(firstRay&&act==='paintUndo'){removeRule();return}
   if(editing)finishType(true,false)
   if(act==='paintAreaGrip')return
   if(objectFocus)dropObject()
   if(chain){cancelChain();if(act==='paintUndo')return}
   if(curveDraft){cancelDraft();if(act==='paintUndo')return}
   if(record||gesture)finish()
   if(act==='paintQuick'||act==='paintCancelQuick'){
     if(quick)leaveQuick(act==='paintQuick')
     else if(act==='paintQuick')enterQuick()
     return
   }
   if(quick&&/^paint((Prev|Next|Copy|Drop|Add)Cel|AddLayer|SelectAll|Deselect|Reselect|Invert|ScaleRotate)$/.test(act))leaveQuick(true)
   if(act==='paintScaleRotate'){startTransform();return}
   if(act==='paint'||act==='paintClose'){
     if(!panel.hidden){
       if(pop.matches?.(':popover-open'))pop.hidePopover()
       if(optionBox.matches(':popover-open'))optionBox.hidePopover()
       if(layerBox.matches(':popover-open'))layerBox.hidePopover()
       if(antFrame)cancelAnimationFrame(antFrame)
       clearTimeout(timer);requestID++;panel.hidden=true;loading=false;hoveringPad=false;firstRay=null
       document.querySelector('[data-act="paint"]')?.focus({preventScroll:true})
     }else{
       panel.hidden=false;reposition();sizePaper();refreshEdges();redrawRules()
       canvas.focus({preventScroll:true});readSettings()
     }
   }else if(!panel.hidden){
     if(act==='paintOptions'||act==='paintLayers')return
     if(/^paint((Prev|Next|Add|Copy|Drop)Cel|(Register|Prev|Reset|Flip|FlipY|Drop|Show)Light)$/.test(act)){
       if(act.endsWith('Cel'))editCels(act)
       else lightAction(act)
       if(optionBox.matches(':popover-open')){
         if(act.endsWith('Light')){
           optionsPanel();placePopover(optionBox,control('Options'))
           optionBox.querySelector('[data-act="'+act+'"]:enabled')?.focus({preventScroll:true})
         }else{optionBox.hidePopover();canvas.focus({preventScroll:true})}
       }
       display();return
     }
     if(act==='paintSelectionTone'||act==='paintToneLayer'||act==='paintToneReset'){
       if(act!=='paintToneReset')addTone()
       else if(active.tone&&!active.locked)saveTone({...active.tone,x:0,y:0})
       if(optionBox.matches(':popover-open'))optionBox.hidePopover()
       if(layerBox.matches(':popover-open'))layerBox.hidePopover()
       canvas.focus({preventScroll:true});display();return
     }
     if(/^paint((Visible|Layer|Reference|Draft|Lock)\d|AddLayer|UnderLayer|VectorLayer|DuplicateLayer|UpLayer|DownLayer|DropLayer)$/.test(act)){
       if(act==='paintVectorLayer'&&optionBox.matches(':popover-open'))optionBox.hidePopover()
       layerAction(act);display();return
     }
     if(/^paint(Deselect|Reselect|SelectAll|Invert|BlurMask|ExpandMask|ShrinkMask|Inside|Outside|Flood|Link|CutLayer|CopyLayer)$/.test(act)){
       if(optionBox.matches(':popover-open'))optionBox.hidePopover()
       maskCommand(act);return
     }
     if(areaOption(act))return
     if(/^paint(Warp[0-6]|Smooth|Limit|Shape[0-2]|Edge[0-3]|Grad(Reverse|Center|Dither|Snap|Layer)|ClonePick|Align)$/.test(act)){
       if(act.startsWith('paintWarp'))liquifyMode=Number(act.at(-1))
       else if(act==='paintSmooth')warpAA=!warpAA
       else if(act==='paintLimit')warpLimit=!warpLimit
       else if(act.startsWith('paintShape'))gradShape=Number(act.at(-1))
       else if(act.startsWith('paintEdge'))gradRepeat=Number(act.at(-1))
       else if(act==='paintGradReverse')reverseGradient=!reverseGradient
       else if(act==='paintGradCenter')gradCenter=!gradCenter
       else if(act==='paintGradDither')gradDither=!gradDither
       else if(act==='paintGradSnap')gradSnap=!gradSnap
       else if(act==='paintGradLayer')gradLayer=!gradLayer
       else if(act==='paintClonePick')clonePick=!clonePick
       else if(act==='paintAlign'){aligned=!aligned;cloneOffset=null}
       optionBox.hidePopover();canvas.focus({preventScroll:true});display();return
     }
     switch(act){
       case 'paintExpand':panel.classList.toggle('expanded');reposition();sizePaper();break
       case 'paintRulers':rulesShown=!rulesShown;redrawRules();break
       case 'paintDropRule':removeRule();optionBox.hidePopover();break
       case 'paintDropGrid':recordGuides(rules,null);snapGrid=false;optionBox.hidePopover();break
       case 'paintPaper':dark=!dark;setPaper();break
       case 'paintSwatch':if(!('popover' in HTMLElement.prototype))toggleColorPop();break
       case 'paintMainInk':case 'paintSubInk':editSwatch(act==='paintSubInk');return
       case 'paintPreset':
         if(el?.dataset.color){
           transparentInk=false;erase=false;eyedropMode=false;setPickerColor(el.dataset.color)
           if(pop.matches?.(':popover-open'))pop.hidePopover()
         }
         break
       case 'paintSwap':swapColors();return
       case 'paintTrans':transparentInk=!transparentInk;if(transparentInk){erase=false;eyedropMode=false}break
       case 'paintPick':navOverride='';eyedropMode=!eyedropMode;if(eyedropMode){erase=false;transparentInk=false}break
       case 'paintMix':if(control('Mix').disabled||control('Mix').hidden)break
         mixOverride=!mixActive();if(mixOverride){erase=false;transparentInk=false;eyedropMode=false}break
       case 'paintViewReset':resetView();break
       case 'paintPressure':calibrated=!calibrated;feedback();break
       case 'paintEraser':navOverride='';erase=!erase;if(erase){eyedropMode=false;transparentInk=false}break
       case 'paintForce':forceSize=!forceSize;erase=false;eyedropMode=false;break
       case 'paintReset':editSize(resetDiameter(),true);break
       case 'paintUndo':history(past,future);break
       case 'paintRedo':history(future,past);break
       case 'paintClear':
         if(marquee){maskCommand('paintInside');break}
         if(visibleInk&&active.shown&&!active.locked){
           remember([0,0,sheet.width,sheet.height])
           active.objects=active.vector?[]:null;active.tone=null
           sheet.getContext('2d').clearRect(0,0,sheet.width,sheet.height)
           visibleInk=false;redraw()
         }
         break
     }
   }
   display()
 }
 function padActive(target){
   if(panel.hidden)return false
   if(pop.contains(target)||optionBox.contains(target)||layerBox.contains(target))return true
   if(panel.contains(target))return true
   if(hoveringPad&&!target?.matches?.('input,textarea,select'))return true
   return false
 }
 const switchGroups={
   m:['selection','lassoSelect','polySelect','selectionPen','selectionEraser','shrinkSelect','magneticSelect'],
   w:['autoSelect'],g:['fill','gradient'],k:['moveLayer'],d:['selectLayer'],
   j:['blend','smudge','blur','liquify'],u:['line','rectangle','ellipse','curve','polyline','frame','ruler'],
   t:['text','balloon','balloonTail'],y:['removeDust','dustPen','dustSelect'],o:['object']
 }
 function switchByKey(k){
   if(studio)return false
   const kinds=switchGroups[k],now=current()?.toolType,at=kinds.indexOf(now)
   for(let i=1;i<=kinds.length;i++){
     const type=kinds[(at+i)%kinds.length]
     const list=S?.nodes.filter(n=>n.toolType===type&&canPaint(n))||[]
     if(!list.length)continue
     const n=list.find(x=>by.get(x.parent)?.selected===x.id)||list[0]
     cancelDraft();cancelChain();if(record||gesture)finish()
     navOverride='';erase=false;eyedropMode=false;movingSelection=false
     openGroup(n.parent,n.id);canvas.focus({preventScroll:true})
     return true
   }
   return false
 }
 function shortcut(e){
   const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey
   if(ctrl&&k==='p'){e.preventDefault();if(!e.repeat)action('paint');return true}
   if(panel.hidden)return false
   if(transformKey(e,k,ctrl))return true
   if(k==='escape'&&layerBox.matches(':popover-open')){e.preventDefault();layerBox.hidePopover();return true}
   if(k==='escape'&&launcherDrag){e.preventDefault();launcherDrag=null;launchAt=null;positionLauncher();return true}
   if(k==='escape'&&(chain||record?.region||record?.moveArea||record?.art)){
     e.preventDefault();cancelChain();finish();return true
   }
   if(k==='escape'&&objectFocus){e.preventDefault();dropObject();return true}
   if(k==='escape'&&firstRay){e.preventDefault();removeRule();return true}
   if(k==='escape'&&optionBox.matches(':popover-open')){e.preventDefault();optionBox.hidePopover();return true}
   if(k==='escape'&&(curveDraft||record?.drag)){
     e.preventDefault();cancelDraft();if(record)finish();return true
   }
   if(k==='escape'&&pop.matches?.(':popover-open')){e.preventDefault();pop.hidePopover();return true}
   if(k==='escape'&&quick&&padActive(e.target)){e.preventDefault();action('paintCancelQuick');return true}
   if(k==='escape'&&full()){e.preventDefault();action('paintExpand');return true}
   if(!padActive(e.target))return false
   if(optionBox.contains(e.target)||layerBox.contains(e.target))return true
   if(e.target===hexInput){
     if(k==='escape'){e.preventDefault();pop.hidePopover()}
     return true
   }
   if(objectFocus&&['delete','backspace'].includes(k)){
     e.preventDefault();changedArt(objectFocus,null);dropObject();return true
   }
   if(chain&&['delete','backspace','enter'].includes(k)){
     e.preventDefault();if(k==='enter')confirmChain();else chainBack()
     return true
   }
   if(chain&&ctrl&&k==='z'){e.preventDefault();chainBack();return true}
   if(k==='control'){ctrlDown=true;updatePaperCursorMode();return false}
   if(k==='alt'){altDown=true;updatePaperCursorMode();e.preventDefault();return true}
   if((k===' '||k==='enter')&&e.target.closest('button'))return true
   if(k===' '){spaceDown=true;updatePaperCursorMode();e.preventDefault();return true}
   if(!ctrl&&!e.altKey&&k==='q'){if(!e.repeat)action('paintQuick');e.preventDefault();return true}
   if(!quick&&e.altKey&&!ctrl&&(k==='['||k===']')){
     const next=layers[activeAt()+(k===']'?1:-1)]
     if(next&&!record&&!gesture&&!chain){dropObject();setLayer(next);display()}
     e.preventDefault();return true
   }
   if(ctrl&&['1','2','3'].includes(k))toggleSnap(Number(k))
   else if(!ctrl&&!e.altKey&&cels.length>1&&['pageup','pagedown'].includes(k))action(k==='pageup'?'paintPrevCel':'paintNextCel')
   else if(tool()==='ruler'&&!marquee&&['delete','backspace'].includes(k))removeRule()
   else if(tool()==='moveGrid'&&!marquee&&['delete','backspace'].includes(k)){recordGuides(rules,null);snapGrid=false}
   else if(ctrl&&k==='t')action('paintScaleRotate')
   else if(ctrl&&k==='a')action('paintSelectAll')
   else if(ctrl&&k==='d')action(e.shiftKey?'paintReselect':'paintDeselect')
   else if(e.shiftKey&&(k==='i'||k==='f7'))action('paintInvert')
   else if(ctrl&&e.shiftKey&&k==='n')action('paintAddLayer')
   else if(ctrl&&(k==='c'||k==='x')){
     layerClip=clipboardImage()
     if(layerClip&&k==='x')action(marquee?'paintInside':'paintClear')
   }
   else if(ctrl&&k==='v'){if(!quick&&!record&&!gesture&&layerClip)copyToLayer(false,true)}
   else if(marquee&&['arrowleft','arrowright','arrowup','arrowdown'].includes(k)&&!e.target.matches('input')){
     const step=Math.round(scale*(e.shiftKey?10:1))
     nudgeSelection(k==='arrowleft'?-step:k==='arrowright'?step:0,k==='arrowup'?-step:k==='arrowdown'?step:0,ctrl||tool()==='moveLayer'||linkImage)
   }
   else if(k==='escape'&&marquee)action('paintDeselect')
   else if(k==='escape')action(full()?'paintExpand':'paintClose')
   else if(ctrl&&k==='z')action(e.shiftKey?'paintRedo':'paintUndo')
   else if(ctrl&&k==='y')action('paintRedo')
   else if(ctrl&&k==='0'){resetView();showHud('100%',paper.clientWidth/2,paper.clientHeight/2,true)}
   else if(ctrl&&(k==='='||k==='+'||k==='-')){
     setZoom(view.zoom*(k==='-'?1/1.25:1.25),paper.clientWidth/2,paper.clientHeight/2)
     showHud(Math.round(view.zoom*100)+'%',paper.clientWidth/2,paper.clientHeight/2,true)
   }
   else if(!ctrl&&!e.altKey&&hasSize()&&(k==='['||k===']'))stepSize(k===']')
   else if(!ctrl&&!e.altKey&&['h','r','/'].includes(k)){
     cancelDraft();if(record||gesture)finish()
     navOverride={h:'hand',r:'rotate','/':'zoom'}[k];display()
   }
   else if(!ctrl&&!e.altKey&&!e.shiftKey&&switchGroups[k]&&switchByKey(k)){}
   else if(!ctrl&&!e.altKey&&(k==='b'||k==='p')){
     navOverride='';erase=false;transparentInk=false;eyedropMode=false
     if(current()?.kind==='other'||brush.eraser){
       const n=by.get(lastPen)||S.nodes.find(n=>editable(n)&&n.toolType!=='eraser')
       if(n)openGroup(n.parent,n.id)
     }
     display()
   }
   else if(!ctrl&&!e.altKey&&k==='e'){navOverride='';erase=true;transparentInk=false;eyedropMode=false;display()}
   else if(!ctrl&&!e.altKey&&k==='i'){action('paintPick')}
   else if(!ctrl&&!e.altKey&&k==='x'){swapColors()}
   else if(!ctrl&&!e.altKey&&k==='c'){action('paintTrans')}
   else if(!ctrl&&!e.altKey&&k==='m'){action('paintMix')}
   else if(k==='delete'||k==='backspace'){
     if(e.altKey)action('paintFlood')
     else if(e.shiftKey){if(marquee)action('paintOutside')}
     else action(marquee?'paintInside':'paintClear')
   }
   else return panel.contains(e.target)
   e.preventDefault();return true
 }
 // Build toolbar controls (strictly icon-only buttons with SVG, aria-label and data-tip).
 function relocalizePadChrome(){
   label(control('Workshop')||$('paintWindow').querySelector('[data-act="workshop"]'),tr('pad.win.workshop'))
   label(control('ShowLight'),tr(light?.shown?'pad.win.hideLight':'pad.win.showLight'))
   label(control('Rulers'),tr(rulesShown?'pad.win.hideRulers':'pad.win.showRulers'))
   label(control('Layers'),tr('pad.win.layers'))
   label(control('Close'),tr('pad.win.close'))
   label(control('PrevCel'),tr('pad.frames.prev'))
   label(control('NextCel'),tr('pad.frames.next'))
   frameBox.querySelector('output')?.setAttribute('aria-label',tr('pad.frames.countAria'))
   label(control('TransformKeep'),tr('pad.transform.keepAspect'))
   label(control('TransformMask'),tr('pad.transform.maskOnly'))
   label(control('TransformFlipX'),tr('pad.transform.flipX'))
   label(control('TransformFlipY'),tr('pad.transform.flipY'))
   label(control('TransformReset'),tr('pad.transform.reset'))
   label(control('TransformApply'),tr('pad.transform.apply'))
   label(control('TransformCancel'),tr('pad.transform.cancel'))
   label(control('Swatch'),tr('pad.bar.swatch'))
   control('Swatch').dataset.key=tr('pad.bar.swatchKey')
   label(control('Pick'),tr('pad.bar.pick'))
   control('Pick').dataset.key=tr('pad.bar.pickKey')
   label(control('Eraser'),tr('pad.bar.eraser'))
   label(control('Reset'),tr('pad.bar.resetSize'))
   label(control('Undo'),tr('pad.bar.undo'))
   label(control('Redo'),tr('pad.bar.redo'))
   label(control('Clear'),tr('pad.bar.clear'))
   label(control('Force'),tr('pad.bar.forceSize'))
   label(control('ViewReset'),tr('pad.bar.viewReset'))
   for(const b of $('paintPresets').querySelectorAll('[data-color]'))label(b,tr('pad.swatchPreset',{color:b.dataset.color}))
   label(popControl('MainInk'),tr('pad.pop.mainInk'))
   label(popControl('SubInk'),tr('pad.pop.subInk'))
   label(popControl('Swap'),tr('pad.pop.swap'))
   label(popControl('Trans'),tr('pad.pop.trans'))
   hexInput.setAttribute('aria-label',tr(editingSub?'pad.hex.sub':'pad.hex.main'))
   $('paintSize').setAttribute('aria-valuetext',tr('pad.sizeValueText',{value:$('paintSize').value}))
   makeLauncher()
   renderTypeActions()
   if(optionBox.matches?.(':popover-open'))optionsPanel()
   if(layerBox.matches?.(':popover-open'))renderLayers()
   feedback(Number($('paintPressure').value)||0)
   display()
 }
 $('paintWindow').innerHTML=btn('workshop',tr('pad.win.workshop'),'workshop')+btn('quickMask',tr('pad.win.quickMask'),'paintQuick')+btn('lightSheet',tr('pad.win.lightTable'),'paintShowLight')+btn('ruleMark',tr('pad.win.rulers'),'paintRulers')+btn('layers',tr('pad.win.layers'),'paintLayers')+btn('expand',tr('pad.win.expand'),'paintExpand')+btn('x',tr('pad.win.close'),'paintClose')
 control('ShowLight').hidden=true
 frameBox.innerHTML=btn('prevCel',tr('pad.frames.prev'),'paintPrevCel')+'<output aria-label="'+esc(tr('pad.frames.countAria'))+'"></output>'+
   btn('nextCel',tr('pad.frames.next'),'paintNextCel')
 control('Rulers').hidden=true
 control('Layers').setAttribute('popovertarget','padLayers')
 makeLauncher()
 transformBar.innerHTML=btn('lock',tr('pad.transform.keepAspect'),'paintTransformKeep')+
   btn('marquee',tr('pad.transform.maskOnly'),'paintTransformMask')+sep+
   btn('symLine',tr('pad.transform.flipX'),'paintTransformFlipX')+btn('flipVertical',tr('pad.transform.flipY'),'paintTransformFlipY')+
   btn('restore',tr('pad.transform.reset'),'paintTransformReset')+sep+
   btn('check',tr('pad.transform.apply'),'paintTransformApply')+btn('x',tr('pad.transform.cancel'),'paintTransformCancel')
 transformBar.onpointerdown=e=>e.stopPropagation()
 $('paintInks').innerHTML=
  btn('pad',tr('pad.bar.swatch'),'paintSwatch')+
  btn('eyedrop',tr('pad.bar.pick'),'paintPick')+
  btn('blend',tr('pad.bar.mixOn'),'paintMix')+
  btn('sliders',tr('pad.bar.options'),'paintOptions')+
  btn('eraser',tr('pad.bar.eraser'),'paintEraser')+
  btn('contrast',tr('pad.bar.paper'),'paintPaper')
 $('paintEdit').innerHTML=btn('restore',tr('pad.bar.resetSize'),'paintReset')+sep+btn('undo',tr('pad.bar.undo'),'paintUndo')+
  btn('redo',tr('pad.bar.redo'),'paintRedo')+btn('trash',tr('pad.bar.clear'),'paintClear',true,'danger')
 $('paintModes').innerHTML=btn('dynamics',tr('pad.bar.syncPressure'),'paintPressure')+btn('pressSize',tr('pad.bar.forceSize'),'paintForce')+
  btn('viewReset',tr('pad.bar.viewReset'),'paintViewReset')
 control('ViewReset').hidden=true
 control('Options').hidden=true
 control('Options').setAttribute('popovertarget','toolOptions')
 control('Pressure').querySelector('svg').id='paintCurve'
 control('Swatch').dataset.key=tr('pad.bar.swatchKey')
 if('popover' in HTMLElement.prototype)control('Swatch').setAttribute('popovertarget','paintColorPop')
 pop.addEventListener('toggle',e=>{
   if(e.newState==='open'){editSwatch(false);positionPopover()}
   else editingSub=false
 })
 control('Pick').dataset.key=tr('pad.bar.pickKey')
 control('Mix').dataset.key='Shift + M'
 control('Eraser').dataset.key='E / B'
 control('Clear').dataset.key='Delete'
 $('paintPresets').innerHTML=presets.map(c=>{
  const tip=esc(tr('pad.swatchPreset',{color:c}))
  return '<button type="button" aria-label="'+tip+'" data-tip="'+tip+'" data-act="paintPreset" data-color="'+c+'">'+
  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="'+c+'" stroke="#17181b" stroke-width="1.5"/>'+
  '<circle cx="12" cy="12" r="9" fill="none" stroke="#ffffff40" stroke-width="1"/></svg></button>'
 }).join('')
 const inkButtons=[['MainInk',tr('pad.pop.mainInk')],['SubInk',tr('pad.pop.subInk')]].map(([name,lbl])=>
   '<button type="button" aria-label="'+esc(lbl)+'" data-tip="'+esc(lbl)+'" data-act="paint'+name+'">'+
   '<svg viewBox="0 0 20 20" aria-hidden="true"><rect x="2" y="2" width="16" height="16" rx="3" stroke="#ffffff60"/></svg></button>'
 ).join('')
 $('paintPopTools').innerHTML=inkButtons+btn('swap',tr('pad.pop.swap'),'paintSwap')+btn('trans',tr('pad.pop.trans'),'paintTrans')
 popControl('Swap').dataset.key='X'
 popControl('Trans').dataset.key='C'
 drawHueBar();setFg(fgColor)
 control('Swatch').addEventListener('contextmenu',e=>{e.preventDefault();swapColors()})
 // Interactive HSV square and Hue bar dragging.
 function bindDrag(box,fn){
   let pid=null
   const update=e=>{
     const r=box.getBoundingClientRect()
     fn(clamp((e.clientX-r.left)/r.width,0,1),clamp((e.clientY-r.top)/r.height,0,1))
   }
   box.onpointerdown=e=>{
     if(e.button!==0)return
     e.preventDefault();pid=e.pointerId;try{box.setPointerCapture(pid)}catch{}
     transparentInk=false;erase=false;eyedropMode=false;update(e);display()
   }
   box.onpointermove=e=>{if(pid===e.pointerId)update(e)}
   box.onpointerup=box.onpointercancel=box.onlostpointercapture=e=>{if(pid===e.pointerId)pid=null}
 }
 bindDrag($('paintSvBox'),(s,y)=>{hsv[1]=s;hsv[2]=1-y;setPickerColor(rgbToHex(...hsvToRgb(...hsv)),true)})
 bindDrag($('paintHueBox'),x=>{hsv[0]=x*360;setPickerColor(rgbToHex(...hsvToRgb(...hsv)),true)})
 hexInput.addEventListener('input',()=>{
   let v=hexInput.value.trim()
   if(v&&!v.startsWith('#'))v='#'+v
   if(/^#[a-f0-9]{6}$/i.test(v)){transparentInk=false;erase=false;eyedropMode=false;setPickerColor(v);display()}
 })
 $('paintSize').oninput=e=>editSize(Number(e.target.value))
 $('paintSize').onchange=e=>studio?.onSize?.(Number(e.target.value),true)
 $('paintColor').oninput=()=>{transparentInk=false;erase=false;setFg($('paintColor').value);display()}
 paper.addEventListener('wheel',e=>{
   if(record||gesture)return
   if(e.shiftKey&&!e.ctrlKey){
     e.preventDefault();rotateView(view.angle+Math.sign(e.deltaY)*Math.PI/36);return
   }
   if(!e.ctrlKey&&tool()!=='zoom')return
   e.preventDefault()
   const box=paper.getBoundingClientRect(),px=e.clientX-box.left,py=e.clientY-box.top
   const step=e.deltaY<0?1.15:1/1.15
   setZoom(view.zoom*step,px,py)
   showHud(Math.round(view.zoom*100)+'%',px,py,true)
 },{passive:false})
 panel.addEventListener('pointerenter',()=>{hoveringPad=true})
 panel.addEventListener('pointerleave',()=>{hoveringPad=false})
 paper.onpointerdown=begin;paper.onpointermove=move
 for(const type of ['pointerup','pointercancel','lostpointercapture'])paper.addEventListener(type,finish)
 paper.onpointerleave=()=>{if(!gesture)cursor.hidden=true}
 paper.ondblclick=e=>{
   if(deform&&!transformBar.contains(e.target)){e.preventDefault();transformAction('paintTransformApply');return}
   if(tool()==='rotate'&&brush.rotateDoubleClick!==0&&brush.rotateDoubleClick!==false){
     e.preventDefault();rotateView(0)
   }
 }
 canvas.oncontextmenu=e=>e.preventDefault()
 dragHandle($('paintGrip'),false);dragHandle($('paintResize'),true)
 $('paintGrip').ondblclick=()=>action('paintExpand')
 new ResizeObserver(sizePaper).observe(paper)
 window.addEventListener('resize',()=>{reposition();if(pop.matches?.(':popover-open'))positionPopover()})
 window.addEventListener('keyup',e=>{
   const k=e.key.toLowerCase()
   if(k==='control'){ctrlDown=false;updatePaperCursorMode()}
   else if(k==='alt'){
     if(altDown&&!panel.hidden)e.preventDefault()
     altDown=false;updatePaperCursorMode()
   }else if(k===' '){spaceDown=false;updatePaperCursorMode()}
 })
 window.addEventListener('blur',()=>{
   finish();placement=null;cursor.hidden=true;hideHud()
   spaceDown=altDown=ctrlDown=hoveringPad=false;updatePaperCursorMode()
 })
 document.addEventListener('visibilitychange',()=>{if(document.hidden)finish();else refreshEdges()})
 function enterWorkshop(onSize,onColorChange){
   if(studio)return
   if(deform)finishTransform(false)
   if(editing)finishType(true,false)
   if(quick)leaveQuick(true)
   cancelChain();cancelDraft();dropObject();finish()
   for(const box of [pop,layerBox,optionBox])if(box.matches?.(':popover-open'))box.hidePopover()
   clearTimeout(timer);requestID++
   studio={onSize,onColorChange,hidden:panel.hidden,full:full(),focus:document.activeElement,request:0,
     node:{id:'workshop',kind:'brush',name:tr('app.workshop'),toolType:'brush'},
     previous:{view,forceSize,erase,mixOverride,navOverride,transparentInk,eyedropMode,applied}}
   panel.hidden=false;panel.classList.add('workshop')
   panel.classList.remove('expanded')
   for(const el of document.querySelectorAll('body > header,body > main,body > footer'))el.inert=true
   loading=true;forceSize=false;erase=false;transparentInk=false;eyedropMode=false;mixOverride=null
   navOverride='';applied='';resetView();sizePaper();refreshEdges()
   studio.profile=api('paint_settings',{uid:null}).catch(()=>fallback)
   display()
 }
 function leaveWorkshop(){
   if(!studio)return
   if(deform)finishTransform(false)
   if(editing)finishType(true,false)
   if(quick)leaveQuick(true)
   finish();cancelChain();cancelDraft()
   for(const box of [pop,layerBox,optionBox])if(box.matches?.(':popover-open'))box.hidePopover()
   const old=studio;studio=null;requestID++
   panel.classList.remove('workshop')
   panel.hidden=old.hidden;panel.classList.toggle('expanded',old.full)
   for(const el of document.querySelectorAll('body > header,body > main,body > footer'))el.inert=false
   ;({view,forceSize,erase,mixOverride,navOverride,transparentInk,eyedropMode}=old.previous)
   loading=false;applied='';canvas.removeAttribute('aria-busy')
   if(!panel.hidden){reposition();sizePaper();applyView();refreshEdges();readSettings()}
   else{if(antFrame)cancelAnimationFrame(antFrame);controls()}
   const target=old.focus?.isConnected&&old.focus!==document.body?old.focus:document.querySelector('[data-act="workshop"]')
   target?.focus({preventScroll:true})
 }
 async function workshopBrush(data,name,png){
   if(!studio)return false
   const state=studio,id=++state.request
   const b={...basic,...data.brush}
   const sources=data.assets.map(items=>items.map(u=>u==='custom'?png:u))
   const signature=[...sources.map(items=>items.length),...sources.flat(),b.textureReverse,b.textureContrast,b.textureBrightness,
     b.secondary?.textureReverse,b.secondary?.textureBrightness,b.secondary?.textureContrast,b.dual]
   const same=state.signature?.length===signature.length&&signature.every((k,i)=>k===state.signature[i])
   const [images,adjustment]=await Promise.all([same?assets:loadAssets(b,sources),state.profile])
   if(studio!==state||state.request!==id)return false
   if(record||gesture)finish()
   state.signature=signature
   data.fixedColorTips=images.tips.length>0&&images.tips.every(t=>t.colored)
   data.twoColorTips=images.tips.some(t=>t.duotone)
   state.resetSize=data.resetSize??b.size
   state.node.name=name||tr('app.workshop')
   profile={...adjustment,brush:b};brush=b;assets=images
   loading=false;canvas.removeAttribute('aria-busy')
   mixOverride=null;applied=key();sizes(b.size);display()
   return true
 }
 async function workshopChoice(dest,data,png){
   const b={...basic,...data.brush}
   const urls=data.assets.map(slot=>slot.map(src=>src==='custom'?png:src))
   const images=await loadAssets(b,urls)
   const redraw=()=>{if(studio&&dest.isConnected)workshopStrip(dest,b,images)}
   redraw()
   return redraw
 }
 function workshopStrip(dest,b=brush,images=assets){
   if(!studio||loading)return
   const w=Math.max(1,Math.round(dest.clientWidth*scale)),h=Math.max(1,Math.round(dest.clientHeight*scale))
   if(w<5||h<5)return
   dest.width=w;dest.height=h
   const several=w>=174*scale&&b.jitter?.stroke?.some(Boolean)
   if(dest.id==='wsStrip')dest.setAttribute('aria-label',tr(several?'pad.workshop.stripMulti':'pad.workshop.stripSingle'))
   const g=dest.getContext('2d',{willReadFrequently:true})
   if(!several)return workshopSample(g,b,images,w,h,98317)
   // Reuse seeds across A/B and parameter edits, with a fresh palette per stroke.
   for(const [i,seed] of [98317,32603,84531].entries()){
     const x=Math.round(i*w/3),width=Math.round((i+1)*w/3)-x
     const part=make(width,h)
     workshopSample(part.getContext('2d',{willReadFrequently:true}),b,images,width,h,seed)
     g.drawImage(part,x,0)
   }
 }
 function workshopSample(g,b,images,w,h,seed){
   const layer=make(w,h),output=layer.getContext('2d',{willReadFrequently:true})
   const size=clamp(b.size,1,Math.min(76,h*.55/scale))
   const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
   let r
   if(b.mix){
     const under=make(w,h),underCtx=under.getContext('2d',{willReadFrequently:true})
     underCtx.fillStyle='#9caeb9';underCtx.fillRect(w*.46,0,w*.08,h)
     r=prepareMix(b,images,fgColor,size,underCtx.getImageData(0,0,w,h),true,random)
     r.background=under;r.output=output;r.random=random
   }else r=prepareInk(b,images,fgColor,output,size,random)
   addSecondary(r,images,true)
   const count=Math.max(32,Math.round(w/(4*scale))),margin=Math.max(8,Math.min(w*.15,size*scale*.62+8))
   const points=[]
   let distance=0
   for(let i=0;i<=count;i++){
     const t=i/count,x=margin+(w-margin*2)*t,y=h*(.5-.18*Math.sin((t*2-.12)*Math.PI))
     const p=Math.max(.015,Math.sin(t*Math.PI)**.85)
     if(i)distance+=Math.hypot(x-points[i-1].x,y-points[i-1].y)
     points.push({x,y,t,p})
   }
   r.totalLength=distance/scale
   if(r.second)r.second.totalLength=r.totalLength
   for(const {x,y,t,p} of points){
     r.tilt=.15+.45*t;r.speed=50+450*t
     plot(r,x/scale,y/scale,calibrated?response(profile.points,p):p)
   }
   r.finalizing=true
   if(r.mixImage){
     mergeMixed(r,g,0,0,w,h,r.background)
     watercolorEdge(r,g,0,0,w,h)
   }
   else{
     const result=materialSurface(r,0,0,w,h,make(w,h))
     let ground=null
     if(b.compositeMode){
       // Erasing, compare and alpha-preserving modes need painted pixels.
       ground=make(w,h)
       const bg=ground.getContext('2d')
       for(let i=0;i<3;i++){
         bg.fillStyle=['#b6c6ce','#637684','#ddbf94'][i]
         bg.fillRect(Math.round(w*i/3),0,Math.round(w*(i+1)/3)-Math.round(w*i/3),h)
       }
       if(b.compositeMode===29||b.compositeMode===34)bg.clearRect(Math.round(w*.22),0,Math.round(w*.56),h)
     }
     compositeStroke(g,r,0,0,w,h,result,ground)
     watercolorEdge(r,g,0,0,w,h,result)
   }
 }
 function workshopCapture(){
   if(record||gesture)finish()
   const w=canvas.width,h=canvas.height,region=maskAt(marquee,w,h)
   const im=referenceImage({multiple:true,excludePaper:true}),d=im.data
   let l=w,t=h,r=-1,b=-1
   for(let i=0;i<w*h;i++){
     if(region)d[i*4+3]=Math.round(d[i*4+3]*region[i]/255)
     if(!d[i*4+3])continue
     const x=i%w,y=Math.floor(i/w)
     l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y)
   }
   if(r<l)throw Error(tr(region?'pad.workshop.emptySelection':'pad.workshop.emptyCanvas'))
   const crop=make(r-l+1,b-t+1)
   crop.getContext('2d').putImageData(im,-l,-t)
   return crop
 }
 return {trigger,selection,reselect,action,shortcut,enterWorkshop,leaveWorkshop,
   workshopBrush,workshopCapture,workshopStrip,workshopChoice,relocalize:relocalizePadChrome}
}
const paintPad=createPaintPad()
I18N.onChange(relocalizeApp)
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=icon(el.dataset.i))
$('tree').setAttribute('role','tree')
window.addEventListener('focus',()=>poll())
setInterval(()=>poll(),2500)
startup()
updateBadge()
setTimeout(()=>updateRequest(),3200)
// The native launcher accepts the window only after this renderer ran the app.
syncAppTitle()
