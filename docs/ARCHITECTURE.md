# 系统架构：当前实现与目标边界

2026-12-15独立CPU派生链路：model_build文件任务API→内部Python监督器→Blender专用构建脚本，仅输出BLEND/GLB；使用独立源资产目录与原互斥锁，不写DB/MinIO、不复用固定Room8渲染入口。当前仅离线契约验收，见[构建接口](MODEL_SCENE_BUILD.md)。

2026-12-15新资产空间上下文使用独立不可变reviews记录，绑定父空间版本和源/点位/配置SHA；仅CPU几何核验，保持与RoomSource、固定V15任务隔离。接口、存储和限制见[空间上下文](MODEL_SPATIAL_CONTEXT.md)。

2026-12-14接口批次：新增独立文件资产登记`/api/model-assets`，仅管理新上传ZIP/GLB，原字节及校验记录持久保存在既有数据挂载的uploaded_assets子目录，不连接数据库、不写MinIO、不调用Blender。ZIP待空间配置、GLB仅预览，原RoomSource及V15独立。路由、打包、代理、资源限制、日志及后续边界见[上传资产接口](MODEL_ASSET_IMPORT.md)。

2026-12-11第7.1C⑯本地修复：API任务目录仍位于场景render_jobs下，但冻结引擎的执行包与movie-output改由适配层放到DATA_ROOT/v15-executions/独立新工作区；不放宽run_visual的源场景/输出互斥规则。私有v15_execution.json绑定job_id、配置签名及控制文件SHA；代码逐文件比对、控制契约再次校验后才交给原冻结runner，继续使用原GPU锁与NVIDIA检查。采集器仅复制完整记录且SHA正确的帧到原任务目录，再发布原进度；结束后采集日志/报告/视频并沿用原432帧和解码证据校验。失败工作区保留、不自动续跑/清理，工作区和任务副本需计入双份存储预算。仅本地CPU实测及112项相关离线回归通过，未部署或真实GPU验收。

2026-12-09第7.1A发布隔离：正式R3/SQL仍在原目录，V15冻结源独立安装于v15-runtime；后端通过runtime_source_root统一绑定源校验、任务组包与manifest，独立目录异常不得静默回退。审核包只复制SHA完全匹配的原字节，保留两种R1历史字节，不转换换行或改批准指纹。仅本地CPU/专项通过，完整回归和远端发布仍有前置条件。见[中文审核单](ROOM8_V15_RELEASE_REVIEW.md)。

2026-12-09第6项：React新增V15固定预设、独立本机开关与报告消费，仍通过现有room-jobs接口，不新增服务或状态机。报告命名空间/视频URL校验、任务切换隔离、失败撤回媒体许可；技术/人工审核与采样资源独立展示。代理保留默认关闭、同源及幂等白名单，新增精确report读路由，V15与R3开关互不授权。本地离线验收通过，不代表已部署或真实GPU闭环。见[网页流程](ROOM8_V15_WEB.md)。

2026-12-08 V12独立候选：ground_fire复用单源连续场的绝对到达时间，从配置范围内近水平扫描面生成支撑高度，排除被上方扫描几何遮挡的低面及明显高差边缘；贴面层和到达时间等值线火带独立于V11原R3火舌。blender_ground_fire委托V11构建后追加火带，仅替换旧平面连接层；不改原R3/黑烟、机位或生产API。新增材质用世界位置噪声、零正密度底值和顶部淡出，不把整个房间填成均匀橙色体积。候选输入须有快照SHA，无GPU启动CLI；13项新离线测试/39项相关回归通过，真实Blender适配与视觉未验收。低位支撑仍存在5个连通部分，不能以候选域100%覆盖宣称整间连续燃烧或真实可燃性。

2026-12-04补充：用户确认layout-05实际3秒/6秒机位并批准完整12秒短片。新增独立shortfilm_contract、run_shortfilm和blender_shortfilm_worker，不调用旧/api/render、不修改R3正式任务保护。私有movie-control绑定已确认源代码/相机/资产/时间线SHA及固定288帧规格；本地/远端均有一次执行标记，沿用GPU内核锁、冲突与NVIDIA验证。采样资源限额为4线程、进程组RSS 8GiB、GPU已用显存4096MiB、输出5GiB、3小时上限（监测存在采样延迟，非OS硬配额）。每帧保留绝对时刻、整数/半帧、渲染后机位及PNG SHA；序列完整且后期不冻结后才编码，ffprobe及完整解码通过后写视频回执。现为代码/离线验证阶段，真实整片结果另验收；主公共预设授权保持关闭，私有批准包不进入生产部署。

