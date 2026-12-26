#!/usr/bin/env python3
"""按放映顺序检查图片复用、图注对应与构图，可核对同一计划的变体。仅检查 TSV 登记信息。"""
import argparse
import csv
import re
import sys
import unicodedata
from collections import defaultdict
from itertools import zip_longest

REQUIRED = ("page", "layout", "visual", "evidence")
LOCKS = ("copy_lock", "figure_lock")
# 先匹配专门图型，避免将生存曲线等同于普通折线图。
VISUAL_TYPES = (
    ("生存曲线", r"生存曲线|生存分析图|生存率曲线|kaplanmeier|survival(?:curve|plot)|km曲线|kmcurve|kmplot|^km$"),
    ("森林图", r"森林图|估计值区间图|点估计区间图|forestplot|forestchart"),
    ("柱形图", r"柱形|柱状|柱图|条形|条状|条图|横条|竖柱|^(?:柱|条)$|(?:bar|column)s?(?:chart|plot|graph|图|$)"),
    ("时间轴", r"时间轴|时间线|时间轨迹图|timeline"),
    ("折线图", r"折线|^线图$|趋势曲线|趋势图|line(?:chart|plot|graph)|^lines?$"),
    ("热图", r"热图|热力图|heatmap"),
    ("韦恩图", r"韦恩|维恩|文氏图|维氏图|venn"),
    ("箱线图", r"箱线|箱形图|盒须图|箱须图|boxplot|boxandwhisker"),
    ("散点图", r"散点|散布图|scatter"),
    ("饼图", r"饼图|饼状|饼形|环形图|圆环图|甜甜圈|piechart|doughnut|donut"),
    ("通路图", r"通路图|代谢通路|代谢途径图|代谢环|代谢循环|pathway"),
    ("流程图", r"流程图|流程示意|流程框图|flowchart|flowdiagram"),
    ("免疫荧光", r"免疫荧光|免疫萤光|immunofluorescence"),
    ("超声图", r"超声|多普勒|超音波|echocardiogr|doppler|ultrasound"),
    ("医学插画", r"医学插[图画]|医学绘图|解剖插[图画]|medicalillustration"),
)


def clean(value):
    value = value.strip()
    return "" if value in ("-", "无") else value


def parts(value):
    return [part for part in map(clean, re.split("[|｜]", value)) if part]


def normalized(value):
    return unicodedata.normalize("NFKC", value).strip().casefold()


def layout_parts(value):
    return [item.strip() for item in normalized(value).split("/")]


def check_layouts(pages, design, report, *, strict=False):
    """普通模式仅比较相邻页。设计模式按主体骨架和四项布局比对全稿。"""
    previous = []
    unresolved = set()
    for page, row in pages.items():
        layout = layout_parts(row["layout"]) if row["layout"] else []
        skeleton = re.sub(r"\s+", "", normalized(row.get("skeleton", ""))) if design else ""
        matches = defaultdict(list)
        for prior_page, prior, outline in previous if design else previous[-1:]:
            adjacent = prior_page == previous[-1][0]
            if skeleton and skeleton == outline:
                issue = f"主体骨架重复（{row['skeleton']}）"
            elif layout and layout == prior and (adjacent or len(layout) == 4):
                issue = "构图相同" if adjacent else "四项构图完全相同"
            elif len(layout) == len(prior) == 4 and sum(a != b for a, b in zip(layout, prior)) == 1:
                issue = "构图四项中仅一项不同"
            else:
                continue
            matches[issue].append(prior_page)
        for issue, ids in matches.items():
            if design and row.get("layout_reason"):
                print(f"第 {page} 页与第 {'、'.join(ids)} 页{issue}，同版理由待核　{row['layout_reason']}")
            else:
                scope = "相邻页" if ids == [previous[-1][0]] else "全稿"
                report(f"{scope}{issue}，请人工复核", ids + [page])
                if design and strict:
                    unresolved.update(ids)
                    unresolved.add(page)
        previous.append((page, layout, skeleton))
    return unresolved


# 只查看登记的构图。避免因正文出现“表现”“发表”等词，把论述页判成表格页。
READING_HINTS = (
    ("查表", r"矩阵|数据字典|字段表|对照表|表格|三线表|热[力]?图|按行再按列|查表|上图[到接]?下表|下接表|表头|逐行查"),
    ("沿流程阅读", r"流程图|步骤链|流程框|阶段箭头|串联步骤|阶段推进|顺序箭头|路线图|链式流程"),
    ("读并列卡片", r"等宽卡片|[两二三四五六2-6](?:张|个|列|块|栏)?卡片|平铺卡片|卡片阵列|等大卡片|并列卡片"),
)


