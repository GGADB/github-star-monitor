# GitHub Star 工具箱

一个用于监控 GitHub 仓库 Star 增长趋势的桌面工具，支持暴涨预警和 Trending 排行榜。

## 功能

### Trending 排行榜
- 查看 GitHub 今日/本周/月热门项目
- 按编程语言筛选（800+ 种）
- 按分类筛选（AI/LLM、Web/前端、区块链、游戏开发等 13 类）
- 自动翻译英文描述为中文
- 按涨 Star 数/总 Star 排序
- 一键添加到关注列表
- 低于阈值的项目自动过滤（今日 +50 / 本周 +1500 / 本月 +3000）

### 仓库监控
- 添加指定仓库，定时检查 Star 变化
- 显示距上次/日增/周增/月增数据
- 自动分类标注

### 暴涨预警
- 每次检查与上次记录对比，超过阈值触发预警
- 支持距上次/日增/周增/月增三级阈值
- 预警记录独立展示，带时间戳

## 安装

### 直接运行（推荐）

从 [Releases](../../releases) 下载 `GitHubStarToolbox.exe`，双击即用。

### 从源码运行

```bash
cd src
pip install -r requirements.txt
python app.py
```

### 从源码打包

```bash
cd src
build.bat
```

打包产物在项目根目录的 `release/` 文件夹。

## 使用说明

1. **Trending 排行榜**：打开软件即可浏览热门项目，选中后点击"添加选中到关注列表"
2. **仓库监控**：点击"添加仓库"输入 `owner/repo` 格式，软件会定时自动检查
3. **暴涨预警**：在预警设置中配置阈值和轮询间隔，超出阈值的项目会自动出现在预警列表

## 配置

首次运行会自动生成 `config.json`，也可参考 `src/config.json.example`：

```json
{
  "repos": [],
  "thresholds": {
    "daily": 50,
    "weekly": 200,
    "monthly": 500
  },
  "poll_interval_minutes": 60,
  "github_token": ""
}
```

| 字段 | 说明 |
|------|------|
| `repos` | 监控的仓库列表，格式为 `owner/repo` |
| `thresholds.daily` | 距上次检查增长多少触发预警（默认 50） |
| `thresholds.weekly` | 一周内增长多少触发预警（默认 200） |
| `thresholds.monthly` | 一月内增长多少触发预警（默认 500） |
| `poll_interval_minutes` | 自动检查间隔，单位分钟（默认 60） |
| `github_token` | 可选，填入后 API 限额从 60 次/小时提升到 5000 次/小时 |

获取 Token：GitHub → Settings → Developer settings → Personal access tokens → 勾选 `public_repo` 即可。

## 项目结构

```
github-star-monitor/
│
├── .gitignore                  # Git 忽略规则
├── LICENSE                     # GPL v3 许可证
├── README.md                   # 本文件
│
├── release/                    # 打包输出（不上传 GitHub）
│   └── GitHubStarToolbox.exe   # 可执行文件，双击即用
│
└── src/                        # 源码目录
    │
    ├── app.py                  # 程序入口
    │                           #   - 创建 QApplication 实例
    │                           #   - 设置 Fusion 风格 + Catppuccin 深色主题样式表
    │                           #   - 加载窗口图标
    │                           #   - 启动主窗口
    │
    ├── unified_gui.py          # 主界面（GUI 核心）
    │                           #   - 三个标签页：Trending 排行榜 / 仓库监控 / 暴涨预警
    │                           #   - Trending：语言筛选、分类筛选、排序、阈值过滤、翻译、添加到关注
    │                           #   - 监控：仓库列表管理、Star 数据展示、定时轮询
    │                           #   - 预警：设置面板（Token/间隔/阈值）、预警记录展示
    │                           #   - 所有网络请求在子线程执行，不阻塞 UI
    │
    ├── monitor.py              # 仓库监控逻辑
    │                           #   - poll_all_repos(): 遍历关注列表，调用 GitHub API 获取 Star 数
    │                           #   - check_surge(): 对比历史记录，判断是否触发暴涨预警
    │                           #   - 支持距上次/日增/周增/月增三种对比维度
    │                           #   - 调用 i18n.classify_repo() 自动分类
    │
    ├── trending_api.py         # GitHub Trending 数据抓取
    │                           #   - fetch_trending(): 抓取 GitHub Trending 页面 HTML
    │                           #   - _parse_trending(): 解析 HTML 提取仓库信息（名称、描述、Star、涨幅等）
    │                           #   - get_available_languages(): 从页面提取所有编程语言列表
    │                           #   - 使用 BeautifulSoup 解析，支持按语言和时间维度筛选
    │
    ├── github_api.py           # GitHub REST API 封装
    │                           #   - fetch_repo_info(): 查询单个仓库的 Star 数、描述、语言等信息
    │                           #   - check_rate_limit(): 查询当前 API 剩余调用次数
    │                           #   - 支持 Token 认证（提升限额 60→5000 次/小时）
    │                           #   - 返回 RepoInfo 数据类，包含错误信息字段
    │
    ├── db.py                   # SQLite 数据存储
    │                           #   - get_conn(): 获取数据库连接，自动建表（star_snapshots）
    │                           #   - record_star(): 记录一次 Star 快照（仓库名、数量、时间戳）
    │                           #   - get_latest_star(): 获取某仓库最近一次记录
    │                           #   - get_star_at(): 获取某仓库指定时间点之前的记录
    │                           #   - get_history(): 获取历史记录列表
    │                           #   - cleanup_old_records(): 清理 N 天前的旧数据
    │                           #   - 使用 WAL 模式提升并发性能
    │
    ├── config.py               # 配置文件管理
    │                           #   - load_config(): 加载 config.json，缺失字段自动补全默认值
    │                           #   - save_config(): 保存配置到 JSON 文件
    │                           #   - DEFAULT_CONFIG: 默认配置常量
    │
    ├── i18n.py                 # 翻译与分类
    │                           #   - translate_text(): 调用 Google Translate 翻译文本为中文
    │                           #   - translate_cached(): 带缓存的翻译，避免重复请求
    │                           #   - classify_repo(): 根据描述/语言/名称关键词自动归类
    │                           #       支持 13 个分类：AI/LLM、Web/前端、后端/基础设施、
    │                           #       区块链/Web3、移动开发、游戏开发、安全、数据/分析、
    │                           #       开发者工具、文档/知识管理、多媒体、自动化/RPA、其他
    │                           #   - CATEGORY_KEYWORDS: 各分类的关键词字典
    │
    ├── icon.svg                # 图标源文件（矢量）
    ├── icon.png                # 图标 PNG 版本（256x256）
    ├── icon.ico                # 图标 Windows ICO 版本（16~256 多尺寸）
    │
    ├── config.json.example     # 配置文件示例
    ├── requirements.txt        # Python 依赖列表
    └── build.bat               # PyInstaller 一键打包脚本
```

## 技术栈

| 组件 | 技术 |
|------|------|
| 语言 | Python 3.10+ |
| GUI | PySide6（LGPL） |
| HTTP | requests |
| HTML 解析 | BeautifulSoup4 |
| 翻译 | googletrans |
| 数据库 | sqlite3（标准库） |
| 打包 | PyInstaller |

## 许可证

本项目采用 [GNU General Public License v3.0](LICENSE) 许可证。

这意味着你可以自由使用、修改和分发本软件，但如果你分发修改后的版本，必须同样以 GPL v3 开源。
