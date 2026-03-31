# -*- coding: utf-8 -*-
"""
配置文件 - Gemini珠宝设计自动化
所有可配置项集中在此文件
"""
import os
import re

# ========== 路径配置 ==========
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMAGE_DIR = os.path.join(BASE_DIR, "图片")
OUTPUT_DIR = os.path.join(BASE_DIR, "输出")
PROMPTS_FILE = os.path.join(BASE_DIR, "prompts.txt")

# ========== 浏览器配置 ==========
CHROME_PORT = 9222
GEMINI_URL = "https://gemini.google.com/app"

# ========== Prompt前缀（触发Gemini文生图）==========
PROMPT_PREFIX = "Generate an image: "

# ========== 时间配置（秒）==========
DELAY_AFTER_NAV = 3          # 导航后等待
DELAY_AFTER_UPLOAD = 2       # 图片上传后等待
DELAY_AFTER_SEND = 5         # 发送后初始等待
GENERATION_TIMEOUT = 120     # 生成超时
GENERATION_POLL = 2          # 检测生成完成的轮询间隔
DELAY_BETWEEN_VARIANTS = 3   # 变体之间间隔

# ========== Prompt解析 ==========

def parse_prompts(filepath=None):
    """从prompts.txt解析所有变体prompt，返回 {variant_id: prompt_text}"""
    filepath = filepath or PROMPTS_FILE
    prompts = {}
    current_id = None
    current_lines = []

    with open(filepath, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip()
            # 检测变体/概念头: "--- 变体1A：..." 或 "--- 概念5A：..."
            if line.startswith("--- ") and ("：" in line or ":" in line):
                # 保存上一段
                if current_id and current_lines:
                    text = "\n".join(current_lines).strip()
                    if text:
                        prompts[current_id] = text
                # 提取ID
                match = re.search(r"(\d+[A-D])", line)
                if match:
                    current_id = match.group(1)
                    current_lines = []
                else:
                    current_id = None
            elif current_id is not None:
                # 跳过分隔线和组标题
                if line.startswith("===") or line.startswith("---"):
                    # 遇到新分隔线则结束当前段
                    if current_lines:
                        text = "\n".join(current_lines).strip()
                        if text:
                            prompts[current_id] = text
                        current_id = None
                        current_lines = []
                elif line.startswith("底图：") or line.startswith("组") or line.startswith("【"):
                    # 跳过元信息行
                    if current_lines:
                        text = "\n".join(current_lines).strip()
                        if text:
                            prompts[current_id] = text
                        current_id = None
                        current_lines = []
                else:
                    current_lines.append(line)

    # 保存最后一段
    if current_id and current_lines:
        text = "\n".join(current_lines).strip()
        if text:
            prompts[current_id] = text

    return prompts


# ========== 组和变体定义 ==========

# 解析prompt文本
_PROMPTS = parse_prompts()

GROUPS = {
    "1": {
        "name": "组1_球体开口戒",
        "base_image": os.path.join(IMAGE_DIR, "屏幕截图 2026-03-31 180915.jpg"),
        "variants": {
            "1A": {"label": "水滴形", "prompt": _PROMPTS.get("1A", "")},
            "1B": {"label": "光面磨砂", "prompt": _PROMPTS.get("1B", "")},
            "1C": {"label": "莲花苞", "prompt": _PROMPTS.get("1C", "")},
            "1D": {"label": "不等方块", "prompt": _PROMPTS.get("1D", "")},
        },
    },
    "2": {
        "name": "组2_四叶草浮雕",
        "base_image": os.path.join(IMAGE_DIR, "屏幕截图 2026-03-31 181004.jpg"),
        "variants": {
            "2A": {"label": "六芒星", "prompt": _PROMPTS.get("2A", "")},
            "2B": {"label": "心形浮雕", "prompt": _PROMPTS.get("2B", "")},
            "2C": {"label": "几何线条", "prompt": _PROMPTS.get("2C", "")},
            "2D": {"label": "小太阳", "prompt": _PROMPTS.get("2D", "")},
        },
    },
    "3": {
        "name": "组3_螺旋纹理",
        "base_image": os.path.join(IMAGE_DIR, "屏幕截图 2026-03-31 180845.jpg"),
        "variants": {
            "3A": {"label": "波浪纹", "prompt": _PROMPTS.get("3A", "")},
            "3B": {"label": "蜂巢纹", "prompt": _PROMPTS.get("3B", "")},
            "3C": {"label": "纯光面", "prompt": _PROMPTS.get("3C", "")},
            "3D": {"label": "竹节纹", "prompt": _PROMPTS.get("3D", "")},
        },
    },
    "4": {
        "name": "组4_编织球对比",
        "base_image": os.path.join(IMAGE_DIR, "1.jpg"),
        "variants": {
            "4A": {"label": "锤击纹", "prompt": _PROMPTS.get("4A", "")},
            "4B": {"label": "花苞造型", "prompt": _PROMPTS.get("4B", "")},
            "4C": {"label": "一球一环", "prompt": _PROMPTS.get("4C", "")},
        },
    },
    "5": {
        "name": "组5_纯文生图",
        "base_image": None,  # 纯文生图不需要底图
        "variants": {
            "5A": {"label": "扭麻花", "prompt": _PROMPTS.get("5A", "")},
            "5B": {"label": "碎冰面", "prompt": _PROMPTS.get("5B", "")},
            "5C": {"label": "莫比乌斯", "prompt": _PROMPTS.get("5C", "")},
            "5D": {"label": "字母环", "prompt": _PROMPTS.get("5D", "")},
        },
    },
    "6": {
        "name": "组6_自然有机",
        "base_image": None,
        "variants": {
            "6A": {"label": "海洋涌流", "prompt": _PROMPTS.get("6A", "")},
            "6B": {"label": "种荚花苞", "prompt": _PROMPTS.get("6B", "")},
            "6C": {"label": "沙丘", "prompt": _PROMPTS.get("6C", "")},
            "6D": {"label": "竹节", "prompt": _PROMPTS.get("6D", "")},
        },
    },
    "7": {
        "name": "组7_建筑几何",
        "base_image": None,
        "variants": {
            "7A": {"label": "粗犷建筑", "prompt": _PROMPTS.get("7A", "")},
            "7B": {"label": "螺旋建筑", "prompt": _PROMPTS.get("7B", "")},
            "7C": {"label": "悬索桥", "prompt": _PROMPTS.get("7C", "")},
            "7D": {"label": "拱门", "prompt": _PROMPTS.get("7D", "")},
        },
    },
    "8": {
        "name": "组8_抽象雕塑",
        "base_image": None,
        "variants": {
            "8A": {"label": "纯粹体量", "prompt": _PROMPTS.get("8A", "")},
            "8B": {"label": "不对称平衡", "prompt": _PROMPTS.get("8B", "")},
            "8C": {"label": "液态金属", "prompt": _PROMPTS.get("8C", "")},
            "8D": {"label": "叠石", "prompt": _PROMPTS.get("8D", "")},
        },
    },
    "9": {
        "name": "组9_质感对比",
        "base_image": None,
        "variants": {
            "9A": {"label": "光哑对比", "prompt": _PROMPTS.get("9A", "")},
            "9B": {"label": "锤纹丝绸", "prompt": _PROMPTS.get("9B", "")},
            "9C": {"label": "编织光影", "prompt": _PROMPTS.get("9C", "")},
            "9D": {"label": "冰霜结晶", "prompt": _PROMPTS.get("9D", "")},
        },
    },
}


def get_output_dir(group_id):
    """获取指定组的输出目录路径"""
    return os.path.join(OUTPUT_DIR, GROUPS[group_id]["name"])


def build_task_list(group_filter=None, variant_filter=None):
    """构建任务列表
    Args:
        group_filter: 组号列表 如 ["1", "5"]，None=全部
        variant_filter: 变体ID列表 如 ["1A", "2B"]，None=全部
    Returns:
        list of dict: [{"group_id": "1", "variant_id": "1A"}, ...]
    """
    tasks = []
    for gid, ginfo in GROUPS.items():
        if group_filter and gid not in group_filter:
            continue
        for vid in ginfo["variants"]:
            if variant_filter and vid not in variant_filter:
                continue
            if not ginfo["variants"][vid]["prompt"]:
                continue  # 跳过解析失败的prompt
            tasks.append({"group_id": gid, "variant_id": vid})
    return tasks