def review_reading(pages, report):
    """提示持续的阅读方式，不改变严格模式的通过条件。手写的 reading 也参与比较。"""
    active = {}
    for page, row in list(pages.items()) + [(None, {})]:
        labels = {normalized(v) for v in parts(row.get("reading", ""))}
        fields = [normalized(row.get(k, "")) for k in ("visual", "layout", "skeleton")]
        for label, pattern in READING_HINTS:
            if any(re.search(pattern, v) for v in fields):
                labels.add(label)
        for label in list(active):
            if label not in labels:
                run = active.pop(label)
                if len(run) >= 3:
                    report(f"连续页面可能都在「{label}」。请对照逐页提示词，核对是否反复解释同一内容或确需同位对读", run)
        for label in sorted(labels):
            active.setdefault(label, []).append(page)


def visual_type(value):
    key = re.sub(r"[\s_–—-]+", "", normalized(value))
    for label, pattern in VISUAL_TYPES:
        if re.search(pattern, key):
            return label
    return key


def asset_id(value):
    # 图 1A、Figure 1A、Fig. 1a 与 1A 指向同一面板。其他文件名和插画 ID 保留标点。
    key = normalized(value)
    match = re.fullmatch(r"(?:fig(?:ure)?\.?|图)?\s*(s?\d+)\s*([a-z]?)", key)
    return "".join(match.groups()).upper() if match else key


def caption_map(row):
    """按图号登记原句和不可拆的组别。不同图可以使用相同文字。"""
    assets = {asset_id(item): item for item in parts(row.get("assets", ""))}
    captions, problems = {}, []
    for entry in parts(row.get("captions", "")):
        ids, sep, sentence = entry.partition("=")
        members = [item.strip() for item in ids.split("+")]
        if not sep or not clean(sentence) or not all(members):
            problems.append(f"图注缺少图号或原句（{entry}）")
            continue
        group = frozenset(map(asset_id, members))
        for item in members:
            key = asset_id(item)
            if key not in assets:
                problems.append(f"图注没有对应的本页图片（{item}）")
            elif key in captions:
                problems.append(f"同一图片重复登记图注（{item}）")
            else:
                captions[key] = (group, sentence)
    for key, item in assets.items():
        if key not in captions:
            problems.append(f"缺少图注（{item}）")
    return captions, problems


def permissions(row, assets):
    """只允许在复用页逐项登记用户明确要求。reason 单独出现不授权。"""
    tokens = parts(row.get("user_allow", ""))
    page = row["page"]
    if tokens and not row.get("reason"):
        raise ValueError(f"第 {page} 页 user_allow 需要在 reason 中记录用户的明确要求")
    allowed = set()
    for token in tokens:
        kind, sep, value = normalized(token).partition(":")
        if kind == "visual" and not sep and row["visual"]:
            allowed.add(("主图类型", visual_type(row["visual"])))
        elif kind == "asset" and sep and asset_id(value) in assets:
            allowed.add(("图片", asset_id(value)))
        else:
            raise ValueError(f"第 {page} 页 user_allow 无效或与本页不符（{token}），应填 visual 或 asset:本页图片ID")
    return allowed


def load(path, variant=False):
    pages = {}
    with open(path, encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter="\t", strict=True)
        header = [x.strip() for x in next(reader, [])]
        missing = [key for key in REQUIRED + (LOCKS if variant else ()) if key not in header]
        if missing:
            raise ValueError(f"{path} 缺少列 " + "、".join(missing))
        if "" in header or len(set(header)) != len(header):
            raise ValueError("表头含空列名或重复列名")
        for cells in reader:
            if not any(x.strip() for x in cells):
                continue
            if len(cells) != len(header):
                raise ValueError(f"第 {reader.line_num} 行与表头列数不符")
            row = dict(zip(header, map(clean, cells)))
            page = row["page"]
            if not page or page in pages:
                raise ValueError(f"第 {reader.line_num} 行页码为空或重复 {page}")
            if variant:
                for key in LOCKS:
                    row[key] = cells[header.index(key)].strip()
                    if not row[key]:
                        raise ValueError(f"{path} 第 {page} 页 {key} 为空，未指定时请填 -")
            pages[page] = row
    if not pages:
        raise ValueError("没有幻灯片记录")
    return pages


