# CONTEXT SUMMARY

## 1. 项目目标

本项目当前目标是实现“老师授权手写样本 -> 老师风格 glyph library -> 透明背景评语图 -> 融合到试卷指定区域”的闭环原型。

完整大方向：

1. 离线收集老师授权手写样本。
2. 切分/清洗成 few-shot 参考 glyph。
3. 使用 MX-Font 生成约 2000 个常用中文字符和标点。
4. 将生成结果标准化为可复用 glyph library。
5. layout engine 将评语文本转成字形序列并渲染成透明 PNG。
6. 用网页工具上传试卷图、框选位置、调参数，并把透明评语图融合到指定区域。

当前已经做到第 6 步的本地可运行版本。

## 2. 当前代码目录和数据集目录

主工作目录：

```text
/Users/maruimi/Desktop/Desktop/codex/projects/handwriting_generation/mxfont
```

相关 repo：

```text
/Users/maruimi/Desktop/Desktop/codex/projects/handwriting_generation/fewshot-font-generation
/Users/maruimi/Desktop/Desktop/codex/projects/handwriting_generation/mxfont
```

实际使用的是 `mxfont`，因为它自带 `generator.pth`，可以直接跑推理。`fewshot-font-generation` 是 unified benchmark，可以参考，但当前没有作为主流程。

关键数据目录：

```text
data/raw/wht/
```

原始老师手写样本，7 张 JPG。每张图 3 个字，最后一张 2 个字。

```text
data/teachers/teacher_001/
```

从原始图切出的 few-shot 参考 glyph，共 20 张，格式为 `128x128` 灰度黑字白底 PNG。

```text
data/glyph_targets/comment_2000.json
```

目标生成字符表，共 2017 个字符：2000 个中文字符 + 17 个中文标点。

```text
glyph_library/teacher_001/
```

最终标准化 glyph library。

结构：

```text
glyph_library/teacher_001/
  manifest.json
  glyphs/
    结.png
    构.png
    ...
    uFF0C.png
    u3002.png
```

说明：

- 中文字符文件名直接用字符，如 `结.png`。
- 标点用 Unicode 文件名，如 `uFF0C.png` 表示 `，`。
- `manifest.json` 是 layout engine 的入口，包含字符到文件、bbox、advance、tile_size 等信息。

示例输出：

```text
result/comment_layout_sample_wide.png
result/comment_layout_sample_wide_on_white.png
result/web_outputs/latest_composed.png
result/web_outputs/latest_comment_overlay.png
result/web_outputs/browser_app.png
```

`comment_layout_sample_wide.png` 是透明 RGBA 评语图；`on_white` 是白底预览。
`result/web_outputs/` 是网页工具的最新融合结果、透明评语图和浏览器预览截图。

## 3. Conda 环境名称和运行命令

远端 GPU 使用的是 root 用户默认 conda base 环境：

```text
conda env: base
python: 3.8.10
torch: 1.8.1+cu111
torchvision: 0.9.1+cu111
GPU: NVIDIA GeForce RTX 3080 Ti 12GB
driver: 535.104.05
```

已安装依赖：

```text
sconf
numpy==1.21.2
scipy==1.10.1
scikit-image==0.21.0
fonttools
jsonlib-python3
Pillow==9.5.0
tqdm
```

注意：

- 不要用 Pillow 10+，原项目里有 `font.getsize()`，新版 Pillow 可能不兼容。
- 不要用 NumPy 2.x，旧 PyTorch 环境容易冲突。
- SSH 密码不要写入仓库或文档。需要远端密码时向用户确认。

远端工作路径：

```text
/root/autodl-tmp/handwriting_generation/mxfont
```

远端生成命令：

```bash
cd /root/autodl-tmp/handwriting_generation/mxfont

python tools/generate_teacher_glyphs.py \
  --teacher-dir data/teachers/teacher_001 \
  --teacher-id teacher_001 \
  --chars data/glyph_targets/comment_2000.json \
  --result-dir result/teacher_001_2000_v2 \
  --batch-size 32
```

