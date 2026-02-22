# Windows 运行说明（桌面版）

该仓库提供了一个可在 Windows 运行的桌面程序：`main.py`（Tkinter）。

## 功能对齐
- 目标用户：个人用户
- 任务树：大任务/子任务，多层级
- DDL 规则：
  - 大任务必须设置 DDL（date 或 long-term）
  - 子任务可不设置 DDL
- 日程规则：
  - 添加到日程默认可按 1 小时（手动选择 09:00-10:00）
  - 最小粒度 5 分钟
  - 支持调整片段开始/结束（等价于“拉伸”）
  - 支持同一子任务重复添加到多个时段

## Windows 启动
1. 安装 Python 3.10+（安装时勾选 Add Python to PATH）
2. 打开 PowerShell 到项目目录
3. 运行：
   ```powershell
   python main.py
   ```

## 数据存储
- 本地数据文件：
  - Windows: `%USERPROFILE%\\.task_scheduler_data.json`

## 打包为 exe（可选）
可用 PyInstaller 打包：
```powershell
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --name TaskScheduler main.py
```
输出 exe 位于 `dist/TaskScheduler.exe`。
