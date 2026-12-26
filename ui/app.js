const paths={
 pad:'M4 4h11m5 8v8H4V4m4 11 4-1L22 4l-3-3L9 11zM16 4l3 3M7 17h5',
 grip:'M9 5v.25m0 6.5V12m0 6.75V19M15 5v.25m0 6.5V12m0 6.75V19',
 resize:'M5 20 20 5m-8 15 8-8m-2 8 2-2',
 expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
 shrink:'M10 4v6H4m16 0h-6V4m0 16v-6h6M4 14h6v6',
 dynamics:'M3 20h18M3 20V4m2 13c13 0 5-12 15-12M17 5a2.5 2.5 0 1 0 5 0 2.5 2.5 0 0 0-5 0',
 pressSize:'M4 19c8 0 5-14 16-14-6 4-2 14-16 14Z',
 sliders:'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M7 4h4v4H7zM14 10h4v4h-4zM8 16h4v4H8z',
 update:'M4 12a8 8 0 1 1 3 6.2M4 17v4h4M12 7v10m-4-4 4 4 4-4',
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
 left:'M3 4h18v16H3zM9 4v16',right:'M3 4h18v16H3zM15 4v16',
 folder:'M3 6v13h18V7h-9l-2-3H3z',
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
const categories={basic:'基础笔尖',mask:'素材笔尖',tex:'纹理',multi:'多笔尖',ribbon:'连续图案',space:'间隔笔尖',dual:'双重笔刷',spray:'喷散',dot:'像素', 'no-tip':'几何近似',unknown:'未知'}
const style=n=>n.kind==='other'?'其他工具':categories[n.style]||'笔刷'
const source=n=>n.native?'原生预览':n.kind==='brush'?'模拟预览':'无预览'
const fmt=n=>n.toLocaleString('zh-CN')
const lower=s=>String(s).normalize('NFKC').toLowerCase()
const short=n=>n.length>32?n.slice(0,32)+'…':n
const items=()=>S.nodes.filter(n=>n.kind==='brush')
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
     throw Object.assign(Error(S.writeBlock||'状态已改变，请重新核对草稿。'),{writeBlocked:true})
   }
 }
 let res=await fetch('api',{method:'POST',headers:{'Content-Type':'application/json','X-Brush':'1'},
   body:JSON.stringify({cmd,rev:S?.rev,...args})})
 let j=await res.json()
 if(!res.ok||j.error&&!cmd.startsWith('update_'))throw Object.assign(Error(j.error||'请求失败，请刷新'),{serverStatus:res.status})
 return j
}
function indexData(data){
 S=data;by=new Map();kids=new Map();counts=new Map()
 for(const n of data.nodes){
   by.set(n.id,n);kids.set(n.id,[]);counts.set(n.id,n.kind==='brush'?1:0)
   if(n.parent)kids.get(n.parent).push(n)
 }
 for(const n of [...S.nodes].reverse())if(n.parent)counts.set(n.parent,counts.get(n.parent)+counts.get(n.id))
}
function chooseStart(){
 let n=by.get(S.current)
 if(n?.kind!=='brush')n=S.nodes.find(n=>n.kind==='group'&&n.name==='鉛筆')||S.nodes.find(n=>n.kind==='brush')
 const g=n?.kind==='brush'?by.get(n.parent):n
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
 const msg=e.message==='Failed to fetch'?'本地服务连接中断，请重新打开程序':e.message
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
 if(!ops.length)return notifyError(Error('没有需要变更的内容'))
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
 const desc=error?.message==='Failed to fetch'?'本地服务连接中断':error?.message||'未收到有效结果'
 modal(started?'执行结果待核对':'暂时无法实时应用',
   '<p role="alert">'+esc(desc)+'</p><p>'+(started?'部分操作可能已经完成。请先在 CSP 核对，再刷新草稿。':'草稿仍保留。请检查 CSP 窗口和分组，或退出 CSP 后写入。')+'</p>',
   btn('x','关闭并刷新','close',false,'main'))
 $('dialogbuttons').firstElementChild.focus()
}
async function nativePlan(){
 if(busy||!reviewing||!$('dialog').open||!nativeReady())return
 const rev=S.rev
 busyOn(true)
 modal('核对实时应用','<p class="nativeProgress" role="status">正在检查草稿和 CSP 窗口…</p>')
 try{
   const plan=await api('native_plan')
   if(!$('dialog').open)return
   if(!nativeReady()||rev!==S.rev||typeof plan.token!=='string'||!plan.token||
       !Number.isSafeInteger(plan.count)||plan.count<1||!Array.isArray(plan.targets)||
       plan.targets.some(t=>!t||typeof t.label!=='string'||typeof t.key!=='string')){
     throw Error('操作计划已失效，请刷新后重新核对')
   }
   const detail=Array.isArray(plan.instructions)?plan.instructions.join(' '):plan.instructions
   const list=plan.targets.map(t=>'<li>'+icon(t.kind==='group'?'folder':'pen')+'<span>'+esc(t.label)+'</span></li>').join('')
   modal('通过 CSP 实时应用 · '+fmt(plan.count)+' 项',
     '<p>保持目标分组和笔刷行可见。按提示在 CSP 单击选中目标，鼠标停在中间按 <kbd>F8</kbd> 定位，按 <kbd>Esc</kbd> 停止。</p>'+
     (list?'<ul class="nativeTargets" aria-label="待定位目标" tabindex="0">'+list+'</ul>':'')+
     (detail?'<small class="nativeHint">'+esc(detail)+'</small>':'')+
     '<p>先备份工具库，再由 CSP 执行。期间会占用鼠标和焦点，请暂停绘画。停止后已完成的操作会保留。</p>'+
     '<label class="nativeConsent"><input id="nativeAck" type="checkbox">已核对本次操作，允许控制 CSP</label>',
     btn('undo','返回草稿','review')+btn('check','确认并通过 CSP 执行','ok',true,'main'),
     ()=>{if($('nativeAck')?.checked&&$('dialog').open)nativeApply(plan.token,rev)})
   pendingWrite='native_apply'
   $('nativeAck').onchange=()=>{$('dialogbuttons').querySelector('[data-act="ok"]').disabled=!$('nativeAck').checked||!nativeReady()}
 }catch(e){if($('dialog').open)nativeFailure(e,false)}
 finally{busyOn(false)}
}
async function nativeApply(token,rev){
 if(busy||!nativeReady()||S.rev!==rev)return
 nativeBusy=true;busyOn(true)
 modal('正在通过 CSP 执行',
   '<p role="status" class="nativeProgress">请按提示单击选中每一项，鼠标停在中间按 <kbd>F8</kbd>，按 <kbd>Esc</kbd> 停止。</p><small>请等待保存与核对完成，勿关闭管理器。</small>')
 $('close').replaceChildren()
 try{
   const data=await api('native_apply',{confirm:'native_apply',token})
   const r=data?.nativeResult
   if(!Array.isArray(data?.nodes)||!r||typeof r.complete!=='boolean'||!Number.isSafeInteger(r.verified)||
      !Number.isSafeInteger(r.total)||r.verified<0||r.total<1||r.verified>r.total)throw Error('没有收到完整的核验结果')
   accept(data);render()
   const done=r.complete&&r.verified===r.total&&!S.conflict&&!S.steps.length
   modal(done?'CSP 已完成并核验':'已停止，请核对 CSP',
     '<p class="nativeSummary" role="status">'+icon(done?'check':'warning')+'已核验 '+fmt(r.verified)+' / '+fmt(r.total)+' 项</p>'+
     (r.message||data.notice?'<p>'+esc(r.message||data.notice)+'</p>':'')+
     (done?'':'<p>请先检查 CSP 中的实际结果和剩余草稿，避免重复操作。</p>')+
     (r.backup?'<small>操作前备份 · 恢复需完全退出 CSP</small><p class="file" id="filename">'+esc(r.backup)+'</p>':''),
     (r.backup?btn('copy','复制备份路径','copy'):'')+btn('check','关闭并刷新','close',false,'main'))
   $('dialogbuttons').lastElementChild.focus()
 }catch(e){nativeFailure(e,true)}
 finally{nativeBusy=false;busyOn(false)}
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
     }else if(force)toast('已重新读取 CSP 工具库')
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
     $('rows').innerHTML='<div class="waiting">'+esc(e.message)+'<br>正在重试…</div>'
     if(!$('bar').querySelector('[data-act="snapshot"]'))$('bar').innerHTML=btn('archive','备份与恢复笔刷配置','snapshot')+paintPad.trigger()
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
 const preferred=kids.get(id).find(g=>g.id===t.selected&&(!g.hidden||counts.get(g.id)))
 const first=preferred||kids.get(id).find(g=>!g.hidden||counts.get(g.id))
 openGroup(first?.id||id)
}
function renderPalette(){
 const tool=currentTool(),rail=$('rail'),shelf=$('shelf')
 const list=[by.get(S.root),...kids.get(S.root).filter(n=>!n.hidden||counts.get(n.id))]
 rail.innerHTML=list.map(t=>{
   const on=!q&&tool.id===t.id,label=esc(t.name||'全部笔刷')
   return '<button data-tool="'+t.id+'" aria-label="'+label+'" aria-pressed="'+on+'" data-tip="'+label+
    '" data-detail="'+fmt(counts.get(t.id))+' 支笔刷" class="'+(on?'on':'')+'">'+toolGlyph(t)+'</button>'
 }).join('')
 const groups=tool.kind!=='tool'||q?[]:kids.get(tool.id).filter(g=>!g.hidden||counts.get(g.id)||g.id===group)
 const changed=shelf.dataset.tool!==tool.id
 shelf.dataset.tool=tool.id
 shelf.hidden=!groups.length
 shelf.innerHTML=groups.map(g=>{
   const active=g.id===group
   return '<div role="tab" tabindex="'+(active||group===tool.id&&g===groups[0]?0:-1)+'" aria-selected="'+active+
    '" aria-controls="rows" data-nav="'+g.id+'" data-tip="'+esc(g.name)+'" data-detail="'+fmt(counts.get(g.id))+
    ' 支笔刷" class="group'+(active?' current':'')+'" draggable="'+(!g.hidden&&!S.conflict)+'">'+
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
 const count=counts.get(n.id),isTool=n.kind==='tool',op=expanded.has(n.id)
 const current=n.id===group&&!q
 return '<div class="navitem '+(current?'current ':'')+level+'" tabindex="0" role="treeitem" aria-selected="'+current+'" '+(isTool?'aria-expanded="'+op+'"':'')+
 ' data-nav="'+n.id+'" '+(n.kind==='group'&&!n.hidden?'draggable="true"':'')+'>'+
 (isTool?'<span class="arrow">'+icon(op?'open':'next')+'</span>':'')+
 (isTool||level==='all'?toolGlyph(n):icon('folder'))+'<span>'+esc(n.name||'全部笔刷')+'</span><small>'+fmt(count)+'</small></div>'
}
function renderTree(){
 renderPalette()
 let nav=navItem(by.get(S.root),'all')
 for(const t of kids.get(S.root)){
   if(!counts.get(t.id)&&!allTools&&t.id!==currentTool().id)continue
   nav+=navItem(t,'tool')
   if(expanded.has(t.id))for(const g of kids.get(t.id)){
     if(counts.get(g.id)||allTools||g.id===group)nav+=navItem(g,'group')
   }
 }
 $('tree').innerHTML=nav
 $('folders').innerHTML=btn('target',follow?'停止跟随 CSP 当前笔刷':'定位并跟随 CSP 当前笔刷','locate',false,follow?'on':'')+
 btn('show',allTools?'只列有笔刷的分组':'列出所有工具组','more',false,allTools?'on':'')+
 btn('collapse','折叠工具组','collapse')+btn('x','收起分组树','left')
}
function renderBar(){
 const dirty=S.steps.length>0
 $('sync').className=offline||S.conflict?'bad':S.running?'watch':'ready'
 $('sync').lastElementChild.textContent=offline?'连接中断':S.conflict?'布局冲突':S.test?'副本模式':S.running?'CSP 运行中':'CSP 已退出'
 $('sync').dataset.tip=offline?'同步暂停，正在重试':S.conflict?'核对草稿后重新预演':S.running?'可通过 CSP 界面应用草稿，退出后可直接写入':'应用前自动备份工具库'
 if(S.writeBlock){
   $('sync').className='bad restricted'
   $('sync').dataset.tip=$('sync').lastElementChild.textContent+' · '+S.writeBlock
   $('sync').lastElementChild.textContent='写入受限'
 }
 $('bar').innerHTML=btn('undo','撤销  Ctrl Z','undo',!dirty||S.conflict)+btn('redo','重做  Ctrl Y','redo',!S.redo||S.conflict)+sep+
 btn('refresh','重新读取  F5','refresh')+
 btn('archive','备份与恢复笔刷配置','snapshot',false,snapshotActive()?'on':'')+
 btn('tray','草稿与备份  Ctrl S','review',false,dirty?'has':'')+
 btn('save',S.writeBlock?'核对草稿与写入限制':S.conflict?'核对布局冲突':S.running?'核对草稿并通过 CSP 应用':'预览并应用到 CSP','review',!dirty&&!S.conflict,'main')+sep+
 paintPad.trigger()+btn('right','显示或收起笔刷详情','right')
 $('pending').textContent=S.conflict?'草稿待核对':dirty?S.steps.length+' 步草稿已保存':'无待应用变更'
 $('pending').className=dirty?'dirty':''
 $('warning').hidden=!S.conflict&&!S.warnings.length
 $('warning').innerHTML=S.conflict?'CSP 的分组或名称已变动，正在显示最新布局。请在草稿中核对后重新预演。'+btn('tray','核对草稿','review'):esc(S.warnings.join(' · '))
}
function renderActions(){
 const n=targets().length,disabled=!n||S.conflict,sort=!activeGroup()||S.conflict
 $('actions').innerHTML=btn('rename','批量重命名  F2','rename',disabled)+btn('move','移动到分组  Ctrl M','move',disabled)+
 btn('folderadd','将所选笔刷移至新组','group',disabled)+sep+btn('up','上移  Alt ↑','up',sort||!n)+btn('down','下移  Alt ↓','down',sort||!n)+
 btn('sort','分组排序','sort',sort||visible.filter(editable).length<2)+sep+
 btn('filter','按笔刷类型或预览来源筛选','filter',false,filter?'on':'')
 $('selection').textContent=n?'已选 '+fmt(n)+' 支':''
 $('total').textContent='笔刷总数  '+fmt(counts.get(S.root))
 const size=visible.filter(editable).length
 $('allBox').innerHTML='<input type="checkbox" aria-label="全选当前笔刷" data-tip="全选当前笔刷" data-key="Ctrl A" id="checkAll" '+(!size?'disabled':'')+'>'
 $('checkAll').checked=n>0&&size===n;$('checkAll').indeterminate=n>0&&n<size
 const tiles=document.body.classList.contains('tiles')
 $('viewbar').innerHTML=btn('contrast',light?'切换为深色预览':'切换为浅色预览','light',false,light?'on':'')+sep+
  btn('gridview','笔触网格','tiles',false,tiles?'on':'')+btn('listview','详细列表','list',false,tiles?'':'on')
 $('viewbar').querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.classList.contains('on')))
}
function crumb(){
 const n=by.get(group),g=n.kind==='group'
 const title=q?'搜索结果':n.name||'全部笔刷'
 const info=fmt(visible.length)+' 个子工具，含 '+fmt(visible.filter(x=>x.kind==='brush').length)+' 支笔刷'
 $('crumb').innerHTML=btn('left','展开或收起分组树','left')+
 (g&&!q?'<span class="anc">'+esc(by.get(n.parent).name)+icon('next')+'</span>':'')+
 '<b data-tip="'+esc(title)+'">'+esc(title)+'</b><small data-tip="'+info+'">'+fmt(visible.length)+'</small>'+
 (g&&!q?btn('write','重命名分组','renamegroup',S.conflict):'')+
 (filter?btn('x','清除筛选','clearfilter'):'')
}
function findRows(){
 const words=lower(q).split(/\s+/)
 return S.nodes.filter(n=>{
   if(!['brush','other'].includes(n.kind))return false
   if(n.kind==='other'&&(q||group===S.root)&&!allTools)return false
   if(filter==='native'?!n.native:filter==='estimate'?n.native||!editable(n):filter&&n.style!==filter)return false
   if(q){
     const value=lower(path(n)+' '+(n.refs||[]).flat().join(' ')+' '+style(n))
     return words.every(w=>value.includes(w))
   }
   return group===S.root||n.parent===group||by.get(n.parent).parent===group
 })
}
function photo(n,large=false){
 if(!n.native&&!n.style)return '<span class="noimg">'+icon('layers')+'</span>'
 return '<img draggable="false" width="191" height="35" '+(large?'':'loading="lazy"')+' alt="" src="img/'+S.preview+'/'+n.id+'">'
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
    '<span class="cell">'+(writable?'<input type="checkbox" tabindex="-1" aria-label="选择 '+esc(n.name)+'" '+(sel?'checked':'')+'>':icon('layers'))+'</span>'+
    '<div class="sample">'+photo(n)+'</div><div class="names" data-tip="'+esc(path(n))+'"><span>'+esc(n.name)+'</span>'+
    (nested?'<small>'+esc(by.get(par.parent).name+' / '+par.name)+'</small>':'')+'</div>'+
    '<span class="styleCol">'+style(n)+'</span><span class="marks">'+(n.locked?icon('lock'):'')+
    (n.native||writable?'<i data-tip="'+source(n)+'" class="'+(n.native?'':'approx')+'"></i>':'')+'</span></div>'
 }).join('')
 $('rows').innerHTML=html||'<div class="waiting">'+icon('search')+'没有匹配的笔刷'+
   (q||filter?btn('x','清除搜索和筛选','resetSearch'):'')+'</div>'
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
 $('inspectbar').innerHTML=btn('target',follow?'停止跟随 CSP 当前笔刷':'定位并跟随 CSP 当前笔刷','locate',!by.has(S.current),follow?'on':'')+btn('x','收起详情','right')
 if(!n){$('inspector').innerHTML='<div class="waiting">'+icon('brush')+'未选择笔刷</div>';return}
 const fact=(label,v,pct)=>'<div class="fact"><span>'+label+'</span>'+
   (pct==null?'':'<meter min="0" max="100" aria-label="'+label+'" value="'+esc(pct)+'"></meter>')+'<b>'+esc(v)+'</b></div>'
 let html='<div class="detail"><h2>'+toolGlyph(n)+'<span>'+esc(n.name)+'</span></h2><small>'+esc(path(n).split(' / ').slice(0,2).join(' / '))+'</small>'+
 '<div class="large '+(light?'light':'')+'">'+photo(n,true)+'</div><div class="meta">'+style(n)+'<span><i class="'+(n.native?'':'approx')+'"></i>'+source(n)+'</span></div></div>'
 if(n.style){
  html+='<div class="facts">'+fact('笔刷尺寸',n.size?n.size+' '+n.unit:'—')+fact('不透明度',n.opacity==null?'—':n.opacity+'%',n.opacity)+fact('笔刷浓度',n.flow==null?'—':n.flow+'%',n.flow)+fact('双重笔刷',n.dual?'启用':'关闭')+'</div>'
  for(const [slot,refs] of (n.refs||[]).entries()){
    if(!refs.length&&slot>0)continue
    html+='<div class="material"><h3>'+['笔尖','纹理','第二笔尖','第二纹理'][slot]+' <small>'+refs.length+'</small></h3>'
    if(!refs.length)html+='<small>'+(n.style==='no-tip'?'素材引用为空，使用几何近似':'内置笔尖')+'</small>'
    html+='<div class="refs">'+refs.map((name,i)=>'<button data-act="material" data-slot="'+slot+'" data-index="'+i+'" aria-label="'+esc(name)+'" data-tip="'+esc(name)+'"><img loading="lazy" alt="" src="img/'+S.preview+'/'+n.id+'/'+slot+'/'+i+'"></button>').join('')+'</div>'
    if(refs.length===1)html+='<small>'+esc(refs[0])+'</small>'
    html+='</div>'
  }
 }else html+='<div class="facts">其他工具仅供查看</div>'
 $('inspector').innerHTML=html;$('inspector').scrollTop=0
}

