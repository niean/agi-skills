# 查看 odin-auto-approval Cron Job 执行日志

## 日志文件位置

执行输出保存在：
```
~/.hermes/cron/output/69b434e29ac6/YYYY-MM-DD_HH-MM-SS.md
```

每次执行生成一个 .md 文件，文件名为执行时间戳。

## 日志文件结构

每个输出文件包含以下 sections：
- `## Prompt` — cron 框架注入的完整 prompt（含系统指令前缀）
- `## Tool Calls` — 执行过程中的 tool 调用记录
- `## Response` — **实际输出结果**（这是用户关心的部分）
- `## Metadata` — 执行元数据（状态、耗时等）

## 提取有效输出的方法

日志文件较大（含完整 prompt），提取 `## Response` section 才是实际执行结果：

```python
with open(filepath, 'r') as f:
    content = f.read()

if "## Response" in content:
    response = content.split("## Response", 1)[1].strip()
    # 去掉尾部 metadata
    for marker in ["## Metadata", "## Tool Calls", "---\n*"]:
        if marker in response:
            response = response.split(marker, 1)[0].strip()
```

## 静默判断

- Response 内容包含 `[SILENT]` → 本次无匹配工单，未执行审批，未向用户发送消息
- Response 有实际审批记录（如 `自动审批：CM...`）→ 已执行并通知用户

## 其他查看方式

- `hermes cron list` — 查看 job 状态和最近执行时间
- `hermes cron status` — 调度器状态
- `~/.hermes/cron/jobs.json` — 完整 job 配置（含完整 prompt，unicode 编码，需 json.load 解码）
- `~/.hermes/logs/gateway.log` — gateway 层日志也有 cron 执行记录
