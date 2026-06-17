# Douyin Transcribe Skill

抖音视频批量抓取 + 语音转录 + AI 总结的完整工作流。

## 触发词

- "抖音转录"、"抖音视频转文字"、"douyin transcribe"
- "抓取抖音视频"、"批量转录抖音"
- "分析抖音账号"、"抖音内容分析"

## 前置条件

- Python 3.10+（推荐 3.12）
- ffmpeg（`brew install ffmpeg`）
- DashScope API Key（阿里云百炼：https://bailian.console.aliyun.com/）
- Playwright（`pip install playwright && playwright install chromium`）
- browser-harness（用于连接用户真实浏览器）

## 工作流

### Phase 1: 采集视频 URL

```bash
python scripts/collect_urls.py --sec-user-id "MS4wLjABAAAA..." --output urls.json
```

**原理**：通过 browser-harness 连接用户真实浏览器（含登录态），调用抖音 Web API 分页获取视频列表。

### Phase 2: 批量转录

```bash
export DASHSCOPE_API_KEY="sk-xxxx"
nohup python scripts/batch_transcribe.py --urls urls.json --output results/ > logs/batch.log 2>&1 &
```

**原理**：
1. Playwright 打开视频页面，抓取 DASH 视频+音频流
2. ffmpeg 合并视频和音频
3. 调用阿里 Paraformer 实时 ASR 转录
4. 调用 Qwen LLM 生成总结

### Phase 3: 检查进度

```bash
python scripts/check_progress.py --dir results/
tail -f results/logs/batch_*.log
```

## 反爬策略

| 参数 | 值 | 说明 |
|------|-----|------|
| 视频间隔 | 45-90 秒（随机） | 避免频率检测 |
| 会话休息 | 每 40-60 个视频休息 8-15 分钟 | 模拟人类行为 |
| 失败重试 | 3 次，指数退避（2min→5min→15min） | 处理临时封禁 |
| 进度保存 | 每个视频完成后保存 | 支持中断恢复 |

## 输出文件

```
results/
├── transcripts/*.txt   # 逐字稿
├── summaries/*.md      # AI 总结
├── metadata/transcribe_progress.json  # 进度追踪
└── logs/batch_*.log    # 运行日志
```

## 安全注意

- 不批量抓取（单账号单次任务）
- 不绕过登录验证
- 不抓取私密/会员内容
- 转录内容仅用于个人研究
- 遵守抖音平台服务协议

## 版本历史

- v1.0 (2026-06-17): 初始版本
