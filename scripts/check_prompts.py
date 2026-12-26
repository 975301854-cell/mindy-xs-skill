#!/usr/bin/env python3
"""检查逐页 Markdown 提示词的结构和独立性。只读文本，不判断审美或科研准确性。"""

import argparse
import re
import sys
from pathlib import Path


PAGE = re.compile(r"##\s+[Pp](\d{1,4})(?:\s*[｜|]\s*|\s+)(\S.*)")
NUMBER = re.compile(
    r"(?:(?<!PDF)(?<!文献)(?<!论文)(?:页码|页眉编号|页号)(?:[设写标]?为|写|标|是|用|[：:])?[「“【]?"
    r"|(?:右上角?(?:小号|小字|标|写)?|方块内(?:写|标)?|白色编号|白字)[「“【])[Pp]?"
    r"(\d{1,4})(?=[」”】。，、；\n/]|$)", re.I)
PATH = re.compile(r"file://|(?:^|[^A-Za-z0-9])(?:[a-z]:[\\/]|~/|\.\.?/|/(?:Users|home|Volumes|private|tmp|mnt|var|root)/)", re.I)
DEPENDENCY = (
    r"(?:同|如|见|参照|参考|按|照|沿用|使用|套用|延续|复用|承接|依赖|遵循|根据|仿照|复制|抄|以)"
    r"(?:着|照|用|自|提供的|所附的?|所给的?|上传的?|给出的?|参考的?)*"
    r"(?:(?:上|前|下)一?页|前文|上文|P\d{1,4}(?!\d)|(?:总|全局|公共|通用|统一)(?:提示|母版|模板|说明|规则)|截图|样图|参考图|模板图?)"
    r"|(?:与|跟)(?:(?:上|前)一?页|P\d{1,4}|截图|样图|模板图?).{0,6}(?:相同|一致|一样)"
    r"|(?:沿用|参照|照搬|复用|同)第[\d一二三四五六七八九十]+页"
    r"|(?:版式|配色|字号|字体|母版|布局|样式|其余|其他|细节)[：:]?(?:不变|照旧|略|省略|不再赘述|如上|同前)"
    r"|(?:同上|如上|照旧)(?=$|[。；，、！？])|(?:上|前)一?页的?(?:配色|版式|字号|母版|布局)"
)
NEGATIVE = re.compile(r"不要|无需|无须|不必|不得|禁止|严禁|切勿|勿|避免|不能|不可|不(?:用|参|依|照|按|见|沿|画|放|加|做|绘|出现|使用|需要|复制|保留)|取消|去掉")
COLOR = (r"#[\da-fA-F]{6}|#[\da-fA-F]{3}(?![\da-fA-F])|[Rr][Gg][Bb]\("
         r"|(?<!留)(?<!空)[黑白灰蓝紫橙红黄绿青棕褐粉赭金](?:底|色|字|线|[，。、；])|深[蓝绿紫红灰]|浅[蓝灰绿紫]|墨灰|靛蓝|青绿|黑白")
CHART = r"图表|统计图|曲线图|折线图|[柱条][形状]图|热[力度]?图|森林图|散点图|点图|饼[状形]?图|环[状形]?图|雷达图|哑铃图|斜率图|堆积图|色标"
FIGURE = CHART + r"|原图|原件|示意图?|插图|插画|电路图|剖面图|截面图|区间图|平面图|分割图|轮廓图|图内配色"
FIG_STYLE = r"(?:图内|图中|插图|图表|示意图|原图|图形|图像|表内)(?:配色|色彩|用色|颜色)"
FONT_SIZE = r"\d+(?:\.\d+)?(?:pt|px|磅|号字)"
ART = r"插画|插图|场景|情景|人物|风景|配图"


def positive(pattern, body):
    """只在当前短句内识别否定，避免把『不要照样图』当成要求。"""
    for clause in re.split(r"[，,。；;！!\n]", body):
        for match in re.finditer(pattern, clause):
            if not NEGATIVE.search(clause[:match.start() + 1]):
                return match.group()
    return None


