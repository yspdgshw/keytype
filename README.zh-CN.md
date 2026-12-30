[English](README.md) | **简体中文**

# KeyType

**轻量级 Windows 图形界面 & 命令行自动打字工具，基于原生 `SendInput`，支持中英文、全局 `Esc` 急停，开箱即用。**

把任意文本按设定间隔逐字输入到当前获得焦点的窗口（记事本、浏览器、SSH 终端、虚拟机控制台等）。

---

## 核心特点

- **混合式 Windows `SendInput` 输入**：严格按 64 位对齐定义 `INPUT` 结构体（`40` 字节）。可打印 ASCII（`0x20–0x7E`）走 `VkKeyScanW` 虚拟键，避开 SSH/终端里 Unicode 注入连打或吞字的问题；中文、Emoji 等非 ASCII 字符按 UTF-16-LE 走 `KEYEVENTF_UNICODE` 仅按下事件，避免重复上屏。
- **全局 `Esc` 急停**：倒计时和逐字输入期间以 `<= 50ms` 切片轮询 `GetAsyncKeyState(VK_ESCAPE)`，在**任意窗口**按 `Esc`（即使已最小化）都能立刻中断。
- **Caps Lock 与 `\r\n` 换行安全**：输入前统一把 `\r\n` / `\r` 规范化为 `\n`，防止剪贴板多行文本打出双回车；大写锁定开启时自动反转 ASCII 字母的 `Shift` 状态。
- **UIPI 权限提示与防按键卡死**：当目标窗口为管理员权限导致 `SendInput` 被拦截（错误码 `0` / `5`）时给出明确提示；结束或异常时在 `finally:` 中安全调用 `release_modifiers()` 释放 `Shift`/`Ctrl`/`Alt`。
- **简洁现代的 Tkinter 界面**：高 DPI 适配、浅色/深色主题切换（记忆在 `%APPDATA%\KeyType\settings.json`）、Windows DWM 原生标题栏随主题变色、进度条以及关闭窗口时的后台线程安全退出。
- **单文件免安装 EXE**：可直接从 Releases 下载 `KeyType.exe` 运行，无需安装 Python。
- **命令行 & 剪贴板模式**：`auto_type.py` 支持参数化调用、剪贴板读取以及可选 `pynput` 后端。
- **纯 Python SDF 图标生成器**：`make_icon.py` 零依赖手写有向距离场抗锯齿渲染，生成 16–256px 十档分辨率的 `keytype.ico`。

---

## 工作原理

![KeyType 架构与输入原理图](docs/architecture-zh.svg)

---

## 环境要求

- **操作系统**：Windows 10 / 11（64 位）。
- **独立 EXE 版（推荐）**：**无需 Python。** 直接前往 **[Releases (`v1.0.0`)](https://github.com/yspdgshw/keytype/releases/tag/v1.0.0)** 下载 `KeyType.exe`。
- **源码运行**：Python 3.11+（标准安装包自带 `tkinter`）。`pynput` 和 `pyperclip` 为可选项，仅命令行脚本 `auto_type.py` 会用到。

---

## 快速开始

### 方式 A：下载 EXE 直接使用（推荐）

1. 前往 **[Releases (`v1.0.0`)](https://github.com/yspdgshw/keytype/releases/tag/v1.0.0)** 下载 `KeyType.exe`。
2. 双击直接运行（也可固定到任务栏方便随时调用）。

### 方式 B：从源码运行

```powershell
conda activate keyboard
pip install -r requirements.txt
python app_gui.py
```

---

## 图形界面使用

1. 在文本框里输入内容，或点 **Paste** 从剪贴板粘贴。
2. **Countdown** 设置开始前的倒计时（秒，允许设为 `0`），**Delay** 设置每个字符的间隔（毫秒）。
3. 点 **Start**，并在倒计时结束前用鼠标点进目标输入框。
4. 需要中途停下时点 **Stop**，或在任意窗口按 **`Esc`** 急停（勾选 **Minimize on start** 后同样生效）。
5. 右上角可在浅色 / 深色主题之间切换，选择会自动保存到 `%APPDATA%\KeyType\settings.json`。

---

## 命令行使用

`auto_type.py` 为无界面脚本。不传 `-t` 时会自动读取剪贴板；剪贴板也为空时使用默认测试句 `Hello 你好`。

```powershell
python auto_type.py -w 5 -d 0.08 -t "Hello 你好"
python auto_type.py --clipboard -w 3
```

| 参数 | 含义 | 默认值 |
| --- | --- | --- |
| `-t` / `--text` | 要输入的文字 | 空（改从剪贴板读） |
| `-d` / `--delay` | 每个字符间隔（秒） | `0.08` |
| `-w` / `--wait` | 开始前倒计时（秒） | `5` |
| `--clipboard` | 强制从剪贴板读取 | 关 |
| `-m` / `--method` | 输入后端：`sendinput` 或 `pynput` | `sendinput` |
| `--check` | API 自检（会向当前焦点窗口打一个 `A`） | 关 |

---

## 自行打包 `KeyType.exe`（可选）

```powershell
build_exe.bat
```

脚本会激活 `keyboard` conda 环境，仅在未安装时安装 PyInstaller，自动排除 GUI 用不到的 `pynput` 和 `pyperclip`，输出 `dist\KeyType.exe`。应用图标 `keytype.ico` 可通过 `python make_icon.py` 重新生成。

---

## 常见问题与注意事项

- **输入英文代码 / 命令**：建议提前将目标窗口的输入法切换为**英文状态**，以免中文输入法拦截虚拟键输入。
- **目标窗口是管理员权限**：Windows UIPI 安全机制会拦截普通权限进程向管理员窗口发送的 `SendInput`（错误码 `0` 或 `5`），此时请以管理员身份运行 KeyType。
- **急停保护**：倒计时和打字过程中随时按 **`Esc`** 都会立即停止并自动释放修饰键。
- **配置文件**：主题设置保存在 `%APPDATA%\KeyType\settings.json`。

---

Copyright © 2026 shw. All rights reserved.
