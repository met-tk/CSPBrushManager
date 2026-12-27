/* Brush workshop, mounted only when requested. UI controls are icon-only. */
const $=id=>document.getElementById(id)
const clamp=(n,min=0,max=1)=>Math.min(max,Math.max(min,n))
const maxTips=256
const groups=[
 ['tip','笔尖形状','stamp'],['pressure','笔刷动态','dynamics'],['stroke','笔触间隔','contour'],
 ['size','笔径与抗锯齿','pressSize'],['ink','墨水与浓度','bucket'],['texture','纸张纹理','net'],
 ['mix','混色与水彩边缘','blend'],['spray','喷散','spray'],['color','颜色变化','wsColor'],
 ['correction','修正与起收笔','nodePath'],['dual','双重笔刷','wsDual']
]
const channels={BrushSizeEffector:'笔刷尺寸',BrushOpacityEffector:'不透明度',BrushFlowEffector:'笔刷浓度',
 BrushThicknessEffector:'厚度',BrushIntervalEffector:'间隔',TextureDensityEffector:'纹理浓度',
 BrushSpraySizeEffector:'粒子尺寸',BrushSprayDensityEffector:'粒子密度',BrushMixColorEffector:'颜料量',
 BrushHueChangeEffector:'色相',BrushSaturationChangeEffector:'饱和度',BrushValueChangeEffector:'明度',BrushSubColorEffector:'与副色混合',
 BrushMixAlphaEffector:'颜料浓度',BrushBlurEffector:'模糊',DualSizeEffector:'第二笔径',DualFlowEffector:'第二浓度',
 DualThicknessEffector:'第二厚度',DualIntervalEffector:'第二间隔',DualTextureDensityEffector:'第二纹理浓度',
 DualSpraySizeEffector:'第二粒子尺寸',DualSprayDensityEffector:'第二粒子密度'}
const order=['重复','往返','保留末尾','随机','仅一次','随机一次']
const interval=['指定间隔','宽','普通','窄']
const flips=['无','始终','随机','往返时']
const units={0:'像素',2:'毫米'}
const angles={0:'固定方向',16:'笔杆方向',32:'笔杆旋转',64:'沿笔画方向',128:'随机方向',
 144:'笔杆方向与随机',160:'笔杆旋转与随机',192:'沿笔画并随机'}
const particleAngles={0:'固定方向',64:'沿笔画方向',128:'随机方向',192:'沿笔画并随机',256:'跟随喷枪方向',384:'喷枪方向与随机',
 512:'朝向中心',640:'朝向中心并随机'}
const textureModes={0:'正常',1:'正片叠底',2:'减去',3:'比较',4:'轮廓',5:'叠加',6:'颜色减淡',
 7:'颜色加深',8:'实色混合',9:'高度'}
const inkModes={0:'正常',1:'变暗',2:'正片叠底',3:'颜色加深',4:'线性加深',5:'减去',6:'深色',
 7:'变亮',8:'滤色',9:'颜色减淡',10:'发光减淡',11:'添加',12:'添加（发光）',13:'浅色',
 14:'叠加',15:'柔光',16:'强光',17:'亮光',18:'线性光',19:'点光',20:'实色混合',21:'差值',
 22:'排除',23:'色相',24:'饱和度',25:'颜色',26:'亮度',27:'擦除',29:'背景',31:'替换透明度',
 32:'黑色加深',33:'白色减淡',34:'比较浓度'}
const taperLabels={size:'笔刷尺寸',flow:'笔刷浓度',spacing:'间隔',thickness:'厚度',spraySize:'粒子尺寸',
 sprayDensity:'粒子密度',texture:'纹理浓度',mixAmount:'颜料量',mixDensity:'颜料浓度',mixBlur:'模糊',
 hue:'色相',saturation:'饱和度',value:'明度',subColor:'与副色混合'}
const unitLabel=(v,key)=>v[key+'Unit']===2?'mm':'px'
function angleRows(p,spray){
 const mode=p==='Brush'?'rotationMode':'dualRotationMode'
 const tip=[[p+'Rotation',spray?'喷枪角度':'角度',-360,360,.1,'°'],
  [spray?p+'RotationEffector':mode,spray?'喷枪方向':'方向',angles],
  [p+'RotationRandomScale',spray?'喷枪随机强度':'随机强度',0,100,1,'%']]
 return spray?[...tip,[p+'RotationInSpray','粒子角度',-360,360,.1,'°'],
  [mode,'粒子方向',particleAngles],[p+'RotationRandomInSpray','粒子随机强度',0,100,1,'%']]:tip
}
function sprayRows(v,p){
 return [[p+'UseSpray','启用喷散'],[p+'SpraySize','粒子尺寸',.1,10000,.1,unitLabel(v,p+'SpraySize'),100],
  [p+'SpraySizeUnit','粒子单位',units],[p+'SpraySizeSyncBrushSize','与笔刷尺寸联动'],
  [p+'SprayDensity','粒子密度',1,100,1,''],[p+'SprayBias','喷散偏向',-100,100,1,'']]
}
function textureRows(p){
 return [[p+'Density','纹理浓度',0,100,1,'%'],[p==='Texture'?'TextureScale2':p+'Scale','缩放率',1,10000,.1,'%',400],
  [p+'Rotate','旋转',-360,360,.1,'°'],[p+'Brightness','亮度',-100,100,1,''],
  [p+'Contrast','对比度',-100,100,1,''],[p+'ReverseDensity','反转浓度'],[p+'StressDensity','强调浓度'],
  [p+'ForPlot','逐个笔尖应用纹理'],[p+'CompositeMode','合成模式',textureModes]]
}
function endRows(v,key,title){
 const prefix='Brush'+key
 if(key==='In'&&v.BrushInOutType===2)return []
 return [['BrushUse'+key,'启用'+title],...(v.BrushInOutType===1?
  [[prefix+'Ratio',title+'比例',.1,100,.1,'%']]:
  [[prefix+'Length',title+'长度',.1,5000,.1,unitLabel(v,prefix+'Length'),250],[prefix+'LengthUnit',title+'单位',units]])]
}
const tabs=[
 ['shape','brush','笔刷与笔尖'],['stroke','contour','笔触与喷散'],['pressure','dynamics','笔刷动态'],
 ['mix','blend','墨水与混色'],['texture','net','纸张纹理'],['color','wsColor','颜色变化'],
 ['dual','wsDual','双重笔刷'],['correction','nodePath','修正与起收笔']
]
const linear=[[0,0],[1,1]]
const defaults={BrushSize:32,BrushFlow:100,Opacity:100,BrushHardness:100,BrushThickness:100,
 BrushInterval:10,BrushRotationRandomScale:100,BrushRotationRandomInSpray:100,BrushSpraySize:6,
 BrushSprayDensity:5,TextureScale2:100,TextureDensity:50,BrushMixColor:50,BrushMixAlpha:50,
 BrushMixColorExtension:10,BrushBlur:5,BrushWaterEdgeRadius:3,BrushWaterEdgeAlphaPower:20,
 BrushEnableSnap:1,BrushRevision:10,DualSize:30,DualFlow:100,DualHardness:100,DualThickness:100,DualInterval:10}
// Each numeric row has a direct entry alongside the slider. Data keys are
// CSP column names, not an alternate normalized preset vocabulary.
function controls(section,state){
 const v=state.values,spray=!!v.BrushUseSpray,px=v.BrushSizeUnit===2?'mm':'px'
 switch(section){
 case 'shape':return [
  ['BrushSize','笔刷尺寸',.1,10000,.1,px,px==='px'?300:30],['BrushSizeUnit','单位',units],
  ...(Object.keys(v).some(k=>k.endsWith('Unit')&&v[k]===2)?[['previewDpi','试画分辨率',1,2400,1,'dpi',1200]]:[]),
  ['Opacity','不透明度',0,100,1,'%'],['CompositeMode','合成模式',inkModes],['BrushFlow','笔刷浓度',0,100,1,'%'],
  ['AntiAlias','抗锯齿',['无','弱','中','强']],['BrushAtLeast1Pixel','至少 1 像素'],
  ['BrushSizeSyncViewScale','按显示倍率调整笔径'],
  '笔尖形状',['BrushHardness','硬度',1,100,1,'%'],['BrushThickness','厚度',1,1000,1,'%',200],
  ['BrushVerticalThicknes','改变垂直方向的厚度'],
  ...angleRows('Brush',spray),
  ['BrushPatternReverseHorizontal','水平翻转',flips],['BrushPatternReverseVertical','垂直翻转',flips]]
 case 'stroke':return [
  ['BrushAutoIntervalType','间隔',interval],['BrushInterval','指定间隔',.1,2000,.1,'%',250],
  ['BrushPatternOrderType2','重复方法',order],['BrushAdjustFlowByInterval','根据间隔调整浓度'],
  ['BrushRibbon','丝带'],['BrushContinuousPlot','连续喷涂'],['BrushBlendPatternByDarken','以深色混合笔尖'],
  ['BrushAdjustVelocity','修正速度输入'],
  '喷散效果',...sprayRows(v,'Brush')]
 case 'mix':return [['BrushUseWaterColor2','混合底色'],['BrushWaterColor','混合方法',['混色','模糊','指尖']],
  ['BrushMixColor','颜料量',0,100,1,'%'],['BrushMixAlpha','颜料浓度',0,100,1,'%'],
  ['BrushMixColorExtension','颜色延伸',0,100,1,'%'],['BrushBlurLinkSize','模糊范围',['随笔径自动调整','固定值']],
  ['BrushBlur','模糊',0,200,.1,unitLabel(v,'BrushBlur'),50],['BrushBlurUnit','模糊单位',units],['BrushColorMixingMode','感知混色'],
  ['BrushLMSLinearity','亮度校正',0,4,1,''],'水彩边缘',['BrushUseWaterEdge','启用水彩边缘'],
  ['BrushWaterEdgeRadius','范围',.1,20,.1,unitLabel(v,'BrushWaterEdgeRadius')],['BrushWaterEdgeRadiusUnit','范围单位',units],
  ['BrushWaterEdgeAlphaPower','不透明度',0,100,1,'%'],['BrushWaterEdgeValuePower','暗度',0,100,1,'%'],
  ['BrushWaterEdgeAfterDrag','笔画结束后处理'],['BrushWaterEdgeBlur','模糊宽度',0,200,.1,unitLabel(v,'BrushWaterEdgeBlur'),20],
  ['BrushWaterEdgeBlurUnit','模糊宽度单位',units]]
 case 'texture':return textureRows('Texture')
 case 'color':return [['BrushChangePatternColor','每个笔尖改变颜色'],...tipColors,
  ['BrushChangeStrokeColor','每次落笔改变颜色'],...strokeColors,
  ['BrushChangeColorTarget','变化对象',['主色与副色','主色','副色']]]
 case 'dual':return [['UseDualBrush','启用双重笔刷'],['DualBrushCompositeMode','合成模式',[
  '正常','正片叠底','添加（发光）','减去','变暗','变亮','滤色','叠加','颜色减淡','颜色加深','线性加深','实色混合','高度（线性）']],
  ['SyncDualBrushSize','与主笔径联动'],['ChangeRGBByDual','应用第二笔尖的颜色'],
  '第二笔尖',['DualSize','笔刷尺寸',.1,10000,.1,unitLabel(v,'DualSize'),300],['DualSizeUnit','尺寸单位',units],
  ['DualAntiAlias','抗锯齿',['无','弱','中','强']],['DualFlow','笔刷浓度',0,100,1,'%'],
  ['DualHardness','硬度',1,100,1,'%'],['DualThickness','厚度',1,1000,1,'%',200],
  ['DualVerticalThicknes','改变垂直方向的厚度'],
  ...angleRows('Dual',v.DualUseSpray),
  ['DualPatternReverseHorizontal','水平翻转',flips],['DualPatternReverseVertical','垂直翻转',flips],
  '第二笔触',['DualAutoIntervalType','间隔',interval],['DualInterval','指定间隔',.1,2000,.1,'%',250],
  ['DualPatternOrderType','重复方法',order],['DualAdjustFlowByInterval','根据间隔调整浓度'],
  ['DualRibbon','丝带'],['DualContinuousPlot','连续喷涂'],['DualBlendPatternByDarken2','以深色混合笔尖'],
  '第二喷散',...sprayRows(v,'Dual'),'第二纹理',...textureRows('DualTexture')]
 case 'correction':return [['FlickerReduction','防抖',0,100,1,''],['FlickerReductionBySpeed','根据速度调整防抖'],
  ['FlickerReductionBySpeedType','调整方式',['慢速增强','快速减弱']],['BrushUseRevision','事后修正'],
  ['BrushRevision','修正强度',0,100,1,''],['BrushRevisionBySpeed','根据速度调整修正'],
  ['BrushRevisionByViewScale','根据显示倍率调整修正'],['BrushRevisionBezier','贝塞尔曲线修正'],
  ['Stickness','锥形修正',0,100,1,''],['BrushSharpenCorner','锐化拐角'],['BrushEnableSnap','可吸附至尺规'],
  '起笔与收笔',['BrushInOutType','指定方式',['指定长度','按百分比','渐隐']],
  ...endRows(v,'In','起笔'),...endRows(v,'Out','收笔'),['BrushInOutBySpeed','根据速度调整起收笔']]
 default:return []
 }
}
function colorRows(p){
 const tip=p==='Brush'
 return [[p+'HueChange','色相',tip?-360:0,tip?360:180,1,'°'],[p+'SaturationChange','饱和度',tip?-100:0,100,1,'%'],
  [p+'ValueChange','明度',tip?-100:0,100,1,'%'],[p+'SubColor','与副色混合',0,100,1,'%']]
}
const tipColors=colorRows('Brush'),strokeColors=colorRows('BrushStroke')

