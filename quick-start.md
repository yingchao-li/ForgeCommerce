# ForgeCommerce 快速上手

> **演示平台**：所有数据均为合成数据，无支付功能，与任何真实公司无关。

## 1. 启动（二选一）

### 方式 A：Docker Compose（推荐，需要 Docker Desktop）
```bash
./infrastructure/scripts/bootstrap-env.sh   # 生成 .env，所有密钥随机生成，不会提交到 Git
docker compose up --build
```
> 注意：这条路径已写好但**尚未被实际运行过**（开发环境没有 Docker）。如果失败，请看 `docker compose logs`，或改用方式 B。

### 方式 B：不用 Docker（推荐你用这个；这条路径已实际跑通）
唯一前提：已安装 [Homebrew](https://brew.sh)。其余（PostgreSQL 16、Node 22、Python 3.12、pnpm、虚拟环境、数据库、依赖、前端构建）都由脚本完成：
```bash
bash setup.sh
```
```bash
bash run.sh
```
- `setup.sh` 可以重复执行：已经完成的步骤会被跳过（再次运行约几秒）。首次运行需要几分钟（下载依赖 + 构建两个前端）。加 `--rebuild` 会强制重新构建前端。
- 如果 `apps/api/.venv` 的 Python 不是 3.12/3.13（比如你之前的 3.15），脚本会自动删掉并用 3.12 重建。
- 用你自己的 PostgreSQL：先 `export DATABASE_URL=postgresql+psycopg://用户@127.0.0.1:5432/库名`，再运行 `bash setup.sh`，它就不会安装或启动 Homebrew 的 PostgreSQL。
- 停止：`bash stop.sh`（PostgreSQL 保持运行）。日志在 `.run/*.log`。

> 说明：脚本在 Linux 上做过完整验证（含重复运行、启动、14 项冒烟检查、停止）。**macOS 专有的部分（`brew install`、`brew services`、`createdb`）我没法在 Mac 上执行过**，如果这些步骤报错，请把输出贴给我。
> 另外，macOS 的 zsh 不把 `#` 当注释，所以文档里的命令块都不带注释，请一块一块复制。

## 2. 地址

| 服务 | 地址 |
|---|---|
| 客户门户 Storefront | http://localhost:3000 |
| 管理后台 Admin | http://localhost:3001 |
| API 文档 | http://localhost:8000/docs |
| ERP 模拟器 | http://localhost:9000 |

## 3. 登录（无需密码）

在登录页点选演示角色：

| 角色 | 能做什么 |
|---|---|
| Buyer · Company Alpha | 浏览目录、看 Alpha 合同价、建 RFQ、下单 |
| Approver · Company Alpha | 审批同事提交的报价（不能审批自己的） |
| Company Admin · Company Alpha | 管理本公司用户与角色 |
| Buyer · Company Beta | 另一个租户，价格不同，用于演示租户隔离 |
| Platform Operator（仅管理后台入口） | 订单、库存、ERP 监控与故障注入、审计日志 |

## 4. 三分钟演示三个核心场景

**A · 并发抢最后一件库存**
1. 两个浏览器窗口，分别以 Buyer Alpha 与 Buyer Beta 登录。
2. 都搜索 `FC-DEMO-LAST-UNIT`（库存仅 1），加入购物车，填好地址。
3. 几乎同时点 *Place order*：一个成功，另一个收到 “Not enough stock”。

**B · ERP 故障与恢复**
1. 以 Platform Operator 打开管理后台 → *ERP Integration Monitor* → 故障模式选 `http_500` → *Apply fault*。
2. 以 Buyer Alpha 下一个订单：订单被接受，ERP 状态显示 `retrying`（订单不会丢）。
3. 回到后台点 *Restore healthy ERP*：订单自动重试，最终变为 `synced` 并拿到 ERP 编号。

**C · 跨租户价格安全**
1. 分别以 Buyer Alpha、Buyer Beta 搜索 `KD-FC-0750`：同一商品，价格不同（各自合同价，由服务器计算）。
2. 用 Beta 的身份访问 Alpha 的订单/合同 → 404 / 403。

**完整流程**：Buyer 把购物车 *Create RFQ* → *Submit for approval* → 用 Approver 登录 *Start review* → *Approve* → 回 Buyer 在报价页 *Convert to order*。

## 5. 命令行验证（无需浏览器）
栈已启动时，运行 14 项真实 HTTP 检查（会先重置演示数据）：
```bash
apps/api/.venv/bin/python tests/smoke/live_smoke.py
```
后端 136 个测试（需要一个空的测试数据库）：
```bash
createdb forge_test
cd apps/api
TEST_DATABASE_URL=postgresql+psycopg://$USER@127.0.0.1:5432/forge_test .venv/bin/pytest -q
cd ../..
```
前端单元测试：
```bash
cd apps/storefront && npm test && cd ../admin && pnpm test && cd ../..
```
浏览器端到端测试（Playwright，**尚未运行过**，栈需已启动）：
```bash
cd tests/e2e
npm ci
npx playwright install chromium
npx playwright test
```

## 6. 重置演示数据
管理后台 → *Settings* → Reset demo data；或 `cd apps/api && .venv/bin/python -m forge_api.seed --reset`。

## 7. 常见问题
- **`Connection refused`（5432）/ `build ... first`**：没有先运行 `bash setup.sh`。
- **API 启动即退出**：`JWT_SECRET` 必须 ≥ 32 字符（`local-stack.sh` 与 `bootstrap-env.sh` 会自动生成）。
- **前端显示 “API is not reachable”**：确认 API 在 8000 端口运行。前端现在通过自己的 `/api/v1` 同源代理访问 API（Next.js rewrites，构建时指向 `http://127.0.0.1:8000`），所以浏览器只需要能访问 3000/3001。
- **第二次跑场景 A 失败**：最后一件库存已被消耗，先重置演示数据。
- **更多**：架构与 ADR 见 `docs/`，测试结果与未验证项见 `docs/testing/TEST_REPORT.md`。
