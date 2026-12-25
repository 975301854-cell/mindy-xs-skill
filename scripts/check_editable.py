#!/usr/bin/env python3
"""按默认页序只读检查 PPTX。返回 0 表示无阻断项，1 表示资源缺失或严格模式有提醒，2 表示无法读取。"""
import argparse
import json
import posixpath
import sys
import xml.etree.ElementTree as ET
import zipfile
from urllib.parse import unquote

LIMITS = ("只查本页结构，含隐藏页。文字对象按含非空文字的形状计，表格另计。"
          "图片含本页背景和图片填充。整页按单图边框覆盖至少 90% 页面积估算，忽略旋转和翻转。"
          "不解析母版、版式或图内文字，不验证遮挡、数据能否编辑或内容是否完整。仍需逐页目检和试改。")
EXTERNAL = object()
RASTER = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")


def xml(deck, name):
    root = ET.fromstring(deck.read(name))
    for node in root.iter():
        node.tag = node.tag.rsplit("}", 1)[-1]
    return root


def ref(node, key="id"):
    # p:sldId 同时有普通 id 和指向幻灯片的 r:id。
    return next((v for k, v in node.items() if k.endswith("}" + key)), None)


def relations(deck, part):
    folder, name = posixpath.split(part)
    path = posixpath.join(folder, "_rels", name + ".rels")
    result = {}
    if path in deck.NameToInfo:
        for rel in xml(deck, path):
            target = unquote(rel.get("Target", ""))
            if rel.get("TargetMode") == "External":
                result[rel.get("Id")] = EXTERNAL
                continue
            dest = posixpath.normpath(posixpath.join(folder, target)).lstrip("/")
            if dest in deck.NameToInfo and deck.getinfo(dest).file_size:
                result[rel.get("Id")] = dest
    return result


def pair(node, keys):
    return tuple(int(node.get(k, "0")) for k in keys) if node is not None else (0, 0)


def objects(tree, scale=(1, 1), origin=(0, 0)):
    for obj in tree:
        if obj.tag == "AlternateContent":
            # 只取首选分支，不能把兼容回退图再计一次。
            if len(obj):
                yield from objects(obj[0], scale, origin)
            continue
        if obj.tag not in ("grpSp", "sp", "cxnSp", "pic", "graphicFrame", "contentPart"):
            continue
        prop = obj.find("*/cNvPr")
        if prop is not None and prop.get("hidden") in ("1", "true"):
            continue
        xf = obj.find("xfrm" if obj.tag == "graphicFrame" else "*/xfrm")
        if xf is None or xf.find("ext") is None:
            if obj.tag == "grpSp":
                yield from objects(obj, scale, origin)
            else:
                yield obj, None
            continue
        x, y = pair(xf.find("off"), ("x", "y"))
        w, h = pair(xf.find("ext"), ("cx", "cy"))
        x, y = origin[0] + scale[0] * x, origin[1] + scale[1] * y
        w, h = scale[0] * w, scale[1] * h
        if obj.tag == "grpSp":
            # 组内坐标由 chOff / chExt 映射到页面上。
            u, v = pair(xf.find("chOff"), ("x", "y"))
            a, b = pair(xf.find("chExt"), ("cx", "cy"))
            sx, sy = w / a if a else scale[0], h / b if b else scale[1]
            yield from objects(obj, (sx, sy), (x - sx * u, y - sy * v))
        else:
            yield obj, (x, y, w, h)


def has_text(obj):
    for run in obj.findall("txBody/p/*"):
        if not run.findtext("t", "").strip():
            continue
        if run.find("rPr/noFill") is None and run.find("rPr/solidFill/*/alpha[@val='0']") is None:
            return True
    return False


def chart_data(deck, part):
    if part is None:
        return "missing"
    if part is EXTERNAL:
        return "linked"
    data = xml(deck, part).find(".//externalData")
    if data is None:
        return "unknown"
    source = relations(deck, part).get(ref(data))
    if source is None:
        return "missing"
    if source is EXTERNAL:
        return "linked"
    return "embedded" if source.lower().endswith((".xlsx", ".xlsm", ".xlsb", ".xls", ".ods")) else "unknown"


