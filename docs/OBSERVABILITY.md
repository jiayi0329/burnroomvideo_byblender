# 操作日志与执行追踪

场景导入v2本地联调：本机代理继续记录frontend.vendor_cloud的HTTP结果、耗时、trace/request上下文，白名单新增v2进度/最近记录/原键摘要恢复；不记录原键、授权或签名URL。后台恢复沿用scene.import/recover_submission及scene.import.database/recover_submission，GET恢复不触发提交或工作器。相关离线测试覆盖只读恢复、脱敏、路由限制和无重复POST；尚未宣称真实生产v2操作日志或持久化验收通过。

2026-12-17本地云端源验证恢复准备：vendor.local_validation/bind_manual_recovery_evidence记录原失败、成功只读诊断及原标记的绑定过程（日志只记阶段/结果/耗时/上下文，不写凭证/URL）。新计划保留证据SHA和previous_root_cause_confirmed=false；已测试记录保持、部分源数据/失败诊断/场景变化及证据变化阻止恢复，不宣称原厂商故障已修复。

2026-12-17厂商拒绝定位：vendor.api.diagnose按固定getSceneList/getSceneObj/getScenePointInfo阶段记录时间、结果、耗时和trace，遇拒绝不继续下一接口。结构化报告保存白名单接口/HTTP/业务码/success及分类hint，拒绝正文和授权/签名URL不落盘；补测一次调用、失败日志及秘密不泄露，未宣称实际根因已确定。

2026-12-17选定场景源文件本地验证：vendor.local_validation的prepare_selected_scene/validate_actual_source_bundle和共享vendor.cloud/fetch_scan_bundle、resolve_model_and_points、download_verified_host_files、package_source_bytes沿用JsonlSink/trace。独立计划绑定来源、预览图和代码SHA；本地候选报告与单次标记保留，不登记渲染任务。离线检查成功/失败、证据变化停止及重复执行阻止；不记录授权或签名URL，尚无真实三维下载结果。

2026-12-17场景选择预览CLI：vendor.cloud.preview的query_panorama_links、download_limited_panorama_images、write_offline_gallery复用JsonlSink/trace和阶段时间结果；不记录授权、原始响应或签名URL，保留有限图片SHA及头部尺寸，不冒充浏览器解码。离线回归含失败一次即停、日志关联和敏感值不落盘；真实预览图尚未获取。

2026-12-17厂商真实只读预检工具：vendor.cloud.probe/list_authorized_scenes与inspect_explicit_scene_metadata沿用JsonlSink及trace上下文，复用厂商读取阶段，不创建导入任务。报告不保存授权、原始响应、签名URL或整页场景名称；输入空/非交互环境会在请求前终止。离线回归检查成功/失败关联、敏感值不落盘及失败不重试；尚未使用真实授权执行。

2026-12-17云端扫描导入：复用vendor.cloud的list_scenes/inspect_scene/import_scene/read_import及resolve_model_and_points、download_verified_host_files、package_and_register_scan阶段；原model.asset的登记/上传标记/校验日志继续关联trace/request，frontend.vendor_cloud记录代理HTTP结果及耗时。失败不记录异常正文、厂商响应、原键、Authorization或签名URL。离线回归核验成功/失败关联日志及敏感字段不泄露；尚未配置真实授权、真实调用或验收生产日志。

2026-12-17删除专用执行器：复用`model.asset.delete`的readonly_inspection、prepare_execution_review与approved_single_delete_and_reclose阶段JSONL。远端沿用窗口阶段时间/结果/耗时与HTTP关联编号，DELETE只记录固定操作和请求上下文，不记录文件正文或旧上传键。真实只读核验、计划、执行回执和未知结果各自保留；单次标记不删除，响应不明也不重试。当前离线测试通过，未执行远端删除。

2026-12-17单个测试GLB登记删除审核准备：复用operation_logging的`model.asset.delete_review/prepare_only`，本地JSONL记录trace、阶段、结果和耗时，不记录旧上传原键。6项离线回归含成功/失败事件；工具仅生成审核草案，不发SSH、DELETE或环境切换，不宣称真实删除日志已验收。

