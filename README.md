<div align="center">

# My TOEIC

**背托业单词** — 翻卡自评 · 间隔复习 · 话题词库

[![CI](https://github.com/kinopico-zhang/my-toeic/actions/workflows/ci.yml/badge.svg)](https://github.com/kinopico-zhang/my-toeic/actions/workflows/ci.yml)
[![License](https://img.shields.io/github/license/kinopico-zhang/my-toeic)](./LICENSE)
![Python](https://img.shields.io/badge/Python-3.13%20%7C%203.14-3776AB?logo=python&logoColor=white)
![Node.js](https://img.shields.io/badge/Node.js-22-3399CC?logo=nodedotjs&logoColor=white)
![OS](https://img.shields.io/badge/OS-Linux%20%7C%20Windows%20%7C%20macOS-0078D6)

![pylint](https://img.shields.io/badge/pylint-10.00%2F10-brightgreen)
![mypy](https://img.shields.io/badge/mypy-strict-2A6DB2)
![pytest](https://img.shields.io/badge/pytest-51%20passed-0A9EDC?logo=pytest&logoColor=white)

![ESLint](https://img.shields.io/badge/ESLint-passing-4B32C3?logo=eslint&logoColor=white)
![stylelint](https://img.shields.io/badge/stylelint-passing-263238?logo=stylelint&logoColor=white)
![html-validate](https://img.shields.io/badge/html--validate-passing-brightgreen)

</div>

> 从 [My Home](https://github.com/kinopico-zhang/my-home) 组合仓家族拆出来的独立仓:
> 账号体系 (登录/注册/账号管理) 内嵌在 `app/home/`, 单独 clone 本仓即可部署,
> 不需要组合仓。

<p align="center">
<img src="docs/screenshot-study.png" width="300" alt="学习卡片 · My TOEIC (演示数据)">
<img src="docs/screenshot-topics.png" width="300" alt="话题词库 · My TOEIC (演示数据)">
</p>

## 功能

- 🃏 **翻卡自评** — 卡片正面单词 + 音标 + 发音 (点喇叭即读); 点卡片翻面看
  中文释义和例句 (例句里目标词高亮, 附整句中文翻译); 自评「认识 / 不认识」
- 📦 **间隔复习** — Leitner 记忆盒子 (1/2/4/7/15/30 天): 认识升盒, 不认识
  回生词盒本回合稍后再见; 进度存服务端, 换设备清缓存都不丢
- 🗂 **话题词库** — 4885 词分三层: Barron's 商务核心 610 词 × 50 个
  商务话题 (会计、银行、合同、货运…) + 通用高频 2856 词 + 进阶高频
  1419 词 (按 COCA 词频 50 词一组), 每组进度一目了然
- 🌅 **每日节奏** — 每天默认 10 个新词按话题顺序发, 到期复习优先;
  连续学习天数打卡, 每日新词量可调 (1-50)

## 词表数据

词汇表随仓分发 (`app/toeic/vocab_data/vocab.sqlite`, 只读 SQLite 单库), 运行时不依赖任何外部
数据源。三层 (1.1.0 扩容起):

| 层 | 词数 | 来源 | 例句 | 发音 |
|---|---|---|---|---|
| Barron's 商务核心 | 610 × 50 话题 | [toeic-600-words-dataset](https://github.com/tranngocminhhieu/toeic-600-words-dataset) | 610 句整句人工翻译 | 随仓 mp3 |
| 通用高频 (四级口径) | 2856 | [english-vocabulary](https://github.com/zhenghaoyang24/english-vocabulary) | 热度最高双语例句 (89%) | 设备 TTS |
| 进阶高频 (托福口径) | 1419 | 同上 (与通用层去重后) | 同上 | 设备 TTS |

中文释义交叉 [ECDICT](https://github.com/skywind3000/ECDICT) (MIT);
通用/进阶层按 COCA 词频排序 (高频先背)。构建管线在 `scripts/`
(离线一次性, 不参与服务)。

## 快速开始

需要 Python 3.13+ (venv):

```sh
python3.13 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
cp .env.example .env      # 可全留空, 首启走 /setup 引导
./run.sh                  # 默认 8500; 有证书 HTTPS/HTTP 双开, 没证书明文
```

打开 `http://<host>:8500/` → 自动进 `/toeic`。账号库为空时登录页会带去
`/setup` 引导页: 注册第一个管理员就能开始背单词。

## 部署形态

- **独立部署**: 本仓自足 (内嵌账号层), `./run.sh` 即起
- **组合部署**: [My Home](https://github.com/kinopico-zhang/my-home) 以
  submodule 挂在 `apps/my-toeic`, 路由挂 `/toeic`, 共享同一枚会话 cookie
  与账号库 (组合仓装载前把 `MYTOEIC_DB` / `MYHOME_USERS_DB` /
  `MYHOME_SECRET_FILE` 指到共享位置)

## 环境变量

| 变量 | 默认 | 说明 |
|---|---|---|
| `AUTH_PASS` (`AUTH_USER`) | 空 (`admin`) | 首启种子 (不设则走 `/setup` 引导; 只在空账号库时种) |
| `MYTOEIC_DB` | `sqlite:///data/mytoeic.db` | 学习进度库 (词汇表随仓只读, 不落库) |
| `MYHOME_USERS_DB` / `MYHOME_SECRET_FILE` | `data/users.db` / `.session_secret` | 账号库与密钥 (组合部署时指共享文件) |
| `PORT` / `HTTP_PORT` / `HTTP` | `8500` / `8501` | 双端口; `HTTP=1` 强制明文 |

## 测试与质量门禁

```sh
./run_tests.sh      # 全部: pylint 10.00 / mypy 严格 / pytest 51 例
                    #       / ESLint / stylelint / html-validate / node --test
```

pytest 含 e2e 冒烟 (起真 uvicorn 打真 HTTP: 登录 → 页面 → 静态 → 音频 →
组队 → 判分), 三平台 CI 矩阵跑同一套。纯逻辑模块 (卡组重排/例句高亮)
带 UMD 尾巴供 `node --test`。

## 结构

```
app/main.py            独立装配: 内嵌账号体系 + /toeic 挂载
app/home/              共享账号层 (家族同款副本: 登录/注册/账号管理 + 中间件)
app/toeic/             背单词本体
  vocab.py             词汇表装载 (vocab_data/vocab.sqlite 只读 → 索引)
  store/               进度库: engine / models / srs 纯逻辑 / queries
  webapp.py            路由: 页面 + /api (summary/session/grade/topics/words/settings)
  changelog_data/      更新日志 (家族数据/代码分离惯例)
  static/              toeic.html + js/css + audio/ (615 mp3) + manifest + 图标
scripts/               离线构建: build_vocab.py (词表管线) / make_icons.py
tests/                 srs / store / api / vocab / wiring / e2e + js 单测
```

## 相关项目

| 仓 | 说明 |
|---|---|
| [My Home](https://github.com/kinopico-zhang/my-home) | 家庭自用 Web 应用组合仓 (本仓的组合宿主) |
| [My Tesla](https://github.com/kinopico-zhang/my-tesla) | TeslaMate 可视化工具 |
| [My Money](https://github.com/kinopico-zhang/my-money) | 家庭记账 |
| [My Music](https://github.com/kinopico-zhang/my-music) | NAS 曲库听歌 |

## 许可证

[MIT](./LICENSE) © 2026 kinopico (词表数据来源见上文, 各自遵循其开源协议)
