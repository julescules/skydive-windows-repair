---
name: skydive-windows-repair
description: 排查和修复 Windows 上 ChatGPT/Codex 的 Skydive 电脑控制故障。适用于 Skydive did not receive UIAccess、Couldn't load saved tasks、Couldn't connect to Skydive、Slow connection、双显卡桌面捕获失败和 DuplicateOutput 0x887A0004。仅用于 Skydive，不用于普通 Codex API 断流或游戏显卡优化。
---

# Skydive 故障排查与修复

先按当前截图或复现结果选分支。截图是线索，不能代替实时证据。只查原因时不修改配置。用户要求修复时，一次只改与已确认故障相关的项，验证后再继续。按需选择分支。

## 建立基线

使用 Windows PowerShell 或 pwsh，在技能目录运行。将备份和诊断记录放在仓库外的本地私有目录。记录修改前的值和类型、验证结果与回退方法。写文本显式使用 UTF8。不要保存任务正文、登录凭据、原始会话流量或内存转储。

```powershell
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$apps = @(Get-Process -Name Skydive -ErrorAction SilentlyContinue)
$apps | Select-Object Responding
if ($apps.Count -eq 1) {
    $sidSky = $apps[0].Id
    python -B -X utf8 .\scripts\diagnose.py --pid $sidSky
} else {
    python -B -X utf8 .\scripts\diagnose.py
}
```

脚本使用 Windows x64 Python 标准库。默认输出省略用户路径、进程和会话编号、应用 ID、显卡型号与 LUID。需要详细比较时，仅在本机加 --local-details，不把详细输出发到公开 issue。若有多个进程，先核对桌面端最新日志的 native-app PID，逐个匹配。检查实际可执行文件、OpenAI 签名、应用 ID（AUMID）和进程启动时间。脚本只申请有限查询权限。若操作被拒绝，报告此项未验证。必要时从 ChatGPT 进程目录核实 resources\skydive\Skydive.exe 和包清单。

只读检查当前 CODEX_HOME 下的 skydive\tasks 子目录。多库时结合 matches_pid、重试时间和用户反馈判断。旧记录、表结构变更、库被锁或跳过检查都不能证明数据库损坏。没有安装 Python 时用系统进程、应用清单、GPU 计数器及用户实际复测，说明缺少的证据。

## 启动失败 · UIAccess

- 核实签名、安装位置、程序清单 uiAccess、Appinfo 服务、进程完整性、Windows 上次启动时间。读取 HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System 下的 EnableLUA 和 EnableSecureUIAPaths。
- 只有确认 EnableLUA=0 且与症状相符，才考虑恢复 DWORD 1。它会改变整机 UAC 行为，先说明影响、确认授权并记录原值。保留其他安全策略，禁止放宽安全路径检查。受管理设备遵循管理员策略。
- 回读注册表并说明需重启 Windows，不能擅自重启。重启后验证新进程和控制条。已为 1 时不要反复改写。若需回退整机安全策略，单独说明影响并取得授权。

## 无法加载已保存任务 · saved tasks

- 分别检查 Process、User、Machine 的 CODEX_HOME，核对用户默认 .codex 的 LinkType、Target 和实际解析路径。核对目标已有配置、会话和当前账号工作区，禁止清库或新建空白配置覆盖。
- 若重试在联接处停止且目标库未创建，先验证同一物理目录的直接路径。必要时短时跟踪 Windows Kernel-File 的文件打开事件，按当前 PID、时间过滤。不要把无关 /automations 404 当成任务库错误。
- 仅在确认目录相同、排除多账号切换冲突并获得修复授权后，备份用户变量的原始值或不存在状态，将用户级 CODEX_HOME 指向已核实的直接路径。保留原联接。这个变量会影响同一用户的其他 Codex 进程。完整退出桌面端并重开后验证继承值、库创建及 quick_check。回退时恢复原值，原本不存在才移除新增变量。

## 无法连接 · 会话未确认或屏幕捕获错误

