# 东北 LNG 价格日报 · 微信自动推送

每天自动抓取**金联创、隆众资讯**（及公开源重庆石油天然气交易中心）的
**辽宁 / 吉林 / 黑龙江** 液厂与接收站 LNG 价格，推送到你的**微信**，
并生成一个**手机可随时打开的网页看板**（GitHub Pages 自动更新）。

**不需要你有电脑常开** —— 抓取和推送都跑在 GitHub 免费云端服务器上。

---

## 一、它能拿到什么数据

| 数据源 | 内容 | 是否需要账号 | 说明 |
|---|---|---|---|
| **隆众资讯**（我的钢铁网） | 《东北LNG工厂价格汇总表》黑/吉/辽各液厂价、昨价、涨跌、停机备注 | 公开预览截断；**有账号可拿全** | 每日一文，最贴合你的需求 |
| **金联创** | LNG东北价格指数（日/周/月）；液厂挂牌价、LNG接收站挂牌价 | 指数公开；**挂牌价需 Cookie** | 明细页有滑块验证，必须用浏览器登录后的 Cookie |
| **重庆石油天然气交易中心** | 中国LNG厂站价格（含黑龙江液厂、辽宁大连接收站等，带历史） | 完全公开 | 免登录兜底，稳定 |

> 你已有金联创/隆众账号 —— 配置一次 Cookie 后，即可拿到完整明细。
> **请不要把账号密码发在聊天里**，放到 GitHub Secrets（加密）中即可。

---

## 二、10 分钟部署步骤（手机也能操作）

### 第 1 步：注册推送通道（任选其一，推荐 PushPlus）

**方案 A · 推送加 PushPlus（推荐，最简单）**
1. 打开 https://www.pushplus.plus/
2. 微信扫码登录 → 完成实名（免费版需要）
3. 进入「一对一推送」→ 复制 **token**
4. 关注它提示的公众号，之后消息直接出现在微信里

**方案 B · Server酱** https://sct.ftqq.com/  （同样微信扫码拿 SendKey）

**方案 C · 企业微信群机器人**
1. 手机建一个「企业微信群」或用已有群
2. 群设置 → 群机器人 → 添加机器人 → 复制 **Webhook 地址**
3. 消息会发到群里（微信里直接看）

### 第 2 步：准备数据源登录态（可选但推荐）

**金联创 Cookie：**
1. 电脑或手机浏览器登录 https://guj.315i.com/ （或 jiag.315i.com）
2. F12 → Network → 任选一个请求 → 复制 `Cookie:` 后面整串
3. 若只有手机：登录后可用「阅读模式/分享到电脑」等方式导出 Cookie

**我的钢铁网/隆众 Cookie：** 同样方式登录 https://www.mysteel.com/ 后复制 Cookie。

> Cookie 一般有效期数周～数月，失效后重新复制一次再填进 Secrets 即可。
> 程序在没有 Cookie 时**不会报错**，会自动只用公开数据并提示。

### 第 3 步：上传代码到 GitHub

1. 注册/登录 https://github.com/
2. 新建仓库，名字随意（例如 `lng-price-pusher`），选 **Public**（免费定时任务）
3. 用网页版「Add file → Upload files」把本项目所有文件上传
   （保持目录结构：`lng_pusher/`、`run_daily.py`、`.github/workflows/daily-push.yml` 等）
4. 手机可用 GitHub App 或网页操作，**不需要本地电脑**

### 第 4 步：配置 Secrets（关键！）

仓库页面 → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| Name | Value | 必填 |
|---|---|---|
| `PUSHPLUS_TOKEN` | 推送加 token | ✅ 三选一 |
| `SERVERCHAN_SENDKEY` | Server酱 SendKey | 三选一 |
| `WECOM_WEBHOOK` | 企业微信机器人 webhook | 三选一 |
| `JLC_COOKIE` | 金联创 Cookie | 建议 |
| `MS_COOKIE` | 我的钢铁网 Cookie | 建议 |
| `JLC_USER` / `JLC_PASS` | 金联创账号密码（兜底，可不配） | 可选 |
| `MS_USER` / `MS_PASS` | 我的钢铁网账号密码（兜底，可不配） | 可选 |
| `LONGZHONG_ARTICLE_URL` | 当日隆众文章直链（跳过搜索时用） | 可选 |

