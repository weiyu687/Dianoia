# Dianoia 技术栈与选型记录

更新于 2026-11-24。此文档记录实际依赖、外部运行条件及待选型组件。前端依赖以 `frontend/package.json` 和 `frontend/package-lock.json` 为准，后端通用依赖以 `backend/requirements.txt` 和 `backend/requirements-agent.txt` 为准，专用环境依赖与约束见对应组件记录。

## 当前技术栈

| 模块 | 技术 | 用途与运行条件 |
| --- | --- | --- |
| 当前教师端与历史管理入口 | Vue 3、Vue Router 4、Vite 7、Lucide Vue | 当前教师端独立入口并包含 Agent 页面；历史 `/admin/` 暂留兼容，不再扩展。目标为教师端和学生端独立应用。Node.js 使用 22.12 或更高版本。 |
| 业务 API | Python 3.12、FastAPI、Pydantic、Uvicorn | 请求校验、角色与任课关系校验、资料和教案接口。前后端开发时由 Vite 代理 `/api`。 |
| 认证 | Argon2id、数据库会话、HttpOnly Cookie | 当前教师和历史管理员使用角色匹配登录。学生身份/统一认证方案待学生端设计确认。启用 HTTPS 时配置 Secure Cookie。 |
| 数据与迁移 | SQLAlchemy 2、SQLite、PostgreSQL 配置与 psycopg 3、Alembic 1.20.1 | SQLite 用于本地验收，启动时按版本迁移。PostgreSQL 需在启动前运行 `python -m app.migrate`，实际生产实例迁移待验收。 |
| 虚拟数据导入 | openpyxl | XLSX 预检、导入和工号、学号及关联关系校验。 |
| 资料处理 | python-multipart、LibreOffice Writer/Impress、pypdf、python-pptx | Word 先转 PDF，再读书签和逐页正文。文本层 PDF 直接处理。PPTX 可提取原生文本并用 LibreOffice 生成 PDF 预览。资料原件保存在私有目录。 |
| PDF 查看 | PDF.js 5.4.624 | 资料、教案和模板共用原生 `PDFViewer`，支持连续滚动、按页渲染、页码同步和直接跳页。 |
| 教案文档 | `@docx-editor.dev/vue`、`core` 和 `i18n` 2.37.0，python-docx，LibreOffice | 分页在线编辑 DOCX，模板与教案副本在数据库存储。旧版 DOC 输入转为 DOCX，PDF 和 DOC 输出从当前文档版本转换。 |
| 旧教案兼容 | python-docx、ReportLab | 原有结构化教案可转换为 DOCX 打开。已有 PDF 导出在旧数据仍使用 ReportLab，首次在分页编辑器保存后使用 DOCX 转换。 |
| 教案生成与写作 | HTTPX、兼容 OpenAI Chat Completions 的配置端点 | 空白或模板生成与编辑器写作共用授权资料页提取。提供方与模型从环境配置读取。 |
| 在线题库 | Tiptap 3.34.0、现有 MathLive/KaTeX、受控 JSON、独立数据库 worker | 五类题目、层级章节、共享材料、封面、生成和不可变发布版本；教师独立页面与 Agent 共用服务。 |
| 学情分析 | pandas 3.1.1、xlrd 2.0.2、现有 openpyxl、Apache ECharts 6.1.0、SQLAlchemy/Alembic、独立 CPU worker | CSV/XLS/XLSX 预览、字段映射、教师课程范围统计、计划草稿与四类共享资源教师发布目录。导入限制为 20 MiB/50,000 行/100 列；学生端入口待后续实现。 |
| 教师 Agent | LangChain Deep Agents、LangChain OpenAI 适配器、Skills | 可选安装。现有工具按教师和课程读取资料、目录、逐页正文与教案。会话、消息和运行状态保存在业务数据库；通过 `DIANOIA_AGENT_CONTEXT_TOKENS` 告知模型上下文预算，Deep Agents 自带的摘要中间件负责接近该上限时压缩旧消息。 |
| Agent 回复显示 | markdown-it 15.0.3、DOMPurify 3.4.18 | 将模型返回的 Markdown 转为 HTML，并在插入页面前清洗，保留标题、列表、表格、代码和链接。 |
| 验证 | Python unittest、FastAPI TestClient、Vite 生产构建、Chrome | 回归覆盖关键业务、权限和保存冲突。模型调用可用替身验证。 |

Agent 会话分支验收环境使用 Python 3.12.14、Node.js 24.19.0、LibreOffice 26.8.2.2。前端锁文件包含 Vue 3.5.45、Vue Router 4.6.4、Vite 7.3.8、Lucide Vue 0.548.0。该分支验收后端包含 FastAPI 0.163.1、Pydantic 2.14.3、Uvicorn 0.54.0、SQLAlchemy 2.0.57、pypdf 7.0.1、python-docx 1.2.0、python-pptx 1.0.2、ReportLab 4.5.1、Deep Agents 0.7.38 和 langchain-openai 1.8.0。本机在线题库及合并回归使用 Node.js 25.9.0、FastAPI 0.162.4、Deep Agents 0.7.35 和 langchain-openai 1.7.4，其余环境沿用原有配置。后端版本范围见依赖文件。

## 选型记录

