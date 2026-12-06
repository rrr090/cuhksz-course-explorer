# AI collaboration log · AI 协作记录

How the project was improved through conversations between the owner and **Claude Code**
(Anthropic's AI coding agent). Each round records the feedback it was based on, the owner's key
prompts **word for word** (typos included), the problem, what changed, and what the owner decided.

本文件记录作者与 **Claude Code**（Anthropic 的 AI 编程助手）对话改进项目的过程。每一轮都写明所依据的反馈、**原文**记录作者的关键指令（包括错字）、发现的问题、所做的修改，以及作者本人的决定。

- **Feedback** says where each round's request came from: comments from **other international
  students** who tried the site, passed on by the owner, or the **owner's own testing and ideas**.
- Times are Beijing time (UTC+8), taken from the conversation transcripts.
- Each round links to its commits, so every change can be checked in the repository history.
- Rounds 3 and 15 have before/after screenshots. They were made by running the app as it was at
  each commit, with the same window size, the same plan (the official recommended pattern for AI)
  and the same data. Course descriptions copied from SIS are blurred, because SIS text is not
  published here.
- The project started on 28 November 2026, the day this repository was created.

## Overview · 总览

| Round | Date | What changed | Feedback from | Commits |
|---|---|---|---|---|
| [1](#round-1-first-redesign-simpler-and-more-colourful--第一轮首次重新设计) | 28 Nov | First redesign: sidebar, Home, course cards, subject colours, hover preview | Other international students | [`4dfd164`](https://github.com/rrr090/cuhksz-course-explorer/commit/4dfd164) |
| [2](#round-2-keep-private-data-out-and-go-online--第二轮保护隐私数据并上线) | 28 Nov | Private data kept out of git; private repo; live on Render with email login | Owner | [`4dfd164`](https://github.com/rrr090/cuhksz-course-explorer/commit/4dfd164), [`62e632c`](https://github.com/rrr090/cuhksz-course-explorer/commit/62e632c) |
| [3](#round-3-make-the-interface-simpler--第三轮简化界面) | 29 Nov | Fewer controls on each page | Other international students | [`060d8fb`](https://github.com/rrr090/cuhksz-course-explorer/commit/060d8fb) |
| [4](#round-4-polish-and-a-new-sign-in-page--第四轮细节打磨与新登录页) | 29 Nov | Advisor and Compare polish, depth and colour, new sign-in page | Owner | [`de47e4e`](https://github.com/rrr090/cuhksz-course-explorer/commit/de47e4e) |
| [5](#round-5-from-the-white-interface-to-the-dark-one--第五轮从白色界面到深色界面) | 29 Nov | Two rebuilds tried; classic layout kept with dark lime colours | Other international students | [`de47e4e`](https://github.com/rrr090/cuhksz-course-explorer/commit/de47e4e) |
| [6](#round-6-a-public-repository-and-an-honest-readme--第六轮公开仓库与如实的-readme) | 29 Nov | Copied text removed, repo made public, bilingual README, true start date | Owner | [`5d3514e`](https://github.com/rrr090/cuhksz-course-explorer/commit/5d3514e), [`ba2cb03`](https://github.com/rrr090/cuhksz-course-explorer/commit/ba2cb03), [`eb6624a`](https://github.com/rrr090/cuhksz-course-explorer/commit/eb6624a) |
| [7](#round-7-bugs-and-clutter-found-while-testing--第七轮测试中发现的问题) | 29 Nov | Advisor and phone bugs, short course picker, attribution, About page | Owner | [`bfb0e25`](https://github.com/rrr090/cuhksz-course-explorer/commit/bfb0e25), [`b370c30`](https://github.com/rrr090/cuhksz-course-explorer/commit/b370c30), [`832b880`](https://github.com/rrr090/cuhksz-course-explorer/commit/832b880) |
| [8](#round-8-a-public-welcome-page--第八轮公开欢迎页) | 30 Nov | Welcome page before sign-in, share card, demo GIF | Owner | [`f61d874`](https://github.com/rrr090/cuhksz-course-explorer/commit/f61d874) |
| [9](#round-9-summer-sessions-and-the-english-exemption--第九轮暑期学期与英语免修) | 30 Nov | Summer sessions, English exemption, new course picker | Other international students | [`c3c3f15`](https://github.com/rrr090/cuhksz-course-explorer/commit/c3c3f15) |
| [10](#round-10-insights-from-the-whole-catalogue--第十轮全局洞察) | 30 Nov | Insights page, smart search, term load meter | Owner | [`09e060a`](https://github.com/rrr090/cuhksz-course-explorer/commit/09e060a) |
| [11](#round-11-a-test-login-for-judges--第十一轮评委测试账号) | 30 Nov | Test login without email | Owner | [`7267f2a`](https://github.com/rrr090/cuhksz-course-explorer/commit/7267f2a) |
| [12](#round-12-keep-the-site-awake--第十二轮让网站保持在线) | 1 Dec | Outside ping so the free host does not sleep | Owner | *(outside the repository)* |
| [13](#round-13-a-rejected-navigation-demo-and-a-flat-my-plan--第十三轮被否决的导航方案与扁平的我的规划) | 2 Dec | Navigation demo rejected; My plan on one flat screen; AI data marked | Owner | [`2182717`](https://github.com/rrr090/cuhksz-course-explorer/commit/2182717) |
| [14](#round-14-a-class-timetable--第十四轮课表) | 2 Dec | Class-search crawler fixed; Timetable page on test data | Other international students | [`8d542e5`](https://github.com/rrr090/cuhksz-course-explorer/commit/8d542e5), [`6c8c016`](https://github.com/rrr090/cuhksz-course-explorer/commit/6c8c016) |
| [15](#round-15-feedback-from-other-students-navigation-filters-keep-alive--第十五轮其他同学的反馈导航筛选保活) | 6 Dec | Grouped navigation, simpler Filters, server keeps itself awake | Two groups of testers | [`2f14617`](https://github.com/rrr090/cuhksz-course-explorer/commit/2f14617) |

---

## Round 1: first redesign, simpler and more colourful · 第一轮：首次重新设计

**Date:** 28 November 2026 · **Commit:** [`4dfd164`](https://github.com/rrr090/cuhksz-course-explorer/commit/4dfd164) "CUHK-SZ Course Explorer: course search, 4-year planner and advisor" (the first commit; the versions before it were never committed, so this round has no before/after screenshots)

### Feedback

**From other international students** who tried the site, passed on by the owner: the interface
looked too complicated and was hard to find your way around; after the first redesign it still
looked cluttered and plain.

### Key prompts (the owner)

> continue cuhksz-course-explorer project, the ui looks too complicated, i want it to look simple to navigate
> *(28 Nov, 15:34)*

> i still dont like the ui on the cuhksz course explorer project, lets make it better toegther, ask questions on how it should look like and what do you need to add and then create
> *(28 Nov, 21:32)*

> fix both problems and then lets further develop ui so it will be super easy to navigate (also delete redundant ai roadmap)
> *(28 Nov, 22:06)*

> it still looks cluttered maybe because of lack of colors, also i want like preview when you hover on card
> *(28 Nov, 22:21)*

### Problem found

- The first version had a row of tabs, a big filter panel and a side drawer for course details. Everything was visible at once.
- A first pass in the afternoon (3 main tabs, filters folded under "More filters") was still not what the owner wanted, so in the evening Claude Code asked the owner questions instead of guessing. The owner's answers: the site looked plain and generic, things were hard to find, and pages were too dense. They wanted a clean and calm style, a left sidebar, course cards with a full course page, progress to graduation, drag and drop, saved courses and a 中文 switch for the interface.
- The "AI map" graph page was little used and added another menu item.
- After the rebuild the cards all looked the same: without colour, nothing guided the eye.

### What changed

| Part | Before | After |
|---|---|---|
| Navigation | Tabs along the top | Left sidebar with 5 items (Home, Courses, My plan, Advisor, Saved); icons on tablets, a bottom tab bar on phones |
| Start page | None | **Home**: a progress ring towards graduation, next term's courses, saved courses |
| Courses | Text results and a side drawer | Course cards with a status ("Can take it", "Needs CSC1002", "In your plan") and a full page for each course |
| My plan | Dropdowns | Terms grouped by year; courses can be dragged between terms (long press on a phone) |
| AI map | Its own page | Deleted, as the owner asked |
| Colour | One accent colour | Each subject has its own colour (AIE violet, MAT blue, ENG orange and so on) on cards, planner cards and the course page |
| Preview | None | Holding the mouse on a course for half a second shows a preview with prerequisites ticked off against your plan |

A first-visit tour and a Chinese interface were added in the same round.

### Checks

All tests passed (74 front-end, 67 Python), and a headless browser click-through at desktop and
phone sizes, in light and dark mode, found no errors.

### The owner's decision

The owner kept the redesign and asked for it to be put on GitHub the same evening:

> set up git and push to a private repo
> *(28 Nov, 22:34)*

### 中文摘要

- **反馈来源：** 其他国际学生试用后，作者转达：界面太复杂、不好找；第一次改版后仍然"很乱"、颜色单调。
- **发现的问题：** 所有内容同时显示；Claude Code 改为先提问再设计，作者希望风格简洁、左侧导航、课程卡片、毕业进度、拖拽和中文界面。
- **修改：** 左侧边栏（手机为底部标签栏）、首页进度环、课程卡片和课程详情页、可拖拽的规划、按学科配色、悬停预览；删除了"AI 地图"页面。
- **作者的决定：** 保留新设计，并当晚上传到私有 GitHub 仓库。

---

## Round 2: keep private data out and go online · 第二轮：保护隐私数据并上线

**Date:** 28 November 2026 · **Commits:** [`4dfd164`](https://github.com/rrr090/cuhksz-course-explorer/commit/4dfd164), [`62e632c`](https://github.com/rrr090/cuhksz-course-explorer/commit/62e632c) "bundle: add a Render blueprint (render.yaml) and keep the deploy folder's .git on rebuild"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> if i push commit to github all courses data will be open to evrypne?
> *(28 Nov, 15:50)*

> if i push it on github all the confidencial data will be visible
> *(28 Nov, 22:04)*

> now lets deploy it online
> *(28 Nov, 22:39)*

> why not vercel, its works just fine
> *(28 Nov, 23:01)*

> no use render, do it yourself
> *(28 Nov, 23:03)*

> no email incoming, how can we solve it for free?
> *(28 Nov, 23:30)*

> check again brevo it doesnt send email
> *(28 Nov, 23:40)*

### Problem found

- Claude Code checked what git would upload. The SIS data, Blackboard material and keys were already ignored, but two files needed fixing first: a note describing a permissions gap in the university's Blackboard system, and assessment weights for MAT1001 taken from an internal Blackboard syllabus.
- The site needed the SIS data to run, so the hosted copy could not come from a public repository.
- After going live, a login code did not arrive. Brevo's log showed the email as delivered, so the university mail server had accepted it and most likely filtered it.

### What changed

- The Blackboard note moved to a git-ignored private folder, and the MAT1001 weights were deleted. From then on, assessment weights could come only from public SIS outlines.
- The code went to a private GitHub repository after a scan for keys, cookies, student numbers and email addresses.
- The site went live on Render: a separate private "deploy" repository holds the data, a `render.yaml` blueprint sets it up, and Brevo sends the 6-digit login codes. A production test confirmed that pages need a login, that non-CUHK addresses are refused, and that no personal data is included.
- For the missing email, Claude Code checked Brevo's log: every code showed "Delivered", so the university mail server had accepted it and filtered it for some addresses. It showed where filtered mail goes (Junk, the Other tab, quarantine) and listed free fixes. Codes did reach `@link.cuhk.edu.cn` inboxes, and the owner was signed in on the live site.

### Checks

The deploy bundle was installed into a fresh environment and run with the login on before it was
pushed. On the live site the login gate, the error for non-CUHK addresses and the course data were
checked.

### The owner's decision

Claude Code had picked Render; when the owner suggested Vercel, it listed what each would mean.
The owner chose Render and asked Claude Code to do the setup through the browser ("no use render,
do it yourself"). The owner created the Brevo and Render accounts and entered the keys themselves.

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** 上传前检查发现两处内部资料（Blackboard 权限漏洞的记录、来自 Blackboard 的 MAT1001 成绩比例）；网站运行需要 SIS 数据，不能放在公开仓库；上线后有一封验证码邮件被学校邮件系统过滤。
- **修改：** 内部资料移到不上传的私有文件夹或删除；代码放入私有仓库；网站通过单独的私有部署仓库在 Render 上线，用 Brevo 发送验证码。
- **作者的决定：** 选择 Render 而不是 Vercel，账号和密钥由作者本人创建和填写。

---
## Round 3: make the interface simpler · 第三轮：简化界面

**Date:** 29 November 2026 · **Commit:** [`060d8fb`](https://github.com/rrr090/cuhksz-course-explorer/commit/060d8fb) "Simplify the UI: fewer controls on each page, small polish"

### Feedback

**From other international students** who tried the redesigned site, passed on by the owner:
pages still had too many buttons and options, and the settings the app already knew were asked
for again.

### Key prompts (the owner)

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

- **反馈来源：** 其他国际学生试用改版后的网站，作者转达：页面上的按钮和选项仍然太多，系统已经知道的设置还要再填一遍；作者要求"把界面修得更好"。
- **发现的问题：** 每个页面都把所有控件同时显示出来，包括系统已经知道的设置（例如选课建议的五个字段其实已经从"我的规划"中自动填好）；另外，在 1180 像素宽的笔记本窗口上，"更多筛选"弹窗会超出屏幕右侧。
- **修改：** 课程页只保留搜索框、"我现在能选"和一个 **筛选** 按钮；"我的规划"的三个下拉框合并成一行摘要；选课建议先问"你对什么感兴趣？"，其余设置折叠成一行；首页只保留一个"下一步"卡片；手机上的课程列表缩短了 18%。
- **作者的决定：** 同意并发布（"yes"），然后要求继续打磨（"continue polishing"）。

---

---

## Round 4: polish and a new sign-in page · 第四轮：细节打磨与新登录页

**Date:** 29 November 2026 · **Commit:** [`de47e4e`](https://github.com/rrr090/cuhksz-course-explorer/commit/de47e4e) (published together with Round 5)

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> continue polishing
> *(29 Nov, 11:34)*

> more changes to the ui, make it even more good looking
> *(29 Nov, 11:42)*

> continue
> *(29 Nov, 16:41)*

### Problem found

- **Advisor:** every suggestion card carried two buttons, which made the list long.
- **Compare:** columns had different widths, and prerequisites were plain text.
- **Look:** pages were flat grey, with little to show which button mattered most.
- **Sign-in page:** the first thing every visitor sees was a plain form.

### What changed

- **Advisor:** cards use the subject colours. "Never suggest" and × appear on hover, so each card is about 50 px shorter.
- **Compare:** equal columns, coloured course headers, and prerequisites as clickable links with the hover preview. Claude Code caught its own bug here: the links first showed as raw web addresses. It fixed them and checked that all 18 links rendered.
- **Look:** a sharper system font on Windows 11, a faint tinted background, gradient main buttons, a greeting banner that changes with the time of day, and a progress ring that draws itself.
- **Sign-in page:** a two-part design with the headline, three features and sample course cards on the left, and the form on the right. The code box is larger and spaced out, so the code is easy to type.

### Checks

All tests passed (74 front-end, 67 Python). The real sign-in flow was tested locally with the login
on: redirect, code sent, code accepted, Home opened.

### The owner's decision

The owner did not keep this look. The next round started with "i dont like the color palette and
overall ui look" (Round 5).

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **修改：** 选课建议卡片使用学科颜色、按钮改为悬停显示；比较页列宽一致、先修课可点击；整体加入渐变按钮、问候横幅和进度环动画；登录页改为左右两栏、验证码输入框更大。
- **作者的决定：** 没有保留这套配色，进入第五轮。

---

## Round 5: from the white interface to the dark one · 第五轮：从白色界面到深色界面

**Date:** 29 November 2026 · **Commit:** [`de47e4e`](https://github.com/rrr090/cuhksz-course-explorer/commit/de47e4e) "UI: dark theme for the classic layout, sign-in page and a one-screen workspace view"

### Feedback

**From other international students** who tried the site, passed on by the owner: they did not
like the colour palette and the overall look of the white, indigo interface.

### Key prompts (the owner)

> i dont like the color palette and overall ui look, can you build new v2 which will be totally different, try anything you feel like will look good
> *(29 Nov, 17:23)*

> so you just changed the pallete, without any other changes to the ui? i dont like how it looks like and i want to fully rebuild site
> *(29 Nov, 17:34)*

> ok i think the classic view is still better, but i like new color scheme more. anyway i want to add timetable next, for it i need to grab all classes data from sis
> *(29 Nov, 18:48)*

> yes, put the dark colours on the classic layout
> *(29 Nov, 18:57)*

### Problem found

- Claude Code's first answer, a "paper and ink" v2 with cream paper, serif headings and a vermilion accent, only changed colours, fonts and borders. The owner spotted that at once. Claude Code agreed that it had been a re-skin and not a rebuild.
- Because two attempts had missed, Claude Code asked two questions before building again. The owner picked "one workspace" and "dark and modern".

### What changed

| Attempt | What it was | Result |
|---|---|---|
| v2 "paper and ink" | New palette and fonts on the same layout | Rejected: "you just changed the pallete" |
| Workspace | A full rebuild: no sidebar, a top bar with search, the 4-year plan filling the screen, a lime accent on near-black | The owner judged the classic layout easier, but liked the colours |
| **Final** | The classic layout with the workspace's dark colours | Kept |

The final version: a near-black background with a lime accent. Lime means "you can take it", cyan
"in your plan" and amber "locked". Course codes are in a monospace font, and the dark theme is a
separate file (`theme-dark.css`), so the layout code did not change. The workspace stayed available
as a second page for a day and was then taken out of the menu, so the site has one interface.

### Checks

Every page was checked at desktop, laptop and phone sizes: no errors and nothing running off the
screen. All tests passed.

### The owner's decision

> yes, put the dark colours on the classic layout
> *(29 Nov, 18:57)*

### 中文摘要

- **反馈来源：** 其他国际学生试用后，作者转达：不喜欢白色、靛蓝色的配色和整体观感。
- **发现的问题：** Claude Code 的第一个 v2 只换了配色，被作者指出；Claude Code 承认这只是换皮，于是先提问再重做。
- **修改：** 尝试了完全重做的一屏式"工作台"；最终保留经典布局，换成工作台的深色配色（黑底、青柠绿强调色、等宽课程代码）。
- **作者的决定：** "把深色配色放到经典布局上"。

---

## Round 6: a public repository and an honest README · 第六轮：公开仓库与如实的 README

**Date:** 29 November 2026 · **Commits:** [`5d3514e`](https://github.com/rrr090/cuhksz-course-explorer/commit/5d3514e) "Keep the library guides' own text out of the repository; README for the public repo", [`ba2cb03`](https://github.com/rrr090/cuhksz-course-explorer/commit/ba2cb03) "schemes fetch", [`eb6624a`](https://github.com/rrr090/cuhksz-course-explorer/commit/eb6624a) "Bilingual README for the competition, with screenshots"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> lets plan what else can be created in this project in order to be total overkill for the AI  VIBECODING competition
> *(29 Nov, 19:32)*

> i think we can use the main repo to show project without confidential data like courses while using deploy for the website
> *(29 Nov, 19:40)*

> main repo public, but first we need to make cleanup and then push newest version to both repos
> *(29 Nov, 19:45)*

> does the course explorer contains all scrapers?
> *(29 Nov, 19:58)*

> do the readme with the following of the rules, also add some screenshots to better show
> *(29 Nov, 21:33)*

> change readme to say that project started on nov 29 [personal planner is different project, so its ok]
> *(29 Nov, 21:51)*

### Problem found

- Claude Code's plan pointed out that the brief scores real users, changes after testing and honest human–AI work, not technical size.
- Before going public, Claude Code checked every commit. No SIS data, Blackboard data or keys had ever been committed, but `data/libguides.json` held descriptions copied word for word from 51 library guide pages, and the rules forbid using others' text without permission.
- The registry PDFs behind the study schemes had no download script.
- On the start date, Claude Code disagreed with the owner: the repository's first commits are dated 28 Nov, and a README saying "29 Nov" next to them could look like hiding earlier work, which the rules forbid.

### What changed

- The library text moved to a git-ignored local file. The public repo keeps only guide titles, links and book titles, and course pages link to the guide instead of quoting it. The history was cleaned so the text does not appear in old commits either.
- The main repository was made public. The deploy repository with the data stays private.
- A `schemes fetch` command downloads the 40 registry PDFs.
- A bilingual README following the competition rules, with the attribution first and 10 screenshots taken from data without personal details, with SIS text blurred. It gives the start date as **28 November 2026**, the day the repository was created.

### Checks

No keys, SIS or Blackboard data, real emails or student numbers in anything committed; the course
similarity results came out identical without the library text. Tests passed (74 JS, 72 Python).

### The owner's decision

The owner accepted 28 November as the start date and approved publishing:

> ready to commit
> *(29 Nov, 21:56)*

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** 仓库里有从 51 个图书馆课程指南页面逐字复制的介绍；注册处 PDF 没有下载脚本；作者想写"11 月 29 日开始"，但 Claude Code 指出仓库第一次提交是 28 日，这样写可能被视为隐瞒。
- **修改：** 删除复制的文字（包括历史记录），只保留标题和链接；主仓库公开、部署仓库保持私有；新增 `schemes fetch`；按比赛规则写了中英文 README 和截图，开始日期写 2026 年 11 月 28 日。
- **作者的决定：** 同意 28 日为开始日期并发布。

---

## Round 7: bugs and clutter found while testing · 第七轮：测试中发现的问题

**Date:** 29 November 2026 · **Commits:** [`bfb0e25`](https://github.com/rrr090/cuhksz-course-explorer/commit/bfb0e25) "Advisor: take the major chosen in My plan; phone: wrap suggestion card headers", [`b370c30`](https://github.com/rrr090/cuhksz-course-explorer/commit/b370c30) "Plan slot picker instead of long dropdowns; competition attribution and About page", [`832b880`](https://github.com/rrr090/cuhksz-course-explorer/commit/832b880) "AI collaboration log, round 1"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> what next should be done according to the competition plan
> *(29 Nov, 22:06)*

> fix the dropbox showing all possible courses making it too cluttered, add atributtion, draft feedback round 1 for the simplify ui with screenshots of old and new version
> *(29 Nov, 22:13)*

### Problem found

- **Advisor:** after a major was picked in My plan, the Advisor still said no programme had been chosen. Claude Code found this while taking the README screenshots.
- **Phone:** the Advisor's suggestion cards ran off the right edge of the screen.
- **Elective slots:** each slot opened a plain dropdown of every course that fits, up to 74 for the AI major. In 22 of the 40 majors some slot listed more than 30 courses.
- **Attribution:** the rules want the official attribution on the site itself, not only in the README.

### What changed

- The Advisor now reads the major, term and finished courses from My plan; card headers wrap on small screens.
- Each elective slot opens a short picker: the 6 best fits first (prerequisites met by that term, then courses that usually run that term, catch-all courses last), plus a search box for the rest. Courses you cannot take yet say "Needs first: …".
- The official attribution, in both languages, on Home, the sign-in page and a new About page.
- The first round of this log, with before/after screenshots.

### Checks

All tests passed (74 JS, 72 Python); the picker was checked on desktop and phone.

### The owner's decision

The owner had these pushed to the public repository only, leaving the live site unchanged for now:

> only to the open repo
> *(29 Nov, 22:54)*

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** 选课建议读不到"我的规划"里选好的专业；手机上推荐卡片超出屏幕；选修位置的下拉框最多列出 74 门课；网站上没有大赛署名。
- **修改：** 选课建议从规划读取专业；卡片标题换行；选修位置改为简短的选课框（先显示 6 门最合适的课）；在首页、登录页和新的"关于"页加入署名；写了本记录的第一轮。
- **作者的决定：** 只推送到公开仓库。

---

## Round 8: a public welcome page · 第八轮：公开欢迎页

**Date:** 30 November 2026 · **Commit:** [`f61d874`](https://github.com/rrr090/cuhksz-course-explorer/commit/f61d874) "Public welcome page, link preview card, demo GIF, one interface"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> besides the things which were already mentioned, what else can be done in order to make the project look more professional so we would win instantly
> *(30 Nov, 19:50)*

> 1,3, gif, 4, 10
> *(30 Nov, 19:54)*

### Problem found

Claude Code answered that no project wins instantly, and that visible evidence of real users
matters more than features. It then listed concrete gaps. The biggest one: the whole site sat
behind the campus-email login, so a judge opening the link saw only a sign-in form.

### What changed

- **Welcome page** for signed-out visitors: what the site does, the four questions the brief requires, three steps with screenshots, a "Your data" section and the attribution.
- **Share card:** link-preview tags, a 1200×630 image and a 300×300 thumbnail, because WeChat usually picks the first large image on a page.
- **Demo GIF** in the README (27 seconds, captions in both languages).
- **README:** a four-question summary at the top.
- **One interface:** the workspace link was taken out of the menu.

### Checks

The welcome page was checked in both languages and on a phone; tests passed (18 web, 74 JS).

### The owner's decision

The owner picked items 1, 3, 4 and 10 from Claude Code's list, plus the GIF ("1,3, gif, 4, 10").

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** 整个网站都在登录页后面，评委打开链接只能看到登录表单。
- **修改：** 新增登录前可见的欢迎页、分享预览卡片（含微信缩略图）、演示 GIF 和 README 顶部的四个问题。
- **作者的决定：** 从建议清单中选了第 1、3、4、10 项和 GIF。

---

## Round 9: summer sessions and the English exemption · 第九轮：暑期学期与英语免修

**Date:** 30 November 2026 · **Commit:** [`c3c3f15`](https://github.com/rrr090/cuhksz-course-explorer/commit/c3c3f15) "Planner: optional summer sessions, English exemption, new course picker"

### Feedback

**From other international students** who tried the site, passed on by the owner: the planner had
no way to add summer sessions; students exempted from English were told they still needed ENG1001
first; and adding a course opened the browser's long list of every course, which looked old.

### Key prompts (the owner)

> we need to add optional summer sessions possibility (its max free 6 units for all 4 years), also people can exempt english so you need to fix the problem which says 'you need first eng1001 etc', also when adding course in the course plan browser previews whole droplist with all courses which looks too old
> *(30 Nov, 21:01)*

> so you can exempt eng1001 or eng1002 or both, they will not count as completed units so you still will need to fill them up with free electives, change the bug which shows incomplete uni languge course so free credits will transfer to the free electives
> *(30 Nov, 21:35)*

### Problem found

- The plan had only Term 1 and Term 2 columns.
- Claude Code's first version of the exemption allowed more courses than the real rule. The owner corrected it: only ENG1001 and/or ENG1002 can be exempted, they give no units, and the same units must be taken as free electives.
- With an exemption, the University Core language requirement still showed as incomplete.
- While fixing it, Claude Code found a second bug: changing the exemption from ENG1001 to ENG1002 left ENG1001 out of the plan.

### What changed

| Part | Before | After |
|---|---|---|
| Summer | Not possible | Optional summer columns after Years 1–3; the 6 free units are counted across all summers, and going over is listed as something to fix |
| English exemption | Not possible; ENG2001 asked for ENG1001 | ENG1001, ENG1002 or both count as passed for prerequisites and University Core; free electives needed go from 12 to 15 or 18 |
| Changing the exemption | The course disappeared | The course goes back into its usual term |
| "+ Add course" | The browser's long list | A short picker with the best fits and a search box; in summer it suggests courses that ran in a past summer |

### Checks

All 78 JS tests passed, including 4 new ones; checked on desktop and phone, in English and 中文.

### The owner's decision

The owner gave the exact exemption rule (21:35 above), then asked for the work to be published:

> push both sessions in the repos
> *(30 Nov, 21:51)*

### 中文摘要

- **反馈来源：** 其他国际学生试用后，作者转达：规划里不能加暑期学期；英语免修的同学仍被提示"需要先修 ENG1001"；添加课程时弹出浏览器的长列表，显得很旧。
- **发现的问题：** Claude Code 第一版的免修规则比实际宽，作者纠正为只能免修 ENG1001 和/或 ENG1002，学分改由自由选修补足；切换免修课程时课程会从规划中消失。
- **修改：** 可选的暑期学期（全程最多 6 个免费学分）；英语免修计为已修、学分转到自由选修（12 → 15 或 18）；"添加课程"改为简短的选课框。
- **作者的决定：** 给出准确的免修规则，并要求发布。

---

## Round 10: insights from the whole catalogue · 第十轮：全局洞察

**Date:** 30 November 2026 · **Commit:** [`09e060a`](https://github.com/rrr090/cuhksz-course-explorer/commit/09e060a) "Insights page, smart search, term load meter"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> so i have the all of the raw courses data, what rag can i create out of it?
> *(30 Nov, 19:21)*

> going back to the "RAG" implementation // i just want to do something with all of the raw data i have, what can i do
> *(30 Nov, 19:51)*

> i like 1 3 5 7, maybe we can integrate this into the main website i made for the competition
> *(30 Nov, 19:57)*

> what other insights can be done
> *(30 Nov, 21:35)*

> 2
> *(30 Nov, 21:43)*

### Problem found

Claude Code computed what the 1,733 SIS courses contain before suggesting features. Examples:
- **Gateway courses:** MAT1001 leads to 206 later courses, STA2001 to 113.
- **Broken references:** 63 courses require STA2003, which has no catalogue entry, so nobody can take it.
- **Workload data problem:** many outlines give hours for the whole term in the "hours per week" field (PE says 12 hours, which is 1 hour a week).

### What changed

- **Insights page** with three tabs: a prerequisite map for any course, an assessment and workload atlas by school, and topic overlap between courses.
- **"Across the catalogue"** section on each course page.
- **Smart search:** DeepSeek rewrites a query into English and Chinese keywords, then the normal search ranks the courses (60 searches per person a day).
- **Term load meter** in My plan (the owner's pick "2"): each term shows its contact hours and final exams, with a "Heavy term" tag at 22+ hours a week or 5+ finals. The limits come from the catalogue, where an average 5-course term has about 16 hours and 3 finals. Hours that were really term totals were converted (105 of 1,007 courses).

### Checks

All 99 Python tests and the JS tests passed. Smart search could not be tried against the real
DeepSeek model locally, because the key is only on the server.

### The owner's decision

The owner chose features 1, 3, 5 and 7 from the list, asked for them inside the competition site
instead of a separate tool, and later added the term load meter ("2").

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** 从 1,733 门课的数据中发现关键先修课（如 MAT1001 通向 206 门课）、63 门课要求一门目录里不存在的 STA2003，以及很多大纲把整学期学时写在"每周学时"里。
- **修改：** 新增"全局洞察"页面（先修关系图、考核与工作量、主题重叠）、课程页的"全目录视角"、智能搜索，以及"我的规划"里的学期负担提示。
- **作者的决定：** 选了第 1、3、5、7 项并要求放进比赛网站，后来又加了第 2 项（学期负担）。

---

## Round 11: a test login for judges · 第十一轮：评委测试账号

**Date:** 30 November 2026 · **Commit:** [`7267f2a`](https://github.com/rrr090/cuhksz-course-explorer/commit/7267f2a) "Test login for judges and testers, without email"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> add testing login which will go through without mails [maybe it will have like email 000000000@... and some static 6nums intead of email
> *(30 Nov, 21:59)*

### Problem found

Sign-in needs a campus email, so judges and testers without one could not get in.

### What changed

- A shared test address with a fixed 6-digit code. No email is sent.
- The code lives only in a git-ignored local settings file and in the private deploy bundle, never in the public repository.
- Each tester (by IP address) gets their own daily AI advisor limit, so one person cannot use it up for the others.

### Checks

The whole flow was tried in a browser on a local server with the login on: it reached Home and the
course list loaded.

### The owner's decision

> push it
> *(30 Nov, 22:05)*

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **修改：** 新增不发邮件的测试账号（固定的 6 位验证码只保存在本地和私有部署仓库，不在公开仓库中）；每位测试者有自己的每日 AI 次数。
- **作者的决定：** 发布（"push it"）。

---

## Round 12: keep the site awake · 第十二轮：让网站保持在线

**Date:** 1 December 2026 · **Commit:** none (the job runs in the owner's cron-job.org account)

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> currently project is hosted on render and dies every 15 mins, you mentioned some cron which would trigger it so it will be always live, what are the downcomes of it
> *(1 Dec, 20:54)*

> make it
> *(1 Dec, 20:57)*

### Problem found

Render's free plan puts the site to sleep after 15 minutes without visitors, and the next visitor
waits 30–60 seconds. Claude Code listed the downsides of a keep-alive ping first. The main one: one
always-on service uses about 744 of Render's 750 free hours a month, so a second free service on
the same account would run out.

### What changed

A cron-job.org job requests `/api/health` every 10 minutes, emails the owner after 2 failures in a
row, and gives up after 30 seconds. The owner signed in to cron-job.org; Claude Code created the job
in the browser.

### Checks

The site was asleep during the test: it woke in 19 seconds and returned 200, inside the 30-second
limit.

### The owner's decision

The owner approved the job ("make it"). It later stopped keeping the site awake, and Round 15
replaced it.

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** Render 免费服务 15 分钟无人访问就会休眠，下一位访问者要等 30–60 秒。
- **修改：** 在 cron-job.org 设置每 10 分钟访问一次健康检查接口，连续失败两次会发邮件提醒。
- **作者的决定：** 同意设置；后来这个任务失效，在第十五轮被替换。

---

## Round 13: a rejected navigation demo and a flat My plan · 第十三轮：被否决的导航方案与扁平的我的规划

**Date:** 2 December 2026 · **Commit:** [`2182717`](https://github.com/rrr090/cuhksz-course-explorer/commit/2182717) "My plan on one flat screen; mark AI-generated course data"

### Feedback

**From the owner's own testing and ideas.** No other users were involved in this round.

### Key prompts (the owner)

> make ui of the cuhksz course explorer even better, it looks nice, but still too hard to navigate, maybe we can simplify. first of all think about how can it be simplified, then try to do demo of it
> *(2 Dec, 16:32)*

> no it sucks, you broke everything. try working more with the my plan, i dont like that some controls on top open new controls which open new etc, try something new. and reverse old version
> *(2 Dec, 16:46)*

> where did you take the "prepare by" info? is it autogenerated?
> *(2 Dec, 17:45)*

> add asteriks on data which is generated by ai, overall ui is better, push it
> *(2 Dec, 17:51)*

### Problem found

- Claude Code's demo cut the sidebar from 9 items to 3 "places" by merging pages. The owner rejected it: it moved too much at once.
- The owner's real complaint was My plan: a summary button opened a row of settings, a ··· menu opened more actions, and a side panel opened a "which term?" menu.
- Asked where "Prepare by" came from, Claude Code answered plainly: it was written by AI during the earlier personal-planner work, from library guides and general knowledge, and not from SIS. The same was true for topics, intensity, helpful background and similar courses.

### What changed

| Part | Before | After |
|---|---|---|
| Navigation demo | "3 places" on a branch | Undone completely; the branch was deleted |
| My plan settings | A summary button that opened 6 settings | One row always visible: major, stream, next term, English exemption, summer switch |
| My plan actions | A ··· menu | Plain buttons: Fill recommended plan, Add University Core, Export, Import, Clear |
| Adding a course | Side panel → tab → "which term?" menu | A search box inside each term |
| Progress | A strip that opened details | A right panel that is always open |
| AI-written data | Shown like official data | A small orange * with a footnote on course pages and in Compare; Compare prefers the SIS description when there is one |

### Checks

All tests passed (79 JS, 110 Python).

### The owner's decision

> add asteriks on data which is generated by ai, overall ui is better, push it
> *(2 Dec, 17:51)*

### 中文摘要

- **反馈来源：** 作者自己的测试与想法。
- **发现的问题：** Claude Code 的"三个区域"导航方案改动太大，被作者否决；作者真正不满的是"我的规划"里一层套一层的控件；"准备建议"等内容其实是 AI 生成的，不是来自 SIS。
- **修改：** 撤销导航方案；"我的规划"改为一屏：设置一行全部可见、操作改为普通按钮、每个学期内直接搜索添加、右侧进度面板常开；所有 AI 生成的内容加上星号和说明。
- **作者的决定：** "整体界面更好了"，同意发布。

---

## Round 14: a class timetable · 第十四轮：课表

**Date:** 2 December 2026 · **Commits:** [`8d542e5`](https://github.com/rrr090/cuhksz-course-explorer/commit/8d542e5) "Fix the SIS class-search crawler", [`6c8c016`](https://github.com/rrr090/cuhksz-course-explorer/commit/6c8c016) "Timetable page on 2025-26 Term 2 test data"

### Feedback

**From other international students** who tried the site, passed on by the owner: they wanted to
plan a weekly class timetable without clashes, not only which courses to take.

### Key prompts (the owner)

> i want to add class timetable navigator to the cuhksz-course-explorer project, but i need to fetch all of the courses data from the sis, current fetcher doesnt work correctly, it bugs on the main course selection page, think about how can we fix it
> *(2 Dec, 16:34)*

> i only need time for the timetable
> *(2 Dec, 17:58)*

> i think thats because it unticks "show open classes only"
> *(2 Dec, 18:34)*

> make it less than 5
> *(2 Dec, 18:37)*

> yeah looks like they closed the application portal for undergrads and it shows only data for grads
> *(2 Dec, 18:47)*

> i parsed all data for 25-26 term 2, now add page where users can plan their timetable using this data, make sure that users will see that data is for 25-26 year and not true - only for tests
> *(2 Dec, 19:58)*

### Problem found

- **Stuck crawler:** SIS Class Search needs at least 2 search criteria. The crawler unticked "Show open classes only", which counts as one, so only the subject was left and SIS refused the search.
- **Wrong times:** on the real page, section numbers skip (0–3, 6–18, …) while the time cells count 0–27, so most sections got another section's time. The mock SIS numbered both the same way, which is why the tests had missed it.
- **Only postgraduate courses:** with "course number ≥ 0" as the second criterion, all 344 courses returned were postgraduate. The owner suspected the checkbox; Claude Code explained why the checkbox could only add classes and guessed SIS compares course numbers as text. The owner chose "less than 5" as the fix.
- Then SIS stopped showing undergraduate classes at all, because the application portal had closed.

### What changed

- The crawler sends two valid criteria, reads each section's times from its own meeting rows, and recognises SIS's "no results" message.
- The owner crawled last year's term instead: **2025-26 Term 2, 496 courses and 2,014 sections**.
- **Timetable page:** search to add courses, "Add next term from My plan", a section choice for each lecture and tutorial, a week grid with clash warnings, other sections shown as dashed boxes, and "Arrange without clashes".
- **Test data said clearly, in four places and both languages:** a banner, a label next to the title, a "TEST DATA" stamp on the grid and a line under it.
- No instructor names or enrolment numbers are shown.

### Checks

113 Python and 84 JS tests passed, with tests pinned to real-page times (for example class 4243 =
Monday 13:30–15:20). The page was checked in headless Edge on desktop, phone and in Chinese.

### The owner's decision

The owner tried the local demo, then:

> push to main
> *(2 Dec, 21:04)*

> push to live too
> *(2 Dec, 21:07)*

### 中文摘要

- **反馈来源：** 其他国际学生试用后，作者转达：希望能排出不冲突的每周课表，而不只是选哪些课。
- **发现的问题：** 爬虫只剩一个搜索条件被 SIS 拒绝；真实页面上班级编号会跳号，导致大多数班级的时间错位（模拟页面没有跳号，所以测试没发现）；"课程编号 ≥ 0"只返回研究生课程，作者决定改为"小于 5"；随后 SIS 关闭了本科生的课表。
- **修改：** 修好爬虫；作者爬取了 2025-26 第二学期（496 门课、2,014 个班）；新增课表页面（搜索、按规划添加、选班、周视图、冲突提示、自动排课），并在四处用中英文说明这是测试数据。
- **作者的决定：** 看过演示后发布到主仓库和线上网站。

---

## Round 15: feedback from other students: navigation, filters, keep-alive · 第十五轮：其他同学的反馈：导航、筛选、保活

**Date:** 6 December 2026 · **Commit:** [`2f14617`](https://github.com/rrr090/cuhksz-course-explorer/commit/2f14617) "Act on testers' feedback: grouped navigation, simpler Filters, self keep-alive"

### Feedback

**From two groups of testers**, passed on by the owner: the first group found the navigation too
hard, the second found the course filters menu cluttered. The owner also reported that the
keep-alive job from Round 12 had failed.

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

- **反馈来源：** 两组测试者（由作者转达）。第一组测试者觉得"导航太难用"，另一组觉得课程（筛选）菜单"有点乱"；另外，保活定时任务失败了。作者选择"给侧边栏分组"，并让 Claude Code 自己修好保活任务（"you fix the cron job"）。
- **发现的问题：** 侧边栏 7 个页面排成一列，没有分组，手机底部栏挤着 7 个标签；筛选弹窗里有 5 个宽度不一的下拉框和 2 个复选框，排序也混在里面；在手机上筛选弹窗完全打不开；网站已经休眠（第一次请求 23.4 秒）。
- **修改：** 侧边栏分成 **规划**、**浏览**、**帮助** 三组；手机底部栏改为 4 个标签加 **更多**；筛选面板改用点选按钮，加了 **重置** 和 **查看 N 门课程**，排序移到列表上方；手机上的筛选从底部弹出；服务器每 10 分钟请求一次自己的健康检查接口，自己保持在线。README 和欢迎页也补充了这些反馈。
- **作者的决定：** 选择了导航方案并指明要整理的界面；随后同意发布（"Push"）。新版本 15:55 上线；之后 21 分钟内不访问网站（超过 Render 免费服务的 15 分钟休眠时间），再次请求只用了 **0.98 秒**（当天早上休眠时为 23.4 秒），说明网站一直保持在线。