export function mount({pad,api,btn,paths,icon,esc,toast,library}){
 Object.assign(paths,{
  wsColor:'M14 4a9 9 0 1 0 0 16c2-1-2-4 1-5s6 1 6-3a8 8 0 0 0-7-8ZM7 11h.5m2-4h.5m4 0h.5m2.8 3h.5M8 15h.5',
  wsDual:'M14 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm8 4a6 6 0 1 1-12 0 6 6 0 0 1 12 0Z',
  wsHybrid:'M5 3c0 7 14 11 14 18M19 3c0 7-14 11-14 18M6 5h12M6 19h12M9 9h6m-6 6h6',
  wsCompare:'M3 4h18v16H3zM12 4v16M3 12h18M6 9l3-2m6 2 3-2M6 17l3-2m6 2 3-2',
  wsShuffle:'M3 6h3c5 0 7 12 12 12h3m-4-4 4 4-4 4M3 18h3c2 0 3-2 4-4m4-5c1-2 2-3 4-3h3m-4-4 4 4-4 4',
  wsA:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0Z',wsB:'m12 3 9 9-9 9-9-9Z',
  wsImport:'M3 12v8h18v-8M12 3v12m-5-5 5 5 5-5',
  wsSet:'M3 7h18v13H3ZM5 4h14M7 1.5h10M8 13h8m-3-3 3 3-3 3',
  wsOpen:'M3 18V6h7l2 2h8v3M3 18l3-7h16l-3 8H3Z',
  wsStamp:'M6 14v-2h3V9a4 4 0 1 1 6 0v3h3v2l3 3v2H3v-2Zm-2 7h16',
  wsLine:'M3 3v18h18M6 18 19 5',wsSoft:'M3 3v18h18M6 18Q6 5 19 5',wsFirm:'M3 3v18h18M6 18Q19 18 19 5',
  wsSigmoid:'M3 3v18h18M6 18C17 18 8 5 19 5',
  wsPng:'M4 4h16v16H4ZM4 17l5-5 4 4 2-2 5 5M15 8h1',
  wsLink:'M10 13a4 4 0 0 0 6 0l4-4a4 4 0 0 0-6-6l-2 2M14 11a4 4 0 0 0-6 0l-4 4a4 4 0 0 0 6 6l2-2',
  wsLockOpen:'M5 10h14v11H5zM9 10V7a4 4 0 0 1 8 0M12 14v3',
  wsCurrent:'M12 3a9 9 0 1 0 9 9M12 7a5 5 0 1 0 5 5M12 12 21 3m0 0v6m0-6h-6',
  wsNew:'M13 3H5v18h14V9Zm0 0v6h6m-7 3v6m-3-3h6',
  wsHand:'M4 4h16v16H4zM9 9h6v6H9zM4 9h5m6 6h5M9 4v5m6 6v5',
  wsCrop:'M6 3v13a2 2 0 0 0 2 2h13M3 6h13a2 2 0 0 1 2 2v13M9 15l6-6m-4 0h4v4',
  wsCut:'M20 4 8 16m0-8 4 4m4 4 4 4M9 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0M9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  wsTip:'M3 18c0-5 1-8 5-8l9-8 5 5-8 9c0 4-4 6-11 5Zm5-8 6 6M4 17l3 3',
  wsEraser:'M2 14 13 3l8 8-10 10H9Zm5-5 8 8M9 21h13',
  wsPrevious:'m15 6-6 6 6 6',
  wsTiles:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  wsAppend:'M4 12h16m-8-8v16'
 })
 const panel=$('paintPanel')
 let active=false,loading=false,waiting=0,serial=0,recipe,info,side='hybrid',tab='shape',pressureKey='BrushSizeEffector',dynamicSource='pressure'
 let projects=[],options=[],filter='',dirty=false,currentVersion='',tipData='',original='',tipMode='alpha'
 let sampleBook=null,abrKey=null
 let generation=0,comparisons=[]
 let pendingImport='base',undo=[],redo=[],prepared=false,pendingFrame=0,stroke=null,brushDiameter=30,eraseTip=false
 let drag=null,sel=0,oldFocus='',feedback='',feedbackKind='',latch=0
 const selectedTip={tipOrder:0,dualTipOrder:0}
 let picker=null,lookupTimer=0
 const imported=new Map(),savedSources=new Set()
 const tool=(glyph,label,act,cls='',disabled=false)=>btn(glyph,label,'ws-'+act,disabled,cls)
 const control=act=>panel.querySelector('[data-act="ws-'+act+'"]')
 const on=(el,value)=>{if(el){el.classList.toggle('on',!!value);el.setAttribute('aria-pressed',String(!!value))}}
 const clean=()=>({base:'round',partner:'',name:'自定义笔刷',tip:'source',combine:'groups',groups:[],locks:[],values:{},curves:{}})
 const dup=x=>JSON.parse(JSON.stringify(x))
 function build(){
   panel.insertAdjacentHTML('beforeend',`
    <div id="wsBar" class="wsPane">
     <div class="wsTitle">${icon('workshop')}<b>笔刷工坊</b></div>
     ${tool('wsHybrid','显示笔刷来源','origins','wsReveal')}
     <input id="wsName" type="text" autocomplete="off" maxlength="96" spellcheck="false" aria-label="新笔刷名称">
     <span id="wsDirty" aria-live="polite"></span>
     <div class="tools wsHistory">${tool('undo','撤销配方调整','undo')}${tool('redo','重做配方调整','redo')}</div>
     <div id="wsVersionBar"><select id="wsVersions" aria-label="打开已保存的配方版本" data-tip="本地配方版本"></select></div>
     ${tool('wsNew','从圆形笔尖新建','new')}${tool('save','保存配方版本  Ctrl S','save')}
     <span class="sep"></span>${tool('wsOpen','定位上次导出文件','reveal','',true)}
     ${tool('wsSet','勾选配方，导出工具组 .sutg','group')}
     <span id="wsFormat">SUT</span>${tool('export','导出 CSP 笔刷 .sut','export','main')}
     ${tool('sliders','显示笔刷参数','properties','wsReveal')}${tool('x','返回笔刷库','close')}
    </div>
    <div id="wsOrigins" class="wsPane wsSide">
     <div class="wsSectionTitle"><b>笔刷来源</b><div class="tools">
       ${tool('wsCurrent','用当前设置或初始设置开始','initial')}${tool('swap','交换两支笔刷','swap')}
     </div></div>
     <label class="wsFilter">${icon('search')}<input id="wsSearch" type="search" aria-label="筛选来源笔刷" placeholder="搜索笔刷、分组或笔尖" autocomplete="off"></label>
     <div id="wsSources"></div>
     <select id="wsSamples" aria-label="ABR 预设" hidden></select>
     <div class="wsSectionTitle" id="wsLeftHead"><b id="wsLeftTitle">笔刷杂交</b><div class="tools">
       ${tool('wsHybrid','按参数杂交','hybrid')}${tool('wsTip','制作图像笔尖','tip')}
     </div></div>
     <div id="wsHybrid">
      <div class="wsModes tools">${tool('sliders','按组继承参数','groups')}${tool('wsStamp','顺序合并两支笔刷的图像笔尖','tips')}${tool('wsDual','把 B 用作双重笔刷的第二笔尖','dual')}
       <span class="grow"></span>${tool('wsCompare','比较杂交笔触，选择后应用','compare')}${tool('wsShuffle','随机组合未锁定的参数组','shuffle')}${tool('restore','还原 A 的参数','restore')}
      </div>
      <div id="wsGenes"></div>
     </div>
     <div id="wsMaker" hidden>
      <div id="wsTipTools" class="tools">
       ${tool('pencil','绘制笔尖','draw')}${tool('wsEraser','擦除笔尖','erase')}${tool('wsPng','从图片或 ABR 取出笔尖','image')}
       ${tool('wsHand','从画板或当前选区提取笔尖','capture')}${tool('wsCrop','裁去笔尖的透明边缘','trim')}${tool('trash','清空笔尖草图','clear','danger')}
      </div>
      <canvas id="wsTipCanvas" width="512" height="512" aria-label="手绘笔尖，支持数位笔" tabindex="0"></canvas>
      <div class="wsLine"><span>画笔</span><input type="range" id="wsDiameter" aria-label="绘制笔尖的画笔尺寸" min="2" max="240" value="30"><output id="wsDiameterValue">30</output></div>
      <div class="wsLine"><span>提取</span><select aria-label="笔尖提取方式" id="wsChannel"><option value="alpha">透明度</option><option value="dark">深色部分</option><option value="light">亮色部分</option></select></div>
      <div class="wsModes tools">${tool('gradCircle','改为圆形笔尖','round')}${tool('wsTip','使用自绘笔尖','useTip')}${tool('wsCurrent','还原来源笔尖','sourceTip')}${tool('wsTiles','选择已注册的笔尖','maker-library')}<span class="grow"></span>
       ${tool('wsPng','导出透明笔尖 PNG','png')}${tool('wsLink','从 CSP 导出的 .sut 接回笔尖，保留工坊设置','link')}
      </div>
      <p id="wsRegister"></p>
     </div>
    </div>
    <div id="wsSettings" class="wsPane wsSide">
     <div class="wsSectionTitle"><b id="wsSection"></b><div class="tools">${tool('restore','还原本页的手动调整','resetSection')}</div></div>
     <div id="wsTabs" class="tools" role="group" aria-label="笔刷参数类别">${tabs.map(([id,ic,label])=>tool(ic,label,'tab-'+id)).join('')}</div>
     <div id="wsInspector">
       <div id="wsMaterials"></div><div id="wsFields"></div>
       <div id="wsPressure" hidden>
        <div class="wsLine"><select id="wsEffect" aria-label="动态参数">${Object.entries(channels).map(([id,name])=>`<option value="${id}">${name}</option>`).join('')}</select><select id="wsInputSource" aria-label="输入来源"><option value="pressure">笔压</option><option value="tilt">倾斜</option><option value="velocity">速度</option><option value="random">随机</option></select>${tool('dynamics','启用或关闭此通道的笔压','activeFX')}</div>
        <div id="wsGraph">
        <canvas id="wsCurve" width="560" height="400" tabindex="0" role="application" aria-label="编辑笔压曲线，单击添加，拖动调整，方向键微调，Delete 删除"></canvas>
        <div class="wsAxes"><span id="wsAxis">笔压输入</span><output id="wsPosition"></output></div>
        <div class="wsModes tools">${tool('wsLine','线性','curveLine')}${tool('wsSoft','轻压敏感','curveSoft')}${tool('wsFirm','重压敏感','curveFirm')}${tool('wsSigmoid','柔和起收','curveS')}<span class="grow"></span>${tool('trash','删除选中控制点','delPoint')}</div>
        </div>
        <div class="wsLine"><span id="wsFloorLabel">最小值</span><input id="wsFloor" type="range" aria-label="压感最小值" min="0" max="100"><output id="wsFloorValue"></output></div>
        <div id="wsSpeedRow" class="wsLine" hidden><span>速度基准</span><input id="wsVelocity" type="range" aria-label="速度基准" min="100" max="1000"><output id="wsVelocityValue"></output></div>
       </div>
       <div id="wsHint"></div>
     </div>
    </div>
    <div class="wsPane" id="wsSample">
     <canvas id="wsStrip" aria-label="轻压到重压的模拟笔触预览"></canvas>
     <div class="wsSampleFoot"><output id="wsStatus" role="status"></output><span class="grow"></span>
      ${tool('contour','连续笔触预设','pen')}${tool('wsStamp','间隔印章预设','stamp')}${tool('nodePath','方向跟随预设','follow')}${tool('spray','喷散预设','scatter')}
     </div>
    </div>
    <div id="wsLibrary" class="wsPane" role="dialog" aria-labelledby="wsLibraryTitle" popover="auto">
     <div class="wsSectionTitle"><b id="wsLibraryTitle"></b><output id="wsLibraryTotal"></output>
       <span class="grow"></span>${tool('x','关闭素材','lib-close')}
     </div>
     <label class="wsFilter">${icon('search')}<input type="search" maxlength="128" id="wsMaterialSearch" aria-label="筛选素材或来源笔刷" placeholder="搜索素材、来源笔刷" autocomplete="off"></label>
     <div id="wsChoices" role="group" aria-label="素材"></div>
     <div class="wsLine">
       ${tool('wsPrevious','上一页素材','lib-prev')}<output id="wsPage"></output>${tool('next','下一页素材','lib-next')}
       <span class="grow"></span><output id="wsChoiceCount" role="status"></output>
       ${tool('trash','清除选择','lib-clear')}${tool('wsAppend','追加到笔尖列表','lib-append')}
       ${tool('check','替换所选素材','lib-apply','main')}
     </div>
     <div id="wsChoiceError" role="alert"></div>
    </div>
    <div id="wsCompare" class="wsPane" role="dialog" aria-label="比较杂交笔触" popover="auto">
     <div class="wsSectionTitle"><b>杂交试样</b><span class="grow"></span>
       ${tool('wsShuffle','重新生成试样','compareAgain')}${tool('x','关闭试样','dismissCompare')}
     </div>
     <div id="wsVariants"></div>
    </div>
    <div id="wsGroup" class="wsPane" role="dialog" aria-label="导出 CSP 工具组" popover="auto">
     <div class="wsSectionTitle"><b>工具组</b><output id="wsGroupCount"></output>
      <span class="grow"></span>${tool('x','关闭工具组','dismissGroup')}
     </div>
     <input id="wsGroupName" type="text" maxlength="96" autocomplete="off" spellcheck="false" aria-label="工具组名称">
     <div id="wsMembers" role="group" aria-label="选择配方"></div>
     <div class="wsLine"><span id="wsGroupHint" role="status"></span><span class="grow"></span>
       ${tool('export','导出所选配方为 .sutg','sutg','main')}
     </div>
    </div>
    <input type="file" accept=".sut,.sutg,.abr" id="wsInput" hidden>
    <input type="file" accept="image/png,image/jpeg,image/webp,.abr" id="wsBitmap" hidden>`)
   const blocks=['wsBar','wsOrigins','wsSettings','wsSample','wsGroup','wsLibrary','wsCompare']
   $('wsCompare').addEventListener('toggle',e=>{
     if(e.newState==='closed'){generation++;comparisons=[];$('wsVariants').replaceChildren()}
   })
   for(const id of blocks){
     $(id).addEventListener('click',e=>{
       const el=e.target.closest('[data-act^="ws-"]')
       if(!el||el.disabled)return
       e.stopPropagation()
       act(el.dataset.act.slice(3)).catch(error)
     })
   }
   $('wsName').oninput=()=>{recipe.name=$('wsName').value;modified();$('paintName').textContent=recipe.name||'笔刷工坊'}
   $('wsName').onfocus=()=>{oldFocus=recipe.name}
   $('wsName').onchange=()=>{if(oldFocus!==recipe.name)remember({...recipe,name:oldFocus})}
   $('wsSearch').oninput=e=>{filter=e.target.value.trim().toLowerCase();sources()}
   $('wsSources').onchange=e=>{
     const key=e.target.dataset.source,id=e.target.value
     if(id.startsWith('project:'))return useProject(key,id.slice(8))
     selectDonor(key,id)
   }
   $('wsVersions').onchange=e=>{if(e.target.value)openVersion(e.target.value).catch(error)}
   $('wsMembers').onchange=countMembers
   $('wsGroupName').oninput=countMembers
   $('wsInput').onchange=e=>{
     const files=Array.from(e.target.files)
     e.target.value=''
     if(files.length>1)importPair(files).catch(error)
     else if(files[0])importSut(files[0],pendingImport).catch(error)
   }
   $('wsBitmap').onchange=e=>{const f=e.target.files[0];if(f)fromFile(f).catch(error);e.target.value=''}
   $('wsSamples').onchange=async e=>{
     if(loading||!sampleBook)return
     loading=true;actions()
     try{await applySample(sampleBook,Number(e.target.value))}
     catch(err){sampleList();error(err)}
     finally{loading=false;actions()}
   }
   $('wsFields').oninput=fieldInput
   $('wsFields').onchange=fieldCommit
   $('wsFields').onfocusin=e=>{if(e.target.dataset.field)e.target.dataset.before=e.target.value}
   $('wsFields').onpointerdown=e=>{if(e.target.dataset.field)e.target.dataset.before=e.target.value}
   $('wsEffect').onchange=e=>{pressureKey=e.target.value;latch=0;sel=0;curveView()}
   $('wsInputSource').onchange=e=>{dynamicSource=e.target.value;latch=0;sel=0;curveView()}
   $('wsVelocity').oninput=e=>updateCurve({speed:Number(e.target.value)},'velocity')
   $('wsVelocity').onchange=()=>{latch=0}
   $('wsDiameter').oninput=e=>{brushDiameter=Number(e.target.value);$('wsDiameterValue').value=brushDiameter}
   $('wsChannel').onchange=e=>processOriginal(e.target.value).catch(error)
   $('wsFloor').oninput=e=>{updateCurve({floor:Number(e.target.value)},'floor')}
   $('wsFloor').onchange=()=>{latch=0}
   setupCurve();setupTips();setupSequence();setupLibrary()
   panel.addEventListener('dragover',e=>{if(active&&e.dataTransfer.types.includes('Files')){e.preventDefault();e.dataTransfer.dropEffect='copy'}})
   panel.addEventListener('paste',e=>{
     if(!active||side!=='tip'||e.target.closest('input,textarea,select,[contenteditable]'))return
     const image=Array.from(e.clipboardData?.files||[]).find(f=>f.type.startsWith('image/'))
     if(!image)return
     e.preventDefault();fromFile(image).catch(error)
   })
   panel.addEventListener('drop',e=>{
     if(!active||!e.dataTransfer.files.length)return
     e.preventDefault();e.stopPropagation()
     if(e.dataTransfer.files.length>1)return importPair(Array.from(e.dataTransfer.files)).catch(error)
     const file=e.dataTransfer.files[0]
     if(/\.(sutg?|abr)$/i.test(file.name)){
       const target=e.target.closest('[data-donor]')?.dataset.donor
       importSut(file,target||(/\.abr$/i.test(file.name)&&e.target.closest('#wsMaker')?'tip':recipe.tip==='custom'&&/\.sut$/i.test(file.name)?'registered':'base')).catch(error)
     }else fromFile(file).catch(error)
   })
   new ResizeObserver(()=>{drawStrip();if(tab==='pressure')curveView()}).observe($('wsStrip'))
   panel.addEventListener('click',e=>{if(active&&e.target.closest('#paintBar,#paintFoot'))drawStrip()})
 }

 function notify(text='',kind=''){
   feedback=text;feedbackKind=kind
   const el=$('wsStatus')
   const warning=info?.exportWarning||(info?.missing?'有 '+info.missing+' 个素材未参与预览':'')
   const preview=!info?'正在读取笔刷…':recipe.tip==='custom'?'ABR 注册笔尖 · 接回 .sut 保留其余参数':
     info.brush.dual?'双重笔刷 · 模拟预览':info.brush.ribbon?'丝带 · 模拟预览':'模拟预览'
   el.textContent=kind==='error'?text:info?.exportWarning||text||warning||preview
   el.dataset.kind=kind==='error'?'error':info?.exportWarning||!text&&warning?'warning':kind
   el.dataset.tip=el.textContent
 }
 function error(err){
   notify(err?.message||'工坊操作未完成','error')
   if(active)toast(err?.message||'工坊操作未完成')
 }
 function snapshot(value=recipe){return {recipe:dup(value),tipData,original,tipMode,currentVersion,sampleBook}}
 function remember(value=recipe,key=''){
   if(!key||latch!==key){
     undo.push(snapshot(value))
     if(undo.length>60)undo.shift()
   }
   latch=key;redo=[];modified()
 }
 function modified(){
   dirty=true;currentVersion=''
   if($('wsVersions'))$('wsVersions').value=''
   if(feedback)notify()
   actions()
 }
 function actions(){
   $('wsBar').setAttribute('aria-busy',String(loading))
   $('wsDirty').textContent=dirty?'未保存':currentVersion?'已保存':''
   control('undo').disabled=!undo.length;control('redo').disabled=!redo.length
   $('wsSamples').disabled=loading
   const custom=recipe.tip==='custom'
   $('wsFormat').textContent=custom?'ABR':'SUT'
   const out=control('export')
   out.dataset.tip=custom?'导出 ABR，在 CSP 中注册自绘笔尖':info?.exportWarning||'导出 CSP 子工具 .sut'
   out.setAttribute('aria-label',out.dataset.tip)
   out.disabled=loading||!recipe.name.trim()||!info||custom&&!tipData||!custom&&!!info?.exportWarning
   control('save').disabled=loading||!recipe.name.trim()||!info||custom&&!tipData
   control('reveal').disabled=!prepared
   control('group').disabled=loading||!recipe.name.trim()||!info
   on(control('initial'),recipe.initial)
   on(control('hybrid'),side==='hybrid')
   on(control('tip'),side==='tip')
   for(const id of ['groups','tips','dual'])on(control(id),recipe.combine===id)
   for(const id of ['tips','dual','shuffle','compare','swap'])control(id).disabled=!recipe.partner
   for(const id of ['png','useTip','trim'])control(id).disabled=!tipData
   on(control('round'),recipe.tip==='round')
   on(control('useTip'),custom)
   on(control('sourceTip'),recipe.tip==='source'&&!recipe.registered)
   on(control('link'),recipe.registered)
   on(control('draw'),!eraseTip);on(control('erase'),eraseTip)
   $('wsRegister').textContent=recipe.registered?'已接回 CSP 笔尖，可导出完整 .sut。':
     '将 ABR 拖入 CSP 工具组。右键导出工具，把 .sut 拖回这里接入笔尖。'
   $('wsLeftTitle').textContent=side==='tip'?'自制笔尖':'笔刷杂交'
   $('wsMaker').hidden=side!=='tip';$('wsHybrid').hidden=side!=='hybrid'
   on(control('origins'),panel.dataset.drawer==='origins')
   on(control('properties'),panel.dataset.drawer==='properties')
 }
 function donorName(id){
   return id==='round'?'圆形笔尖':imported.get(id)||options.find(x=>x.id===id)?.name||''
 }
 async function useProject(key,id){
   if(loading||!active){sources();return}
   loading=true;actions()
   try{
     const source=await api('workshop_donor',{id})
     if(!active)return
     imported.set(source.id,source.name);savedSources.add(source.id)
     selectDonor(key,source.id)
     notify('已载入配方 · '+source.name,'good')
   }catch(err){sources();error(err)}
   finally{loading=false;actions()}
 }
 // The palette can change on every pointer move. Retain only the two
 // visible donors' decoded tips and serialize loads across rapid selections.
 const donorPreviews=new WeakMap()
 let donorLoading=false,palette=0
 function colorChanged(){
   ++palette
   drawStrip()
 }
 function donorRecipe(c){
   return {base:c.dataset.sourceId,initial:c.dataset.side==='base'&&!!recipe.initial,
     name:'预览',previewDpi:recipe.previewDpi}
 }
 async function loadDonor(c,request,key){
   donorLoading=true
   c.setAttribute('aria-busy','true')
   const current=()=>active&&c.isConnected&&key===JSON.stringify(donorRecipe(c))
   try{
     const data=await api('workshop_preview',{recipe:request})
     if(!current())return
     const redraw=await pad.workshopChoice(c,data)
     if(current())donorPreviews.set(c,{key,redraw,palette,width:c.clientWidth})
   }catch{
     if(current()){
       donorPreviews.set(c,{key})
       c.dataset.tip='参考笔触暂不可用'
       if(options.some(o=>o.id===request.base)){
         const img=document.createElement('img')
         img.alt=c.getAttribute('aria-label');img.draggable=false
         img.src='img/'+library().preview+'/'+request.base
         c.replaceWith(img)
       }
     }
   }finally{
     c.removeAttribute('aria-busy')
     donorLoading=false
     if(active)drawDonors()
   }
 }
 function drawDonors(){
   for(const c of $('wsSources').querySelectorAll('canvas[data-source-id]')){
     if(!active||!c.isConnected||!c.clientWidth)continue
     const request=donorRecipe(c),key=JSON.stringify(request),cached=donorPreviews.get(c)
     if(cached?.key!==key){
       if(!donorLoading)loadDonor(c,request,key)
     }else if(cached.redraw&&(cached.palette!==palette||cached.width!==c.clientWidth)){
       cached.redraw()
       cached.palette=palette;cached.width=c.clientWidth
     }
   }
 }
 function sources(){
   const prior=$('wsSources').querySelectorAll('canvas[data-source-id]')
   const recent=[...imported.entries()].filter(([id,name])=>!filter||name.toLowerCase().includes(filter)||[recipe.base,recipe.partner].includes(id))
     .map(([id,name])=>({id,name,group:savedSources.has(id)?'配方':'SUT'}))
   const revisions=projects.filter(p=>!filter||p.name.toLowerCase().includes(filter))
   const saved=revisions.length?'<optgroup label="工坊版本">'+revisions.map(p=>
     '<option value="project:'+esc(p.id)+'" '+(p.ready===false?'disabled':'')+'>'+esc(p.name+' · '+(p.ready===false?'待接回':p.date))+'</option>').join('')+'</optgroup>':''
   const matches=options.filter(x=>!filter||x.search.includes(filter))
   const list=[{id:'round',name:'圆形笔尖'},...recent,...matches]
   $('wsSources').innerHTML=['base','partner'].map((key,i)=>{
     const id=recipe[key],who=i?'B':'A',label=i?'杂交来源 B':'基础笔刷 A'
     const active=options.find(x=>x.id===id)
     const rows=active&&filter&&!matches.includes(active)?[active,...list]:list
     const choices=rows.map(n=>`<option value="${esc(n.id)}" ${id===n.id?'selected':''}>${esc(n.name)}${n.group?' · '+esc(n.group):''}</option>`).join('')
     const photo=id?`<canvas data-source-id="${esc(id)}" data-side="${key}" aria-label="${esc(donorName(id))} 的参考笔触"></canvas>`:
      `<span class="wsSourceGlyph">${icon('wsImport')}</span>`
     return `<div class="wsSource" data-donor="${key}">
       <div class="wsDonorPreview"><strong>${icon(i?'wsB':'wsA')}${who}</strong>${photo}${tool('wsImport',(i?'导入 .sut 或 .sutg 到 ':'导入 .sut、.sutg 或 .abr 到 ')+who,'import-'+key)}</div>
       <select data-source="${key}" id="ws-${key}" aria-label="${label}" data-tip="${esc(donorName(id)||label)}">
        ${i?'<option value="">选择第二支笔刷</option>':''}${saved}${choices}
       </select></div>`
   }).join('')
   for(const c of prior){
     const target=$('wsSources').querySelector('canvas[data-side="'+c.dataset.side+'"]')
     if(target?.dataset.sourceId===c.dataset.sourceId)target.replaceWith(c)
   }
   if(info)drawStrip()
 }
 function selectDonor(key,id){
   if(!id&&key==='base')return
   remember()
   const previous=donorName(recipe.base)
   recipe[key]=id;resetOrder()
   if(key==='base'){
     sampleBook=null;sampleList()
     recipe.initial=false
     if(recipe.name===previous+' 副本'||recipe.name==='自定义笔刷')recipe.name=(donorName(id)+' 副本').slice(0,96)
     recipe.tip='source';delete recipe.registered
     clearPaper();clearDualMaterials()
   }
   if(!recipe.partner){recipe.groups=[];recipe.combine='groups'}
   else if(key==='partner'&&!recipe.groups.length&&recipe.combine==='groups')recipe.groups=['tip','texture']
   if(key==='partner')side='hybrid'
   refresh(true)
 }
 function versions(){
   $('wsVersions').innerHTML='<option value="">本地配方</option>'+projects.map(p=>
    `<option value="${esc(p.id)}">${esc(p.name)} · ${esc(p.date)}</option>`).join('')
   $('wsVersions').value=currentVersion
 }
 function genes(){
   $('wsGenes').innerHTML=groups.map(([id,name,glyph])=>{
     const b=recipe.groups.includes(id),lock=recipe.locks.includes(id)
     const automatic=recipe.combine!=='groups'&&['tip','dual'].includes(id)
     return `<div class="wsGene"><span>${icon(glyph)}${name}</span>
       ${tool('wsA',name+'取自 A','a-'+id,!b?'on':'',automatic)}
       ${tool('wsB',name+'取自 B','b-'+id,b?'on':'',!recipe.partner||automatic)}
       ${tool(lock?'lock':'wsLockOpen',(lock?'解锁':'锁定')+name,'lock-'+id,lock?'on':'')}
      </div>`
   }).join('')
   for(const el of $('wsGenes').querySelectorAll('button'))on(el,el.classList.contains('on'))
 }
 function orderKey(){return tab==='dual'?'dualTipOrder':'tipOrder'}
 function resetOrder(field){
   for(const key of field?[field]:['tipOrder','dualTipOrder']){
     delete recipe[key];selectedTip[key]=0
   }
 }
 function stepTip(field,n){
   selectedTip[field]=Math.min(Math.max(0,n),Math.max(0,(info?.sequences[field]?.length||1)-1))
   materials()
   control('asset-'+selectedTip[field])?.focus({preventScroll:true})
 }
 async function editSequence(action,to){
   const field=orderKey(),items=info?.sequences[field]
   if(!items?.length||loading)return
   const order=recipe[field]?.slice()||items.map((_,i)=>i)
   let i=selectedTip[field]
   if(action==='prev'||action==='next'||action==='move'){
     const j=to??i+(action==='prev'?-1:1)
     if(j<0||j>=order.length||j===i)return
     order.splice(j,0,order.splice(i,1)[0]);i=j
   }else if(action==='copy'){
     if(order.length>=maxTips)return
     order.splice(i+1,0,order[i]);i++
   }else if(action==='fit'){
     const keep=info.sequenceFit?.[field]
     if(!keep||keep>=order.length)return
     order.length=keep;i=Math.min(i,keep-1)
   }else if(action==='remove'){
     if(order.length<2)return
     order.splice(i,1);i=Math.min(i,order.length-1)
   }else if(action==='isolate'){
     if(order.length<2)return
     order.splice(0,order.length,order[i]);i=0
   }else if(action!=='reset')return
   remember()
   if(action==='reset')resetOrder(field)
   else{recipe[field]=order;selectedTip[field]=i}
   await update(false)
   const next=control('seq-'+action)
   ;(next&&!next.disabled?next:control('asset-'+selectedTip[field]))?.focus({preventScroll:true})
 }
 function setupSequence(){
   const box=$('wsMaterials')
   let start=null
   box.addEventListener('keydown',e=>{
     if(!e.target.matches('[data-index]'))return
     const step={ArrowLeft:-1,ArrowRight:1}[e.key]
     if(!step&&e.key!=='Delete')return
     e.preventDefault();e.stopPropagation()
     if(!step)editSequence('remove').catch(error)
     else if(e.altKey)editSequence(step<0?'prev':'next').catch(error)
     else stepTip(orderKey(),Number(e.target.dataset.index)+step)
   })
   box.addEventListener('dragstart',e=>{
     const node=e.target.closest('[data-index]')
     if(!node)return
     start=Number(node.dataset.index)
     e.dataTransfer.effectAllowed='move'
     e.dataTransfer.setData('text/plain',String(start))
   })
   box.addEventListener('dragover',e=>{
     if(start===null)return
     e.preventDefault();e.dataTransfer.dropEffect='move'
     box.querySelector('.wsTarget')?.classList.remove('wsTarget')
     e.target.closest('[data-index]')?.classList.add('wsTarget')
   })
   box.addEventListener('dragend',()=>{start=null;box.querySelector('.wsTarget')?.classList.remove('wsTarget')})
   box.addEventListener('drop',e=>{
     const node=e.target.closest('[data-index]')
     if(start===null||!node)return
     e.preventDefault();e.stopPropagation()
     selectedTip[orderKey()]=start;start=null;node.classList.remove('wsTarget')
     editSequence('move',Number(node.dataset.index)).catch(error)
   })
 }
 function sequenceList(items,field){
   const last=items.length-1,i=selectedTip[field]=Math.min(last,selectedTip[field])
   const html=items.map(({src,name},index)=>{
     const label=esc((index+1)+' · '+(name||'素材笔尖'))
     return `<button type="button" draggable="true" data-index="${index}" data-act="ws-asset-${index}" aria-label="${label}" data-tip="${label}" aria-pressed="${index===i}" tabindex="${index===i?0:-1}">${src?`<img draggable="false" src="${esc(src)}" alt="">`:icon('wsStamp')}</button>`
   }).join('')
   const keep=info.sequenceFit?.[field]
   const bar=`<div class="wsSequence tools">
     ${tool('wsPrevious','前移笔尖 · Alt+左方向键','seq-prev','',i===0)}
     ${tool('next','后移笔尖 · Alt+右方向键','seq-next','',i===last)}
     ${tool('copy','重复此笔尖','seq-copy','',items.length>=maxTips)}
     ${tool('wsHand','仅保留此笔尖','seq-isolate','',last===0)}
     ${tool('trash','移除此笔尖 · Delete','seq-remove','danger',last===0)}
     ${keep?tool('wsCut','保留前 '+keep+' 项以便 CSP 导出','seq-fit','wsFit'):''}
     <span class="grow"></span>${tool('restore','还原笔尖列表','seq-reset','',!recipe[field])}
   </div>`
   return {html,bar}
 }
 const materialLabels=['笔尖','纸张纹理','第二笔尖','第二纹理']
 function setupLibrary(){
   const popup=$('wsLibrary'),grid=$('wsChoices'),input=$('wsMaterialSearch')
   popup.addEventListener('toggle',e=>{
     if(e.newState==='closed'){
       clearTimeout(lookupTimer);picker=null
       grid.replaceChildren()
     }
   })
   input.oninput=()=>{
     if(!picker)return
     clearTimeout(lookupTimer);picker.request++
     grid.replaceChildren()
     lookupTimer=setTimeout(()=>loadMaterials(0),130)
   }
   popup.addEventListener('keydown',e=>{
     if(!picker||e.isComposing)return
     if(e.key==='Enter'&&(e.metaKey||e.ctrlKey)){
       e.preventDefault();if(!control('lib-apply').disabled)applyMaterials(false)
       return
     }
     const items=[...grid.querySelectorAll('button:not(:disabled)')]
     if(!items.length)return
     let index=items.indexOf(e.target)
     if(e.target===input&&e.key==='ArrowDown')index=0
     else if(index>=0){
       const columns=getComputedStyle(grid).gridTemplateColumns.split(' ').length
       const step={ArrowRight:1,ArrowLeft:-1,ArrowDown:columns,ArrowUp:-columns}[e.key]
       if(!step&&e.key!=='Home'&&e.key!=='End')return
       index=clamp(e.key==='Home'?0:e.key==='End'?items.length-1:index+step,0,items.length-1)
     }else return
     e.preventDefault()
     for(const el of items)el.tabIndex=-1
     items[index].tabIndex=0;items[index].focus()
   })
 }
 function openLibrary(slot){
   if(loading||!active)return
   picker={slot,base:dup(recipe),keys:[],request:0,current:0,offset:0,busy:false}
   $('wsLibraryTitle').textContent=materialLabels[slot]
   $('wsMaterialSearch').value=''
   $('wsMaterialSearch').disabled=false
   $('wsLibraryTotal').textContent=$('wsPage').textContent=''
   $('wsChoices').replaceChildren()
   $('wsLibrary').showPopover();$('wsMaterialSearch').focus()
   loadMaterials(0)
 }
 function selectionState(){
   const {keys,slot,busy,current,offset,total,limit}=picker
   for(const el of $('wsChoices').querySelectorAll('button')){
     const index=keys.indexOf(el.dataset.keyId)
     el.setAttribute('aria-pressed',String(index>=0))
     if(index>=0)el.parentElement.dataset.order=index+1
     else delete el.parentElement.dataset.order
   }
   control('lib-prev').disabled=busy||!offset
   control('lib-next').disabled=busy||!total||offset+limit>=total
   control('lib-clear').disabled=control('lib-apply').disabled=busy||!keys.length
   control('lib-append').hidden=!!(slot%2)||!current
   control('lib-append').disabled=busy||!keys.length||current+keys.length>maxTips
   $('wsChoiceCount').textContent=keys.length?'已选 '+keys.length:''
 }
 async function loadMaterials(offset){
   const state=picker
   if(!state)return
   const call=++state.request
   const grid=$('wsChoices')
   $('wsChoiceError').textContent=''
   state.busy=true;selectionState()
   grid.setAttribute('aria-busy','true')
   try{
     const query=$('wsMaterialSearch').value
     const result=await api('workshop_palette',{recipe:state.base,slot:state.slot,offset,query})
     if(state!==picker||call!==state.request)return
     const {total,limit,items,current}=result
     Object.assign(state,{offset,total,limit,current})
     $('wsLibraryTotal').textContent=total+' 项'
     $('wsPage').textContent=total?(1+Math.floor(offset/limit))+' / '+Math.ceil(total/limit):'0 / 0'
     grid.innerHTML=items.map(({src,key,name})=>{
       const label=esc(name+(src?'':' · 缺少原生素材'))
       return `<div class="wsTile">
        <button type="button" aria-label="${label}" data-tip="${label}" tabindex="-1" data-act="ws-lib-item-${key}" data-key-id="${key}" ${src?'':'disabled'}>
         ${src?`<img alt="" draggable="false" src="${esc(src)}">`:icon('wsStamp')}</button>
        <span>${esc(name)}</span></div>`
     }).join('')
     const first=grid.querySelector('button:not(:disabled)')
     if(first)first.tabIndex=0
     if(!items.length)grid.textContent=query?'没有匹配的素材':'当前笔刷和工具库中没有可用的'+(state.slot%2?'纹理':'笔尖')
     grid.scrollTop=0
   }catch(err){
     if(state===picker&&state.request===call)$('wsChoiceError').textContent=err.message
   }finally{
     if(state===picker&&state.request===call){
       state.busy=false;grid.setAttribute('aria-busy','false');selectionState()
     }
   }
 }
 async function applyMaterials(append){
   const state=picker
   if(!state||state.busy||!state.keys.length)return
   const {base,slot,keys}=state
   state.busy=true;selectionState();$('wsMaterialSearch').disabled=true
   try{
     const result=await api('workshop_materials',{recipe:base,slot,keys,append})
     if(state!==picker||!active||!$('wsLibrary').matches(':popover-open'))return
     if(JSON.stringify(base)!==JSON.stringify(recipe))throw Error('配方已更改，请重新选择素材')
     remember();recipe=result.recipe
     if(!(slot%2))selectedTip[slot?'dualTipOrder':'tipOrder']=append?state.current:0
     $('wsLibrary').hidePopover()
     genes();actions();await update()
     control('library-'+slot)?.focus({preventScroll:true})
   }catch(err){
     if(state===picker)$('wsChoiceError').textContent=err.message
   }finally{
     if(state===picker){
       state.busy=false;selectionState();$('wsMaterialSearch').disabled=false
     }
   }
 }
 function libraryAction(id){
   if(id==='close')return $('wsLibrary').hidePopover()
   if(!picker||picker.busy)return
   const {offset,limit,keys,slot}=picker
   $('wsChoiceError').textContent=''
   if(id==='prev'||id==='next')return loadMaterials(offset+(id==='next'?limit:-limit))
   if(id==='apply'||id==='append')return applyMaterials(id==='append')
   if(id==='clear')keys.length=0
   if(id.startsWith('item-')){
     const key=id.slice(5),i=keys.indexOf(key)
     if(i>=0)keys.splice(i,1)
     else if(slot%2)keys.splice(0,1,key)
     else if(keys.length<maxTips)keys.push(key)
     else $('wsChoiceError').textContent='最多选择 '+maxTips+' 个笔尖'
   }
   selectionState()
 }
 function clearPaper(){delete recipe.paperSource;delete recipe.noTexture}
 function clearDualMaterials(){
   delete recipe.dualTipSource;delete recipe.dualPaperSource;delete recipe.noDualTexture
   resetOrder('dualTipOrder')
 }
 function chooseMaterial(slot){
   return tool('wsTiles','选择'+materialLabels[slot]+'素材','library-'+slot)
 }
 function paperToggle(slot){
   const second=slot===3,off=second?recipe.noDualTexture:recipe.noTexture
   return tool('contrast',(off?'恢复':'移除')+materialLabels[slot],second?'dualTexture':'texture',off?'on':'',!off&&!info.assets[slot].length)
 }
 function materials(){
   const box=$('wsMaterials')
   const slot={shape:0,stroke:0,texture:1,dual:2}[tab]
   box.hidden=slot===undefined
   if(box.hidden||!info)return
   const field=orderKey(),items=slot!==1&&info.sequences[field]
   const data=info.assets[slot]
   const label=materialLabels[slot]
   const empty=slot===1?'未指定纹理':'圆形笔尖'
   const sequence=items?.length?sequenceList(items,field):null
   const html=sequence?.html||(data.length?data.map((src,i)=>{
     const url=src==='custom'?tipData:src
     return url?`<img src="${esc(url)}" alt="${esc(info.labels[slot][i])}" data-tip="${esc(info.labels[slot][i])}">`:''
   }).join(''):`<span>${icon(slot===1?'net':'gradCircle')}${empty}</span>`)
   const prior=box.querySelector('.wsAssetList')?.scrollLeft||0
   const secondPaper=slot!==2?'':`<div class="wsSecondPaper">
     ${info.assets[3][0]?`<img alt="" src="${esc(info.assets[3][0])}">`:icon('net')}
     <span>${esc(info.labels[3][0]||'第二纹理')}</span>${chooseMaterial(3)}${paperToggle(3)}
   </div>`
   box.innerHTML=`<div class="wsAssetList">${html}</div>`+chooseMaterial(slot)+
    (slot===1?paperToggle(slot):slot===0?tool('wsTip','制作或替换笔尖','editTip'):
     tool('wsDual','使用 B 的主笔尖','applyDual','',!recipe.partner))+
    (sequence?.bar||'')+secondPaper
   box.setAttribute('aria-label',label)
   const list=box.querySelector('.wsAssetList'),item=list.querySelector('[aria-pressed=true]')
   list.scrollLeft=prior
   if(item){
     const a=list.getBoundingClientRect(),b=item.getBoundingClientRect()
     if(b.left<a.left)list.scrollLeft-=a.left-b.left
     if(b.right>a.right)list.scrollLeft+=b.right-a.right
   }
 }
 function drawStrip(){
   if(!active||!info||pendingFrame)return
   pendingFrame=requestAnimationFrame(()=>{
     pendingFrame=0
     if(active&&info){
       try{
         pad.workshopStrip($('wsStrip'));drawDonors()
         if(tab==='color')colorHint(currentFields())
       }catch(e){error(e)}
     }
   })
 }
 async function update(rebuild=true){
   clearTimeout(waiting)
   const id=++serial
   $('wsSettings').setAttribute('aria-busy','true')
   const body=dup(recipe)
   try{
     const data=await api('workshop_preview',{recipe:body})
     if(id!==serial||!active)return
     const applied=await pad.workshopBrush(data,recipe.name,tipData)
     if(!applied||id!==serial||!active)return
     const spraySwitch=['BrushUseSpray','DualUseSpray'].some(k=>!!data.values[k]!==!!info?.values[k])
     info=data
     // Old recipes stored one direction per brush. Resolve it against its
     // original spray switch before the user can choose the other channel.
     for(const field of ['rotationMode','dualRotationMode']){
       if(recipe[field]==null)continue
       const channel=recipe[field]>=256?(field==='dualRotationMode'?'Dual':'Brush')+'RotationEffectorInSpray':angleKey(field)
       ;(recipe.angles??={})[channel]??=recipe[field]
       delete recipe[field]
     }
     if(rebuild||spraySwitch)inspector()
     else{materials();if(tab==='pressure'&&!drag)curveView()}
     actions();notify(feedback,feedbackKind);drawStrip()
   }catch(e){
     if(id!==serial||!active)return
     info=null;actions();inspector();error(e)
   }finally{
     if(id===serial)$('wsSettings').setAttribute('aria-busy','false')
   }
 }
 function schedule(rebuild=false){
   ++serial;clearTimeout(waiting)
   $('wsSettings').setAttribute('aria-busy','true')
   waiting=setTimeout(()=>update(rebuild),60)
 }
 function refresh(rebuildSources=false){
   $('wsName').value=recipe.name
   if(rebuildSources)sources()
   genes();actions();update()
 }
 function number(v){return Math.round(Number(v)*1000)/1000}
 function taperEditor(){
   const entries=Object.entries(info.taper||{})
   if(!entries.length)return ''
   const valid=entries.filter(([key])=>!key.startsWith('dual.')||info.brush.dual)
   const name=key=>(key.startsWith('dual.')?'第二 · ':'')+taperLabels[key.split('.').pop()]
   const rows=valid.map(([key,{enabled,floor}])=>{
     const label=name(key)
     return `<div class="wsTaper">
       <label class="wsParam wsBool"><input type="checkbox" data-taper="${key}" aria-label="${label}起收笔" ${enabled?'checked':''}><span>${label}</span></label>
       <input type="number" min="0" max="100" step="1" aria-label="${label}最低值" value="${floor}" data-taper="${key}" ${enabled?'':'disabled'}><small>%</small>
     </div>`
   })
   return '<h4>变化参数与最低值</h4>'+rows.join('')
 }
 function taperChange(el){
   const name=el.dataset.taper,flag=el.type==='checkbox'
   if(!flag&&(!el.validity.valid||el.value===''))return
   const old=recipe.taper?.[name]||info.taper[name]
   remember(recipe,'taper-'+name+'-'+el.type)
   ;(recipe.taper??={})[name]={...old,...(flag?{enabled:el.checked}:{floor:Number(el.value)})}
   if(flag)el.closest('.wsTaper').querySelector('input[type=number]').disabled=!el.checked
   schedule()
 }
 // Only the display rounds. Apply the exact linked ratio against the
 // values at the start of an edit, even when typing passes through 0.1.
 let sizeAnchor
 const pxPerMm=()=> (recipe.previewDpi??254)/25.4
 const currentFields=()=>({...defaults,...info.values,...recipe.values})
 function angleKey(field){
   if(field==='BrushRotationEffector'||field==='DualRotationEffector')return field
   const prefix=field==='dualRotationMode'?'Dual':'Brush'
   return prefix+'RotationEffector'+(info.values[prefix+'UseSpray']?'InSpray':'')
 }
 function resetAngles(prefix){
   for(const suffix of ['','InSpray']){
     delete recipe.angles?.[prefix+'RotationEffector'+suffix]
     delete recipe.values[prefix+'Rotation'+suffix]
     delete recipe.values[prefix+(suffix?'RotationRandomInSpray':'RotationRandomScale')]
   }
 }
 function applySize(key,value,anchor){
   const changes=recipe.values
   const scale=(field,ratio)=>clamp((anchor[field]??1)*ratio,.1,10000)
   function secondary(next){
     changes.DualSize=next
     if(anchor.DualSpraySizeSyncBrushSize&&anchor.DualSize>0)
       changes.DualSpraySize=scale('DualSpraySize',next/anchor.DualSize)
   }
   if(key==='DualSize'){secondary(value);return}
   changes.BrushSize=value
   if(!(anchor.BrushSize>0))return
   const ratio=value/anchor.BrushSize
   if(anchor.BrushSpraySizeSyncBrushSize)changes.BrushSpraySize=scale('BrushSpraySize',ratio)
   if(anchor.SyncDualBrushSize)secondary(scale('DualSize',ratio))
 }
 function sizeFromPad(px,done){
   if(!active||loading||!info)return
   const base=currentFields()
   const n=clamp(px/(base.BrushSizeUnit===2?pxPerMm():1),.1,10000)
   if(Math.abs(n-base.BrushSize)>1e-9){
     if(latch!=='pad-size'){sizeAnchor=base;remember(recipe,'pad-size')}
     applySize('BrushSize',n,sizeAnchor)
     for(const el of $('wsFields').querySelectorAll('[data-field]')){
       const k=el.dataset.field
       if(!['BrushSize','DualSize','BrushSpraySize','DualSpraySize'].includes(k)||recipe.values[k]==null)continue
       const current=recipe.values[k]
       if(el.type==='range'&&+el.max<current)el.max=Math.ceil(current)
       el.value=number(current)
       el.closest('.wsParam').classList.add('adjusted')
     }
     schedule()
   }
   if(done)latch=0
 }
 function unavailable(key){
   const v=info.values
   if(key==='CompositeMode'&&v.BrushUseWaterColor2&&v.BrushWaterColor!==2)return '关闭混合底色或选择指尖后可用'
   if(key==='BrushLMSLinearity'&&!v.BrushColorMixingMode)return '开启感知混色后可用'
   if(['BrushBlurLinkSize','BrushBlur','BrushBlurUnit'].includes(key)){
     if(!v.BrushUseWaterColor2||v.BrushWaterColor!==1)return '开启混合底色并选择模糊后可用'
     if(key!=='BrushBlurLinkSize'&&v.BrushBlurLinkSize===0)return '选择固定值后可用'
   }
   if((key==='BrushWaterEdgeBlur'||key==='BrushWaterEdgeBlurUnit')&&!v.BrushWaterEdgeAfterDrag)
     return '开启笔画结束后处理才可用'
   if(key==='BrushRibbon'||key==='DualRibbon'){
     const second=key==='DualRibbon'
     if(second?v.DualUseSpray:v.BrushUseSpray)return '关闭喷散后可用'
     if(!info.assets[second?2:0].length)return '需要图像笔尖'
   }
   if((key==='BrushContinuousPlot'||key==='DualContinuousPlot')&&v.BrushUseRevision)return '关闭事后修正后可用'
   if(key==='BrushAdjustVelocity'&&!Object.values(info.inputs||{}).some(d=>d.velocity?.enabled))
     return '先在笔刷动态中启用速度'
   return ''
 }
 function colorInputs(effect){
   return [...$('wsInputSource').options].filter(({value})=>{
     if(value==='pressure')return recipe.curves[effect]?.enabled??info.curves[effect]?.enabled
     return recipe.inputs?.[effect]?.[value]?.enabled??info.inputs[effect]?.[value]?.enabled
   })
 }
 function colorHint(v){
   const tip=v.BrushChangePatternColor,stroke=v.BrushChangeStrokeColor
   const fields=[...(tip?tipColors:[]),...(stroke?strokeColors:[])].filter(([key])=>v[key])
   let hint=''
   if(tip||stroke){
     if(info.fixedColorTips)hint='彩色图像笔尖保留素材原色。'
     else if(!fields.length)hint='至少调整一项颜色数值后试画。'
     else if(v.BrushChangeColorTarget===2&&!info.twoColorTips&&!(tip&&v.BrushSubColor||stroke&&v.BrushStrokeSubColor))
       hint='只改变副色。可提高「与副色混合」来试画。'
     else if(fields.every(([key])=>key.endsWith('HueChange'))){
       const rgb=$('paintColor').value.slice(1).match(/../g).map(n=>parseInt(n,16))
       if(Math.max(...rgb)-Math.min(...rgb)<24)hint='当前主色接近灰色，色相变化较弱。'
     }
     if(!hint&&fields.every(([key])=>key.startsWith('BrushStroke')))hint='抬笔后再画一笔，比较两笔的颜色。'
   }
   if($('wsHint').textContent!==hint)$('wsHint').textContent=hint
 }
 function colorControls(){
   const v=currentFields()
   // Disable dormant values without clearing them. Toggling the group back
   // on must recover the donor's controls and any changes to its curves.
   for(const [rows,enabled,reason] of [[tipColors,v.BrushChangePatternColor,'先开启每个笔尖改变颜色'],
       [strokeColors,v.BrushChangeStrokeColor,'先开启每次落笔改变颜色']]){
     for(const [key] of rows){
       const row=$('ws-'+key).closest('.wsNumber')
       for(const field of row.querySelectorAll('input,button'))field.disabled=!enabled
       if(enabled)delete row.dataset.tip
       else row.dataset.tip=reason
     }
   }
   const target=$('wsFields').querySelector('[data-field=BrushChangeColorTarget]')
   target.disabled=!(v.BrushChangePatternColor||v.BrushChangeStrokeColor)
   colorHint(v)
 }
 function inspector(){
   for(const [id] of tabs)on(control('tab-'+id),id===tab)
   $('wsSection').textContent=tabs.find(([id])=>id===tab)[2]
   $('wsPressure').hidden=tab!=='pressure'
   $('wsFields').hidden=tab==='pressure'
   if(!info){$('wsFields').innerHTML='';$('wsMaterials').innerHTML='';$('wsPressure').hidden=true;return}
   materials()
   const hint={
     dual:'第二笔尖单独计算笔径、间隔和压感。部分合成效果以 CSP 为准。',
     correction:'事后修正与起收笔随 .sut 导出，以 CSP 试画为准。',
     stroke:'丝带与连续喷涂按 CSP 参数导出，画板显示近似效果。',
     mix:'水彩边缘随 .sut 导出，以 CSP 实际效果为准。'}
   $('wsHint').textContent=hint[tab]||''
   if(tab==='pressure'){curveView();return}
   const focused=$('wsFields').contains(document.activeElement)?document.activeElement.dataset.field:null
   $('wsFields').innerHTML=controls(tab,info).map(spec=>{
     if(typeof spec==='string')return `<h4>${spec}</h4>`
     const [key,title,lo,hi,step,unit,sliderMax]=spec
     const angle=key==='rotationMode'||key==='dualRotationMode'||Object.hasOwn(info.angleModes,key)
     const v=key==='previewDpi'?info.previewDpi:angle?info.angleModes[angleKey(key)]:info.values[key]??defaults[key]??0
     const changed=angle?recipe.angles?.[angleKey(key)]!=null:key==='previewDpi'?recipe[key]!=null:recipe.values[key]!=null
     const cls='wsParam'+(changed?' adjusted':'')
     const reason=unavailable(key)
     if(lo==null){
       return `<label class="${cls} wsBool" ${reason?'data-tip="'+esc(reason)+'"':''}><input type="checkbox" aria-label="${title}" data-field="${key}" ${v?'checked':''} ${reason?'disabled':''}><span>${title}</span></label>`
     }
     if(typeof lo==='object')return `<label class="${cls} wsSelect" ${reason?'data-tip="'+esc(reason)+'"':''}><span>${title}</span>
      <select aria-label="${title}" data-field="${key}" ${reason?'disabled':''}>${Object.entries(Object.hasOwn(lo,v)?lo:{...lo,[v]:'原始设置 '+v}).map(([id,text])=>`<option value="${id}" ${+id===v?'selected':''}>${text}</option>`).join('')}</select></label>`
     const tipColor=tab==='color'&&!key.startsWith('BrushStroke')
     const context=tab==='color'?(tipColor?'每个笔尖':'每次落笔'):''
     const label=context+title+(unit?'（'+unit+'）':'')
     let fx=''
     if(tipColor){
       const enabled=colorInputs(key+'Effector').map(option=>option.textContent)
       fx=tool('dynamics','调整'+title+'动态'+(enabled.length?' · '+enabled.join('、'):''),'color-fx-'+key,
         'wsColorFX'+(enabled.length?' on':''))
     }
     return `<div class="${cls} wsNumber" ${reason?'data-tip="'+esc(reason)+'"':''}>
       <label for="ws-${key}">${title}</label>${fx}
       <input ${reason?'disabled':''} aria-label="${label}" data-field="${key}" id="ws-${key}" type="number" min="${lo}" max="${hi}" step="${step}" value="${number(v)}">
       <small>${unit}</small>
       <input ${reason?'disabled':''} aria-label="调整${context}${title}" type="range" data-field="${key}" min="${lo}" max="${Math.max(sliderMax||hi,Math.min(v,hi))}" step="${step}" value="${v}">
      </div>`
   }).join('')+(tab==='correction'?taperEditor():'')
   if(tab==='color')colorControls()
   if(focused)$('wsFields').querySelector('[data-field="'+focused+'"]:not([type=range])')?.focus({preventScroll:true})
 }
 function fieldInput(e){
   const el=e.target,key=el.dataset.field
   if(el.dataset.taper&&info)return taperChange(el)
   if(!key||!info||el.disabled)return
   let value=el.type==='checkbox'?Number(el.checked):Number(el.value)
   if(el.type==='number'&&(el.value===''||!el.validity.valid))return
   if(!Number.isFinite(value))return
   if(latch!=='field-'+key){sizeAnchor=currentFields();remember(recipe,'field-'+key)}
   if(key==='rotationMode'||key==='dualRotationMode'||Object.hasOwn(info.angleModes,key))(recipe.angles??={})[angleKey(key)]=value
   else if(key==='previewDpi')recipe.previewDpi=value
   else if(key==='BrushSize'||key==='DualSize')applySize(key,value,sizeAnchor)
   else if(key.endsWith('Unit')){
     const before=currentFields(),field=key.slice(0,-4)
     const old=before[key]===2?pxPerMm():1,next=value===2?pxPerMm():1
     if(old!==next&&before[field]!=null){
       const max=field.endsWith('Length')?5000:field==='BrushWaterEdgeRadius'?20:field.endsWith('Blur')?200:10000
       recipe.values[field]=clamp(before[field]*old/next,field.endsWith('Blur')?0:.1,max)
     }
     recipe.values[key]=value
   }else recipe.values[key]=value
   const row=el.closest('.wsParam')
   row.classList.add('adjusted')
   for(const sibling of row.querySelectorAll('input'))if(sibling!==el)sibling.value=value
   if(key==='BrushInterval'||key==='DualInterval'){
     const auto=key==='BrushInterval'?'BrushAutoIntervalType':'DualAutoIntervalType'
     recipe.values[auto]=0
     const input=$('wsFields').querySelector('[data-field="'+auto+'"]')
     if(input)input.value='0'
   }
   if(tab==='color'){colorControls();schedule()}
   else schedule(el.type==='checkbox'||el.tagName==='SELECT')
 }
 function fieldCommit(e){
   const el=e.target
   if(el.type==='number'&&(!el.validity.valid||el.value==='')){
     el.value=recipe.taper?.[el.dataset.taper]?.floor??info?.taper?.[el.dataset.taper]?.floor??(el.dataset.field==='previewDpi'?info?.previewDpi:recipe.values[el.dataset.field])??info?.values[el.dataset.field]??el.dataset.before??el.min
   }
   latch=0
 }
 function curve(){
   if(dynamicSource==='pressure'){
     const base=info?.curves[pressureKey]||{enabled:false,floor:0,points:linear}
     return {...base,...recipe.curves[pressureKey]}
   }
   const source=info?.inputs?.[pressureKey]?.[dynamicSource]
   return {enabled:false,floor:0,points:linear,...source,...recipe.inputs?.[pressureKey]?.[dynamicSource]}
 }
 function updateCurve(change,key=''){
   if(!key||latch!==key)remember(recipe,key)
   if(dynamicSource==='pressure'){
     recipe.curves[pressureKey]={enabled:curve().enabled,...recipe.curves[pressureKey],...change}
   }else{
     const fields=recipe.inputs??={}
     const edits=fields[pressureKey]??={}
     edits[dynamicSource]={enabled:curve().enabled,...edits[dynamicSource],...change}
   }
   curveView();schedule()
 }
 function curveView(){
   if(!active||!info||tab!=='pressure')return
   const fx=curve(),c=$('wsCurve'),g=c.getContext('2d'),w=c.width,h=c.height,pad=18
   const xy=([x,y])=>[pad+x*(w-2*pad),h-pad-y*(h-2*pad)]
   sel=clamp(sel,0,fx.points.length-1)
   const random=dynamicSource==='random',speed=dynamicSource==='velocity'
   const field=$('wsInputSource'),name=field.selectedOptions[0].textContent
   const label=dynamicSource==='tilt'?'影响度':'最小值'
   $('wsFloorLabel').textContent=label
   $('wsFloor').min=fx.min??0
   $('wsFloor').disabled=!fx.enabled
   $('wsVelocity').disabled=!fx.enabled
   $('wsFloor').setAttribute('aria-label',name+label)
   const color=tipColors.find(([key])=>key+'Effector'===pressureKey)
   $('wsHint').textContent=!color?'':!currentFields().BrushChangePatternColor?
     '在颜色变化中开启「每个笔尖改变颜色」后生效。':!currentFields()[color[0]]?
     '在颜色变化中调整'+color[1]+'后生效。':''
   $('wsAxis').textContent=name+'输入'
   $('wsCurve').setAttribute('aria-label','编辑'+name+'曲线，单击添加，拖动调整，方向键微调，Delete 删除')
   $('wsSpeedRow').hidden=!speed
   if(speed){$('wsVelocity').value=fx.speed;$('wsVelocityValue').value=fx.speed}
   $('wsGraph').hidden=random
   const switcher=control('activeFX')
   switcher.dataset.tip=(fx.enabled?'关闭':'启用')+name+'对'+channels[pressureKey]+'的影响'
   switcher.setAttribute('aria-label',switcher.dataset.tip)
   $('wsEffect').value=pressureKey;$('wsFloor').value=fx.floor;$('wsFloorValue').value=fx.floor+'%'
   on(switcher,fx.enabled)
   if(random)return
   control('delPoint').disabled=sel===0||sel===fx.points.length-1
   $('wsPosition').value=fx.points[sel].map(n=>Math.round(n*100)+'%').join('  /  ')
   g.clearRect(0,0,w,h);g.lineWidth=2;g.strokeStyle='#3c3f45'
   for(let n=0;n<=4;n++){
     g.beginPath();g.moveTo(...xy([n/4,0]));g.lineTo(...xy([n/4,1]))
     g.moveTo(...xy([0,n/4]));g.lineTo(...xy([1,n/4]));g.stroke()
   }
   g.strokeStyle='#64696f';g.setLineDash([8,8]);g.beginPath();g.moveTo(...xy([0,0]));g.lineTo(...xy([1,1]));g.stroke();g.setLineDash([])
   g.lineWidth=4;g.strokeStyle=fx.enabled?'#b7d5ff':'#a0a5af';g.beginPath()
   fx.points.forEach((v,i)=>i?g.lineTo(...xy(v)):g.moveTo(...xy(v)));g.stroke()
   fx.points.forEach((v,i)=>{
     g.beginPath();g.arc(...xy(v),i===sel?12:9,0,2*Math.PI);g.fillStyle=i===sel?'#88d5ba':'#25262a';g.fill();g.stroke()
   })
 }
 function movePoint(x,y){
   const pts=dup(curve().points)
   const min=sel?pts[sel-1][0]+.001:0,max=sel<pts.length-1?pts[sel+1][0]-.001:1
   pts[sel]=[sel===0?0:sel===pts.length-1?1:clamp(x,min,max),clamp(y)]
   updateCurve({points:pts,enabled:true},'curve')
 }
 function delPoint(){
   const pts=dup(curve().points)
   if(sel<=0||sel>=pts.length-1)return
   pts.splice(sel--,1);updateCurve({points:pts,enabled:true})
 }
 function setupCurve(){
   const c=$('wsCurve')
   function point(e){
     const r=c.getBoundingClientRect()
     return [clamp(((e.clientX-r.left)/r.width*c.width-18)/(c.width-36)),
       clamp(1-((e.clientY-r.top)/r.height*c.height-18)/(c.height-36))]
   }
   c.onpointerdown=e=>{
     if(!info||e.button!==0)return
     e.preventDefault();c.focus({preventScroll:true});c.setPointerCapture(e.pointerId)
     const [x,y]=point(e),pts=dup(curve().points)
     let nearest=0,dist=Infinity
     pts.forEach(([a,b],i)=>{const d=Math.hypot(a-x,b-y);if(d<dist){nearest=i;dist=d}})
     drag=e.pointerId;latch=0
     if(dist<.065||pts.some(([a])=>Math.abs(a-x)<.002)||pts.length>=16){
       sel=dist<.065?nearest:pts.findIndex(([a])=>Math.abs(a-x)<.002);if(sel<0)sel=nearest
       curveView()
     }else{
       sel=pts.findIndex(([a])=>a>x)
       if(sel<1)return
       pts.splice(sel,0,[x,y]);updateCurve({points:pts,enabled:true},'curve')
     }
   }
   c.onpointermove=e=>{if(drag===e.pointerId)movePoint(...point(e))}
   c.onlostpointercapture=()=>{drag=null;latch=0}
   c.onkeydown=e=>{
     const [x,y]=curve().points[sel],step=e.shiftKey?.1:.01
     if(e.key==='Delete'||e.key==='Backspace')delPoint()
     else if(e.key==='Home'||e.key==='End'){sel=e.key==='Home'?0:curve().points.length-1;curveView()}
     else if(e.key==='PageUp'||e.key==='PageDown'){sel+=e.key==='PageUp'?-1:1;curveView()}
     else if(e.key.startsWith('Arrow'))movePoint(x+({ArrowLeft:-step,ArrowRight:step}[e.key]||0),y+({ArrowUp:step,ArrowDown:-step}[e.key]||0))
     else return
     e.preventDefault();e.stopPropagation()
   }
   c.onkeyup=()=>{latch=0}
 }

 function setTip(data){
   tipData=data;recipe.tip=data?'custom':'source';delete recipe.registered;resetOrder('tipOrder')
   if(recipe.combine==='tips')recipe.combine='groups'
 }
 async function paintTip(data){
   const c=$('wsTipCanvas'),g=c.getContext('2d',{willReadFrequently:true})
   g.clearRect(0,0,c.width,c.height)
   if(!data)return
   const img=new Image();img.src=data;await img.decode()
   if(data===tipData)drawSource(g,img)
 }
 function commitTip(){
   const c=$('wsTipCanvas'),g=c.getContext('2d',{willReadFrequently:true})
   const pixels=g.getImageData(0,0,c.width,c.height).data
   let any=false
   for(let i=3;i<pixels.length&&!any;i+=4)any=!!pixels[i]
   setTip(any?c.toDataURL():'')
   original='';tipMode='alpha';$('wsChannel').value=tipMode
   actions();update()
 }
 function setupTips(){
   const c=$('wsTipCanvas'),g=c.getContext('2d',{willReadFrequently:true})
   function mark(e){
     const r=c.getBoundingClientRect(),x=(e.clientX-r.left)*c.width/r.width,y=(e.clientY-r.top)*c.height/r.height
     const p=e.pointerType==='pen'?clamp(e.pressure,.05,1):1
     const radius=brushDiameter*p*.5
     g.globalCompositeOperation=eraseTip||stroke.erase?'destination-out':'source-over'
     g.lineCap=g.lineJoin='round';g.lineWidth=radius*2;g.strokeStyle=g.fillStyle='#000'
     g.beginPath()
     if(stroke.last){g.moveTo(...stroke.last);g.lineTo(x,y);g.stroke()}
     else{g.arc(x,y,radius,0,Math.PI*2);g.fill()}
     g.globalCompositeOperation='source-over';stroke.last=[x,y]
   }
   c.onpointerdown=e=>{
     if(stroke||![0,5].includes(e.button))return
     e.preventDefault();c.setPointerCapture(e.pointerId);c.focus({preventScroll:true})
     remember();stroke={id:e.pointerId,erase:e.button===5};mark(e)
   }
   c.onpointermove=e=>{
     if(e.pointerId!==stroke?.id)return
     const events=e.getCoalescedEvents?.()
     for(const pt of events?.length?events:[e])mark(pt)
   }
   const end=e=>{if(stroke?.id===e.pointerId){stroke=null;commitTip()}}
   for(const kind of ['pointerup','lostpointercapture','pointercancel'])c.addEventListener(kind,end)
   c.onkeydown=e=>{
     if(e.key!=='Enter'&&e.key!==' ')return
     e.preventDefault();const r=c.getBoundingClientRect()
     remember();stroke={};mark({clientX:r.left+r.width/2,clientY:r.top+r.height/2});stroke=null;commitTip()
   }
 }
 async function fromFile(file){
   if(/\.abr$/i.test(file.name))return importSut(file,'tip')
   if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>16*1024*1024)
     throw Error('请使用 16 MiB 以内的 PNG、JPEG 或 WebP 图片')
   const bitmap=await createImageBitmap(file)
   try{await fromBitmap(bitmap,false)}finally{bitmap.close()}
 }
 async function fromBitmap(bitmap,fromPad){
   if(!bitmap.width||!bitmap.height||bitmap.width*bitmap.height>32_000_000)throw Error('图片为空或过大，请先裁剪笔尖')
   // Keep image bounds through PNG and ABR. The square pad is a view, not the sampled tip.
   const source=document.createElement('canvas'),s=Math.min(1,1024/Math.max(bitmap.width,bitmap.height))
   source.width=Math.max(1,Math.round(bitmap.width*s));source.height=Math.max(1,Math.round(bitmap.height*s))
   const g=source.getContext('2d',{willReadFrequently:true})
   g.imageSmoothingQuality='high';g.drawImage(bitmap,0,0,source.width,source.height)
   const region=g.getImageData(0,0,source.width,source.height)
   let alpha=false
   for(let i=3;i<region.data.length;i+=4)if(region.data[i]<240){alpha=true;break}
   remember();original=source.toDataURL();side='tip'
   await processOriginal(fromPad||alpha?'alpha':'dark',false)
 }
 async function tipSurface(data){
   const img=new Image();img.src=data;await img.decode()
   const c=document.createElement('canvas')
   c.width=img.naturalWidth;c.height=img.naturalHeight
   const g=c.getContext('2d',{willReadFrequently:true})
   g.drawImage(img,0,0)
   return {c,g}
 }
 async function trimTip(){
   const data=tipData,{c,g}=await tipSurface(data)
   if(!active||data!==tipData)return
   const {width:w,height:h}=c,pixels=g.getImageData(0,0,w,h).data
   let left=w,right=-1,top=h,bottom=-1
   for(let y=0,i=3;y<h;y++)for(let x=0;x<w;x++,i+=4){
     if(!pixels[i])continue
     left=Math.min(x,left);right=Math.max(x,right);top=Math.min(y,top);bottom=y
   }
   if(right<left||left===0&&top===0&&right===w-1&&bottom===h-1)return
   const out=document.createElement('canvas')
   out.width=right-left+1;out.height=bottom-top+1
   out.getContext('2d').drawImage(c,-left,-top)
   remember();original='';tipMode='alpha';$('wsChannel').value=tipMode
   setTip(out.toDataURL());await paintTip(tipData);refresh()
 }
 async function processOriginal(mode,keep=true){
   if(!original&&!tipData){$('wsChannel').value=tipMode='alpha';return}
   if(keep)remember()
   const data=original=original||tipData
   $('wsChannel').value=tipMode=mode
   const {c,g}=await tipSurface(data)
   if(!active||original!==data||tipMode!==mode)return
   const image=g.getImageData(0,0,c.width,c.height),d=image.data
   let max=0
   for(let i=0;i<d.length;i+=4){
     const gray=(.2126*d[i]+.7152*d[i+1]+.0722*d[i+2])/255
     d[i+3]*=tipMode==='alpha'?1:tipMode==='dark'?1-gray:gray
     max=Math.max(max,d[i+3]);d[i]=d[i+1]=d[i+2]=0
   }
   g.putImageData(image,0,0)
   setTip(max?c.toDataURL():'');await paintTip(tipData);actions();await update()
   if(!max)throw Error('当前提取结果为空，请切换提取方式')
 }
 function sampleList(){
   const list=$('wsSamples')
   list.hidden=!sampleBook||sampleBook.items.length<2
   list.replaceChildren()
   if(list.hidden)return
   for(const {name,index} of sampleBook.items)list.add(new Option(name,String(index)))
   list.value=String(sampleBook.selected)
 }
 async function applySample(book,index){
   const {recipe:fields,png}=await api('workshop_sample',{key:book.key,index})
   if(!active)return
   remember()
   book={...book,selected:index}
   if(book.tipOnly){
     if(!png)throw Error('该预设没有采样图像笔尖')
     sampleBook=book;sampleList()
     original='';tipMode='alpha';$('wsChannel').value='alpha'
     side='tip';setTip(png);await paintTip(tipData);refresh()
   }else{
     await restoreState({recipe:fields,tipData:png,sampleBook:book})
   }
   notify('已载入 '+fields.name+(book.skipped?' · 已跳过 '+book.skipped+' 项':'')+' · ABR 基础参数','good')
 }
 function drawSource(g,img){
   const c=g.canvas,f=Math.min(c.width/img.width,c.height/img.height)
   const w=img.width*f,h=img.height*f
   g.imageSmoothingQuality='high';g.drawImage(img,(c.width-w)/2,(c.height-h)/2,w,h)
 }
 async function upload(file){
   const response=await fetch('workshop-import',{method:'POST',headers:{'X-Brush':'1','Content-Type':'application/octet-stream'},body:file})
   const result=await response.json()
   if(!response.ok)throw Error(result.error||'未能载入笔刷')
   return result
 }
 async function importPair(files){
   if(loading||!active)return
   if(files.length!==2||files.some(f=>!f.size||f.size>160*1024*1024||!/\.sut$/i.test(f.name)))
     throw Error('杂交时请同时选择两支 .sut 笔刷')
   loading=true;actions();notify('正在载入两支笔刷')
   try{
     // Decode in sequence to limit peak memory. Commit one undo entry
     // only after both sources and their combined settings are valid.
     const pair=[]
     for(const file of files){
       const item=await upload(file)
       if(!item.id)throw Error('杂交需要两个单独的 .sut 文件')
       pair.push(item)
     }
     const [a,b]=pair
     const next={...clean(),base:a.id,partner:b.id,groups:['tip','texture'],
       name:(a.name.slice(0,45)+' × '+b.name.slice(0,45)).trim()}
     await api('workshop_preview',{recipe:next})
     if(!active)return
     for(const source of pair)imported.set(source.id,source.name)
     remember()
     await restoreState({recipe:next})
     notify('已载入两支笔刷','good')
   }finally{loading=false;actions()}
 }
 async function importSut(file,key){
   const maxMiB=/\.abr$/i.test(file.name)?64:160
   if(!/\.(sutg?|abr)$/i.test(file.name)||!file.size||file.size>maxMiB*1024*1024)
     throw Error('请选择 .sut 或 .sutg（最大 160 MiB），或 .abr（最大 64 MiB）')
   if(/\.abr$/i.test(file.name)&&!['base','tip'].includes(key))
     throw Error('请将 ABR 载入 A，或通过 CSP 导出 .sut 用于杂交')
   if(loading)return
   loading=true;actions();notify('正在载入 '+file.name)
   try{
     const result=await upload(file)
     if(!active)return
     if(result.samples){
       abrKey=result.key
       const tipOnly=key==='tip'
       const items=result.samples.map((s,index)=>({...s,index})).filter(s=>!tipOnly||s.hasTip)
       if(!items.length)throw Error('这个 ABR 只有圆形预设，没有采样笔尖')
       if(!tipOnly&&key!=='base')throw Error('请将 ABR 载入 A')
       await applySample({key:result.key,items,tipOnly,skipped:result.skipped},items[0].index)
       return
     }
     if(key==='tip')throw Error('请选择带有采样笔尖的 ABR')
     if(result.brushes){
       if(key==='registered')throw Error('接回笔尖时请选择单个 .sut')
       for(const item of result.brushes)imported.set(item.id,item.name)
       selectDonor(key,result.brushes[0].id)
       const skipped=result.skipped?' · 已跳过 '+result.skipped+' 个非笔刷工具':''
       notify('已载入 '+result.brushes.length+' 支笔刷'+skipped,'good')
       return
     }
     imported.set(result.id,result.name)
     if(key==='registered'){
       if(!result.tips)throw Error('请选择含图像笔尖的 .sut 文件')
       remember();recipe.tip='source';recipe.registered=result.id;resetOrder('tipOrder')
       if(recipe.combine==='tips')recipe.combine='groups'
       side='tip';refresh(true);notify('已接回 '+result.name+' 的笔尖','good')
     }else{
       selectDonor(key,result.id)
       notify('已载入 '+result.name,'good')
     }
   }finally{loading=false;actions()}
 }
 async function restoreState(state){
   selectedTip.tipOrder=selectedTip.dualTipOrder=0
   recipe=dup(state.recipe);tipData=state.tipData||'';original=state.original||''
   sampleBook=state.sampleBook?.key===abrKey?state.sampleBook:null;sampleList()
   tipMode=state.tipMode||'alpha';$('wsChannel').value=tipMode
   currentVersion=state.currentVersion||'';dirty=!currentVersion
   $('wsVersions').value=currentVersion
   side=recipe.tip==='custom'||recipe.registered?'tip':'hybrid'
   latch=0;feedback='';feedbackKind=''
   await paintTip(tipData);refresh(true)
 }
 async function openVersion(id){
   if(loading)return
   loading=true;actions()
   try{
     const result=await api('workshop_open',{id})
     remember()
     for(const [k,n] of [['base','baseName'],['partner','partnerName']])
       if(result.recipe[k]?.startsWith('sut-'))imported.set(result.recipe[k],result[n])
     await restoreState({recipe:result.recipe,tipData:result.png,currentVersion:id})
     notify('已打开 '+recipe.name,'good')
   }finally{loading=false;actions()}
 }
 function selectedMembers(){
   return [...$('wsMembers').querySelectorAll('input:checked')].map(el=>el.value)
 }
 function countMembers(){
   const count=selectedMembers().length
   const hint=count>128?'每组最多 128 支':!count?'请勾选笔刷':!$('wsGroupName').value.trim()?'请填入组名':'CSP · .sutg'
   $('wsGroupHint').textContent=hint
   $('wsGroupCount').textContent=count+' 支'
   control('sutg').disabled=loading||!count||count>128||!$('wsGroupName').value.trim()
 }
 function groupPicker(){
   $('wsGroupName').value=(recipe.name.trim()+' 工具组').slice(0,96)
   const current={id:'current',name:recipe.name,date:'当前配方',ready:recipe.tip!=='custom'&&!!recipe.name.trim()}
   const rows=[current,...projects.filter(p=>p.id!==currentVersion)]
   $('wsMembers').innerHTML=rows.map(p=>`<label class="wsMember" data-tip="${esc(p.ready===false?'先在 CSP 注册笔尖并接回 .sut':p.name)}">
     <input type="checkbox" value="${esc(p.id)}" aria-label="${esc(p.name+' '+p.date)}"
       ${p.ready===false?'disabled':p.id==='current'?'checked':''}>
     <span>${esc(p.name)}</span><small>${esc(p.ready===false?'待接回':p.date)}</small>
   </label>`).join('')
   countMembers()
   $('wsGroup').showPopover();$('wsGroupName').focus();$('wsGroupName').select()
 }
 async function fileAction(type){
   if(loading||!active)return
   if(!recipe.name.trim()){$('wsName').focus();throw Error('请输入笔刷名称')}
   loading=true;actions()
   const data=dup(recipe),png=data.tip==='custom'?tipData:undefined
   try{
     if(type==='save'){
       const result=await api('workshop_save',{recipe:data,png})
       projects=result.projects
       if(JSON.stringify(recipe)===JSON.stringify(data)&&png===(recipe.tip==='custom'?tipData:undefined)){
         currentVersion=result.id;dirty=false
       }
       versions();sources();notify('版本已保存 · '+result.name,'good')
     }else{
       const format=type==='sutg'?'sutg':type==='png'?'png':data.tip==='custom'?'abr':'sut'
       const extra=type==='sutg'?{groupName:$('wsGroupName').value,selected:selectedMembers()}:{}
       const result=await api('workshop_export',{recipe:data,png,format,...extra})
       if(type==='sutg')$('wsGroup').hidePopover()
       prepared=true;notify('已导出 '+result.file,'good')
       control('reveal').dataset.detail=result.folder
       try{await api('workshop_reveal')}catch{toast('文件已保存到 '+result.folder)}
     }
   }finally{loading=false;actions()}
 }
 function chooseGene(key,fromB){
   if(fromB&&!recipe.partner)return
   const selected=new Set(recipe.groups)
   if(fromB)selected.add(key);else selected.delete(key)
   recipe.groups=[...selected]
   if(key==='tip'){recipe.tip='source';delete recipe.registered;resetOrder('tipOrder')}
   if(key==='texture')clearPaper()
   if(key==='dual')clearDualMaterials()
 }
 function preset(id){
   const v=recipe.values
   Object.assign(v,{BrushUseSpray:0,BrushRibbon:0,BrushContinuousPlot:0,BrushAutoIntervalType:0})
   const modes=recipe.angles??={}
   if(id==='pen'){v.BrushInterval=7;modes.BrushRotationEffector=0}
   if(id==='stamp'){v.BrushInterval=116;modes.BrushRotationEffector=0}
   if(id==='follow'){v.BrushInterval=36;modes.BrushRotationEffector=64}
   if(id==='scatter'){
     Object.assign(v,{BrushInterval:65,BrushUseSpray:1,BrushSpraySize:8,BrushSprayDensity:7,BrushSprayBias:0,BrushRotationRandomInSpray:100})
     if((info?.values.BrushSize||0)<24){v.BrushSize=68;v.BrushSizeUnit=0}
     modes.BrushRotationEffectorInSpray=128
   }
 }
 async function compareVariants(){
   if(!recipe.partner||loading)return
   const base=dup(recipe),signature=JSON.stringify(base),png=tipData
   const popup=$('wsCompare'),list=$('wsVariants')
   const {variants}=await api('workshop_variations',{recipe:base})
   if(!active||JSON.stringify(recipe)!==signature)return
   const round=++generation
   comparisons=[]
   list.replaceChildren()
   const frag=document.createDocumentFragment()
   for(const [i,choice] of variants.entries()){
     const data={...base,groups:choice.groups}
     const label=choice.changed.map(k=>groups.find(g=>g[0]===k)[1]+' · '+(data.groups.includes(k)?'B':'A')).join('，')
     const row=document.createElement('div')
     row.className='wsVariant'
     row.innerHTML=`<div class="wsVariantHead"><b>${String(i+1).padStart(2,'0')}</b><span>${esc(label)}</span></div>
       <button type="button" aria-label="应用组合 ${i+1} · ${esc(label)}" data-act="ws-pick-${i}" data-tip="${esc(label)}" disabled>
        <canvas aria-hidden="true"></canvas>${icon('check')}
       </button>`
     frag.append(row)
     comparisons.push({row,data,signature,png})
   }
   list.append(frag)
   if(!popup.matches(':popover-open'))popup.showPopover()
   if(variants.length%2){
     const ref=document.createElement('div')
     ref.className='wsVariant'
     ref.innerHTML='<div class="wsVariantHead"><span>当前配方</span></div><canvas id="wsBaseline" aria-label="当前配方的笔触"></canvas>'
     list.prepend(ref);pad.workshopStrip($('wsBaseline'))
   }
   list.setAttribute('aria-busy','true')
   try{
     for(const option of comparisons){
       if(round!==generation||!popup.matches(':popover-open'))return
       const result=await api('workshop_preview',{recipe:option.data})
       if(round!==generation||!popup.matches(':popover-open'))return
       await pad.workshopChoice(option.row.querySelector('canvas'),result,png)
       option.row.querySelector('button').disabled=false
     }
     if(round===generation&&popup.matches(':popover-open'))list.querySelector('button')?.focus({preventScroll:true})
   }catch(e){if(round===generation)popup.hidePopover();throw e}
   finally{if(round===generation)list.removeAttribute('aria-busy')}
 }
 function pickVariant(index){
   const choice=comparisons[index]
   if(!choice)return
   $('wsCompare').hidePopover()
   if(JSON.stringify(recipe)!==choice.signature||tipData!==choice.png)throw Error('配方已变化，请重新生成组合')
   remember()
   recipe.groups=choice.data.groups
   refresh()
   control('compare')?.focus({preventScroll:true})
 }
 async function act(id){
   if(id==='compare'||id==='compareAgain')return compareVariants()
   if(id==='dismissCompare')return $('wsCompare').hidePopover()
   if(id.startsWith('pick-'))return pickVariant(Number(id.slice(5)))
   if(id==='shuffle'){
     const stamp=JSON.stringify(recipe)
     const {variants}=await api('workshop_variations',{recipe})
     if(stamp!==JSON.stringify(recipe)||!active)return
     remember();recipe.groups=variants[0].groups;refresh();return
   }
   if(id==='maker-library')return openLibrary(0)
   if(id.startsWith('library-'))return openLibrary(Number(id.slice(8)))
   if(id.startsWith('lib-'))return libraryAction(id.slice(4))
   if(id.startsWith('asset-'))return stepTip(orderKey(),Number(id.slice(6)))
   if(id.startsWith('seq-'))return editSequence(id.slice(4))
   if(id==='editTip')id='tip'
   if(id==='applyDual')id='dual'
   if(id==='close')return close()
   if(id==='origins'||id==='properties'){
     panel.dataset.drawer=panel.dataset.drawer===id?'':id;actions();drawStrip();return
   }
   if(id.startsWith('color-fx-')){
     const field=id.slice(9)
     pressureKey=field+'Effector';latch=0;sel=0
     dynamicSource=colorInputs(pressureKey)[0]?.value||'pressure'
     $('wsInputSource').value=dynamicSource
     tab='pressure';inspector();$('wsSettings').scrollTop=0
     $('wsInputSource').focus({preventScroll:true});return
   }
   if(id.startsWith('tab-')){
     tab=id.slice(4);inspector();$('wsSettings').scrollTop=0;return
   }
   if(id==='group')return groupPicker()
   if(id==='dismissGroup')return $('wsGroup').hidePopover()
   if(id==='sutg'){
     control('sutg').disabled=true
     try{await fileAction('sutg')}catch(err){$('wsGroupHint').textContent=err.message;control('sutg').disabled=false}
     return
   }
   if(id==='save'||id==='export'||id==='png')return fileAction(id)
   if(id==='reveal')return api('workshop_reveal')
   if(id==='undo'||id==='redo'){
     const from=id==='undo'?undo:redo,to=id==='undo'?redo:undo
     if(!from.length)return
     to.push(snapshot());return restoreState(from.pop())
   }
   if(id==='new'){remember();return restoreState({recipe:clean()})}
   if(id==='hybrid'||id==='tip'){
     side=id;if(innerWidth<1030&&id==='tip')panel.dataset.drawer='origins'
     actions();return
   }
   if(id==='draw'||id==='erase'){eraseTip=id==='erase';actions();return}
   if(id.startsWith('import-')||id==='link'){
     pendingImport=id==='link'?'registered':id.slice(7)
     $('wsInput').multiple=id!=='link'
     $('wsInput').accept=id==='link'?'.sut':pendingImport==='base'?'.sut,.sutg,.abr':'.sut,.sutg'
     $('wsInput').click();return
   }
   if(id==='image'){$('wsBitmap').click();return}
   if(id==='capture')return fromBitmap(pad.workshopCapture(),true)
   if(id==='trim')return trimTip()
   if(id==='activeFX')return updateCurve({enabled:!curve().enabled})
   if(id==='delPoint')return delPoint()
   if(id.startsWith('curve')){
     const pts={curveLine:linear,curveSoft:[[0,0],[.18,.5],[.45,.82],[1,1]],
      curveFirm:[[0,0],[.48,.16],[.8,.55],[1,1]],curveS:[[0,0],[.22,.08],[.5,.5],[.78,.92],[1,1]]}
     sel=0;return updateCurve({points:pts[id],enabled:true})
   }
   if(id==='tips'){
     if(recipe.registered||recipe.tip!=='source')throw Error('合并笔尖使用 A 和 B 的图像笔尖，请先还原来源笔尖')
     await api('workshop_preview',{recipe:{...recipe,combine:'tips',tipOrder:undefined,dualTipOrder:undefined}})
   }
   remember()
   let rebuild=false
   if(['swap','initial','groups','tips','dual','restore'].includes(id))resetOrder()
   if(id.startsWith('a-')||id.startsWith('b-')){
     chooseGene(id.slice(2),id.startsWith('b-'))
   }else if(id.startsWith('lock-')){
     const k=id.slice(5)
     recipe.locks=recipe.locks.includes(k)?recipe.locks.filter(x=>x!==k):[...recipe.locks,k]
   }else if(id==='swap'){
     ;[recipe.base,recipe.partner]=[recipe.partner,recipe.base]
     recipe.initial=false;rebuild=true
   }else if(id==='initial'){
     recipe.initial=!recipe.initial
     recipe.values={};recipe.curves={};recipe.inputs={};delete recipe.angles;delete recipe.taper
   }else if(['groups','dual','tips'].includes(id)){
     recipe.combine=id
     // A+B and A×B both start from A's primary tip, independent of the
     // last B-tip substitution chosen in the group editor.
     if(id!=='groups')recipe.groups=recipe.groups.filter(k=>k!=='tip'&&k!=='dual')
     if(id==='dual'){clearDualMaterials();delete recipe.values.UseDualBrush;tab='dual'}
     if(id==='tips')tab='stroke'

   }else if(id==='restore'){
     Object.assign(recipe,{groups:[],combine:'groups',values:{},curves:{},inputs:{},initial:false,noTexture:false,tip:'source'})
     delete recipe.angles;delete recipe.registered;delete recipe.taper
     clearPaper();clearDualMaterials()
   }else if(id==='resetSection'){
     if(tab==='pressure'){
       if(dynamicSource==='pressure')delete recipe.curves[pressureKey]
       else if(recipe.inputs?.[pressureKey])delete recipe.inputs[pressureKey][dynamicSource]
     }
     else if(info){
       for(const spec of controls(tab,info))if(Array.isArray(spec))delete recipe.values[spec[0]]
       if(tab==='shape'){
         resetAngles('Brush');delete recipe.previewDpi
         if(recipe.registered){delete recipe.registered;resetOrder('tipOrder')}
       }
       if(tab==='dual'){resetAngles('Dual');clearDualMaterials()}
       if(tab==='correction')delete recipe.taper
       if(tab==='texture')clearPaper()
     }
   }else if(id==='texture')recipe.noTexture=!recipe.noTexture
   else if(id==='dualTexture')recipe.noDualTexture=!recipe.noDualTexture
   else if(id==='round'||id==='sourceTip'||id==='useTip'){
     recipe.tip=id==='round'?'round':id==='sourceTip'?'source':'custom';delete recipe.registered;resetOrder('tipOrder')
     if(recipe.tip!=='source'&&recipe.combine==='tips')recipe.combine='groups'
   }else if(id==='clear'){
     setTip('');original='';await paintTip('')
   }else if(['pen','stamp','follow','scatter'].includes(id))preset(id)
   refresh(rebuild)
   if(id.startsWith('a-')||id.startsWith('b-')||id.startsWith('lock-'))control(id)?.focus({preventScroll:true})
 }
 function shortcut(e){
   if(!active)return false
   const ctrl=e.ctrlKey||e.metaKey,k=e.key.toLowerCase()
   const inside=e.target.closest('.wsPane')
   if(panel.querySelector('.wsPane:popover-open'))return true
   if(ctrl&&k==='s'){e.preventDefault();if(!e.repeat)act('save').catch(error);return true}
   if(k==='escape'&&panel.dataset.drawer){e.preventDefault();panel.dataset.drawer='';actions();return true}
   if(!inside)return false
   if(k==='escape'){e.preventDefault();close();return true}
   if(e.target.matches('input[type=text],input[type=search],input[type=number]'))return true
   if(ctrl&&['z','y'].includes(k)){
     e.preventDefault();act(k==='y'||e.shiftKey?'redo':'undo').catch(error);return true
   }
   return true
 }
 function close(){
   if(!active||loading)return
   panel.querySelector('.wsPane:popover-open')?.hidePopover()
   active=false;++serial;clearTimeout(waiting);panel.dataset.drawer=''
   cancelAnimationFrame(pendingFrame);pendingFrame=0
   $('wsSources').replaceChildren()
   pad.leaveWorkshop()
 }
 async function open(){
   if(active)return
   if(!$('wsBar'))build()
   const lib=library(),index=new Map(lib.nodes.map(n=>[n.id,n]))
   options=lib.nodes.filter(n=>n.kind==='brush'&&!n.hidden&&![ 'eraser','pixel'].includes(n.toolType)).map(n=>{
     const group=index.get(n.parent)?.name||''
     return {name:n.name,id:n.id,group,search:[n.name,group,...(n.refs||[]).flat()].join(' ').toLowerCase()}
   })
   const available=new Set(options.map(n=>n.id))
   const chosen=lib.selected.filter(id=>available.has(id))
   const base=available.has(lib.current)?lib.current:chosen[0]||'round'
   const partner=chosen.find(id=>id!==base)||''
   if(!recipe||(!dirty&&(recipe.base!==base||partner&&recipe.partner!==partner))){
     if(recipe)undo.push(snapshot())
     recipe=clean();recipe.base=base;recipe.partner=partner
     if(base!=='round')recipe.name=(donorName(base)+' 副本').slice(0,96)
     if(partner)recipe.groups=['tip','texture']
     tipData='';original='';currentVersion='';redo=[];info=null;side='hybrid';tab='shape';await paintTip('')
     sampleBook=null;sampleList()
   }
   active=true;filter='';$('wsSearch').value='';$('wsName').value=recipe.name
   panel.dataset.drawer='';feedback='';feedbackKind=''
   pad.enterWorkshop(sizeFromPad,colorChanged);sources();genes();actions();notify();versions()
   $('wsName').focus({preventScroll:true});$('wsName').select()
   await Promise.all([update(),api('workshop_list').then(r=>{projects=r.projects;versions();sources()}).catch(error)])
 }
 return {get active(){return active},open,close,shortcut}
}
