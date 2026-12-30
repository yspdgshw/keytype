# KeyType

Windows 上的自动打字工具。把一段文字按设定间隔，逐字输入到当前获得焦点的窗口（记事本、浏览器输入框等）。

仅支持 Windows。字符通过 `SendInput` 发送，中英文都可以。

## 安装

需要 Python 3，并已创建 conda 环境 `keyboard`：

```powershell
conda activate keyboard
pip install -r requirements.txt
```

## 图形界面

```powershell
python app_gui.py
```

1. 在文本框里输入内容，或点 **Paste** 从剪贴板粘贴。
2. **Countdown** 是开始前的倒计时（秒），**Delay** 是每个字符的间隔（毫秒）。
3. 点 **Start**。倒计时结束前，用鼠标点进要输入的那个窗口。
4. 需要中途停下时点 **Stop**，或在任意窗口按 **Esc** 急停（即使窗口已最小化也生效）。勾选 **Minimize on start** 会在开始后把本窗口最小化，避免挡住目标窗口。
5. 输入英文或命令前建议将目标窗口切换为英文输入法，避免中文输入法拦截字符。
6. 右上角可在浅色 / 深色主题之间切换，选择会记在 `%APPDATA%\KeyType\settings.json`。

## 命令行

`auto_type.py` 是不带界面的脚本。不写文字时，会尝试读取剪贴板；剪贴板也没有内容时，使用默认短句 `Hello 你好`。

```powershell
python auto_type.py -w 5 -d 0.08 -t "Hello 你好"
python auto_type.py --clipboard -w 3
```

| 参数 | 含义 | 默认 |
| --- | --- | --- |
| `-t` / `--text` | 要输入的文字 | 空（改从剪贴板读） |
| `-d` / `--delay` | 每个字符间隔，单位秒 | `0.08` |
| `-w` / `--wait` | 开始前倒计时，单位秒 | `5` |
| `--clipboard` | 强制从剪贴板读取 | 关 |
| `-m` / `--method` | `sendinput` 或 `pynput` | `sendinput` |
| `--check` | 只做 API 自检（会向当前焦点窗口打一个 A） | 关 |

倒计时结束时，焦点必须已经在目标输入框里，否则文字会打进当前活动窗口。

## 打包

```powershell
build_exe.bat
```

脚本会激活 `keyboard` 环境，用 PyInstaller 打出 `dist\KeyType.exe`。`dist/` 已在 `.gitignore` 里，不会进入仓库。图标由 `make_icon.py` 生成 `keytype.ico`。
