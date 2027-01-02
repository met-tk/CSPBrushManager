/* Brush workshop, mounted only when requested. UI controls are icon-only. */
const $=id=>document.getElementById(id)
const t=(key,vars)=>window.I18N?window.I18N.t(key,vars):key
const localeTag=()=>window.I18N?.localeTag?.()||'zh-CN'
const clamp=(n,min=0,max=1)=>Math.min(max,Math.max(min,n))
const maxTips=256
const groups=[
 ['tip','ws.group.tip','stamp'],['pressure','ws.group.pressure','dynamics'],['stroke','ws.group.stroke','contour'],
 ['size','ws.group.size','pressSize'],['ink','ws.group.ink','bucket'],['texture','ws.group.texture','net'],
 ['mix','ws.group.mix','blend'],['spray','ws.group.spray','spray'],['color','ws.group.color','wsColor'],
 ['correction','ws.group.correction','nodePath'],['dual','ws.group.dual','wsDual']
]
const channels={BrushSizeEffector:'ws.channel.BrushSizeEffector',BrushOpacityEffector:'ws.channel.BrushOpacityEffector',
 BrushFlowEffector:'ws.channel.BrushFlowEffector',BrushThicknessEffector:'ws.channel.BrushThicknessEffector',
 BrushIntervalEffector:'ws.channel.BrushIntervalEffector',TextureDensityEffector:'ws.channel.TextureDensityEffector',
 BrushSpraySizeEffector:'ws.channel.BrushSpraySizeEffector',BrushSprayDensityEffector:'ws.channel.BrushSprayDensityEffector',
 BrushMixColorEffector:'ws.channel.BrushMixColorEffector',BrushHueChangeEffector:'ws.channel.BrushHueChangeEffector',
 BrushSaturationChangeEffector:'ws.channel.BrushSaturationChangeEffector',BrushValueChangeEffector:'ws.channel.BrushValueChangeEffector',
 BrushSubColorEffector:'ws.channel.BrushSubColorEffector',BrushMixAlphaEffector:'ws.channel.BrushMixAlphaEffector',
 BrushBlurEffector:'ws.channel.BrushBlurEffector',DualSizeEffector:'ws.channel.DualSizeEffector',
 DualFlowEffector:'ws.channel.DualFlowEffector',DualThicknessEffector:'ws.channel.DualThicknessEffector',
 DualIntervalEffector:'ws.channel.DualIntervalEffector',DualTextureDensityEffector:'ws.channel.DualTextureDensityEffector',
 DualSpraySizeEffector:'ws.channel.DualSpraySizeEffector',DualSprayDensityEffector:'ws.channel.DualSprayDensityEffector'}
const order=['ws.order.0','ws.order.1','ws.order.2','ws.order.3','ws.order.4','ws.order.5']
const interval=['ws.interval.0','ws.interval.1','ws.interval.2','ws.interval.3']
const flips=['ws.flip.0','ws.flip.1','ws.flip.2','ws.flip.3']
const units={0:'ws.unit.0',2:'ws.unit.2'}
const angles={0:'ws.angle.0',16:'ws.angle.16',32:'ws.angle.32',64:'ws.angle.64',128:'ws.angle.128',
 144:'ws.angle.144',160:'ws.angle.160',192:'ws.angle.192'}
const particleAngles={0:'ws.particleAngle.0',64:'ws.particleAngle.64',128:'ws.particleAngle.128',192:'ws.particleAngle.192',
 256:'ws.particleAngle.256',384:'ws.particleAngle.384',512:'ws.particleAngle.512',640:'ws.particleAngle.640'}
const textureModes={0:'ws.textureMode.0',1:'ws.textureMode.1',2:'ws.textureMode.2',3:'ws.textureMode.3',
 4:'ws.textureMode.4',5:'ws.textureMode.5',6:'ws.textureMode.6',7:'ws.textureMode.7',8:'ws.textureMode.8',9:'ws.textureMode.9'}
const inkModes={0:'ws.inkMode.0',1:'ws.inkMode.1',2:'ws.inkMode.2',3:'ws.inkMode.3',4:'ws.inkMode.4',5:'ws.inkMode.5',
 6:'ws.inkMode.6',7:'ws.inkMode.7',8:'ws.inkMode.8',9:'ws.inkMode.9',10:'ws.inkMode.10',11:'ws.inkMode.11',
 12:'ws.inkMode.12',13:'ws.inkMode.13',14:'ws.inkMode.14',15:'ws.inkMode.15',16:'ws.inkMode.16',17:'ws.inkMode.17',
 18:'ws.inkMode.18',19:'ws.inkMode.19',20:'ws.inkMode.20',21:'ws.inkMode.21',22:'ws.inkMode.22',23:'ws.inkMode.23',
 24:'ws.inkMode.24',25:'ws.inkMode.25',26:'ws.inkMode.26',27:'ws.inkMode.27',29:'ws.inkMode.29',31:'ws.inkMode.31',
 32:'ws.inkMode.32',33:'ws.inkMode.33',34:'ws.inkMode.34'}
const dualModes=['ws.dualMode.0','ws.dualMode.1','ws.dualMode.2','ws.dualMode.3','ws.dualMode.4','ws.dualMode.5',
 'ws.dualMode.6','ws.dualMode.7','ws.dualMode.8','ws.dualMode.9','ws.dualMode.10','ws.dualMode.11','ws.dualMode.12']
const antiAliasModes=['ws.antiAlias.0','ws.antiAlias.1','ws.antiAlias.2','ws.antiAlias.3']
const waterColorModes=['ws.waterColor.0','ws.waterColor.1','ws.waterColor.2']
const blurLinkModes=['ws.blurLink.0','ws.blurLink.1']
const colorTargetModes=['ws.colorTarget.0','ws.colorTarget.1','ws.colorTarget.2']
const flickerSpeedModes=['ws.flickerSpeed.0','ws.flickerSpeed.1']
const inOutModes=['ws.inOutMode.0','ws.inOutMode.1','ws.inOutMode.2']
const taperLabels={size:'ws.taper.size',flow:'ws.taper.flow',spacing:'ws.taper.spacing',thickness:'ws.taper.thickness',
 spraySize:'ws.taper.spraySize',sprayDensity:'ws.taper.sprayDensity',texture:'ws.taper.texture',mixAmount:'ws.taper.mixAmount',
 mixDensity:'ws.taper.mixDensity',mixBlur:'ws.taper.mixBlur',hue:'ws.taper.hue',saturation:'ws.taper.saturation',
 value:'ws.taper.value',subColor:'ws.taper.subColor'}