2026-12-15 CPU构建：复用model.build的submit_cpu_build/read_task/list_tasks/read_report/run_cpu_build及输入核查、Blender子进程、输出复核阶段，子进程继承trace/request/job上下文。代理新增frontend.scene_build并持久记录请求结果/耗时；私有launcher/blender日志保留，报告记录实际资源及SHA。测试验证成功/失败关联ID与原键/请求正文不入公共日志，未宣称真实构建/生产日志已验收，见[说明](MODEL_SCENE_BUILD.md)。

2026-12-15空间上下文续批：沿用model.spatial增加read_uploaded_points/check_height_points_and_ignition/save_context_review/list_context_reviews/read_context_review阶段，真实上下文与耗时写入日志及报告；不记录点位/配置正文或原键。回归覆盖成功/失败关联ID，未进行生产日志验收，见[说明](MODEL_SPATIAL_CONTEXT.md)。

2026-12-15空间处理：复用`model.spatial`的validate_and_preview/save_configuration_and_clip/list_versions/read_processing_report阶段及`frontend.spatial_operation`代理日志，关联请求编号、结果、耗时和失败。报告保存真实trace_id/request_id及源/配置/输出SHA，不记录原提交键和边界正文；离线回归验证成功/失败日志，未宣称生产日志验收。见[空间处理说明](MODEL_SPATIAL_PROCESSING.md)。

2026-12-14上传资产第一批：后端复用`model.asset`的reserve_upload/begin_upload/stream_bytes/validate_received_file/list_registered/delete_registered_asset阶段，状态记录保留真实last_trace_id/last_request_id和更新时间。新代理复用requestLog结构，区分frontend.asset_upload/read/delete并只传递白名单头，记录成功/失败与耗时，不记录文件正文、原键、凭证或签名URL。资产生命周期独立于原渲染任务状态，不改GPU锁。新回归覆盖成功/失败日志、无SQL/GPU调用、上传删除互斥及未完成登记；没有宣称可信浏览器按钮上报或生产日志验收完成。

2026-12-14受控参数批次1：配置核对API复用`room.api.v15_controlled/configuration_preflight`阶段日志，本机代理记录`frontend.parameter_preflight`并传递trace/request编号；不记录参数正文、签名URL或凭证。滑块/重置复用浏览器recorder，仍不宣称可信持久按钮上报。新增离线测试覆盖核对成功/失败事件、耗时、关联ID及不创建任务；真实服务日志尚未验收。

第7.1C㉕：browser_task复用room.v15.browser_task的GET/准备/获批环境阶段JSONL、trace及单次标记，默认仅准备。旧reservation仅读取SHA，无原键；窗口不包含任务POST。新增11项离线测试覆盖成功/失败日志、旧记录不变、九/十份Compose与未知结果不重试。实际前端可信持久上报仍未接入，不把新审核工具当作已实现全链路监控。

第7.1C㉒：execution_deploy沿用既有应用更新载荷，复用room.v15.execution_deploy阶段JSONL及trace，单次标记、实际部署/回退回执与未知结果分开保存；本地额外核验更新后Compose精确为原八份加新镜像覆盖。新增8项离线测试含成功/失败日志，不代表真实部署或回退已执行。

第7.1C⑲：execution_trial复用room.v15.execution_trial阶段JSONL/trace，固定新备份本地和服务器原字节两份SHA；准备计划与单次请求/未知结果分开保存，远端沿用阶段及build/CPU日志。7项新离线测试覆盖默认不SSH、门禁、漂移、未知结果和成功/失败日志。未执行真实候选试跑。

第7.1C⑱：execution_backup复用room.v15.execution_backup的validate_materials/approved_backup_ssh及trace，保存单次请求、真实备份回执或outcome-unknown，失败不重试、不打印原始stderr。6项新增离线测试覆盖成功/失败关联日志及门禁；本地核验不冒充已执行备份。

2026-12-13第7.1C⑰：execution_review新增显式关闭回执/SHA的本地绑定，沿用原validate_or_prepare阶段与trace日志；生成仅审核的备份请求和载荷，复用既有备份日志机制。实际关闭窗口回执已核验，本轮未执行新备份或CPU试跑。