1. 按故障时间对齐桌面日志、Skydive 诊断和任务库。检查实际握手、登录、服务端明确错误及客户端关闭原因。client_closed 表明本地关闭，不能单独归因。HRESULT 1 可能为 S_FALSE，先找出具体接口和完整返回值。遇到明确的账号、权限或服务端拒绝，按原错误处理。
2. 怀疑双显卡时运行 `python -B -X utf8 .\scripts\diagnose.py --pid $sidSky --probe`。只创建并释放 DuplicateOutput 接口，不取帧。区分 D3D11CreateDevice、QueryInterface 和 DuplicateOutput 三种返回值。仅在本机加 --local-details，再用 Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory 查询 Name 以 pid_、实际进程号和下划线开头的条目。将名称中的高低两段 LUID 与脚本的适配器逐一对应。计数器不可用时报告不确定，不能靠显卡排列顺序判断。
3. **探针使用 Python 自己的显卡偏好。** 即使 Skydive 已正常，Python 在独显上仍可能返回 0x887A0004。不要据此反复修复。核对当前显示器、实际进程、会话确认和用户反馈。外接屏、远程桌面、显示模式变化也可能影响结果。
4. 已确认捕获失败且内屏由核显驱动时，可对 Skydive 单独做核显对照。需要验证探针时，仅在用户授权并确认没有其他 Python 工作受影响时临时切换测试解释器，先备份、在 finally 中还原并回读。也可直接用 Skydive 本身前后对照。不要禁用显卡、改全局首选项或杀掉叠加层进程。

### 商店版 GPU 修复与回退

必须先从当前 Skydive 进程取得 AUMID，核对签名及安装清单。区分 Skydive 的应用 ID 与桌面主窗口的应用 ID。不要硬编码版本路径、PID、LUID，或改主窗口。优先用 Windows 图形设置选择对应应用的节能 GPU，或对已核实的 AUMID 操作以下当前用户项。

```powershell
$key = 'HKCU:\Software\Microsoft\DirectX\UserGpuPreferences'
# $aumid 来自上面的现场核查。以下示例仅处理原值不存在的情况。
if ($aumid -notmatch '^OpenAI\.Codex[^!]*!Skydive$') { throw '先核对 Skydive 应用身份' }
$k = Get-Item -LiteralPath $key -ErrorAction Stop
if ($k.GetValueNames() -contains $aumid) { throw '已有偏好，先核对并保留其他字段' }
# 在本地私有备份中记录该值原本不存在及目标 AUMID，确认授权后再执行
New-ItemProperty -LiteralPath $key -Name $aumid -PropertyType String -Value 'GpuPreference=1;' -ErrorAction Stop
(Get-Item -LiteralPath $key).GetValue($aumid)
```

已有值时先保存原值和类型，若已为节能偏好则检查实际 GPU。确需修改时只替换 GpuPreference 字段，保留其余字段；不认识的类型或格式暂停写入。回退时复核值仍是本次写入内容，原来有值就按原类型恢复，原来没有才用 Remove-ItemProperty 删除新增的单个值。不要删除整个键。

让用户正常退出 Skydive，保留 ChatGPT 主窗口。确认旧 PID 已退出后，仅在确实已核实 AUMID 时用 `Start-Process -FilePath explorer.exe -ArgumentList "shell:AppsFolder\$aumid" -WindowStyle Hidden` 重开。遵守桌面操作技能对 ChatGPT 控件的限制。检查新 PID 实际 GPU，再请用户测试无敏感信息的任务。核实新会话 confirmed=1、writer_pid 匹配及能回答。只回读注册表不能算修复。无改善时检查实际 GPU 是否切换，撤销无效变更，停止盲目重试。

混合显卡上，路径偏好可能没有应用到商店版进程。参考 [微软混合显卡桌面复制问题](https://learn.microsoft.com/en-us/troubleshoot/windows-client/shell-experience/error-when-dda-capable-app-is-against-gpu)。

## 已连接但提示 Slow connection

- 若已经能回答且当前会话已确认，优先查延迟。不要重做 UAC、任务库或 GPU 修复。
- 核查 HTTP_PROXY、HTTPS_PROXY、ALL_PROXY、NO_PROXY 的 Process、User、Machine 三层值（脱敏），WinHTTP、Internet Settings、代理实际监听及进程、最近 Codex 错误日志。只核查实际配置或用户指定的端口。不要改节点、订阅、路由或出口。
- 检查当前 PID 的 TCP 和 UDP 连接。必要时短时使用 Kernel-Network 元数据，按事件内 PID 过滤；不要把 HTTPS 地址当实时服务器。对当前网关、实际 HTTPS 地址、实时对端同步多轮采样，比较峰值、超时关联和 Wi-Fi 信号。ICMP 丢包率不能直接推算 WebRTC 丢包率，收发包数不对称不能证明丢包。
- 建议有线或热点对照时说明要比较什么。未证实根因时报告观测范围和不确定性。完成后停止本次跟踪，先列保留与删除清单，再核验 临时目录和文件路径，仅清理已授权的本次临时文件，仅保留脱敏结论和必要的本地回退信息。
