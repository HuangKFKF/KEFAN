#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path


OUT_DIR = Path(__file__).resolve().parent.parent / "report_assets"


def wrap_svg(title: str, body: str, width: int = 1600, height: int = 900) -> str:
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <style>
      .title {{ font: 700 34px 'Microsoft YaHei', 'PingFang SC', sans-serif; fill: #14213d; }}
      .label {{ font: 600 22px 'Microsoft YaHei', 'PingFang SC', sans-serif; fill: #14213d; }}
      .text {{ font: 400 20px 'Microsoft YaHei', 'PingFang SC', sans-serif; fill: #2b2d42; }}
      .small {{ font: 400 18px 'Microsoft YaHei', 'PingFang SC', sans-serif; fill: #4a4e69; }}
      .box {{ fill: #f8f9fb; stroke: #8d99ae; stroke-width: 2; rx: 22; ry: 22; }}
      .accent {{ fill: #edf2ff; stroke: #4361ee; stroke-width: 2; rx: 22; ry: 22; }}
      .warn {{ fill: #fff4e6; stroke: #f77f00; stroke-width: 2; rx: 22; ry: 22; }}
      .ok {{ fill: #eefbf3; stroke: #2a9d8f; stroke-width: 2; rx: 22; ry: 22; }}
      .arrow {{ stroke: #6c757d; stroke-width: 4; fill: none; marker-end: url(#arrow); }}
      .thin {{ stroke: #adb5bd; stroke-width: 3; fill: none; marker-end: url(#arrow); }}
      .dashed {{ stroke-dasharray: 10 8; }}
    </style>
    <marker id="arrow" markerWidth="14" markerHeight="14" refX="11" refY="7" orient="auto">
      <path d="M0,0 L14,7 L0,14 z" fill="#6c757d"/>
    </marker>
  </defs>
  <rect width="{width}" height="{height}" fill="#ffffff"/>
  <text x="60" y="70" class="title">{title}</text>
  {body}
</svg>"""


def save(name: str, content: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / name).write_text(content, encoding="utf-8")


def diagram_prediction_vs_gt() -> str:
    body = """
  <rect x="70" y="130" width="650" height="680" class="warn"/>
  <text x="95" y="175" class="label">Route A: predicted boxes at each epoch</text>
  <rect x="100" y="220" width="170" height="90" class="box"/>
  <text x="132" y="272" class="label">Epoch 1</text>
  <text x="118" y="300" class="small">12 detected boxes</text>
  <rect x="100" y="370" width="170" height="90" class="box"/>
  <text x="126" y="422" class="label">Epoch 16</text>
  <text x="114" y="450" class="small">31 detected boxes</text>
  <rect x="100" y="520" width="170" height="90" class="box"/>
  <text x="126" y="572" class="label">Epoch 30</text>
  <text x="114" y="600" class="small">27 detected boxes</text>
  <path d="M270 265 L420 265" class="arrow"/>
  <path d="M270 415 L420 415" class="arrow"/>
  <path d="M270 565 L420 565" class="arrow"/>
  <rect x="430" y="215" width="250" height="430" class="warn"/>
  <text x="456" y="260" class="label">Problem</text>
  <text x="454" y="310" class="text">• point count changes</text>
  <text x="454" y="350" class="text">• identity changes</text>
  <text x="454" y="390" class="text">• points appear/disappear</text>
  <text x="454" y="430" class="text">• temporal edges break</text>
  <text x="454" y="500" class="label">Result:</text>
  <text x="454" y="542" class="text">raw TimeVis cannot be</text>
  <text x="454" y="576" class="text">directly used for detection</text>

  <rect x="820" y="130" width="700" height="680" class="ok"/>
  <text x="845" y="175" class="label">Route B: GT anchoring</text>
  <rect x="860" y="225" width="210" height="120" class="accent"/>
  <text x="895" y="275" class="label">Ground truth boxes</text>
  <text x="905" y="310" class="small">same object set</text>
  <text x="903" y="336" class="small">for all epochs</text>
  <path d="M1070 285 L1185 285" class="arrow"/>
  <rect x="1195" y="205" width="270" height="160" class="box"/>
  <text x="1238" y="255" class="label">RoI Align at Epoch 1</text>
  <text x="1248" y="295" class="small">feature vector for instance i</text>
  <path d="M1070 435 L1185 435" class="arrow"/>
  <rect x="1195" y="355" width="270" height="160" class="box"/>
  <text x="1230" y="405" class="label">RoI Align at Epoch 16</text>
  <text x="1248" y="445" class="small">same instance i again</text>
  <path d="M1070 585 L1185 585" class="arrow"/>
  <rect x="1195" y="505" width="270" height="160" class="box"/>
  <text x="1230" y="555" class="label">RoI Align at Epoch 30</text>
  <text x="1248" y="595" class="small">same instance i again</text>
  <path d="M965 345 L965 395" class="thin"/>
  <path d="M965 495 L965 545" class="thin"/>
  <text x="856" y="420" class="label">stable instance identity</text>
  <text x="848" y="710" class="text">This solves the topology-construction problem:</text>
  <text x="848" y="748" class="text">TimeVis can now connect the same instance across epochs.</text>
"""
    return wrap_svg("Detection task: why GT anchoring is necessary", body)


def diagram_feature_sources() -> str:
    body = """
  <rect x="80" y="145" width="1440" height="690" class="box"/>
  <text x="110" y="195" class="label">YOLO detection feature extraction path</text>

  <rect x="120" y="280" width="220" height="110" class="accent"/>
  <text x="175" y="335" class="label">Input image</text>

  <rect x="420" y="250" width="280" height="150" class="box"/>
  <text x="505" y="315" class="label">Backbone</text>
  <text x="474" y="352" class="small">shared visual encoding</text>

  <rect x="810" y="230" width="300" height="190" class="warn"/>
  <text x="890" y="290" class="label">Neck / FPN / PAN</text>
  <text x="862" y="335" class="small">contains semantic + spatial +</text>
  <text x="905" y="365" class="small">scale information</text>
  <text x="900" y="400" class="label">neck_p4</text>

  <rect x="1210" y="180" width="250" height="120" class="accent"/>
  <text x="1270" y="232" class="label">Cls Head P3</text>
  <text x="1266" y="265" class="small">small objects</text>
  <rect x="1210" y="330" width="250" height="120" class="accent"/>
  <text x="1270" y="382" class="label">Cls Head P4</text>
  <text x="1260" y="415" class="small">medium objects</text>
  <rect x="1210" y="480" width="250" height="120" class="accent"/>
  <text x="1270" y="532" class="label">Cls Head P5</text>
  <text x="1268" y="565" class="small">large objects</text>

  <path d="M340 335 L420 325" class="arrow"/>
  <path d="M700 325 L810 325" class="arrow"/>
  <path d="M1110 280 L1210 240" class="arrow"/>
  <path d="M1110 325 L1210 390" class="arrow"/>
  <path d="M1110 370 L1210 540" class="arrow"/>

  <rect x="250" y="560" width="760" height="200" class="ok"/>
  <text x="285" y="615" class="label">Experimental feature sources used for RoI Align</text>
  <text x="290" y="660" class="text">• neck_p4: fixed neck layer before detection head</text>
  <text x="290" y="698" class="text">• cls_head: dynamic branch selected by box size (P3 / P4 / P5)</text>
  <text x="290" y="736" class="text">• cls_head_p3 / p4 / p5: single-scale classification branch only</text>
"""
    return wrap_svg("Feature sources used in our experiments", body)


def diagram_roi_shrink() -> str:
    body = """
  <rect x="90" y="160" width="1430" height="640" class="box"/>
  <text x="120" y="210" class="label">RoI Align with different roi_shrink values</text>

  <rect x="150" y="310" width="300" height="300" fill="#f1f3f5" stroke="#adb5bd" stroke-width="2"/>
  <rect x="185" y="345" width="230" height="230" fill="none" stroke="#e63946" stroke-width="5"/>
  <rect x="230" y="390" width="140" height="140" fill="none" stroke="#2a9d8f" stroke-width="5"/>
  <rect x="257" y="417" width="86" height="86" fill="none" stroke="#4361ee" stroke-width="5"/>
  <text x="185" y="645" class="label">same GT box center</text>
  <text x="178" y="680" class="small">different crop scales before RoI Align</text>

  <rect x="540" y="270" width="300" height="120" class="warn"/>
  <text x="605" y="320" class="label">roi_shrink = 1.0</text>
  <text x="585" y="355" class="small">full GT box, more background</text>

  <rect x="540" y="430" width="300" height="120" class="ok"/>
  <text x="605" y="480" class="label">roi_shrink = 0.7</text>
  <text x="573" y="515" class="small">less context, still enough object area</text>

  <rect x="540" y="590" width="300" height="120" class="accent"/>
  <text x="605" y="640" class="label">roi_shrink = 0.5</text>
  <text x="575" y="675" class="small">more semantic focus, risk of over-cropping</text>

  <path d="M450 455 L540 330" class="arrow"/>
  <path d="M450 455 L540 490" class="arrow"/>
  <path d="M450 455 L540 650" class="arrow"/>

  <rect x="960" y="285" width="500" height="390" class="box"/>
  <text x="1000" y="335" class="label">Purpose of roi_shrink</text>
  <text x="998" y="390" class="text">• reduce background leakage</text>
  <text x="998" y="430" class="text">• reduce box-edge geometry cues</text>
  <text x="998" y="470" class="text">• keep the central object region</text>
  <text x="998" y="540" class="label">Trade-off</text>
  <text x="998" y="585" class="text">Too large: semantic + geometry + context mixed</text>
  <text x="998" y="625" class="text">Too small: useful object semantics may be cut away</text>
"""
    return wrap_svg("RoI shrink: why we shrink GT boxes before feature extraction", body)


def diagram_sem_geo_decouple() -> str:
    body = """
  <rect x="80" y="150" width="1440" height="670" class="box"/>
  <text x="110" y="200" class="label">Semantic-geometric decoupling idea</text>

  <rect x="120" y="300" width="260" height="120" class="accent"/>
  <text x="165" y="350" class="label">RoI feature from detector</text>
  <text x="180" y="385" class="small">same GT instance</text>

  <rect x="500" y="210" width="360" height="180" class="ok"/>
  <text x="595" y="270" class="label">Semantic branch</text>
  <text x="548" y="315" class="text">cls head / semantic head / GAP</text>
  <text x="556" y="350" class="text">goal: class-related representation</text>

  <rect x="500" y="470" width="360" height="180" class="warn"/>
  <text x="600" y="530" class="label">Geometric branch</text>
  <text x="555" y="575" class="text">box center, size, ratio, level</text>
  <text x="560" y="610" class="text">goal: structure / scale information</text>

  <path d="M380 360 L500 300" class="arrow"/>
  <path d="M380 360 L500 560" class="arrow"/>

  <rect x="980" y="220" width="430" height="150" class="ok"/>
  <text x="1050" y="280" class="label">Semantic neighborhood graph</text>
  <text x="1030" y="325" class="text">edge weight from semantic similarity</text>

  <rect x="980" y="500" width="430" height="150" class="warn"/>
  <text x="1045" y="560" class="label">Geometric neighborhood graph</text>
  <text x="1027" y="605" class="text">edge weight from geometry similarity</text>

  <path d="M860 300 L980 300" class="arrow"/>
  <path d="M860 560 L980 560" class="arrow"/>

  <text x="980" y="420" class="label">Detection-Adapted TimeVis</text>
  <text x="980" y="455" class="text">use semantic edges as the main topology</text>
  <text x="980" y="485" class="text">use geometric edges as weak regularization</text>
"""
    return wrap_svg("Future direction: semantic and geometric decoupling", body)


def main() -> int:
    save("01_detection_pred_vs_gt_anchor.svg", diagram_prediction_vs_gt())
    save("02_feature_sources_for_roi_align.svg", diagram_feature_sources())
    save("03_roi_shrink_explanation.svg", diagram_roi_shrink())
    save("04_semantic_geometric_decoupling.svg", diagram_sem_geo_decouple())
    print(OUT_DIR)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
