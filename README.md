# douyin-transcribe-skill

抖音视频批量抓取 + 语音转录 + AI 总结的完整工作流。

## 功能

- 🎬 **批量抓取**：通过浏览器内 API 调用，采集抖音账号全部视频
- 🎙️ **语音转录**：使用阿里 Paraformer 实时 ASR，中文识别准确率高
- 📝 **AI 总结**：自动总结每个视频的核心要点
- 🔄 **可恢复**：支持中断后继续，进度自动保存
- 🛡️ **反爬保护**：随机延迟、会话休息、指数退避

## 快速开始

### 1. 安装依赖

开始前请确认内容使用授权。按下文的工作流准备 browser-harness 和 ffmpeg，后者用于合并音视频。

```bash
# 克隆仓库
git clone https://github.com/chengdalong26/douyin-transcribe-skill.git
cd douyin-transcribe-skill

# 安装 Python 依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium
```

### 2. 获取 API Key

1. 访问 [阿里云百炼控制台](https://bailian.console.aliyun.com/)
2. 登录阿里云账号
3. 进入"API-KEY 管理"
4. 创建并复制 API Key

### 3. 配置环境变量

```bash
export DASHSCOPE_API_KEY="sk-xxxx"
```

### 4. 运行

```bash
# 采集某个抖音账号的全部视频 URL
python scripts/collect_urls.py --sec-user-id "MS4wLjABAAAA..." --output urls.json

# 批量转录（后台运行）
mkdir -p logs results
nohup python scripts/batch_transcribe.py --urls urls.json --output results/ > logs/batch.log 2>&1 &

# 查看进度
python scripts/check_progress.py --dir results/
```

## 工作流

```
Phase 1: URL 采集 → Phase 2: 批量转录 → Phase 3: 分析总结
```

### Phase 1: URL 采集

通过 browser-harness 连接用户真实浏览器（含登录态），调用抖音 Web API 分页获取视频列表。

**原理**：
1. 使用 Playwright 打开抖音网页版
2. 在页面上下文中调用 `fetch()` API（自动携带 cookies 和签名）
3. 分页获取所有视频的 ID、标题、时间等元数据

**输出**：`urls.json` - 包含所有视频的 URL 和元数据

### Phase 2: 批量转录

使用修改版的 [douyin-to-text](https://github.com/bibigod/douyin-to-text) 进行批量转录。

**原理**：
1. Playwright 打开视频页面，抓取 DASH 视频+音频流
2. ffmpeg 合并视频和音频
3. 提取 16kHz 单声道音频
4. 调用阿里 Paraformer 实时 ASR 转录
5. 调用 Qwen LLM 生成总结

**输出**：
- `transcripts/*.txt` - 逐字稿
- `summaries/*.md` - AI 总结

### Phase 3: 分析总结

对全部转录内容进行深度分析：
- 内容主题分类
- 人设画像提炼
- 镜头语言分析
- 互动模式总结
- 内容策略建议

## 反爬策略

| 参数 | 值 | 说明 |
|------|-----|------|
| 视频间隔 | 45-90 秒（随机） | 避免频率检测 |
| 会话休息 | 每 40-60 个视频休息 8-15 分钟 | 模拟人类行为 |
| 失败重试 | 3 次，指数退避（2min→5min→15min） | 处理临时封禁 |
| 进度保存 | 每个视频完成后保存 | 支持中断恢复 |

## 安全注意

- 不批量抓取（单账号单次任务）
- 不绕过登录验证
- 不抓取私密/会员内容
- 转录内容仅用于个人研究
- 遵守抖音平台服务协议

## 版本历史

- v1.0 (2026-06-17): 初始版本
  - 修复 DASH 视频+音频分离下载
  - 实现浏览器内 API 调用采集
  - 集成 Paraformer 中文 ASR
  - 反爬策略和进度恢复

## License

MIT
