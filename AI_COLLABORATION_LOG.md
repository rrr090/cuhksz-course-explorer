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

*Rounds between 29 November and 6 December: to be added from the transcripts.*

---

## Feedback from other students: navigation, filters, keep-alive · 其他同学的反馈：导航、筛选、保活

**Date:** 6 December 2026 · **Commit:** [`2f14617`](https://github.com/rrr090/cuhksz-course-explorer/commit/2f14617) "Act on testers' feedback: grouped navigation, simpler Filters, self keep-alive"

### Key prompts (the owner)

The owner passed on what two groups of testers said, and reported that the keep-alive job had
failed (the message was sent twice):

> cuhksz course explorer, i received feedback from people, first group of people said that navigation was too hard, others said that course menu was a bit too cluttered. cron job failed btw
> *(6 Dec, 14:52)*

Claude Code asked three questions with options. The owner chose **"Group the sidebar"** for the
navigation, said the "course menu" meant the **Filters popup**, and, instead of picking a
keep-alive option, wrote:

> you fix the cron job
> *(6 Dec, 15:01)*

Later, checking on the work:

> Have you fixed cron?
> *(6 Dec, 15:23)*

> What about adding info about changes to readme?
> *(6 Dec, 15:24)*

> What about collaboration log
> *(6 Dec, 15:28)*

### Problem found

Claude Code ran the app, took screenshots at desktop, tablet and phone sizes, and checked the live site:

- **Navigation:** the sidebar listed 7 pages in one flat column (Home, Courses, My plan, Timetable, Advisor, Saved, Insights) with nothing to show which belong together. On a phone all 7 were squeezed into the bottom bar.
- **Filters popup:** five dropdowns of different widths (school, subject, level, career, sort) and two checkboxes in one block. Sorting, which is not a filter, was mixed in with the filters, and nothing said how many courses were left.
- **A real bug:** on a phone the Filters popup **did not appear at all**. The filter row scrolls sideways on small screens, and that cut the popup off.
- **Keep-alive:** the site had gone to sleep. The first request took **23.4 s** and the next one 0.85 s, so the outside cron-job.org ping was no longer keeping it awake. The cron-job.org dashboard could not be reached from the session, so the cause there stayed unknown.

### What changed

| Part | Before | After |
|---|---|---|
| Sidebar | 7 pages in one list | Three labelled groups: **Plan** (My plan, Timetable), **Explore** (Courses, Saved, Insights), **Help** (Advisor, Home); thin dividers on the narrow icon rail |
| Phone bar | 7 tabs | 4 tabs (Courses, My plan, Timetable, Advisor) and **More**, which opens a sheet with Home, Saved, Insights, About, Quick tour, language and Sign out |
| Filters | 5 dropdowns + 2 checkboxes | School and subject dropdowns, then tap-to-pick buttons for **Level**, **Show only** and **Courses for**; a **Reset** link and a **Show N courses** button with the live count. **Sort** moved to the top of the course list |
| Filters on a phone | Did not open | Opens as a sheet from the bottom of the screen |
| Keep-alive | Outside cron-job.org ping, which had failed | The server requests its own `/api/health` every 10 minutes on Render (`keepalive.py`), so no outside service is needed |

Claude Code also added the testers' feedback to the README's "User feedback and improvements"
tables (English and Chinese) and to the welcome page's "What testing changed" card.

**Filters (desktop)**

| Before | After |
|---|---|
| ![Filters before](docs/log/round-feedback/before-desk-filters.png) | ![Filters after](docs/log/round-feedback/after-desk-filters.png) |

**Phone: Filters**

| Before | After |
|---|---|
| <img src="docs/log/round-feedback/before-phone-filters.png" alt="Phone filters before: the popup does not appear" width="260"> | <img src="docs/log/round-feedback/after-phone-filters.png" alt="Phone filters after: bottom sheet" width="260"> |

**Phone: navigation**

| Before | After | After: More |
|---|---|---|
| <img src="docs/log/round-feedback/before-phone-courses.png" alt="Phone bar with 7 tabs" width="220"> | <img src="docs/log/round-feedback/after-phone-courses.png" alt="Phone bar with 4 tabs and More" width="220"> | <img src="docs/log/round-feedback/after-phone-more.png" alt="More sheet" width="220"> |

### Checks

- All tests passed: 84 front-end and 115 Python, including 2 new tests for the keep-alive.
- Automated browser checks found no page errors. With *2000-level* and *No prerequisites* picked, the list showed 308 courses, the Filters button showed 2, and the button read "Show 308 courses". *Reset* brought back all 1,658 courses and kept the chosen sort. On a phone, **More → Insights** opened Insights and closed the sheet. The Chinese interface showed the new labels.

### The owner's decision

The owner chose the navigation fix and named the screen to clean up (see the prompts above).
Claude Code then listed the changes and asked whether to publish them. The owner approved:

> Push
> *(6 Dec, 15:53)*

The new version was live on the website at 15:55. To check the keep-alive for real, Claude Code then
sent no requests for 21 minutes, longer than the 15 idle minutes after which Render puts a free
service to sleep. The next request was answered in **0.98 s**, against 23.4 s when the site had been
asleep that morning, so the site had stayed awake.

### 中文摘要

- **作者的反馈：** 第一组测试者觉得"导航太难用"，另一组觉得课程（筛选）菜单"有点乱"；另外，保活定时任务失败了。作者选择"给侧边栏分组"，并让 Claude Code 自己修好保活任务（"you fix the cron job"）。
- **发现的问题：** 侧边栏 7 个页面排成一列，没有分组，手机底部栏挤着 7 个标签；筛选弹窗里有 5 个宽度不一的下拉框和 2 个复选框，排序也混在里面；在手机上筛选弹窗完全打不开；网站已经休眠（第一次请求 23.4 秒）。
- **修改：** 侧边栏分成 **规划**、**浏览**、**帮助** 三组；手机底部栏改为 4 个标签加 **更多**；筛选面板改用点选按钮，加了 **重置** 和 **查看 N 门课程**，排序移到列表上方；手机上的筛选从底部弹出；服务器每 10 分钟请求一次自己的健康检查接口，自己保持在线。README 和欢迎页也补充了这些反馈。
- **作者的决定：** 选择了导航方案并指明要整理的界面；随后同意发布（"Push"）。新版本 15:55 上线；之后 21 分钟内不访问网站（超过 Render 免费服务的 15 分钟休眠时间），再次请求只用了 **0.98 秒**（当天早上休眠时为 23.4 秒），说明网站一直保持在线。
