#!/usr/bin/env python3
"""
抖音视频批量转录器

使用 douyin-to-text 进行批量转录，支持反爬保护和进度恢复。

用法：
    python batch_transcribe.py --urls urls.json --output results/ --api-key "sk-xxxx"

参数：
    --urls: 视频 URL 文件路径（Phase 1 输出）
    --output: 输出目录路径
    --api-key: DashScope API Key（或设置环境变量 DASHSCOPE_API_KEY）
    --min-delay: 最小延迟秒数（默认：45）
    --max-delay: 最大延迟秒数（默认：90）
"""

import json
import argparse
import os
import subprocess
import time
import random
from datetime import datetime
from pathlib import Path


# 默认配置
DEFAULT_MIN_DELAY = 45
DEFAULT_MAX_DELAY = 90
SESSION_BREAK_EVERY = (40, 60)
SESSION_BREAK_DURATION = (480, 900)
MAX_RETRIES = 3
BACKOFF_BASE = 120


class BatchTranscriber:
    def __init__(self, urls_file: str, output_dir: str, api_key: str,
                 min_delay: int = DEFAULT_MIN_DELAY, max_delay: int = DEFAULT_MAX_DELAY):
        self.urls_file = Path(urls_file)
        self.output_dir = Path(output_dir)
        self.api_key = api_key
        self.min_delay = min_delay
        self.max_delay = max_delay
        
        # 创建目录
        self.transcripts_dir = self.output_dir / "transcripts"
        self.summaries_dir = self.output_dir / "summaries"
        self.metadata_dir = self.output_dir / "metadata"
        self.logs_dir = self.output_dir / "logs"
        
        for d in [self.transcripts_dir, self.summaries_dir, self.metadata_dir, self.logs_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        # 进度文件
        self.progress_file = self.metadata_dir / "transcribe_progress.json"
        self.log_file = self.logs_dir / f"batch_{datetime.now().strftime('%Y%m%d_%H%M')}.log"
        
        # douyin-to-text 路径
        self.d2t_dir = Path.home() / "Developer" / "douyin-to-text"
        self.d2t_python = self.d2t_dir / ".venv" / "bin" / "python"
    
    def log(self, msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        print(line)
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    
    def load_progress(self) -> dict:
        if self.progress_file.exists():
            with open(self.progress_file, encoding="utf-8") as f:
                return json.load(f)
        return {"completed": [], "failed": [], "skipped": [], "last_index": -1}
    
    def save_progress(self, prog: dict):
        with open(self.progress_file, "w", encoding="utf-8") as f:
            json.dump(prog, f, ensure_ascii=False, indent=2)
    
    def transcribe_single(self, url: str, video_id: str) -> dict:
        """转录单个视频"""
        env = os.environ.copy()
        env["DASHSCOPE_API_KEY"] = self.api_key
        
        temp_dir = self.output_dir / ".temp" / video_id
        temp_dir.mkdir(parents=True, exist_ok=True)
        
        result = subprocess.run(
            [str(self.d2t_python), "-m", "douyin_to_text.cli", url, "--summary", "--out", str(temp_dir)],
            capture_output=True, text=True, timeout=300, env=env,
            cwd=str(self.d2t_dir),
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"CLI failed (rc={result.returncode}): {result.stderr[:500]}")
        
        # 查找输出文件
        txt_files = list(temp_dir.glob("*.txt"))
        md_files = list(temp_dir.glob("*.md"))
        
        transcript_text = ""
        summary_text = ""
        title = ""
        
        if txt_files:
            transcript_text = txt_files[0].read_text(encoding="utf-8")
            title = txt_files[0].stem
        if md_files:
            summary_text = md_files[0].read_text(encoding="utf-8")
            if not title:
                title = md_files[0].stem
        
        # 移动到最终位置
        safe_name = title[:80].replace("/", "_").replace(":", "_").replace("?", "_") if title else video_id
        final_txt = self.transcripts_dir / f"{safe_name}.txt"
        final_md = self.summaries_dir / f"{safe_name}.md"
        
        if transcript_text:
            final_txt.write_text(transcript_text, encoding="utf-8")
        if summary_text:
            final_md.write_text(summary_text, encoding="utf-8")
        
        return {
            "video_id": video_id,
            "title": title,
            "transcript_file": str(final_txt.name) if transcript_text else None,
            "summary_file": str(final_md.name) if summary_text else None,
            "transcript_length": len(transcript_text),
            "has_summary": bool(summary_text),
        }
    
    def run(self):
        """运行批量转录"""
        # 加载 URL
        with open(self.urls_file, encoding="utf-8") as f:
            all_videos = json.load(f)
        
        total = len(all_videos)
        self.log(f"=== 批量转录: {total} 个视频 ===")
        
        # 加载进度
        prog = self.load_progress()
        completed_ids = {v["video_id"] for v in prog["completed"]}
        failed_ids = {v["video_id"] for v in prog["failed"]}
        skipped_ids = {v["video_id"] for v in prog.get("skipped", [])}
        
        remaining = [v for v in all_videos if v["video_id"] not in completed_ids and v["video_id"] not in skipped_ids]
        self.log(f"已完成: {len(completed_ids)}, 失败: {len(failed_ids)}, 剩余: {len(remaining)}")
        
        if not remaining:
            self.log("所有视频已处理完成!")
            return
        
        # 会话管理
        videos_in_session = 0
        session_limit = random.randint(*SESSION_BREAK_EVERY)
        start_time = time.time()
        
        for i, video in enumerate(remaining):
            vid = video["video_id"]
            url = video["url"]
            title_hint = video.get("title", "")[:60]
            
            # 会话休息
            if videos_in_session >= session_limit:
                break_dur = random.uniform(*SESSION_BREAK_DURATION)
                self.log(f"--- 会话休息: {break_dur/60:.1f} 分钟 ---")
                time.sleep(break_dur)
                videos_in_session = 0
                session_limit = random.randint(*SESSION_BREAK_EVERY)
            
            # 转录视频
            success = False
            for attempt in range(MAX_RETRIES):
                try:
                    self.log(f"[{len(completed_ids)+1}/{total}] {vid} | {title_hint}")
                    result = self.transcribe_single(url, vid)
                    prog["completed"].append(result)
                    completed_ids.add(vid)
                    videos_in_session += 1
                    success = True
                    self.log(f"  ✓ OK ({result['transcript_length']} chars)")
                    break
                except Exception as e:
                    err_msg = str(e)[:200]
                    self.log(f"  ✗ Attempt {attempt+1}/{MAX_RETRIES}: {err_msg}")
                    if attempt < MAX_RETRIES - 1:
                        backoff = BACKOFF_BASE * (2 ** attempt) + random.uniform(0, 60)
                        self.log(f"  退避 {backoff:.0f}s...")
                        time.sleep(backoff)
            
            if not success:
                prog["failed"].append({"video_id": vid, "url": url, "title": title_hint})
                failed_ids.add(vid)
                self.log(f"  ✗ 失败，跳过")
            
            # 保存进度
            prog["last_index"] = i
            self.save_progress(prog)
            
            # 随机延迟
            if success and i < len(remaining) - 1:
                delay = random.uniform(self.min_delay, self.max_delay)
                self.log(f"  等待 {delay:.0f}s...")
                time.sleep(delay)
        
        # 汇总
        elapsed = time.time() - start_time
        self.log(f"\n=== 会话汇总 ===")
        self.log(f"本次处理: {videos_in_session}")
        self.log(f"总完成: {len(completed_ids)}/{total}")
        self.log(f"总失败: {len(failed_ids)}")
        self.log(f"耗时: {elapsed/3600:.1f}h")


def main():
    parser = argparse.ArgumentParser(description="抖音视频批量转录器")
    parser.add_argument("--urls", required=True, help="视频 URL 文件路径")
    parser.add_argument("--output", required=True, help="输出目录路径")
    parser.add_argument("--api-key", help="DashScope API Key（或设置环境变量 DASHSCOPE_API_KEY）")
    parser.add_argument("--min-delay", type=int, default=DEFAULT_MIN_DELAY, help="最小延迟秒数")
    parser.add_argument("--max-delay", type=int, default=DEFAULT_MAX_DELAY, help="最大延迟秒数")
    args = parser.parse_args()
    
    api_key = args.api_key or os.environ.get("DASHSCOPE_API_KEY", "")
    if not api_key:
        print("错误: 请提供 --api-key 参数或设置 DASHSCOPE_API_KEY 环境变量")
        return
    
    transcriber = BatchTranscriber(
        urls_file=args.urls,
        output_dir=args.output,
        api_key=api_key,
        min_delay=args.min_delay,
        max_delay=args.max_delay,
    )
    transcriber.run()


if __name__ == "__main__":
    main()