def check_sources(pages, mode):
    if not all(key in next(iter(pages.values())) for key in ("source", "detail")):
        raise ValueError("图源检查需要 source 和 detail 两列")
    actual = set()
    problems = []
    allowed = {"original": {"original"}, "ai": {"ai"}, "mixed": {"original", "ai"}}[mode]
    for page, row in pages.items():
        types = {part.strip() for part in row["source"].lower().split("|")}
        if types == {"text"}:
            if row["visual"] or parts(row.get("assets", "")):
                problems.append(f"{page} 标为纯文字但有图片")
            continue
        if not types <= allowed:
            problems.append(f"{page} 的图源 {row['source'] or '空'} 不符合 {mode}")
        if not row["detail"]:
            problems.append(f"{page} 缺少原图位置或 AI 配图说明")
        actual.update(types)
    if problems:
        raise ValueError("，".join(problems))
    if mode == "mixed" and actual != allowed:
        print("混用模式在本次页段未同时出现两种图源。请对照全稿和用户指定范围复核。")
    print(f"已核对 {len(pages)} 页声明的图源（{mode}），请逐页复核提示词中的图源说明。")


def invariants(row):
    """只核对跨变体不变的内容。图片沿用查重规则，锁定文案和图内约束逐字比对。"""
    assets = set(map(asset_id, parts(row.get("assets", ""))))
    allowed = permissions(row, assets)
    return {
        "visual": visual_type(row["visual"]),
        "evidence": set(parts(row["evidence"])),
        "assets": assets,
        "source": set(map(normalized, parts(row.get("source", "")))),
        "user_allow": allowed,
        "reason": row.get("reason", "") if allowed else "",
        **{key: row[key] for key in LOCKS},
    }


def check_variant(base, pages):
    differences = []
    for pos, (old, new) in enumerate(zip_longest(base, pages, fillvalue="缺页"), 1):
        if old != new:
            differences.append(f"第 {pos} 项 page 页码或页序不一致（基准 {old}，变体 {new}）")
    for page in base:
        if page not in pages:
            continue
        before, after = invariants(base[page]), invariants(pages[page])
        changed = [key for key in before if before[key] != after[key]]
        if "captions" in base[page]:
            original, errors = caption_map(base[page])
            current, issues = caption_map(pages[page])
            if errors or issues or original != current:
                changed.append("captions")
                for label, messages in (("基准", errors), ("变体", issues)):
                    if messages:
                        differences.append(f"第 {page} 页{label}　" + "、".join(messages))
        if changed:
            differences.append(f"第 {page} 页不一致的字段　" + "、".join(changed))
    if differences:
        print("\n".join(differences), file=sys.stderr)
        return False
    print(f"变体核对通过，共 {len(pages)} 页。")
    return True


