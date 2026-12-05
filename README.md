# Mass_Apply (海投助手)

A single-file job-application helper for a friend applying to internships in mainland China. It runs from one HTML file opened by double-click, keeps all personal data in the browser's `localStorage`, and is fed by a stdlib-only Python scraper that GitHub Actions runs daily at 06:47 Beijing time against the campus-recruiting APIs of Meituan, Tencent and Kuaishou. The first run pulled 967 internship postings (Meituan 224, Tencent 515, Kuaishou 228).

The design goal is behavioural, not technical: help someone apply to as many suitable roles as possible without stalling on anxiety or overthinking. Every screen ends in an action, for example a pre-filled search link, a copyable greeting or a "+1" counter. Wherever possible the page gives a one-word verdict (投 apply / 试试 worth a try / 跳过 skip) instead of a score, because a score like "72" invites second-guessing.

What makes this harder than it looks is the network. The user is in mainland China, where GitHub is unreachable and `cdn.jsdelivr.net` has been reported blocked (GreatFire test, March 2026). The repository therefore holds two artifacts: `MAA.html`, which fetches fresh data from several mirrors, and a self-contained build (`dist/海投助手.html`, 2.8 MB) that works with no CDN at all.

## What it does

| Tab | Purpose |
|---|---|
| 今天投 (Today) | Daily counter with a goal. Search terms come from the chosen directions, each with deep links to Boss直聘, 实习僧, 智联, 前程无忧, 猎聘 and 牛客. Optional modifiers (外企, 国企, 央企, 可转正, 双休, …) are appended to every query. |
| 官网直投 (Official sites) | The scraped postings, filtered and ranked against the user's profile, each linking to the company's own application page. |
| 筛岗位 (Can I apply?) | Paste one or many job descriptions separated by `---` and get a verdict per posting, with the reason shown. |
| 个人信息 (Profile) | 41 directions in 3 groups, weighted toward e-commerce and foreign languages, searchable, with user-defined directions. Also major, education level, year group, availability, and a resume import (paste, `.txt`, or `.pdf`). |

## How the verdict works

The current version is rule-based, so the same posting always gets the same verdict and the reason can be shown:

- **Hard skips:** scam vocabulary (押金, 培训费, 刷单, …), wrong city, more days per week or more months than the user can give, pay below the stated floor, master's-only roles, and a graduation-year mismatch.
- **"试试" (questionable):** the posting requires a major outside the user's major family, or a skill that appears in neither the resume nor the self-reported skills.
- **Skill extraction:** a lexicon of 78 entries (tools, language certificates, e-commerce platforms, licences), each a regex plus implications. For example 英语六级 implies 英语四级, and Excel implies Office. A skill counts as *required* only if the clause it appears in contains a requirement verb (熟悉, 掌握, 具备, …) and no softener (优先, 加分). Clauses are split on `。；\n` and on inline numbering such as ` 2、`, because the scraped descriptions are flattened into one line.
- **Major matching** uses 10 major families with longest-match-wins. The first version marked 电子商务 (e-commerce) as matching a 计算机 (computer science) requirement, because 电子 ("electronic") is a CS keyword and is a substring of 电子商务.

## Things that did not work, or were cut

- **Salary on the official-sites tab.** The Meituan and Kuaishou list APIs have no salary field; I inspected both response objects directly. Salary is parsed from the description text instead. Only 1 of 967 postings stated a number (200–220 元/天). Everything else shows "not stated".
- **猎聘 (Liepin) deep link.** 智联 and 前程无忧 search URLs were verified to land on filtered results. The 猎聘 page blanked itself in the test browser, so that link is shipped unverified.
- **Chinese PDFs.** pdf.js returned zero text items for a CID-font PDF until CMaps were provided. The self-contained build therefore inlines pdf.js 3.11.174 plus the 33 simplified-Chinese CMaps (base64). The worker runs on the main thread through `globalThis.pdfjsWorker`, so no worker URL is needed from a `file://` page.

## Planned: an LLM extraction layer

The 78-entry lexicon cannot catch phrasings it was not written for. For example, "用 Excel 做周报" is recognised as Excel, but not as data-handling experience. The plan is to add a free domestic model (Zhipu GLM-Flash, with iFlytek Spark Lite as a fallback) in two places:

- **In the daily Action:** extract required and preferred skills, majors, hidden conditions (单休, 抗压, 加班) and salary from each new official posting, with the key stored in GitHub Secrets and results cached by URL so each posting is analysed once.
- **In the page, with the user's own key:** structure a pasted resume, write a posting-specific greeting, and explain how to close a gap on "试试" postings.

The verdict itself stays rule-based. The model only extracts fields, so a posting does not flip between "apply" and "skip" from one day to the next. This is blocked for now because registering needs SMS verification on a mainland phone number. An API key also cannot live in a public static page, which is why the key goes into Actions or into the user's own browser.

## Data pipeline

```
GitHub Actions (cron 47 22 * * * UTC)
  └─ python3 scraper.py            # stdlib only, 0.4 s pause between requests
       ├─ per-source failure → keep that company's previous postings
       ├─ all sources fail   → exit, data file untouched
       └─ data/jobs.json       # one posting per line, so diffs show what changed
  └─ commit if changed, then purge the jsDelivr cache

MAA.html on open
  └─ fetch jobs.json from 7 URLs in parallel (jsDelivr mirrors, raw GitHub), 10 s timeout each
       └─ first valid response wins, if it is newer than the embedded copy
       └─ otherwise use the embedded copy
```

## Build and run

```bash
python3 scraper.py           # refresh data/jobs.json
python3 scraper.py --embed   # also write the data into MAA.html
python3 build.py             # dist/海投助手.html: data + pdf.js + CMaps inlined (2.8 MB)
```

Open either HTML file in a browser. On a phone, open it in a real browser rather than WeChat's built-in viewer. To add a company, write a `fetch_<name>()` in `scraper.py` that returns `{co, title, city[], text, url}` and append it to `SOURCES`.

## Open questions

- **Which mirror, if any, is reachable from mainland China?** Six of the seven data URLs answered from the UK with CORS enabled (cdn.statically.io failed). Mainland results: _TODO: pending a test by the user in China._
- **Verdict accuracy on real postings.** _TODO: hand-label a sample of the 967 postings (e.g. 50), report missed and false skill/major matches, and list the phrasings that caused them._
- **Does the tool change behaviour?** _TODO: the friend's daily counts before and after, if she agrees to share them._

## Files

```
MAA.html                       the app (≈68 KB, no data embedded)
scraper.py                     Meituan / Tencent / Kuaishou campus APIs → data/jobs.json
build.py                       self-contained share build → dist/
data/jobs.json                 updated daily by Actions
.github/workflows/update-jobs.yml
vendor/pdfjs/                  pdfjs-dist 3.11.174 (Apache-2.0) + simplified-Chinese CMaps
```

## Authorship

_TODO: state which parts you wrote, designed or tested yourself, and which were written with an AI coding assistant._