def portable_notes(page, body, has_figure, warnings):
    """跨工具复用时的人工复核点。布局及插画的适用性由用户要求决定。"""
    missing = []
    if not re.search(r"(?:顶部|顶端|纵向)?0[%％][-–—~至]\d{1,2}[%％][^，。\n]{0,8}页眉|(?:页眉|标题区|章名区|标题栏|页首)[^，。\n]{0,12}(?:高|顶部|上沿|%|％|顶端|通栏|左端)", body):
        missing.append("页眉区域")
    roles = [("标题", "页眉|页题|标题|题名|章名"), ("正文", "正文|释文|解释|说明|限定")]
    if has_figure:
        roles.append(("图注", "图注|表注|图说|图下解释|图下短解|图下文字|图下释文|释文|短解|图侧说明|图旁说明|图边说明|就地解读|测点标注"))
    for label, names in roles:
        role = "(?:" + names + ")"
        if label == "标题" and re.search(r"页眉[^。\n]{0,9}" + FONT_SIZE, body, re.I):
            continue
        if not re.search(role + r"[^。，、；\n]{0,8}" + FONT_SIZE + "|" + FONT_SIZE + r"(?:的|粗体|深蓝|深青|中黑|常规)?" + role, body, re.I):
            missing.append(label + "字号")
    if not re.search(r"(?:占|正文|主体|[宽高]|[左右上下][侧部分区栏])[^，。\n]{0,10}(?:[1-9]\d(?:\.\d+)?[%％]|100%|[一二三四五六七八九]成|分之|\d+比\d+)|(?:图|表|正文)通栏|横向\d+(?:\.\d+)?%[–—~-]\d+(?:\.\d+)?%.{0,10}纵向\d+(?:\.\d+)?%", body):
        missing.append("主体分区比例")
    if has_figure and not re.search(r"(?:[图表]|示意)[下上左右旁侧]|[图表]注.{0,10}(?:贴|对应|对齐|靠|下|旁)|(?:文字|标注|说明|解释).{0,12}(?:对齐|对应|贴)|贴[图表]|引线.{0,10}(?:连|指)", body):
        missing.append("图与说明的相对位置")
    if missing:
        warnings.append(f"{page} 请确认单独复制后能还原" + "、".join(missing))

    # 指定了字号或配色仍需提醒图文分离。提醒不覆盖用户指定版面。
    separate = positive(r"(?:[左右](?:侧|栏|半页)|另一半).{0,12}(?:三|[3-9]|多)(?:条|段|点|组|行)(?:解释|说明|文字|解读|正文|要点)", body)
    lone = positive(r"(?:单张|单幅|一幅|一张|单个).{0,14}(?:插图|插画|示意图|场景|器[材械]|外观图|人物|照片)", body)
    if separate and lone:
        warnings.append(f"{page} 请核对单图能否独立说明科学关系，分开的解释是否各有图中位置。按用户要求保留指定形式。")
    side_notes = positive(
        r"(?:[左右](?:半页|侧|栏)|另[一设]栏|页底|底部).{0,9}(?:集中|统一|汇总|另列|单列|按编号|逐条).{0,9}(?:图注|结论|解释|解读|说明|判读)"
        r"|(?:所有|各幅|各图|全部|多幅|所有图的)(?:图注|解读|说明|解释|判读).{0,10}(?:集中|汇总|另列|集中放在[左右]侧)", body)
    if side_notes:
        warnings.append(f"{page} 请检查解释是否与多幅图分离。独立图各自紧跟本图解读，整图共用条件可统一说明。")
    scenes = [word for word in ("远处", "远景", "近景", "人物", "住宅", "街景", "房屋", "风景", "步道") if positive(word, body)]
    large = positive(r"(?:巨幅|整幅|满版|大面积|铺满).{0,8}(?:" + ART + r")|(?:" + ART + r").{0,8}(?:占满|铺满|占据主体)", body)
    if large or len(scenes) >= 3:
        warnings.append(f"{page} 请核对大幅插画或环境细节是否有助于读懂研究")
    # 只提醒复核图的作用。器物本身也可能是研究对象。
    props = positive(r"(?:画出?|绘制|插图为|主图为|配图为|放置).{0,14}(?:文件夹|硬盘|放大镜|齿轮|日历|档案盒|服务器机柜|抽签球)", body)
    if props and not positive(r"对照|比较|定位|测点|边界|读数|测量|变化|部件|剖面|结构|对应|分组|原理", body):
        warnings.append(f"{page} 请检查「{props}」能否解释本页方法。若仅作装饰，可改用具体状态对照、读数或局部。")
    widths = []
    for role in (ART, r"原图|证据图|实测|曲线|原始图表|原件"):
        sizes = [int(m[1]) for part in re.split("[，。；\n]", body) if positive(role, part)
                 for m in re.finditer(r"(?:占|宽|[左右][侧栏])\D{0,6}(\d{1,3})[%％]", part)]
        widths.append(max(sizes, default=0))
    if widths[0] > widths[1] > 0 or positive(r"(?:原图|证据图)(?:面积|宽度)?(?:小于.{0,6}(?:插画|场景图)|比.{0,6}(?:插画|场景图)小)", body):
        warnings.append(f"{page} 说明插画可能大于实证图，请核对原图可读性")