function modal(title,html,buttons='',ok=null){
 hideTip()
 reviewing=false;pendingWrite=''
 $('title').textContent=title
 $('close').innerHTML=btn('x','关闭','close')
 $('content').innerHTML=html+'<div id="problem" role="alert"></div>'
 $('dialogbuttons').innerHTML=buttons
 $('dialogbuttons').hidden=!buttons
 confirmFn=ok
 if(!$('dialog').open)$('dialog').showModal()
 $('content').scrollTop=0
 const first=$('content').querySelector('input,select')
 if(first){first.focus();if(first.type==='text')first.select()}
}
const okBtn=(tip='确认',cls='main')=>btn('check',tip,'ok',false,cls)
const field=(id,label,value='',ph='')=>'<label>'+label+'<input type="text" maxlength="128" autocomplete="off" id="'+id+'" value="'+esc(value)+'" placeholder="'+esc(ph)+'"></label>'
function rename(list){
 if(!list.length)return
 let one=list.length===1
 const html=one?field('newName','名称',list[0].name):
 '<div class="pair">'+field('prefix','前缀')+field('suffix','后缀')+field('find','查找', '', '按原文匹配')+field('replace','替换为')+
 field('format','名称模板','{name}','{name} 原名  {n} 序号')+'<label>起始序号<input id="number" type="number" min="0" max="99999" value="1"></label></div><small>{name} 原名　{n} 序号　{nnn} 三位序号</small><div class="changes" id="renames"></div>'
 let ops=[]
 modal(one?'重命名':'批量重命名 · '+list.length,html,okBtn('确认重命名'),()=>edit(ops,one?'重命名 '+short(list[0].name)+' → '+short(ops[0]?.name||''):'重命名 '+ops.length+' 支笔刷'))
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
   return edit([{op:'move',ids,parent,before}],'调整分组顺序 · '+list[0].name,()=>openGroup(list[0].id))
 }
 return edit([...extra,{op:'move',ids,parent,before}],(same?'调整顺序 · ':'移动至 ')+dest+' · '+ids.length+' 支',()=>{
   if(!same||from!==group||!activeGroup())openGroup(parent,ids[0])
   focusId=ids[0];selected=new Set(ids);anchor=ids[0]
   requestAnimationFrame(()=>$('r'+focusId)?.scrollIntoView({block:'nearest'}))
 })
}
function destination(create=false){
 const list=targets();if(!list.length)return
 const parent=by.get(list[0].parent)
 const tools=kids.get(S.root).filter(t=>!t.hidden)
 const options=tools.map(t=>create?'<option value="'+t.id+'" '+(t.id===parent.parent?'selected':'')+'>'+esc(t.name)+'</option>':
 '<optgroup label="'+esc(t.name)+'">'+kids.get(t.id).filter(g=>!g.hidden).map(g=>'<option value="'+g.id+'" '+(g.id===parent.id?'selected':'')+'>'+esc(t.name+' / '+g.name)+'</option>').join('')+'</optgroup>').join('')
 modal((create?'新建分组':'移动笔刷')+' · '+list.length,
 '<label>'+(create?'所属工具':'目标分组')+'<select id="dest">'+options+'</select></label>'+
 (create?field('gname','新分组名称'):'<label>插入位置<select id="place"><option value="last">末尾</option><option value="first">开头</option></select></label>')+
 '<div class="mini">'+list.slice(0,6).map(n=>'<span>'+esc(n.name)+'</span>').join('')+(list.length>6?'…':'')+'</div>',
 btn(create?'move':'folderadd',create?'移至已有组':'新建分组',create?'move':'group')+okBtn('确认移动'),()=>{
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
 if(ops.length)edit(ops,'调整顺序 · '+by.get(group).name,()=>requestAnimationFrame(()=>$('r'+focusId)?.scrollIntoView({block:'nearest'})))
}
function sortDialog(){
 let list=visible.filter(editable)
 if(list.length<2)return
 modal('分组排序 · '+by.get(group).name,'<label>笔刷顺序<select id="order"><option>名称升序</option><option>名称降序</option><option>笔刷类型</option><option>反转原顺序</option></select></label><small>本组全部 '+list.length+' 支笔刷，其他工具保持原位。</small>',okBtn('按此顺序整理'),()=>{
   const compare=new Intl.Collator('zh-CN',{numeric:true}).compare
   let k=$('order').selectedIndex
   if(k===3)list.reverse()
   else list.sort((a,b)=>k===2?compare(style(a),style(b)):compare(a.name,b.name)*(k===0?1:-1))
   let ops=[],cursor=0,after=null
   const ordered=kids.get(group).map(n=>editable(n)?list[cursor++]:n)
   for(const n of ordered.reverse()){
     if(editable(n))ops.push({op:'move',ids:[n.id],parent:group,before:after})
     after=n.id
   }
   edit(ops,'分组排序 · '+by.get(group).name)
 })
}
function filterDialog(){
 modal('筛选笔刷','<label>显示范围<select id="type">'+Object.entries({'':'全部',native:'原生预览',estimate:'模拟预览',...categories}).map(([k,v])=>'<option value="'+k+'" '+(k===filter?'selected':'')+'>'+v+'</option>').join('')+'</select></label>',okBtn('应用筛选'),()=>{
   filter=$('type').value;$('dialog').close();selected.clear();render(true)
 })
}
function review(){
 const conflict=S.conflict,blocked=offline||S.running||conflict||!!S.writeBlock
 let text=conflict?'工具库已有不同的分组、顺序或名称。可在最新布局上重新预演草稿，原有重做记录将清空。':
   S.running?(S.test?'副本模式仅供预览。':S.steps.length?'可通过 CSP 界面改名、排序和跨组移动。直接写入或恢复备份需先退出 CSP。':'正在跟踪 CSP 已保存的变化。'):
   S.steps.length?'应用前会备份原工具库。重新启动 CSP 后查看变化。':'没有待应用的变更。'
 let rows=S.steps.map((b,i)=>'<details><summary>'+String(i+1).padStart(2,'0')+'　'+esc(b.label)+'</summary>'+
   b.ops.map(o=>'<p>'+esc(o.op==='move'?'移至 '+(by.get(o.parent)?.name||'新分组')+' · '+o.ids.map(id=>by.get(id)?.name||id).join('、')+(o.before?' · 放在「'+(by.get(o.before)?.name||'目标')+'」前':' · 末尾'):o.op==='group'?'新增 '+o.name:(b.names?.[o.id]||'原名')+' → '+o.name)+'</p>').join('')+'</details>').join('')
 const restriction=S.writeBlock?'<p class="writeLimit" role="alert">'+icon('warning')+'<span>'+esc(S.writeBlock)+'</span></p>':''
 modal('草稿与备份',restriction+'<div class="changes">'+rows+'</div>'+(!restriction||conflict?'<p>'+text+'</p>':'')+
   (S.restore?'<small>写入前工具库备份　'+esc(S.restore)+'</small>':'')+'<p class="file">'+esc(S.source)+'</p>',
   btn('trash','放弃草稿','discard',!S.steps.length&&!S.redo,'danger')+
   btn('restore','还原上次写入前的工具库','restore',blocked||!S.restore||!!S.steps.length||!!S.redo)+
   btn('export','另存工具库副本','export',conflict||offline)+
   '<span class="grow"></span>'+
   (conflict?btn('change','在当前布局重新预演','rebase',!S.steps.length,'main'):
    (S.running?btn('target','核对并通过 CSP 原生界面实时应用','native',!nativeReady(),'main'):
     btn('save','核对写入','commit',blocked||!S.steps.length,'main'))))
 reviewing=true
}
let writing=false
async function applyLibrary(cmd){
 if(busy||!S||!$('dialog').open||!['commit','restore'].includes(cmd))return
 if(S.writeBlock||S.running||offline||S.conflict)return review()
 const title=cmd==='commit'?'写入':'恢复'
 const warn=e=>{e.preventDefault();e.returnValue=''}
 writing=true;busyOn(true)
 window.addEventListener('beforeunload',warn)
 modal('正在'+title+' CSP 工具库',
   '<p class="writeProgress" role="status">'+icon('refresh')+'<span id="writeStatus">正在处理备份与核对，请稍候</span><span id="writeTime" aria-hidden="true">0 秒</span></p>'+
   '<small>请勿重复提交、启动 CSP 或关闭管理器。</small>')
 $('close').replaceChildren()
 const start=performance.now()
 const timer=setInterval(()=>{
   const seconds=Math.floor((performance.now()-start)/1000)
   $('writeTime').textContent=fmt(seconds)+' 秒'
   if(seconds>=15&&$('writeStatus').textContent!=='仍在等待本地服务返回结果')
     $('writeStatus').textContent='仍在等待本地服务返回结果'
 },1000)
 try{
   const data=await api(cmd,{confirm:cmd})
   if(!Array.isArray(data?.nodes)||!data.nodes.length||!Array.isArray(data.steps)||
       typeof data.result!=='string'||!data.result)throw Error('未收到完整的操作结果')
   accept(data);render()
   resultDialog(cmd,data.result)
 }catch(e){
   if(e.writeBlocked)return review()
   const desc=e.message==='Failed to fetch'?'与本地服务的连接已中断':e.message
   modal(title+'结果待核对',
     '<p>'+(e.serverStatus===409?'请先核对工具库和草稿，避免重复提交。':
       '操作可能已生效。请先核对工具库、备份和草稿，勿重复提交。')+'</p>',
     btn('x','关闭并刷新','close',false,'main'))
   $('problem').textContent=desc||'未收到有效结果'
 }finally{
   clearInterval(timer)
   window.removeEventListener('beforeunload',warn)
   writing=false;busyOn(false)
   $('dialogbuttons').lastElementChild?.focus()
 }
}
function confirmAction(cmd){
 if(['commit','restore'].includes(cmd)&&S.writeBlock)return review()
 const info={
  commit:['写入 CSP 工具库','将 '+S.steps.length+' 步草稿应用到本机工具库。此操作会替换内部数据库，并自动备份原文件。该格式未公开，首次应用建议先导出副本。写入过程中请勿启动 CSP。','确认写入'],
  restore:['恢复原工具库','使用 '+S.restore+' 的工具库备份替换当前文件，操作前将再次备份。请保持 CSP 关闭。','确认恢复'],
  discard:['放弃当前草稿','将清空撤销和重做记录，CSP 内的工具不会改变。','确认放弃'],
  rebase:['重新预演草稿','把草稿重新应用到最新的分组、顺序和名称上。可能改变你在 CSP 中整理的结果，请在预演后仔细核对。此步骤不会写入 CSP。','确认重新预演']
 }[cmd]
 modal(info[0],'<p>'+esc(info[1])+'</p>'+(['commit','restore'].includes(cmd)?'<p class="file">'+esc(S.source)+'</p>':''),
  btn('undo','返回','review')+okBtn(info[2],cmd==='rebase'?'main':'danger solid'),
  ()=>['commit','restore'].includes(cmd)?applyLibrary(cmd):action(cmd,{confirm:cmd}))
 if(['commit','restore'].includes(cmd))pendingWrite=cmd
}
function resultDialog(cmd,p){
 modal(cmd==='export'?'副本已保存':cmd==='restore'?'工具库已恢复':'工具库已写入','<p>'+(cmd==='export'?'副本路径':'原文件已备份，可重新打开 CSP。')+'</p><p class="file" id="filename">'+esc(p)+'</p>',btn('copy','复制完整路径','copy')+(cmd!=='export'&&S.launchable?btn('pen','启动 CSP，加载新布局','launch'):'')+btn('check','完成','close',false,'main'))
}

// Snapshot paths always come from the server's inventory. A lost reply can only trigger a status read.
let snapshotData,snapshotTimer,snapshotPending=false,snapshotSeq=0,snapshotName='',snapshotPlanId='',restoredJob=''
const snapshotOpen=()=>$('dialog').open&&!!$('snapshotPanel')
const snapshotActive=()=>snapshotData?.job?.state==='busy'
const snapshotHistory=data=>(data?.history??(data?.latest?[data.latest]:[])).filter(item=>
 typeof item?.name==='string'&&!/[\\/:]/.test(item.name)&&item.name.endsWith('.zip'))
const snapshotChosen=()=>snapshotHistory(snapshotData).find(item=>item.name===snapshotName)
const snapshotActions={create:'备份',verify:'校验',plan:'恢复前检查',restore:'恢复'}
function snapshotSize(bytes){
 const unit=bytes>=1e9?3:bytes>=1e6?2:bytes>=1e3?1:0
 return (bytes/1000**unit).toLocaleString('zh-CN',{maximumFractionDigits:2})+' '+['B','KB','MB','GB'][unit]
}
function snapshotLabel(item){
 const date=item.name.match(/^CSP-Brushes-(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})(\d{2})-\d{6}-([a-f0-9]{8})\.zip$/)
 const text=date?date[1]+'-'+date[2]+'-'+date[3]+'  '+date[4]+':'+date[5]+':'+date[6]+' · '+date[7]:item.name
 return esc(text)+' · '+snapshotSize(item.size)
}
function snapshotMessage(job){
 const name=snapshotActions[job.action]
 if(job.state==='cancelled')return name+'已取消'
 if(job.state!=='done'||!job.result)return name+'未完成'
 if(job.result.missing)return '原库缺少素材，备份内容不完整'
 return {verify:'备份校验通过',create:'备份已创建并校验',plan:'恢复前检查已完成',restore:'笔刷配置已恢复'}[job.action]
}
function snapshotBlock(){
 if(snapshotData.running)return '请完全退出 CSP，再备份或恢复。'
 if(S?.steps.length||S?.redo||S?.conflict)return '恢复前请先处理草稿与重做记录。'
 return S?.writeBlock||''
}
function snapshotProgress(job){
 const title={create:'正在备份笔刷配置',verify:'正在校验备份',plan:'正在检查恢复内容',restore:'正在恢复笔刷配置'}[job.action]
 if(!$('snapshotProgress')||$('title').textContent!==title){
   modal(title,'<div id="snapshotPanel"><p class="snapshotLine"><span id="snapshotPhase" role="status"></span><span id="snapshotPercent"></span></p>'+
     '<progress id="snapshotProgress" aria-labelledby="snapshotPhase" max="100"></progress>'+
     '<small id="snapshotHint"></small></div>',
     btn('stop','取消'+snapshotActions[job.action],'snapshot_cancel',false,'danger'))
   $('close').firstElementChild.focus()
 }
 $('snapshotPhase').textContent=job.phase
 $('snapshotPercent').textContent=Math.floor(job.percent)+'%'
 $('snapshotProgress').value=job.percent
 $('dialogbuttons').firstElementChild.disabled=job.cancellable===false
 $('snapshotHint').textContent=job.cancellable===false?'正在写入，无法取消。请勿启动 CSP，退出管理器会等待恢复结束。':
   job.action==='restore'?'请保持 CSP 关闭。开始写入后无法取消。':'可收起此窗口。退出管理器会取消任务。'
 $('problem').textContent=''
}
function snapshotConfirm(job){
 const r=job.result,blocked=snapshotBlock()
 const canRestore=!blocked&&!r.missing&&r.token&&(r.change||r.add)
 modal('核对恢复内容','<div id="snapshotPanel">'+
   '<p class="file">'+esc(r.name)+'</p><small>'+fmt(r.brushes)+' 支笔刷 · '+fmt(r.materials)+' 项素材</small>'+
   '<dl class="snapshotDiff">'+[['替换',r.change],['新增',r.add],['不变',r.unchanged]].map(([label,n])=>
     '<div><dt>'+label+'</dt><dd>'+fmt(n)+' 个文件</dd></div>').join('')+'</dl>'+
   (r.warning?'<p class="caution">'+esc(r.warning)+'</p>':'')+
   (r.missing?'<p class="caution">备份缺少 '+fmt(r.missing)+' 项素材，无法恢复。</p>':'')+
   (blocked?'<p class="caution">'+esc(blocked)+'</p>':'')+
   (canRestore?'<small>请保持 CSP 关闭。写入开始后无法取消。</small>'+
     '<label class="nativeConsent"><input id="snapshotAck" type="checkbox">已核对所选备份，允许写入当前 CSP 配置</label>':
     !r.change&&!r.add?'<p>配置已一致，无需恢复。</p>':'')+'</div>',
   btn('undo','返回备份列表','snapshot_back')+
   (canRestore?btn('restore','确认恢复到当前 CSP','snapshot_restore',true,'danger solid'):''))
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
 const stats=restored?'<small>替换 '+fmt(result.change)+' 个文件 · 新增 '+fmt(result.add)+' 个文件</small>':
   showResult?'<small>'+fmt(result.brushes)+' 支笔刷 · '+fmt(result.materials)+' 项素材 · '+
    fmt(result.files)+' 个文件 · '+snapshotSize(result.size)+'</small>'+
   (result.missing?'<p class="caution">缺少 '+fmt(result.missing)+' 项，详见压缩包中的 manifest.json。</p>':''):''
 const picker=history.length?'<label>备份记录<select id="snapshotHistory" aria-label="选择备份" title="'+esc(current?.name)+'">'+
   history.map((item,i)=>'<option value="'+i+'" '+(item===current?'selected':'')+'>'+snapshotLabel(item)+'</option>').join('')+
   '</select></label>':''
 const path=restored?result.rollback:showResult?result.path:folder
 const blocked=snapshotBlock()
 const buttons=btn('folder','打开备份文件夹','snapshot_folder',!current)+
   (showResult&&path?btn('copy',restored?'复制回退包路径':'复制备份路径','copy'):'')+
   btn('verify','校验所选备份','snapshot_verify',!current)+
   btn('restore','检查所选备份并预览恢复','snapshot_plan',!current||!!blocked||!!(matches&&result.missing))+'<span class="grow"></span>'
 const done=finished&&showResult
 modal('备份与恢复笔刷配置','<div id="snapshotPanel">'+picker+
   (done?'':'<p>备份 CSP 已保存的笔刷、分组顺序、参数、预设、快捷键和关联素材。不含管理器草稿。</p>')+
   notice+stats+(restored&&path?'<small>恢复前回退包</small>':'')+
   (path?'<p class="file" id="filename">'+esc(path)+'</p>':'')+
   (blocked&&(running||current)?'<p class="caution">'+esc(blocked)+'</p>':!done?'<small>备份期间请保持 CSP 关闭。</small>':'')+
   '</div>',buttons+(done?btn('check','完成','close',false,'main'):
      btn('archive','创建笔刷配置备份','snapshot_start',running,'main')))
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
     }catch(e){notifyError(Error('恢复已完成，重新读取工具库失败。请勿重复恢复。'))}
   }
 }catch(e){
   if(id!==snapshotSeq)return
   snapshotPlanId=''
   if(snapshotOpen()){
     modal('核对备份状态','<div id="snapshotPanel"><p>请刷新状态，避免重复提交。</p></div>',
       btn('refresh','重新读取备份状态','snapshot_reload',false,'main'))
     notifyError(e)
   }else toast('未收到备份结果，请重新打开备份窗口核对。')
   return
 }finally{if(id===snapshotSeq)snapshotPending=false}
 if(snapshotActive()||snapshotOpen())snapshotTimer=setTimeout(()=>snapshotRequest(),snapshotActive()?550:2400)
}
function snapshotDialog(){
 if(snapshotPending)return
 modal('备份与恢复笔刷配置','<div id="snapshotPanel" role="status">正在读取备份状态…</div>')
 snapshotRequest()
}
let updateData,updateTimer,updatePending=false,updateSeq=0
const updateOpen=()=>$('dialog').open&&!!$('updatePanel')
function updateBadge(){
 const d=updateData,ready=['available','ready'].includes(d?.phase)
 const label=ready?'可更新至 '+d.version:d?.phase==='downloading'?'正在下载更新':'软件更新'
 $('updates').innerHTML=(d?.current?'<small>v'+esc(d.current)+'</small>':'')+
   btn('update',label,'updates',false,ready?'has':'')
}
function updateView(d){
 const {phase,current,version,notes,received,total,canInstall}=d
 const status={idle:'尚未检查更新',current:'已是最新版本',checking:'正在检查更新…',available:'新版本 '+version,
  downloading:'正在下载 '+version,ready:'已校验 '+version+'。点击重启图标安装更新。',installing:'正在重启管理器…',error:d.error}
 const loading=phase==='checking'||phase==='downloading',canDownload=version&&(phase==='available'||phase==='error')
 const locked=snapshotActive()||snapshotPending
 const progress=phase==='downloading'?'<progress max="'+esc(total)+'" value="'+esc(received)+'" aria-label="下载进度"></progress>'+
   '<small id="downloadSize">'+snapshotSize(received)+' / '+snapshotSize(total)+'</small>':''
 const hint=phase==='ready'&&locked?'请等待备份或恢复完成。':d.installBlock
 const html='<div id="updatePanel"><div class="updateLine"><span>CSP 笔刷管理器</span><b>v'+esc(current)+'</b></div>'+
  '<p role="status" class="'+(d.error?'error':'')+'">'+esc(status[phase])+'</p>'+progress+
  (notes?'<div class="notes">'+esc(notes)+'</div>':'')+
  (hint?'<small>'+esc(hint)+'</small>':'')+
  '<label class="nativeConsent"><input id="autoUpdate" type="checkbox" '+(d.auto?'checked ':'')+
  (phase==='installing'?'disabled':'')+'>自动检查更新</label></div>'
 let buttons=loading?btn('stop',phase==='checking'?'停止检查':'取消下载','update_cancel',false,'danger'):
  phase==='ready'?btn('trash','移除已下载的更新包','update_cancel',false,'danger')+'<span class="grow"></span>'+
    btn('restart','安装更新并重启管理器','update_install',!canInstall||locked,'main'):
  phase==='installing'?'':btn('refresh','检查更新','update_check',false,canDownload?'':'main')+
   (canDownload?btn('export','下载并校验更新包','update_download',!canInstall,'main'):'')
 const focus=document.activeElement?.dataset.act
 modal('软件更新',html,buttons)
 $('autoUpdate').onchange=e=>updateRequest('update_auto',{enabled:e.target.checked})
 if(phase==='installing')$('close').replaceChildren()
 else if(focus)$('dialog').querySelector('[data-act="'+focus+'"]')?.focus()
}
async function updateRequest(cmd='update_status',args={}){
 if(updatePending||updateData?.phase==='installing')return
 clearTimeout(updateTimer)
 const id=++updateSeq,status=cmd==='update_status'
 updatePending=!status
 if(cmd==='update_install'){
   modal('软件更新','<div id="updatePanel" class="writeProgress" role="status">'+icon('refresh')+'正在准备更新…</div>')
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
     else modal('软件更新','<div id="updatePanel"></div>',btn('refresh','重试','updates'))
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
 if(act==='updates'){
   modal('软件更新','<div id="updatePanel" role="status">正在读取版本…</div>')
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
function doAct(act,el){
 if(act.startsWith('win'))return windowHost.action(act)
 if(updateData?.phase==='installing')return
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
   if(!follow){renderTree();toast('已停止跟随');return}
   const n=by.get(S.current);if(!editable(n))allTools=true
   toast('跟随 CSP 已保存的当前笔刷，多选或搜索时暂停')
   return openGroup(n.parent,n.id)
 }
 case 'undo':case 'redo':return action(act)
 case 'review':return review()
 case 'native':return nativePlan()
 case 'commit':case 'restore':case 'discard':case 'rebase':return confirmAction(act)
 case 'close':return $('dialog').close()
 case 'launch':case 'export':return action(act)
 case 'ok':return confirmFn?.()
 case 'copy':return navigator.clipboard.writeText($('filename').textContent).then(()=>{$('problem').textContent='已复制路径'})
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
 if(!e.isComposing&&!busy&&!$('dialog').open&&paintPad.shortcut(e))return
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
const tipDetails={
 paint:'悬浮试画，选择其他笔刷即可换笔。试画内容仅在本次运行保留。',
 paintSwatch:'打开选色板。右键点击或按 X 可快速互换主副色。',
 paintPick:'点击或拖动画布拾取颜色。绘图时按住 Alt 可临时吸色。',
 paintMix:'开启后叠加颜料会自动融合并延伸，默认跟随 CSP 笔刷设置。',
 paintTrans:'保留当前笔刷笔尖形状进行透明擦除。',
 paintSwap:'互换当前主色与副色。',
 paintViewReset:'将画布平移与缩放还原为 100%。',
 paintEraser:'切换橡皮擦。翻转压感笔也可以临时擦除。',paintReset:'仅还原试画板的笔径，不会修改 CSP。',
 paintForce:'独立测试笔压对线宽的影响，不改动 CSP 笔刷设置。',
 paintClear:'清空画布后仍可撤销。',paintExpand:'放大试画区域，保留原来的笔迹。',
 winMin:'最小化窗口。',winMax:'切换最大化或还原窗口。',winClose:'关闭笔刷管理器。',
 move:'选择目标分组和插入位置，也可以直接拖到分组。',group:'新建分组，将所选笔刷移入其中。',
 rename:'可添加前后缀、替换文字或按顺序编号。',snapshot:'保存、校验或恢复 CSP 配置和关联素材。',
 refresh:'重新读取 CSP 已保存的分组、笔刷与预览。',sort:'按名称或类型排序，也可反转组内顺序。',
 locate:'多选或搜索时暂停跟随。',review:'核对变更后再应用，写入前会自动备份。',
 left:'展开后可以跨工具、跨分组拖放。',light:'同时切换笔触网格和工具属性中的预览。',
 tiles:'笔触在上，名称在下。',list:'并排查看笔触、名称和笔刷类型。',updates:'检查新版本，管理自动检查设置。',
 update_install:'关闭管理器并更新程序，保留草稿和备份。',update_download:'从 GitHub 下载并核对文件大小和 SHA-256。',
 undo:'撤销上一步草稿操作。',redo:'恢复上一次撤销的操作。',discard:'清除本地草稿和重做记录，不改动 CSP。'
}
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
   if(S?.conflict&&['rename','group','move','sort','up','down'].includes(act))return '请先在草稿中核对布局冲突。'
   if(['rename','group','move','up','down'].includes(act)&&!selected.size)return '先选择一支或多支笔刷。'
   if(['up','down','sort'].includes(act))return '进入具体分组，并清除搜索和筛选后可用。'
   if(act==='review')return '没有待应用的变更。'
   if(act==='undo'||act==='redo')return '当前没有可'+(act==='undo'?'撤销':'重做')+'的操作。'
   if(act==='update_download')return updateData?.installBlock
 }
 if(act==='rename'&&selected.size===1)return '修改所选笔刷的名称。'
 return tipDetails[act]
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
   const host=$('dialog').open?$('dialog'):document.body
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
$('dialog').oncancel=e=>{if(nativeBusy||writing||updateData?.phase==='installing'||updatePending&&!$('close').childElementCount)e.preventDefault()}
$('dialog').onclose=()=>{
 if($('dialog').open)return
 if(!snapshotActive()||snapshotData.job.action!=='plan')snapshotPlanId=''
 confirmFn=null;reviewing=false;pendingWrite='';hideTip();document.body.appendChild($('tooltip'))
 if(!nativeBusy&&!busy)poll()
}
document.addEventListener('error',e=>{
 const img=e.target
 if(img.tagName==='IMG'&&img.closest('.sample,.large,.refs,.zoom')){
   img.parentElement.innerHTML='<span class="noimg" data-tip="暂时无法读取预览">'+icon('warning')+'</span>'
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
     const label=maximized?'还原窗口':'最大化窗口'
     maxBtn.innerHTML=icon(maximized?'winRestore':'winMax')
     maxBtn.setAttribute('aria-label',label)
     maxBtn.dataset.tip=label
   }
 }
 function action(act){
   if(act==='winMin')send('win:min')
   else if(act==='winMax')send('win:max')
   else if(act==='winClose')send('win:close')
 }
 if(host&&bar&&header){
   document.body.classList.add('frameless')
   bar.hidden=false
   bar.innerHTML=btn('winMin','最小化','winMin')+btn('winMax','最大化窗口','winMax')+btn('x','关闭','winClose')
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
 return {action}
}
const windowHost=createWindowHost()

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
 const marks=make(),mask=make(),plain=make(128,128),stamp=make(128,128)
 const ink=marks.getContext('2d'),stampCtx=stamp.getContext('2d',{willReadFrequently:true})
 const past=[],future=[]
 const presets=['#252932','#f5f3ed','#d93b3b','#f2cc2e','#2663d8','#2fa16a','#e89e7c','#8c52c9']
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
 let view={x:0,y:0,zoom:1},spaceDown=false,altDown=false,ctrlDown=false,hudTimer=0
 const control=act=>panel.querySelector('[data-act="paint'+act+'"]')
 const popControl=act=>pop.querySelector('[data-act="paint'+act+'"]')
 const pressed=(el,v)=>{if(el){el.classList.toggle('on',v);el.setAttribute('aria-pressed',String(v))}}
 function label(el,text){if(el){el.dataset.tip=text;el.setAttribute('aria-label',text)}}
 const trigger=()=>btn('pad','试画板  Ctrl P','paint',false,panel.hidden?'':'on')
 const current=()=>by?.get(focusId)
 const isBrush=n=>n?.kind==='brush'
 const key=()=>[S?.preview,current()?.id].join('/')
 const full=()=>panel.classList.contains('expanded')
 const mixActive=()=>mixOverride!==null?mixOverride:!!brush.mix
 const viewChanged=()=>Math.abs(view.zoom-1)>.002||Math.abs(view.x)>.5||Math.abs(view.y)>.5
 const paperRgb=()=>dark?[38,40,46]:[239,238,233]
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
     stage.style.transform=`translate(${view.x.toFixed(2)}px,${view.y.toFixed(2)}px) scale(${view.zoom.toFixed(4)})`
   }
   const vr=control('ViewReset')
   if(vr)vr.hidden=!viewChanged()
 }
 function resetView(){view={x:0,y:0,zoom:1};applyView()}
 function setZoom(nextZoom,anchorX,anchorY){
   const z=clamp(nextZoom,.5,6)
   const px=(anchorX-view.x)/view.zoom,py=(anchorY-view.y)/view.zoom
   view.zoom=z
   view.x=anchorX-px*z;view.y=anchorY-py*z
   if(Math.abs(z-1)<.01&&Math.abs(view.x)<6&&Math.abs(view.y)<6)view={x:0,y:0,zoom:1}
   applyView()
 }
 function clientToCanvas(clientX,clientY){
   const box=paper.getBoundingClientRect()
   return {x:(clientX-box.left-view.x)/view.zoom,y:(clientY-box.top-view.y)/view.zoom,box}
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
   const sizing=gesture?.kind==='size'||(ctrlDown&&altDown&&!spaceDown)
   const zooming=gesture?.kind==='zoom'||(spaceDown&&(ctrlDown||altDown))
   const panning=gesture?.kind==='pan'||(spaceDown&&!ctrlDown&&!altDown)
   const picking=gesture?.kind==='pick'||(!sizing&&!zooming&&!panning&&(eyedropMode||(altDown&&!ctrlDown)))
   paper.classList.toggle('sizing',sizing)
   paper.classList.toggle('zooming',zooming)
   paper.classList.toggle('panning',panning)
   paper.classList.toggle('picking',picking)
   paper.classList.toggle('dragging',dragging)
 }
 function renderSwatchIcon(){
   const btnEl=control('Swatch')
   if(!btnEl)return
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
   if(!keepHsv)hsv=rgbToHsv(...hexToRgb(fgColor))
   if(hexInput&&document.activeElement!==hexInput)hexInput.value=fgColor.toUpperCase()
   renderSwatchIcon();drawPicker()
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
 function sizes(size){
   const slider=$('paintSize')
   const rounded=Math.round(clamp(size,.5,300)*10)/10
   slider.value=rounded
   $('paintSizeValue').textContent=slider.value+' px'
   slider.setAttribute('aria-valuetext',slider.value+' 像素')
   control('Reset').disabled=Math.abs(slider.value-clamp(brush.size,.5,300))<.06
 }
 function feedback(p=0){
   const mouse=device==='mouse'
   $('paintPressure').value=mouse?0:p
   $('paintPercent').textContent=mouse?'鼠标':Math.round(p*100)+'%'
 }
 function controls(){
   control('Undo').disabled=!past.length
   control('Redo').disabled=!future.length
   control('Clear').disabled=!visibleInk
   pressed(control('Pick'),eyedropMode)
   pressed(control('Mix'),mixActive())
   pressed(control('Eraser'),erase)
   pressed(control('Paper'),dark)
   pressed(control('Pressure'),calibrated)
   pressed(control('Force'),forceSize)
   pressed(popControl('Trans'),transparentInk)
   label(control('Paper'),dark?'切换为浅色画纸':'切换为深色画纸')
   label(control('Mix'),mixActive()?'关闭混色':'开启叠色混色')
   label(control('Expand'),full()?'还原试画板':'放大试画板')
   control('Expand').innerHTML=icon(full()?'shrink':'expand')
   const el=document.querySelector('[data-act="paint"]')
   if(el){pressed(el,!panel.hidden);el.setAttribute('aria-expanded',String(!panel.hidden))}
   renderSwatchIcon()
   updatePaperCursorMode()
 }
 function display(){
   const n=current(),sync=calibrated&&profile.source==='csp'
   $('paintName').textContent=isBrush(n)?n.name:'试画板'
   $('paintName').dataset.tip=isBrush(n)?n.name:'试画板'
   const missing=brush.tips>assets.tips.length||brush.texture&&!assets.texture
   const approximation=brush.dual||brush.ribbon||missing
   const detail=!profile.brush?'使用基础圆笔试画。':approximation?'使用主笔尖近似试画，部分素材或特效未参与模拟。':'按当前笔刷的笔尖、间距、混色和笔压参数模拟。'
   $('paintName').dataset.detail=detail+' 试画不会写入 CSP。'
   const curve=$('paintCurve')
   curve.dataset.source=!calibrated?'raw':profile.source
   const pts=calibrated?profile.points:line
   curve.querySelector('path').setAttribute('d','M3 3v18h18M'+pts.map(([x,y])=>(4+16*x)+' '+(20-16*y)).join('L'))
   const status={synced:'CSP 压感',default:'CSP 默认压感',missing:'线性压感',busy:'线性压感',unsupported:'线性压感',offline:'线性压感'}
   const source=$('paintSource')
   source.textContent=loading?'读取中…':calibrated?status[profile.status]||'线性压感':'原始压感'
   source.classList.toggle('fallback',calibrated&&!sync&&!loading)
   const note={synced:'已读取 CSP 保存的全局笔压曲线。',default:'CSP 当前使用默认线性笔压。',missing:'未找到 CSP 的笔压配置，暂用线性响应。',busy:'CSP 正在保存笔压配置，暂用线性响应。',unsupported:'无法识别 CSP 的笔压格式，暂用线性响应。',offline:'读取设置失败，暂用线性响应。'}
   source.dataset.tip=source.textContent
   source.dataset.detail=calibrated?note[profile.status]||'':'已跳过全局校正，仍应用笔刷自身的压感设置。'
   label(control('Pressure'),calibrated?'对比原始笔压':'同步 CSP 压感')
   control('Pressure').dataset.detail=source.dataset.detail
   const linked=Object.values(brush.pressure||{}).some(c=>c?.length)
   const kind=$('paintKind')
   kind.textContent=eyedropMode?'吸管取色':erase?'橡皮擦':transparentInk?'透明擦除':forceSize?'笔径试压':mixActive()?(brush.mixAmount===0&&brush.mixDensity===0&&mixOverride===null?'涂抹混色':'叠色混色'):!profile.brush?'基础圆笔':!linked?'未绑定笔压':approximation?'近似试画':'笔刷模拟'
   kind.dataset.tip=kind.textContent
   kind.dataset.detail=!linked&&!forceSize&&!mixActive()?'这支笔没有启用笔压参数。可点左下笔径图标试压。':detail
   $('paintReadout').dataset.detail=device==='mouse'?'当前收到鼠标输入。如果正在用数位笔，请检查驱动中的 Windows Ink。':
     '显示全局校正后的输入压力。每支笔刷再按自己的曲线响应。'
   controls()
 }
 // Convert the library's same-origin thumbnails to alpha masks once per selection.
 async function material(base,slot,index,reverse=false){
   const img=new Image()
   img.src=base+'/'+slot+'/'+index
   await img.decode()
   const f=Math.min(1,384/Math.max(img.naturalWidth,img.naturalHeight))
   const c=make(Math.max(1,Math.round(img.naturalWidth*f)),Math.max(1,Math.round(img.naturalHeight*f)))
   const ctx=c.getContext('2d',{willReadFrequently:true})
   ctx.drawImage(img,0,0,c.width,c.height)
   const image=ctx.getImageData(0,0,c.width,c.height),d=image.data
   let low=255,high=0,alpha=255,sum=0
   for(let i=0;i<d.length;i+=4){
     const tone=(d[i]+d[i+1]+d[i+2])/3
     low=Math.min(low,tone);high=Math.max(high,tone);sum+=tone;alpha=Math.min(alpha,d[i+3])
   }
   const opaque=alpha>244&&high-low>60&&sum*4/d.length>127
   for(let i=0;i<d.length;i+=4){
     const tone=(d[i]+d[i+1]+d[i+2])/765
     if(slot===1)d[i+3]*=reverse?1-tone:tone
     else if(opaque)d[i+3]*=1-tone
     d[i]=d[i+1]=d[i+2]=255
   }
   ctx.putImageData(image,0,0)
   return c
 }
 async function loadAssets(b,base){
   const tips=Array.from({length:Math.min(12,b.tips||0)},(_,i)=>material(base,0,i).catch(()=>null))
   const texture=b.texture?material(base,1,0,b.textureReverse).catch(()=>null):null
   const tex=await texture
   let texAlpha=null
   if(tex){
     const td=tex.getContext('2d',{willReadFrequently:true}).getImageData(0,0,tex.width,tex.height).data
     const arr=new Uint8Array(tex.width*tex.height)
     for(let i=0,j=3;i<arr.length;i++,j+=4)arr[i]=td[j]
     texAlpha={w:tex.width,h:tex.height,data:arr}
   }
   return {tips:(await Promise.all(tips)).filter(Boolean),texture:tex,texAlpha}
 }
 async function readSettings(){
   clearTimeout(timer)
   if(panel.hidden)return
   const id=++requestID,desired=key(),n=current(),uid=isBrush(n)?n.id:null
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
       brush=b;assets=images;sizes(b.size)
       if(change){erase=false;mixOverride=null}
     }
     applied=desired;profile=data
   }catch{
     if(id!==requestID||panel.hidden)return
     profile={...fallback,status:'offline'}
     if(change){brush=basic;assets={tips:[],texture:null,texAlpha:null};sizes(basic.size);mixOverride=null}
     applied=''
   }finally{
     if(id===requestID&&!panel.hidden){
       loading=false;canvas.removeAttribute('aria-busy');display()
       timer=setTimeout(readSettings,2500)
     }
   }
 }
 function selection(n){
   if(panel.hidden)return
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
   finish()
   if(w>sheet.width||h>sheet.height){
     const bigger=make(Math.max(w,sheet.width),Math.max(h,sheet.height))
     bigger.getContext('2d').drawImage(sheet,0,0);sheet=bigger
   }
   canvas.width=marks.width=w;canvas.height=marks.height=h
   redraw()
 }
 // A single bitmap patch per step is exchanged with its inverse on undo/redo.
 // History is bounded even on a 4K tablet. Unrelated library undo is untouched.
 function patch(x,y,w,h){
   const bitmap=make(w,h)
   bitmap.getContext('2d').drawImage(sheet,x,y,w,h,0,0,w,h)
   return {x,y,w,h,bitmap,visible:visibleInk}
 }
 function remember(bounds){
   future.length=0
   past.push(patch(...bounds))
   let bytes=0
   for(let i=past.length-1;i>=0;i--){
     bytes+=past[i].w*past[i].h*4
     if(past.length-i>40||bytes>48*1024*1024&&i<past.length-1){past.splice(0,i+1);break}
   }
 }
 function history(from,to){
   if(!from.length)return
   const {x,y,w,h,bitmap,visible}=from.pop(),ctx=sheet.getContext('2d')
   to.push(patch(x,y,w,h))
   ctx.clearRect(x,y,w,h);ctx.drawImage(bitmap,x,y)
   visibleInk=visible;redraw()
 }
 function solidTip(b,color){
   const g=plain.getContext('2d')
   g.clearRect(0,0,128,128)
   if(b.hardness<.97){
     const gradient=g.createRadialGradient(64,64,0,64,64,64)
     gradient.addColorStop(0,color);gradient.addColorStop(clamp(b.hardness,0,.96),color)
     gradient.addColorStop(1,color+'00');g.fillStyle=gradient
   }else g.fillStyle=color
   if(b.pixel)g.fillRect(0,0,128,128)
   else{g.beginPath();g.arc(64,64,64,0,Math.PI*2);g.fill()}
   return plain
 }
 function tint(tip,color){
   const c=make(tip.width,tip.height),g=c.getContext('2d')
   g.drawImage(tip,0,0);g.globalCompositeOperation='source-in'
   g.fillStyle=color;g.fillRect(0,0,c.width,c.height)
   return c
 }
 function bounds(a,x0,y0,x1,y1){
   if(!a)return [x0,y0,x1,y1]
   return [Math.min(x0,a[0]),Math.min(y0,a[1]),Math.max(x1,a[2]),Math.max(y1,a[3])]
 }
 function samplePaperColor(cx,cy){
   const sx=clamp(Math.floor(cx*scale),0,canvas.width-1)
   const sy=clamp(Math.floor(cy*scale),0,canvas.height-1)
   const px=onScreen.getImageData(sx,sy,1,1).data
   const a=px[3]/255,[pr,pg,pb]=paperRgb()
   return rgbToHex(px[0]*a+pr*(1-a),px[1]*a+pg*(1-a),px[2]*a+pb*(1-a))
 }
 function present(){
   if(frame)cancelAnimationFrame(frame)
   frame=0
   const r=record
   if(!r?.dirty)return
   const [x,y,x1,y1]=r.dirty,w=x1-x,h=y1-y
   r.dirty=null
   if(r.mixImage){
     onScreen.putImageData(r.mixImage,0,0,x,y,w,h)
     return
   }
   const src=[x,y,w,h,x,y,w,h]
   let surface=marks
   if(r.pattern){
     if(mask.width<w)mask.width=w
     if(mask.height<h)mask.height=h
     const g=mask.getContext('2d')
     g.save();g.clearRect(0,0,w,h);g.drawImage(marks,x,y,w,h,0,0,w,h)
     g.globalCompositeOperation='destination-out';g.fillStyle=r.pattern
     g.globalAlpha=clamp(r.b.textureDensity*response(r.b.pressure.texture,r.p))
     g.translate(-x,-y);g.fillRect(x,y,w,h);g.restore()
     surface=mask;src[0]=src[1]=0
   }
   onScreen.save();onScreen.clearRect(x,y,w,h)
   onScreen.drawImage(sheet,x,y,w,h,x,y,w,h)
   onScreen.globalCompositeOperation=r.erase?'destination-out':'source-over'
   onScreen.globalAlpha=clamp(r.b.opacity)
   onScreen.drawImage(surface,...src);onScreen.restore()
 }
 function tipAt(r){
   const n=r.tips.length,i=r.index++,k=r.b.patternOrder
   if(n===1)return r.tips[0]
   if(k===1){const j=i%(2*n-2);return r.tips[j<n?j:2*n-2-j]}
   if(k===2)return r.tips[Math.min(i,n-1)]
   if(k===3||k===5)return r.tips[Math.floor(Math.random()*n)]
   return r.tips[i%n]
 }
 function dabMix(r,x,y,p,angle){
   const b=r.b,fx=name=>response(b.pressure?.[name],p)
   const pressureSize=r.force?p:fx('size')
   const width=Math.max(b.minPixel?1:0,r.size*pressureSize)
   const thick=clamp(b.thickness*fx('thickness'),.01,4)
   const span=b.spray?clamp(b.spraySize*r.size/Math.max(.1,b.size)*fx('spraySize'),.3,300):width
   const spacing=Math.max(b.spray?1:.6,span*Math.max(b.spacing,.06)*fx('spacing'))
   const density=clamp(b.flow*fx('flow')*fx('opacity'))
   const amount=b.spray?clamp(Math.round(b.sprayDensity*fx('sprayDensity')),0,12):1
   if(span<.2||density<=0)return spacing
   const mixAmount=clamp(r.mix.amount*fx('mixAmount'),0,1)
   const mixDensity=clamp(r.mix.density*fx('mixDensity'),0,1)
   const mixStretch=clamp(r.mix.stretch,0,1)
   const pureSmudge=r.mix.amount<=.001&&r.mix.density<=.001
   const blurOnly=pureSmudge&&mixStretch<.05&&r.mix.blur>0
   const stepRatio=clamp(spacing/Math.max(1,span),.05,1)
   const effFlow=Math.min(.97,density)
   const alpha=1-Math.pow(1-effFlow,clamp(stepRatio*2.8,.12,1))
   const mixStep=clamp(stepRatio*(.85+1.9*mixAmount),.05,.65)
   const opacity=clamp(b.opacity,0,1)
   const buf=r.mixImage.data,cw=canvas.width,ch=canvas.height
   const [fgR,fgG,fgB]=r.fgRgb
   const tex=r.texAlpha,texCos=r.texCos,texSin=r.texSin,texInv=r.texInv
   const texStrength=tex?clamp(b.textureDensity*fx('texture'),0,1):0

   for(let i=0;i<amount;i++){
     const tip=r.rawTips?tipAt({tips:r.rawTips,index:r.index++,b}):null
     let w=span*scale,h=span*scale
     if(tip){
       const s=span*scale/Math.max(tip.width,tip.height)
       w=tip.width*s*(b.vertical?thick:1);h=tip.height*s*(b.vertical?1:thick)
     }else{
       if(b.vertical)w*=thick;else h*=thick
     }
     let dx=x*scale,dy=y*scale
     if(b.spray){
       const az=Math.random()*Math.PI*2,dist=Math.sqrt(Math.random())*width*scale*.5
       dx+=Math.cos(az)*dist;dy+=Math.sin(az)*dist
     }
     const radius=Math.ceil(Math.hypot(w,h)*.5)+2
     const x0=Math.max(0,Math.floor(dx-radius)),y0=Math.max(0,Math.floor(dy-radius))
     const x1=Math.min(cw,Math.ceil(dx+radius)),y1=Math.min(ch,Math.ceil(dy+radius))
     const bw=x1-x0,bh=y1-y0
     if(bw<=0||bh<=0)continue

     let maskData=null
     const analyticCircle=!tip&&!b.pixel&&Math.abs(thick-1)<.02
     if(!analyticCircle){
       if(stamp.width<bw)stamp.width=bw
       if(stamp.height<bh)stamp.height=bh
       stampCtx.clearRect(0,0,bw,bh)
       stampCtx.save();stampCtx.translate(dx-x0,dy-y0)
       const rot=b.rotation+(b.rotationRandom||0)*(Math.random()*2-1)
       stampCtx.rotate(rot*Math.PI/180+(b.followDirection?angle:0))
       stampCtx.imageSmoothingEnabled=!b.pixel
       stampCtx.drawImage(tip||r.whiteTip,-w/2,-h/2,w,h)
       stampCtx.restore()
       maskData=stampCtx.getImageData(0,0,bw,bh).data
     }

     const rad=Math.max(.5,span*scale*.5),hard=clamp(b.hardness,0,.97),invSoft=1/Math.max(.03,1-hard)
     // Pass 1: weighted sample of existing ground color under the dab.
     let sumR=0,sumG=0,sumB=0,sumW=0,sumTip=0
     for(let py=0;py<bh;py++){
       const sy=y0+py,rowOff=(sy*cw+x0)*4,mRow=py*bw*4
       const oy=sy+.5-dy
       for(let px=0;px<bw;px++){
         let tipA
         if(analyticCircle){
           const dist=Math.hypot(x0+px+.5-dx,oy)/rad
           if(dist>=1)continue
           tipA=dist<=hard?1:1-(dist-hard)*invSoft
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
     const gR=hasGround?sumR/sumW:fgR,gG=hasGround?sumG/sumW:fgG,gB=hasGround?sumB/sumW:fgB

     // Pass 2: update brush loaded pigment (carry) according to CSP paint amount & color stretch.
     const carry=r.carry
     if(!carry.init){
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
     if(pureSmudge&&!blurOnly&&carry.a<.005&&!hasGround)continue

     // Pass 3: blend loaded pigment onto pixels in the dab bounding box.
     const cr=Math.round(carry.r),cg=Math.round(carry.g),cb=Math.round(carry.b)
     const gRoundR=Math.round(gR),gRoundG=Math.round(gG),gRoundB=Math.round(gB)
     for(let py=0;py<bh;py++){
       const sy=y0+py,rowOff=(sy*cw+x0)*4,mRow=py*bw*4
       const oy=sy+.5-dy
       for(let px=0;px<bw;px++){
         let tipA
         if(analyticCircle){
           const dist=Math.hypot(x0+px+.5-dx,oy)/rad
           if(dist>=1)continue
           tipA=dist<=hard?1:1-(dist-hard)*invSoft
         }else{
           tipA=maskData[mRow+px*4+3]/255
           if(tipA<=.004)continue
         }
         if(tex&&texStrength>0){
           const sx=x0+px
           const tx=(((sx*texCos-sy*texSin)*texInv)%tex.w+tex.w)%tex.w
           const ty=(((sx*texSin+sy*texCos)*texInv)%tex.h+tex.h)%tex.h
           const ta=tex.data[(ty|0)*tex.w+(tx|0)]/255
           tipA*=1-ta*texStrength
           if(tipA<=.004)continue
         }
         const m=clamp(tipA*alpha*opacity,0,1)
         const di=rowOff+px*4,dstA=buf[di+3]/255
         if(blurOnly){
           if(!hasGround&&dstA<=.002)continue
           const wBlur=clamp(m*.38,0,.6)
           const outA=dstA+(groundCov-dstA)*wBlur
           if(outA>.002){
             const [mr,mg,mb]=dstA>.002?mixRgb(buf[di],buf[di+1],buf[di+2],gRoundR,gRoundG,gRoundB,wBlur,r.mix.perceptual,r.mix.linearity):[gRoundR,gRoundG,gRoundB]
             buf[di]=mr;buf[di+1]=mg;buf[di+2]=mb;buf[di+3]=Math.round(outA*255)
           }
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
           const paintA=clamp(m*Math.max(.08,mixDensity),0,1)
           if(paintA<=.002)continue
           if(dstA<=.002){
             buf[di]=cr;buf[di+1]=cg;buf[di+2]=cb;buf[di+3]=Math.round(paintA*255)
           }else{
             const outA=dstA+paintA*(1-dstA)
             const bt=clamp(tipA*opacity*Math.max(.12,mixDensity)*mixStep/Math.max(.001,outA),0,.85)
             const [mr,mg,mb]=mixRgb(buf[di],buf[di+1],buf[di+2],cr,cg,cb,bt,r.mix.perceptual,r.mix.linearity)
             buf[di]=mr;buf[di+1]=mg;buf[di+2]=mb;buf[di+3]=Math.round(outA*255)
           }
         }
       }
     }
     r.dirty=bounds(r.dirty,x0,y0,x1,y1)
     r.bounds=bounds(r.bounds,x0,y0,x1,y1)
   }
   return spacing
 }
 function dab(r,x,y,p,angle){
   if(r.mixImage)return dabMix(r,x,y,p,angle)
   const b=r.b,fx=name=>response(b.pressure[name],p)
   const pressureSize=r.force?p:fx('size')
   const width=Math.max(b.minPixel?1:0,r.size*pressureSize)
   const thick=clamp(b.thickness*fx('thickness'),.01,4)
   const span=b.spray?clamp(b.spraySize*r.size/b.size*fx('spraySize'),.3,300):width
   const spacing=Math.max(b.spray?1:.4,span*b.spacing*fx('spacing'))
   const density=clamp(b.flow*fx('flow')*fx('opacity'))
   const amount=b.spray?clamp(Math.round(b.sprayDensity*fx('sprayDensity')),0,24):1
   if(span<.01||density<=0)return spacing
   const alpha=1-Math.pow(1-density,clamp(2*spacing/Math.max(.01,span),.07,1))
   for(let i=0;i<amount;i++){
     const tip=tipAt(r),size=span*scale/Math.max(tip.width,tip.height)
     let w=tip.width*size*(b.vertical?thick:1),h=tip.height*size*(b.vertical?1:thick)
     let dx=x*scale,dy=y*scale
     if(b.spray){
       const azimuth=Math.random()*Math.PI*2,dist=Math.sqrt(Math.random())*width*scale*.5
       dx+=Math.cos(azimuth)*dist;dy+=Math.sin(azimuth)*dist
     }
     if(b.pixel){dx=Math.round(dx);dy=Math.round(dy);w=Math.max(1,Math.round(w));h=Math.max(1,Math.round(h))}
     const radius=Math.ceil(Math.hypot(w,h)*.5)+2
     const x0=Math.max(0,Math.floor(dx-radius)),y0=Math.max(0,Math.floor(dy-radius))
     const x1=Math.min(canvas.width,Math.ceil(dx+radius)),y1=Math.min(canvas.height,Math.ceil(dy+radius))
     if(x1<=x0||y1<=y0)continue
     ink.save();ink.translate(dx,dy)
     const rotation=b.rotation+(b.rotationRandom||0)*(Math.random()*2-1)
     ink.rotate(rotation*Math.PI/180+(b.followDirection?angle:0))
     ink.globalAlpha=alpha;ink.imageSmoothingEnabled=!b.pixel
     ink.drawImage(tip,-w/2,-h/2,w,h);ink.restore()
     r.dirty=bounds(r.dirty,x0,y0,x1,y1)
     r.bounds=bounds(r.bounds,x0,y0,x1,y1)
   }
   return spacing
 }
 function sample(r,e){
   const x=(e.clientX-r.box.left-view.x)/view.zoom,y=(e.clientY-r.box.top-view.y)/view.zoom
   const raw=r.pen?clamp(e.pressure):1
   const p=r.pen?clamp(response(r.curve,raw)):1
   const prev=r.last
   if(!prev)r.until=dab(r,x,y,p,0)
   else{
     const dx=x-prev.x,dy=y-prev.y,len=Math.hypot(dx,dy),angle=Math.atan2(dy,dx)
     // Resample by distance, including across batches of coalesced pen input.
     // Keep the fractional gap instead of adding a new dot for every event.
     if(len>0){
       for(let step=0;r.until<=len&&step<8192;step++){
         const t=r.until/len
         r.until+=dab(r,prev.x+dx*t,prev.y+dy*t,prev.p+(p-prev.p)*t,angle)
       }
       r.until=Math.max(0,r.until-len)
     }else if(Math.abs(prev.p-p)>.001)dab(r,x,y,p,angle)
   }
   r.last={x,y,p};r.p=p;r.raw=raw
 }
 function begin(e){
   if(e.pointerType==='touch'){e.preventDefault();return}
   if(pop.matches?.(':popover-open'))pop.hidePopover()
   const rubber=e.pointerType==='pen'&&(e.button===5||!!(e.buttons&32))
   const mid=e.button===1
   if(record||gesture||placement||loading||(!mid&&e.button!==0&&!rubber))return
   e.preventDefault();hideTip();sizePaper()
   canvas.focus({preventScroll:true})

   const box=paper.getBoundingClientRect()
   const px=e.clientX-box.left,py=e.clientY-box.top
   // CSP Ctrl+Alt + Drag: dynamic brush size adjustment.
   if(e.ctrlKey&&e.altKey&&!spaceDown&&e.button===0){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     const startSize=Number($('paintSize').value)
     gesture={kind:'size',id:e.pointerId,startX:e.clientX,anchorX:px,anchorY:py,startSize}
     cursor.className='sizing';cursor.hidden=false
     cursor.style.left=px+'px';cursor.style.top=py+'px'
     cursor.style.width=cursor.style.height=Math.max(3,startSize*view.zoom)+'px'
     showHud(startSize+' px',px,py+Math.max(14,startSize*view.zoom*.5))
     updatePaperCursorMode();return
   }
   // CSP Space+Ctrl/Alt Drag: zoom canvas.
   if(spaceDown&&(e.ctrlKey||e.altKey)&&e.button===0){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     if(e.altKey&&!e.ctrlKey){
       setZoom(view.zoom/1.25,px,py)
       showHud(Math.round(view.zoom*100)+'%',px,py,true)
       return
     }
     gesture={kind:'zoom',id:e.pointerId,startX:e.clientX,anchorX:px,anchorY:py,startZoom:view.zoom}
     showHud(Math.round(view.zoom*100)+'%',px,py)
     updatePaperCursorMode();return
   }
   // CSP Space Drag or Middle Button: pan canvas.
   if((spaceDown||mid)&&(e.button===0||mid)){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     gesture={kind:'pan',id:e.pointerId,startX:e.clientX,startY:e.clientY,vx:view.x,vy:view.y}
     cursor.hidden=true;updatePaperCursorMode();return
   }
   // CSP Alt + Click/Drag or Eyedropper tool: live dual-ring color picker.
   if((eyedropMode||(e.altKey&&!e.ctrlKey))&&e.button===0){
     try{canvas.setPointerCapture(e.pointerId)}catch{}
     const oldColor=fgColor
     gesture={kind:'pick',id:e.pointerId,oldColor,temp:!eyedropMode}
     const pt=clientToCanvas(e.clientX,e.clientY)
     const picked=samplePaperColor(pt.x,pt.y)
     transparentInk=false;erase=false;setFg(picked)
     cursor.className='eyedrop';cursor.hidden=false
     cursor.style.left=px+'px';cursor.style.top=py+'px'
     cursor.style.setProperty('--pick-old',oldColor)
     cursor.style.setProperty('--pick-new',picked)
     updatePaperCursorMode();display();return
   }

   try{canvas.setPointerCapture(e.pointerId)}catch{}
   const toolErase=erase||rubber
   const erasing=toolErase||transparentInk
   const b=toolErase?basic:brush
   const useMix=!erasing&&mixActive()
   device=e.pointerType

   if(useMix){
     const sheetCtx=sheet.getContext('2d',{willReadFrequently:true})
     const mixImage=sheetCtx.getImageData(0,0,canvas.width,canvas.height)
     const fromBrush=brush.mix&&mixOverride===null
     const mix={
       amount:fromBrush?brush.mixAmount:.62,
       density:fromBrush?brush.mixDensity:.8,
       stretch:fromBrush?brush.mixStretch:.62,
       blur:fromBrush?brush.mixBlur:0,
       perceptual:fromBrush?brush.mixPerceptual:true,
       linearity:fromBrush?brush.mixLinearity:1,
     }
     const rad=(b.textureRotation||0)*Math.PI/180
     const f=clamp(b.textureScale||1,.05,8)*scale
     record={id:e.pointerId,pen:device==='pen',erase:false,force:forceSize,box,
       b,mix,mixImage,fgRgb:hexToRgb(fgColor),carry:{init:false,r:0,g:0,b:0,a:0},
       rawTips:assets.tips.length?assets.tips:null,whiteTip:solidTip(b,'#ffffff'),
       texAlpha:assets.texAlpha,texCos:Math.cos(-rad),texSin:Math.sin(-rad),texInv:1/Math.max(.05,f),
       index:0,curve:calibrated?profile.points:line,size:Number($('paintSize').value)}
   }else{
     const color=fgColor
     const tips=toolErase||!assets.tips.length?[solidTip(b,color)]:assets.tips.map(t=>tint(t,color))
     let pattern=null
     if(!toolErase&&assets.texture){
       pattern=ink.createPattern(assets.texture,'repeat')
       const f=clamp(b.textureScale,.05,8)*scale
       pattern.setTransform(new DOMMatrix().rotate(b.textureRotation||0).scale(f))
     }
     ink.clearRect(0,0,marks.width,marks.height)
     record={id:e.pointerId,pen:device==='pen',erase:erasing,force:forceSize,box,
       b,tips,index:0,pattern,curve:calibrated?profile.points:line,size:Number($('paintSize').value)}
   }
   sample(record,e);feedback(record.p);present();positionCursor(e);display()
 }
 function positionCursor(e){
   if(e.pointerType==='touch'||panel.hidden)return
   if(gesture?.kind==='size'||gesture?.kind==='pan'||gesture?.kind==='zoom')return
   const box=record?.box||paper.getBoundingClientRect()
   const x=e.clientX-box.left,y=e.clientY-box.top
   const inside=x>=0&&x<=box.width&&y>=0&&y<=box.height
   if(!inside&&!gesture){cursor.hidden=true;return}
   if(gesture?.kind==='pick'){
     cursor.className='eyedrop';cursor.hidden=false
     cursor.style.left=x+'px';cursor.style.top=y+'px'
     return
   }
   if(spaceDown){cursor.hidden=true;return}
   cursor.className=ctrlDown&&altDown?'sizing':''
   cursor.hidden=!inside
   cursor.style.left=x+'px';cursor.style.top=y+'px'
   const f=record?(record.force?record.p:response(record.b.pressure.size,record.p)):1
   cursor.style.width=cursor.style.height=Math.max(3,Number($('paintSize').value)*f*view.zoom)+'px'
 }
 function move(e){
   if(e.pointerType==='touch')return
   if(ctrlDown!==e.ctrlKey||altDown!==e.altKey){
     ctrlDown=e.ctrlKey;altDown=e.altKey;updatePaperCursorMode()
   }
   if(gesture&&e.pointerId===gesture.id){
     if(!(e.buttons&37)){finish(e);return}
     if(gesture.kind==='size'){
       const dx=e.clientX-gesture.startX
       const factor=Math.max(.32,gesture.startSize*.012)
       const next=clamp(gesture.startSize+dx*factor,.5,300)
       sizes(next)
       const d=Math.max(3,Number($('paintSize').value)*view.zoom)
       cursor.style.width=cursor.style.height=d+'px'
       showHud($('paintSize').value+' px',gesture.anchorX,gesture.anchorY+Math.max(14,d*.5))
       return
     }
     if(gesture.kind==='pan'){
       view.x=gesture.vx+(e.clientX-gesture.startX)
       view.y=gesture.vy+(e.clientY-gesture.startY)
       applyView();return
     }
     if(gesture.kind==='zoom'){
       const dx=e.clientX-gesture.startX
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
   if(record){
     if(!(e.buttons&33)){finish();return}
     const events=e.getCoalescedEvents?.()
     if(events?.length)for(const point of events)sample(record,point)
     else sample(record,e)
     feedback(record.p)
     if(!frame)frame=requestAnimationFrame(present)
   }
   positionCursor(e)
 }
 function finish(e){
   if(gesture&&(!e||e.pointerId===gesture.id)){
     const g=gesture;gesture=null
     if(canvas.hasPointerCapture(g.id))canvas.releasePointerCapture(g.id)
     cursor.className='';cursor.hidden=true;hideHud()
     updatePaperCursorMode();display();return
   }
   const r=record
   if(!r||e&&e.pointerId!==r.id)return
   if(e?.type==='pointerup'&&r.last){
     const curX=(e.clientX-r.box.left-view.x)/view.zoom,curY=(e.clientY-r.box.top-view.y)/view.zoom
     if(Math.abs(curX-r.last.x)>.01||Math.abs(curY-r.last.y)>.01){
       // A button release reports zero pressure. Don't turn it into a pressure
       // spike on inverted curves, or bridge a lost device to a synthetic (0,0).
       if(e.clientX||e.clientY)sample(r,{clientX:e.clientX,clientY:e.clientY,pressure:r.raw})
     }
   }
   present();record=null
   if(canvas.hasPointerCapture(r.id))canvas.releasePointerCapture(r.id)
   if(r.bounds){
     const [x,y,x1,y1]=r.bounds,w=x1-x,h=y1-y,ctx=sheet.getContext('2d')
     remember([x,y,w,h])
     if(r.mixImage){
       ctx.putImageData(r.mixImage,0,0,x,y,w,h)
     }else{
       ctx.clearRect(x,y,w,h);ctx.drawImage(canvas,x,y,w,h,x,y,w,h)
     }
     if(!r.erase)visibleInk=true
   }
   feedback();cursor.hidden=true;controls()
 }
 function setPaper(){
   paper.classList.toggle('dark',dark)
   if(['#252932','#f5f3ed'].includes(fgColor))setFg(dark?'#f5f3ed':'#252932')
   if(['#252932','#f5f3ed'].includes(bgColor))bgColor=dark?'#252932':'#f5f3ed'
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
     if(e.button!==0||placement||record||gesture||full())return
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
   if(record||gesture)finish()
   if(act==='paint'||act==='paintClose'){
     if(!panel.hidden){
       if(pop.matches?.(':popover-open'))pop.hidePopover()
       clearTimeout(timer);requestID++;panel.hidden=true;loading=false;hoveringPad=false
       document.querySelector('[data-act="paint"]')?.focus({preventScroll:true})
     }else{
       panel.hidden=false;reposition();sizePaper()
       canvas.focus({preventScroll:true});readSettings()
     }
   }else if(!panel.hidden){
     switch(act){
       case 'paintExpand':panel.classList.toggle('expanded');reposition();sizePaper();break
       case 'paintPaper':dark=!dark;setPaper();break
       case 'paintSwatch':if(!('popover' in HTMLElement.prototype))toggleColorPop();break
       case 'paintPreset':
         if(el?.dataset.color){
           transparentInk=false;erase=false;eyedropMode=false;setFg(el.dataset.color)
           if(pop.matches?.(':popover-open'))pop.hidePopover()
         }
         break
       case 'paintSwap':swapColors();return
       case 'paintTrans':transparentInk=!transparentInk;if(transparentInk){erase=false;eyedropMode=false}break
       case 'paintPick':eyedropMode=!eyedropMode;if(eyedropMode){erase=false;transparentInk=false}break
       case 'paintMix':mixOverride=!mixActive();if(mixOverride){erase=false;transparentInk=false;eyedropMode=false}break
       case 'paintViewReset':resetView();break
       case 'paintPressure':calibrated=!calibrated;feedback();break
       case 'paintEraser':erase=!erase;if(erase){eyedropMode=false;transparentInk=false}break
       case 'paintForce':forceSize=!forceSize;erase=false;eyedropMode=false;break
       case 'paintReset':sizes(brush.size);break
       case 'paintUndo':history(past,future);break
       case 'paintRedo':history(future,past);break
       case 'paintClear':
         if(visibleInk){
           remember([0,0,sheet.width,sheet.height])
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
   if(pop.contains(target))return true
   if(panel.contains(target))return true
   if(hoveringPad&&!target?.matches?.('input,textarea,select'))return true
   return false
 }
 function shortcut(e){
   const k=e.key.toLowerCase(),ctrl=e.ctrlKey||e.metaKey
   if(ctrl&&k==='p'){e.preventDefault();if(!e.repeat)action('paint');return true}
   if(panel.hidden)return false
   if(k==='escape'&&pop.matches?.(':popover-open')){e.preventDefault();pop.hidePopover();return true}
   if(k==='escape'&&full()){e.preventDefault();action('paintExpand');return true}
   if(!padActive(e.target))return false
   if(e.target===hexInput){
     if(k==='escape'){e.preventDefault();pop.hidePopover()}
     return true
   }
   if(k==='control'){ctrlDown=true;updatePaperCursorMode();return false}
   if(k==='alt'){altDown=true;updatePaperCursorMode();e.preventDefault();return true}
   if(k===' '){spaceDown=true;updatePaperCursorMode();e.preventDefault();return true}
   if(k==='escape')action(full()?'paintExpand':'paintClose')
   else if(ctrl&&k==='z')action(e.shiftKey?'paintRedo':'paintUndo')
   else if(ctrl&&k==='y')action('paintRedo')
   else if(ctrl&&k==='0'){resetView();showHud('100%',paper.clientWidth/2,paper.clientHeight/2,true)}
   else if(ctrl&&(k==='='||k==='+'||k==='-')){
     setZoom(view.zoom*(k==='-'?1/1.25:1.25),paper.clientWidth/2,paper.clientHeight/2)
     showHud(Math.round(view.zoom*100)+'%',paper.clientWidth/2,paper.clientHeight/2,true)
   }
   else if(!ctrl&&!e.altKey&&(k==='['||k===']'))sizes(Number($('paintSize').value)*(k===']'?1.15:1/1.15))
   else if(!ctrl&&!e.altKey&&k==='b'){erase=false;transparentInk=false;eyedropMode=false;display()}
   else if(!ctrl&&!e.altKey&&k==='e'){erase=true;transparentInk=false;eyedropMode=false;display()}
   else if(!ctrl&&!e.altKey&&k==='i'){action('paintPick')}
   else if(!ctrl&&!e.altKey&&k==='x'){swapColors()}
   else if(!ctrl&&!e.altKey&&k==='c'){action('paintTrans')}
   else if(!ctrl&&!e.altKey&&k==='m'){action('paintMix')}
   else if(!ctrl&&!e.altKey&&(k==='delete'||k==='backspace')){action('paintClear')}
   else return panel.contains(e.target)
   e.preventDefault();return true
 }
 // Build toolbar controls (strictly icon-only buttons with SVG, aria-label and data-tip).
 $('paintWindow').innerHTML=btn('expand','放大试画板','paintExpand')+btn('x','收起试画板','paintClose')
 $('paintInks').innerHTML=
  btn('pad','选取颜色','paintSwatch')+
  btn('eyedrop','吸管取色','paintPick')+
  btn('blend','开启叠色混色','paintMix')+
  btn('eraser','切换橡皮擦','paintEraser')+
  btn('contrast','切换画纸底色','paintPaper')
 $('paintEdit').innerHTML=btn('restore','还原笔径','paintReset')+sep+btn('undo','撤销笔迹  Ctrl Z','paintUndo')+
  btn('redo','重做笔迹  Ctrl Y','paintRedo')+btn('trash','清空试画板','paintClear',true,'danger')
 $('paintModes').innerHTML=btn('dynamics','同步 CSP 压感','paintPressure')+btn('pressSize','笔径试压','paintForce')+
  btn('viewReset','还原画布视图  Ctrl 0','paintViewReset')
 control('ViewReset').hidden=true
 control('Pressure').querySelector('svg').id='paintCurve'
 control('Swatch').dataset.key='点击选色 / 右键 X'
 if('popover' in HTMLElement.prototype)control('Swatch').setAttribute('popovertarget','paintColorPop')
 pop.addEventListener('toggle',e=>{
   if(e.newState==='open'){drawPicker();positionPopover();hexInput.value=fgColor.toUpperCase()}
 })
 control('Pick').dataset.key='I / 按住 Alt'
 control('Mix').dataset.key='M'
 control('Eraser').dataset.key='E / B'
 control('Clear').dataset.key='Delete'
 $('paintPresets').innerHTML=presets.map(c=>
  '<button type="button" aria-label="色卡 '+c+'" data-tip="色卡 '+c+'" data-act="paintPreset" data-color="'+c+'">'+
  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="'+c+'" stroke="#17181b" stroke-width="1.5"/>'+
  '<circle cx="12" cy="12" r="9" fill="none" stroke="#ffffff40" stroke-width="1"/></svg></button>'
 ).join('')
 $('paintPopTools').innerHTML=btn('swap','互换主副色','paintSwap')+btn('trans','切换透明色擦除','paintTrans')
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
 bindDrag($('paintSvBox'),(s,y)=>{hsv[1]=s;hsv[2]=1-y;setFg(rgbToHex(...hsvToRgb(...hsv)),true)})
 bindDrag($('paintHueBox'),x=>{hsv[0]=x*360;setFg(rgbToHex(...hsvToRgb(...hsv)),true)})
 hexInput.addEventListener('input',()=>{
   let v=hexInput.value.trim()
   if(v&&!v.startsWith('#'))v='#'+v
   if(/^#[a-f0-9]{6}$/i.test(v)){transparentInk=false;erase=false;eyedropMode=false;setFg(v);display()}
 })
 $('paintSize').oninput=e=>sizes(Number(e.target.value))
 $('paintColor').oninput=()=>{transparentInk=false;erase=false;setFg($('paintColor').value);display()}
 paper.addEventListener('wheel',e=>{
   if(!e.ctrlKey)return
   e.preventDefault()
   const box=paper.getBoundingClientRect(),px=e.clientX-box.left,py=e.clientY-box.top
   const step=e.deltaY<0?1.15:1/1.15
   setZoom(view.zoom*step,px,py)
   showHud(Math.round(view.zoom*100)+'%',px,py,true)
 },{passive:false})
 panel.addEventListener('pointerenter',()=>{hoveringPad=true})
 panel.addEventListener('pointerleave',()=>{hoveringPad=false})
 canvas.onpointerdown=begin;canvas.onpointermove=move
 for(const type of ['pointerup','pointercancel','lostpointercapture'])canvas.addEventListener(type,finish)
 canvas.onpointerleave=()=>{if(!gesture)cursor.hidden=true}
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
 document.addEventListener('visibilitychange',()=>{if(document.hidden)finish()})
 return {trigger,selection,action,shortcut}
}
const paintPad=createPaintPad()
document.querySelectorAll('[data-i]').forEach(el=>el.innerHTML=icon(el.dataset.i))
$('tree').setAttribute('role','tree')
window.addEventListener('focus',()=>poll())
setInterval(()=>poll(),2500)
poll()
updateBadge()
setTimeout(()=>updateRequest(),3200)
// The native launcher accepts the window only after this renderer ran the app.
document.title='CSP 笔刷管理器'
