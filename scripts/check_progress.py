#!/usr/bin/env python3
"""
转录进度检查器

显示批量转录的当前进度。

用法：
    python check_progress.py --dir results/

参数：
    --dir: 输出目录路径
"""

import json
import argparse
from pathlib import Path


def check_progress(output_dir: str):
    """检查转录进度"""
    output_dir = Path(output_dir)
    progress_file = output_dir / "metadata" / "transcribe_progress.json"
    
    if not progress_file.exists():
        print("未找到进度文件")
        return
    
    with open(progress_file, encoding="utf-8") as f:
        prog = json.load(f)
    
    completed = prog.get("completed", [])
    failed = prog.get("failed", [])
    
    print(f"=== 转录进度 ===")
    print(f"已完成: {len(completed)}")
    print(f"失败: {len(failed)}")
    print(f"进度: {len(completed) * 100 / (len(completed) + len(failed) + 1):.1f}%")
    
    if completed:
        print(f"\n最近完成:")
        for item in completed[-5:]:
            title = item.get("title", "")[:40]
            length = item.get("transcript_length", 0)
            print(f"  ✓ {title} ({length} chars)")
    
    if failed:
        print(f"\n失败:")
        for item in failed[-5:]:
            title = item.get("title", "")[:40]
            print(f"  ✗ {title}")


def main():
    parser = argparse.ArgumentParser(description="转录进度检查器")
    parser.add_argument("--dir", required=True, help="输出目录路径")
    args = parser.parse_args()
    
    check_progress(args.dir)


if __name__ == "__main__":
    main()