当前短片架构：冻结用户选择的V09 edge-d9-01视觉源/资产/参数，新增shortfilm_plan纯CPU分镜与持续燃烧检查、blender_shortfilm相机/输出适配。当前效果为程序化绝对时间，不依赖Mantaflow缓存；主R3保护清单与启动器不变。正式输出24fps的288个唯一时刻，底层R3材质12fps FCurve时钟按整数/半帧采样并显式求值，避免直接改fps引起速度变化。4秒切镜不重置火烟；9秒保持已确认总览。CPU布局不是渲染图，实际镜头预览与全片分别控制授权；全片runner/编码须关键帧确认后进入独立受控入口，不复用旧正式R3任务改签。原数据库、MinIO和API不变，B2不启动。

2026-11-28主实验切换：Mantaflow简化室内原型→动态发射缓存验证→Room8。V07填充包络退出主线，历史不改。mantaflow_plan提供CPU契约、到达场到薄发射面的适配及缓存绑定；blender_mantaflow在Blender进程建立域/局部源/顶板/字段材质；run_mantaflow默认只计划，分开CPU构建、受控烘焙和重载渲染；mantaflow_worker继承原GPU锁。源码/配置SHA、原冲突检查、预算监测及公共日志复用，不进入旧R3保护清单或生产API。当前执行契约只允许simple_room；动态源仅有候选回调，未验证缓存影响；Room8不执行。配置、命令及缓存模式见根README的Mantaflow简化原型段落。本轮未运行Blender，不把离线测试等同视觉通过。

2026-11-24 A2适配：experiments/visual_state.py纯CPU构建按时间裁切、房间裁切并焊接的闭合体积包络；blender_visual.py仅在Blender进程内构建独立集合、复制展示几何并复用材质，世界坐标噪声与绝对时间重建支持跳帧。run_visual.py默认仅快照/CPU计划，真实渲染需独立批准配置及双显式参数；blender_worker.py要求继承原GPU锁FD，并复用原指纹/NVIDIA检查。新模块不进入生产打包或原29份保护清单。v02仅代码/离线验收，未运行Blender，不能视为A视觉通过或A5集成。

2026-11-24实验边界：`experiments/continuous_field.py`为CPU独立到达时间场原型，只依赖引擎纯几何与公共操作日志；不在R3的29份保护清单或部署包内。配置位于configs/experiments，私有边界从已核验candidate另行传入，不复制完整资产进公共配置。没有渲染入口或生产API适配。后续效果须使用独立worker/配置契约和输出，不能改旧R3指纹或绕过GPU锁。先完成A视觉验证，导师认可后才进入正式集成；B2另需明确启动授权，B1不属于此架构。

更新：2026-11-13。需求见[PRD](PRD.md)，状态见[PROJECT_STATUS](PROJECT_STATUS.md)，逐文件用途见[根README](../README.md)，编号/存储契约见[DATA_ASSET_SPEC](DATA_ASSET_SPEC.md)。当前架构只有新路径；兼容期过程见[归档](archive/20261111_process/engineering_history.md)。

## 1. 执行环境与依赖

本地Windows编辑、离线测试、打包；远端Ubuntu运行Blender4.2 EEVEE。FastAPI/OpenCV/Blender/FFmpeg仍在同一应用容器，PostgreSQL和MinIO独立；目录拆分不等于服务拆分。业务Python不import bpy，Blender通过子进程运行，不连接数据库。

Backend复用引擎纯函数；Engine不反向依赖Backend/tools。诊断使用只读核心及纯build_plan，不因导入自动连库。包初始化不启动任务、不建表。真实资产和凭证不进Git，模型/视频不因整理代码改名或覆盖。

## 2. 三条实际链路

```mermaid
flowchart TD
    A[扫描/户型/点位] --> B[tools对齐与人工review]
    B --> C[geometry来源核验与面级裁切]
    C --> D[F8-B独立基础blend/GLB与检查图]
    D --> E[F8-D展示与R3静帧]
    D --> F[jobs安全动画启动器]
    F --> G[F8-E绝对时间worker]
    G --> H[逐帧PNG/manifest/GPU日志]
    H --> I[FFmpeg/ffprobe/完整解码]
    I --> J[独立MP4/回执/待人工审核]
    K[backend.api.main旧HTTP接口] --> L[legacy F6/F7/F8-C]
    L --> M[旧output.mp4与MinIO分享]
    N[backend.api.room_api catalog] --> O[PostgreSQL关系目录]
    P[backend.api.room_jobs 新任务API] --> Q[room_job_service 预检及预留任务]
    Q --> R[backend.cli.run_room_job 独立进程]
    R --> F
    Q --> O
```

现有Room8 V1由CLI生成并保留；新版任务API57b53f1已部署，4秒48帧NVIDIA短片、查询/Range及同键复用已远端核对，网页尚未实现。本场景catalog版本1及29份原输入索引已导入；随后追加Room8指定6份交付的MinIO对象和数据库关联。API测试短片没有自动上传，图中的连线不代表全部附件已登记或所有故障路径已验收。

