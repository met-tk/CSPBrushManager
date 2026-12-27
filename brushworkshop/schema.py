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


def brush_defaults():
    """A complete round drawing tool. CSP expects values even for disabled groups.

    Types and control IDs come from registering our own synthetic ABR in CSP.
    Construct the records explicitly so no library brush or file is bundled.
    """
    import struct
    values = {key: 0 for key, kind in TABLES['Variant'].items()
              if kind in ('INTEGER', 'REAL') and key != 'VariantID'}
    values.update(
        Opacity=100, AntiAlias=2, FlickerReduction=2, FlickerReductionBySpeed=1,
        FlickerReductionBySpeedType=1, TextureScale2=100., TextureDensity=50,
        BrushSize=32., BrushFlow=100, BrushHardness=100, BrushInterval=10.,
        BrushAutoIntervalType=2, BrushThickness=100, BrushRotationEffector=3,
        BrushRotationRandomScale=100, BrushRotationEffectorInSpray=1,
        BrushRotationRandomInSpray=100, BrushPatternNameVersion=1, BrushMixColor=30,
        BrushMixAlpha=50, BrushMixColorExtension=10, BrushBlur=5., BrushChangeColorTarget=1,
        BrushSpraySize=2., BrushSprayDensity=5, BrushRevision=10, BrushRevisionBySpeed=1,
        BrushRevisionByViewScale=1, BrushInOutBySpeed=1, BrushUseIn=1, BrushInLength=20.,
        BrushInRatio=30., BrushUseOut=1, BrushOutLength=20., BrushOutRatio=30.,
        BrushWaterEdgeRadius=3., BrushWaterEdgeAlphaPower=20, BrushWaterEdgeStrength=100,
        BrushWaterEdgeVividness=50, BrushVectorEraserReferAllLayer=1, BrushEnableSnap=1,
        BrushVectorMagnetPower=30, BrushAdjustVelocity=1, DualBrushCompositeMode=1,
        DualAntiAlias=2, DualSize=30., DualFlow=100, DualAdjustFlowByInterval=1,
        DualHardness=100, DualInterval=10., DualAutoIntervalType=2, DualThickness=100,
        DualRotationEffector=3, DualRotationRandomScale=100, DualRotationEffectorInSpray=1,
        DualRotationRandomInSpray=100, DualTextureScale=100., DualTextureDensity=50,
        DualSpraySize=2., DualSprayDensity=1, FillExpandLength=10., FillExpandType=2,
        FillColorMargin=10.,
    )
    # Size, opacity, density and stabilization on the tool properties palette.
    shown = (1000, 10, 1020, 40)
    values['VariantShowParam'] = struct.pack('>3I', 12, len(shown), 4) + struct.pack('>4I', *shown)
    targets = (112, 1001, 1021, 1041, 1051, 1082, 1084, 1093, 1100, 1104, 1106,
               1108, 1132, 1134, 50112, 51001, 51021, 51041, 51051, 51132, 51134)
    values['BrushInOutTarget'] = struct.pack('>3I', 12, len(targets), 12) + b''.join(
        struct.pack('>3I', key, 0, 0) for key in targets)
    for key, typ in TABLES['Variant'].items():
        if typ == 'BLOB' and key.endswith('Effector'):
            color = key in ('BrushHueChangeEffector', 'BrushSaturationChangeEffector',
                            'BrushValueChangeEffector')
            values[key] = struct.pack('>6Ii5I', 48, 240, 128 if color else 0, 0, 100, 0,
                                      -100 if color else 0, 0, 0, 0, 500, 0)
    return values
