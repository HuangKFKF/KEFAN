#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path
from xml.sax.saxutils import escape
import zipfile


SLIDE_W = 9144000
SLIDE_H = 6858000


def emu(inches: float) -> int:
    return int(inches * 914400)


def text_shape(shape_id: int, name: str, x: int, y: int, w: int, h: int, paragraphs: list[str], font_size: int = 2400, bold: bool = False) -> str:
    paras_xml = []
    for i, para in enumerate(paragraphs):
        if para.startswith("• "):
            text = escape(para[2:])
            lvl = ' lvl="0"'
            bullet = '<a:buChar char="•"/>'
        else:
            text = escape(para)
            lvl = ""
            bullet = '<a:buNone/>' if i > 0 else '<a:buNone/>'
        paras_xml.append(
            f"""
      <a:p{lvl}>
        <a:pPr marL="342900" indent="-171450">{bullet}</a:pPr>
        <a:r>
          <a:rPr lang="zh-CN" sz="{font_size}"{" b=\"1\"" if bold else ""}/>
          <a:t>{text}</a:t>
        </a:r>
        <a:endParaRPr lang="zh-CN" sz="{font_size}"/>
      </a:p>"""
        )
    return f"""
    <p:sp>
      <p:nvSpPr>
        <p:cNvPr id="{shape_id}" name="{escape(name)}"/>
        <p:cNvSpPr txBox="1"/>
        <p:nvPr/>
      </p:nvSpPr>
      <p:spPr>
        <a:xfrm>
          <a:off x="{x}" y="{y}"/>
          <a:ext cx="{w}" cy="{h}"/>
        </a:xfrm>
        <a:prstGeom prst="rect"><a:avLst/></a:prstGeom>
        <a:noFill/>
        <a:ln><a:noFill/></a:ln>
      </p:spPr>
      <p:txBody>
        <a:bodyPr wrap="square" rtlCol="0" anchor="t"/>
        <a:lstStyle/>
        {''.join(paras_xml)}
      </p:txBody>
    </p:sp>"""


def slide_xml(title: str, bullets: list[str]) -> str:
    title_shape = text_shape(
        2, "Title", emu(0.6), emu(0.35), emu(8.5), emu(0.8), [title], font_size=2800, bold=True
    )
    body_shape = text_shape(
        3, "Content", emu(0.75), emu(1.35), emu(8.2), emu(5.5), bullets, font_size=1900
    )
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
       xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
       xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm>
          <a:off x="0" y="0"/>
          <a:ext cx="0" cy="0"/>
          <a:chOff x="0" y="0"/>
          <a:chExt cx="0" cy="0"/>
        </a:xfrm>
      </p:grpSpPr>
      {title_shape}
      {body_shape}
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>"""


def build_pptx(output_path: Path, slides: list[tuple[str, list[str]]]) -> None:
    created = dt.datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

    content_types = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
  <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
  {''.join(f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>' for i in range(1, len(slides)+1))}
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>"""

    core = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
    xmlns:dc="http://purl.org/dc/elements/1.1/"
    xmlns:dcterms="http://purl.org/dc/terms/"
    xmlns:dcmitype="http://purl.org/dc/dcmitype/"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
  <dc:title>检测任务可视化阶段汇报</dc:title>
  <dc:creator>Codex</dc:creator>
  <cp:lastModifiedBy>Codex</cp:lastModifiedBy>
  <dcterms:created xsi:type="dcterms:W3CDTF">{created}</dcterms:created>
  <dcterms:modified xsi:type="dcterms:W3CDTF">{created}</dcterms:modified>