### Legacy与Backend

Docker启动backend.api.main:app，监控backend/render_engine；根开发Compose和deploy生产模板保留原端口、挂载及服务拓扑。API主实现负责原场景下载、旧时间线、旧渲染、状态和分享。F6/F7及旧F8-C位于render_engine/legacy；worker通过子进程启动，cwd显式为项目根。

旧POST /api/render/{scene_code}会处理场景根output.mp4，不能用于Room8新任务或V1核验。旧MinIO下载/上传/7天预签名由backend/adapters/minio提供；签名解决权限，不解决内网地址可达性。

/api/catalog提供场景房间、房间点位/资产及资产签名，路径room_id/asset_id是数据库整数主键，不是Room8字符串。连库按请求进行，失效返回503；健康和旧分享不以PostgreSQL为启动前置。没有自动文件fallback或用户权限系统。

SQL唯一位置为backend/database/migrations/001_rooms.sql。文件名/内容及schema_migrations校验不变，路径函数和打包按固定指纹保护；新结构另建后续迁移。迁移/账号授权、导入和资产上传均需显式调用，不随服务启动执行。

首批产物登记已实现并远端验收：services/room_registration只读构造计划，cli/register_room_assets负责互斥及独立回执，adapters/minio/room_objects验证专用私有桶并流式回读SHA，adapters/postgres/room_asset_repository验证已导入layout/review/点位后事务写入原八表。MinIO上传与数据库事务分开，失败保留对象供重试；不调用Blender，不修改原任务。任务外部ID/资产版本暂存render_jobs.config，所有摘要写入方共用场景advisory锁，尚无独立唯一列。首批登记使用独立/tmp目录；第二批已切换为burnroom-app:room-jobs-57b53f1并完成API短片核心路径验收，前端未实现。

新版/api/room-jobs只开放Room8/R3及test/final预设。room_job_repository校验已登记blend/人工核验绑定，固定原成片的R3相机参考；room_job_service在原GPU锁下预留原格式文件任务和SQL摘要，独立Python CLI等待管道握手后调用原安全启动器，以resume使用同一新任务号。持久幂等索引防止同键重复运行；独立输出不覆盖历史。查询以status/manifest为准；SQL仅摘要，失败不回滚成片。room_video核对回执及SHA，再提供200/单Range206/HEAD播放，无需MinIO直连。内部调用日志沿用HTTP trace/request及job上下文。接口、默认关闭开关、正式出片策略和恢复限制见[Backend](../backend/README.md)。未改变引擎29份保护清单、R3值或SQL。

### 独立房间与火烟

geometry包含OBJ/MTL/坐标、证据指纹、只读对齐和面级裁切；tools负责生成报告和人工检查资料。F8-B保存基础room.blend后重载核验，再导出GLB和派生视图；F8-D在基础资产上另存低墙/去顶展示，不重写基础几何。

Room8为11顶点、零外扩，原始XYZ不移动。floor_z=-1.35m为主导下包络平层近似，不等于建筑语义确认。GLB导出(x,y,z)→(x,z,-y)，浏览器不能再次无条件转换。技术检查与人工画面、GLB浏览器验收分别表述；只验证了Room8。

propagation/room_demo_plan在13内部点诱导子图上BFS，不经32/42外部点绕行；激活层为0/1.5/3秒。effects提供固定种子火舌、烟柱及曲线；blender样式模块创建节点/灯光。R3默认，R1/R2仅对比回归；没有Hybrid、CFD或按真实墙面限制火烟体积。参数见[R3指南](rendering/style.md)。

### 动画任务、GPU与交付

jobs启动器执行预检、共享GPU锁/冲突检查，再启动F8-E；每帧按绝对时间重新赋值，不依赖上一帧。overview/closeup相机object/data/target独立，默认正交总览。正式档24秒/720p/24fps/576帧，测试档960×540/12fps；风格与质量覆盖分开。

任务写rooms/<room_id>/render_jobs/<run_id>，尝试写attempts/<attempt_id>；失败保留帧和日志。PNG/相机/时刻/SHA与视频完整解码通过后才发布，状态为awaiting_visual_review；技术成功不自动视觉批准或启动另一任务。

render_engine.paths清单为26份Python和3份公共预设，共29份，包含公共operation_logging模块。旧28/40文件及V1任务不能用新代码改签续跑；当前快照包含绝对路径，同内容换路径也不保证续跑。复现V1恢复其归档版本，详情见[动画指南](rendering/animation.md)。

生产NVIDIA runtime请求compute,utility,graphics；GPU覆盖清除旧DeviceRequests。正式首帧验证真实NVIDIA上下文，拒绝llvmpipe/未知后端；nvidia-smi可见不等于EEVEE实际使用GPU。约5秒采样、85°C告警、90°C终止本任务；4卡可见不等于4卡并行。锁和部署状态检查不是共享服务器全局原子调度器。

