# -*- coding: utf-8 -*-
"""
Gemini珠宝设计自动化 - 主控脚本
用法:
    python gemini_auto.py                    # 运行所有变体
    python gemini_auto.py --groups 1,5       # 只运行组1和组5
    python gemini_auto.py --variants 1A,2A   # 只运行指定变体
    python gemini_auto.py --dry-run          # 预览任务列表
    python gemini_auto.py --no-pause         # 全自动（不暂停）
"""
import argparse
import logging
import os
import sys
import time
from datetime import datetime

import config
from gemini_page import GeminiPage, GeminiPageError, GenerationTimeoutError

# ========== 日志配置 ==========

def setup_logging():
    """配置日志：同时输出到控制台和文件"""
    logger = logging.getLogger("gemini_auto")
    logger.setLevel(logging.DEBUG)

    # 控制台 - INFO级别
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", datefmt="%H:%M:%S"))
    logger.addHandler(ch)

    # 文件 - DEBUG级别
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(config.BASE_DIR, f"log_{timestamp}.txt")
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)

    logger.info(f"日志文件: {log_file}")
    return logger


# ========== 命令行参数 ==========

def parse_args():
    parser = argparse.ArgumentParser(description="Gemini珠宝设计自动化")
    parser.add_argument("--groups", type=str, default=None,
                        help='运行指定组，逗号分隔 (如 "1,5")')
    parser.add_argument("--variants", type=str, default=None,
                        help='运行指定变体，逗号分隔 (如 "1A,2B,5A")')
    parser.add_argument("--port", type=int, default=config.CHROME_PORT,
                        help=f"Chrome调试端口 (默认 {config.CHROME_PORT})")
    parser.add_argument("--dry-run", action="store_true",
                        help="只预览任务列表，不执行")
    parser.add_argument("--no-pause", action="store_true",
                        help="全自动模式，生成后不暂停")
    parser.add_argument("--timeout", type=int, default=config.GENERATION_TIMEOUT,
                        help=f"生成超时秒数 (默认 {config.GENERATION_TIMEOUT})")
    return parser.parse_args()


# ========== 核心流程 ==========

def process_variant(gemini, group_id, variant_id, timeout, pause=True):
    """处理单个变体的完整流程
    Returns:
        tuple: (success: bool, message: str, saved_paths: list)
    """
    group = config.GROUPS[group_id]
    variant = group["variants"][variant_id]
    output_dir = config.get_output_dir(group_id)

    logger = logging.getLogger("gemini_auto")
    logger.info(f"--- {variant_id}: {variant['label']} ---")

    # 1. 新对话
    logger.info("开启新对话...")
    gemini.start_new_conversation()
    time.sleep(config.DELAY_AFTER_NAV)

    # 2. 先输入prompt（Ctrl+A会清空编辑器，所以必须在图片之前）
    full_prompt = config.PROMPT_PREFIX + variant["prompt"]
    logger.info("输入Prompt...")
    gemini.input_prompt(full_prompt)
    time.sleep(0.5)

    # 3. 再粘贴底图（组5跳过）— 图片追加到prompt后面，不会被清除
    if group["base_image"]:
        logger.info(f"上传底图: {os.path.basename(group['base_image'])}")
        success = gemini.upload_image(group["base_image"])
        if not success:
            return False, "图片上传失败", []
        time.sleep(config.DELAY_AFTER_UPLOAD)

    # 4. 发送
    logger.info("发送...")
    gemini.send_prompt()
    time.sleep(config.DELAY_AFTER_SEND)

    # 5. 等待生成
    try:
        images = gemini.wait_for_generation(
            timeout=timeout,
            poll_interval=config.GENERATION_POLL,
        )
    except GenerationTimeoutError as e:
        # 超时 - 保存截图作为参考
        gemini.save_page_screenshot(output_dir, f"{variant_id}_{variant['label']}_timeout.png")
        return False, str(e), []

    # 6. 保存图片
    if images:
        saved = gemini.save_images(images, output_dir, variant_id, variant["label"])
        msg = f"保存了 {len(saved)} 张图片到 {output_dir}"
        logger.info(msg)
        for p in saved:
            logger.info(f"  -> {os.path.basename(p)}")

        # 暂停让用户检查
        if pause:
            user_input = input(
                f"\n[暂停] {variant_id} 完成. "
                f"按Enter继续, 输入 skip 跳过当前组, 输入 quit 退出: "
            ).strip().lower()
            if user_input == "quit":
                return True, msg, saved, "quit"
            elif user_input == "skip":
                return True, msg, saved, "skip"

        return True, msg, saved
    else:
        # 没有图片 - 保存页面截图
        screenshot = gemini.save_page_screenshot(
            output_dir, f"{variant_id}_{variant['label']}_noimage.png"
        )
        msg = "未检测到生成图片"
        if screenshot:
            msg += f"，已保存页面截图"
        logger.warning(msg)

        if pause:
            user_input = input(
                f"\n[暂停] {variant_id} 未生成图片. "
                f"按Enter继续, 输入 skip 跳过当前组, 输入 quit 退出: "
            ).strip().lower()
            if user_input == "quit":
                return False, msg, [], "quit"
            elif user_input == "skip":
                return False, msg, [], "skip"

        return False, msg, []


