# 第1阶段：场景码导入后台契约与存储设计

2026-12-22，设计基线，尚未实现、迁移或部署。范围仅为厂商场景码导入、进度、文件检查和最近5次记录；不开放ZIP上传、模型预览、房间处理或火灾渲染。

## 本地实施进度

第二批本地实现：新增`scene_import_service.py`、`scene_import_worker.py`、`api/scene_imports.py`及显式CLI`run_scene_import`。v2提交202，仅事务预留；读取/最近5条不启动工作器。工作器单次领取、独立进程、600秒监督、8GiB地址空间限制、10秒lease心跳，超时杀本次进程组并尝试安全终止原任务；过期lease转interrupted，不自动重新下载。复用原下载安全校验，增加可选真实字节/文件事件回调，旧调用签名兼容；进度约每秒/1MiB节流，文件切换及完成即时更新。生成点位和manifest计入文件清单，逐文件校验、私有对象上传回读、最后数据库事务发布。新开关DK_CLOUD_V2_ENABLED默认0，SCAN_IMPORT_BUCKET必须显式配置；旧接口保留，网页尚未切换v2。canonical打包清单、main路由及迁移后的应用角色授权已更新，无启动时自动迁移或工作器。68项离线回归通过，其中10项v2 API/工作器专项；PostgreSQL及MinIO均为替身，未执行真实迁移、上传或下载，不能标记生产闭环完成。

部署时仍需明确配置外部进程管理器定期/持续调用独立worker；本轮未安装或启动后台服务。完成版本数据写入新扫描版本表，不自动转换旧文件登记的资产ID或复用Room8处理接口；后续第2阶段须适配新的版本来源。下一步为网页显式v2能力门禁、后台最近五条、真实进度轮询和文件状态联调，仍先做离线检查，生产启用另审。

2026-12-22已实现第一批基础层，未连接真实存储：新增`002_scene_imports.sql`三张表及约束/索引，旧001不改；`scene_import_repository.py`实现事务幂等预留、最近五条、安全读取、lease领取、单调进度、文件证据登记、失败/中断及最终原子发布。发布核对完整文件集和已验证存储证据，复用scenes/assets，不覆盖原场景名，不写空间表。`scan_objects.py`实现独立对象键、安全路径、已配置私有桶检查、同一打开文件验证上传、已有对象只核验及版本绑定回读SHA。backend.paths纳入新文件及迁移，不运行迁移。39项专项及既有导入离线回归通过，其中14项为新存储专项；测试使用SQL连接替身和MinIO流替身，不是PostgreSQL语法/事务或真实MinIO验收。v2接口、受监督下载工作器、进度节流及前端后台历史替换尚未实现。下一批先实现工作器/API及全链路离线测试，再准备隔离真实数据库/对象存储审核，不能直接打开生产导入。

## 已核对现状

- `backend/api/vendor_cloud.py`现有POST导入为同步执行，GET读取文件回执；无逐文件进度与数据库历史列表。
- `backend/services/vendor_cloud.py::import_scene/fetch_scan_bundle`获取模型、材质、纹理及点位，再调用文件型资产登记。`backend/services/model_assets.py::save`保存record.json，options明确postgres_registered=false。
- 原PostgreSQL已有scenes、assets及空间/渲染表；原assets的room_id与point_id可空，适合登记未配置空间的源文件。现有Room8登记及查询保持不变。
- 原MinIO适配器在`backend/adapters/minio/room_objects.py`及`s3_io.py`，已有私有对象与回读校验模式；复用连接、校验和日志机制，不将Room8专用发布规则硬套新场景。
- 已应用001_rooms.sql及保护常量不得改写。后续新增迁移；当前工作区旧SQL换行差异不在本阶段修复范围内。

## 存储职责与最终成功条件

PostgreSQL保存导入任务、状态、文件元数据、进度及场景版本关系，是新导入状态和历史查询的权威来源。JSON仅保留审计/诊断副本，不提供另一套可独立推进的状态机；数据库不可用时明确报错，不回退伪造成功。

