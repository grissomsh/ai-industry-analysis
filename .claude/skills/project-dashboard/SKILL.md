# 项目仪表盘（Project Dashboard）

把本项目研究成果生成**单文件可视化 HTML 仪表盘**：产业链地图、国产替代率地图、公司清单（可搜索/筛选）、前瞻情景与可证伪判断（可勾选跟踪）、宏观触发器与 FRED 行情图。自包含、无外部依赖、可离线打开、可直接分发。

## 何时使用

- 用户要求「可视化」「仪表盘」「生成 HTML」「大屏」等项目内容呈现需求
- 文档或 `data/companies.csv`、`data/market_data/` 大规模更新后刷新仪表盘

## 工作流

```bash
# 在 repo 根目录执行（默认输出 dashboard/index.html）
python3 .claude/skills/project-dashboard/scripts/build_dashboard.py --open
# 可选：--root 指定 repo 路径，--out 指定输出路径
```

生成后向用户报告：输出路径、文件大小、解析到的数据量（公司数/FRED 序列数/表格数）。解析量为 0 的部分 = 锚点失配，按「数据契约」排查。

## 数据契约（脚本按这些锚点解析，改文档标题会失配）

| 数据 | 锚点 |
|---|---|
| `data/companies.csv` | 14 列 CSV（唯一事实源），列名不变即可 |
| `data/market_data/*.csv` | FRED 导出格式 `observation_date,SERIES` |
| `data/market_data/MACRO_PANEL.md` | `## N. 名称（规则）— 🟢/⏳/🔴 状态` 分节 |
| 03 国产替代率地图 | 标题含「〇、半导体设备」「二、A 类」「三、B 类」「四、C 类」「五、跟踪清单」 |
| 06 因果链核验 | 「一、结论」（链环表）「五、性质 vs 时点分离表」「六、观察清单」；正文 `**综合判断：…**` |
| 07 前瞻情景 | 「一、先修正前提」（SDLLMTK 表）「### 情景一/二/三」「四、脆弱性排序」「五、前瞻时间表」「六、可证伪的前瞻判断」「八、监控仪表盘增补」（子节 `### 增补N：标题（YYYY-MM-DD 增补）`，每节取第一张表 → `addons[]`） |

## 已知坑

- 文档标题改名 → 对应板块解析为空：先核对上表锚点，其次才是改脚本
- 表格单元格内出现**半角竖线**会截断列（现有文档无此用法，新增内容避免）
- FRED 单个 CSV 缺失/为空时跳过该序列，不致整体失败
- 「可证伪判断」的成立/失效勾选状态按**判断文本前 40 字**存浏览器 localStorage——改判断文字会丢历史勾选；换设备不跟随
- 输出为生成物：默认建议 `dashboard/` 加入 `.gitignore`（可随时重新生成）；若要发布到 GitHub Pages 再自行取消忽略

## 特性

- 输出为纯静态单文件，双击以 `file://` 直接打开（无 fetch、无 CDN、无 CORS 依赖），可直接分发
- 改 `assets/template.html` 后需**重跑生成器**才生效（模板不会热更新到已生成文件）

## 数据契约补充：capital_chain.csv（资金链矩阵，2026-12-14）

`data/capital_chain.csv`（可选，缺失时仪表盘自动隐藏该标签页的数据并提示）：09 文档的七层资金链主表，
列：`层,节点,收入端,客户集中度,年化收入,毛利率,OCF,capex,FCF或burn,有息负债或承诺,融资依赖度,到期墙或触发点,断裂机制,信源等级,备注`。
层取值：`0-资本市场 / 1-模型层 / 2-算力租赁 / 3-Hyperscaler / 4-芯片 / 5-制造存储 / 6-A股链`。
渲染为"资金链"标签页：按层分组的负债/收入表 + 行点击展开全字段抽屉。空表时 `load_capital_chain` 返回 `[]`，标签页显示缺文件提示，不影响其他面板。

## ECharts 图表（2026-12-16）

`assets/echarts.min.js`（v5.5.1，~1MB）构建时内联进单文件 HTML（保持离线自包含，体积 245KB→1.25MB）。
情景前瞻页的 SDLLMTK 图已改用 ECharts 真时间序列：数据源 `data/market_data/SDLLMTK.csv`（date/sdllmtk/sdllmcs/sub_other，
由 market-view-verify 的 fetch_sdllmtk.py 生成与累积），含 $0.80 触发线标注、真空段自动断线（connectNulls:false）、dataZoom。
模板保留旧 SVG lineChart 作为 echarts 资产缺失时的回退。更新链路：fetch_sdllmtk.py → CSV → build_dashboard.py。

## 真实 Chrome 诊断工具（2026-12-16 踩坑后新增）

`scripts/diagnose_real_chrome.mjs`：经 CDP 启动真实（非无头）Chrome 加载仪表盘，抓执行轨迹
（页面内 `window._sdLog`）、加载期异常、canvas 尺寸。**图表/脚本类模板改动必须用它验收**——无头模式的
virtual-time 会推进定时器与渲染，掩盖"代码在错误作用域/后台暂停 rAF"类问题（2026-12-16 实录：代码被
rfind('}') 盲插进点击处理函数，无头截图正常、真实 Chrome 死代码）。模板插入代码的纪律：禁止按"最后
一个 }"定位，必须打印函数区间核验作用域。

## TTSI 数据源（2026-12-16 新增）

`data/market_data/TTSI.csv`：TrakToken 开源复现指数（SDLLMTK 复刻，**CC BY 4.0**），由 market-view-verify 的
`fetch_ttsi.py` 抓取 traktoken.com/spend-index 的 RSC 流获得——**2025-12-01 起全量日频**（含全市场/闭源前沿/开源
权重/前沿溢价/CPI-per-IQ，377+ 日）。口径：独立复现篮子，绝对水平与官方 SDLLMTK 有差异，趋势拐点一致，勿混用绝对值；
早期（2026-03 前）flags=price_extrapolated 为外推价。情景页图表有 数据源（TTSI/官方SD）×粒度（日/月）双切换。