def inspect_slide(deck, part, page, size):
    slide = xml(deck, part)
    tree = slide.find("cSld/spTree")
    if tree is None:
        raise ValueError(f"第 {page} 页缺少对象树")
    refs = relations(deck, part)
    errors, warnings = [], []
    counts = dict(text_objects=0, pictures=0, connectors=0, tables=0, charts=0)
    data = dict(embedded=0, linked=0, unknown=0, missing=0)
    width, height = size
    items = list(objects(tree))
    bg = slide.find("cSld/bg/bgPr")
    if bg is not None and bg.find("blipFill") is not None:
        items.append((bg, (0, 0, width, height)))
    full, seen = [], 0
    for obj, box in items:
        coverage = 0
        if box:
            x, y, w, h = box
            dx = min(width, x + w) - max(0, x)
            dy = min(height, y + h) - max(0, y)
            if dx < 0 or dy < 0 or (obj.tag != "cxnSp" and (dx == 0 or dy == 0)):
                continue
            coverage = dx * dy / (width * height)
        seen += 1
        counts["text_objects"] += has_text(obj)
        counts["connectors"] += obj.tag == "cxnSp"
        counts["tables"] += len(obj.findall("graphic/graphicData/tbl"))
        for chart in obj.findall("graphic/graphicData/chart"):
            counts["charts"] += 1
            data[chart_data(deck, refs.get(ref(chart)))] += 1
        blips = obj.findall(".//blip")
        if (obj.tag == "pic" or obj.find(".//blipFill") is not None) and not blips:
            errors.append("图片缺少资源引用")
        for blip in blips:
            counts["pictures"] += 1
            # SVG 和兼容位图算同一张图，分别核对引用。
            svg = blip.find(".//svgBlip")
            image_id = ref(blip, "embed") or ref(blip, "link")
            target = refs.get(image_id)
            if svg is not None:
                if image_id and target is None:
                    errors.append(f"第 {counts['pictures']} 张图的兼容资源缺失")
                target = refs.get(ref(svg, "embed"))
            if target is None:
                errors.append(f"第 {counts['pictures']} 张图的引用或资源缺失")
                continue
            if target is EXTERNAL or ref(blip, "link"):
                warnings.append("图片含外链，需核实可用性")
            if obj.tag == "graphicFrame":
                continue
            if box is None:
                warnings.append("缺少本页图片定位，需核对版式和覆盖范围")
            elif coverage >= 0.90:
                raster = target is not EXTERNAL and target.lower().endswith(RASTER)
                full.append("位图" if raster else "图片")
    if data["missing"]:
        errors.append("图表或其数据引用缺失")
    if data["linked"] or data["unknown"]:
        warnings.append("图表含外链或未确认内嵌工作簿，需试改数据")
    if full:
        kind = "位图" if "位图" in full else "图片"
        if counts["text_objects"]:
            warnings.append(f"整页{kind}与原生文字并存，核对底图与叠放文字")
        else:
            warnings.append(f"整页{kind}，未检出原生文字形状，核对是否为预期图版")
    elif not seen:
        warnings.append("疑似空白页，核对版式和母版")
    elif not (counts["text_objects"] or counts["tables"] or counts["charts"]):
        warnings.append("未检出原生文字、表格或图表，核对图版、空白占位和母版")
    return dict(page=page, part=part, hidden=slide.get("show") in ("0", "false"),
                **counts, chart_data=data, full_page_images=full, errors=errors, warnings=warnings)


def audit(filename):
    with zipfile.ZipFile(filename) as deck:
        part = "ppt/presentation.xml"
        doc = xml(deck, part)
        refs = relations(deck, part)
        size = pair(doc.find("sldSz"), ("cx", "cy"))
        ids = doc.findall("sldIdLst/sldId")
        if not ids or min(size) <= 0:
            raise ValueError("缺少有效页序或页面尺寸")
        pages = []
        for index, node in enumerate(ids, 1):
            target = refs.get(ref(node))
            if not isinstance(target, str):
                raise ValueError(f"第 {index} 页引用不可用")
            pages.append(inspect_slide(deck, target, index, size))
        return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=LIMITS)
    parser.add_argument("file", metavar="文件.pptx")
    parser.add_argument("--strict", action="store_true", help="任一复核提醒也返回 1")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出")
    args = parser.parse_args()
    try:
        pages = audit(args.file)
    except (OSError, ValueError, LookupError, ET.ParseError, zipfile.BadZipFile, RuntimeError) as exc:
        msg = f"无法检查文件，{exc}"
        if args.json:
            print(json.dumps({"error": msg}, ensure_ascii=False))
        else:
            print(msg, file=sys.stderr)
        return 2
    errors = sum(len(p["errors"]) for p in pages)
    warnings = sum(len(p["warnings"]) for p in pages)
    if args.json:
        print(json.dumps(dict(pages=pages, errors=errors, warnings=warnings, limits=LIMITS),
                         ensure_ascii=False, indent=2))
    else:
        for p in pages:
            hidden = "（隐藏）" if p["hidden"] else ""
            line = (f"P{p['page']:02d}{hidden}  文字对象 {p['text_objects']}  图片 {p['pictures']}"
                    f"  连接线 {p['connectors']}  表格 {p['tables']}  图表 {p['charts']}")
            if p["charts"]:
                line += "（内嵌工作簿 {embedded}，外链 {linked}，未确认 {unknown}，缺失 {missing}）".format(**p["chart_data"])
            print(line)
            for message in p["errors"]:
                print("  错误  " + message)
            for message in p["warnings"]:
                print("  复核  " + message)
        print(f"共 {len(pages)} 页，{errors} 项错误，{warnings} 项提醒。{LIMITS}")
    return int(bool(errors or (args.strict and warnings)))


if __name__ == "__main__":
    sys.exit(main())