本地构建/渲染命令：

```bash
cd /Users/maruimi/Desktop/Desktop/codex/projects/handwriting_generation/mxfont

python tools/build_glyph_targets.py \
  --output data/glyph_targets/comment_2000.json \
  --limit 2000

python tools/build_glyph_library.py \
  --generated-dir result/teacher_001_2000_v2/teacher_001 \
  --output-dir glyph_library/teacher_001 \
  --teacher-id teacher_001

python tools/render_comment_layout.py \
  --library-dir glyph_library/teacher_001 \
  --text '结构完整，语言流畅，继续努力。' \
  --output result/comment_layout_sample_wide.png \
  --font-size 96 \
  --max-width 1700
```

本地网页工具运行命令：

```bash
cd /Users/maruimi/Desktop/Desktop/codex/projects/handwriting_generation/mxfont

/opt/anaconda3/bin/python -m flask --app app run --host 127.0.0.1 --port 7861
```

也可以直接运行：

```bash
python app.py
```

`app.py` 默认监听 `http://127.0.0.1:7860`。如果 7860 已被旧服务占用，就用 Flask CLI 指定 7861 或其他端口。

当前本地没有保留完整 `result/teacher_001_2000_v2/teacher_001` 生成目录，只保留了标准化后的 `glyph_library/teacher_001`。需要完整生成图时可以在远端重新跑 `generate_teacher_glyphs.py`。

## 4. 已经修改/新增过哪些文件

新增配置：

```text
cfgs/eval_teacher.yaml
```

新增工具：

```text
app.py
tools/build_glyph_targets.py
tools/generate_teacher_glyphs.py
tools/build_glyph_library.py
tools/render_comment_layout.py
web/templates/index.html
web/static/app.css
web/static/app.js
```

新增数据：

```text
data/raw/wht/*.jpg
data/teachers/teacher_001/*.png
data/teachers/teacher_001_preview.png
data/glyph_targets/comment_2000.json
glyph_library/teacher_001/**
result/comment_layout_sample_wide.png
result/comment_layout_sample_wide_on_white.png
result/web_outputs/latest_composed.png
result/web_outputs/latest_comment_overlay.png
result/web_outputs/browser_app.png
```

当前 `git status --short` 主要显示这些本轮已修改文件：

```text
 M CONTEXT_SUMMARY.md
 M app.py
 M result/web_outputs/browser_app.png
 M result/web_outputs/latest_comment_overlay.png
 M result/web_outputs/latest_composed.png
 M web/static/app.css
 M web/static/app.js
 M web/templates/index.html
```

注意：本地还可能有 `__pycache__/app.cpython-313.pyc` 的运行产物变化，不属于核心代码。
原始 `mxfont` repo 的核心模型代码基本未改。

## 5. 数据集格式等关键设定

### 老师 few-shot 参考样本

路径：

```text
data/teachers/teacher_001/*.png
```

格式：

```text
128x128
grayscale L
black ink on white background
```

当前样本名是：

```text
sample_001.png ... sample_020.png
```

MX-Font 原始推理代码不依赖参考图文件名语义，只把同一目录下图片当作同一风格参考。后续若要兼容其他训练/评估代码，可以考虑按真实汉字重命名。

### 目标字表

路径：

```text
data/glyph_targets/comment_2000.json
```

格式：

```json
["结", "构", "完", "整", "...", "，", "。"]
```

注意：

- 最初用 decomposition 过滤过目标字，导致 `畅` 这种 source font 支持但 decomposition 缺失的字被漏掉。
- 已改为只按 source font 覆盖过滤，因为 MX-Font 推理阶段不需要 decomposition。

### 标准 glyph library

路径：

```text
glyph_library/teacher_001/
```

每个 glyph 是透明 RGBA PNG，tile size 为 `128x128`。

