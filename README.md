# TV Live Source

自动维护影视仓可直接导入的直播订阅地址。

## 合规说明

本工具**只处理公开、授权、无需登录/付费/绕过 DRM 的直播源**。  
请把你有权使用的来源写入 `sources.yaml`。不要提交私有订阅源、破解流或受保护内容。

## 输出

| 文件 | 用途 |
|---|---|
| `live.m3u` | 影视仓直播源地址 |
| `config.json` | 影视仓配置地址，`lives` 字段引用 `live.m3u` |
| `config-embedded.json` | 兼容部分版本的内嵌频道写法 |
| `data/channels.json` | 内部频道库 |
| `data/quarantine.json` | 失效链接隔离区 |
| `data/report.md` | 每日检测报告 |

启用 GitHub Pages 后，地址形如：

```text
https://<用户名>.github.io/<仓库名>/live.m3u
https://<用户名>.github.io/<仓库名>/config.json
```

## 工作流程

1. 每天北京时间 08:00 自动运行（GitHub cron 可能有延迟）。
2. 采集 `sources.yaml` 中启用的来源。
3. 检测所有新链接和已有链接。
4. 已有链接连续失败 3 次后移入隔离区，并直接从 `live.m3u` 移除。
5. 检测通过的新链接不会自动发布，而是生成 PR 给你确认。
6. PR 中会重新检测链接，通过后你再合并。
7. 合并后自动更新 `live.m3u` 和 `config.json`。

## 你需要做的设置

### 1. 启用 GitHub Actions 写权限

仓库：

```text
Settings → Actions → General → Workflow permissions
```

勾选：

```text
Read and write permissions
Allow GitHub Actions to create and approve pull requests
```

### 2. 启用 GitHub Pages

仓库：

```text
Settings → Pages → Build and deployment
```

设置：

```text
Source: Deploy from a branch
Branch: main
Directory: /root
```

### 3. 添加来源

参考 `sources.example.yaml`，把可用来源写入 `sources.yaml`。

目前 `sources.yaml` 为空，所以 `live.m3u` 只有头部，没有频道。  
填入授权来源并通过检测后，频道才会出现。

## 本地运行

```bash
pip install -r requirements.txt
python scripts/main.py --mode daily
pytest -q
```

## 目录结构

```text
tv-live/
├── live.m3u
├── config.json
├── config-embedded.json
├── sources.yaml
├── sources.example.yaml
├── data/
│   ├── channels.json
│   ├── quarantine.json
│   └── report.md
├── scripts/
│   ├── common.py
│   ├── collect.py
│   ├── validate.py
│   ├── merge.py
│   ├── render.py
│   └── main.py
├── tests/
测试自动部署
└── .github/workflows/
    ├── daily.yml
    └── validate-pr.yml
```
