#!/bin/sh
# 运行全部测试与检查 (提交前全绿):
#   后端: pylint (app 严检 / tests 放宽仪式代码) / mypy / pytest
#   前端: ESLint (页面脚本+测试) / stylelint (CSS) / html-validate (页面) /
#         node --test (纯逻辑模块)
# 前端工具链版本锁在 package.json。独立 clone 先 `npm install` 自建
# node_modules; 从 My Home 组合仓的 apps/ 下跑时自动软链组合仓根的那份。
# tsc/c8 覆盖率门禁暂未带 (v1 无类型模块; 增设时记得与
# .github/workflows/ci.yml 同步 —— 两处必须一致, 历史上放宽列表不同步
# 红过 CI)。
cd "$(dirname "$0")" || exit 1
rc=0

# pytest 的 tmp_path 优先放内存 (/dev/shm): 测试的 SQLite 种子库全在
# 内存里跑, 不跟机械盘抢 IO; 没有就退回仓库目录。
if [ -d /dev/shm ] && [ -w /dev/shm ]; then
  mkdir -p /dev/shm/mytoeic-pytest
  export TMPDIR=/dev/shm/mytoeic-pytest
else
  mkdir -p .pytest-tmp
  export TMPDIR="$PWD/.pytest-tmp"
fi

# 静态检查: app 严检; tests 是 pytest 仪式代码 (fixture 形参/保护访问/
# 模块内导入), 单独放宽这几类 —— 4.0 没有 per-path-ignores, 只好两次调用
.venv/bin/python -m pylint app || rc=1
.venv/bin/python -m pylint tests --disable=W0613,W0212,R0801,C0415 || rc=1
.venv/bin/python -m mypy || rc=1

.venv/bin/python -m pytest tests -q || rc=1

# 前端工具链: 组合仓内跑 (apps/<name> 下) 时软链组合仓根的 node_modules,
# 相对路径统一; 独立 clone 由 npm install 自建
if [ ! -e node_modules ] && [ -d ../../node_modules/eslint ]; then
  ln -s ../../node_modules node_modules
fi
if [ ! -d node_modules/eslint ]; then
  echo "跳过前端检查: 没有 node_modules (npm install 后再跑)" >&2
  exit $rc
fi

FRONT="node node_modules/eslint/bin/eslint.js app/home/static app/toeic/static tests/js \
   && node node_modules/stylelint/bin/stylelint.mjs 'app/*/static/css/*.css' \
   && node node_modules/html-validate/bin/html-validate.mjs 'app/*/static/*.html' \
   && node --test tests/js/*.test.mjs"

sh -c "$FRONT" || rc=1

exit $rc