</cp:coreProperties>"""

    app = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
    xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
  <Application>Microsoft Office PowerPoint</Application>
  <Slides>{len(slides)}</Slides>
  <Notes>0</Notes>
  <HiddenSlides>0</HiddenSlides>
  <MMClips>0</MMClips>
  <PresentationFormat>On-screen Show (4:3)</PresentationFormat>
  <SharedDoc>false</SharedDoc>
  <HyperlinkBase></HyperlinkBase>
  <AppVersion>16.0000</AppVersion>
</Properties>"""

    presentation = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:sldMasterIdLst>
    <p:sldMasterId id="2147483648" r:id="rId1"/>
  </p:sldMasterIdLst>
  <p:sldIdLst>
    {''.join(f'<p:sldId id="{256+i}" r:id="rId{i+2}"/>' for i in range(len(slides)))}
  </p:sldIdLst>
  <p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}"/>
  <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>"""

    pres_rels = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
  {''.join(f'<Relationship Id="rId{i+2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i+1}.xml"/>' for i in range(len(slides)))}
</Relationships>"""

    slide_master = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld name="Slide Master">
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
      </p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst>
    <p:sldLayoutId id="2147483649" r:id="rId1"/>
  </p:sldLayoutIdLst>
  <p:txStyles>
    <p:titleStyle><a:lvl1pPr algn="l"/></p:titleStyle>
    <p:bodyStyle><a:lvl1pPr marL="342900" indent="-171450"/></p:bodyStyle>
    <p:otherStyle><a:defPPr/></p:otherStyle>
  </p:txStyles>
</p:sldMaster>"""

    slide_master_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>"""

    slide_layout = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
    xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"
    type="blank" preserve="1">
  <p:cSld name="Blank">
    <p:spTree>
      <p:nvGrpSpPr>
        <p:cNvPr id="1" name=""/>
        <p:cNvGrpSpPr/>
        <p:nvPr/>
      </p:nvGrpSpPr>
      <p:grpSpPr>
        <a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
      </p:grpSpPr>
    </p:spTree>
  </p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>"""

    slide_layout_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>"""

    theme = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Office Theme">
  <a:themeElements>
    <a:clrScheme name="Office">
      <a:dk1><a:srgbClr val="000000"/></a:dk1>
      <a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>
      <a:dk2><a:srgbClr val="1F1F1F"/></a:dk2>
      <a:lt2><a:srgbClr val="F6F7F9"/></a:lt2>
      <a:accent1><a:srgbClr val="4F81BD"/></a:accent1>
      <a:accent2><a:srgbClr val="C0504D"/></a:accent2>
      <a:accent3><a:srgbClr val="9BBB59"/></a:accent3>
      <a:accent4><a:srgbClr val="8064A2"/></a:accent4>
      <a:accent5><a:srgbClr val="4BACC6"/></a:accent5>
      <a:accent6><a:srgbClr val="F79646"/></a:accent6>
      <a:hlink><a:srgbClr val="0000FF"/></a:hlink>
      <a:folHlink><a:srgbClr val="800080"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="Office">
      <a:majorFont>
        <a:latin typeface="Aptos Display"/>
        <a:ea typeface="Microsoft YaHei"/>
        <a:cs typeface="Arial"/>
      </a:majorFont>
      <a:minorFont>
        <a:latin typeface="Aptos"/>
        <a:ea typeface="Microsoft YaHei"/>
        <a:cs typeface="Arial"/>
      </a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="Office">
      <a:fillStyleLst>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
      </a:fillStyleLst>
      <a:lnStyleLst>
        <a:ln w="9525" cap="flat" cmpd="sng" algn="ctr">
          <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
          <a:prstDash val="solid"/>
        </a:ln>
      </a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst>
        <a:solidFill><a:schemeClr val="phClr"/></a:solidFill>
      </a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
  <a:objectDefaults/>
  <a:extraClrSchemeLst/>