### 第 5 步：手动跑一次测试

1. 仓库页 → **Actions** → 左侧「LNG东北三省价格日报」
2. 右上 **Run workflow** → 运行
3. 等 1–2 分钟：微信应收到日报；仓库里会多出 `data/latest.md` 和 `site/index.html`

### 第 6 步：开启网页看板（手机随时看）

仓库 **Settings** → **Pages** → Source 选 **Deploy from a branch** → Branch 选 `main` / `docs` 文件夹。

稍等片刻访问：`https://你的用户名.github.io/lng-price-pusher/`

以后每天 GitHub Actions 自动刷新这个页面，并推微信消息。

---

## 三、每天什么时候推送？

默认 **北京时间早上 8:00**（Actions 里 cron 是 UTC 00:00）。
改时间：编辑 `.github/workflows/daily-push.yml` 里的 cron 表达式。

| 北京时间 | cron（UTC） |
|---|---|
| 08:00 | `0 0 * * *` |
| 12:00 | `0 4 * * *` |
| 17:00 | `0 9 * * *` |
| 08:00 仅工作日 | `0 0 * * 1-5` |

> GitHub 定时任务可能延迟 5–15 分钟，属正常。

---

## 四、本地想试跑（可选）

```bash
pip install -r requirements.txt
python run_daily.py --no-push    # 只抓数据、生成 site/index.html 和 data/latest.md
```

---

## 五、常见问题

**Q：微信没收到消息？**
1. 看 Actions 是否绿色成功；
2. PushPlus 需关注其公众号且实名；
3. 检查 Secret 名称是否完全一致（大小写敏感）。

**Q：金联创/隆众明细没抓到？**
- 该站点有登录墙/滑块验证，必须提供浏览器 Cookie；
- 没配 Cookie 时程序仍会输出公开数据（重庆交易中心 + 金联创东北指数），并在「数据源状态」里标注原因。

**Q：如何只关注某省？**
编辑 `config.yaml` 里 `provinces` 列表即可。

**Q：会不会泄露我的账号？**
- 密码/Cookie 只存在 GitHub Secrets（加密），不会写进代码；
- 建议给数据站使用专用密码或定期更换 Cookie；
- 若使用的是公开仓库，**切勿**把 Cookie/密码直接写进 config.yaml 再上传。

---

## 六、目录结构

```
lng-price-pusher/
├── config.yaml                 # 省份/数据源开关/推送配置
├── requirements.txt
├── run_daily.py                # 入口：抓取 → 报告 → 推送 → 网页
├── lng_pusher/
│   ├── models.py               # 配置与数据模型
│   ├── http_client.py          # 带 Cookie/重试的 HTTP
│   ├── report.py               # Markdown 日报（微信文案）
│   ├── html_report.py          # 网页看板
│   ├── pushers/                # PushPlus / Server酱 / 企业微信
│   └── fetchers/
│       ├── chinacqpgx.py       # 重庆交易中心（公开）
│       ├── jlc.py              # 金联创指数 + 挂牌价
│       └── longzhong.py        # 隆众东北工厂价格表
├── .github/workflows/daily-push.yml
├── data/                       # 运行时生成 latest.md / history.jsonl
└── site/                       # 运行时生成 index.html 网页看板
```

---

## 七、数据合规提示

本工具仅用于**个人日常行情速览**，抓取范围限于你账号权限内的页面与站点公开页面。
请遵守目标网站服务条款，勿高频抓取或转售数据；交易决策请以官网/官方报价为准。