def main():
    args = parse_args()
    logger = setup_logging()

    # 解析过滤条件
    group_filter = args.groups.split(",") if args.groups else None
    variant_filter = [v.upper() for v in args.variants.split(",")] if args.variants else None

    # 构建任务列表
    tasks = config.build_task_list(group_filter, variant_filter)
    if not tasks:
        logger.error("没有匹配的任务。请检查 --groups 或 --variants 参数。")
        return

    # 打印任务列表
    logger.info(f"{'=' * 50}")
    logger.info(f"  Gemini 珠宝设计自动化")
    logger.info(f"  任务数: {len(tasks)}")
    logger.info(f"  模式: {'全自动' if args.no_pause else '半自动（每步暂停）'}")
    logger.info(f"{'=' * 50}")

    for t in tasks:
        gid, vid = t["group_id"], t["variant_id"]
        group = config.GROUPS[gid]
        variant = group["variants"][vid]
        has_img = "+" + os.path.basename(group["base_image"]) if group["base_image"] else "纯文生图"
        logger.info(f"  [{vid}] {variant['label']} ({has_img})")

    if args.dry_run:
        logger.info("\n[DRY RUN] 预览完毕，未执行任何操作。")
        return

    # 连接浏览器
    logger.info(f"\n连接Chrome (port={args.port})...")
    try:
        gemini = GeminiPage(port=args.port)
    except GeminiPageError as e:
        logger.error(str(e))
        return

    # 创建输出目录
    for gid in config.GROUPS:
        os.makedirs(config.get_output_dir(gid), exist_ok=True)

    # 执行任务
    results = {"success": [], "failed": [], "skipped": []}
    current_group = None
    skip_group = False

    for i, task in enumerate(tasks):
        gid, vid = task["group_id"], task["variant_id"]

        # 检测组切换
        if gid != current_group:
            current_group = gid
            skip_group = False
            logger.info(f"\n{'=' * 40}")
            logger.info(f"  组 {gid}: {config.GROUPS[gid]['name']}")
            logger.info(f"{'=' * 40}")

        if skip_group:
            results["skipped"].append(vid)
            logger.info(f"[{i + 1}/{len(tasks)}] 跳过 {vid} (用户选择跳过本组)")
            continue

        logger.info(f"\n[{i + 1}/{len(tasks)}] 开始处理 {vid}")

        try:
            result = process_variant(
                gemini, gid, vid,
                timeout=args.timeout,
                pause=not args.no_pause,
            )

            # 解包结果（可能有3或4个值）
            if len(result) == 4:
                success, msg, paths, action = result
                if action == "quit":
                    results["success" if success else "failed"].append(vid)
                    logger.info("用户选择退出。")
                    break
                elif action == "skip":
                    results["success" if success else "failed"].append(vid)
                    skip_group = True
                    continue
            else:
                success, msg, paths = result

            results["success" if success else "failed"].append(vid)

        except Exception as e:
            logger.error(f"  处理异常: {e}", exc_info=True)
            results["failed"].append(vid)
            # 保存错误截图
            try:
                gemini.save_page_screenshot(
                    config.OUTPUT_DIR,
                    f"error_{vid}_{int(time.time())}.png",
                )
            except Exception:
                pass

        # 变体间延迟
        if i < len(tasks) - 1:
            time.sleep(config.DELAY_BETWEEN_VARIANTS)

    # 打印汇总
    logger.info(f"\n{'=' * 50}")
    logger.info(f"  执行完毕!")
    logger.info(f"  成功: {len(results['success'])} - {', '.join(results['success']) or '无'}")
    logger.info(f"  失败: {len(results['failed'])} - {', '.join(results['failed']) or '无'}")
    logger.info(f"  跳过: {len(results['skipped'])} - {', '.join(results['skipped']) or '无'}")
    logger.info(f"{'=' * 50}")


if __name__ == "__main__":
    main()
