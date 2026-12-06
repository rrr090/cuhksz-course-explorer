> **2026 AI Vibe Coding 大赛**
> 主办单位｜香港中文大学（深圳）人文社科学院跨文化交流学科部
>
> **2026 AI Vibe Coding Competition**
> Presented by the Division of Intercultural Communication
> School of Humanities and Social Science
> The Chinese University of Hong Kong, Shenzhen

# CUHK-SZ Course Explorer · 选课助手

**[English](#english) · [中文](#中文)**

**Live site:** https://cuhksz-course-explorer.onrender.com (a public welcome page; the app itself needs a campus email login)
**Category:** Campus Life (course planning), with Language and Intercultural Communication (English / 中文 interface)

This is a student project, not an official CUHK-Shenzhen service. 本项目为学生个人作品，并非香港中文大学（深圳）官方服务。

![31-second demo: fill a plan, filter and search courses, ask the advisor, switch to Chinese](docs/screenshots/demo.gif)

*The demo above: pick a major and fill the recommended plan, filter and search the courses, ask the advisor for next term, switch the interface to 中文. (SIS description text is blurred.)*

### At a glance · 一览

| | English | 中文 |
|---|---|---|
| **Who is it for?** | CUHK-Shenzhen undergraduates, especially first-year and international students planning four years from a study-scheme PDF. | 港中深本科生，尤其是需要对着修读方案 PDF 规划四年的新生和国际学生。 |
| **What problem does it solve?** | The study scheme is a PDF, prerequisites are in SIS, and nothing checks a plan, so mistakes show up only in course selection. | 修读方案是 PDF，先修要求在 SIS 里，也没有工具检查规划，错误往往到选课时才暴露。 |
| **How is it used?** | Sign in with a campus email, pick a major, press *Fill recommended plan*, adjust it, try next term's week in *Timetable*, then ask the *Advisor* what to take. | 用校园邮箱登录，选择专业，点 *填入推荐规划* 并调整，在 *课表* 里试排下学期的一周，再让 *选课建议* 推荐课程。 |
| **What changed after feedback?** | Official SIS prerequisites instead of guesses, fewer controls on each page, and a short course picker instead of long dropdowns. After other students' feedback: a calmer dark design, summer sessions and English exemption, a timetable, grouped navigation and a simpler Filters panel. Details: [User feedback and improvements](#user-feedback-and-improvements). | 先修要求改用 SIS 官方数据；每页控件更少；长下拉菜单换成简短的选课框。根据其他同学的反馈：更沉稳的深色设计、暑期学期和英语免修、课表、导航分组、更简洁的筛选面板。详见 [用户反馈与改进](#用户反馈与改进)。 |

---

<a id="english"></a>

## English

### Who it is for

Undergraduate students at CUHK-Shenzhen, especially:

- **first-year students** who have to plan four years from a study-scheme PDF they find hard to read;
- **international students** who struggle with the Chinese-only parts of campus systems and with
  terms like "School Package", "University Core" or "GE Area A";
- anyone asking **"what should I take next term?"** before course selection.

### The problem

The information needed to plan a degree is spread over several places that do not talk to each other:

- the **study scheme** is a PDF on the registry site (one per major, stream and intake year);
- **prerequisites** and course descriptions are in SIS, which only works on the campus network;
- nothing checks a plan: you only find out in course selection that you are missing a
  prerequisite, or that a required course runs in the other term.

Students end up keeping their plan in a spreadsheet and checking rules by hand.

### What it does

| | |
|---|---|
| **Courses** | Search all 1,733 SIS courses (1,658 undergraduate) by code, title or topic, or describe what you want in any language (*smart search*), and narrow the list with the Filters panel. Each course page shows the SIS record, the official prerequisites, corequisites and exclusions, when it usually runs, and a link to the library course guide. |
| **My plan** | An 8-term board (12 for Clinical Medicine). Pick your major and press *Fill recommended plan*. It checks the study scheme (all 40 schemes on the registry site, with streams, concentrations and double majors), University Core, prerequisite order, exclusions and units per term, and says in plain words what is missing. Optional summer sessions, the ENG1001 / ENG1002 exemption, and a load meter that marks a heavy term (contact hours and final exams). |
| **Advisor** | Suggests next term's courses, either from a short form or in a chat. Required courses due this term come first, then the ones that unlock the most later courses, then electives matching your interests (type them in any language). Every suggestion meets the official SIS prerequisites. |
| **Timetable** | Bring in next term's courses from My plan, pick a section for each lecture and tutorial, see the week, and let *Arrange without clashes* fix overlaps. It uses 2025-26 Term 2 classes as clearly marked test data (see Known gaps). |
| **Compare / Saved** | Up to 4 courses side by side; a heart keeps a course for later. |
| **Insights** | The whole catalogue at once: what each course unlocks (a prerequisite map), how courses are assessed and how heavy they are by school, and which courses teach the same topics. |
| **English / 中文** | The whole interface switches language with one click. Course titles show both names where SIS has them. |
| **Phone** | A phone layout with a bottom tab bar: Courses, My plan, Timetable, Advisor, and More for the other pages. |
| **Welcome page** | A public page before sign-in: who the site is for, the problem, how it works (with screenshots), what happens to your data, and the competition attribution. Shared links show a preview card. |

| My plan | Advisor |
|---|---|
| ![Plan board with year and term columns](docs/screenshots/plan.png) | ![Advisor suggestions with reasons](docs/screenshots/advisor.png) |
| **Courses** | **Course page** |
| ![Course search cards](docs/screenshots/courses.png) | ![Course page with prerequisites and facts](docs/screenshots/course.png) |
| **中文界面** | **Home** |
| ![The plan in Chinese](docs/screenshots/plan-zh.png) | ![Home: progress to graduation and next term](docs/screenshots/home.png) |
| **Timetable** | **Insights** |
| ![Week grid with next term's courses from the plan](docs/screenshots/timetable.png) | ![Prerequisite map: what MAT1001 unlocks](docs/screenshots/insights.png) |
| **Welcome page (public, before sign-in)** | |
| ![Public welcome page with the four questions](docs/screenshots/welcome.png) | |

| Sign in | Phone: home | Phone: advisor |
|---|---|---|
| ![Sign-in page](docs/screenshots/login.png) | <img src="docs/screenshots/phone-home.png" alt="Phone home" width="260"> | <img src="docs/screenshots/phone-advisor.png" alt="Phone advisor" width="260"> |

*The screenshots use a plan filled with the official recommended pattern, not a real student's
record. Course descriptions copied from SIS are blurred, because SIS text is not published in this repository.*

### How to use it

1. Open the site. The welcome page explains what it does; press **Sign in** and enter your `@link.cuhk.edu.cn` email. A 6-digit code is sent to that address.
2. Go to **My plan**, choose your major (and stream, if you have one), and press **Fill recommended plan**.
3. Set **Next term**, so that earlier terms count as done. Move courses by dragging them, or type in a term's **Add a course…** box.
4. Read **To fix** on the right: *No problems with order or units*, or a list of what is wrong (a missing prerequisite, too many units, an unfilled elective).
5. Open **Timetable** and press **Add next term from My plan** to see the week; change sections or press **Arrange without clashes**.
6. Open **Advisor**, type what you are interested in if you like, and press **Suggest courses**, or switch to **Chat** and ask a question. *Add to planner* puts the picks into next term.
7. Before you enrol, check SIS: it is the authority.

Your plan is saved only in your browser. Nothing about your plan is sent to or stored on the server.

### How it was built: AI tools and human work

**AI tools and platforms**

| Tool | Used for |
|---|---|
| **Claude Code** (Anthropic's AI coding agent, Claude Opus models) | Writing all of the code, the crawlers and parsers, the tests, the study-scheme conversions and this README, from natural-language instructions |
| **DeepSeek API** (`deepseek-flash`) | Inside the app: reviews the advisor's picks, holds the advisor chat and turns smart-search questions into keywords (optional; the advisor and normal search work without it) |
| GitHub | Code hosting (this public repository; the deployed version, which contains SIS data, is in a separate private repository) |
| Render | Hosting the website |
| Brevo | Sending the login-code emails |
| Playwright with Microsoft Edge | Automated browser checks and these screenshots, run by Claude Code |

**What the owner did** (a first-year AI student; no code was written by hand):

- chose the problem and the users, and described each feature in plain language;
- logged in to SIS on the campus VPN and ran the crawlers there (the AI cannot reach SIS);
- tested every version and reported what was wrong or confusing;
- made the design decisions, for example: rejected a "paper and ink" theme; tried a one-screen
  "workspace" redesign, judged the classic layout easier to use but kept the new dark colours;
  asked for fewer controls on each page; asked for official SIS prerequisites instead of guessed ones;
- decided what may be published: no SIS data, no Blackboard material and no copied library text in this repository.

**Project start.** The project was started on 28 November 2026, when this repository was
created. The full history is in this repository's commits.

**AI collaboration log:** [AI_COLLABORATION_LOG.md](AI_COLLABORATION_LOG.md): the owner's prompts word for word, the problem, the change and the owner's decision for each round, with before/after screenshots. All 15 rounds, from 28 November to 6 December 2026, each saying whose feedback it was based on.

### User feedback and improvements

**From the owner's own testing** (the owner is a target user: a first-year international student):

| What was wrong | What changed |
|---|---|
| Prerequisites were guessed from course titles and could be wrong | The SIS catalogue is now crawled and its enrolment rules parsed, so the planner checks the official rules |
| The advisor showed "no programme chosen yet" after a major was picked in My plan | The advisor now takes the major, term and finished courses from the plan when it opens |
| On a phone the advisor's suggestion cards ran off the right edge | The card headers now wrap on small screens |
| The elective slots in My plan opened a dropdown of every possible course (up to 74), which looked cluttered | Each slot now opens a short picker: the 6 best fits first (prerequisites met, runs that term), a search box for the rest |
| On a phone the Filters panel did not open at all: the sideways-scrolling filter row cut it off | On a phone the Filters panel now opens as a sheet from the bottom of the screen |
| The free host put the site to sleep when the outside keep-alive ping failed, so the first visit took about 20 seconds | The server now keeps itself awake by requesting its own health check every 10 minutes, with no outside service |

**From other students** (names are not given; each round is in the [AI collaboration log](AI_COLLABORATION_LOG.md)):

| Users | Feedback | What we changed |
|---|---|---|
| International students (28 Nov) | The interface looked too complicated and cluttered | Left sidebar, a Home dashboard, course cards with a full course page, a colour for each subject and a hover preview |
| International students (29 Nov) | Pages had too many buttons and options | Fewer controls per page; the plan setup folds into one summary line (`060d8fb`) |
| International students (29 Nov) | They did not like the colour palette and overall look of the white interface | Two rebuilds were tried; the classic layout was kept with new dark colours, and the extra workspace view was later taken out, so there is one interface |
| International students (30 Nov) | No summer sessions; students exempted from English were told they still needed ENG1001; "+ Add course" opened a long, old-looking list | Optional summer sessions (6 free units over the whole degree); an ENG1001 / ENG1002 exemption counts as passed and moves its units to free electives; a short course picker |
| International students (2 Dec) | They wanted to plan a weekly timetable without clashes | A Timetable page with clash warnings and "Arrange without clashes", on 2025-26 Term 2 test data that is clearly marked |
| Testers, group 1 (6 Dec) | Navigation was too hard | The sidebar is split into three labelled groups: *Plan* (My plan, Timetable), *Explore* (Courses, Saved, Insights) and *Help* (Advisor, Home). On a phone the bottom bar has 4 tabs (Courses, My plan, Timetable, Advisor) and a *More* sheet for the rest, instead of 7 squeezed tabs |
| Testers, group 2 (6 Dec) | The course filters menu was too cluttered | The Filters panel now has labelled groups with tap-to-pick buttons for level, "show only" and undergraduate / postgraduate, a *Reset* link and a *Show N courses* button. Sorting moved out of the panel to the top of the course list |

### Data and privacy

| Folder | What | In git? |
|---|---|---|
| `data/sis/<date>/` | SIS catalogue crawl and parsed requirements | no (university-internal) |
| `data/schemes/*.json` | 40 study schemes in a generic format (`docs/scheme-format.md`), converted from the registry PDFs | yes (public documents) |
| `data/scheme.json` | the hand-built AI scheme | yes |
| `data/profiles/*.json` | course profiles for the AI major (topics, intensity, preparation), written from the library guides, scheme titles and general subject knowledge | yes |
| `data/libguides.json` | links to the library's course guides and their recommended books (the guides' own text stays in the git-ignored `data/cache/`) | yes |
| `raw/` | crawl pages, PDFs | no |
| `materials/`, `data/bb/` | the owner's own Blackboard material | no (never published) |

- No SIS data is in this repository. The website's data is built locally and deployed from a separate private repository.
- The site only lets in `@link.cuhk.edu.cn` addresses. The email is kept in a signed cookie for 30 days and used, in memory only, to limit AI requests per day. There is no user database.
- When the AI chat is used, the messages and the course codes involved are sent to DeepSeek. The email is not.
- No API keys, passwords or tokens are in this repository: settings live in a git-ignored `.env`.
- No university logo is used; the hexagon mark is the project's own.

### Run it locally

    uv sync --extra dev
    uv run cuhksz-courses serve --open          # 127.0.0.1:8000, login off

With login, as on the public site (the code is printed in the terminal):

    uv run cuhksz-courses web

Settings go in a git-ignored `.env` (see `src/cuhksz_courses/web/settings.py`), e.g.
`DEEPSEEK_API_KEY=...` to turn on the AI review and chat.

A fresh clone has no course data (it comes from SIS). To get it, a CUHK-SZ student runs, on the campus VPN:

    uv run --extra sis cuhksz-courses sis crawl
    uv run cuhksz-courses sis parse && uv run cuhksz-courses sis reqs
    uv run cuhksz-courses schemes fetch             # the registry PDFs behind data/schemes/ -> raw/schemes/
    uv run cuhksz-courses schemes check             # validate the scheme files against SIS

Tests: `uv run pytest` and `node --test app/*.test.js`.
Deploy: `uv run cuhksz-courses bundle` writes `deploy/` (Dockerfile, `DEPLOY.md`). It contains SIS data: push it to a **private** repository only.
On Render's free plan the server keeps itself awake: it requests its own `/api/health` every 10 minutes
(Render sets `RENDER_EXTERNAL_URL`; `COURSES_KEEPALIVE=off` turns this off).

### Known gaps

- The **Timetable** page uses last year's 2025-26 Term 2 classes (496 courses, 2,014 sections, crawled
  from the real SIS) as test data, and says so on the page. Next term's undergraduate classes are not in
  SIS yet; the crawl (`sis classes`) will be rerun when course selection opens. Until then the class times
  are only examples, and the advisor cannot know which courses run next term: it warns when the scheme or
  past offerings place a course in the other term.
- The study schemes were converted from the PDFs with the help of an LLM, then checked by `schemes check`
  (codes against SIS, unit totals) and by tests that complete each recommended pattern. Each file's
  `review` list names what could not be expressed. The registry PDF is the authority.

### Licence

No licence: the code may be read, but all rights are reserved.

---

<a id="中文"></a>

## 中文

### 面向谁

香港中文大学（深圳）的本科生，尤其是：

- **大一新生**：需要根据一份不太好读的培养方案（Study Scheme）PDF 规划四年课程；
- **国际学生**：校园系统里有很多只有中文的内容，也不熟悉"School Package""University Core""GE Area A"等说法；
- 每到选课前都在问 **"下学期该选什么？"** 的同学。

### 解决什么问题

规划学业需要的信息分散在几个互不相通的地方：

- **培养方案**是教务处网站上的 PDF（每个专业、方向、入学年份各一份）；
- **先修要求**和课程介绍在 SIS 里，而 SIS 只能在校园网内使用；
- 没有工具帮你检查计划：往往要到选课时才发现缺了先修课，或者必修课只在另一个学期开。

很多同学只能用表格记计划，再手动对照规则。

### 功能

| | |
|---|---|
| **课程** | 按课程代码、名称或主题搜索 SIS 的全部 1,733 门课程（本科 1,658 门），也可以用任何语言描述想找的课（*智能搜索*），并用筛选面板缩小范围。每门课的页面显示 SIS 信息、官方的先修 / 同修 / 互斥要求、通常开课的学期，以及图书馆课程指南的链接。 |
| **我的规划** | 8 个学期的规划板（临床医学为 12 个）。选择专业后点 *填入推荐规划*。系统会检查培养方案（教务处网站上全部 40 份，含方向、细分方向和双主修）、大学通识核心课程、先修顺序、互斥课程和每学期学分，并用简单的话说明还缺什么。还支持可选的暑期学期、ENG1001 / ENG1002 免修，以及标出繁重学期的负担提示（上课学时和期末考试数）。 |
| **选课建议** | 通过简短表单或对话推荐下学期的课程：先排本学期应修的必修课，再排能解锁最多后续课程的课，最后是符合你兴趣的选修课（兴趣可以用任何语言填写）。每条建议都满足 SIS 的官方先修要求。 |
| **课表** | 从"我的规划"导入下学期的课程，为每个讲座和辅导课选班，查看一周课表，*自动排课避免冲突* 会调整时间冲突。使用的是明确标注的 2025-26 第二学期测试数据（见"已知不足"）。 |
| **比较 / 收藏** | 最多 4 门课并排比较；点爱心可以收藏课程。 |
| **全局洞察** | 一次看全整个课程目录：每门课通向哪些后续课程（先修关系图）、各学院课程的考核方式和负担，以及哪些课程内容重叠。 |
| **English / 中文** | 一键切换整个界面的语言。SIS 有中文课名时，同时显示中英文课名。 |
| **手机** | 手机版布局，底部标签栏有课程、我的规划、课表、选课建议，其余页面在"更多"里。 |
| **欢迎页** | 登录前即可打开的公开页面：介绍面向谁、解决什么问题、怎么用（附截图）、数据如何处理，以及大赛署名。分享链接时会显示预览卡片。 |

截图见上方 [English](#english) 部分。截图中的计划是用官方推荐方案填写的，并非真实学生的记录；从 SIS 复制的课程介绍已模糊处理，因为本仓库不公开 SIS 文本。

### 使用方法

1. 打开网站，欢迎页会介绍网站的用途；点 **登录**，输入 `@link.cuhk.edu.cn` 邮箱，系统会向该邮箱发送 6 位验证码。
2. 进入 **我的规划**，选择专业（如有方向也一并选择），点 **填入推荐规划**。
3. 设置 **下学期**，之前的学期会算作已修。可以拖动课程，或在学期里的 **添加课程…** 搜索框中输入。
4. 看右侧的 **需要处理**：显示 *修读顺序和学分都没有问题*，或列出问题（缺少先修课、学分过多、选修课未选等）。
5. 打开 **课表**，点 **从我的规划添加下学期课程**，查看一周课表；可以换班，或点 **自动排课避免冲突**。
6. 打开 **选课建议**，可以填写你的兴趣，然后点 **推荐课程**，也可以切换到 **对话** 直接提问。*加入规划* 会把推荐的课程放进下学期。
7. 正式选课前请以 SIS 为准。

你的计划只保存在你自己的浏览器里，不会发送到服务器，也不会被保存在服务器上。

### 开发方式：AI 工具与人的工作

**使用的 AI 工具和平台**

| 工具 | 用途 |
|---|---|
| **Claude Code**（Anthropic 的 AI 编程助手，Claude Opus 模型） | 根据自然语言指令编写全部代码、爬虫和解析器、测试、培养方案转换以及本 README |
| **DeepSeek API**（`deepseek-flash`） | 在应用内复核选课建议、进行选课对话，并把智能搜索的问题转成关键词（可选；没有它选课建议和普通搜索也能使用） |
| GitHub | 托管代码（本公开仓库；包含 SIS 数据的部署版本放在另一个私有仓库） |
| Render | 托管网站 |
| Brevo | 发送登录验证码邮件 |
| Playwright + Microsoft Edge | 由 Claude Code 运行的自动化浏览器检查和本文截图 |

**作者本人做了什么**（一名人工智能专业大一学生；没有手写代码）：

- 确定要解决的问题和目标用户，用自然语言描述每个功能；
- 在校园 VPN 上登录 SIS 并运行爬虫（AI 无法访问 SIS）；
- 测试每个版本，反馈哪里有错、哪里看不懂；
- 做设计决定，例如：否定了"纸墨"风格的主题；试用了一屏式"工作台"新布局后，认为经典布局更好用，但保留了新的深色配色；要求每页减少按钮；要求使用 SIS 的官方先修要求，而不是推测的要求；
- 决定哪些内容可以公开：本仓库不包含 SIS 数据、Blackboard 资料和复制的图书馆文字。

**项目开始时间。** 本项目于 2026 年 11 月 28 日开始，即本仓库创建的日期。完整的修改历史见本仓库的提交记录。

**AI 协作记录：** 见 [AI_COLLABORATION_LOG.md](AI_COLLABORATION_LOG.md)：每一轮都原文记录作者的指令、发现的问题、所做的修改和作者的决定，并附修改前后的截图。共 15 轮（2026 年 11 月 28 日至 12 月 6 日），每一轮都写明依据的是谁的反馈。

### 用户反馈与改进

**来自作者本人的测试**（作者本身就是目标用户：一名大一国际学生）：

| 问题 | 改进 |
|---|---|
| 先修要求是根据课程名称推测的，可能不准确 | 现在会爬取 SIS 课程目录并解析选课要求，规划器检查的是官方规则 |
| 在"我的规划"中选好专业后，选课建议仍显示"还没有选择专业" | 打开选课建议时，会从规划中读取专业、学期和已修课程 |
| 在手机上，推荐课程卡片超出屏幕右侧 | 小屏幕上卡片标题会自动换行 |
| "我的规划"中的选修位置会打开一个列出所有可选课程（最多 74 门）的下拉框，显得很乱 | 现在每个位置打开一个简短的选课框：先显示最合适的 6 门（已满足先修、该学期开课），其余可以搜索 |
| 在手机上，筛选面板完全打不开：可横向滚动的筛选栏把它遮住了 | 手机上的筛选面板现在从屏幕底部弹出 |
| 外部的保活请求失败后，免费主机让网站进入休眠，第一次打开要等大约 20 秒 | 服务器现在每 10 分钟请求一次自己的健康检查接口，自己保持在线，不再依赖外部服务 |

**来自其他同学**（不公开姓名；每一轮的详情见 [AI 协作记录](AI_COLLABORATION_LOG.md)）：

| 用户 | 反馈 | 改进 |
|---|---|---|
| 国际学生（11 月 28 日） | 界面太复杂、太乱 | 左侧边栏、首页面板、课程卡片和课程详情页、按学科配色、悬停预览 |
| 国际学生（11 月 29 日） | 页面上的按钮和选项太多 | 每页减少控件；规划设置收进一行摘要（`060d8fb`） |
| 国际学生（11 月 29 日） | 不喜欢白色界面的配色和整体观感 | 尝试了两次重做；保留经典布局并换成新的深色配色，之后移除了额外的工作台界面，只保留一个界面 |
| 国际学生（11 月 30 日） | 不能加暑期学期；英语免修的同学仍被提示需要先修 ENG1001；"添加课程"弹出又长又旧的列表 | 可选的暑期学期（全程最多 6 个免费学分）；ENG1001 / ENG1002 免修计为已修，学分转到自由选修；简短的选课框 |
| 国际学生（12 月 2 日） | 希望能排出不冲突的每周课表 | 新增课表页面，有冲突提示和"自动排课"，使用明确标注的 2025-26 第二学期测试数据 |
| 测试者第一组（12 月 6 日） | 导航太难用 | 侧边栏分成三个带标题的组：*规划*（我的规划、课表）、*浏览*（课程、已收藏、全局洞察）和 *帮助*（选课建议、首页）。手机底部栏从挤在一起的 7 个标签改为 4 个（课程、我的规划、课表、选课建议），其余页面放进 *更多* |
| 测试者第二组（12 月 6 日） | 课程筛选菜单太乱 | 筛选面板分成带标题的几组，级别、"只显示"和本科 / 研究生都改成点选按钮，并加了 *重置* 和 *查看 N 门课程* 按钮。排序移出面板，放到课程列表上方 |

### 数据与隐私

- 本仓库不包含任何 SIS 数据。网站数据在本地生成，并从另一个私有仓库部署。
- 网站只允许 `@link.cuhk.edu.cn` 邮箱登录。邮箱保存在一个有签名的 Cookie 中（30 天），只在内存中用于限制每天的 AI 请求次数，没有用户数据库。
- 使用 AI 对话时，对话内容和涉及的课程代码会发送给 DeepSeek，邮箱不会发送。
- 本仓库中没有 API 密钥、密码或令牌：配置保存在不纳入 git 的 `.env` 文件里。
- 没有使用学校标志；六边形图标是本项目自己设计的。

各数据文件夹的说明见上方 English 部分的表格。

### 本地运行

    uv sync --extra dev
    uv run cuhksz-courses serve --open          # 127.0.0.1:8000，不需要登录

新克隆的仓库没有课程数据（数据来自 SIS）。港中深学生可在校园 VPN 上运行 English 部分列出的 `sis crawl`、`sis parse`、`sis reqs` 和 `schemes fetch` 命令获取数据。测试：`uv run pytest` 和 `node --test app/*.test.js`。部署在 Render 免费套餐上时，服务器每 10 分钟请求一次自己的 `/api/health`，保持在线（`COURSES_KEEPALIVE=off` 可关闭）。

### 已知不足

- **课表** 页面用的是从真实 SIS 爬取的上一学年 2025-26 第二学期课程（496 门课、2,014 个班）作为测试数据，页面上也有说明。下学期的本科课程还没有出现在 SIS 中，选课开放时会重新运行爬虫（`sis classes`）。在此之前，上课时间仅供参考，选课建议也无法确定哪些课下学期开课；如果培养方案或往年开课记录显示某门课在另一个学期开，它会提醒你。
- 培养方案是在大语言模型的帮助下从 PDF 转换的，并经过 `schemes check`（对照 SIS 检查课程代码和学分总数）和测试（逐一完成每个推荐方案）检查。每个文件的 `review` 列表写明了无法表达的规则。以教务处的 PDF 为准。

### 许可

未附许可证：可以阅读代码，但保留所有权利。