| 日期 | 组件 | 决策与理由 |
| --- | --- | --- |
| 2026-11-11 | 平台框架 | 用户确认 Vue、FastAPI 和 Deep Agents。业务页面与工具复用后端服务。 |
| 2026-11-12 | 首版资料处理 | 选择 LibreOffice 固定 Office 分页，pypdf 提取 PDF 书签与正文，PDF.js 负责统一预览。目录与教案选页使用同一页码。扫描件 OCR 留待独立评估。 |
| 2026-11-12 | 首版教案编辑 | 采用 Tiptap 验证结构化草稿和光标续写。分页模板编辑获批后迁入直接读写 DOCX 的编辑器。 |
| 2026-11-12 | Word 分页编辑和模板 | 用户确认采用 DOCX Editor 的 Vue 与 Core 包。采用 Apache-2.0 的分页、编辑与保存能力，复用现有 LibreOffice 处理 DOC 与 PDF。在隔离环境中验证学校旧版 Word 模板转换、浏览器 4 页展示、表格编辑保存和导出页数。 |
| 2026-11-12 | Word 模板 AI 填充 | 使用现有模型的 JSON 响应按栏目输出，python-docx 按 `{{栏目名}}`、已知标题说明和相邻空白单元格定位写入，保留已有布局。未识别到教学栏目时在模板末尾追加生成内容。 |
| 2026-11-13 | 模型服务配置验证 | 超算互联网 Token Plan 的 `DeepSeek-V4.1-Flash-1017-Event` 复用现有 OpenAI Chat Completions 接口。使用套餐专属密钥，修改 `.env` 后重启后端。验证了模型列表、教案生成、写作和 Agent 工具调用。 |
| 2026-11-13 | 教师思维导图和模板 | 用户确认 Vue 3 接入 MIT 许可的 `simple-mind-map` 0.14.0-fix.3，按路由加载。相比 AntV X6，直接复用主题编辑、布局、拖拽和图片导出。FastAPI、SQLAlchemy 和现有模型接口处理版本、资料授权及结构化生成。内置教育模板使用版本化 JSON，个人模板独立保存。 |
| 2026-11-18 | 教师 Agent 会话与生成控制 | 用户要求提供类似 Codex 的历史会话、排队和引导、停止生成、Markdown 显示以及自动上下文压缩。会话与消息使用 SQLAlchemy 写入现有数据库，接口按教师和课程授权；上下文不再固定截断 20 条，交由 Deep Agents 摘要中间件按模型上下文预算压缩。前端使用 markdown-it 渲染并以 DOMPurify 清洗模型输出，不引入独立后台服务或新的数据存储。 |
| 2026-11-23 | 学情分析与资源共享 | 负责人确认异构成绩/作业/考勤输入、班级/历史/个人视图、自主练习型学习支持和平台资源池方向。采用 ECharts 6.1.0 按需图表、pandas 3.1.1、xlrd 2.0.2、已有 openpyxl、Alembic 标准化观测表和可恢复 CPU worker；不训练学习预测模型。学生端账号及实际共享访问仍待学生端阶段。研究和候选比较见 `learning-analytics-design.md`。 |

### 2026-11-26｜教师 Agent 扩展与对话工作区

