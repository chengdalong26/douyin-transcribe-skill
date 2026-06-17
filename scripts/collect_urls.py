#!/usr/bin/env python3
"""
抖音视频 URL 采集器

通过 browser-harness 连接用户真实浏览器，调用抖音 Web API 分页获取视频列表。

用法：
    python collect_urls.py --sec-user-id "MS4wLjABAAAA..." --output urls.json

参数：
    --sec-user-id: 抖音用户 sec_uid（从主页 URL 中获取）
    --output: 输出文件路径（默认：all_video_urls.json）
    --max-pages: 最大页数（默认：200）
"""

import json
import argparse
import subprocess
import time
import random
from pathlib import Path


def bh(code: str) -> str:
    """执行 browser-harness 代码"""
    r = subprocess.run(["bh", "-c", code], capture_output=True, text=True, timeout=30)
    return r.stdout.strip()


def fetch_page(sec_uid: str, cursor: int) -> dict:
    """获取一页视频数据"""
    js = (
        f'(async function(){{'
        f'var resp=await fetch("/aweme/v1/web/aweme/post/?device_platform=webapp'
        f'&aid=6383&channel=channel_pc_web&sec_user_id={sec_uid}'
        f'&max_cursor={cursor}&count=20&version_code=170400",'
        f'{{credentials:"include"}});'
        f'var data=await resp.json();'
        f'var items=(data.aweme_list||[]).map(function(t){{'
        f'return{{id:t.aweme_id||"",title:(t.desc||"").slice(0,120),'
        f'time:t.create_time||0,dur:t.duration||0,'
        f'likes:(t.statistics||{{}}).digg_count||0,'
        f'comments:(t.statistics||{{}}).comment_count||0,'
        f'plays:(t.statistics||{{}}).play_count||0}};'
        f'}});'
        f'return JSON.stringify({{more:data.has_more===1,cursor:data.max_cursor||0,items:items}});'
        f'}})()'
    )
    js_escaped = js.replace('"', '\\"')
    raw = bh(f'print(js("{js_escaped}"))')
    if raw and raw != "None":
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            pass
    return {"more": False, "cursor": 0, "items": []}


def collect_urls(sec_uid: str, output_file: str, max_pages: int = 200) -> list:
    """采集用户全部视频 URL"""
    profile_url = f"https://www.douyin.com/user/{sec_uid}"
    
    print(f"导航到用户主页: {profile_url}")
    bh(f"goto_url('{profile_url}')")
    time.sleep(6)
    
    collected = []
    seen = set()
    cursor = 0
    has_more = True
    page_num = 0
    
    while has_more and page_num < max_pages:
        page_num += 1
        result = fetch_page(sec_uid, cursor)
        
        has_more = result.get("more", False)
        cursor = result.get("cursor", 0)
        items = result.get("items", [])
        
        added = 0
        for item in items:
            vid = item.get("id", "")
            if vid and vid not in seen:
                seen.add(vid)
                collected.append({
                    "video_id": vid,
                    "url": f"https://www.douyin.com/video/{vid}",
                    "title": item.get("title", ""),
                    "create_time": item.get("time", 0),
                    "duration": item.get("dur", 0),
                    "stats": {
                        "likes": item.get("likes", 0),
                        "comments": item.get("comments", 0),
                        "plays": item.get("plays", 0),
                    },
                })
                added += 1
        
        print(f"Page {page_num}: +{added} (total: {len(collected)}, cursor: {cursor}, more: {has_more})")
        
        if has_more:
            time.sleep(random.uniform(1.5, 3.5))
        
        # 每 10 页保存一次进度
        if page_num % 10 == 0:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(collected, f, ensure_ascii=False, indent=2)
    
    # 最终保存
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(collected, f, ensure_ascii=False, indent=2)
    
    print(f"\n采集完成: {len(collected)} 个视频")
    print(f"保存到: {output_file}")
    return collected


def main():
    parser = argparse.ArgumentParser(description="抖音视频 URL 采集器")
    parser.add_argument("--sec-user-id", required=True, help="抖音用户 sec_uid")
    parser.add_argument("--output", default="all_video_urls.json", help="输出文件路径")
    parser.add_argument("--max-pages", type=int, default=200, help="最大页数")
    args = parser.parse_args()
    
    collect_urls(args.sec_user_id, args.output, args.max_pages)


if __name__ == "__main__":
    main()