第7.1C⑰：execution_review默认仅本地材料，显式--inspect-runtime才执行只读SSH；复用room.v15.execution_review阶段JSONL及trace，保存独立runtime.json或inspection-unknown.json。远端只返回白名单开关状态、镜像/Compose及SHA，不输出完整环境、私有正文或原异常文本；失败不自动重试。独立CPU载荷复用冻结prepare及原日志，尚未真实执行。

第7.1C⑯：V15运行适配层新增prepare_external_execution与collect_engine_evidence阶段，复用room.api.v15的trace/request/job上下文及JSONL，记录成功、失败和耗时。独占工作区回执仅留私有任务目录，公开API不输出工作区路径；仅在真实完整帧记录和SHA校验后更新原有进度，无额外状态机。离线回归覆盖阶段成功/失败及目录、复制、记录回退失败，不代表新远端日志验收。

第7.1C⑬：new_window复用trace/阶段/JSONL，原窗口远端回执不变。本机单键保留不是任务状态机，代理拒绝第二键时沿用frontend.test_submit失败JSONL；集成测试确认不请求上游及日志不含原键。窗口7项/相关21项、前端55项单元和5项离线浏览器通过，不代表真实新GPU链路已验收。

第7.1C⑫：pending_export复用浏览器recorder，可信持久上报仍未接入；pending_review复用JSONL关联trace/阶段，并向只读GET传递trace。导出不包含原幂等键、不写localStorage，不生成任务；CLI仅在显式--inspect-key时SSH，默认阻塞草稿。新增前端/工具回归不代表原浏览器或服务器索引已核验。

第7.1C⑨：patch_deploy复用trace/JSONL，远端仅应用更新阶段、只读HTTP request_id与受控回退写独立回执，未知结果保留标记不重试。12项新专项含成功/失败日志和回退门禁；没有真实新部署或GPU日志证据。

2026-12-11第7.1C⑧：备份核验阶段细分，远端回执SHA不匹配时只输出实际/预期SHA；本地和远端回执字节表示分别校验，结果关联两份SHA。44项相关回归通过，旧失败和执行标记均保留；未新建真实试跑结果。

第7.1C⑧：patch_trial复用trace/阶段JSONL，本地保存计划、请求、真实回执或未知结果标记；远端CPU载荷保存阶段、build/CPU日志及结果。9项新专项覆盖失败、超时、门禁和单次保护；真实CPU日志尚未产生，不把测试夹具当运行证据。

第7.1C⑦：room8_v15_patch_backup复用operation_logging关联trace及approved_backup_ssh阶段，保存请求、回执及未知结果标记；失败不重试，错误摘要仅白名单阶段/类型/退出码。6项专项覆盖成功/失败日志，尚无真实备份运行记录。

第7.1C⑥：patch_materials仅本地prepare_only，复用trace及JSONL；新材料逐文件SHA，CPU载荷使用隔离容器/tmp日志。7项材料专项含成功操作日志、原GPU/网络隔离与六份Compose顺序回归。没有新增状态机或宣称远端试跑完成。

第7.1C⑤预检补记：只读载荷失败报告增加固定error_code、failed_stage、command_exit_code及白名单probe_error_code；不输出stderr、私有正文或原始异常文本。11项专项含载荷错误脱敏及活动门禁回归。

第7.1C⑤：room8_v15_patch_review复用operation_logging，记录prepare_patch与inspect_readonly的trace/阶段/耗时/结果；只读检查失败停止、不自动重试，输出不含远端环境或签名资源URL。7项专项含成功/失败日志回归，未宣称新部署或任务链路通过。

第7.1C：任务准备与环境窗口工具复用operation_logging，关联trace_id及阶段、结果、耗时和失败；远端返回窗口回执，SSH结果未知时保留本地标记并禁止盲重试。专项测试覆盖日志与失败路径；未新增日志服务，未宣称新GPU任务已执行。

2026-12-09第7.1A：room8_v15_release复用operation_logging记录Git归档、标准CPU打包、隔离组装、导入、最终解封校验及显式SSH只读探测；关联trace/阶段/耗时/失败，测试覆盖拒绝与不重试。未部署，不新增日志服务，也不读取远端环境变量或私有JSON正文。证据及剩余条件见[中文审核单](ROOM8_V15_RELEASE_REVIEW.md)。