</a:theme>"""

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("docProps/core.xml", core)
        zf.writestr("docProps/app.xml", app)
        zf.writestr("ppt/presentation.xml", presentation)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)
        zf.writestr("ppt/theme/theme1.xml", theme)

        for idx, (title, bullets) in enumerate(slides, start=1):
            zf.writestr(f"ppt/slides/slide{idx}.xml", slide_xml(title, bullets))
            zf.writestr(
                f"ppt/slides/_rels/slide{idx}.xml.rels",
                """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>""",
            )


def build_slides() -> list[tuple[str, list[str]]]:
    return [
        (
            "检测任务可视化阶段汇报",
            [
                "• 汇报内容：分类任务结果、交互式调试器、Docker 问题、检测任务可视化困境",
                "• 当前阶段重点：检测模型为什么难以直接适配 TimeVis",
                "• 核心结论：问题主要出在检测特征与分类语义不一致",
            ],
        ),
        (
            "1. 分类任务可视化结果",
            [
                "• 分类任务的 TimeVis 链路已经基本跑通，前后端可以稳定读取各 epoch 的二维嵌入与背景图",
                "• 在分类数据集上，样本点与背景区域整体一致，能够反映类别结构随训练的演化",
                "• 说明原始 TimeVis 框架在“样本固定、特征维度稳定”的分类任务中是成立的",
            ],
        ),
        (
            "2. 交互式调试器搭建结果",
            [
                "• 前端已具备任务选择、epoch 切换、样本点悬停/点击、结果展示等基本交互能力",
                "• 后端已完成嵌入数据读取、指标接口、部分样本查询接口与可视化数据组织",
                "• 系统已具备“训练结果展示 + 交互分析”的雏形，但检测任务的数据结构仍不稳定",
            ],
        ),
        (
            "3. Docker 封装后的运行问题",
            [
                "• 依赖完整性问题：WebSocket 支持库、图形后端与部分 Python 包在容器中容易缺失",
                "• 离线环境问题：YOLO 默认尝试联网检查或下载预训练资源，影响容器内稳定执行",
                "• 路径映射问题：数据卷挂载、结果输出目录和前后端配置在容器内仍需进一步规范",
            ],
        ),
        (
            "4. 检测任务的第一个结构性问题",
            [
                "• 不同 epoch 中检测到的实例框数量、位置和类别分布都不一致",
                "• 因此原始 TimeVis 依赖的“固定样本集合”假设被破坏，时空拓扑结构无法直接构建",
                "• 这说明分类任务的 TimeVis 不能原封不动迁移到检测任务",
            ],
        ),
        (
            "5. 当前解决方案：Ground Truth Anchoring",
            [
                "• 采用 ground truth anchoring：以真实标注框作为固定锚点，在每个 epoch 上对同一批实例做 RoI Align",
                "• 这样可以建立跨 epoch 一致的实例索引，至少先解决“实例身份不稳定”的问题",
                "• 这一步说明检测任务在结构上已经能够继续运行 TimeVis",
            ],
        ),
        (
            "6. 特征提取实验与当前发现",
            [
                "• 已尝试的特征来源：neck_p4、cls_head 多尺度混合、cls_head_p3 / p4 / p5 单尺度特征",
                "• 当前结果表明：P3 分支相对最好，P4 次之，P5 最差，但整体 silhouette 仍然偏低甚至为负",
                "• 说明检测特征中仍混有大量空间位置、尺度、框几何形状和背景上下文信息",
            ],
        ),
        (
            "7. 当前两大核心困境",
            [
                "• 背景上色问题：分类任务中的逆投影 + 代理分类器机制无法直接迁移到检测任务",
                "• 语义特征问题：当前检测特征仍然是语义、空间与几何信息高度耦合的混合表征",
                "• 即使做了 GT 对齐、单尺度选择和 RoI 缩放，也还没有得到足够纯净的语义空间",
            ],
        ),
        (
            "8. 下一步方向与待讨论问题",
            [
                "• 是否继续以“类别聚类”作为检测可视化的主要目标，还是调整为实例演化/尺度结构分析",
                "• 是否继续做特征处理与解耦，例如 P3 基础上的 RoI 收缩、语义投影头、语义-几何解耦邻近",
                "• 是否需要改造 TimeVis 本身，使其成为面向检测实例的可视化框架",
            ],
        ),
    ]


def build_markdown(slides: list[tuple[str, list[str]]]) -> str:
    lines = []
    for idx, (title, bullets) in enumerate(slides, start=1):
        lines.append(f"# {idx}. {title}")
        lines.append("")
        for bullet in bullets:
            lines.append(f"- {bullet[2:] if bullet.startswith('• ') else bullet}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="生成检测任务阶段汇报 PPT")
    parser.add_argument("--output", type=str, default="检测任务可视化阶段汇报.pptx")
    parser.add_argument("--notes", type=str, default="检测任务可视化阶段汇报.md")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    ppt_path = root / args.output
    notes_path = root / args.notes

    slides = build_slides()
    build_pptx(ppt_path, slides)
    notes_path.write_text(build_markdown(slides), encoding="utf-8")

    sys.stdout.buffer.write((str(ppt_path) + "\n").encode("utf-8", errors="ignore"))
    sys.stdout.buffer.write((str(notes_path) + "\n").encode("utf-8", errors="ignore"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
