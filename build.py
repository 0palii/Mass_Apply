"""
build.py —— 打包“发给同学版”：dist/海投助手.html

    python3 build.py

和仓库里的 MAA.html 相比，打包版多带两样东西，在国内不联网也能用：
  1. data/jobs.json 里的官网岗位（「官网直投」读不到网上数据时用这份）
  2. pdf.js 和简体中文 CMap（「个人信息」里读 PDF 简历不用再去 jsDelivr 加载）

代价是文件从约 90KB 变成约 3MB。只用 Python 自带的库。
"""

import base64
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "MAA.html"
JOBS = ROOT / "data" / "jobs.json"
PDFJS = ROOT / "vendor" / "pdfjs"
OUT = ROOT / "dist" / "海投助手.html"
MARK = re.compile(r"<!--PDFJS_EMBED:.*?-->", re.S)


def safe(js):
    # 放进 <script> 里的内容不能出现 </script，否则浏览器会提前结束这段脚本
    if re.search(r"</script", js, re.I):
        sys.exit("脚本里出现了 </script，不能直接内嵌。")
    return js


def main():
    html = SRC.read_text(encoding="utf-8")

    jobs = json.loads(JOBS.read_text(encoding="utf-8"))
    data = json.dumps(jobs, ensure_ascii=False).replace("<", "\\u003c")
    html, n = re.subn(r"/\*JOBS_START\*/.*?/\*JOBS_END\*/",
                      lambda m: "/*JOBS_START*/" + data + "/*JOBS_END*/", html, flags=re.S)
    if n != 1:
        sys.exit("MAA.html 里没找到岗位数据的位置（JOBS_START）。")

    cmaps = {p.stem: base64.b64encode(p.read_bytes()).decode() for p in sorted((PDFJS / "cmaps").glob("*.bcmap"))}
    block = (
        '<script type="text/plain" id="pdfjs-worker">' + safe((PDFJS / "pdf.worker.min.js").read_text(encoding="utf-8")) + "</script>\n"
        '<script type="text/plain" id="pdfjs-main">' + safe((PDFJS / "pdf.min.js").read_text(encoding="utf-8")) + "</script>\n"
        '<script type="application/json" id="pdfjs-cmaps">' + json.dumps(cmaps) + "</script>"
    )
    html, n = MARK.subn(lambda m: block, html)
    if n != 1:
        sys.exit("MAA.html 里没找到 pdf.js 的位置（PDFJS_EMBED）。")

    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    print(f"打包好了：{OUT.relative_to(ROOT)}，{OUT.stat().st_size / 1e6:.1f} MB，"
          f"带 {len(jobs['jobs'])} 个岗位（更新于北京时间 {jobs['updated']}）、{len(cmaps)} 个中文 CMap。")


if __name__ == "__main__":
    main()