def review_props(raw, label, warnings):
    """只提示可能充当装饰的物件，不判定科研相关性。既定上屏引文不作绘图命令。"""
    body = re.sub(r"「[^」]*」|“[^”]*”", "", raw)
    body = re.sub(r"[^\S\n]+", "", body)
    objects = r"笔记本电脑|台式电脑|电脑机箱|交换机|服务器机柜|芯片书|电路板|书页装订|科技光效|立体芯片|办公大厅|会议大厅|奖杯|水晶球|发光地球|装饰性?图标"
    hits = []
    for clause in re.split(r"[，,。；;！!\n]", body):
        for m in re.finditer(objects, clause):
            prefix = clause[:m.start()]
            if NEGATIVE.search(prefix) or re.search(r"不[得许描需]|无关|移除|禁止|删[掉去除]|不显示|不出现|不要有|排除|拒绝", prefix):
                continue
            if m.group() not in hits:
                hits.append(m.group())
    if hits:
        warnings.append(f"{label} 请核对「{'、'.join(hits)}」是否为研究对象或用于判读。仅用于暗示学科、软件或场景时，请移除并重选证据。")


def inspect_page(number, raw, errors, warnings, portable):
    page = f"P{number:02d}"
    body = re.sub(r"[^\S\n]+", "", raw.strip())
    if not body:
        errors.append(f"{page} 提示词为空")
        return
    review_props(raw, page, warnings)
    if PATH.search(raw):
        errors.append(f"{page} 含本机路径")
    dependency = positive(DEPENDENCY, body)
    if dependency:
        errors.append(f"{page} 依赖外部说明或其他页「{dependency}」")
    for match in NUMBER.finditer(body):
        if match[0].startswith("白字") and "方块" not in body[max(0, match.start()-60):match.start()]:
            continue
        if int(match[1]) != number:
            errors.append(f"{page} 块内页码为 {match[1]}")

    # 仅在围栏内查找。图内色值不能代替页面配色。
    style = re.split(r"(?=" + FIG_STYLE + r"|(?:页面|全页|母版)(?:配色|用色|颜色|色彩))", body)
    page_style = "".join(part for part in style if not re.match(FIG_STYLE, part))
    for label, pattern, source in (
        ("画幅", r"\d+[:：∶×xX]\d+|宽屏|横版|竖版|横向画布|竖向画布", body),
        ("母版样式", r"标题|题名|页眉|正文|字体|黑体|宋体|衬线|字重|粗体|主标|章名", body),
        ("页面颜色", COLOR, page_style),
        ("具体字号", FONT_SIZE + r"|字号[为：:]?\d+|[小初一二三四五六]号字", body.lower()),
        ("空间位置", r"[左右][上下侧边栏端半图文]|[上下][方部半端沿图文]|中间|中央|中部|居[中左右]|[顶底]部|页[首尾顶底]|[左右]对齐|左右|上下分|通栏|跨栏|同列|同行对齐|[xyXY][=＝]\d+|[横纵]向\d+(?:\.\d+)?[%％][–—~至-]\d+(?:\.\d+)?[%％]", body),
    ):
        if not re.search(pattern, source):
            errors.append(f"{page} 未找到{label}")

    text_only = re.search(r"纯文字|纯文本|文字页|本页无(?:科研|配|插|数据)?图|不含图(?!注)|图内配色[：:]?(?:不适用|无图|无需|无[，。；\n])", body)
    has_figure = not text_only and positive(FIGURE, body)
    if has_figure:
        colors = "".join(part for part in style if re.match(FIG_STYLE, part))
        preserved = r"原色|不改色|保留原|保持原|沿用原|原样保留|原有色|原始色"
        # 仅摄影画面可使用自然色描述，母版与统计图仍需独立指定配色。
        photo = positive(r"摄影|纪实照|真人照片|实拍照片", body)
        chart = positive(CHART, body)
        photo_colors = photo and not chart and positive(r"自然色|真实肤色|自然肤色|忠实物色|真实物色", colors)
        if not (photo_colors or re.search(COLOR + "|" + preserved, colors) or re.search(r"保留原图(?:颜色|配色)", body)
                or re.search(r"(?:图中|图内|原图|插图|曲线|图例|示意图)[^。\n]{0,20}(?:" + COLOR + "|" + preserved + ")", body)):
            errors.append(f"{page} 未找到图内用色或原色保留说明")
    if not text_only and positive(r"原图|原件|原始(?:表格|面板)", body) and not re.search(r"等比|保真|原样|无损|不重[绘画]|完整保留|完全留白|保留净空", body):
        warnings.append(f"{page} 请核对原图的保真或留白要求")
    decoration = positive(r"(?:巨幅|巨型|巨大|超大|大面积|满版|满屏).{0,6}(?:装饰|图标|徽标|色块|花纹|水印|背景图)", body)
    if decoration:
        warnings.append(f"{page} 请核对「{decoration}」是否影响阅读")
    if portable and not positive("封面|扉页", body[:90]):
        portable_notes(page, body, has_figure, warnings)


