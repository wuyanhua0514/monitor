# 原生 Superset Monitor 体验环境

## GitHub Codespaces

1. 打开 [codex/codespaces 分支](https://github.com/wuyanhua0514/monitor/tree/codex/codespaces)，点击 Code → Codespaces，确认创建来源为该分支后新建环境。
2. 首次创建自动安装 Python 3.11 依赖，初始化独立的 Superset 元数据库，生成最近 30 天的模拟数据和 21 张图表。每次启动均自动运行 Superset。等待终端提示 Monitor ready。
3. 在 Codespace 终端执行 `cat native/password` 查看本环境的初始随机密码。修改密码后请使用最新密码，文件不会同步更新。打开 Ports 面板中 18088 的 HTTPS 地址，使用 admin 登录，再从 Dashboards 打开 Monitor。云端不读取 demo 中的密码或数据库。
4. 端口默认私有。给同事体验时请先创建独立的 Superset 用户，按需要授予数据集与看板权限，避免共享管理员密码。组织允许时优先选择组织内可见。改为 Public 会允许任何知道链接的人访问登录页。
5. 结束后在 [Codespaces 管理页](https://github.com/codespaces) 停止环境。下次打开同一个 Codespace 可继续使用。删除环境会丢失其中的本地修改，重要图表请先导出。

如自动启动失败，检查创建日志及 `native/server.log`。依赖安装完成后可在终端执行 `bash native.sh` 重试。检查服务可运行 `curl -fsS http://127.0.0.1:18088/health`。浏览器登录请使用 Ports 面板的 HTTPS 链接。

### 在已有 Codespace 中更新

在 `codex/codespaces` 分支的终端中执行以下命令。重启只针对当前工作区的 Gunicorn，保留已有账号、密码、数据和图表。

```bash
cd /workspaces/monitor &&
git pull --ff-only origin codex/codespaces &&
bash native.sh --restart
```

看到 `Monitor ready` 后，关闭旧登录页，从 Ports 重新打开 18088 的 HTTPS 地址，访问 `/login/`。如果仍出现循环跳转，检查 `grep -Ei 'csrf|referrer|POST /login/|GET /superset/welcome/' native/server.log | tail -20`。请勿分享密码、Cookie 或令牌。

## 本机启动

安装 uv 后在项目根目录执行 `bash native.sh`。打开[体验看板](http://127.0.0.1:18088/superset/dashboard/monitor-demo/)，演示账号为 `admin`，密码为 `123456`。仅供本机体验，请勿将此演示账号用于对外服务。可通过 MONITOR_PORT 指定其他本地端口。

首次启动会创建 Python 3.11 虚拟环境。Apple Silicon Mac 使用 environment 目录下的依赖快照和 SHA-256 校验文件，其他平台通过 requirements.txt 安装。快照包含第三方 Python 包及随包许可证，不包含 Python 解释器。首次安装解释器可能需要联网。

demo 目录提供固定的 DuckDB 模拟数据和 Superset 看板元数据库副本，不含本机操作日志。首次启动时复制到 native 目录并随机生成独立密钥。后续保存的图表和配置只写本地 native，不会自动同步到 GitHub。不要提交 native 目录。

## 体验路径

- 进入 Charts 新建图表，选择 Monitor DuckDB 的 main.dmcall_records_online。
- 选择 Table，将 Version 拖到 Dimensions，把 Connected Call Count 拖到 Metrics。在 Filters 中添加 Label IN A、C，Call Duration (s) > 10 和 Valid Conversation Turns >= 3。运行后通过 View query 查看 SQL。
- 默认 21 张图表按 Version 分组。选择多个版本时分别显示。需要跨版本合并统计时，在新图表中移除 Version 分组。独立体验环境没有 BotLab 页面上下文，Bot ID 需手选，默认包含两个 Bot。筛选器不承担权限隔离。
- 按 Label 分组搭配 Label Count，按 Call Duration Bucket 分组时，可直接复用 Call Duration Distribution 图表中的 COUNT(duration_bucket)。沿用示例卡片排除空分组。短通话率已在分子内限定秒数，用整图筛选时长也会改变分母。
- 在 SQL Lab 选择 Monitor DuckDB，执行 `SELECT * FROM main.dmcall_records_online LIMIT 10` 查看模拟明细。

## 在 Explore 查看统计筛选

打开图表的 Data → Filters。筛选条可能显示原始列名 intention，点击后对应 Label。

| 图表 | 原生条件 | 计算方式 |
| --- | --- | --- |
| 语音信箱通话数 | Label IN [G] | Connected Call Count |
| 非信箱接通通话数 | Label NOT IN [G] | Connected Call Count |
| 用户开口通话数 | Label NOT IN [F, G] | Connected Call Count |
| 平均时长、平均有效轮次、时长分布 | Label NOT IN [G] | 原子平均值或分桶计数，分布排除空桶 |
| 开口率 | Label NOT IN [G] | 分子另排除 F，分母为筛选后的接通通话数 |
| 5 秒、10 秒短通话率 | Label NOT IN [G] | 分子另限定秒数，分母为筛选后的接通通话数 |
| 标签分布 | Label IS NOT NULL | 按版本和标签计算数量与占比 |
| 语音信箱率、非信箱占比 | 保留全部接通通话 | 只对分子判断 G，避免同时过滤分母 |

## 数据口径

monitor.sql 在首次启动生成 30 个自然日的固定快照，每次拨打一行，模拟企业时区为 Asia/Shanghai。时间筛选按拨打开始日，跨轮样本归属相同日期。所有数据均合成。contact_id 用于名单去重，is_connected 表示接通。体验模型假设 G 为信箱、F 为非信箱未开口、A 至 E 为开口。平均时长和平均有效轮次指标直接取非空值，示例图表通过 Label NOT IN [G] 排除信箱，bill_sec 取人机通话时长。TTFT 与 TTFA 分别按延迟总和除以对应模拟样本数。E2E 按所有有效响应轮样本计算平均值及分位数。分母为零返回空值。

Explore 展示 14 个原子指标和 7 个维度。时长、有效轮次和 E2E 默认取平均值。优先通过原生 Filters 限定通话范围，分子专用条件保留在图表 SQL 中。其他计算方式（如 P95）可参考 monitor_metrics.py 中的表达式。底层 25 个字段保留在 DuckDB，手动同步物理表字段可能重新引入隐藏字段。monitor_seed.py 首次注册数据集和看板，重复启动保留编辑。原生 Superset 不加载 BotLab 的脚本和样式。此目录的初始化只适用于本地体验库。

## 核验

执行 `.venv/bin/python verify_metrics.py` 检查数据与指标。服务运行时可执行 `node verify.cjs`，优先使用本目录安装的 @playwright/test，未安装时使用 ../../rm+botlab-all/botlab2/apps/e2e 的 Playwright，配合本机 Chrome 检查初始示例看板。该测试依赖默认 21 张图表和默认筛选配置。
