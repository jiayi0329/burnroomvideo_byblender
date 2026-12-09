# 第4项：Room8 V15受控任务API适配

2026-12-09第7.1A补充：发布时V15冻结源码使用独立v15-runtime目录，后端源校验、组包及manifest绑定通过runtime_source_root定位；旧R3预检继续使用原project_root。独立目录损坏不静默回退。两套R1字节分别保留，严格SHA不变，不转换换行。包尚未部署，详见[发布审核单](ROOM8_V15_RELEASE_REVIEW.md)。

2026-12-09。本轮为本地实现与离线验证；没有部署、连接真实数据库/MinIO、提交GPU任务或改动V15视觉基线。第5项只读报告已补充，见[任务报告](ROOM_JOB_REPORT.md)；网页适配仍为后续步骤。

## 固定任务契约

复用`/api/room-jobs`，V15使用独立配置，不冒用旧`r3`：

| 请求字段 | V15规则 |
| --- | --- |
| `scene_code`、`asset_version`、`layout_version_id` | 从真实`GET /api/room-jobs/sources`选择登记记录；不硬编码数据库主键 |
| `room_id` | `Room8` |
| `style_preset` | `v15` |
| `preset` | `story18` |
| `camera_mode` | `storyboard`，固定5秒由局部切总览 |
| `baseline_id` | `room8-v15-18s-movie03` |
| `confirm_render` | 严格布尔`true`，必须先由用户明确确认 |
| `approval_job_id` | 不传或为null；旧R3审批不能授权V15 |
| `Idempotency-Key`请求头 | 持久保存并复用，符合现有键格式；网络超时不自动换键重发 |

固定18秒、24fps、1280×720、432帧，不接受客户端修改时长、帧数、材质、起火点、文件路径或任意参数。V15与R3字段混用返回422。旧R3的test/final、overview/closeup及正式档审批保持原规则，旧请求幂等指纹不因新增可选字段变化。

## 默认关闭与预检

`GET /api/room-jobs/options`新增`profiles.v15`，声明上述固定配置、`enabled`、`code_available`和`private_inputs_configured`；不返回私有目录。

服务端须同时满足原`ROOM_JOB_RENDER_ENABLED=1`、独立`ROOM_JOB_V15_ENABLED=1`、显式`ROOM_JOB_V15_INPUT_ROOT`及基线源码存在，才允许新V15提交。**本轮没有设置这些开关**。路径仅由服务端配置，必须是数据根内的真实目录；不能通过API上传或指定路径。开关开启不代替每次提交的文件预检。

每个新任务依次验证：登记来源与数据库绑定 → V15的75份源码/预设指纹 → 8份私有输入 → Room8资产/点位/candidate SHA → 原R3基础资产/设备/参考预检 → 工具可用与活动任务/GPU冲突。原GPU锁位置不变。

私有输入可以来自已持久归档的成功工程code目录，内容必须逐份SHA匹配。CPU打包先生成关闭授权的新包；只有固定请求、明确确认和服务器策略全部满足，才为该新任务写入授权并绑定控制文件SHA。原V15配置、历史任务快照和R3批准指纹不修改。

## 异步任务交接

1. 在原GPU锁内再次检查幂等与冲突，建立独立job、包和不可变配置快照。
2. 写入原请求索引及数据库现有JSON摘要，V15记录真实style与baseline；不新增表或迁移。
3. 启动现有`backend.cli.run_room_job`，子进程必须等待父进程释放锁后的`go`管道交接并核对PID。
4. 返回HTTP202及真实job_id，**不等待视频渲染完成**。
5. V15协调器复核服务器开关、预留签名、控制文件、来源和输入保护，启动隔离包中的已冻结`experiments.story18_runner`。
6. 引擎继续独立取得原GPU锁，检查进程/设备/实际NVIDIA渲染器、资源阈值与输入SHA，执行432帧及编码/完整解码。