`build_glyph_library.py` 会做：

- 灰度白底图转 alpha mask。
- alpha 阈值清理。
- 小连通域噪点移除。
- 生成 `manifest.json`。

`manifest.json` 中每个字符包含：

```json
{
  "file": "glyphs/结.png",
  "codepoint": "U+7ED3",
  "bbox": [x0, y0, x1, y1],
  "advance": 0.95,
  "tile_size": [128, 128],
  "ink_width_ratio": 0.5
}
```

## 6. 设计方案

### 生成阶段

不用原始 `eval.py` 做 2000 字生成，因为它会对每个目标字重复编码同一组老师参考字，显存和速度都不理想。

新增 `tools/generate_teacher_glyphs.py`：

1. 加载 `generator.pth`。
2. 读取 `teacher_001` 的 20 张参考字。
3. 一次性编码并缓存 style facts。
4. 分 batch 渲染 source font 中的目标字符。
5. 将 style facts 与目标字 content facts 合成并 decode。
6. 输出 char-named PNG。

远端实测：

- 原版 `eval.py`：`batch_size=8/4/2` 都容易 OOM，`batch_size=1` 可跑但慢。
- 优化脚本：`batch_size=32` 成功生成 2017 字。

### 标准库阶段

模型输出是白底灰度/黑字图，不适合直接端侧贴图。

标准化成：

```text
transparent RGBA glyph + manifest metrics
```

这样 layout engine 和端侧融合都只需要处理透明图层。

### 排版阶段

`tools/render_comment_layout.py`：

- 输入评语文本。
- 按字符查 `manifest.json`。
- 将每个字渲染为 RGBA glyph。
- 支持自动换行、字间距、行高、轻微 jitter 和 rotate。
- 输出透明背景 PNG。

标点设计：

- 一开始标点也从模型 glyph library 取，但模型生成的标点粗细和形状不稳定。
- 现在 layout 层对常见标点 `，。！？；：、` 使用手绘小笔迹规则。
- 默认 `--punctuation-opacity-scale 0.7`，使标点粗细/颜色更接近汉字。

### 试卷融合网页工具

`app.py` + `web/`：

- 用户上传试卷图片。
- 在 canvas 上拖拽创建评语区域；生成后仍可拖动四个角做整体旋转和等比例缩放，也可以切到“移动四边形”模式平移整个区域。
- 前端四角拖动被约束为“旋转矩形”：拖任意角时，以对角点为锚点做相似变换，保持字形比例，不允许透视梯形、菱形或非等比拉伸。
- 输入评语文本。
- 调整颜色、字号、笔宽、透明度、标点透明度、行高、字距、抖动、单字旋转、整体角度、边距、融合模式。
- 后端调用 `render_comment(...)` 生成透明评语图。
- 将完整透明评语图按相似变换贴到区域内：只做整体旋转、等比例缩放和平移，不做透视或非等比拉伸，避免字体被拉长/扭曲。
- 框选区域再小也不会裁切评语，而是整体缩小后完整显示。
- 当四边形是明显长条或高度不足一行时，后端会按单行生成评语再整体缩放进四边形，避免末尾内容换行或丢失。
- 旋转方向已修正：canvas/图片坐标的 y 轴向下，而 PIL 的 `rotate` 角度方向相反，所以后端把屏幕角度取反后再旋转图像。
- 返回浏览器预览图和下载链接。

后端接口：

```text
POST /api/render
```

关键表单字段：

```text
paper: image file
text: comment text
region: {"x": 360, "y": 220, "w": 850, "h": 240}
quad: [{"x": 360, "y": 220}, {"x": 1210, "y": 220}, {"x": 1210, "y": 320}, {"x": 360, "y": 320}]
ink_color: #be1818 or 190,24,24
font_size / opacity / stroke_width / punctuation_opacity_scale / line_height / letter_spacing
jitter / rotate / global_angle / padding / blend_mode
```