def audit(pages, design=False, *, strict=False):
    flagged = set()
    evidence, pairs = defaultdict(list), defaultdict(list)
    groups = {"主图类型": defaultdict(list), "图片": defaultdict(list)}
    allowed = {}
    failures = set()
    bars, visuals = [], 0

    def report(issue, ids):
        flagged.update(ids)
        print(f"第 {'、'.join(ids)} 页　{issue}")

    for page, row in pages.items():
        layout, visual = row["layout"], visual_type(row["visual"])
        if len(parts(row["visual"])) > 1:
            raise ValueError(f"第 {page} 页 visual 只能填一种主图类型")
        assets = dict.fromkeys(map(asset_id, parts(row.get("assets", ""))))
        allowed[page] = permissions(row, assets)
        if design and (assets or visual):
            arrangement = tuple(layout_parts(layout))
            if len(arrangement) != 4 or not all(arrangement):
                report("请分别写明阅读顺序、主图重心、图文组合和结论位置，确无结论填无", [page])
                failures.add(page)
            if "captions" not in row:
                report("有图页需要 captions 以便核对图文归属", [page])
                failures.add(page)
            for group, sentence in set(caption_map(row)[0].values()):
                if re.fullmatch(r".{0,10}(?:概念示意|情境示意|示意图?|配图|场景图|照片)[。.]?", sentence.strip()):
                    report("图注可能只给出名称，请检查本图的可见关系和相邻解释（" + sentence + "）", [page])
        if "captions" in row:
            for issue in caption_map(row)[1]:
                report(issue, [page])
                failures.add(page)
        if visual or assets or normalized(row.get("source", "")) not in ("", "text"):
            if not visual or not assets:
                missing = "、".join(k for k, v in (("visual", visual), ("assets", assets)) if not v)
                report(f"有图页缺少 {missing}，无法完成全稿查重", [page])
                failures.add(page)
        for key in assets:
            groups["图片"][key].append(page)
        for key in dict.fromkeys(parts(row["evidence"])):
            evidence[key].append(page)
        if layout and visual:
            pairs[layout, visual].append(page)
        if visual:
            groups["主图类型"][visual].append(page)
            visuals += 1
            if visual == "柱形图":
                bars.append(page)
    failures.update(check_layouts(pages, design, report, strict=strict))
    if design:
        review_reading(pages, report)
    for kind, registry in groups.items():
        for key, ids in registry.items():
            for page in ids[1:]:
                if (kind, key) in allowed[page]:
                    print(f"第 {page} 页按用户明确要求复用第 {ids[0]} 页的{kind}（{key}）　{pages[page]['reason']}")
                else:
                    report(f"重复使用{kind}（{key}），未登记用户指定的例外", [ids[0], page])
                    failures.add(page)
    for key, ids in evidence.items():
        if len(ids) > 1:
            report(f"重复使用证据 {key}，请核对各页是否回答不同问题", ids)
    for (layout, visual), ids in pairs.items():
        if len(ids) > 1:
            report(f"构图与主图组合重复（{layout}、{visual}）", ids)
    # 过半或恰占一半仅触发提醒，不影响退出状态。
    if len(bars) >= 2 and 2 * len(bars) >= visuals:
        report(f"柱形或条形主图占已标注主图的 {len(bars)}/{visuals}（{len(bars)/visuals:.1%}）", bars)
    for page, row in pages.items():
        if page in flagged and row.get("reason"):
            print(f"第 {page} 页保留理由　{row['reason']}")
    if failures:
        print(f"配图或构图登记检查未通过，需修改第 {'、'.join(p for p in pages if p in failures)} 页。")
    else:
        print("已核对计划登记。请对照全套逐页提示词，另核同版依据、证据和图型占比。")
    return not failures


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tsv", help="按放映顺序排列的 UTF-8 TSV，含 page、layout、visual、evidence。"
                        "assets 用 | 分隔各面板或插画 ID。可选 captions 填图号=原句，多项用 | 分隔，不可拆图号用 + 连接。"
                        "仅在用户明确要求复用时，在复用页填写 "
                        "user_allow（如 visual|asset:Fig1A）和 reason。")
    parser.add_argument("--strict", action="store_true",
                        help="未授权复用图片或主图类型、有图页缺少 visual 或 assets、图注登记不符时退出 1。输入或图源错误退出 2。")
    parser.add_argument("--design", action="store_true",
                        help="有图页须填 captions 及四段 layout。全稿复核相同或仅一项变化的构图。"
                        "可选 skeleton 记录不含主题和配色的主体骨架，layout_reason 记录有意同版的依据。"
                        "同时使用 --strict 时，无同版依据的构图重复或仅一项变化返回 1。"
                        "可选 reading 用 | 分隔实际读法。连续三页读法接近只提醒。同版理由不授权图片或图型复用。")
    parser.add_argument("--source-mode", choices=("original", "mixed", "ai"),
                        help="核对用户选择的图源模式，启用时需要 source 和 detail 两列")
    parser.add_argument("--variant-of", metavar="BASE.tsv",
                        help="与基准计划逐页比对。两表均需 copy_lock 和 figure_lock 两列，未指定填 -。基准提供 captions 时按图号核对原句。"
                        "忽略构图和页面主题色，变体不一致时退出 1，无需 --strict。")
    args = parser.parse_args()
    try:
        pages = load(args.tsv, variant=args.variant_of is not None)
        if args.variant_of is not None and not check_variant(load(args.variant_of, variant=True), pages):
            sys.exit(1)
        if args.source_mode:
            check_sources(pages, args.source_mode)
        if not audit(pages, args.design, strict=args.strict) and (args.strict or args.design):
            sys.exit(1)
    except (OSError, ValueError, csv.Error) as exc:
        print(f"输入错误　{exc}", file=sys.stderr)
        sys.exit(2)