def check_split(number, notes, body, errors, warnings):
    """混合页正文独立送到绘图端，不应同时包含原件插入说明。"""
    page = f"P{number:02d}"
    if re.search(r"「[^」]*(?:排版端|页外说明|后续插入|占位符|底稿区|留白区)[^」]*」", body):
        errors.append(f"{page} 将制作交接语误列为上屏文字，请改成真实出处或内容")
    if "原件排版" in body:
        errors.append(f"{page} 原件排版说明须移至绘图块之前")
    if not positive(r"绘图功能|绘图工具|整页生图|Slidify|(?i:imagegen)", body) or not re.search(r"完整一页|整页|一页完整|完整页面|整张幻灯片", body):
        warnings.append(f"{page} 请写明使用绘图功能整页生成，包含文字与新增图表。")
    if not notes:
        return
    if re.search(r"原样印\s*「", notes):
        errors.append(f"{page} 原件外的图注或文字须交给整页绘图，移入绘图块。")
    if PATH.search(notes) or positive(DEPENDENCY, notes):
        errors.append(f"{page} 原件排版行依赖本机路径、样图或其他页")
    if not re.search(r"留白|净空|纯白|空白|白区", body):
        warnings.append(f"{page} 请核对混排底稿是否留出原件区域")
    if positive(r"(?:原样|完整|等比|直接|原比例)?(?:插入|嵌入|贴入|置入)(?:实测|科研|论文|报告|真实|指定|所附)?(?:原件|原图|图\s*\d|面板)", body):
        errors.append(f"{page} 绘图块混入原件放置动作")
    measure = r"(?:标尺|比例尺)\s*(?:为|长|[:：])?\s*\d+(?:\.\d+)?\s*(?:[μµu]m|毫米|微米|厘米|nm|mm|cm|纳米)"
    if re.search(measure, body, re.I) and re.search(measure, notes, re.I):
        errors.append(f"{page} 原件标尺重复进入绘图块，原件自带标尺应随原图保留")
    if not re.search(r"图内配色|示意图用色|示意用色", body):
        warnings.append(f"{page} 请写清新绘部分的图内配色或原件原色保留要求")


def check(markdown, expect=None, portable=False, selected=None):
    errors, warnings, pages = [], [], []
    current = block = None
    notes = {}
    for line_no, line in enumerate(markdown.splitlines(), 1):
        stripped = line.strip()
        if block is not None:
            if PAGE.fullmatch(stripped):
                errors.append(f"第 {line_no} 行 页标题被包在上一条提示词内")
            if stripped == "```":
                if current is not None:
                    current.append("\n".join(block))
                block = None
            else:
                block.append(line)
        elif portable and current is not None and stripped.lstrip("* ").startswith("原件排版"):
            if current:
                warnings.append(f"第 {line_no} 行 原件排版说明建议放在对应文本块之前")
            notes[id(current)] = stripped
        elif stripped.startswith("```"):
            if current is None:
                errors.append(f"第 {line_no} 行 代码块没有所属页")
            if stripped.lower() != "```text":
                errors.append(f"第 {line_no} 行 需使用 text 围栏")
            block = []
        elif re.match(r"^#{1,2}\s", stripped):
            current = None
            heading = PAGE.fullmatch(stripped)
            if heading and not re.match(r"##\s+[Pp]\d+\s*[-–—、至~]\s*[Pp]?\d", stripped):
                current = []
                pages.append((int(heading[1]), current))
            elif re.match(r"##\s+[Pp]\d", stripped):
                errors.append(f"第 {line_no} 行 页标题应为 ## P03｜标题")
    if block is not None:
        errors.append("代码围栏未闭合")
    if not pages:
        errors.append("未找到逐页标题")
    if expect is not None and len(pages) != expect:
        errors.append(f"预计 {expect} 页，实际 {len(pages)} 页")
    if selected is not None and [n for n, _ in pages] != selected:
        errors.append(f"所选页面或顺序不符，预期 {selected}，实际 {[n for n, _ in pages]}")
    seen = set()
    start = 1 if expect or not pages else pages[0][0]
    for index, (number, blocks) in enumerate(pages, start):
        if number in seen:
            errors.append(f"P{number:02d} 重复页码")
        elif number < 1 or (selected is None and number != index):
            errors.append(f"P{number:02d} 页序有误，应为 P{max(index, 1):02d}")
        seen.add(number)
        if len(blocks) != 1:
            errors.append(f"P{number:02d} 应有 1 个提示词块，实际 {len(blocks)} 个")
        else:
            inspect_page(number, blocks[0], errors, warnings, portable)
            if portable:
                check_split(number, notes.get(id(blocks)), blocks[0], errors, warnings)
    return len(pages), errors, warnings