同键同请求返回原job，即使开关随后关闭也允许查询复用；同键不同请求409。启动失败保留失败任务及索引，重复请求不再次启动GPU。失败后建立新任务需要用户重新明确确认，不自动换键。

## 查询、进度与视频

沿用现有接口：

- `GET /api/room-jobs?scene_code=…`：混合列出历史R3和新V15任务。
- `GET /api/room-jobs/{job_id}?scene_code=…`：V15返回baseline、配置SHA、实际状态、完成帧数/432、进度、耗时与错误码。
- `GET/HEAD /api/room-jobs/{job_id}/video?scene_code=…`：验证视频证据与字节后使用原Range实现，可播放/拖动及同源下载。

复用`created → preparing → rendering → encoding → awaiting_visual_review`及`failed/interrupted`状态，不另造状态机。进度来自worker实际写出的frames.jsonl；校验帧时钟、路径和NVIDIA记录后才计数，不按预计时长或日志文本推测百分比。未写完的末行暂不计入，错误时钟或软件渲染证据立即拒绝。

引擎完成后再次核对432帧指纹、快照/配置、ffprobe、完整解码回执与视频SHA，再发布该新job的独立MP4及现有格式的技术manifest。技术成功不等于视觉审核，新任务`human_acceptance=not_recorded`，不继承基线的用户确认。数据库摘要同步失败不销毁视频或自动重渲染。

`request_id/trace_id`沿用现有HTTP响应头与日志上下文，POST返回实际submission_trace_id，job_id用于刷新恢复。不暴露绝对路径、原始日志、私有JSON或签名URL。第5项新增GET /api/room-jobs/{job_id}/report，分组返回配置、进度、技术/人工状态、错误追踪与有限操作事件；它不是原始日志下载或审核写入接口。

## 代码与打包边界

- `backend/services/room_v15_service.py`：固定能力、预检、包授权、幂等预留和只读查询/视频证据适配。
- `backend/services/room_v15_runtime.py`：预留任务交接、隔离引擎调度、真实记录适配及失败保留。
- 现有API、服务及仓储仅增加V15分支；SQL和原引擎文件不改。
- 后端源码清单和build.ps1增加两份服务，防止旧R3接口因缺模块无法启动。**普通生产包没有自动携带实验源码/私有输入，V15仍不可启用**；必要的75份源码与私有输入交付、备份、回滚和服务器开关须另行部署审核。没有将实验目录全量加入生产白名单。

## 验证与未解决项

离线测试使用真实ASGI路由、临时文件、指纹/Range逻辑及进程/SQL/GPU替身；合成PNG头和视频字节不是真实渲染/解码证据。包含固定参数拒绝、默认关闭、指纹与源版本冲突、同键复用、锁释放后交接、策略撤回、真实记录适配、成功/失败视频发布及R3兼容性。

本机扩大后端回归仍受既有checkout字节问题影响：SQL工作区CRLF但Git blob为已批准LF；R1预设也只有换行差异。部分打包回归还受PowerShell执行策略阻挡。已只读诊断，没有改SQL、预设、Git设置、保护常量或系统策略；不能宣称全后端回归通过。V15/R3目标回归和冻结源验证结果见PROJECT_STATUS。

当前目标回归130项通过（20项V15后端、41项旧任务API、69项引擎与基线）。全后端184项为177通过、3失败、3错误、1 opt-in跳过。为核验新增服务的发布依赖，另在一次性临时夹具中使用Git已批准SQL/R1字节、仅子进程执行策略，实际构建/解包并导入后端，确认普通包缺实验源时V15关闭；原工作区文件和系统策略不变，该隔离检查不替代全工作区回归。

第4项没有真实API/浏览器/GPU联调，未验证当前服务器能运行迁移后的V15任务。第5项报告与第6项网页现已完成本地实现及离线验收，见[网页清单](ROOM8_V15_WEB.md)；真实服务更新与GPU测试仍需单独批准。