关键返回字段：

```text
raw_overlay_size: 生成后、适配前的完整评语图尺寸
overlay_size: 相似变换后的评语图尺寸
target_size: 框选区域的平均宽高
fit_scale: 等比例缩放比例
angle: 按用户屏幕坐标理解的最终倾斜角度
warped: false
similarity_transform: true
```

融合模式：

- `normal`: 普通 alpha composite。
- `multiply`: 简单正片叠底，更像红笔压在纸面上。
- `paper_ink`: 默认真实红笔模式。会柔化字迹边缘，加入轻微 alpha/传感器噪声，用框选区域的局部亮度、纸纹和格线/黑字暗部调制红色与透明度，降低“贴上去”的分离感。

## 7. 当前已经完成的任务

- 下载并理解 `fewshot-font-generation` 和 `mxfont`。
- 确认主流程使用 `mxfont`，因为有 `generator.pth`。
- 检查远端 GPU 环境，补齐依赖。
- 将本地 `mxfont` 上传远端。
- 切分原始老师样本：
  - 输入：`data/raw/wht/*.jpg`
  - 输出：`data/teachers/teacher_001/*.png`
  - 共 20 个 few-shot 参考 glyph。
- 生成 `comment_2000.json`，共 2017 个目标字符。
- 远端生成 2017 个老师风格 glyph。
- 构建本地标准化 `glyph_library/teacher_001`。
- 实现 layout engine。
- 实现本地网页融合工具：
  - 上传试卷图片。
  - 在图片上拖拽创建评语区域。
  - 生成后继续拖动四角做无形变旋转/等比缩放，或使用“移动四边形”按钮平移整体区域，并自动重新生成。
  - 修复四角拖动导致字体透视/拉伸的问题：后端不再用 perspective warp，前端也不再允许任意四边形变形。
  - 修复旋转方向写反的问题：框向左倾时文字现在也向左倾。
  - 参数调节。
  - 后端生成完整透明评语图，通过相似变换适配到区域并融合到原图。
  - 输出预览和 PNG 下载。
- 渲染示例：

```text
结构完整，语言流畅，继续努力。
```

输出：

```text
result/comment_layout_sample_wide.png
result/comment_layout_sample_wide_on_white.png
```

验证结果：

```text
glyph_count=2017
glyph files=2017
sample output mode=RGBA
sample text no missing glyphs
web API test status=200
web sample missing=[]
similarity_transform=True
warped=False
rotation direction fixed
```

## 8. 还没完成的问题和下一步 TODO

### Glyph library 质量

- 当前 2000 字表是“评语种子字符优先 + source font 顺序补齐”，不是严格中文高频字表。
- TODO：换成更靠谱的现代汉语高频 2000/3500 字表，并加入教育评语常用词覆盖。
- TODO：做 glyph 质量抽检，过滤生成异常的字。
- TODO：建立 missing glyph 自动补生成流程。

### 标点

- 目前常见标点由 layout engine 手绘，效果比模型生成稳定。
- TODO：继续调标点位置、透明度、笔宽，使其更像真实老师手写。
- TODO：中文引号、书名号、括号等目前仍可用 glyph 或后续改为手绘规则。

### Layout engine

- 当前是基础横排中文字符排版。
- TODO：支持目标 bbox 自动字号、自动换行、最大行数、居中/左对齐。
- TODO：支持局部旋转、整体倾斜、行基线抖动。
- TODO：支持更自然的字距随机性和标点挤压。
- TODO：支持输出 bbox/metrics，方便端侧融合。

### 试卷融合

基础网页融合已经完成，但仍是原型。

TODO：

- 根据纸张局部光照/白平衡自动调红笔颜色和透明度。
- 加入更自然的纸面融合，例如局部纹理保留、轻量 Poisson / seamless clone。
- 继续优化超长文本在狭窄区域内的单行/多行策略。
- 可以继续改善四角手柄的鼠标提示、拖动时的视觉反馈和移动模式的可发现性。
- 支持多块评语区域和批量处理。
- 加更完整的浏览器自动化测试；当前浏览器已验证页面可打开，API 已用真实图片验证融合成功。

