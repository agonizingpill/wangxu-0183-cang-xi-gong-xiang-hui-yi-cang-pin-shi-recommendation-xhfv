# 舱隙 · 共享会议舱拼时推荐接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 舱位开放

`POST /actions/release`

请求字段为 pod (str)，floor_no (int)，seats (int)，windows (list)，enabled (bool)。首字段 `pod` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_pod`、`bad_window`、`wrong_day`、`no_window`、`has_hold`。

```json
{
  "pod": "A",
  "floor_no": 3,
  "seats": 4,
  "windows": [
    "540-570",
    "570-600"
  ],
  "enabled": true
}
```

### 会议需求

`POST /actions/request`

请求字段为 meeting (str)，headcount (int)，earliest (int)，latest (int)，duration (int)。首字段 `meeting` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `bad_range`、`duration_outside`、`bad_party`、`already_booked`。

```json
{
  "meeting": "m",
  "headcount": 3,
  "earliest": 540,
  "latest": 600,
  "duration": 50
}
```

### 拼时空档匹配

`POST /actions/fit`

请求字段为 suggestion (str)，meeting (str)。首字段 `suggestion` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注picks、starts、attendance_pct、pod_revs、meeting_rev。

常见拒绝代码包括 `missing_meeting`、`meeting_fulfilled`、`snapshot_frozen`。

```json
{
  "suggestion": "q",
  "meeting": "m"
}
```

### 占用凭单

`POST /actions/hold`

请求字段为 ticket (str)，suggestion (str)，pod (str)。首字段 `ticket` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注meeting、begins、ends、status。

常见拒绝代码包括 `no_offer`、`ticket_reused`、`duplicate_booking`。

```json
{
  "ticket": "t",
  "suggestion": "q",
  "pod": "A"
}
```

### 到场核销

`POST /actions/settle`

请求字段为 ticket (str)，minute (int)，arrived (bool)。首字段 `ticket` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注outcome。

常见拒绝代码包括 `already_settled`、`out_of_slot`、`too_early`。

```json
{
  "ticket": "t",
  "minute": 590,
  "arrived": false
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