MinIO保存私有源文件；下载暂存、校验和后续Blender工作文件在数据盘新目录。浏览器不直接持有厂商授权或MinIO凭证。不为了浏览器展示上传私密授权、签名URL或原始API响应。

成功必须同时满足：全部必需文件已获取、文件及引用关系校验通过、MinIO逐对象上传/回读SHA通过、最终数据库事务提交成功。仅下载完毕不能显示导入完成。空间单位、房间范围、层高、起火点和渲染适用性均维持未核验。

## 新接口（拟采用显式v2，旧版接口保留）

v2网页联调补充：新增只读GET `/api/vendor-cloud/v2/submissions/{key_hash}`，仅用于原提交响应丢失恢复，不重新请求厂商。`scene_import_submissions`保存摘要键、请求摘要及实际import_id映射；同场景复用原任务也在原事务中登记本次提交映射，避免回复丢失后无法按键找回。因此当前未应用迁移共四张新增表，而非最初三张；001不变，002从未实际应用，本轮不执行任何迁移。

| 接口 | 作用 | 副作用 |
| --- | --- | --- |
| GET /api/vendor-cloud/v2/options | 返回查询/导入能力及契约版本 | 无 |
| GET /api/vendor-cloud/v2/scenes/{scene_code} | 返回名称、预期文件类型、已有版本及可否导入 | 厂商只读查询；不下载 |
| POST /api/vendor-cloud/v2/imports | scene_code、confirmed=true及Idempotency-Key；预留任务后返回202 | 仅明确提交才创建任务 |
| GET /api/vendor-cloud/v2/imports/{import_id} | 当前阶段、进度、文件、错误及结果版本 | 无；不启动/重启下载 |
| GET /api/vendor-cloud/v2/imports?limit=5 | 最近5次，created_at及ID倒序 | 无；跨浏览器恢复 |

POST响应包含import_id、status_url、state、created_at、trace_id/request_id。同键同正文返回原任务；同键不同正文409。相同场景已有完成版本默认返回existing_import_id，提示查看结果，不重复下载；并发同场景导入通过数据库约束及事务锁禁止重复，未知状态不换键重发。后续强制更新需单独设计，本阶段不提供。

鉴权/权限继承现有服务边界；未具备用户系统时历史属于当前受控工作空间，不能宣称账号级隔离。未来所有查询、去重与唯一约束需加入真实工作空间范围；本轮不引入RBAC或公网访问。

## 任务状态与进度字段

唯一生命周期：queued → running → completed / failed / interrupted。running的phase为resolving、downloading、validating、persisting；不得复用render_jobs的渲染状态，也不把phase当第二个任务状态。

GET字段：import_id、scene_code、scene_name、state、phase、created_at/started_at/finished_at/updated_at、revision、file_count_known、completed_files、total_files、downloaded_bytes、total_download_bytes、current_file、files、error、result、trace_id。未知数值为null而非0。current_file仅返回安全相对文件名；files含role、origin、name、size_bytes、sha256、download_status、validation_status、storage_status。各阶段独立标记；无证据不能显示单文件校验通过。

文件总数包括服务端生成的points.json，并用origin=vendor_api_generated区别于origin=vendor_download。获取列表阶段总数未知；completed_files表示完整获取并落盘的文件数，不代表已经验证或上传。current_file由真实串行工作事件更新，不通过前端定时轮播。首版串行下载，不并发制造多个当前文件。

UI仅一条进度条：上方阶段及n/N，条内或下方当前文件。已知总字节时下载阶段使用字节比例；未知时按文件计数，均不称整个任务百分比。获取信息、检查、保存阶段使用等待态，文字注明阶段；持久化事务成功后才满条。失败/中断停止活动动画，保留已知进度。禁止均匀定时增长或人为阶段权重假进度。

后台更新节流：阶段切换、文件开始/完成、失败即时落库；字节进度约每秒或每1MiB更新，避免每个块写库。前端仅存在活动任务时约2秒GET，隐藏页降频，终态停止；刷新只恢复GET，不创建任务。此为显示与监控设计，不是自动重试下载。

