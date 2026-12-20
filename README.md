# Skydive Windows Repair

面向 Windows 版 ChatGPT / Codex 的社区排障技能。按 Skydive 的实际报错选择检查步骤，并提供一个本地 Python 诊断脚本。项目独立维护，未经 OpenAI 官方背书。

| 报错 | 先检查 |
| --- | --- |
| Skydive did not receive UIAccess | 应用签名、安装位置与 UAC 状态 |
| Couldn't load saved tasks | 数据目录、联接路径与任务库可读性 |
| Couldn't connect to Skydive | 当前会话、服务端错误和桌面捕获接口 |
| Slow connection | 会话是否仍有效、网关延迟与实时连接抖动 |

## 作为技能使用

将包含 [SKILL.md](SKILL.md) 的目录命名为 `skydive-windows-repair`，放入当前 Codex 环境的技能目录。打开新会话后可以这样调用。

> 使用 $skydive-windows-repair 排查 Skydive 无法连接的问题。先做只读检查，再说明证据和建议。

技能文档包含带条件的手动修复及回退步骤。运行脚本不会修改注册表、代理、应用文件或任务记录。修改 UAC、用户环境变量或图形偏好前，应确认影响并备份原值。

## 单独运行诊断

在 Windows x64 上使用 64 位 Python 3.9 或更高版本。只依赖标准库。在仓库根目录打开 PowerShell。

```powershell
python -B -X utf8 .\scripts\diagnose.py
```

若 Skydive 正在运行，可以把当前会话与进程匹配，再按需测试桌面捕获接口。

```powershell
$apps = @(Get-Process -Name Skydive -ErrorAction SilentlyContinue)
if ($apps.Count -eq 1) {
    python -B -X utf8 .\scripts\diagnose.py --pid $apps[0].Id --probe
}
```

- `--pid` 查询指定的 Skydive 进程。多个进程并存时，先从应用启动日志确认目标。
- `--probe` 短暂创建并释放 DXGI 桌面复制接口，不获取图像帧。它使用 Python 进程的 GPU 偏好。即使探针返回 `0x887A0004`，Skydive 也可能正在另一块显卡上正常运行。
- `--local-details` 仅供本机排查，会显示路径、应用和设备标识符。**不要公开此模式的输出。**

数据库以只读方式打开。应用版本或表结构变化可能使某项检查无法完成。`confirmed True` 和 `matches_pid True` 是会话已确认的线索，仍应通过一个不涉及隐私的实际任务验证。

## 隐私与反馈

脚本不上传诊断结果。报告问题时仅提供报错文字、失败步骤、接口返回码和是否能复现。分享前人工复核，勿附完整日志、数据库、截图、网络跟踪、设备名称、账号、令牌或本地路径。仓库的 `.gitignore` 只放行五个发布文件，新增文件需单独审阅。