2026-12-09第6项：网页消费第5项报告的有限协调器事件，明确区分submission与report_request追踪，未记录的字段不补造。新增report GET及V15固定POST继续复用本机代理脱敏JSONL/上游ID传播，POST保留既有frontend.test_submit事件名。浏览器按钮可信上报、授权日志查询仍未落地；离线日志/流程回归不等于真实GPU链路验收。见[网页边界](ROOM8_V15_WEB.md)。

更新：2026-11-12，2026-11-16补充本机前端只读代理。公共组件、API中间件、主要CLI及Room8任务接入已实现并离线验证；3be7124完成远端HTTP与Room8单帧GPU关联日志最小验收，证据见[发布记录](RELEASES.md)。前端现已只读接入真实资源，但尚无可信按钮上报或授权日志查询；不能宣称完整按钮日志闭环已验收。

## 已实现的范围

| 入口 | 记录与关联 | 仍有边界 |
| --- | --- | --- |
| backend.api.main全部HTTP请求 | 请求开始、响应完成、状态码、路由模板、UTC时间与单调耗时；覆盖404/422/503/500与取消 | 不记录请求体、查询字符串、Authorization或响应内容；不新增业务API |
| 主要后台阶段 | catalog读取/分享，Legacy下载、时序、启动、后台守护及发布 | 旧文本/Blender第三方日志不是本组件输出；没有改写历史记录 |
| catalog CLI | import_rooms的输入核验/显式apply、check_catalog、database显式迁移；包含参数拒绝、返回非零和异常 | 不自动执行导入/迁移；--help不写日志；诊断tools未全部接入 |
| Room8产物登记CLI | register_room_assets的本地清单、数据库绑定、私有桶、上传回读、事务阶段与失败/耗时，关联原job_id；功能已远端验收 | 本次未单独提取完整trace或远端失败注入；登记回执不替代渲染状态 |
| 新版任务API | 57b53f1已部署并生成GPU短片，响应trace及启动日志job/attempt可见；HTTP→CLI→worker结构化关联已有离线测试 | 尚未提取服务/attempt完整操作JSONL；真实前端及远端故障日志未验收 |
| Room8启动器 | CLI、预检、冲突检查、job/attempt、Blender启动、编码、ffprobe、完整解码及失败 | 复用原状态、逐帧manifest、timing/GPU文件，不另建状态机 |
| Blender动画worker | 继承关联上下文、准备阶段、worker总耗时、每24个输出的轻量进度事件 | 不复制完整逐帧记录；真实GPU单帧及准备/worker/attempt关联已验收；静帧/裁切入口未统一接入 |
| 时间线CLI | 从JSONL生成单trace/job的JSON摘要及可选Markdown文档 | 本地/维护工具，不是公开日志API；无前端、鉴权、告警或集中监控集群 |

业务Python不import bpy；公共标准库组件位于render_engine/jobs/operation_logging.py，Backend依赖它，不让Engine反向依赖Backend。导入模块不创建日志目录或连接服务。

## 文件与写入策略

| 日志类型 | 默认位置 |
| --- | --- |
| API、CLI、创建任务之前的事件 | `<project_root>/data/logs/operations/`，生产安装通常为`/app/data/logs/operations/` |
| 自定义服务日志目录 | 可选环境变量`OPERATION_LOG_ROOT`；不需要修改现有env才能使用默认值 |
| 新版Room8任务事件 | `render_jobs/<run_id>/attempts/<attempt_id>/operations/` |
| 逐帧/GPU/视频技术证据 | 继续使用已有manifest、gpu_metrics、timing_report、video_receipt，不复制进请求日志 |

分片命名为`YYYY-MM-DD-<pid>-<process_token>-<part>.jsonl`。按UTC日期及单文件50MiB轮转；每个进程写独立文件，线程通过进程内锁追加单行，避免多个worker共写一个文件。文件创建权限在Linux请求0600，Windows遵从目录ACL；不是分布式锁或防篡改审计库。

默认不自动删除任何历史日志。建议先保留14天服务日志、将交付任务日志随任务归档，具体容量/保留期由维护者安排；自动清理尚未实现。完整安装目录及数据盘挂载保持原状，`data/`不入Git。日志普通写入失败时保留业务结果与原异常，标准logging向stderr输出不含路径/异常正文的告警，同一进程最多每60秒一次；日志缺失不能解释成执行成功。

