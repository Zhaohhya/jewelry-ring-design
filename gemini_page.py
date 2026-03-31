# -*- coding: utf-8 -*-
"""
Gemini页面交互层 - 封装所有DOM操作
当Google更新UI时，只需修改此文件中的选择器
"""
import base64
import logging
import os
import time

from DrissionPage import ChromiumPage, ChromiumOptions

logger = logging.getLogger("gemini_auto")


class GeminiPageError(Exception):
    pass


class ElementNotFoundError(GeminiPageError):
    pass


class GenerationTimeoutError(GeminiPageError):
    pass


# ========== 选择器定义（基于实际Gemini DOM诊断结果）==========

# 输入框: Quill编辑器
INPUT_SELECTORS = [
    'css:div.ql-editor[role="textbox"]',
    'css:.ql-editor[contenteditable="true"]',
    'css:div[aria-label="Enter a prompt for Gemini"]',
    'css:[contenteditable="true"][role="textbox"]',
]

# 发送按钮
SEND_SELECTORS = [
    'css:button[aria-label="Send message"]',
    'css:button[aria-label*="Send" i]',
]

# 用于检测生成完成的信号
STOP_BUTTON_SELECTORS = [
    'css:button[aria-label*="Stop" i]',
    'css:button[aria-label*="停止" i]',
]


