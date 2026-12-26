---
name: CSP 笔刷管理器
description: 在深灰工作台上按工具和分组浏览、比较、整理笔刷。
colors:
  base: "#222326"
  panel: "#2b2c30"
  line: "#18191b"
  ink: "#edeef1"
  dim: "#b2b5bd"
  select: "#46546d"
  blue: "#b7d5ff"
  teal: "#88d5ba"
  warn: "#edbf89"
  danger: "#ffad9d"
typography:
  title:
    fontSize: "16px"
    fontWeight: 600
    lineHeight: 1.45
  body:
    fontFamily: '"Segoe UI Variable", "Microsoft YaHei UI", "Yu Gothic UI", sans-serif'
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontSize: "12px"
    fontWeight: 400
rounded:
  group: "3px"
  button: "5px"
  field: "6px"
  dialog: "10px"
spacing:
  tight: "3px"
  small: "8px"
  panel: "16px"
components:
  button-icon:
    size: "31px"
    rounded: "{rounded.button}"
  button-primary:
    backgroundColor: "{colors.blue}"
    textColor: "#172332"
    rounded: "{rounded.button}"
  button-danger:
    textColor: "{colors.danger}"
    rounded: "{rounded.button}"
  search:
    height: "32px"
    rounded: "{rounded.field}"
    padding: "0 10px"
  tool:
    width: "36px"
    height: "35px"
    rounded: "4px"
  tooltip:
    backgroundColor: "#161719"
    textColor: "#f2f3f6"
    rounded: "{rounded.field}"
    padding: "8px 11px"
---

# CSP 笔刷管理器

## Overview

**CSP 深灰笔触工作台**

画师先从左侧工具栏选工具，再在上方分组中找笔。工作区把最多的空间留给笔触，右侧按需展开工具属性。

保留 CSP 的分组顺序和图标底色。状态集中在选区、预览标记和底栏，操作说明随悬停或键盘焦点出现。

- 竖排工具与多行分组
- 笔触在上，名称在下
- 深灰底、蓝灰选区和细分隔线

## Colors

**分组色与选区色分开。** 分组原色只铺在图标后，蓝灰底标识当前分组和所选笔刷。

浅蓝突出主操作和键盘焦点。青绿色实心点表示原生预览，空心圆表示模拟预览。写入受限用琥珀色，破坏性操作用珊瑚红。

## Typography

按系统字体顺序显示中、日、英混排名。属性标题用半粗体，网格名称居中，列表名称靠左。计数与参数使用等宽数字，长名称截断后可悬停查看完整路径。

## Layout

顶栏（54px）和底栏（30px）固定。左侧工具栏（50px）独立滚动，分组树按需展开。中间的分组自动换行，笔触网格按可用宽度分列。列表模式让笔触与名称并排。

窗口不足 1080px 时，工具属性改为右侧抽屉。不足 840px 时，分组树改为左侧抽屉。中间区域不超过 440px 时，工具栏分行，笔触保留两列。

## Elevation & Depth

**浮层才投影。** 固定面板用明暗和细线分隔，提示、抽屉和对话框才使用外投影。

## Shapes

笔触单元紧密相接，分组和按钮略带圆角。SVG 使用圆线帽与圆转角，常规图标（18px）小于工具栏图标（22px）。

## Components

- **笔触**按原始顺序排列。当前项以底色标明，多选另有勾选框。拖放用插入线或目标轮廓指明落点。
- **工具属性**展示放大的笔触、参数、笔尖与纹理。素材缩略图保持原色，可单独放大。
- **试画板**悬浮于笔刷库右下，打开时仍可换笔。标题栏用于拖动，右下角用于缩放。画纸默认暖白，可切换深灰。底部曲线图标显示校正关系，绿色压力条与数值同步变化，读取异常时用暖色标记线性回退。
- **功能提示**首行放动作和快捷键，次行说明效果或禁用原因。鼠标悬停 360ms、键盘聚焦 190ms 后出现。竖排工具的提示靠右，其他提示在下方，空间不足时翻到上方。

## Do's and Don'ts

- 为纯图标操作提供无障碍名称、可见焦点和功能提示。
- 切换预览底色时同步更新笔触网格、列表和工具属性，保留笔触透明度。
- 不要把操作文字放进按钮，也不要用字符代替 SVG 图标。
- 不要给每支笔刷添加独立投影、大圆角或装饰色。