## 字段与关联

| 字段 | 实际含义 |
| --- | --- |
| schema_version / event_id / pid / ts | 模式1、事件唯一ID、当前进程、UTC ISO时间 |
| trace_id | 一次操作的关联ID；HTTP接受格式合规的X-Trace-ID，否则生成；CLI生成新ID或复用已有受控上下文 |
| request_id | 每次HTTP请求新生成，轮询不复用请求ID；响应返回X-Request-ID和X-Trace-ID |
| span_id / parent_span_id | 请求、CLI及阶段的父子关系；后台线程与子进程显式传递 |
| operation / stage / event | 动作、阶段和start/success/failure/cancel/accepted/progress；accepted不等于任务成功 |
| method / route / status_code | HTTP方法、路由模板、HTTP结果；未命中路径写unmatched，不记录原始路径 |
| scene_code / room_id / asset_version / job_id / attempt_id | 可用且格式校验后的业务上下文；未知字段缺省，不伪造数据库身份 |
| duration_ms | 本进程perf_counter得到的阶段耗时；开始或进度事件可无此字段 |
| error_code / error_type / exit_code | 有限错误分类、异常类型或退出码；不记录异常正文/任意参数 |
| completed_outputs | 轻量进度计数；完整逐帧依据仍是render_manifest |

外来ID限制为1–96个ASCII字母数字及`_.:-`，拒绝空白/控制字符/URL。其余字段采用允许列表、类型和长度限制；没有认证就不记录虚构actor。API响应成功仅表示HTTP结果，业务返回failed的阶段单独记录失败；awaiting_visual_review不等于人工通过。

响应耗时截至最后一段响应body发送完成，不包含之后的Starlette后台任务；后台阶段单独计时。若响应后任务出错，记录http.background失败，保留原HTTP响应结果。请求取消、流式响应失败与未完成响应分别记录；不跨机器相减时间，不将嵌套span耗时相加当作任务总耗时。

Legacy后台守护使用copy_context传递上下文。Room8通过BURNROOM_OPERATION_CONTEXT向子进程传递允许字段；worker在自己的进程分片写入同一attempt目录。重试保留同一job但创建新的attempt与CLI trace，不改写先前事件。新的日志模块纳入29份引擎源码/预设保护；旧28/40文件及V1任务只能用原版本续跑，不能修改旧快照或改签。

## 如何查看（本轮不需启动渲染）

在已有依赖的本地PowerShell中，查看命令帮助不会调用服务：

```powershell
python -m backend.cli.log_timeline --help
```

已有服务日志下载到本地后，替换示例TRACE_ID查看一条操作；输出文件必须不存在：

```powershell
python -m backend.cli.log_timeline --logs .\data\logs\operations --trace-id TRACE_ID --output .\release\out\operation-timeline.md
```

远程SSH、现有Compose目录中，已部署新代码可查看已存在的任务（不启动新任务）：

```bash
docker compose exec -T app-server python3 -m backend.cli.log_timeline --logs /app/data/SCENE/rooms/Room8/render_jobs/JOB/attempts/ATTEMPT/operations --job-id JOB
```

SCENE/JOB/ATTEMPT均需替换为实际值；历史任务没有operations文件则无法反推完整追踪。跨服务与任务查询可以用相同trace_id分别读两个目录，不需要合并或移动原始日志。WinSCP只负责下载JSONL/Markdown报告。

时间线只读取命名匹配的操作分片、重新应用字段白名单，忽略损坏/未写完行并报告数量。默认最多展示5000条（上限20000），截断明确标记；不会改写源日志或覆盖既有Markdown。HTTP摘要只统计所选事件里的已结束请求，给出数量、失败/取消率、平均和P90，缺数据为null，不能把截断子集当全站指标。

## 测试与后续验收

本地离线测试使用临时JSONL、进程/Blender替身和进程内TestClient，不启动服务器或调用真实外部API。新增tests/backend/test_operation_logging.py及tests/engine/test_room_operation_logging.py，覆盖脱敏、ID校验、父子span、线程/进程隔离、轮转、HTTP成功/拒绝/异常/取消/流式响应、响应后任务、CLI退出、日志失败、Room8输出隔离及子进程传递。