## 数据结构（拟新增迁移，不执行）

1. `scene_import_jobs`：外部import_id唯一；scene_code/provider、场景名称快照、idempotency_key_hash唯一、request_hash、state/phase、revision、进度、时间、错误码、trace上下文、worker lease/heartbeat、result_version_id。幂等键只存摘要，不存厂商授权。
2. `scan_model_versions`：version_id、scene_id外键、provider、source_scene_code、import_id唯一、manifest_sha256、validation_summary、spatial_status=unconfigured、created_at。源版本与房间layout_versions明确分开，不插入假边界或地面。
3. `scene_import_files`：import_id外键、逻辑相对路径、role/origin、size_bytes、sha256、获取/校验/上传状态、进度、桶/对象键、最终asset_id外键；unique(import_id,relative_path)。

最终事务复用scenes与assets：源文件assets.room_id/point_id为空，kind使用独立扫描源类型，版本文件关联存新表。已有scene_code只能关联，不能覆盖现有名称、点位、房间或Room8资产；厂商名称保存在本次导入快照。未核验点位仍作为源文件保存，不直接写现有points表，不借用22号点、Room8边界或1.85m假设。

## 对象及目录布局

数据盘：`uploaded_assets/<独立asset_id>/...`继续作为可用文件工作目录；下载临时文件进入本次import独立staging目录，成功后原子发布，失败不覆盖历史。

MinIO：受控私有桶下`scan-imports/4dkankan/<import_id>/source/<safe-relative-path>`及manifest.json。桶名通过后端配置，不新建公网桶或更改现有桶策略。路径拒绝绝对路径、..、反斜杠及符号链接；对象键使用内部ID，不能直接拼接不可信名称。对象不允许覆盖历史版本。

## 工作器、资源与一致性

提交接口仅预留任务并返回202；独立受监督后台工作器执行，不将长下载绑定HTTP连接，不仅依赖FastAPI临时BackgroundTasks。单实例可先用数据库claim/lease，一次只处理一个导入；崩溃后过期任务转interrupted，保留证据，不自动重新请求签名URL或重复下载。

工作器复用现有授权头隔离、精确下载域名许可、HTTPS/公开地址、禁止重定向、文件数/字节/磁盘/超时限制及原维护锁/冲突检查。不得因无GPU计算就去掉既有资源门禁；资源忙时返回可解释失败/阻塞结果，不假装进度前进。

PostgreSQL和MinIO不具备共同事务：逐对象写入本次独立前缀并校验，最后一个数据库事务发布版本、assets关系及completed。上传失败、回读失败或最终数据库提交失败均不发布成功版本。已上传孤立对象保留并由维护任务按回执审核清理，本页不自动删除，也不把它们展示为可用模型。失联只GET核对原任务，不能盲目重新POST。

## 日志、测试及实施顺序

复用operation_logging的stage与上下文，贯穿frontend/API/worker/MinIO/PostgreSQL的trace_id/request_id/import_id（按现有安全字段规则扩展），记录阶段、结果、耗时、字节和错误码；凭证/签名URL/敏感正文不落日志。不得只依赖print。新增日志关联、脱敏、失败及幂等回归。

顺序：冻结契约 → 编写独立迁移和repository/对象适配器并离线测试 → 工作器与v2 API → 前端真实进度和数据库最近5条 → 准备备份/候选CPU/API试跑/部署审核 → 单独批准一次真实场景导入及持久化验收。

离线必须覆盖同键/不同正文、重复场景并发、文件缺失/引用错误、下载失败、上传/回读失败、事务失败、租约中断、未知总大小、点位生成、五条倒序及只读恢复。真实验收需证明逐文件SHA与MinIO回读、数据库关联、刷新和第二浏览器可见、仅一次导入、原Room8数据不变。未经单独批准不运行迁移、真实写入、部署、构建或渲染。
