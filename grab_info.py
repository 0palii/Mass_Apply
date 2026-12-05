"""
抓大厂岗位.py —— 从大公司校招官网抓实习岗位，写进 海投助手.html

用法（把这个文件和 海投助手.html 放在同一个文件夹）：
    python3 抓大厂岗位.py
或者：
    uv run 抓大厂岗位.py

跑完后 海投助手.html 里的「大厂岗位」页就会显示最新岗位。
只用 Python 自带的库，不用装任何东西。
"""

import json
import re
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

HTML_FILE = Path(__file__).with_name("MAA.html")
TEXT_LIMIT = 900   # 每个岗位保留多少字的描述（太长会让网页文件变大）
PAUSE = 0.4        # 每次请求之间停多久（秒），别太快，对官网友好一点
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def post_json(url, body, referer):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": UA, "Referer": referer},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def get_json(url, referer):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": referer})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def clean(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def clean_city(c):
    return re.sub(r"(市|总部)$", "", clean(c))


# ---------------- 美团 ----------------
def fetch_meituan():
    jobs, page = [], 1
    while True:
        data = post_json(
            "https://zhaopin.meituan.com/api/official/job/getJobList",
            {
                "page": {"pageNo": page, "pageSize": 50},
                "jobShareType": "1",
                "keywords": "",
                "cityList": [], "department": [], "jfJgList": [],
                "jobType": [{"code": "2", "subCode": ["2", "6"]}],  # 2=校园招聘；2=转正实习，6=日常实习
                "typeCode": [], "specialCode": [],
            },
            "https://zhaopin.meituan.com/web/position",
        )["data"]
        for j in data.get("list") or []:
            text = clean(j.get("jobDuty")) + " " + clean(j.get("jobRequirement")) + " " + clean(j.get("highLight"))
            jobs.append({
                "co": "美团",
                "title": clean(j.get("name")),
                "city": [clean_city(c.get("name")) for c in (j.get("cityList") or []) if c.get("name")],
                "text": text[:TEXT_LIMIT],
                "url": f"https://zhaopin.meituan.com/web/position/detail?jobUnionId={j['jobUnionId']}&highlightType=campus",
            })
        if page >= (data.get("page") or {}).get("totalPage", 0):
            break
        page += 1
        time.sleep(PAUSE)
    return jobs


# ---------------- 腾讯 ----------------
def fetch_tencent():
    jobs, page = [], 1
    base = "https://join.qq.com"
    items = []
    while True:
        data = post_json(
            f"{base}/api/v1/position/searchPosition?timestamp={int(time.time()*1000)}",
            {"keyword": "", "pageIndex": page, "pageSize": 50,
             "projectMappingIdList": [2, 104, 20]},  # 2=应届实习，104=日常实习，20=青云计划-实习生
            f"{base}/post.html",
        )["data"]
        lst = data.get("positionList") or []
        items += lst
        if not lst or len(items) >= data.get("count", 0):
            break
        page += 1
        time.sleep(PAUSE)
    for i, p in enumerate(items, 1):
        pid = p["postId"]
        text = ""
        try:
            d = get_json(f"{base}/api/v1/jobDetails/getJobDetailsByPostId?timestamp={int(time.time()*1000)}&postId={pid}",
                         f"{base}/post_detail.html?postid={pid}")["data"] or {}
            text = clean(d.get("desc")) + " " + clean(d.get("request"))
        except Exception:
            pass
        jobs.append({
            "co": "腾讯",
            "title": clean(p.get("positionTitle")) + (f"（{p['projectName']}）" if p.get("projectName") else ""),
            "city": [clean_city(c) for c in clean(p.get("workCities")).split(" ") if c],
            "text": text[:TEXT_LIMIT],
            "url": f"{base}/post_detail.html?postid={pid}",
        })
        print(f"\r  腾讯岗位详情 {i}/{len(items)}", end="", flush=True)
        time.sleep(PAUSE)
    print()
    return jobs


# ---------------- 快手 ----------------
def fetch_kuaishou():
    jobs, page = [], 1
    while True:
        res = post_json(
            "https://campus.kuaishou.cn/recruit/campus/e/api/v1/open/positions/simple",
            {"pageNum": page, "pageSize": 100},
            "https://campus.kuaishou.cn/",
        )["result"]
        lst = res.get("list") or []
        for j in lst:
            if j.get("positionNatureCode") != "intern":   # 只要实习岗
                continue
            jobs.append({
                "co": "快手",
                "title": clean(j.get("name")),
                "city": [clean_city(c.get("name")) for c in (j.get("workLocationDicts") or []) if c.get("name")],
                "text": (clean(j.get("description")) + " " + clean(j.get("positionDemand")))[:TEXT_LIMIT],
                "url": f"https://campus.kuaishou.cn/#/campus/job-info/{j['id']}",
            })
        if not res.get("hasNextPage"):
            break
        page += 1
        time.sleep(PAUSE)
    return jobs


SOURCES = [("美团", fetch_meituan), ("腾讯", fetch_tencent), ("快手", fetch_kuaishou)]


def main():
    if not HTML_FILE.exists():
        sys.exit(f"找不到 {HTML_FILE.name}，请把这个程序和它放在同一个文件夹。")
    all_jobs, report = [], []
    for name, fn in SOURCES:
        print(f"正在抓 {name}……")
        try:
            got = fn()
            all_jobs += got
            report.append(f"{name} {len(got)} 个")
            print(f"  {name}：{len(got)} 个实习岗位")
        except Exception as e:
            report.append(f"{name} 失败")
            print(f"  {name} 抓取失败：{e}（官网可能改版了，其他公司照常写入）")
    if not all_jobs:
        sys.exit("一个岗位都没抓到，网页没有改动。检查一下网络再试。")

    payload = {"updated": datetime.now().strftime("%Y-%m-%d %H:%M"), "report": "、".join(report), "jobs": all_jobs}
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    html = HTML_FILE.read_text(encoding="utf-8")
    new, n = re.subn(r"/\*JOBS_START\*/.*?/\*JOBS_END\*/",
                     lambda m: "/*JOBS_START*/" + data + "/*JOBS_END*/", html, flags=re.S)
    if n != 1:
        sys.exit("网页里没找到岗位数据的位置（JOBS_START），是不是用了旧版的 海投助手.html？")
    HTML_FILE.write_text(new, encoding="utf-8")
    print(f"\n完成！一共 {len(all_jobs)} 个岗位已写进 {HTML_FILE.name}（{payload['updated']}）。")
    print("把这个 html 文件发给朋友就行。")


if __name__ == "__main__":
    main()
