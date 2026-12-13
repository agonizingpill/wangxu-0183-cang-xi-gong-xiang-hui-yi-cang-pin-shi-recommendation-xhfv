# 舱隙 · 共享会议舱拼时推荐

群屿联合办公的前台按楼层表格找舱，空档被切碎、抢占冲突和高爽约楼层反复出现。合并相邻开放段，扣除在用预约，优先安排到场率高且剩余碎片短的舱，核销或爽约后重算下一轮。时间以同一运营日零点起的分钟表示。

服务处理共享会议舱连续空档组合，交付可兑现的跨时段会议用舱凭单。提供本机命令和 JSON HTTP 接口。示例数据是虚构的，业务时间取请求里的日期、序号或分钟值。

## 终端演示

使用 Python 3.11.2，仅需标准库。从工程根目录运行，直接执行 `python3 -m app demo` 即可重放 10 步请求。每行包含动作、输入与实际响应，遇到预期拒绝会继续。演示使用临时数据库，退出即释放。

```sh
python3 -m app demo
python3 -m unittest
# 已有 pytest 的开发环境也可以执行
pytest -q
```

在空的业务库写入第一条记录并查询变更，重复执行同一请求号不会二次提交。

```sh
python3 -m app release '{"pod": "A", "floor_no": 3, "seats": 4, "windows": ["540-570", "570-600"], "enabled": true}' --request-id start-1
python3 -m app records pods --id 'A' --history
python3 -m app changes --after 0
```

完整样例保存在 `examples/flow.json`。`python3 -m app --db data/sample.db seed` 在空库执行成功步骤，非空库会直接跳过。命令参数传 `-` 可读取标准输入。`--expected 0` 表示只允许新增，其他值须与当前版本一致。拒绝的命令输出错误 JSON 至标准错误并返回 2。

## HTTP 服务

```sh
python3 -m app serve --port 23522
# 或使用容器启动网关、业务服务和三个后台任务
docker compose up -d --build --wait
```

二选一启动。在另一终端演示首次调用，使用空库。

```sh
url=http://127.0.0.1:23522
curl -s "$url/health"
token=$(curl -s "$url/login" -H 'Content-Type: application/json' -d '{"role":"operator","password":"operator-demo"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -s "$url/actions/release" -H "Authorization: Bearer $token" -H 'Content-Type: application/json' -d '{"pod": "A", "floor_no": 3, "seats": 4, "windows": ["540-570", "570-600"], "enabled": true}'
```

|业务动作|命令与接口尾段|记录集合|主键|结果字段|
|---|---|---|---|---|
|舱位开放|`release`|`pods`|`pod`|原始字段|
|会议需求|`request`|`meetings`|`meeting`|原始字段|
|拼时空档匹配|`fit`|`suggestions`|`suggestion`|picks、starts、attendance_pct、pod_revs、meeting_rev|
|占用凭单|`hold`|`tickets`|`ticket`|meeting、begins、ends、status|
|到场核销|`settle`|`arrivals`|`ticket`|outcome|

具体字段和请求样例见 [接口说明](docs/commands.md)。viewer 可查当前记录、历史和变更。 operator 可以提交业务命令，admin 还可调用 `/seed`。本地演示密码依次是 `viewer-demo`、`operator-demo`、`admin-demo`。上线前修改 `SIGNING_KEY`、`VIEWER_PASSWORD`、`OPERATOR_PASSWORD` 和 `ADMIN_PASSWORD`，默认仅绑定回环地址。命令行假设操作者已具备本地数据库读写权限。

## 目录结构

```text
app.py  命令解析和进程入口
domain/  业务实体、规则和状态变化
  __init__.py  注册命令及记录集合
  pods.py  舱位开放的字段约束、存储和查询
  release_handler.py  舱位开放的命令校验与关联更新
  meetings.py  会议需求的字段约束、存储和查询
  request_handler.py  会议需求的命令校验与关联更新
  suggestions.py  拼时空档匹配的字段约束、存储和查询
  fit_handler.py  拼时空档匹配的命令校验与关联更新
  tickets.py  占用凭单的字段约束、存储和查询
  hold_handler.py  占用凭单的命令校验与关联更新
  arrivals.py  到场核销的字段约束、存储和查询
  settle_handler.py  到场核销的命令校验与关联更新
runtime/  服务运行和持久化
  validation.py, codec.py  字段校验、JSON 编解码和异常
  commands.py, storage.py, ledger.sql  事务、请求去重、版本日志和 WAL
  changes.py  增量游标和字段差异
  effects.py  按提交标识追踪关联写入和后续修订
  server.py, routes.py, security.py  HTTP 网关、请求路由和角色授权
  maintenance.py  更新计数、核对快照、原子备份
  scenario.py  独立演示和空库载入
examples/  flow.json 按执行顺序记录输入、业务结果和异常
tests/  unittest 业务分支、并发、HTTP、命令行和一致性测试
docs/  字段手册和运行维护说明
Dockerfile, docker-compose.yml, .env.example  镜像、服务和端口配置
requirements.txt, pyproject.toml  运行版本与依赖声明
```

`SERVICE_DB` 默认为 `data/service.db`，Compose 使用持久卷。`HTTP_PORT` 覆盖宿主端口。用 `docker compose down` 停止服务并保留数据。备份、权限与恢复步骤见 [运维说明](docs/operations.md)。
