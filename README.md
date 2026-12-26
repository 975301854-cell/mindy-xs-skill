# Mindy-xs-skill · 科研 PPT 提示词版

用 **Respal** 这类 AI Agent 读取你的论文或资料，让 **Mindy-xs-skill** 写出逐页提示词，再把提示词交给 **Slidify** 生成 PPT。

## 第一步　在 Respal 里下载技能

打开 Respal 或其他支持从 GitHub 下载技能的 Agent，直接发送下面这句话。

```text
去github帮我下mindy-xs-skill
```

如果 Agent 找不到同名仓库，补发仓库地址 `https://github.com/975301854-cell/mindy-xs-skill`。

## 第二步　上传论文或资料，生成提示词

技能安装好后，把自己的论文 PDF、项目申请书或答辩材料发给 Agent。按汇报场景选一句发送即可，无需另传排版截图。

| 汇报场景 | 可以直接复制的指令 |
| --- | --- |
| 组会汇报 | 用 mindy-xs-skill 根据这篇论文生成组会汇报 PPT 提示词。 |
| 答辩汇报 | 用 mindy-xs-skill 根据这篇论文生成毕业答辩汇报 PPT 提示词。 |
| 杰青 | 用 mindy-xs-skill 根据这份申报材料生成杰青答辩 PPT 提示词。 |
| 国自然 | 用 mindy-xs-skill 根据这份项目申请书生成国自然项目汇报 PPT 提示词。 |
| 青基 | 用 mindy-xs-skill 根据这份项目申请书生成青基项目汇报 PPT 提示词。 |

有页数、配色或配图偏好，可以一起说。比如想做一场 10 页的组会汇报，可以这样写。

```text
用 mindy-xs-skill 根据这篇论文生成组会汇报 PPT 提示词，共 10 页，含封面。深靛蓝白底，少量朱红强调。保留论文中的实测原图，搭配 AI 绘制的机制示意图。每幅图附近写清对应结论，各页版式有变化。不要讲者备注。
```

## 第三步　把提示词复制到 Slidify 生成 PPT

**Mindy-xs-skill 写到提示词就结束。** 每页提示词包含上屏文案、版式、字号、配图内容和图文位置。

1. 检查 Agent 返回的页数、标题和关键数据。
2. 按页码顺序复制整套提示词，保留每页标题和完整内容，粘贴到 Slidify。讲者备注无需粘贴。
3. 如有“原件排版”说明，备好对应论文原图，按指定图位原样放入。提示词本身不含原图。生成后，对照论文核实图例、坐标轴、单位和数值。

## 其他安装方式

- **手动安装**　[下载仓库 ZIP](https://github.com/975301854-cell/mindy-xs-skill/archive/refs/heads/main.zip)，解压后将包含 [SKILL.md](SKILL.md) 的目录命名为 `mindy-xs-skill`，保留配套文件。使用 Codex 时放入 `~/.codex/skills/`。
- **不支持技能目录的 Agent**　复制[单文件提示词版](references/portable.md)的完整内容，再上传自己的材料并说明汇报需求。

想先看输出格式，可以查看[三种图源的提示词示例](references/prompt_template.md)。
