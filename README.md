# 📧 网站邮箱抓取工具 (Email Extractor)

<div align="center">

![Logo](static/logo.svg)

**一个功能强大、智能化的网站邮箱抓取工具**

[![Python](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-2.3.3-green.svg)](https://flask.palletsprojects.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

[功能特性](#-核心功能) • [快速开始](#-快速开始) • [使用指南](#-使用指南) • [技术架构](#-技术架构)

</div>

---

## 📋 项目简介

**网站邮箱抓取工具**是一个专业的、全功能的邮箱地址提取系统，采用多种先进技术和方法，能够从整个网站的所有页面中全面抓取邮箱地址。该工具结合了前端友好的Web界面和强大的后端爬虫引擎，为用户提供高效、准确的邮箱抓取服务。

### ✨ 核心特点

- 🔍 **多维度抓取策略**：结合常见模式、API服务、Google搜索和网站爬取
- 🌐 **全站页面遍历**：自动发现并抓取网站的所有页面（最多500页）
- 🛡️ **反检测机制**：使用undetected-chromedriver绕过反爬虫检测
- 📊 **实时进度反馈**：Server-Sent Events (SSE) 实时更新抓取进度
- 💾 **多格式导出**：支持CSV、详细JSON、简化JSON等多种格式
- 🎨 **现代化UI**：简洁美观的用户界面，优秀的用户体验

---

## 🚀 核心功能

### 1. 多策略邮箱发现

#### 📌 常见邮箱模式检查
自动检查网站常用的邮箱模式：
- `info@domain.com`
- `contact@domain.com`
- `support@domain.com`
- `sales@domain.com`
- `marketing@domain.com`
- 等15+种常见模式

#### 🔌 API集成
- **Hunter.io API**：专业的邮箱查找服务
- **Snov.io API**：强大的邮箱验证和查找工具
- 自动从环境变量读取API密钥

#### 🔎 Google Dorking搜索
使用Google高级搜索语法，在公开网页中查找邮箱：
- `site:domain.com email`
- `site:domain.com contact`
- `site:domain.com "@domain.com"`
- 智能重试机制，避免被封禁

#### 🕷️ 网站深度爬取
- **Sitemap.xml解析**：自动发现网站所有页面
- **智能链接发现**：从HTML、JavaScript、表单中提取链接
- **动态内容处理**：等待AJAX加载、处理懒加载内容
- **表单交互**：自动填写联系表单触发邮箱显示

### 2. 全面的邮箱提取技术

#### 📄 页面内容提取
- **文本提取**：从页面可见文本中提取邮箱
- **HTML注释**：检查HTML注释中的隐藏邮箱
- **Meta标签**：从SEO meta标签中提取
- **数据属性**：检查所有`data-*`属性

#### 💻 JavaScript处理
- **脚本解析**：从JavaScript代码中提取邮箱
- **动态执行**：执行JavaScript获取动态生成的邮箱
- **编码处理**：支持Base64、URL编码、Unicode编码
- **混淆识别**：识别并解析邮箱混淆代码

#### 🎨 高级提取技术
- **CSS样式**：从CSS的`content`属性中提取
- **SVG元素**：检查SVG图形中的文本和属性
- **隐藏元素**：提取CSS隐藏的元素中的邮箱
- **iframe内容**：深入iframe框架提取邮箱
- **PDF文件**：解析PDF文档中的邮箱（使用PyPDF2和pdfplumber）

### 3. 智能网站爬取

#### 🔗 链接发现策略
- **HTML链接**：从`<a>`标签提取
- **表单动作**：从`<form>`的`action`属性提取
- **JavaScript链接**：执行JS获取动态生成的链接
- **分页识别**：自动识别并处理分页链接
- **优先级队列**：优先抓取重要页面（contact、about等）

#### 🌍 全站遍历
- **广度优先**：优先抓取重要页面
- **深度优先**：确保不遗漏深层页面
- **URL去重**：智能去重避免重复抓取
- **域名限制**：只抓取同域名下的页面
- **最大页面数**：可配置最多抓取500页

### 4. 反检测机制

#### 🤖 浏览器指纹伪装
- **User-Agent随机化**：使用fake-useragent库
- **WebDriver隐藏**：隐藏`navigator.webdriver`属性
- **Chrome对象伪造**：伪造`navigator.chrome`对象
- **插件列表管理**：模拟真实浏览器的插件列表

#### 🎭 人类行为模拟
- **自然滚动**：模拟人类滚动行为
- **随机等待**：随机延迟避免被检测
- **鼠标移动**：模拟鼠标移动和点击
- **交互行为**：填写表单、触发事件

### 5. 用户界面功能

#### 📊 实时进度显示
- **总体进度条**：显示整体抓取进度
- **阶段进度**：显示当前阶段的详细进度
- **时间估算**：智能估算剩余时间
- **速度统计**：显示抓取速度

#### 🔍 结果管理
- **实时结果展示**：抓取过程中实时显示结果
- **搜索过滤**：支持邮箱和域名搜索
- **状态筛选**：按"有邮箱"、"无邮箱"、"错误"筛选
- **展开/折叠**：支持结果项的展开和折叠

#### 💾 数据导出
- **CSV格式**：标准CSV格式，易于导入Excel
- **详细JSON**：包含完整抓取信息和元数据
- **简化JSON**：只包含关键信息
- **批量下载**：支持所有格式批量下载
- **单域名下载**：支持单个域名的独立下载

#### 📜 历史记录
- **本地存储**：使用localStorage保存历史
- **历史查看**：查看之前的抓取记录
- **快速填充**：一键填充历史域名

---

## 🛠️ 技术架构

### 后端技术栈

```
Python 3.8+
├── Flask 2.3.3          # Web框架
├── Selenium 4.11.2      # 浏览器自动化
├── undetected-chromedriver 3.5.3  # 反检测浏览器驱动
├── BeautifulSoup4 4.12.2 # HTML解析
├── requests 2.31.0      # HTTP请求
├── PyPDF2 3.0.1         # PDF解析
├── pdfplumber 0.10.3    # PDF解析（增强）
└── webdriver-manager 4.0.1  # ChromeDriver管理
```

### 前端技术栈

```
HTML5 + CSS3 + JavaScript
├── Bootstrap 5.3.0      # UI框架
├── Font Awesome 6.0.0    # 图标库
├── Server-Sent Events   # 实时进度更新
└── LocalStorage         # 本地数据存储
```

### 核心模块

```
app.py
├── 浏览器管理模块
│   ├── setup_undetected_driver()      # 浏览器初始化
│   └── 反检测配置
├── 邮箱提取模块
│   ├── extract_emails_from_text()     # 文本提取
│   ├── extract_emails_from_javascript()  # JS提取
│   ├── extract_emails_from_iframes()  # iframe提取
│   └── extract_emails_from_hidden_elements()  # 隐藏元素提取
├── 网站爬取模块
│   ├── scrape_with_selenium()         # 单页面抓取
│   ├── scrape_with_undetected_chrome()  # 全站抓取
│   └── discover_urls_from_sitemap()   # Sitemap发现
├── API集成模块
│   ├── search_with_hunter_io()        # Hunter.io API
│   ├── search_with_snov_io()          # Snov.io API
│   └── google_dork_search()          # Google搜索
└── 进度管理模块
    ├── send_progress_update()         # 进度更新
    └── Server-Sent Events流式传输
```

---

## 📦 安装与配置

### 环境要求

- **Python**: 3.8 或更高版本
- **Chrome浏览器**: 最新版本（用于Selenium）
- **操作系统**: Windows / Linux / macOS

### 安装步骤

1. **克隆项目**
```bash
git clone <repository-url>
cd email
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **配置API密钥（可选）**

创建`.env`文件或设置环境变量：
```bash
# Hunter.io API密钥（可选）
export HUNTER_API_KEY=your_hunter_api_key

# Snov.io API凭证（可选）
export SNOV_CLIENT_ID=your_snov_client_id
export SNOV_CLIENT_SECRET=your_snov_client_secret
```

4. **启动应用**
```bash
python app.py
```

5. **访问应用**
打开浏览器访问：`http://localhost:5000`

---

## 📖 使用指南

### 基本使用

1. **输入域名**
   - 在文本框中输入要抓取的域名（每行一个）
   - 支持裸域名（如：`example.com`）或完整URL（如：`https://example.com`）
   - 系统会自动去重和验证

2. **开始抓取**
   - 点击"开始抓取"按钮
   - 或使用快捷键 `Ctrl + Enter`
   - 系统会显示实时进度和日志

3. **查看结果**
   - 抓取过程中实时显示发现的邮箱
   - 可以搜索、筛选结果
   - 查看每个域名的详细抓取信息

4. **导出数据**
   - 点击"下载CSV"按钮下载CSV格式
   - 或使用下拉菜单选择其他格式
   - 支持批量下载和单域名下载

### 高级功能

#### 批量处理
- 支持一次输入多个域名
- 系统会并行处理（根据配置）
- 每个域名独立显示进度和结果

#### 结果筛选
- **全部**：显示所有结果
- **有邮箱**：只显示找到邮箱的域名
- **无邮箱**：只显示未找到邮箱的域名
- **错误**：只显示抓取失败的域名

#### 历史记录
- 自动保存抓取历史到浏览器本地存储
- 可以查看、填充、清空历史记录
- 历史记录包含时间戳和统计信息

---

## 🎯 抓取策略详解

### 阶段1：常见邮箱模式检查 (5%)
快速检查网站常用的邮箱模式，如info@、contact@等。

### 阶段2：API服务搜索 (30%)
- **Hunter.io** (15%)：如果配置了API密钥
- **Snov.io** (15%)：如果配置了API凭证

### 阶段3：Google Dorking搜索 (20%)
使用Google高级搜索语法在公开网页中查找邮箱。

### 阶段4：网站深度爬取 (45%)
- **Sitemap解析**：从sitemap.xml发现所有页面
- **网站结构分析**：识别重要页面（contact、about等）
- **页面遍历**：广度优先+深度优先策略
- **链接发现**：从HTML、JS、表单中发现新链接
- **邮箱提取**：从每个页面的13+种来源提取邮箱

---

## 🔧 配置选项

### 抓取参数

在`app.py`中可以调整以下参数：

```python
# 最大抓取页面数
max_pages = 500  # 默认500页

# 页面加载超时时间
page_load_timeout = 20  # 秒

# 动态内容等待时间
dynamic_content_timeout = 10  # 秒
```

### API配置

通过环境变量配置：
```bash
export HUNTER_API_KEY=your_key
export SNOV_CLIENT_ID=your_id
export SNOV_CLIENT_SECRET=your_secret
```

---

## 📁 项目结构

```
email/
├── app.py                 # 主应用文件
├── requirements.txt       # Python依赖
├── README.md             # 项目文档（本文件）
├── LOGO_DESIGN.md        # Logo设计说明
│
├── static/               # 静态资源
│   ├── logo.svg         # 主Logo
│   ├── logo-icon.svg    # 图标Logo
│   └── logo-text.svg    # 文字Logo
│
├── templates/            # HTML模板
│   └── index.html       # 主页面
│
├── exports/             # 导出文件目录
│   └── latest_results.csv
│
└── scraping_results/     # 抓取结果目录（可选）
    └── {domain}/
        ├── {timestamp}_detailed.json
        ├── {timestamp}_summary.json
        └── scraping_history.json
```

---

## 🎨 界面预览

### 主要功能区域

1. **输入区域**
   - 域名输入框
   - 实时验证和计数
   - 快捷操作按钮（粘贴、示例、清空）

2. **操作区域**
   - 开始抓取按钮
   - 下载按钮（支持多种格式）
   - 清除日志按钮

3. **统计区域**
   - 总域名数
   - 已处理域名数
   - 发现邮箱数
   - 平均邮箱数/域名

4. **进度区域**
   - 总体进度条
   - 时间估算
   - 速度统计

5. **结果区域**
   - 结果列表
   - 搜索和筛选
   - 展开/折叠功能

6. **日志区域**
   - 实时处理日志
   - 自动滚动选项
   - 彩色日志输出

---

## 🔒 安全与隐私

### 数据安全
- **本地处理**：所有数据在本地处理，不上传到第三方服务器
- **浏览器存储**：历史记录存储在浏览器本地，不会泄露
- **文件下载**：结果文件直接下载到用户电脑，不保存在服务器

### 使用规范
- 请遵守目标网站的robots.txt协议
- 请遵守相关法律法规和网站服务条款
- 建议设置合理的抓取频率，避免对目标网站造成负担
- 仅用于合法用途，不得用于垃圾邮件发送

---

## ⚠️ 注意事项

1. **Chrome浏览器要求**
   - 必须安装Chrome浏览器
   - ChromeDriver会自动管理，但需要网络连接

2. **网络连接**
   - 需要稳定的网络连接
   - Google搜索可能需要代理（在某些地区）

3. **API限制**
   - Hunter.io和Snov.io有API调用限制
   - 建议配置API密钥以获得更好的结果

4. **性能考虑**
   - 大量域名抓取可能需要较长时间
   - 建议分批处理大量域名
   - 浏览器资源占用较高，建议关闭其他占用资源的程序

5. **错误处理**
   - 如果网站抓取失败，会尝试至少抓取首页
   - 即使部分功能失败，也会返回已找到的邮箱
   - 查看日志了解详细错误信息

---

## 🐛 故障排除

### 常见问题

**Q: 浏览器启动失败**
- A: 检查Chrome浏览器是否已安装
- A: 检查网络连接，ChromeDriver需要下载
- A: 查看日志中的详细错误信息

**Q: 抓取失败，显示0个页面**
- A: 检查目标网站是否可以正常访问
- A: 检查网络连接
- A: 查看日志中的错误信息
- A: 可能是反爬虫机制，尝试使用代理

**Q: 找不到邮箱**
- A: 某些网站可能没有公开邮箱
- A: 尝试配置Hunter.io或Snov.io API密钥
- A: 查看"手动检查指南"获取建议

**Q: 抓取速度慢**
- A: 这是正常的，系统需要模拟人类行为
- A: 可以调整超时时间（不推荐）
- A: 检查网络连接速度

---

## 🚀 性能优化

### 已实施的优化

1. **并发处理**：支持多域名并行处理
2. **智能去重**：避免重复抓取相同页面
3. **优先级队列**：优先抓取重要页面
4. **缓存机制**：可以缓存已抓取的结果（可选）
5. **资源管理**：自动清理浏览器资源

### 建议优化

1. **使用API服务**：配置Hunter.io和Snov.io API
2. **合理设置页面数**：根据网站大小调整max_pages
3. **分批处理**：大量域名建议分批处理
4. **网络优化**：使用稳定的网络连接

---

## 📈 未来计划

- [ ] 支持更多邮箱验证服务
- [ ] 添加邮箱验证功能
- [ ] 支持代理池配置
- [ ] 添加定时任务功能
- [ ] 支持更多导出格式（Excel、XML等）
- [ ] 添加数据分析和统计功能
- [ ] 支持自定义抓取规则
- [ ] 添加API接口供其他程序调用

---

## 📄 许可证

本项目采用 MIT 许可证。详见 [LICENSE](LICENSE) 文件。

---

## 👥 贡献

欢迎提交Issue和Pull Request！

### 贡献指南

1. Fork本项目
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启Pull Request

---

## 📞 联系方式

如有问题或建议，请通过以下方式联系：

- 提交Issue：[GitHub Issues](https://github.com/your-repo/issues)
- 邮箱：your-email@example.com

---

## 🙏 致谢

感谢以下开源项目的支持：

- [Flask](https://flask.palletsprojects.com/) - Web框架
- [Selenium](https://www.selenium.dev/) - 浏览器自动化
- [undetected-chromedriver](https://github.com/ultrafunkamsterdam/undetected-chromedriver) - 反检测驱动
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/) - HTML解析
- [Bootstrap](https://getbootstrap.com/) - UI框架

---

<div align="center">

**⭐ 如果这个项目对你有帮助，请给个Star！**

Made with ❤️ by Email Extractor Team

</div>