前端下一阶段再实现按钮动作的关联ID、请求、后台阶段及结果/播放上报；前端输入视为不可信。11月12日最小验收证明HTTP和单帧GPU任务能写入并关联日志；11月13日API已实际生成4秒短片，但未提取完整结构化日志链，失败恢复未远端演练。真实导入及首批产物登记的完整trace也未单独提取；磁盘保留和真实前端仍待验收。日志不是鉴权、数据库审计或共享服务器全局调度器。

2026-11-13新版任务API已本地接入：request_operation、注册来源核验、任务预留/进程握手、launcher_exit及数据库摘要同步复用公共stage。HTTP trace/request通过BURNROOM_OPERATION_CONTEXT传入独立CLI，再进入原Room8 attempt/worker。轮询和视频查询绑定scene/room/job；同键重试返回submission_trace_id指向原创建操作，当前HTTP仍有独立request_id。api_launcher.log为本任务子进程输出，操作JSONL继续分进程存放；不输出请求正文、幂等键明文、数据库错误正文或签名URL。视频流异常由现有ASGI中间件记录。离线测试覆盖这些关联和失败脱敏；尚未远端提取新API完整trace或验收前端按钮。

同日远端核心路径验收：响应trace_id/submission_trace_id=room8-api-test-57b53f1-01、首次request_id=91c85a8b63864606bc035714336a6596，file_job_id=20261113T125240Z_20263360，启动日志attempt=20261113T125240Z_6a2e5d，技术完成80.125秒。该时间来自任务timing摘要，不是HTTP耗时，也不能把嵌套span相加反推。上述响应和文本日志不替代服务/attempt操作JSONL的完整trace核验；具体证据范围见[RELEASES](RELEASES.md#2026-11-13-新版room8任务api部署与短片验收)。


## 2026-11-16：本机前端只读代理

frontend/local/readonly-proxy.ts作为JS开发适配器，将读取结果按既有schema字段写入项目data/logs/operations的独立JSONL分片，包含UTC时间、operation、stage、event、duration_ms、trace/request关联及有限error_code。HTTP X-Trace-ID继续传到原后端，沿用后端公共日志；不修改Python operation_logging或原状态机。路径、query、签名、凭证、原始点位/正文和异常原文不写入代理事件。

frontend/src/features/resources/contracts.test.ts覆盖路由拒绝、响应类型/坐标边界和日志脱敏；原有client/operations回归继续覆盖时间、耗时、关联及失败。真实浏览器验收仅做GET/HEAD和已有文件读取，未提交新任务。代理JSONL落盘不等于按钮→GPU全链路验收，浏览器操作可信接收、存储查询与鉴权仍待实现。

## 2026-11-17：只读空间摘要

room_jobs路由传递scene/room/job上下文，room_spatial_context复用operation_logging，记录room.spatial的read_context及verify_snapshot、verify_asset、verify_membership、recheck_fingerprints的start/success/failure、耗时和父子关联。只返回有限错误码，不记录JSON正文、原始路径、原点位/多边形、review、签名URL或凭证。合成HTTP测试覆盖成功与失败的trace/job/阶段/时间/耗时及脱敏；未部署或宣称真实服务器摘要日志已验收。
2026-12-09本地补充：V15 API沿用HTTP请求上下文和旧任务预留/交接日志；新增room.api.v15的输入预检、包组装、受控引擎执行、实际帧进度与结果校验阶段。trace/request/job标识传入隔离引擎，失败保留有限错误码、类型及原日志；不公开私有路径或原始日志，不把进度估计或console当真实监控。离线成功/失败/幂等日志断言已覆盖，未进行真实V15 API/GPU关联验收。
2026-12-09第5项补充：room.api.report记录报告读取关联/阶段/耗时和失败，不记录私有文档。新V15协调器复用JsonlSink写本job的operations分片，公开接口只投影最近40条受限事件（最多8分片、每片尾64KiB），过滤其他job/scene、自由正文、路径/凭证和无效行；不是完整原始日志查询或全站监控。新提交持久化实际request_id，报告分开原提交与本次请求ID，历史缺ID不生成替代。单元测试覆盖只读、脱敏、截断和失败上下文；无真实V15 API/GPU日志验收。
