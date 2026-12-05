"""
scraper.py —— 从大公司校招官网抓实习岗位，存到 data/jobs.json

用法（在仓库根目录）：
    python3 scraper.py           只更新 data/jobs.json（GitHub Actions 每天跑的就是这个）
    python3 scraper.py --embed   同时把数据写进 MAA.html 当离线兜底，再发给朋友

MAA.html 打开时会先去网上读 data/jobs.json 的最新版，读不到才用文件里自带的那份。
某一家抓取失败时，沿用这一家上一次的岗位，不会清空。
只用 Python 自带的库，不用装任何东西。

加新来源：照着 fetch_meituan 写一个函数，返回
    [{"co": 公司, "title": 岗位名, "city": [城市...], "text": 描述, "url": 投递链接}, ...]
再加进下面的 SOURCES。
"""

import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML_FILE = ROOT / "MAA.html"
DATA_FILE = ROOT / "data" / "jobs.json"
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


def load_previous():
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8")).get("jobs", [])
    except Exception:
        return []


def embed(payload):
    data = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    html = HTML_FILE.read_text(encoding="utf-8")
    new, n = re.subn(r"/\*JOBS_START\*/.*?/\*JOBS_END\*/",
                     lambda m: "/*JOBS_START*/" + data + "/*JOBS_END*/", html, flags=re.S)
    if n != 1:
        sys.exit("MAA.html 里没找到岗位数据的位置（JOBS_START）。")
    HTML_FILE.write_text(new, encoding="utf-8")
    print(f"已写进 {HTML_FILE.name}（离线兜底用）。")


def main(sources=None):
    sources = sources or SOURCES
    previous = load_previous()
    all_jobs, report, fresh = [], [], 0
    for name, fn in sources:
        print(f"正在抓 {name}……")
        try:
            got = fn()
            if not got:
                raise RuntimeError("返回了 0 个岗位")
            all_jobs += got
            fresh += 1
            report.append(f"{name} {len(got)} 个")
            print(f"  {name}：{len(got)} 个实习岗位")
        except Exception as e:
            old = [j for j in previous if j.get("co") == name]
            all_jobs += old
            report.append(f"{name} 失败，沿用上次 {len(old)} 个")
            print(f"  {name} 抓取失败：{e}（沿用上次的 {len(old)} 个）")
    if not fresh:
        sys.exit("一家都没抓到，数据文件没有改动。")

    payload = {"updated": datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M"),
               "report": "、".join(report), "jobs": all_jobs}
    DATA_FILE.parent.mkdir(exist_ok=True)
    # 一个岗位一行：git 里看改动时能看出哪几个岗位变了
    lines = ",\n".join(json.dumps(j, ensure_ascii=False) for j in all_jobs)
    head = json.dumps({"updated": payload["updated"], "report": payload["report"]}, ensure_ascii=False)[:-1]
    DATA_FILE.write_text(head + ', "jobs": [\n' + lines + "\n]}\n", encoding="utf-8")
    print(f"\n完成！一共 {len(all_jobs)} 个岗位，已存到 data/jobs.json（北京时间 {payload['updated']}）。")
    if "--embed" in sys.argv:
        embed(payload)


if __name__ == "__main__":
    main()