def check_wording(markdown, locks, errors):
    """所有新增文字及原件外图注都须写在绘图块中。"""
    sections = re.split(r"(?m)^##\s+[Pp](\d{1,4})(?=[\s｜|])", markdown)
    for item in locks:
        page, sep, phrase = item.partition("=")
        if not sep or not page.lstrip("Pp").isdigit() or not phrase.strip():
            raise ValueError("--require 需要页码和确切字样，例如 P03=局部放大")
        num = int(page.lstrip("Pp"))
        blocks = [t for n, part in zip(sections[1::2], sections[2::2]) if int(n) == num
                  for t in re.findall(r"(?ms)^\x60{3}text[ \t]*\n(.*?)^\x60{3}[ \t]*$", part)]
        visible = re.findall(r"「([^」]*)」", blocks[0]) if len(blocks) == 1 else []
        if len(blocks) != 1 or sum(q.count(phrase) for q in visible) != 1:
            errors.append(f"P{num:02d} 的可见文字应精确包含一次「{phrase}」，请同时核对放置位置")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--expect", type=int, help="整稿页数，从 P01 开始检查")
    selection.add_argument("--pages", help="局部试稿的准确页序，例 2,12，整稿用 --expect")
    parser.add_argument("--portable", action="store_true", help="增加跨工具使用时的页眉、字级、定位和主次提醒")
    parser.add_argument("--require", action="append", default=[], metavar="P03=原话", help="核对用户指定的可见文字，可重复指定")
    parser.add_argument("--raw", action="store_true", help="只复核一条准备交付的纯文本绘图指令中是否有可能无关的道具，不执行逐页 Markdown 检查")
    args = parser.parse_args()
    if args.raw and (args.pages is not None or args.expect is not None or args.require or args.portable):
        parser.error("--raw 是单条纯文本复核，不能与逐页稿参数并用")
    if args.expect is not None and args.expect < 1:
        parser.error("--expect 必须是正整数")
    try:
        markdown = args.file.read_text(encoding="utf-8-sig")
        if args.raw:
            if not markdown.strip():
                raise ValueError("绘图指令为空")
            warnings = []
            review_props(markdown, args.file.name, warnings)
            for message in warnings:
                print(f"提醒  {message}", file=sys.stderr)
            print(f"仅复核单条绘图指令中的道具用语，{len(warnings)} 项提醒。仍需逐条核对资料与提示词。")
            return 0
        selected = None
        if args.pages is not None:
            if not re.fullmatch(r"[0-9]{1,4}(?:,[0-9]{1,4})*", args.pages):
                parser.error("--pages 须填逗号分隔的正整数")
            selected = [int(n) for n in args.pages.split(",")]
            if min(selected) < 1 or len(set(selected)) != len(selected):
                parser.error("--pages 仅接受不重复的正数页码")
        count, errors, warnings = check(markdown, args.expect, args.portable, selected)
        check_wording(markdown, args.require, errors)
    except (OSError, ValueError) as exc:
        print(f"无法读取 {args.file}，{exc}", file=sys.stderr)
        return 2
    for message in errors:
        print(f"错误  {message}", file=sys.stderr)
    for message in warnings:
        print(f"提醒  {message}", file=sys.stderr)
    print(f"文本检查共 {count} 页，{len(errors)} 项错误，{len(warnings)} 项提醒。仍需人工核对事实和版式描述。")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