## 3. 数据与状态的权威范围

| 数据 | 当前依据 |
| --- | --- |
| review/对齐报告 | 绑定输入的人工空间结论，不能由自动状态覆盖 |
| 基础manifest/validation | 资产来源及技术检查，不等于视频人工验收 |
| 新任务status/manifest | 运行状态与已登记产物，attempt保留历史 |
| Legacy render_status | 旧场景任务，不能覆盖新版job状态 |
| PostgreSQL | 本场景版本1关系及原输入索引已导入；Room8指定6份产物及任务摘要已登记 |
| MinIO | Room8指定6份交付已回读SHA验证；不代表其他磁盘文件自动上传 |

## 4. 下一阶段目标（未实现）

[公共操作日志](OBSERVABILITY.md)已实现：纯ASGI中间件覆盖HTTP结果，公共ContextVar/span连接主要CLI、Legacy守护线程与Room8子进程；JSONL服务分片和attempt事件分开存储，Markdown时间线由CLI生成。2026-11-12完成HTTP、catalog只读检查及Room8单帧GPU任务的远端最小验收，详见[发布记录](RELEASES.md)。无前端上报或新监控API，旧状态/逐帧/GPU/timing证据保持原职责。本场景真实导入及指定产物登记已完成；后续网页只支持Room8/R3受控任务，前端按钮经Backend调用现有安全启动器，查询状态和播放指定任务产物。

新版/api/room-jobs已部署并通过成功创建到短片技术完成、NVIDIA后端及同键复用核对，完整trace/历史分页/故障等尚未远端验证；sources提供已登记Room8可选版本，catalog仍提供整数ID的资产/点位查询。不得调用旧渲染API代替。前端不传任意脚本/配置路径、工作目录或绕过审核参数；数据库ID与业务ID由适配器转换。新任务产物不自动上传MinIO，仍通过显式登记CLI核对SHA再登记；对象成功/登记失败可重试，不能重启渲染补偿登记。

真实前端、全链路监控、鉴权、第二房间及东莞公网入口仍待独立实施。自动高度仅保留设计方向：分别输出上下候选及覆盖/连续性/置信度，低可信需人工判断，不用极值/众数冒充物理地板，也不替换当前Room8近似。


## 2026-11-16补充：已实现的本地只读前端

上文11月13日“网页未实现”是当时状态；现有frontend在feature/frontend-mvp只读接入来源、资产、点位、历史和原V1视频。

浏览器→本机Vite只读中间件→已有FastAPI GET/HEAD。模型和检查图通过中间件按动态登记ID取得签名，使用用户SSH回环隧道并保留签名Host，校验长度与SHA后同源交付；不暴露签名查询串或MinIO凭证，不修改远端CORS。视频经原room-jobs/video透传Range。客户端适配器负责业务ID/整数主键隔离及响应校验，R3F只变换原点位一次，不重新变换已导出的GLB。

本机代理只接受本机Host/Origin及新版读取允许列表，没有写请求转发。它是开发/preview适配器，不是已部署的生产网关。参数仅为草稿，不接提交；边界和起火点缺失时明确标注，不创造推断几何或另一套任务状态机。完整配置与测试见frontend/README.md。
## 2026-12-09 第4项补充：V15适配

新任务通过同一Room8 API预留job/index并做父子管道交接，按签名engine区分旧R3和V15。V15服务验证冻结源/私有输入/资产后创建独立关闭授权的包，仅在固定请求和服务器策略满足时为新包授权；协调器启动该包的冻结story18_runner，由原引擎取得相同GPU锁并验证NVIDIA/资源/指纹。协调器从实际frames.jsonl适配现有状态与manifest，编码/完整解码及SHA通过后发布新job的MP4；不改历史快照或另造状态机。数据库继续只存已有表中的JSON摘要。无bpy业务导入；新增两份服务纳入后端源码清单，实验源和私有输入不自动加入生产包。当前默认关闭、未部署，详见[契约](ROOM8_V15_API.md)。
## 2026-12-09 第5项补充：只读报告

room_job_report对显式job/scene的签名快照、现有状态/manifest和回执作只读投影，技术证据、当前视频字节与文件人工记录分别呈现。查询不连接DB或执行引擎；报告局部处理媒体缺失/损坏，不弱化原视频路由验证。协调器仅扩充新job的phase、validation_report和公共日志分片，不另造状态机。操作摘要限本任务白名单事件，submission与report_request标识分开，缺数据不猜；原始日志不开放。说明见[ROOM_JOB_REPORT](ROOM_JOB_REPORT.md)，未部署或进行真实浏览器/GPU联调。
