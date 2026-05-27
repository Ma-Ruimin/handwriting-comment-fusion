#!/usr/bin/env python3
"""Build a target character list for teacher-comment glyph generation."""

import argparse
import json
from pathlib import Path


COMMENT_SEED_TEXT = """
结构完整语言流畅继续努力书写认真卷面整洁中心明确内容具体层次清楚条理分明
开头自然结尾有力过渡恰当详略得当重点突出表达准确用词生动语句通顺标点正确
观察细致想象丰富感情真挚立意新颖材料充实描写具体叙事完整主题鲜明观点明确
审题准确思路清晰逻辑严密论证充分例子恰当引用合理分析深入表达有条理
字迹工整格式规范行文自然文从字顺积累丰富佳句较多有真情实感有生活气息
能够围绕主题展开叙述情节完整人物形象鲜明环境描写细致心理描写真实
动作描写传神语言描写生动细节描写到位修辞运用恰当比喻形象拟人自然排比有气势
建议加强审题注意标点减少错别字注意分段注意书写速度保持卷面整洁
希望今后多读多写多积累勤观察勤思考勤修改提升表达能力增强文章感染力
文章选材贴近生活叙述较完整但内容还可以更加充实语言还可以更加凝练
结尾可以进一步深化主题开头可以更加吸引人段落之间衔接还需加强
个别语句不够通顺部分内容略显空泛事例还可再具体一些
总体来看进步明显基础扎实态度端正完成较好值得表扬再接再厉
优良中差等级评语作文日记周记读后感观后感说明文记叙文议论文应用文
请认真订正错误加强阅读训练注意积累素材提升审美表达保持良好习惯
"""

PUNCTUATION = "，。！？；：、“”‘’（）《》【】"


def dedupe(chars):
    seen = set()
    out = []
    for char in chars:
        if char and char not in seen:
            seen.add(char)
            out.append(char)
    return out


def is_cjk(char):
    return "\u4e00" <= char <= "\u9fff"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-chars", default="data/ttfs/val/MaShanZheng-Regular.txt")
    parser.add_argument("--decomposition", default="data/chn_decomposition.json")
    parser.add_argument("--output", default="data/glyph_targets/comment_2000.json")
    parser.add_argument("--limit", type=int, default=2000, help="Number of CJK characters to include.")
    parser.add_argument("--include-punctuation", action="store_true", default=True)
    args = parser.parse_args()

    source_chars = Path(args.source_chars).read_text(encoding="utf-8")
    source_set = set(source_chars)

    seed_chars = [
        char for char in COMMENT_SEED_TEXT
        if is_cjk(char) and char in source_set
    ]
    filler_chars = [
        char for char in source_chars
        if is_cjk(char)
    ]

    cjk_targets = dedupe(seed_chars + filler_chars)[:args.limit]
    punct_targets = [char for char in PUNCTUATION if char in source_set] if args.include_punctuation else []
    targets = cjk_targets + [char for char in punct_targets if char not in cjk_targets]

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(targets, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"wrote {len(targets)} targets to {output}")
    print(f"cjk={len(cjk_targets)} punctuation={len(targets) - len(cjk_targets)}")


if __name__ == "__main__":
    main()