沿用已选的 Deep Agents、FastAPI、Vue 3、markdown-it 和 DOMPurify。按业务模块定义有类型的 Python 工具，使用显式注册表传给 `create_deep_agent`，同时注册对应 Skill。工具复用当前教师的课程授权与业务服务。统一的成果卡片写入现有消息 JSON，可追加新业务类型并兼容历史对话。界面采用独立工作区、可收起的会话历史、居中消息列和底部输入框。候选包括在聊天接口内继续集中维护工具，或将工具单独部署为 MCP 服务。当前进程内注册直接复用数据库会话和已有的模型部署。[Deep Agents 自定义工具](https://docs.langchain.com/oss/python/deepagents/customization) · [LangChain 工具输入和返回值](https://docs.langchain.com/oss/python/langchain/tools)

### 教师学情分析首版

负责人确认后采用 Apache ECharts 6.1.0，按需注册折线图、柱图、饼图、Grid、Tooltip、Legend 和 CanvasRenderer，Vue 按页面加载；当前生产构建验证通过。页面查询使用同一批次和指标口径，成绩只有满分归一口径完整时显示百分制分布，状态文本无法识别时保留为分类值。

CSV、XLS、XLSX 数据层新增 pandas 3.1.1 和 xlrd 2.0.2；复用原 openpyxl。CSV 按 UTF-8 BOM、GB18030 顺序读取；Excel 按文件后缀分别用 openpyxl/xlrd 读工作表，不执行公式或宏。限制为 20 MiB、每表 50,000 行、100 列。FastAPI 上传原件保存到 `DIANOIA_DATA_DIR/learning-analytics/<batch-id>` 私有目录，解析后的文本暂存与 SQLAlchemy 批次状态共享清理周期。由 `python -m app.learning_analytics.worker` 单独处理已确认任务，进程须共用 API 数据库与私有目录。

迁移 `20261123_04` 建立批次、指标事实、教师映射模板、教师大屏模板、教师计划及四类内容的发布快照。新库和本地数据库升级流程沿用 Alembic；PostgreSQL 部署须先执行 `python -m app.migrate`。学生身份、学生侧资源 API 和计划定向发送没有在本首版实现；共享发布快照目前由教师 API 管理，学生访问须在独立学生端验收。

用于本地验收的虚拟文件在 `frontend/public/test-data/learning-analytics/`。前端生产构建成功，Python 3.12 编译检查和 FastAPI 应用导入检查成功。排查排队问题时修复了 worker 对私有数据目录相对路径的解析，并恢复处理了两个积压批次；自动化测试套件未运行，图表交互与其他格式的导入仍待教师验收。

中文字体和复杂对象可能影响分页。新增学校模板时可用原件对照在线编辑和 PDF 导出。[Vue 组合接口](https://www.docx-editor.dev/docs/2.x/vue/composition) · [DOCX 格式兼容](https://www.docx-editor.dev/docs/2.x/docx-fidelity) · [LibreOffice 转换格式](https://help.libreoffice.org/latest/en-US/text/shared/guide/convertfilters.html)

教案使用 Vue 适配器原生的 `DocxEditorToolbar.ImageInsert`，随格式工具栏适配屏幕宽度。编辑器校验 PNG、JPEG 和 GIF，并将图片嵌入 DOCX。保存、预览与导出使用同一教案文档。[图片插入与兼容格式](https://www.docx-editor.dev/docs/2.x/guides/images) · [原生工具栏](https://www.docx-editor.dev/docs/2.x/guides/toolbar)

教案使用 `TableInsert` 插入原生表格。模型返回的 Markdown 管道表格由后端解析为段落和表格，整篇生成由 python-docx 写入，光标建议采纳时由 DOCX Editor 通过富文本粘贴写入。候选在编辑器画布内定位显示，未采纳的内容不进入文档。中文字体目录通过 `supportedFamilies` 配置，HarfBuzz WASM 随应用提供。预览与导出分别依赖客户端与转换服务器可用的字体。[表格和工具栏插槽](https://www.docx-editor.dev/docs/2.x/guides/chrome-slots#images-and-tables) · [字体配置](https://www.docx-editor.dev/docs/2.x/guides/fonts)

模板填充沿用目标段落的字体、字号与行距。编辑器内采纳多段文字或表格时，后端用 python-docx 生成含中文字体字段的 Word 片段，通过固定版本 DOCX Editor 的富文本粘贴写入。升级编辑器时验证片段粘贴、字体与段落格式。[DOCX 富文本粘贴与格式兼容](https://www.docx-editor.dev/docs/2.x/docx-fidelity)

空白 DOCX 和无模板生成的教案使用显式中文字体与 `zh-CN` 文档语言。归档和恢复使用状态接口更新同一教案。复制接口使用 UUID 请求键识别同一次复制的重试。

思维导图保存平台定义的纯文本节点、样式和已授权资料引用。Vue 适配器负责与绘图库交换节点数据。浏览器生成 PNG，默认按 2 倍像素密度导出，并按浏览器画布上限缩放。已在 Windows Chrome 验证中文多行输入、分支换父节点、自动保存、模板副本、来源跳页和完整图幅导出。已验证真实模型按资料页生成和 Agent 创建工具。[SimpleMindMap](https://wanglin2.github.io/mind-map-docs/start/introduction.html) · [AntV X6 导图示例](https://x6.antv.antgroup.com/en/examples/showcase/practices/mindmap/)

编辑工具扩展继续使用已选的 SimpleMindMap。关联线和外框启用库自带插件，概要、图标和链接复用节点能力。附件引用课程资料库。公式预览声明现有锁文件中的 KaTeX 0.16.47 为直接依赖，按纯 LaTeX 输入在浏览器渲染。表格、代码块和双向链接保存在节点结构中，通过编辑器查看。Windows Chrome 已验证公式预览、节点保存重开及图形导出。[SimpleMindMap 节点内容](https://wanglin2.github.io/mind-map-docs/course/course2.html) · [知犀编辑工具](https://help.zhixi.com/faq/21585.html)

### 教师试卷

2026-11-13 确认复用 Vue 3 的 DOCX Editor 2.37.0、python-docx 和 LibreOffice Writer。Word 文件以 DOCX 为在线编辑格式，DOC 导入和导出经过 LibreOffice。试卷正文及题目元数据分别保存。优先按 Word 段落和编号提出题目范围，教师确认后用 Word 书签标识题目。单题修改仅写入确认的范围，参考答案单独保存。试卷题型按作答方式建模，专业细分采用标签。生成和单题修改复用现有 Chat Completions 接口。Windows Chrome 已验证书签定位、手动选区标记、DOCX 重开、PDF 预览和旧版 DOC 导出。[DOCX Editor 书签](https://www.docx-editor.dev/docs/2.x/guides/bookmarks) · [LibreOffice 转换格式](https://help.libreoffice.org/latest/en-US/text/shared/guide/convertfilters.html) · [ACL 2025 选择题研究](https://aclanthology.org/2025.findings-acl.432/) · [EMNLP 2026 干扰项研究](https://aclanthology.org/2026.findings-emnlp.2382/)

2026-11-14 确认继续使用 DOCX Editor、python-docx 和 LibreOffice。答题卡由已确认的题目按题型生成，单独保存区域设置和 DOCX，支持分页预览、在线编辑与 Word 导出。LaTeX 使用 XeLaTeX 和 `ctexart` 从结构化题目和答题卡设置排版，分别提供 `.tex` 和编译后的 PDF。验收使用 TeX Live 2024、XeTeX 0.999996、CTeX 2.5.10，部署依赖见 README。已编译验证三类文档的中文、公式、页码和作答区域。[CTAN ctex](https://ctan.org/pkg/ctex)

试卷公式编辑采用 MathLive 0.111.4 提供可视输入和数学键盘，沿用 KaTeX 0.16.47 提供实时预览。MathLive 按需加载，字体随前端提供。后端使用 latex2mathml 3.81.1 和受支持的 MathML 到 OMML 映射生成 Word 原生公式，omml2latex 0.1.1 用于读取可识别的导入公式。现有 DOCX Editor 2.37.0 通过 Flat OPC 写入公式，网页画布的公式以 KaTeX 字形排版，普通 PDF 由 LibreOffice 生成。已验证 Chrome 保存重开后的矩阵编辑、分式录入和答案预览，以及高数和线代样卷的 LibreOffice 与 XeLaTeX 导出。[MathLive 数学键盘](https://mathlive.io/mathfield/guides/virtual-keyboard/) · [Microsoft Office Math](https://learn.microsoft.com/en-us/office/math/) · [NIST 关于 LaTeX 与 MathML 表示的研究](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=925433)

### 教学演示文稿

确认分步交付。编辑器参考 PPTist 的操作布局，采用 Vue 3、Konva 10.9.1 与 vue-konva 4.0.1。应用保存可独立校验的幻灯片和对象数据，中文文本编辑使用浏览器原生输入控件。后端复用 FastAPI、SQLAlchemy、python-pptx 1.0.2 和 LibreOffice Impress，由同一份已保存数据导出可编辑 PPTX 和 PDF。Python 环境已完成文本、形状、表格、图表、讲者备注及 PDF 的最小验证。另一候选 ONLYOFFICE 适合原生 PPTX 编辑，已有母版、动画和复杂对象的往返保真另外验收。[Vue Konva](https://konvajs.org/docs/vue/index.html) · [python-pptx](https://python-pptx.readthedocs.io/en/latest/) · [PPTist](https://github.com/pipipi-pikachu/PPTist)

国内容例用于提炼教学版式，平台用原创通用模板提供授课、实验、实训、习题、案例、研讨、复习、微课等场景。AI 采用大纲与页面分阶段生成，局部生成以页或选中对象为目标，结构化候选按版本采纳。参考资料复用课程资料库的页码范围和访问校验。Agent 复用教师课件服务。[清华大学公开演示文档模板](https://www.env.tsinghua.edu.cn/info/1344/7931.htm) · [西安交通大学实验教学管理规范](https://jxjc.xjtu.edu.cn/info/1033/1129.htm) · [PPTAgent](https://aclanthology.org/2025.emnlp-main.728/) · [DECKBench](https://arxiv.org/abs/2602.13318)

Pillow `>=12.2,<14` 用于服务器端验证 PNG、JPEG 的文件格式与解码上限，本机验证版本为 13.0.0。前端构建将画布依赖放入按需加载的课件模块。运行 PDF 导出需要可执行的 LibreOffice Impress 和与课件匹配的中文字体，支持通过 `DIANOIA_SOFFICE` 指定路径。Chrome 验证模板创建、拖拽、编辑、放映和下载，PPTX 已复读验证原生文字、表格、图表和备注，PDF 已验证五页输出。整稿、局部备注、Agent 草稿及候选使用真实模型验证，资料范围传入通过固定测试材料回归。

2026-11-14 课件质量迭代沿用当前模型和 PPTX 输出链路。内置主题负责配色、封面与正文风格，模型根据内容字段选择逐页版式，渲染器负责表格、代码、步骤卡片以及字号和版面边界。参考 PPTAgent 的分阶段生成和 PresentBench 对内容与视觉布局的独立评价。外部模板候选为 SlidesCarnival CC BY 4.0，模板需要保留署名，随附照片按单独条款处理；本次使用原创主题。[Kimi Slides 创建模式](https://www.kimi.ai/help/slides/ppt-creation-mode) · [Gamma 主题与视觉素材](https://help.gamma.app/en/articles/11856101-how-do-i-use-the-visuals-menu-in-gamma) · [PPTAgent](https://aclanthology.org/2025.emnlp-main.728/) · [PresentBench](https://presentbench.github.io/) · [SlidesCarnival 条款](https://www.slidescarnival.com/terms-of-use/)

课件公式复用试卷的 MathLive 0.111.4、KaTeX 0.16.47、latex2mathml 3.81.1 和 LaTeX 校验。浏览器采用公式字形排版，PPTX 写入 DrawingML 中的 Office Math。已用最小样例确认 LibreOffice Impress 可将分式和矩阵输出到 PDF。备选 MathJax SVG 可固定显示，但需要另行验证 PowerPoint 原生编辑体验。[Microsoft DrawingML 公式规范](https://learn.microsoft.com/en-us/openspecs/office_standards/ms-odrawxml/cdafda97-9124-48ed-8d64-7f1dd9197c8a) · [MathJax SVG](https://docs.mathjax.org/en/latest/output/index.html)

### 2026-11-15｜课件模板库、编辑器与数据图表

沿用已选 Vue 3、Konva 10.9.1、vue-konva 4.0.1、FastAPI、Pydantic 与 python-pptx 1.0.2。模板按需读取完整页序，样式来自平台的可编辑对象。Kimi 用于对照通用视觉主题，清华大学和 MIT Sloan 的教学或品牌模板用于参考课程结构、投影与录课构图。PPTist 提供形状、图表和放映入口的交互参考。候选方案包括直接嵌入 PPTist、采用 ECharts 和使用在线设计平台。延续现有画布使在线数据、保存和从同一模型导出原生 PPTX 的行为可独立验证。将学校演示资料作为设计参考，应用内模板采用原创版式和素材。[Kimi Slides](https://www.kimi.ai/academy/slides-intro) · [清华大学](https://www.env.tsinghua.edu.cn/info/1344/7931.htm) · [MIT Sloan](https://mitsloanedtech.mit.edu/studio/download-a-template/) · [PPTist](https://github.com/pipipi-pikachu/PPTist)

参照 Doc2Chart 和 VisEval，把图表意图、来源数据与绘制分开。AI 返回结构化图表请求，服务端核对类别和数值有来源，Konva 和 python-pptx 渲染同一份数据。手动或明确启用的演示数据须可识别。核验重点包括数据值、图形种类、页内来源、可编辑工作簿和 PDF 可见性。[Doc2Chart](https://aclanthology.org/2025.emnlp-main.1770/) · [VisEval](https://arxiv.org/abs/2407.00981)

沿用现有部署依赖。Chrome 验证模板末页预览、折线和散点编辑流程、形状与放映。python-pptx 复读八种原生图表、坐标和数值，LibreOffice Impress 验证八页图表 PDF。真实模型按教师给定的三项读数生成英文折线图，保存并导出。

### 2026-11-15｜演示文稿音视频与对象级动画

首版范围已确认。音视频支持教师上传 MP4（H.264，包含音轨时要求 AAC）和 MP3。媒体字节存放在数据目录，数据库维护课程、上传者和文件信息，课件保存媒体引用。浏览器使用原生播放控件和 Starlette FileResponse 的范围请求。与外链播放相比，嵌入模式支持教室离线放映，PPTX 使用 python-pptx 1.0.2 和 Office Open XML 媒体关系，PDF 保留静态媒体标记。自定义模板可以跨课程复用，保存模板时移除课程媒体与其引用。[Microsoft 媒体格式](https://support.microsoft.com/en-us/powerpoint/video-and-audio-file-formats-supported-in-powerpoint) · [Starlette 响应](https://starlette.dev/responses/) · [python-pptx 媒体结构](https://python-pptx.readthedocs.io/en/latest/dev/analysis/shp-movie.html)

服务器通过 ffprobe 检查实际容器和编解码器，避免依赖扩展名和浏览器上报的 MIME。部署使用 PATH 中的 ffprobe 或通过 `DIANOIA_FFPROBE` 指定路径，本机版本为 7.0.2。只对本地上传暂存文件进行探测，限制探测时间，保留原始字节用于下载和嵌入。[ffprobe 官方文档](https://ffmpeg.org/ffprobe.html)

每页保存有序动画序列，支持淡入、飞入、强调和淡出，支持点击与上一动画结束后触发。网页放映复用现有 Konva 画布和公式、媒体覆盖层，由同一序列推进。PPTX 使用原生时序。PDF 输出静态全页供印刷。验收覆盖网页点击推进、返回重放、媒体播放及拖动进度，以及 PowerPoint 和 WPS 的播放兼容性。课件中使用动画以分步展示和强调为主。[PowerPoint 时序结构](https://learn.microsoft.com/en-us/dotnet/api/documentformat.openxml.presentation.timing) · [多媒体学习元分析](https://doi.org/10.1016/j.edurev.2025.100730)

已在 Chrome 验证上传、媒体播放和定位进度、动画执行及重新进入页面。PowerPoint 16 和 WPS 12 复读了导出文件中的音频、视频、动画类型与触发方式。LibreOffice 导出的 PDF 已核对媒体标记。单个媒体上限 32 MB，单份课件按不同媒体文件计总量上限 96 MB。

### 2026-11-15｜网页对象动画播放

参考 PPTist 对目标对象直接施加效果、完成后推进队列的思路。Dianoia 在 Vue 3、Konva 10.9.1 和 vue-konva 4.0.1 上使用浏览器 `requestAnimationFrame` 计算进度，通过 Konva 批量绘制和 CSS 自定义属性更新对象。预览和网页放映共用队列与效果计算。系统开启减少动态效果时，飞入和缩放强调使用透明度变化。前端依赖及课件动画数据格式沿用原有版本。[PPTist 对象预览](https://github.com/pipipi-pikachu/PPTist/blob/6907580cce33914a4c58be03e13ac0c332d8b5e9/src/views/Editor/Toolbar/ElementAnimationPanel.vue) · [PPTist 放映调度](https://github.com/pipipi-pikachu/PPTist/blob/6907580cce33914a4c58be03e13ac0c332d8b5e9/src/views/Screen/hooks/useExecPlay.ts)

### 2026-11-16｜数字课程首版

按教师确认的 InfiniteTalk 路线开发。教师上传 PPT/PPTX，逐页审阅和编辑口播稿，选择形象和音色后提交生产，在项目内查看进度并导出 MP4。工作流参考讯飞智作。使用 InfiniteTalk 官方单人 image-to-video CLI 的 480P 流式模式，根据人物照片和合成音频生成说话画面。论文分别讨论了流式生成、唇形同步和长序列一致性。Kokoro 可提供预置语音，教师音频样本的零样本克隆需要另外的语音模型。CosyVoice 可作为候选，首版通过本地命令协议接入部署选择的语音合成器。网页端复用 Vue、FastAPI、现有模型接口和 SQLAlchemy 持久化任务，由独立 worker 调用 LibreOffice、Poppler、FFmpeg 和 GPU 推理环境。监听任务进度采用短轮询。[讯飞智作](https://peiyin.xunfei.cn/seospread/ai13/index.html) · [InfiniteTalk 源码](https://github.com/MeiGen-AI/InfiniteTalk) · [InfiniteTalk 论文](https://arxiv.org/abs/2508.14033) · [CosyVoice 接口示例](https://github.com/FunAudioLLM/CosyVoice/blob/main/example.py)

预置音色使用 Kokoro 82M v1.1-zh 的普通话女声和男声，推理在独立 Python 环境运行。APIs 与 worker 共用数据库及素材目录。课件按页导出静态画面，右侧合成数字讲师，输出 1280×720 H.264/AAC。验收环境使用 FFmpeg 7.0.2 和 Poppler 26.07.0。安装变量、语音合成协议和首版限制记录在[数字课程部署说明](digital-courses.md)。[Kokoro 模型卡](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh)

### 数字课程声音档案与逐页试音

沿用 InfiniteTalk 官方单人推理和现有 WAV 语音合成协议。参考官方示例，`cond_audio.person1` 是待驱动嘴型的整段口播音频。参考样本先由独立 TTS 使用。教师以声音档案管理多条各自带原文的样本，可标记一条用于合成。采用浏览器 MediaRecorder 录音并由现有 FFmpeg 统一转为 16 kHz 单声道 PCM。试音和正式生产复用同一套语音驱动。编辑器参考讯飞智作的课件缩略图、中央画布及右侧素材选取布局。[InfiniteTalk 官方示例](https://raw.githubusercontent.com/MeiGen-AI/InfiniteTalk/main/examples/single_example_image.json) · [讯飞智作](https://peiyin.xunfei.cn/seospread/ai13/index.html)

预置音色已在本机 Kokoro 0.9.4、misaki 0.9.4 与 PyTorch 2.6.0 CPU 环境验证。新增 InfiniteTalk 单人 FP8 配置及权重下载命令，保留官方全精度参数。下载工具在独立模型环境使用 huggingface_hub，无需改动 FastAPI 应用依赖。部署前需用实际模型完成短片口型、声音与导出验收。[InfiniteTalk 量化推理](https://github.com/MeiGen-AI/InfiniteTalk#3-run-with-the-quantization-model-only-support-run-with-single-gpu)

### 2026-11-19｜数字课程切换至 SadTalker

按项目负责人确认，数字课程的照片驱动改用 SadTalker 512 人脸模型。它根据语音预测表情和头部运动，再把动画脸合成进原照片。比较了 InfiniteTalk 的低显存卸载和 MuseTalk 的局部口型替换。Dianoia 当前主要使用静态讲师照片和课件旁置画面，SadTalker 的完整照片模式对应这一输入形态，单档推理权重约 1.18 GB。正在验证本机 RTX 4070 SUPER 的真实渲染。讲稿、Kokoro 预置语音、可配置的个人语音合成器、SQLAlchemy 任务及 FFmpeg 合成环节继续使用现有接口。[SadTalker 论文](https://openaccess.thecvf.com/content/CVPR2023/html/Zhang_SadTalker_Learning_Realistic_3D_Motion_Coefficients_for_Stylized_Audio-Driven_Single_CVPR_2023_paper.html) · [官方权重](https://github.com/OpenTalker/SadTalker/releases/expanded_assets/v0.0.2-rc)

实际采用官方源码版本 `cd4c0465ae0b54a6f85af57f5c65fec9fe23e7f8`，独立 Python 3.12、PyTorch 2.6.0 + CUDA 12.4、torchvision 0.21.0，配套版本在 `backend/requirements-sadtalker.txt`。应用启动脚本适配上游使用的旧 NumPy 别名、二维平移数组及 torchvision 导入，并调用配置的 FFmpeg。渲染默认使用 512、full、still、batch_size=1，每段最长 12 秒。两页真实验收输出 23.701 秒的 H.264/AAC 720p 视频，耗时 244 秒。RTX 4070 SUPER 测试期间总显存峰值 6966 MiB，测试前桌面占用 1170 MiB。视频轨与音频轨相差约 16 毫秒，下载与范围请求通过。正式长课程的段间过渡及不同照片仍需业务验收。个人音色克隆通过独立 TTS 驱动配置。

### 2026-11-19｜个人音色零样本 TTS 配置

按项目负责人本轮配置要求，落实已有 CosyVoice 驱动，采用 CosyVoice2-0.5B 的 `inference_zero_shot` 接口：输入一条参考音频、准确原文及目标讲稿，输出 24 kHz PCM WAV，再供 SadTalker 使用。声音档案保留多条样本，每次选用标记的参考样本，无需教师训练模型。官方 Kokoro 音色继续使用原有环境。相较另建 GPT-SoVITS 训练流程，此方案可直接接入已有任务快照和 WAV 协议；CosyVoice 3 是后续质量对比候选。本轮优先验证已预留的 CosyVoice 2 路径。[官方零样本示例](https://github.com/FunAudioLLM/CosyVoice/blob/074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc/example.py) · [CosyVoice 2 论文](https://arxiv.org/abs/2412.10117)

推理使用独立 Python 3.12 环境，源码固定 `074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc`，Matcha-TTS 子模块固定 `dd9105b34bf2be2230f4aa1e4769fb586a3c824e`，模型固定 Hugging Face `FunAudioLLM/CosyVoice2-0.5B` 修订 `eec1ae6c79877dbd9379285cf8789c9e0879293d`。采用 PyTorch / torchaudio 2.6.0 + CUDA 12.4、transformers 4.51.3、ONNX Runtime 1.18.0、NumPy 1.26.4 和自带规范化资源的 WeText 0.2.1。固定 NumPy、SciPy 和 contourpy 版本，防止绘图等间接依赖升级破坏语音推理的二进制兼容性。配套依赖及完整验收环境约束分别记录在 `backend/requirements-cosyvoice.txt` 与 `backend/constraints-cosyvoice.txt`。本机已通过 CUDA 导入、依赖一致性及中文数字/英文数字规范化检查。[WeText 官方实现](https://github.com/pengzhendong/wetext)

真实模型已完成验收。使用平台合成的测试参考录音及准确原文，独立 CLI 输出不同内容的 5.44 秒、24 kHz PCM16 单声道 WAV，冷启动含模型加载耗时 28.2 秒，GPU 总显存峰值 5792 MiB（桌面基线 1408 MiB）。通过常规声音档案、样本上传、指定参考和试音 API 再次输出 5.6 秒音频，耗时 20.7 秒；排队后删除原参考样本，任务仍通过快照成功。个人音色经 SadTalker 生成 5.621 秒 720p H.264/AAC 视频，耗时 125.5 秒，验证下载、范围请求、音画轨时长及人物帧变化，查看了合成画面。教师真实录音的相似度、不同录音环境和长讲稿效果需在业务使用时继续验收。

### 2026-11-19｜教师在线题库

负责人在审阅设计后明确「开始开发」，确认采用在线题库设计 v0.1 的教师端范围。已安装并锁定 Tiptap 3.34.0 的 core、Vue 3、ProseMirror、StarterKit、表格与占位扩展；公式和私有图片采用受控节点，复用 MathLive 0.111.4、KaTeX 0.16.47 与现有 Pillow。新增 Alembic 1.20.1 管理数据库基线及本模块八张表。实际依赖见 requirements.txt、package.json 与 package-lock.json。

负责人确认采用自主练习，聚焦题库、参考答案与发布，不涉及成绩。产品设计、章节/子章节、默认和上传封面、AI 与 Word 导入、发布版本、Agent 草稿工具及学生端接入条件见[在线题库设计 v0.1](online-question-bank-design.md)。当前学生名册尚无登录账号关联，认证仅接受教师/管理员；学生作答仍按既有约定在教师端之后开发，不把教师发布管理视为已完成学生答题。

沿用 Vue 3、FastAPI、Pydantic、SQLAlchemy 与现有模型调用，独立 Schema 保存单选、多选、判断、填空、解答题及答案解析。在线正文使用有节点、长度、深度及图片归属校验的 JSON，不接收可执行 HTML。公式保留 LaTeX，支持可视输入、源码、双击再编辑及多行矩阵。相比 Word 分页编辑，结构化 JSON 更适合单题、选项、答案和手机阅读；相比部署完整 Moodle，可以复用现有课程、资料和 Agent 服务。[Tiptap Vue 3](https://tiptap.dev/docs/editor/getting-started/install/vue3) · [JSON 持久化](https://tiptap.dev/docs/editor/core-concepts/persistence) · [Moodle 题库](https://docs.moodle.org/501/en/Question_bank)

封面提供六种原创主题及上传裁剪，服务端重新编码为 1200×675 WebP 和 400×225 缩略图，移除图片元信息。题目插图保留透明度，全部按教师权限提供。章节与共享材料存为题库内 JSON；题目版本、答案、发布记录、版本引用、附件和生成任务使用独立表。发布事务核对修订号，冻结题目、答案、封面、来源名称及范围；草稿编辑不修改已发布内容。Word 导入通过现有 python-docx/LibreOffice 链路产生可校对候选，复杂图片与布局不能自动无损迁移。

Alembic 基线兼容已有本地表，不重建或清空现有业务数据；本地 SQLite 启动时升级，PostgreSQL 部署先执行 `python -m app.migrate`。合并主分支时增加 `20261119_03`，兼容建立两张 Agent 会话表并保留已有会话。已在新库及含原业务记录的 SQLite 数据库验证重复迁移和记录保留，PostgreSQL 生产实例仍需部署验收。独立 `python -m app.question_banks.worker` 处理 AI 队列，采用租约、心跳、三题分批保存及任务/序号唯一键；失败重试从已完成位置继续。运行条件和操作步骤见[在线题库说明](online-question-banks.md)。

已在 Windows Chrome 验证深浅主题、封面上传裁剪、子章节与共享材料、插图、表格、公式编辑保存重开、教师预览及发布更新。真实模型根据指定讲义第 2 页生成矩阵题和页码引用。自动化回归覆盖答案校验、版本冻结、授权、导入、幂等、批次失败续做；前端生产构建与应用环境依赖检查通过。六个 Agent 工具和对应 Skill 复用题库服务，写入均为待核对草稿，发布在页面确认。学生账号及作答接口未在本轮开放。

生成质量参考 2026 年 SagE-QG 对阅读理解技能与证据关联的研究，以及 2025 年高校形成性练习与反馈研究。产品采用按知识点及资料范围生成、记录来源、教师确认后发布的流程；这不代表已验证所有学科的正确率或本平台的学习效果。[SagE-QG](https://aclanthology.org/2026.findings-emnlp.424/) · [高校形成性练习与反馈](https://aclanthology.org/2025.aimecon-main.36/)

### 2026-11-26｜数字课程分镜与画面质量

本轮升级沿用 SadTalker、现有音色、LibreOffice 和 FFmpeg 7.0.2。采用自动分镜、演播室、课件全屏和画中画，网页预览和 1080p 成片复用同一份构图参数。自动分镜让讲师在讲次首尾出镜，正文优先保证课件可读性。Alembic `20261126_05` 为项目保存分镜设置，视频任务记录配置快照，支持先生产当前页短片。Pillow 绘制背景和课程信息条，FFmpeg 合成图层、规范语音音量并编码。[Harvard CS50P 实际课程](https://cs50.harvard.edu/python/weeks/0/) · [讯飞智作教程](https://h5.peiyinge.com/video-editor/tutorial) · [慕课视频观看行为研究](https://learningatscale.acm.org/las2014/talks/paper_philip_guo2.pdf) · [FFmpeg 滤镜](https://ffmpeg.org/ffmpeg-filters.html)

半身和全身动作属于独立引擎选型。用教师半身视频和 MuseTalk 1.5 做口型重配，可沿用原片手势。核心权重 3.4 GB，加推理依赖预计约 4.4–5 GB。官方在 Windows 4 GB RTX 3050 Ti Laptop 上用半精度处理 8 秒约 5 分钟。本机未实测。EchoMimicV2 可生成半身动作，官方权重仓库约 11.2 GB，另有模型依赖。官方验证设备含 16 GB V100，A100 上加速版约 50 秒处理 120 帧。本机为 RTX 4070 SUPER 12 GB，负责人确认先验收分镜样片，暂缓下载新权重。[MuseTalk 官方运行说明](https://github.com/TMElyralab/MuseTalk) · [MuseTalk 1.5 权重](https://huggingface.co/TMElyralab/MuseTalk/blob/main/musetalkV15/unet.pth) · [EchoMimicV2 官方运行说明](https://github.com/antgroup/echomimic_v2) · [EchoMimicV2 权重](https://huggingface.co/BadToBest/EchoMimicV2/tree/main)

### 2026-12-01｜数字课程画布与课件动画

扩展现有 Vue 分镜编辑器、分镜 JSON 和 FFmpeg/Pillow 合成。背景使用教师上传的 PNG/JPEG。课件动画采用 PowerPoint 预先导出的逐页 MP4，并作为画面中的课件图层。逐页保存讲师位置、尺寸和动画起播秒数。正式输出按口播和动画中较长的一项确定页时长，动画播放一次后保持最后一帧。相比服务器上自动打开 Office 或逐一重建 PPTX 动画，预导出便于保留原有动画顺序和节奏，对 Windows Office 无服务端依赖。项目和任务分别保存配置与素材引用快照。[PowerPoint 导出视频](https://support.microsoft.com/en-gb/powerpoint/turn-your-presentation-into-a-video) · [课灵](https://www.kolinkai.cn/) · [FFmpeg 滤镜](https://ffmpeg.org/ffmpeg-filters.html)

预制动作库待独立选型确认。建议从固定机位预录或离线一次性生成的动作片段开始。LLM 根据讲稿提出动作 ID 与句子位置，后端用最终口播定时和过渡约束生成可校对时间线。拼接可由 FFmpeg 在 CPU 执行。若讲话时插入动作视频，需要连续口型驱动或避免展示发音口型。2D 真人片段需要中立姿态、多角度约束与背景统一。3D 骨骼片段可用成熟的 Montage 混合。TANGO 以音频和动作特征检索参考视频，再补帧平滑拼接，研究实现仍包含扩散网络。Synthesia 的手势与脚本触发提供交互参考，公开文档未披露专有渲染实现。[Synthesia 脚本](https://docs.synthesia.io/docs/script) · [Unreal Animation Montage](https://dev.epicgames.com/documentation/unreal-engine/animation-montage-in-unreal-engine) · [TANGO，ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/file/81a0a519bf7ef7757ff46df2065e7051-Paper-Conference.pdf)

### 2026-12-01｜数字课程预制动作与透明讲师

采用负责人确认的预制片段方案。继续使用现有 FFmpeg、Pillow、SadTalker 和 LLM 接口。每个讲师拥有独立的绿幕动作素材。教师选择动作并放在句子边界，也可请求 LLM 建议。生产时按句子边界合成口播并插入与动作等长的暂停，FFmpeg 抠绿并在暂停时间替换讲师画面。建议只写入编辑器，经教师保存后用于生产。透明 PNG 保留 alpha，绿幕照片上传时抠图，SadTalker 的透明人物在合成前使用色幕中转。官方新增原创全身形象，旧形象继续可用。与全身视频扩散或自动口型重配相比，预录动作优先验证姿态衔接和课堂节奏。[FFmpeg 色键](https://ffmpeg.org/ffmpeg-filters.html) · [Synthesia 脚本手势](https://docs.synthesia.io/docs/script) · [TANGO](https://proceedings.iclr.cc/paper_files/paper/2025/file/81a0a519bf7ef7757ff46df2065e7051-Paper-Conference.pdf)

新增模型在下载前另行确认。普通照片自动抠图的候选包括 U²-Net Human Seg（发布页约 168 MiB）与 BiRefNet-portrait ONNX（约 928 MiB）。MuseTalk 1.5 的主权重约 3.4 GB，作用是给已有视频重新同步口型。EchoMimicV2 官方权重仓库约 11.2 GB，另有模型依赖，用于进一步评估半身动作。以上权重均未下载。[rembg 发布文件](https://github.com/danielgatis/rembg/releases/expanded_assets/v0.0.0) · [MuseTalk 权重](https://huggingface.co/TMElyralab/MuseTalk/blob/main/musetalkV15/unet.pth) · [EchoMimicV2 权重](https://huggingface.co/BadToBest/EchoMimicV2/tree/main)

沿用 FFmpeg/ffprobe 7.0.2、SadTalker 512 和 Pillow。FFmpeg 需提供 `colorkey`、`despill` 与 libx264。Alembic `20261201_06` 保存动作素材，分镜 JSON 保存动作 ID 和句子位置。现有 Windows 环境验证了新库迁移、SadTalker 全身通路、抠图与带停顿的动作合成。前端生产构建通过。

### 2026-12-07｜数字课程自动人像抠图与 EchoMimicV2 权重验收

用户已上传 BiRefNet Portrait FP32 ONNX 与 EchoMimicV2 权重并确认继续开发。形象上传增加「AI 自动抠图」，以本机 ONNX Runtime CPU 1.24.4 运行 BiRefNet Portrait epoch 150，使用 Pillow 生成带透明通道的 PNG，复用现有形象预览和 SadTalker 合成链。色键适用于固定绿幕，BiRefNet 适用于普通照片背景。CPU 运行让现有视频生产继续使用 GPU，模型按需加载，单进程限制为一个同时处理的抠图请求。支持部署时单独安装运行依赖。[BiRefNet 论文](https://doi.org/10.26599/AIR.2024.9150038) · [ModelScope ONNX 权重](https://www.modelscope.cn/models/onnx-community/BiRefNet-portrait-epoch_150) · [ONNX Runtime CPU](https://onnxruntime.ai/docs/install/)

Windows Python 3.12.16、NumPy 2.5.5 与 ONNX Runtime 1.24.4 完成实际教师上传测试。两张预置讲师照片分别耗时 18.49 秒和 9.00 秒，首张包含权重校验与会话初始化。验证了透明 PNG 保存预览、会话复用、权重缺失提示以及原有绿幕上传兼容。依赖清单见 `backend/requirements-birefnet.txt`。

EchoMimicV2 采用离线短片验证，参考照、口播和可信姿态序列是推理输入。先通过 SHA-256 与基础权重检查，再在独立 CUDA 环境运行官方示例并检查显存、动作和背景。验证完成后可用符合要求的绿幕片段接入既有讲师动作库。上传的 BiRefNet 已通过 SHA-256。EchoMimicV2 六个主文件中三个通过校验，两个去噪模型与加速动作模块校验失败。标准版还缺基础 UNet、VAE 与 Whisper tiny 权重。用户选择在 Ubuntu 核对并拷回。[EchoMimicV2 论文](https://openaccess.thecvf.com/content/CVPR2025/papers/Meng_EchoMimicV2_Towards_Striking_Simplified_and_Semi-Body_Human_Animation_CVPR_2025_paper.pdf) · [EchoMimicV2 官方代码](https://github.com/antgroup/echomimic_v2)

### 2026-12-08｜EchoMimicV2 标准版短动作试制

标准版九项权重已通过完整性校验。采用 EchoMimicV2 标准版 `38c86809efa041884c774ee31d984a9577c0e0aa` 和独立推理环境生成短片。模型结合参考图、音频及姿态序列，教师选择部署端可信的半身姿态后，由已授权的透明照片生成静音绿幕片段。使用 OpenCV 人脸检测确定半身取景，再用真实动作发生区间的姿态帧驱动。成片通过时长、大小和绿幕采样校验后进入教师的素材库，可以试看并安排进分镜。预录绿幕动作也适合对手势和边缘要求较高的课程。[EchoMimicV2 论文](https://openaccess.thecvf.com/content/CVPR2025/papers/Meng_EchoMimicV2_Towards_Striking_Simplified_and_Semi-Body_Human_Animation_CVPR_2025_paper.pdf) · [官方标准版入口](https://github.com/antgroup/echomimic_v2/blob/main/infer.py)

WSL2 CUDA 包下载超时后，使用本机原生 Windows Python 3.12 和已有 PyTorch 2.6.0、torchvision 0.21.0 与 CUDA 12.4 验收。动作运行环境单独安装 `requirements-echomimic.txt` 中的 Diffusers 0.31.0、OpenCV 4.10.0.84 等依赖。RTX 4070 SUPER 上真实教师任务生成 1 秒、768×768、24 fps 的点赞片段，耗时约 169 秒，整卡显存峰值 8660 MiB，桌面基线 917 MiB。生成任务复用课程队列和讲师素材权限，启用依赖 `DIANOIA_COURSE_ECHO_COMMAND`。其他预设与真人教师素材需要分别试看。

### 2026-12-08｜数字课程统一讲师取景

EchoMimicV2 使用半身动作引导。课程安排生成动作时，所有讲师出镜页统一采用与动作片段相同的半身参考图，网页预览、SadTalker 口播和 FFmpeg 合成共用该取景。旧生成素材按原动作任务回填取景类型，缺少参考图时可用现有 OpenCV 取景程序补出。全身录制仍可使用同机位的全身绿幕动作。两种取景的素材分配到不同课程以保证连续视角。此次修正沿用现有运行环境和模型。[EchoMimicV2 论文](https://openaccess.thecvf.com/content/CVPR2025/papers/Meng_EchoMimicV2_Towards_Striking_Simplified_and_Semi-Body_Human_Animation_CVPR_2025_paper.pdf)

### 2026-12-08｜讲师口播与手势的面部连续性

同一段口播及手势停顿由 SadTalker 生成连续面部画面。匹配半身取景的手势素材使用相同尺寸的画面坐标，经 FFmpeg 局部融合。脸部和颈部在动作期间沿用口播轨道，肩部以下渐入手势，短时过渡缓和动作起止。沿用现有模型与绿幕抠图链路。手臂、手部与服装的生成效果由教师试看。[SadTalker 论文](https://openaccess.thecvf.com/content/CVPR2023/papers/Zhang_SadTalker_Learning_Realistic_3D_Motion_Coefficients_for_Stylized_Audio-Driven_Single_CVPR_2023_paper.pdf) · [FFmpeg 融合滤镜](https://ffmpeg.org/ffmpeg-filters.html#blend_002c-tblend)

本机验证通过真实口播音频与点赞片段合成 1080p H.264/AAC 视频，并与使用同一条口播轨道的合成结果比较。动作区间三个采样帧的脸部区域 RGB 平均绝对差为 1.95 至 2.55，躯干区域为 8.68 至 11.79，通道范围为 0 至 255。

### 2026-12-08｜半身讲师连续口播与动作试制

负责人确认用本机已有 EchoMimicV2 标准版试制连续口播。使用同一张参考照、整段合成的口播音频和连续的半身姿态序列生成一条视频。手势按口播时间轴安排，使用关节关键点插值从自然站姿过渡到动作并回到站姿。短片以旧合成方式为基线，比较口播连续性、脸部和服装稳定性、手势可读性以及耗时和显存。沿用现有推理环境和权重。根据对照片验收结果决定是否接入课程导出。[EchoMimicV2 论文](https://openaccess.thecvf.com/content/CVPR2025/papers/Meng_EchoMimicV2_Towards_Striking_Simplified_and_Semi-Body_Human_Animation_CVPR_2025_paper.pdf) · [上游推理代码](https://github.com/antgroup/echomimic_v2/blob/38c86809efa041884c774ee31d984a9577c0e0aa/infer.py)

本机 512×512 对照片出现脸部大面积缺失。改用上游默认的 768×768。姿态编码器按 8 帧一批执行逐帧卷积，合并姿态特征后由原模型对完整音频与视频联合去噪。Windows RTX 4070 SUPER 12 GB 使用 FP16、6 个去噪步骤、4 帧时间上下文和 2 帧重叠生成约 6.53 秒讲师素材，耗时 562 秒，整卡显存峰值 11529 MiB，包含桌面基线约 1056 MiB。每隔 4 帧采样的 39 帧均检测到人脸，点赞区间有连续口播。产能、更多形象及长段稳定性仍需验收。[上游姿态编码器](https://github.com/antgroup/echomimic_v2/blob/38c86809efa041884c774ee31d984a9577c0e0aa/src/models/pose_encoder.py)

## 待验证和待选型

- 资料向量检索的候选为 PostgreSQL + pgvector 与 Qwen3-Embedding。以真实中文课程样本比较证据召回、章节切分与引用页码后再确认。
- Agent 修改教案 Word 正文、其他模块耗时任务队列、对象存储及生产部署需要单独验收。数据库已建立 Alembic 基线，PostgreSQL 迁移需部署验收。
- 教师侧学情分析选型与首版实现已记录在上文及 `learning-analytics-design.md`；学生身份接入、学生资源池访问和个人计划交付需要在学生端阶段确认与验收。

后续每个组件获批后，在本页记录日期、技术及版本、选择理由、运行条件和验证结果。依赖变更同时更新依赖文件和开发日志。