class GeminiPage:
    """Gemini网页自动化交互层"""

    def __init__(self, port=9222):
        """连接到已有的Chrome浏览器
        Args:
            port: Chrome远程调试端口
        """
        self._port = port
        try:
            co = ChromiumOptions()
            co.set_local_port(port)
            self.page = ChromiumPage(addr_or_opts=co)
            logger.info(f"成功连接到Chrome (port={port})")
        except Exception as e:
            raise GeminiPageError(
                f"无法连接Chrome (port={port})。\n"
                f"请确保Chrome已通过 --remote-debugging-port={port} 启动。\n"
                f"错误: {e}"
            )

    def _find_element(self, selector_list, timeout=10, desc="element"):
        """尝试多个选择器，返回第一个匹配的元素"""
        for sel in selector_list:
            try:
                ele = self.page.ele(sel, timeout=min(timeout, 3))
                if ele:
                    return ele
            except Exception:
                continue
        raise ElementNotFoundError(f"未找到 {desc}，已尝试所有选择器")

    def _find_elements(self, selector_list, timeout=5):
        """尝试多个选择器，返回第一个有结果的元素列表"""
        for sel in selector_list:
            try:
                eles = self.page.eles(sel, timeout=min(timeout, 3))
                if eles:
                    return eles
            except Exception:
                continue
        return []

    # ========== 核心操作 ==========

    def _reconnect(self):
        """重新连接浏览器（页面断开后恢复）"""
        logger.info("尝试重新连接浏览器...")
        try:
            co = ChromiumOptions()
            co.set_local_port(self._port)
            self.page = ChromiumPage(addr_or_opts=co)
            logger.info("重新连接成功")
        except Exception as e:
            raise GeminiPageError(f"重新连接失败: {e}")

    def start_new_conversation(self, gemini_url="https://gemini.google.com/app"):
        """导航到Gemini首页开始全新对话，断开时自动重连"""
        logger.debug("开始新对话...")
        for attempt in range(3):
            try:
                self.page.get(gemini_url)
                self.page.wait.doc_loaded(timeout=15)
                time.sleep(3)
                self._pre_send_img_srcs = set()
                try:
                    self._find_element(INPUT_SELECTORS, timeout=15, desc="输入框")
                    logger.debug("新对话页面已就绪")
                except ElementNotFoundError:
                    logger.warning("未检测到输入框，但继续执行")
                return
            except Exception as e:
                if "Disconnected" in str(type(e).__name__) or "断开" in str(e):
                    logger.warning(f"页面已断开 (尝试 {attempt+1}/3)，重新连接...")
                    self._reconnect()
                else:
                    raise

    def _copy_image_to_clipboard(self, image_path):
        """将图片复制到Windows剪贴板（通过PowerShell .NET）"""
        import subprocess

        abs_path = os.path.abspath(image_path).replace("'", "''")
        ps_script = (
            "Add-Type -AssemblyName System.Windows.Forms; "
            "Add-Type -AssemblyName System.Drawing; "
            f"$img = [System.Drawing.Image]::FromFile('{abs_path}'); "
            "[System.Windows.Forms.Clipboard]::SetImage($img); "
            "$img.Dispose()"
        )
        subprocess.run(
            ["powershell", "-command", ps_script],
            timeout=15,
            check=True,
            capture_output=True,
        )

    def upload_image(self, image_path):
        """上传参考图片：复制到剪贴板后Ctrl+V粘贴到Gemini输入框
        Args:
            image_path: 图片的绝对路径
        """
        if not image_path or not os.path.exists(image_path):
            logger.warning(f"图片不存在: {image_path}")
            return False

        abs_path = os.path.abspath(image_path)
        logger.debug(f"上传图片: {abs_path}")

        # 复制图片到剪贴板
        try:
            self._copy_image_to_clipboard(abs_path)
            logger.debug("图片已复制到剪贴板")
        except Exception as e:
            logger.error(f"图片复制到剪贴板失败: {e}")
            return False

        # 点击输入框获取焦点，然后Ctrl+V粘贴
        try:
            editor = self._find_element(INPUT_SELECTORS, timeout=10, desc="输入框")
            editor.click()
            time.sleep(0.3)

            from DrissionPage.common import Keys
            editor.input(Keys.CTRL_V, clear=False)
            time.sleep(3)  # 等待图片加载到输入框

            logger.info("图片上传成功 (剪贴板粘贴)")
            return True
        except Exception as e:
            logger.error(f"图片粘贴失败: {e}")
            return False

    def _copy_to_clipboard(self, text):
        """将文本复制到Windows剪贴板（通过PowerShell，稳定支持多行Unicode）"""
        import subprocess
        import tempfile

        # 写入临时文件，用PowerShell读取并设置剪贴板
        tmp = tempfile.NamedTemporaryFile(
            mode="w", suffix=".txt", delete=False, encoding="utf-8"
        )
        try:
            tmp.write(text)
            tmp.close()
            subprocess.run(
                ["powershell", "-command",
                 f'Get-Content -Raw -Encoding UTF8 "{tmp.name}" | Set-Clipboard'],
                timeout=10,
                check=True,
                capture_output=True,
            )
        finally:
            os.unlink(tmp.name)

    def input_prompt(self, prompt_text):
        """在Gemini输入框中输入prompt文本
        Args:
            prompt_text: 要输入的prompt文本
        """
        editor = self._find_element(INPUT_SELECTORS, timeout=10, desc="输入框")
        editor.click()
        time.sleep(0.3)

        # 方法1（首选）: 剪贴板粘贴 - 最可靠，完美支持多行文本
        try:
            self._copy_to_clipboard(prompt_text)
            time.sleep(0.2)

            from DrissionPage.common import Keys
            # Ctrl+A 清除已有内容
            editor.input(Keys.CTRL_A, clear=False)
            time.sleep(0.1)
            # Ctrl+V 粘贴
            editor.input(Keys.CTRL_V, clear=False)
            time.sleep(0.8)

            # 验证
            text = editor.text
            if text and len(text) > 20:
                logger.info(f"Prompt输入成功 (剪贴板), 长度={len(text)}")
                return
            logger.debug("剪贴板粘贴后文本过短，尝试其他方式")
        except Exception as e:
            logger.debug(f"剪贴板方式失败: {e}")

        # 方法2: 通过Quill编辑器API直接设置文本
        try:
            self.page.run_js(
                """
                const el = arguments[0];
                const text = arguments[1];
                // Quill实例挂在 ql-container 上
                const container = el.closest('.ql-container');
                const quill = container && container.__quill;
                if (quill) {
                    quill.setText(text);
                    return true;
                }
                // 备选：尝试通过Quill全局查找
                if (window.Quill) {
                    const editors = document.querySelectorAll('.ql-editor');
                    for (const ed of editors) {
                        const c = ed.closest('.ql-container');
                        if (c && c.__quill) {
                            c.__quill.setText(text);
                            return true;
                        }
                    }
                }
                return false;
                """,
                editor,
                prompt_text,
            )
            time.sleep(0.5)
            # 用JS读取完整文本来验证（.text属性可能只返回部分）
            full_text = self.page.run_js(
                "return arguments[0].innerText || arguments[0].textContent || '';",
                editor,
            )
            if full_text and len(full_text) > 50:
                logger.info(f"Prompt输入成功 (Quill API), 长度={len(full_text)}")
                return
        except Exception as e:
            logger.debug(f"Quill API方式失败: {e}")

        # 方法3: execCommand逐行插入
        try:
            self.page.run_js(
                """
                const el = arguments[0];
                const text = arguments[1];
                el.focus();
                document.execCommand('selectAll');
                document.execCommand('delete');
                const lines = text.split('\\n');
                for (let i = 0; i < lines.length; i++) {
                    if (i > 0) document.execCommand('insertParagraph', false);
                    if (lines[i]) document.execCommand('insertText', false, lines[i]);
                }
                """,
                editor,
                prompt_text,
            )
            time.sleep(0.5)
            full_text = self.page.run_js(
                "return arguments[0].innerText || arguments[0].textContent || '';",
                editor,
            )
            if full_text and len(full_text) > 50:
                logger.info(f"Prompt输入成功 (execCommand逐行), 长度={len(full_text)}")
                return
        except Exception as e:
            logger.debug(f"execCommand逐行方式失败: {e}")

        raise GeminiPageError("所有Prompt输入方式均失败")

    def _snapshot_existing_images(self):
        """记录当前页面上已有的图片，用于发送后排除底图"""
        self._pre_send_img_srcs = set()
        try:
            all_imgs = self.page.eles("tag:img", timeout=2)
            for img in all_imgs:
                src = img.attr("src") or ""
                if src and len(src) > 100:
                    self._pre_send_img_srcs.add(src)
        except Exception:
            pass
        logger.debug(f"记录已有图片: {len(self._pre_send_img_srcs)}张")

    def send_prompt(self):
        """点击发送按钮"""
        # 发送前快照已有图片（包括刚粘贴的底图）
        self._snapshot_existing_images()
        # 方法1: 找发送按钮并点击
        try:
            send_btn = self._find_element(SEND_SELECTORS, timeout=5, desc="发送按钮")
            send_btn.click()
            logger.debug("已点击发送按钮")
            return
        except ElementNotFoundError:
            pass

        # 方法2: 在输入框中按Enter
        try:
            editor = self._find_element(INPUT_SELECTORS, timeout=3, desc="输入框")
            editor.input("\n")
            logger.debug("已按Enter发送")
            return
        except Exception:
            pass

        # 方法3: 用JS触发Enter键事件
        try:
            self.page.run_js("""
                const editor = document.querySelector('[contenteditable="true"]');
                if (editor) {
                    const event = new KeyboardEvent('keydown', {
                        key: 'Enter', code: 'Enter', keyCode: 13,
                        which: 13, bubbles: true
                    });
                    editor.dispatchEvent(event);
                }
            """)
            logger.debug("已通过JS发送Enter键")
        except Exception as e:
            raise GeminiPageError(f"发送失败: {e}")

    def wait_for_generation(self, timeout=120, poll_interval=2):
        """等待Gemini完成图片生成
        核心逻辑：只要没超时就不放弃，持续等待图片出现
        Args:
            timeout: 最大等待时间（秒）
            poll_interval: 轮询间隔（秒）
        Returns:
            list: 生成的图片元素列表
        """
        start = time.time()
        logger.info(f"等待生成中 (最长{timeout}秒)...")

        # 先等初始响应出现
        time.sleep(5)

        last_img_count = 0
        stable_count = 0
        ever_saw_stop_btn = False  # 是否曾经看到过stop按钮
        no_stop_btn_count = 0

        while time.time() - start < timeout:
            time.sleep(poll_interval)
            elapsed = int(time.time() - start)

            # 检查1: 是否有stop按钮（说明还在生成）
            has_stop_btn = False
            for sel in STOP_BUTTON_SELECTORS:
                try:
                    btn = self.page.ele(sel, timeout=1)
                    if btn:
                        has_stop_btn = True
                        break
                except Exception:
                    pass

            if has_stop_btn:
                ever_saw_stop_btn = True
                no_stop_btn_count = 0
                if elapsed % 10 == 0:
                    logger.debug(f"  生成中... ({elapsed}秒)")
                continue

            no_stop_btn_count += 1

            # 检查2: 在响应中找图片
            images = self._find_response_images()
            current_count = len(images)

            if current_count > 0:
                if current_count == last_img_count:
                    stable_count += 1
                else:
                    stable_count = 0
                last_img_count = current_count

                # 图片数量稳定了3次，认为生成完成
                if stable_count >= 3:
                    logger.info(f"生成完成! 找到{current_count}张图片 ({elapsed}秒)")
                    return images

            # 判断是否真的完成（无图片情况）：
            # 必须同时满足：曾看到stop按钮(说明确实开始过生成) + stop按钮已消失较久
            if ever_saw_stop_btn and no_stop_btn_count >= 5 and current_count == 0:
                # stop按钮消失10秒了还没图片，再最后等一轮
                time.sleep(5)
                images = self._find_response_images()
                if images:
                    logger.info(f"生成完成! 找到{len(images)}张图片 ({elapsed}秒)")
                    return images
                logger.warning(f"生成完成但未找到图片 ({elapsed}秒)")
                return []

            # 如果从未看到stop按钮，继续等（可能网络慢，还没开始）
            if not ever_saw_stop_btn and elapsed % 15 == 0:
                logger.debug(f"  等待响应开始... ({elapsed}秒)")

        # 超时：最后再检查一次
        images = self._find_response_images()
        if images:
            logger.info(f"超时前找到{len(images)}张图片")
            return images
        raise GenerationTimeoutError(f"生成超时 ({timeout}秒)")

    def _find_response_images(self):
        """在Gemini回复中查找新生成的图片，排除底图"""
        pre_srcs = getattr(self, "_pre_send_img_srcs", set())
        try:
            all_imgs = self.page.eles("tag:img", timeout=2)
        except Exception:
            return []

        result = []
        for img in all_imgs:
            try:
                src = img.attr("src") or ""
                # 跳过svg和空src
                if not src or "svg" in src.lower():
                    continue
                # 跳过发送前已存在的图片（底图）
                if src in pre_srcs:
                    continue
                # 检查尺寸
                width = img.rect.size[0] if hasattr(img, "rect") and img.rect.size else 0
                height = img.rect.size[1] if hasattr(img, "rect") and img.rect.size else 0

                if width > 200 and height > 200:
                    result.append(img)
                elif "blob:" in src or "generated" in src.lower():
                    result.append(img)
                elif src.startswith("data:image") and len(src) > 1000:
                    result.append(img)
            except Exception:
                continue

        return result

    def save_images(self, images, output_dir, variant_id, variant_label):
        """保存生成的图片到指定目录
        Args:
            images: 图片元素列表
            output_dir: 输出目录
            variant_id: 变体ID如"1A"
            variant_label: 变体标签如"水滴形"
        Returns:
            list: 保存成功的文件路径列表
        """
        os.makedirs(output_dir, exist_ok=True)
        saved = []

        for i, img in enumerate(images):
            suffix = f"_{i + 1}" if len(images) > 1 else ""
            base_name = f"{variant_id}_{variant_label}{suffix}"

            # 确定版本号（不覆盖已有文件）
            version = 1
            while True:
                filename = f"{base_name}_v{version}.png"
                filepath = os.path.join(output_dir, filename)
                if not os.path.exists(filepath):
                    break
                version += 1

            # 尝试多种保存方式
            if self._save_via_canvas(img, filepath):
                saved.append(filepath)
            elif self._save_via_src(img, filepath):
                saved.append(filepath)
            elif self._save_via_screenshot(img, filepath):
                saved.append(filepath)
            else:
                logger.warning(f"无法保存图片 {i + 1}")

        return saved

    def _save_via_canvas(self, img_ele, filepath):
        """通过Canvas提取图片原始数据（最高质量）"""
        try:
            b64 = self.page.run_js(
                """
                const img = arguments[0];
                const canvas = document.createElement('canvas');
                canvas.width = img.naturalWidth || img.width;
                canvas.height = img.naturalHeight || img.height;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0);
                try {
                    return canvas.toDataURL('image/png').split(',')[1];
                } catch(e) {
                    return null;
                }
                """,
                img_ele,
            )
            if b64:
                with open(filepath, "wb") as f:
                    f.write(base64.b64decode(b64))
                logger.debug(f"  Canvas保存: {filepath}")
                return True
        except Exception as e:
            logger.debug(f"  Canvas保存失败: {e}")
        return False

    def _save_via_src(self, img_ele, filepath):
        """通过src属性保存图片"""
        try:
            src = img_ele.attr("src") or ""

            # base64 data URI
            if src.startswith("data:image"):
                header, data = src.split(",", 1)
                with open(filepath, "wb") as f:
                    f.write(base64.b64decode(data))
                logger.debug(f"  Base64保存: {filepath}")
                return True

            # HTTP(S) URL
            if src.startswith("http"):
                import requests

                resp = requests.get(src, timeout=30)
                if resp.status_code == 200:
                    with open(filepath, "wb") as f:
                        f.write(resp.content)
                    logger.debug(f"  URL下载保存: {filepath}")
                    return True
        except Exception as e:
            logger.debug(f"  src保存失败: {e}")
        return False

    def _save_via_screenshot(self, img_ele, filepath):
        """通过元素截图保存（fallback）"""
        try:
            dirname = os.path.dirname(filepath)
            filename = os.path.basename(filepath)
            img_ele.get_screenshot(path=dirname, name=filename)
            logger.debug(f"  截图保存: {filepath}")
            return True
        except Exception as e:
            logger.debug(f"  截图保存失败: {e}")
        return False

    def save_page_screenshot(self, output_dir, name):
        """保存整个页面截图（用于调试或无图片时的fallback）"""
        os.makedirs(output_dir, exist_ok=True)
        filepath = os.path.join(output_dir, name)
        try:
            self.page.get_screenshot(path=output_dir, name=name)
            logger.debug(f"页面截图: {filepath}")
            return filepath
        except Exception as e:
            logger.warning(f"页面截图失败: {e}")
            return None
