# AI collaboration log · AI 协作记录

How the project was improved through conversations between the owner and **Claude Code**
(Anthropic's AI coding agent). Each round records the owner's key prompts **word for word**
(typos included), the problem, what changed, and what the owner decided.

本文件记录作者与 **Claude Code**（Anthropic 的 AI 编程助手）对话改进项目的过程。每一轮都**原文**记录作者的关键指令（包括错字）、发现的问题、所做的修改，以及作者本人的决定。

- Times are Beijing time (UTC+8), taken from the conversation transcripts.
- Each round links to its commit, so every change can be checked in the repository history.
- The before/after screenshots were made by running the app exactly as it was at each commit,
  with the same window size, the same plan (the official recommended pattern for AI) and the same
  data. Course descriptions copied from SIS are blurred, because SIS text is not published here.

---

## Round 1: make the interface simpler · 第一轮：简化界面

**Date:** 28–29 November 2026 · **Commit:** [`060d8fb`](https://github.com/rrr090/cuhksz-course-explorer/commit/060d8fb) "Simplify the UI: fewer controls on each page, small polish"

### Key prompts (the owner)

On 28 November, while the first version was being built, the owner gave this feedback:

> the ui looks too complicated, i want it to look simple to navigate
> *(28 Nov, 15:34)*

> it still looks cluttered maybe because of lack of colors, also i want like preview when you hover on card
> *(28 Nov, 22:21)*

The next morning the owner asked for another pass:

> fix the ui, make it even better
> *(29 Nov, 11:09)*

### Problem found

Claude Code took screenshots of every page at desktop, laptop and phone sizes and looked for
what made the pages hard to use. The main finding was that **each page showed every control at
once**, including settings the app already knew:

- **Courses:** three dropdowns (school, subject, level) plus "More filters" sat above the list, although most students only type a search.
- **My plan:** the major, stream and "next term" were three separate dropdowns, and the summary bar showed four statuses at the same time.
- **Advisor:** the form opened with five fields (programme, stream, term, finished courses, interests), even though the first four are already filled in from My plan.
- **Home:** a "Plan check" panel and three shortcut tiles competed for attention.
- **A real bug:** on a 1180 px laptop window the "More filters" popup opened past the right edge of the screen.

### What changed

| Page | Before | After |
|---|---|---|
| Courses | 3 dropdowns + "More filters" | Search box, "I can take it now" and one **Filters** button; a small number shows how many filters are on |
| My plan | 3 dropdowns; 4 status chips | One summary button ("Artificial Intelligence · No stream · Next: Year 1, Term 2"); one status ("6 slots to choose") |
| Advisor | 5 fields | Starts with "What are you interested in?"; the rest folds into one line ("Using Artificial Intelligence · …") with a **Change** link |
| Home | "Plan check" panel + 3 shortcut tiles | One **Next step** card with a single button |
| Phone | Course cards show the description | Description hidden: the course list is **18% shorter** (10,247 px → 8,444 px) |

Also: the Filters popup now opens to the left when there is no room on the right; **/** jumps to
search; pages fade in, and the animation turns off for people whose system asks for less motion.
Claude Code chose not to add loading animations or sliding cards, because they would add movement to pages the owner wanted calmer.

**My plan**

| Before | After |
|---|---|
| ![My plan before](docs/log/round-1/before-desk-plan.png) | ![My plan after](docs/log/round-1/after-desk-plan.png) |

**Advisor**

| Before | After |
|---|---|
| ![Advisor before](docs/log/round-1/before-desk-advisor.png) | ![Advisor after](docs/log/round-1/after-desk-advisor.png) |

**Courses**

| Before | After |
|---|---|
| ![Courses before](docs/log/round-1/before-desk-courses.png) | ![Courses after](docs/log/round-1/after-desk-courses.png) |

**Home**

| Before | After |
|---|---|
| ![Home before](docs/log/round-1/before-desk-home.png) | ![Home after](docs/log/round-1/after-desk-home.png) |

**Phone: Courses**

| Before | After |
|---|---|
| <img src="docs/log/round-1/before-phone-courses.png" alt="Phone courses before" width="260"> | <img src="docs/log/round-1/after-phone-courses.png" alt="Phone courses after" width="260"> |

### Checks

All tests passed (74 front-end, 67 Python at the time), and automated browser checks at desktop,
laptop and phone sizes found no errors and no page running off the screen.

### The owner's decision

Claude Code listed the changes and asked whether to publish them. The owner approved:

> yes
> *(29 Nov, 11:31)*

The change was live on the website within a minute, and the owner asked for more:

> continue polishing
> *(29 Nov, 11:34)*

### 中文摘要

- **作者的反馈：** 界面"太复杂"、"看起来很乱"，希望"简单、好导航"；第二天要求"把界面修得更好"。
- **发现的问题：** 每个页面都把所有控件同时显示出来，包括系统已经知道的设置（例如选课建议的五个字段其实已经从"我的规划"中自动填好）；另外，在 1180 像素宽的笔记本窗口上，"更多筛选"弹窗会超出屏幕右侧。
- **修改：** 课程页只保留搜索框、"我现在能选"和一个 **筛选** 按钮；"我的规划"的三个下拉框合并成一行摘要；选课建议先问"你对什么感兴趣？"，其余设置折叠成一行；首页只保留一个"下一步"卡片；手机上的课程列表缩短了 18%。
- **作者的决定：** 同意并发布（"yes"），然后要求继续打磨（"continue polishing"）。

---

*Rounds 2 and later: to be added from the transcripts.*