const unitLabel=(v,key)=>v[key+'Unit']===2?'mm':'px'
function angleRows(p,spray){
 const mode=p==='Brush'?'rotationMode':'dualRotationMode'
 const tip=[[p+'Rotation',spray?'ws.control.sprayAngle':'ws.control.angle',-360,360,.1,'°'],
  [spray?p+'RotationEffector':mode,spray?'ws.control.sprayDirection':'ws.control.direction',angles],
  [p+'RotationRandomScale',spray?'ws.control.sprayRandomScale':'ws.control.randomScale',0,100,1,'%']]
 return spray?[...tip,[p+'RotationInSpray','ws.control.particleAngle',-360,360,.1,'°'],
  [mode,'ws.control.particleDirection',particleAngles],[p+'RotationRandomInSpray','ws.control.particleRandomScale',0,100,1,'%']]:tip
}
function sprayRows(v,p){
 return [[p+'UseSpray','ws.control.useSpray'],[p+'SpraySize','ws.control.spraySize',.1,10000,.1,unitLabel(v,p+'SpraySize'),100],
  [p+'SpraySizeUnit','ws.control.spraySizeUnit',units],[p+'SpraySizeSyncBrushSize','ws.control.spraySizeSync'],
  [p+'SprayDensity','ws.control.sprayDensity',1,100,1,''],[p+'SprayBias','ws.control.sprayBias',-100,100,1,'']]
}
function textureRows(p){
 return [[p+'Density','ws.control.textureDensity',0,100,1,'%'],[p==='Texture'?'TextureScale2':p+'Scale','ws.control.textureScale',1,10000,.1,'%',400],
  [p+'Rotate','ws.control.textureRotate',-360,360,.1,'°'],[p+'Brightness','ws.control.textureBrightness',-100,100,1,''],
  [p+'Contrast','ws.control.textureContrast',-100,100,1,''],[p+'ReverseDensity','ws.control.textureReverse'],[p+'StressDensity','ws.control.textureStress'],
  [p+'ForPlot','ws.control.textureForPlot'],[p+'CompositeMode','ws.control.compositeMode',textureModes]]
}
function endRows(v,key){
 const prefix='Brush'+key
 if(key==='In'&&v.BrushInOutType===2)return []
 return [['BrushUse'+key,'ws.control.BrushUse'+key],...(v.BrushInOutType===1?
  [[prefix+'Ratio','ws.control.'+prefix+'Ratio',.1,100,.1,'%']]:
  [[prefix+'Length','ws.control.'+prefix+'Length',.1,5000,.1,unitLabel(v,prefix+'Length'),250],
   [prefix+'LengthUnit','ws.control.'+prefix+'LengthUnit',units]])]
}
const tabs=[
 ['shape','brush','ws.tab.shape'],['stroke','contour','ws.tab.stroke'],['pressure','dynamics','ws.tab.pressure'],
 ['mix','blend','ws.tab.mix'],['texture','net','ws.tab.texture'],['color','wsColor','ws.tab.color'],
 ['dual','wsDual','ws.tab.dual'],['correction','nodePath','ws.tab.correction']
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
  ['BrushSize','ws.control.BrushSize',.1,10000,.1,px,px==='px'?300:30],['BrushSizeUnit','ws.control.BrushSizeUnit',units],
  ...(Object.keys(v).some(k=>k.endsWith('Unit')&&v[k]===2)?[['previewDpi','ws.control.previewDpi',1,2400,1,'dpi',1200]]:[]),
  ['Opacity','ws.control.Opacity',0,100,1,'%'],['CompositeMode','ws.control.compositeMode',inkModes],['BrushFlow','ws.control.BrushFlow',0,100,1,'%'],
  ['AntiAlias','ws.control.AntiAlias',antiAliasModes],['BrushAtLeast1Pixel','ws.control.BrushAtLeast1Pixel'],
  ['BrushSizeSyncViewScale','ws.control.BrushSizeSyncViewScale'],
  'ws.heading.tipShape',['BrushHardness','ws.control.hardness',1,100,1,'%'],['BrushThickness','ws.control.thickness',1,1000,1,'%',200],
  ['BrushVerticalThicknes','ws.control.verticalThickness'],
  ...angleRows('Brush',spray),
  ['BrushPatternReverseHorizontal','ws.control.flipH',flips],['BrushPatternReverseVertical','ws.control.flipV',flips]]
 case 'stroke':return [
  ['BrushAutoIntervalType','ws.control.interval',interval],['BrushInterval','ws.control.fixedInterval',.1,2000,.1,'%',250],
  ['BrushPatternOrderType2','ws.control.repeatOrder',order],['BrushAdjustFlowByInterval','ws.control.adjustFlowByInterval'],
  ['BrushRibbon','ws.control.ribbon'],['BrushContinuousPlot','ws.control.continuousPlot'],['BrushBlendPatternByDarken','ws.control.blendPatternByDarken'],
  ['BrushAdjustVelocity','ws.control.BrushAdjustVelocity'],
  'ws.heading.sprayEffect',...sprayRows(v,'Brush')]
 case 'mix':return [['BrushUseWaterColor2','ws.control.BrushUseWaterColor2'],['BrushWaterColor','ws.control.BrushWaterColor',waterColorModes],
  ['BrushMixColor','ws.control.BrushMixColor',0,100,1,'%'],['BrushMixAlpha','ws.control.BrushMixAlpha',0,100,1,'%'],
  ['BrushMixColorExtension','ws.control.BrushMixColorExtension',0,100,1,'%'],['BrushBlurLinkSize','ws.control.BrushBlurLinkSize',blurLinkModes],
  ['BrushBlur','ws.control.BrushBlur',0,200,.1,unitLabel(v,'BrushBlur'),50],['BrushBlurUnit','ws.control.BrushBlurUnit',units],['BrushColorMixingMode','ws.control.BrushColorMixingMode'],
  ['BrushLMSLinearity','ws.control.BrushLMSLinearity',0,4,1,''],'ws.heading.waterEdge',['BrushUseWaterEdge','ws.control.BrushUseWaterEdge'],
  ['BrushWaterEdgeRadius','ws.control.BrushWaterEdgeRadius',.1,20,.1,unitLabel(v,'BrushWaterEdgeRadius')],['BrushWaterEdgeRadiusUnit','ws.control.BrushWaterEdgeRadiusUnit',units],
  ['BrushWaterEdgeAlphaPower','ws.control.Opacity',0,100,1,'%'],['BrushWaterEdgeValuePower','ws.control.BrushWaterEdgeValuePower',0,100,1,'%'],
  ['BrushWaterEdgeAfterDrag','ws.control.BrushWaterEdgeAfterDrag'],['BrushWaterEdgeBlur','ws.control.BrushWaterEdgeBlur',0,200,.1,unitLabel(v,'BrushWaterEdgeBlur'),20],
  ['BrushWaterEdgeBlurUnit','ws.control.BrushWaterEdgeBlurUnit',units]]
 case 'texture':return textureRows('Texture')
 case 'color':return [['BrushChangePatternColor','ws.control.BrushChangePatternColor'],...tipColors,
  ['BrushChangeStrokeColor','ws.control.BrushChangeStrokeColor'],...strokeColors,
  ['BrushChangeColorTarget','ws.control.BrushChangeColorTarget',colorTargetModes]]
 case 'dual':return [['UseDualBrush','ws.control.UseDualBrush'],['DualBrushCompositeMode','ws.control.compositeMode',dualModes],
  ['SyncDualBrushSize','ws.control.SyncDualBrushSize'],['ChangeRGBByDual','ws.control.ChangeRGBByDual'],
  'ws.heading.dualTip',['DualSize','ws.control.BrushSize',.1,10000,.1,unitLabel(v,'DualSize'),300],['DualSizeUnit','ws.control.DualSizeUnit',units],
  ['DualAntiAlias','ws.control.AntiAlias',antiAliasModes],['DualFlow','ws.control.BrushFlow',0,100,1,'%'],
  ['DualHardness','ws.control.hardness',1,100,1,'%'],['DualThickness','ws.control.thickness',1,1000,1,'%',200],
  ['DualVerticalThicknes','ws.control.verticalThickness'],
  ...angleRows('Dual',v.DualUseSpray),
  ['DualPatternReverseHorizontal','ws.control.flipH',flips],['DualPatternReverseVertical','ws.control.flipV',flips],
  'ws.heading.dualStroke',['DualAutoIntervalType','ws.control.interval',interval],['DualInterval','ws.control.fixedInterval',.1,2000,.1,'%',250],
  ['DualPatternOrderType','ws.control.repeatOrder',order],['DualAdjustFlowByInterval','ws.control.adjustFlowByInterval'],
  ['DualRibbon','ws.control.ribbon'],['DualContinuousPlot','ws.control.continuousPlot'],['DualBlendPatternByDarken2','ws.control.blendPatternByDarken'],
  'ws.heading.dualSpray',...sprayRows(v,'Dual'),'ws.heading.dualTexture',...textureRows('DualTexture')]
 case 'correction':return [['FlickerReduction','ws.control.FlickerReduction',0,100,1,''],['FlickerReductionBySpeed','ws.control.FlickerReductionBySpeed'],
  ['FlickerReductionBySpeedType','ws.control.FlickerReductionBySpeedType',flickerSpeedModes],['BrushUseRevision','ws.control.BrushUseRevision'],
  ['BrushRevision','ws.control.BrushRevision',0,100,1,''],['BrushRevisionBySpeed','ws.control.BrushRevisionBySpeed'],
  ['BrushRevisionByViewScale','ws.control.BrushRevisionByViewScale'],['BrushRevisionBezier','ws.control.BrushRevisionBezier'],
  ['Stickness','ws.control.Stickness',0,100,1,''],['BrushSharpenCorner','ws.control.BrushSharpenCorner'],['BrushEnableSnap','ws.control.BrushEnableSnap'],
  'ws.heading.inOut',['BrushInOutType','ws.control.BrushInOutType',inOutModes],
  ...endRows(v,'In'),...endRows(v,'Out'),['BrushInOutBySpeed','ws.control.BrushInOutBySpeed']]
 default:return []
 }
}
function colorRows(p){
 const tip=p==='Brush'
 return [[p+'HueChange','ws.control.hue',tip?-360:0,tip?360:180,1,'°'],[p+'SaturationChange','ws.control.saturation',tip?-100:0,100,1,'%'],
  [p+'ValueChange','ws.control.value',tip?-100:0,100,1,'%'],[p+'SubColor','ws.control.subColor',0,100,1,'%']]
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
 let drag=null,sel=0,oldFocus='',feedback='',feedbackKind='',feedbackSpec=null,latch=0
 const selectedTip={tipOrder:0,dualTipOrder:0}
 let picker=null,lookupTimer=0
 const imported=new Map(),savedSources=new Set()
 const tool=(glyph,label,act,cls='',disabled=false)=>btn(glyph,label,'ws-'+act,disabled,cls)
 const control=act=>panel.querySelector('[data-act="ws-'+act+'"]')
 const setButtonTip=(el,text)=>{if(el){el.dataset.tip=text;el.setAttribute('aria-label',text)}}
 const on=(el,value)=>{if(el){el.classList.toggle('on',!!value);el.setAttribute('aria-pressed',String(!!value))}}
 const clean=()=>({base:'round',partner:'',name:t('ws.defaultBrushName'),tip:'source',combine:'groups',groups:[],locks:[],values:{},curves:{}})
 const dup=x=>JSON.parse(JSON.stringify(x))
 const staticButtonTips=[
  ['origins','ws.action.showOrigins'],['undo','ws.action.undo'],['redo','ws.action.redo'],
  ['new','ws.action.new'],['save','ws.action.save'],['reveal','ws.action.reveal'],
  ['group','ws.action.group'],['properties','ws.action.showProperties'],['close','ws.action.close'],
  ['initial','ws.action.initial'],['swap','ws.action.swap'],['hybrid','ws.action.hybridMode'],
  ['tip','ws.action.tipMode'],['groups','ws.action.combineGroups'],['tips','ws.action.combineTips'],
  ['dual','ws.action.combineDual'],['compare','ws.action.compare'],['shuffle','ws.action.shuffle'],
  ['restore','ws.action.restore'],['draw','ws.action.drawTip'],['erase','ws.action.eraseTip'],
  ['image','ws.action.imageTip'],['capture','ws.action.captureTip'],['trim','ws.action.trimTip'],
  ['clear','ws.action.clearTip'],['round','ws.action.roundTip'],['useTip','ws.action.useTip'],
  ['sourceTip','ws.action.sourceTip'],['maker-library','ws.action.makerLibrary'],['png','ws.action.exportPng'],
  ['link','ws.action.linkSut'],['resetSection','ws.action.resetSection'],
  ['curveLine','ws.curve.linear'],['curveSoft','ws.curve.soft'],['curveFirm','ws.curve.firm'],
  ['curveS','ws.curve.sigmoid'],['delPoint','ws.action.delPoint'],
  ['pen','ws.preset.pen'],['stamp','ws.preset.stamp'],['follow','ws.preset.follow'],['scatter','ws.preset.scatter'],
  ['lib-close','ws.library.close'],['lib-prev','ws.library.prev'],['lib-next','ws.library.next'],
  ['lib-clear','ws.library.clear'],['lib-append','ws.library.append'],['lib-apply','ws.library.apply'],
  ['compareAgain','ws.compare.again'],['dismissCompare','ws.compare.close'],
  ['dismissGroup','ws.group.close'],['sutg','ws.group.export']
 ]
 function localizeChrome(){
   if(!$('wsBar'))return
   panel.querySelector('#wsBar .wsTitle b').textContent=t('ws.title')
   $('wsName').setAttribute('aria-label',t('ws.field.brushNameAria'))
   $('wsVersions').setAttribute('aria-label',t('ws.field.versionsAria'))
   $('wsVersions').dataset.tip=t('ws.field.versionsTip')
   $('wsOriginsTitle').textContent=t('ws.section.origins')
   $('wsSearch').setAttribute('aria-label',t('ws.field.searchSourcesAria'))
   $('wsSearch').placeholder=t('ws.field.searchSourcesPlaceholder')
   $('wsSamples').setAttribute('aria-label',t('ws.field.samplesAria'))
   $('wsTipCanvas').setAttribute('aria-label',t('ws.maker.canvasAria'))
   $('wsDiameterLabel').textContent=t('ws.maker.brushLabel')
   $('wsDiameter').setAttribute('aria-label',t('ws.maker.diameterAria'))
   $('wsChannelLabel').textContent=t('ws.maker.extractLabel')
   $('wsChannel').setAttribute('aria-label',t('ws.maker.channelAria'))
   for(const opt of $('wsChannel').options)opt.textContent=t('ws.extract.'+opt.value)
   $('wsTabs').setAttribute('aria-label',t('ws.tabsAria'))
   for(const [id,,labelKey] of tabs)setButtonTip(control('tab-'+id),t(labelKey))
   $('wsEffect').setAttribute('aria-label',t('ws.dynamics.effectAria'))
   for(const opt of $('wsEffect').options)opt.textContent=t(channels[opt.value])
   $('wsInputSource').setAttribute('aria-label',t('ws.dynamics.sourceAria'))
   for(const opt of $('wsInputSource').options)opt.textContent=t('ws.input.'+opt.value)
   $('wsSpeedLabel').textContent=t('ws.dynamics.velocityBase')
   $('wsVelocity').setAttribute('aria-label',t('ws.dynamics.velocityBase'))
   $('wsMaterialSearch').setAttribute('aria-label',t('ws.library.searchAria'))
   $('wsMaterialSearch').placeholder=t('ws.library.searchPlaceholder')
   $('wsChoices').setAttribute('aria-label',t('ws.library.choicesAria'))
   $('wsCompare').setAttribute('aria-label',t('ws.compare.dialogAria'))
   panel.querySelector('#wsCompare .wsSectionTitle b').textContent=t('ws.compare.title')
   $('wsGroup').setAttribute('aria-label',t('ws.group.dialogAria'))
   panel.querySelector('#wsGroup .wsSectionTitle b').textContent=t('ws.group.title')
   $('wsGroupName').setAttribute('aria-label',t('ws.group.nameAria'))
   $('wsMembers').setAttribute('aria-label',t('ws.group.membersAria'))
   for(const [id,key] of staticButtonTips)setButtonTip(control(id),t(key))
   if(!info||tab!=='pressure'){
     setButtonTip(control('activeFX'),t('ws.action.activeFxDefault'))
     const src=t('ws.input.pressure')
     $('wsCurve').setAttribute('aria-label',t('ws.dynamics.curveAria',{source:src}))
     $('wsAxis').textContent=t('ws.dynamics.axisInput',{source:src})
     $('wsFloorLabel').textContent=t('ws.dynamics.minimum')
     $('wsFloor').setAttribute('aria-label',t('ws.dynamics.floorAriaDefault'))
   }
   if(!info)$('wsStrip').setAttribute('aria-label',t('ws.strip.aria'))
 }
 function build(){
   panel.insertAdjacentHTML('beforeend',`
    <div id="wsBar" class="wsPane">
     <div class="wsTitle">${icon('workshop')}<b>${esc(t('ws.title'))}</b></div>
     ${tool('wsHybrid',t('ws.action.showOrigins'),'origins','wsReveal')}
     <input id="wsName" type="text" autocomplete="off" maxlength="96" spellcheck="false" aria-label="${esc(t('ws.field.brushNameAria'))}">
     <span id="wsDirty" aria-live="polite"></span>
     <div class="tools wsHistory">${tool('undo',t('ws.action.undo'),'undo')}${tool('redo',t('ws.action.redo'),'redo')}</div>
     <div id="wsVersionBar"><select id="wsVersions" aria-label="${esc(t('ws.field.versionsAria'))}" data-tip="${esc(t('ws.field.versionsTip'))}"></select></div>
     ${tool('wsNew',t('ws.action.new'),'new')}${tool('save',t('ws.action.save'),'save')}
     <span class="sep"></span>${tool('wsOpen',t('ws.action.reveal'),'reveal','',true)}
     ${tool('wsSet',t('ws.action.group'),'group')}
     <span id="wsFormat">SUT</span>${tool('export',t('ws.action.exportSut'),'export','main')}
     ${tool('sliders',t('ws.action.showProperties'),'properties','wsReveal')}${tool('x',t('ws.action.close'),'close')}
    </div>
    <div id="wsOrigins" class="wsPane wsSide">
     <div class="wsSectionTitle"><b id="wsOriginsTitle">${esc(t('ws.section.origins'))}</b><div class="tools">
       ${tool('wsCurrent',t('ws.action.initial'),'initial')}${tool('swap',t('ws.action.swap'),'swap')}
     </div></div>
     <label class="wsFilter">${icon('search')}<input id="wsSearch" type="search" aria-label="${esc(t('ws.field.searchSourcesAria'))}" placeholder="${esc(t('ws.field.searchSourcesPlaceholder'))}" autocomplete="off"></label>
     <div id="wsSources"></div>
     <select id="wsSamples" aria-label="${esc(t('ws.field.samplesAria'))}" hidden></select>
     <div class="wsSectionTitle" id="wsLeftHead"><b id="wsLeftTitle">${esc(t('ws.section.hybrid'))}</b><div class="tools">
       ${tool('wsHybrid',t('ws.action.hybridMode'),'hybrid')}${tool('wsTip',t('ws.action.tipMode'),'tip')}
     </div></div>
     <div id="wsHybrid">
      <div class="wsModes tools">${tool('sliders',t('ws.action.combineGroups'),'groups')}${tool('wsStamp',t('ws.action.combineTips'),'tips')}${tool('wsDual',t('ws.action.combineDual'),'dual')}
       <span class="grow"></span>${tool('wsCompare',t('ws.action.compare'),'compare')}${tool('wsShuffle',t('ws.action.shuffle'),'shuffle')}${tool('restore',t('ws.action.restore'),'restore')}
      </div>
      <div id="wsGenes"></div>
     </div>
     <div id="wsMaker" hidden>
      <div id="wsTipTools" class="tools">
       ${tool('pencil',t('ws.action.drawTip'),'draw')}${tool('wsEraser',t('ws.action.eraseTip'),'erase')}${tool('wsPng',t('ws.action.imageTip'),'image')}
       ${tool('wsHand',t('ws.action.captureTip'),'capture')}${tool('wsCrop',t('ws.action.trimTip'),'trim')}${tool('trash',t('ws.action.clearTip'),'clear','danger')}
      </div>
      <canvas id="wsTipCanvas" width="512" height="512" aria-label="${esc(t('ws.maker.canvasAria'))}" tabindex="0"></canvas>
      <div class="wsLine"><span id="wsDiameterLabel">${esc(t('ws.maker.brushLabel'))}</span><input type="range" id="wsDiameter" aria-label="${esc(t('ws.maker.diameterAria'))}" min="2" max="240" value="30"><output id="wsDiameterValue">30</output></div>
      <div class="wsLine"><span id="wsChannelLabel">${esc(t('ws.maker.extractLabel'))}</span><select aria-label="${esc(t('ws.maker.channelAria'))}" id="wsChannel"><option value="alpha">${esc(t('ws.extract.alpha'))}</option><option value="dark">${esc(t('ws.extract.dark'))}</option><option value="light">${esc(t('ws.extract.light'))}</option></select></div>
      <div class="wsModes tools">${tool('gradCircle',t('ws.action.roundTip'),'round')}${tool('wsTip',t('ws.action.useTip'),'useTip')}${tool('wsCurrent',t('ws.action.sourceTip'),'sourceTip')}${tool('wsTiles',t('ws.action.makerLibrary'),'maker-library')}<span class="grow"></span>
       ${tool('wsPng',t('ws.action.exportPng'),'png')}${tool('wsLink',t('ws.action.linkSut'),'link')}
      </div>
      <p id="wsRegister"></p>
     </div>
    </div>
    <div id="wsSettings" class="wsPane wsSide">
     <div class="wsSectionTitle"><b id="wsSection"></b><div class="tools">${tool('restore',t('ws.action.resetSection'),'resetSection')}</div></div>
     <div id="wsTabs" class="tools" role="group" aria-label="${esc(t('ws.tabsAria'))}">${tabs.map(([id,ic,labelKey])=>tool(ic,t(labelKey),'tab-'+id)).join('')}</div>
     <div id="wsInspector">
       <div id="wsMaterials"></div><div id="wsFields"></div>
       <div id="wsPressure" hidden>
        <div class="wsLine"><select id="wsEffect" aria-label="${esc(t('ws.dynamics.effectAria'))}">${Object.entries(channels).map(([id,nameKey])=>`<option value="${id}">${esc(t(nameKey))}</option>`).join('')}</select><select id="wsInputSource" aria-label="${esc(t('ws.dynamics.sourceAria'))}"><option value="pressure">${esc(t('ws.input.pressure'))}</option><option value="tilt">${esc(t('ws.input.tilt'))}</option><option value="velocity">${esc(t('ws.input.velocity'))}</option><option value="random">${esc(t('ws.input.random'))}</option></select>${tool('dynamics',t('ws.action.activeFxDefault'),'activeFX')}</div>
        <div id="wsGraph">
        <canvas id="wsCurve" width="560" height="400" tabindex="0" role="application" aria-label="${esc(t('ws.dynamics.curveAria',{source:t('ws.input.pressure')}))}"></canvas>
        <div class="wsAxes"><span id="wsAxis">${esc(t('ws.dynamics.axisInput',{source:t('ws.input.pressure')}))}</span><output id="wsPosition"></output></div>
        <div class="wsModes tools">${tool('wsLine',t('ws.curve.linear'),'curveLine')}${tool('wsSoft',t('ws.curve.soft'),'curveSoft')}${tool('wsFirm',t('ws.curve.firm'),'curveFirm')}${tool('wsSigmoid',t('ws.curve.sigmoid'),'curveS')}<span class="grow"></span>${tool('trash',t('ws.action.delPoint'),'delPoint')}</div>
        </div>
        <div class="wsLine"><span id="wsFloorLabel">${esc(t('ws.dynamics.minimum'))}</span><input id="wsFloor" type="range" aria-label="${esc(t('ws.dynamics.floorAriaDefault'))}" min="0" max="100"><output id="wsFloorValue"></output></div>
        <div id="wsSpeedRow" class="wsLine" hidden><span id="wsSpeedLabel">${esc(t('ws.dynamics.velocityBase'))}</span><input id="wsVelocity" type="range" aria-label="${esc(t('ws.dynamics.velocityBase'))}" min="100" max="1000"><output id="wsVelocityValue"></output></div>
       </div>
       <div id="wsHint"></div>
     </div>
    </div>
    <div class="wsPane" id="wsSample">
     <canvas id="wsStrip" aria-label="${esc(t('ws.strip.aria'))}"></canvas>
     <div class="wsSampleFoot"><output id="wsStatus" role="status"></output><span class="grow"></span>
      ${tool('contour',t('ws.preset.pen'),'pen')}${tool('wsStamp',t('ws.preset.stamp'),'stamp')}${tool('nodePath',t('ws.preset.follow'),'follow')}${tool('spray',t('ws.preset.scatter'),'scatter')}
     </div>
    </div>
    <div id="wsLibrary" class="wsPane" role="dialog" aria-labelledby="wsLibraryTitle" popover="auto">
     <div class="wsSectionTitle"><b id="wsLibraryTitle"></b><output id="wsLibraryTotal"></output>
       <span class="grow"></span>${tool('x',t('ws.library.close'),'lib-close')}
     </div>
     <label class="wsFilter">${icon('search')}<input type="search" maxlength="128" id="wsMaterialSearch" aria-label="${esc(t('ws.library.searchAria'))}" placeholder="${esc(t('ws.library.searchPlaceholder'))}" autocomplete="off"></label>
     <div id="wsChoices" role="group" aria-label="${esc(t('ws.library.choicesAria'))}"></div>
     <div class="wsLine">
       ${tool('wsPrevious',t('ws.library.prev'),'lib-prev')}<output id="wsPage"></output>${tool('next',t('ws.library.next'),'lib-next')}
       <span class="grow"></span><output id="wsChoiceCount" role="status"></output>
       ${tool('trash',t('ws.library.clear'),'lib-clear')}${tool('wsAppend',t('ws.library.append'),'lib-append')}
       ${tool('check',t('ws.library.apply'),'lib-apply','main')}
     </div>
     <div id="wsChoiceError" role="alert"></div>
    </div>
    <div id="wsCompare" class="wsPane" role="dialog" aria-label="${esc(t('ws.compare.dialogAria'))}" popover="auto">
     <div class="wsSectionTitle"><b>${esc(t('ws.compare.title'))}</b><span class="grow"></span>
       ${tool('wsShuffle',t('ws.compare.again'),'compareAgain')}${tool('x',t('ws.compare.close'),'dismissCompare')}
     </div>
     <div id="wsVariants"></div>
    </div>
    <div id="wsGroup" class="wsPane" role="dialog" aria-label="${esc(t('ws.group.dialogAria'))}" popover="auto">
     <div class="wsSectionTitle"><b>${esc(t('ws.group.title'))}</b><output id="wsGroupCount"></output>
      <span class="grow"></span>${tool('x',t('ws.group.close'),'dismissGroup')}
     </div>
     <input id="wsGroupName" type="text" maxlength="96" autocomplete="off" spellcheck="false" aria-label="${esc(t('ws.group.nameAria'))}">
     <div id="wsMembers" role="group" aria-label="${esc(t('ws.group.membersAria'))}"></div>
     <div class="wsLine"><span id="wsGroupHint" role="status"></span><span class="grow"></span>
       ${tool('export',t('ws.group.export'),'sutg','main')}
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
   $('wsName').oninput=()=>{recipe.name=$('wsName').value;modified();$('paintName').textContent=recipe.name||t('ws.title')}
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

 function renderStatus(){
   const el=$('wsStatus')
   const warning=info?.exportWarning||(info?.missing?t('ws.status.missingAssets',{count:info.missing}):'')
   const preview=!info?t('ws.status.loading'):recipe.tip==='custom'?t('ws.status.customAbr'):
     info.brush.dual?t('ws.status.previewDual'):info.brush.ribbon?t('ws.status.previewRibbon'):t('ws.status.preview')
   el.textContent=feedbackKind==='error'?feedback:info?.exportWarning||feedback||warning||preview
   el.dataset.kind=feedbackKind==='error'?'error':info?.exportWarning||!feedback&&warning?'warning':feedbackKind
   el.dataset.tip=el.textContent
 }
 function notify(text='',kind=''){
   feedback=text;feedbackSpec=null;feedbackKind=kind
   renderStatus()
 }
 function notifyKey(key,vars,kind=''){
   feedbackSpec={key,vars};feedback=t(key,vars);feedbackKind=kind
   renderStatus()
 }
 function error(err){
   if(err?.message){
     notify(err.message,'error')
     if(active)toast(err.message)
   }else{
     notifyKey('ws.msg.opIncomplete',undefined,'error')
     if(active)toast(t('ws.msg.opIncomplete'))
   }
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
   $('wsDirty').textContent=dirty?t('ws.dirty.unsaved'):currentVersion?t('ws.dirty.saved'):''
   control('undo').disabled=!undo.length;control('redo').disabled=!redo.length
   $('wsSamples').disabled=loading
   const custom=recipe.tip==='custom'
   $('wsFormat').textContent=custom?'ABR':'SUT'
   const out=control('export')
   out.dataset.tip=custom?t('ws.action.exportAbr'):info?.exportWarning||t('ws.action.exportSut')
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
   $('wsRegister').textContent=recipe.registered?t('ws.maker.registerDone'):t('ws.maker.registerGuide')
   $('wsLeftTitle').textContent=side==='tip'?t('ws.section.customTip'):t('ws.section.hybrid')
   $('wsMaker').hidden=side!=='tip';$('wsHybrid').hidden=side!=='hybrid'
   on(control('origins'),panel.dataset.drawer==='origins')
   on(control('properties'),panel.dataset.drawer==='properties')
 }
 function donorName(id){
   return id==='round'?t('ws.source.roundTip'):imported.get(id)||options.find(x=>x.id===id)?.name||''
 }
 async function useProject(key,id){
   if(loading||!active){sources();return}
   loading=true;actions()
   try{
     const source=await api('workshop_donor',{id})
     if(!active)return
     imported.set(source.id,source.name);savedSources.add(source.id)
     selectDonor(key,source.id)
     notifyKey('ws.msg.loadedRecipe',{name:source.name},'good')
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
     name:t('ws.previewName'),previewDpi:recipe.previewDpi}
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
       c.dataset.tip=t('ws.source.refUnavailable')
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
     .map(([id,name])=>({id,name,group:savedSources.has(id)?t('ws.source.recipeGroup'):'SUT'}))
   const revisions=projects.filter(p=>!filter||p.name.toLowerCase().includes(filter))
   const saved=revisions.length?`<optgroup label="${esc(t('ws.source.versionsGroup'))}">`+revisions.map(p=>
     '<option value="project:'+esc(p.id)+'" '+(p.ready===false?'disabled':'')+'>'+esc(p.name+' · '+(p.ready===false?t('ws.source.pendingLink'):p.date))+'</option>').join('')+'</optgroup>':''
   const matches=options.filter(x=>!filter||x.search.includes(filter))
   const list=[{id:'round',name:t('ws.source.roundTip')},...recent,...matches]
   $('wsSources').innerHTML=['base','partner'].map((key,i)=>{
     const id=recipe[key],who=i?'B':'A',label=i?t('ws.source.partnerB'):t('ws.source.baseA')
     const active=options.find(x=>x.id===id)
     const rows=active&&filter&&!matches.includes(active)?[active,...list]:list
     const choices=rows.map(n=>`<option value="${esc(n.id)}" ${id===n.id?'selected':''}>${esc(n.name)}${n.group?' · '+esc(n.group):''}</option>`).join('')
     const photo=id?`<canvas data-source-id="${esc(id)}" data-side="${key}" aria-label="${esc(t('ws.source.refStroke',{name:donorName(id)}))}"></canvas>`:
      `<span class="wsSourceGlyph">${icon('wsImport')}</span>`
     return `<div class="wsSource" data-donor="${key}">
       <div class="wsDonorPreview"><strong>${icon(i?'wsB':'wsA')}${who}</strong>${photo}${tool('wsImport',t(i?'ws.action.importPartner':'ws.action.importBase'),'import-'+key)}</div>
       <select data-source="${key}" id="ws-${key}" aria-label="${esc(label)}" data-tip="${esc(donorName(id)||label)}">
        ${i?`<option value="">${esc(t('ws.source.choosePartner'))}</option>`:''}${saved}${choices}
       </select></div>`
   }).join('')
   for(const c of prior){
     const target=$('wsSources').querySelector('canvas[data-side="'+c.dataset.side+'"]')
     if(target?.dataset.sourceId===c.dataset.sourceId){
       c.setAttribute('aria-label',target.getAttribute('aria-label'))
       target.replaceWith(c)
     }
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
     if(recipe.name===t('ws.copyName',{name:previous})||recipe.name===t('ws.defaultBrushName'))recipe.name=t('ws.copyName',{name:donorName(id)}).slice(0,96)
     recipe.tip='source';delete recipe.registered
     clearPaper();clearDualMaterials()
   }
   if(!recipe.partner){recipe.groups=[];recipe.combine='groups'}
   else if(key==='partner'&&!recipe.groups.length&&recipe.combine==='groups')recipe.groups=['tip','texture']
   if(key==='partner')side='hybrid'
   refresh(true)
 }
 function versions(){
   $('wsVersions').innerHTML=`<option value="">${esc(t('ws.field.versionsEmpty'))}</option>`+projects.map(p=>
    `<option value="${esc(p.id)}">${esc(p.name)} · ${esc(p.date)}</option>`).join('')
   $('wsVersions').value=currentVersion
 }
 function genes(){
   $('wsGenes').innerHTML=groups.map(([id,nameKey,glyph])=>{
     const name=t(nameKey)
     const b=recipe.groups.includes(id),lock=recipe.locks.includes(id)
     const automatic=recipe.combine!=='groups'&&['tip','dual'].includes(id)
     return `<div class="wsGene"><span data-tip="${esc(name)}">${icon(glyph)}<span>${esc(name)}</span></span>
       ${tool('wsA',t('ws.gene.fromA',{name}),'a-'+id,!b?'on':'',automatic)}
       ${tool('wsB',t('ws.gene.fromB',{name}),'b-'+id,b?'on':'',!recipe.partner||automatic)}
       ${tool(lock?'lock':'wsLockOpen',t(lock?'ws.gene.unlock':'ws.gene.lock',{name}),'lock-'+id,lock?'on':'')}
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
     const label=esc((index+1)+' · '+(name||t('ws.material.defaultTipName')))
     return `<button type="button" draggable="true" data-index="${index}" data-act="ws-asset-${index}" aria-label="${label}" data-tip="${label}" aria-pressed="${index===i}" tabindex="${index===i?0:-1}">${src?`<img draggable="false" src="${esc(src)}" alt="">`:icon('wsStamp')}</button>`
   }).join('')
   const keep=info.sequenceFit?.[field]
   const bar=`<div class="wsSequence tools">
     ${tool('wsPrevious',t('ws.action.seqPrev'),'seq-prev','',i===0)}
     ${tool('next',t('ws.action.seqNext'),'seq-next','',i===last)}
     ${tool('copy',t('ws.action.seqCopy'),'seq-copy','',items.length>=maxTips)}
     ${tool('wsHand',t('ws.action.seqIsolate'),'seq-isolate','',last===0)}
     ${tool('trash',t('ws.action.seqRemove'),'seq-remove','danger',last===0)}
     ${keep?tool('wsCut',t('ws.action.seqFit',{count:keep}),'seq-fit','wsFit'):''}
     <span class="grow"></span>${tool('restore',t('ws.action.seqReset'),'seq-reset','',!recipe[field])}
   </div>`
   return {html,bar}
 }
 const materialLabels=['ws.material.tip','ws.material.texture','ws.material.dualTip','ws.material.dualTexture']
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
   $('wsLibraryTitle').textContent=t(materialLabels[slot])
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
   $('wsChoiceCount').textContent=keys.length?t('ws.library.selectedCount',{count:keys.length}):''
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
     $('wsLibraryTotal').textContent=t('ws.library.totalCount',{count:total})
     $('wsPage').textContent=total?(1+Math.floor(offset/limit))+' / '+Math.ceil(total/limit):'0 / 0'
     grid.innerHTML=items.map(({src,key,name})=>{
       const label=esc(src?name:t('ws.library.missingNative',{name}))
       return `<div class="wsTile">
        <button type="button" aria-label="${label}" data-tip="${label}" tabindex="-1" data-act="ws-lib-item-${key}" data-key-id="${key}" ${src?'':'disabled'}>
         ${src?`<img alt="" draggable="false" src="${esc(src)}">`:icon('wsStamp')}</button>
        <span>${esc(name)}</span></div>`
     }).join('')
     const first=grid.querySelector('button:not(:disabled)')
     if(first)first.tabIndex=0
     if(!items.length)grid.textContent=query?t('ws.library.noMatch'):t(state.slot%2?'ws.library.noTexture':'ws.library.noTip')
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
     if(JSON.stringify(base)!==JSON.stringify(recipe))throw Error(t('ws.library.errChanged'))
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
     else $('wsChoiceError').textContent=t('ws.library.maxTips',{max:maxTips})
   }
   selectionState()
 }
 function clearPaper(){delete recipe.paperSource;delete recipe.noTexture}
 function clearDualMaterials(){
   delete recipe.dualTipSource;delete recipe.dualPaperSource;delete recipe.noDualTexture
   resetOrder('dualTipOrder')
 }
 function chooseMaterial(slot){
   return tool('wsTiles',t('ws.action.chooseMaterial',{material:t(materialLabels[slot])}),'library-'+slot)
 }
 function paperToggle(slot){
   const second=slot===3,off=second?recipe.noDualTexture:recipe.noTexture
   return tool('contrast',t(off?'ws.action.restoreMaterial':'ws.action.removeMaterial',{material:t(materialLabels[slot])}),second?'dualTexture':'texture',off?'on':'',!off&&!info.assets[slot].length)
 }
 function materials(){
   const box=$('wsMaterials')
   const slot={shape:0,stroke:0,texture:1,dual:2}[tab]
   box.hidden=slot===undefined
   if(box.hidden||!info)return
   const field=orderKey(),items=slot!==1&&info.sequences[field]
   const data=info.assets[slot]
   const label=t(materialLabels[slot])
   const empty=t(slot===1?'ws.material.noTexture':'ws.source.roundTip')
   const sequence=items?.length?sequenceList(items,field):null
   const html=sequence?.html||(data.length?data.map((src,i)=>{
     const url=src==='custom'?tipData:src
     return url?`<img src="${esc(url)}" alt="${esc(info.labels[slot][i])}" data-tip="${esc(info.labels[slot][i])}">`:''
   }).join(''):`<span>${icon(slot===1?'net':'gradCircle')}${esc(empty)}</span>`)
   const prior=box.querySelector('.wsAssetList')?.scrollLeft||0
   const secondPaper=slot!==2?'':`<div class="wsSecondPaper">
     ${info.assets[3][0]?`<img alt="" src="${esc(info.assets[3][0])}">`:icon('net')}
     <span>${esc(info.labels[3][0]||t('ws.material.dualTexture'))}</span>${chooseMaterial(3)}${paperToggle(3)}
   </div>`
   box.innerHTML=`<div class="wsAssetList">${html}</div>`+chooseMaterial(slot)+
    (slot===1?paperToggle(slot):slot===0?tool('wsTip',t('ws.action.editTip'),'editTip'):
     tool('wsDual',t('ws.action.applyDual'),'applyDual','',!recipe.partner))+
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
     actions();renderStatus();drawStrip()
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
   const sub=key=>t(taperLabels[key.split('.').pop()])
   const name=key=>key.startsWith('dual.')?t('ws.taper.dualPrefix',{label:sub(key)}):sub(key)
   const rows=valid.map(([key,{enabled,floor}])=>{
     const label=name(key)
     return `<div class="wsTaper">
       <label class="wsParam wsBool"><input type="checkbox" data-taper="${key}" aria-label="${esc(t('ws.taper.enableAria',{label}))}" ${enabled?'checked':''}><span>${esc(label)}</span></label>
       <input type="number" min="0" max="100" step="1" aria-label="${esc(t('ws.taper.minAria',{label}))}" value="${floor}" data-taper="${key}" ${enabled?'':'disabled'}><small>%</small>
     </div>`
   })
   return `<h4>${esc(t('ws.taper.heading'))}</h4>`+rows.join('')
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
   if(key==='CompositeMode'&&v.BrushUseWaterColor2&&v.BrushWaterColor!==2)return t('ws.unavailable.compositeMode')
   if(key==='BrushLMSLinearity'&&!v.BrushColorMixingMode)return t('ws.unavailable.lmsLinearity')
   if(['BrushBlurLinkSize','BrushBlur','BrushBlurUnit'].includes(key)){
     if(!v.BrushUseWaterColor2||v.BrushWaterColor!==1)return t('ws.unavailable.blurMode')
     if(key!=='BrushBlurLinkSize'&&v.BrushBlurLinkSize===0)return t('ws.unavailable.blurFixed')
   }
   if((key==='BrushWaterEdgeBlur'||key==='BrushWaterEdgeBlurUnit')&&!v.BrushWaterEdgeAfterDrag)
     return t('ws.unavailable.waterEdgeBlur')
   if(key==='BrushRibbon'||key==='DualRibbon'){
     const second=key==='DualRibbon'
     if(second?v.DualUseSpray:v.BrushUseSpray)return t('ws.unavailable.ribbonSpray')
     if(!info.assets[second?2:0].length)return t('ws.unavailable.ribbonTip')
   }
   if((key==='BrushContinuousPlot'||key==='DualContinuousPlot')&&v.BrushUseRevision)return t('ws.unavailable.continuousRevision')
   if(key==='BrushAdjustVelocity'&&!Object.values(info.inputs||{}).some(d=>d.velocity?.enabled))
     return t('ws.unavailable.adjustVelocity')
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
     if(info.fixedColorTips)hint=t('ws.hint.colorFixedTips')
     else if(!fields.length)hint=t('ws.hint.colorNeedAdjust')
     else if(v.BrushChangeColorTarget===2&&!info.twoColorTips&&!(tip&&v.BrushSubColor||stroke&&v.BrushStrokeSubColor))
       hint=t('ws.hint.colorSubOnly')
     else if(fields.every(([key])=>key.endsWith('HueChange'))){
       const rgb=$('paintColor').value.slice(1).match(/../g).map(n=>parseInt(n,16))
       if(Math.max(...rgb)-Math.min(...rgb)<24)hint=t('ws.hint.colorGrayMain')
     }
     if(!hint&&fields.every(([key])=>key.startsWith('BrushStroke')))hint=t('ws.hint.colorStrokeLift')
   }
   if($('wsHint').textContent!==hint)$('wsHint').textContent=hint
 }
 function colorControls(){
   const v=currentFields()
   // Disable dormant values without clearing them. Toggling the group back
   // on must recover the donor's controls and any changes to its curves.
   for(const [rows,enabled,reason] of [[tipColors,v.BrushChangePatternColor,t('ws.unavailable.needPatternColor')],
       [strokeColors,v.BrushChangeStrokeColor,t('ws.unavailable.needStrokeColor')]]){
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
   $('wsSection').textContent=t(tabs.find(([id])=>id===tab)[2])
   $('wsPressure').hidden=tab!=='pressure'
   $('wsFields').hidden=tab==='pressure'
   if(!info){$('wsFields').innerHTML='';$('wsMaterials').innerHTML='';$('wsPressure').hidden=true;return}
   materials()
   const hint={
     dual:t('ws.hint.dual'),
     correction:t('ws.hint.correction'),
     stroke:t('ws.hint.stroke'),
     mix:t('ws.hint.mix')}
   $('wsHint').textContent=hint[tab]||''
   if(tab==='pressure'){curveView();return}
   const focused=$('wsFields').contains(document.activeElement)?document.activeElement.dataset.field:null
   $('wsFields').innerHTML=controls(tab,info).map(spec=>{
     if(typeof spec==='string')return `<h4>${esc(t(spec))}</h4>`
     const [key,titleKey,lo,hi,step,unit,sliderMax]=spec,title=t(titleKey)
     const angle=key==='rotationMode'||key==='dualRotationMode'||Object.hasOwn(info.angleModes,key)
     const v=key==='previewDpi'?info.previewDpi:angle?info.angleModes[angleKey(key)]:info.values[key]??defaults[key]??0
     const changed=angle?recipe.angles?.[angleKey(key)]!=null:key==='previewDpi'?recipe[key]!=null:recipe.values[key]!=null
     const cls='wsParam'+(changed?' adjusted':'')
     const reason=unavailable(key)
     if(lo==null){
       return `<label class="${cls} wsBool" ${reason?'data-tip="'+esc(reason)+'"':''}><input type="checkbox" aria-label="${esc(title)}" data-field="${key}" ${v?'checked':''} ${reason?'disabled':''}><span>${esc(title)}</span></label>`
     }
     if(typeof lo==='object')return `<label class="${cls} wsSelect" ${reason?'data-tip="'+esc(reason)+'"':''}><span>${esc(title)}</span>
      <select aria-label="${esc(title)}" data-field="${key}" ${reason?'disabled':''}>${Object.entries(Object.hasOwn(lo,v)?lo:{...lo,[v]:null}).map(([id,labelKey])=>`<option value="${id}" ${+id===v?'selected':''}>${esc(labelKey===null?t('ws.control.originalValue',{value:v}):t(labelKey))}</option>`).join('')}</select></label>`
     const tipColor=tab==='color'&&!key.startsWith('BrushStroke')
     const baseLabel=tab==='color'?t(tipColor?'ws.aria.colorTipLabel':'ws.aria.colorStrokeLabel',{title}):title
     const label=unit?t('ws.aria.numberUnit',{label:baseLabel,unit}):baseLabel
     let fx=''
     if(tipColor){
       const enabled=colorInputs(key+'Effector').map(option=>option.textContent)
       fx=tool('dynamics',enabled.length?t('ws.colorFx.tipActive',{title,sources:enabled.join(t('ws.listSep'))}):t('ws.colorFx.tip',{title}),
         'color-fx-'+key,'wsColorFX'+(enabled.length?' on':''))
     }
     return `<div class="${cls} wsNumber" ${reason?'data-tip="'+esc(reason)+'"':''}>
       <label for="ws-${key}">${esc(title)}</label>${fx}
       <input ${reason?'disabled':''} aria-label="${esc(label)}" data-field="${key}" id="ws-${key}" type="number" min="${lo}" max="${hi}" step="${step}" value="${number(v)}">
       <small>${unit}</small>
       <input ${reason?'disabled':''} aria-label="${esc(t('ws.aria.adjustRange',{label:baseLabel}))}" type="range" data-field="${key}" min="${lo}" max="${Math.max(sliderMax||hi,Math.min(v,hi))}" step="${step}" value="${v}">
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
   const label=dynamicSource==='tilt'?t('ws.dynamics.influence'):t('ws.dynamics.minimum')
   $('wsFloorLabel').textContent=label
   $('wsFloor').min=fx.min??0
   $('wsFloor').disabled=!fx.enabled
   $('wsVelocity').disabled=!fx.enabled
   $('wsFloor').setAttribute('aria-label',t('ws.dynamics.floorAria',{source:name,label}))
   const color=tipColors.find(([key])=>key+'Effector'===pressureKey)
   $('wsHint').textContent=!color?'':!currentFields().BrushChangePatternColor?
     t('ws.dynamics.colorNeedEnable'):!currentFields()[color[0]]?
     t('ws.dynamics.colorNeedValue',{param:t(color[1])}):''
   $('wsAxis').textContent=t('ws.dynamics.axisInput',{source:name})
   $('wsCurve').setAttribute('aria-label',t('ws.dynamics.curveAria',{source:name}))
   $('wsSpeedRow').hidden=!speed
   if(speed){$('wsVelocity').value=fx.speed;$('wsVelocityValue').value=fx.speed}
   $('wsGraph').hidden=random
   const switcher=control('activeFX')
   setButtonTip(switcher,t(fx.enabled?'ws.dynamics.toggleOff':'ws.dynamics.toggleOn',{source:name,channel:t(channels[pressureKey])}))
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
     throw Error(t('ws.err.imageFormat'))
   const bitmap=await createImageBitmap(file)
   try{await fromBitmap(bitmap,false)}finally{bitmap.close()}
 }
 async function fromBitmap(bitmap,fromPad){
   if(!bitmap.width||!bitmap.height||bitmap.width*bitmap.height>32_000_000)throw Error(t('ws.err.imageTooLarge'))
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
   if(!max)throw Error(t('ws.err.extractEmpty'))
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
     if(!png)throw Error(t('ws.err.abrNoSampleTip'))
     sampleBook=book;sampleList()
     original='';tipMode='alpha';$('wsChannel').value='alpha'
     side='tip';setTip(png);await paintTip(tipData);refresh()
   }else{
     await restoreState({recipe:fields,tipData:png,sampleBook:book})
   }
   if(book.skipped)notifyKey('ws.msg.loadedAbrSkipped',{name:fields.name,skipped:book.skipped},'good')
   else notifyKey('ws.msg.loadedAbr',{name:fields.name},'good')
 }
 function drawSource(g,img){
   const c=g.canvas,f=Math.min(c.width/img.width,c.height/img.height)
   const w=img.width*f,h=img.height*f
   g.imageSmoothingQuality='high';g.drawImage(img,(c.width-w)/2,(c.height-h)/2,w,h)
 }
 async function upload(file){
   const response=await fetch('workshop-import',{method:'POST',headers:{'X-Brush':'1','Content-Type':'application/octet-stream'},body:file})
   const result=await response.json()
   if(!response.ok)throw Error(result.error||t('ws.err.loadBrushFailed'))
   return result
 }
 async function importPair(files){
   if(loading||!active)return
   if(files.length!==2||files.some(f=>!f.size||f.size>160*1024*1024||!/\.sut$/i.test(f.name)))
     throw Error(t('ws.err.pairNeedTwoSut'))
   loading=true;actions();notifyKey('ws.msg.loadingPair')
   try{
     // Decode in sequence to limit peak memory. Commit one undo entry
     // only after both sources and their combined settings are valid.
     const pair=[]
     for(const file of files){
       const item=await upload(file)
       if(!item.id)throw Error(t('ws.err.pairNeedSingleSut'))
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
     notifyKey('ws.msg.loadedPair',undefined,'good')
   }finally{loading=false;actions()}
 }
 async function importSut(file,key){
   const maxMiB=/\.abr$/i.test(file.name)?64:160
   if(!/\.(sutg?|abr)$/i.test(file.name)||!file.size||file.size>maxMiB*1024*1024)
     throw Error(t('ws.err.fileFormatLimit'))
   if(/\.abr$/i.test(file.name)&&!['base','tip'].includes(key))
     throw Error(t('ws.err.abrSlotAOnly'))
   if(loading)return
   loading=true;actions();notifyKey('ws.msg.loadingFile',{file:file.name})
   try{
     const result=await upload(file)
     if(!active)return
     if(result.samples){
       abrKey=result.key
       const tipOnly=key==='tip'
       const items=result.samples.map((s,index)=>({...s,index})).filter(s=>!tipOnly||s.hasTip)
       if(!items.length)throw Error(t('ws.err.abrRoundOnly'))
       if(!tipOnly&&key!=='base')throw Error(t('ws.err.abrLoadIntoA'))
       await applySample({key:result.key,items,tipOnly,skipped:result.skipped},items[0].index)
       return
     }
     if(key==='tip')throw Error(t('ws.err.abrNeedSampledTip'))
     if(result.brushes){
       if(key==='registered')throw Error(t('ws.err.linkNeedSingleSut'))
       for(const item of result.brushes)imported.set(item.id,item.name)
       selectDonor(key,result.brushes[0].id)
       if(result.skipped)notifyKey('ws.msg.loadedBrushesSkipped',{count:result.brushes.length,skipped:result.skipped},'good')
       else notifyKey('ws.msg.loadedBrushes',{count:result.brushes.length},'good')
       return
     }
     imported.set(result.id,result.name)
     if(key==='registered'){
       if(!result.tips)throw Error(t('ws.err.linkNeedImageTip'))
       remember();recipe.tip='source';recipe.registered=result.id;resetOrder('tipOrder')
       if(recipe.combine==='tips')recipe.combine='groups'
       side='tip';refresh(true);notifyKey('ws.msg.linkedTip',{name:result.name},'good')
     }else{
       selectDonor(key,result.id)
       notifyKey('ws.msg.loadedBrush',{name:result.name},'good')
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
   latch=0;feedback='';feedbackKind='';feedbackSpec=null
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
     notifyKey('ws.msg.openedVersion',{name:recipe.name},'good')
   }finally{loading=false;actions()}
 }
 function selectedMembers(){
   return [...$('wsMembers').querySelectorAll('input:checked')].map(el=>el.value)
 }
 function countMembers(){
   const count=selectedMembers().length
   const hint=count>128?t('ws.group.tooMany'):!count?t('ws.group.selectBrush'):!$('wsGroupName').value.trim()?t('ws.group.enterName'):'CSP · .sutg'
   $('wsGroupHint').textContent=hint
   $('wsGroupCount').textContent=t('ws.group.count',{count})
   control('sutg').disabled=loading||!count||count>128||!$('wsGroupName').value.trim()
 }
 function renderGroupMembers(keepSelected=false){
   const checked=keepSelected?new Set(selectedMembers()):null
   const current={id:'current',name:recipe.name,date:t('ws.group.currentRecipe'),ready:recipe.tip!=='custom'&&!!recipe.name.trim()}
   const rows=[current,...projects.filter(p=>p.id!==currentVersion)]
   $('wsMembers').innerHTML=rows.map(p=>{
     const isChecked=checked?checked.has(p.id):p.id==='current'
     return `<label class="wsMember" data-tip="${esc(p.ready===false?t('ws.group.needLinkTip'):p.name)}">
       <input type="checkbox" value="${esc(p.id)}" aria-label="${esc(p.name+' '+p.date)}"
         ${p.ready===false?'disabled':isChecked?'checked':''}>
       <span>${esc(p.name)}</span><small>${esc(p.ready===false?t('ws.source.pendingLink'):p.date)}</small>
     </label>`
   }).join('')
   countMembers()
 }
 function groupPicker(){
   $('wsGroupName').value=t('ws.group.defaultName',{name:recipe.name.trim()}).slice(0,96)
   renderGroupMembers(false)
   $('wsGroup').showPopover();$('wsGroupName').focus();$('wsGroupName').select()
 }
 async function fileAction(type){
   if(loading||!active)return
   if(!recipe.name.trim()){$('wsName').focus();throw Error(t('ws.err.enterBrushName'))}
   loading=true;actions()
   const data=dup(recipe),png=data.tip==='custom'?tipData:undefined
   try{
     if(type==='save'){
       const result=await api('workshop_save',{recipe:data,png})
       projects=result.projects
       if(JSON.stringify(recipe)===JSON.stringify(data)&&png===(recipe.tip==='custom'?tipData:undefined)){
         currentVersion=result.id;dirty=false
       }
       versions();sources();notifyKey('ws.msg.versionSaved',{name:result.name},'good')
     }else{
       const format=type==='sutg'?'sutg':type==='png'?'png':data.tip==='custom'?'abr':'sut'
       const extra=type==='sutg'?{groupName:$('wsGroupName').value,selected:selectedMembers()}:{}
       const result=await api('workshop_export',{recipe:data,png,format,...extra})
       if(type==='sutg')$('wsGroup').hidePopover()
       prepared=true;notifyKey('ws.msg.exportedFile',{file:result.file},'good')
       control('reveal').dataset.detail=result.folder
       try{await api('workshop_reveal')}catch{toast(t('ws.msg.savedToFolder',{folder:result.folder}))}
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
 function variantLabel(choice,data){
   return choice.changed.map(k=>t(groups.find(g=>g[0]===k)[1])+' · '+(data.groups.includes(k)?'B':'A')).join(t('ws.variantSep'))
 }
 function localizeCompare(){
   const base=$('wsBaseline')
   if(base){
     base.setAttribute('aria-label',t('ws.compare.currentStrokeAria'))
     const head=base.previousElementSibling?.querySelector('span')
     if(head)head.textContent=t('ws.compare.currentRecipe')
   }
   comparisons.forEach((option,i)=>{
     const label=variantLabel(option.choice,option.data)
     const span=option.row.querySelector('.wsVariantHead span')
     if(span)span.textContent=label
     const button=option.row.querySelector('button')
     if(button){
       button.setAttribute('aria-label',t('ws.compare.applyAria',{index:i+1,label}))
       button.dataset.tip=label
     }
   })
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
     const label=variantLabel(choice,data)
     const row=document.createElement('div')
     row.className='wsVariant'
     row.innerHTML=`<div class="wsVariantHead"><b>${String(i+1).padStart(2,'0')}</b><span>${esc(label)}</span></div>
       <button type="button" aria-label="${esc(t('ws.compare.applyAria',{index:i+1,label}))}" data-act="ws-pick-${i}" data-tip="${esc(label)}" disabled>
        <canvas aria-hidden="true"></canvas>${icon('check')}
       </button>`
     frag.append(row)
     comparisons.push({row,data,choice,signature,png})
   }
   list.append(frag)
   if(!popup.matches(':popover-open'))popup.showPopover()
   if(variants.length%2){
     const ref=document.createElement('div')
     ref.className='wsVariant'
     ref.innerHTML=`<div class="wsVariantHead"><span>${esc(t('ws.compare.currentRecipe'))}</span></div><canvas id="wsBaseline" aria-label="${esc(t('ws.compare.currentStrokeAria'))}"></canvas>`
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
   if(JSON.stringify(recipe)!==choice.signature||tipData!==choice.png)throw Error(t('ws.compare.errChanged'))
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
     if(recipe.registered||recipe.tip!=='source')throw Error(t('ws.err.combineTipsNeedSource'))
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
 function rerenderLocale(){
   if(!$('wsBar'))return
   localizeChrome()
   if(!active)return
   if(feedbackSpec)feedback=t(feedbackSpec.key,feedbackSpec.vars)
   versions();sources();genes();inspector();actions();renderStatus()
   if(!recipe.name)$('paintName').textContent=t('ws.title')
   if(info)drawStrip()
   else $('wsStrip').setAttribute('aria-label',t('ws.strip.aria'))
   if(picker&&$('wsLibrary').matches(':popover-open')){
     $('wsLibraryTitle').textContent=t(materialLabels[picker.slot])
     selectionState()
     if(!picker.busy)loadMaterials(picker.offset)
   }
   if($('wsGroup').matches(':popover-open'))renderGroupMembers(true)
   if($('wsCompare').matches(':popover-open'))localizeCompare()
 }
 window.I18N?.onChange?.(rerenderLocale)
 async function open(){
   if(active)return
   if(!$('wsBar'))build()
   else localizeChrome()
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
     if(base!=='round')recipe.name=t('ws.copyName',{name:donorName(base)}).slice(0,96)
     if(partner)recipe.groups=['tip','texture']
     tipData='';original='';currentVersion='';redo=[];info=null;side='hybrid';tab='shape';await paintTip('')
     sampleBook=null;sampleList()
   }
   active=true;filter='';$('wsSearch').value='';$('wsName').value=recipe.name
   panel.dataset.drawer='';feedback='';feedbackKind='';feedbackSpec=null
   pad.enterWorkshop(sizeFromPad,colorChanged);sources();genes();actions();notify();versions()
   $('wsName').focus({preventScroll:true});$('wsName').select()
   await Promise.all([update(),api('workshop_list').then(r=>{projects=r.projects;versions();sources()}).catch(error)])
 }
 return {get active(){return active},open,close,shortcut}
}
