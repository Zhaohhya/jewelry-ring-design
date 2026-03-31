# -*- coding: utf-8 -*-
"""
诊断脚本 - 检测Gemini页面的实际DOM结构
在Chrome已连接9222端口并打开gemini.google.com后运行
"""
from DrissionPage import ChromiumPage, ChromiumOptions

co = ChromiumOptions()
co.set_local_port(9222)
page = ChromiumPage(addr_or_opts=co)

print(f"当前URL: {page.url}")
print(f"页面标题: {page.title}")
print()

# 1. 查找所有contenteditable元素
print("=" * 50)
print("1. ContentEditable 元素:")
print("=" * 50)
editables = page.eles('css:[contenteditable="true"]', timeout=5)
for i, el in enumerate(editables):
    tag = el.tag
    role = el.attr("role") or ""
    aria = el.attr("aria-label") or ""
    cls = el.attr("class") or ""
    text = (el.text or "")[:50]
    print(f"  [{i}] <{tag}> role='{role}' aria-label='{aria}' class='{cls[:80]}' text='{text}'")
print()

# 2. 查找所有file input
print("=" * 50)
print("2. File Input 元素:")
print("=" * 50)
file_inputs = page.eles('css:input[type="file"]', timeout=5)
if file_inputs:
    for i, el in enumerate(file_inputs):
        accept = el.attr("accept") or ""
        name = el.attr("name") or ""
        hidden = el.attr("hidden") or ""
        style = el.attr("style") or ""
        parent_tag = ""
        try:
            parent_tag = el.parent().tag
        except:
            pass
        print(f"  [{i}] accept='{accept}' name='{name}' hidden='{hidden}' parent=<{parent_tag}> style='{style[:80]}'")
else:
    print("  (未找到file input)")
print()

# 3. 查找所有带aria-label的button
print("=" * 50)
print("3. 带 aria-label 的 Button:")
print("=" * 50)
buttons = page.eles('css:button[aria-label]', timeout=5)
for i, el in enumerate(buttons):
    aria = el.attr("aria-label") or ""
    cls = el.attr("class") or ""
    disabled = el.attr("disabled") or ""
    print(f"  [{i}] aria-label='{aria}' disabled='{disabled}' class='{cls[:60]}'")
print()

# 4. 查找可能的上传触发区域
print("=" * 50)
print("4. 可能的上传/附件相关元素:")
print("=" * 50)
for keyword in ["upload", "attach", "image", "file", "photo", "add"]:
    eles = page.eles(f'css:[aria-label*="{keyword}" i]', timeout=2)
    for el in eles:
        tag = el.tag
        aria = el.attr("aria-label") or ""
        print(f"  <{tag}> aria-label='{aria}'")

# 也找tooltip或title包含关键词的
for keyword in ["upload", "attach", "image", "file"]:
    eles = page.eles(f'css:[title*="{keyword}" i]', timeout=2)
    for el in eles:
        tag = el.tag
        title = el.attr("title") or ""
        print(f"  <{tag}> title='{title}'")
print()

# 5. 查看输入区域附近的按钮
print("=" * 50)
print("5. 输入区域附近的交互元素:")
print("=" * 50)
try:
    editor = page.ele('css:[contenteditable="true"]', timeout=5)
    if editor:
        # 向上找父容器
        parent = editor
        for _ in range(5):
            try:
                parent = parent.parent()
            except:
                break
        # 在父容器中找按钮
        btns = parent.eles('tag:button')
        for i, btn in enumerate(btns):
            aria = btn.attr("aria-label") or ""
            cls = btn.attr("class") or ""
            inner = (btn.text or "")[:30]
            print(f"  [{i}] <button> aria='{aria}' text='{inner}' class='{cls[:60]}'")
except Exception as e:
    print(f"  Error: {e}")

print()
print("诊断完成!")