### 产物打包

- 当前是每字一个 PNG + manifest。
- TODO：导出 glyph atlas / bitmap font，减少端侧文件数量。
- TODO：增加加载缓存和端侧性能优化。

### 工程化

- TODO：加 README 或命令封装。
- TODO：加基础测试。
- TODO：确定哪些生成数据要纳入 git，哪些应放 artifact/storage。
- TODO：远端登录改用 SSH key，不要依赖密码。

## 9. 重要决策：为什么这么设计

### 为什么选 `mxfont`

`fewshot-font-generation` 更完整，但当前没有权重。`mxfont` 原 repo 自带 `generator.pth`，可以马上生成字形，适合先跑通产品闭环。

### 为什么做标准 glyph library

端侧不适合跑模型。离线生成老师风格字库后，手机只需要：

```text
text -> glyph sequence -> transparent comment image -> blend into essay photo
```

这样端侧更稳定、更快，也更容易控制排版和融合。

### 为什么新增 `generate_teacher_glyphs.py`

原始 `eval.py` 会为每个目标字重复编码老师参考图。生成 2000 字时显存和时间都浪费。新脚本缓存 style facts，一次 style 编码，多批 content decode。

### 为什么目标字表不按 decomposition 过滤

训练时 decomposition 有用，但当前 inference 只需要 source font 渲染出的目标字图。像 `畅` 不在 decomposition 里，但 source font 支持，也能生成。因此目标表只按 source font 覆盖过滤。

### 为什么标点在 layout 层手绘

模型对标点生成不稳定，标点容易变成奇怪粗笔画。评语里最常见的 `，。！？；：、` 由 layout engine 手绘，粗细和透明度更可控。

### 为什么 glyph library 使用 manifest

直接用 `结.png` 这类文件名可读，但标点和特殊字符不适合直接做文件名。manifest 统一维护字符到文件、bbox、advance 等信息，layout engine 只读 manifest。

### 为什么区域适配使用相似变换而不是透视变换

用户希望拖动四个角时，评语只整体旋转、等比例缩放和平移，不能把字形拉长或扭曲。之前的四点 perspective warp 会把文字透视到任意四边形里，视觉上容易出现字被压扁、拉伸或朝奇怪方向倾斜。现在前端把四角拖动约束为旋转矩形，后端用 `fit_overlay_to_oriented_box(...)` 做相似变换，返回 `similarity_transform=True`、`warped=False`。

### 为什么后端旋转角要取反

canvas/图片坐标系的 y 轴向下，`atan2` 得到的是屏幕坐标中的倾斜角；Pillow `Image.rotate(...)` 的正角方向与这个屏幕角度相反。因此后端使用：

```python
screen_angle = oriented_box_angle(quad) + global_angle
image_angle = -screen_angle
```

这样框向左倾时，文字也会向左倾。

## 10. 新对话继续工作时应该先读哪些文件

建议按这个顺序读：

```text
CONTEXT_SUMMARY.md
tools/render_comment_layout.py
app.py
web/templates/index.html
web/static/app.js
web/static/app.css
tools/build_glyph_library.py
tools/generate_teacher_glyphs.py
tools/build_glyph_targets.py
glyph_library/teacher_001/manifest.json
cfgs/eval_teacher.yaml
data/glyph_targets/comment_2000.json
datasets/imagefolder_dataset.py
eval.py
models/generator.py
```

看图像质量时先打开：

```text
data/teachers/teacher_001_preview.png
result/comment_layout_sample_wide_on_white.png
```

继续实现端侧融合时，重点从 `tools/render_comment_layout.py` 的输出 RGBA 图开始接。透明评语图已经可作为下一阶段输入。
