"""Column allowlist observed in CSP 5.1 single drawing-tool exports (format 145).

Only brush columns are in scope. These are names and SQLite affinities, no
template brushes, asset data or SQL from an imported file.
"""

MANAGER = """
    ToolType Version RootUuid:b CurrentNodeUuid:b MaxVariantID CommonVariantID ObjectNodeUuid:b
    PressureGraph:x SavedCount PressureGraphInitialized UsePressureFile
"""

NODE = """
    NodeUuid:b NodeName:t NodeShortCutKey NodeLock NodeInputOp NodeOutputOp NodeRangeOp NodeIcon
    NodeIconColor NodeHidden NodeInstalledState NodeInstalledVersion NodeHideByGrade
    NodeDefaultIdentifier NodeMaterialIDExists NodeMaterialContentID NodeMaterialUuid:t
    NodeNextUuid:b NodeFirstChildUuid:b NodeSelectedUuid:b NodeVariantID NodeInitVariantID
    NodeCustomIcon:x
"""

VARIANT = """
    VariantID VariantShowSeparator VariantShowParam:b Opacity AntiAlias CompositeMode
    FlickerReduction FlickerReductionBySpeed FlickerReductionBySpeedType Stickness TextureImage:x
    TextureCompositeMode TextureReverseDensity TextureStressDensity TextureScale2:r TextureRotate:r
    TextureBrightness TextureContrast BrushSize:r BrushSizeUnit BrushSizeEffector:b
    BrushSizeSyncViewScale BrushAtLeast1Pixel BrushOpacityEffector:b BrushFlow BrushFlowEffector:b
    BrushAdjustFlowByInterval BrushHardness BrushInterval:r BrushIntervalEffector:b
    BrushAutoIntervalType BrushContinuousPlot BrushThickness BrushThicknessEffector:b
    BrushVerticalThicknes BrushRotation:r BrushRotationEffector BrushRotationRandomScale
    BrushRotationInSpray:r BrushRotationEffectorInSpray BrushRotationRandomInSpray
    BrushUsePatternImage BrushPatternImageArray:x BrushPatternOrderType BrushPatternOrderType2
    BrushPatternReverseHorizontal BrushPatternReverseVertical BrushPatternNameVersion
    TextureForPlot TextureDensity TextureDensityEffector:b BrushUseWaterColor BrushUseWaterColor2
    BrushWaterColor BrushMixColor BrushMixColorEffector:b BrushColorMixingMode BrushLMSLinearity
    BrushMixAlpha BrushMixAlphaEffector:b BrushMixColorExtension BrushBlurKind BrushBlurLinkSize
    BrushBlur:r BrushBlurUnit BrushBlurEffector:b BrushChangePatternColor BrushHueChange
    BrushHueChangeEffector:b BrushSaturationChange BrushSaturationChangeEffector:b BrushValueChange
    BrushValueChangeEffector:b BrushSubColor BrushSubColorEffector:b BrushChangeStrokeColor
    BrushStrokeHueChange BrushStrokeSaturationChange BrushStrokeValueChange BrushStrokeSubColor
    BrushChangeColorTarget BrushRibbon BrushBlendPatternByDarken BrushUseSpray BrushSpraySize:r
    BrushSpraySizeUnit BrushSpraySizeEffector:b BrushSpraySizeSyncBrushSize BrushSprayDensity
    BrushSprayDensityEffector:b BrushSprayBias BrushSprayUseFixedPoint BrushSprayFixedPointArray:x
    BrushUseRevision BrushRevision BrushRevisionBySpeed BrushRevisionByViewScale
    BrushRevisionBezier BrushInOutTarget:b BrushInOutType BrushInOutBySpeed BrushUseIn
    BrushInLength:r BrushInLengthUnit BrushInRatio:r BrushUseOut BrushOutLength:r
    BrushOutLengthUnit BrushOutRatio:r BrushSharpenCorner BrushUseWaterEdge BrushWaterEdgeRadius:r
    BrushWaterEdgeRadiusUnit BrushWaterEdgeStyle BrushWaterEdgeAlphaPower BrushWaterEdgeValuePower
    BrushWaterEdgeStrength BrushWaterEdgeVividness BrushWaterEdgeAfterDrag BrushWaterEdgeBlur:r
    BrushWaterEdgeBlurUnit BrushUseVectorEraser BrushVectorEraserType
    BrushVectorEraserReferAllLayer BrushEraseAllLayer BrushEnableSnap BrushUseVectorMagnet
    BrushVectorMagnetPower BrushUseReferLayer BrushAdjustVelocity BrushQuality UseDualBrush
    DualBrushCompositeMode ChangeRGBByDual SyncDualBrushSize DualAntiAlias DualSize:r DualSizeUnit
    DualSizeEffector:b DualFlow DualFlowEffector:b DualAdjustFlowByInterval DualHardness
    DualInterval:r DualIntervalEffector:b DualAutoIntervalType DualContinuousPlot DualThickness
    DualThicknessEffector:b DualVerticalThicknes DualRotation:r DualRotationEffector
    DualRotationRandomScale DualRotationInSpray:r DualRotationEffectorInSpray
    DualRotationRandomInSpray DualUsePatternImage DualPatternImageArray:x DualPatternOrderType
    DualPatternReverseHorizontal DualPatternReverseVertical DualTextureImage:x
    DualTextureCompositeMode DualTextureReverseDensity DualTextureStressDensity DualTextureScale:r
    DualTextureRotate:r DualTextureBrightness DualTextureContrast DualTextureForPlot
    DualTextureDensity DualTextureDensityEffector:b DualRibbon DualBlendPatternByDarken
    DualBlendPatternByDarken2 DualUseSpray DualSpraySize:r DualSpraySizeUnit
    DualSpraySizeEffector:b DualSpraySizeSyncBrushSize DualSprayDensity DualSprayDensityEffector:b
    DualSprayBias DualSprayUseFixedPoint DualSprayFixedPointArray:x FillReferVectorCenter
    FillUseExpand FillExpandLength:r FillExpandLengthUnit FillExpandType FillColorMargin:r
"""

MATERIALFILE = """
    InstallFolder OriginalPath:t OldMaterial FileData:b CatalogPath:t MaterialUuid:t
"""


def _columns(text):
    types = {"": "INTEGER", "r": "REAL", "b": "BLOB", "t": "TEXT", "x": ""}
    return {k: types[t] for k, _, t in (token.partition(":") for token in text.split())}


TABLES = {name: _columns(columns) for name, columns in (
    ("Manager", MANAGER), ("Node", NODE), ("Variant", VARIANT), ("MaterialFile", MATERIALFILE),
)}
