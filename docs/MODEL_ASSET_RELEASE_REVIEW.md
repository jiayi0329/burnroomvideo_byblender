# 第16步：新资产接口受控发布审核草案

日期：2026-12-15。当前结论：本地代码和真实副本链路已有证据；正式发布尚未就绪，不执行构建镜像、备份、部署、导入、CPU构建或GPU渲染。

## 已核实事实

- 第15步复用真实FastAPI资产路由、真实登记和已有构建，网页选择、查询、预览、报告及BLEND/GLB实际下载通过。范围为本地下载副本，不是生产登记或任意新模型验证。
- 当前新资产实现采用独立文件登记，不使用PostgreSQL迁移或MinIO写入。GLB仅预览；扫描ZIP可进入后续空间/CPU处理，但不自动使用Room8固定配置或获得火灾渲染资格。
- 扫描派生GLB仅克隆网页材质后修正透射；普通GLB保留原材质。前端验收配置不是生产前端发布方案，本轮不公网部署。
- 静态CPU试验最近留存的只读运行证据显示镜像burnroom-app:v15-output-fix-31e5dd1fe86e，ID sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1，Compose为10份组合。此为历史快照，不能当作实时部署绑定，也不能据此改写当前Compose。
- deploy/scripts/build.ps1中的显式模块清单缺少新资产API、相关服务、CPU监督器/Blender脚本及处理配置，而当前backend/api/main.py已经导入资产路由。直接沿用该清单可能导致缺模块启动失败。尚未修改正式打包脚本、SQL或保护常量。

## 当前审核产物

新增tools/integration/model_asset_release_review.py，仅支持--prepare与--inspect-runtime，无部署/构建/授权执行入口。复用原有只读服务器探针和操作日志，检查Python 3.10语法及75份冻结源码。

本次源代码审核包在release/out/model-asset-release-review/review-c7f40156b4ec47e2baccd13f6a2c4632/：

- review.json SHA：c916b81bd704f6856ddfd08fbb7d5151c260381da1dae927d8aab1fabe06cf57。
- source-review.tar.gz：27934字节，只含12份当前API/服务/监督器/Blender脚本/配置审查副本及各自SHA，不含私有资产、环境、凭证、缓存、数据库或历史成果。
- scope为source_review_only_not_deployable，runtime_bound、backup_complete、execution_approved、deployment_approved均为false。不是可执行发布包，不生成候选镜像ID，不声称备份已完成。

该包包含backend/api/main.py和backend/paths.py等接入文件，但哪些生产文件实际需要更新必须依据下述逐文件差异确定，不自动将12份全部覆盖。冻结引擎不随本审核包替换。

## 尚需实时核对

在项目根目录PowerShell执行一次：

```powershell
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.model_asset_release_review --inspect-runtime --review '.\release\out\model-asset-release-review\review-c7f40156b4ec47e2baccd13f6a2c4632\review.json' --review-sha c916b81bd704f6856ddfd08fbb7d5151c260381da1dae927d8aab1fabe06cf57
```

SSH密码只在终端输入。查询Docker实际镜像ID、Compose路径及SHA、挂载、原锁、任务/GPU/可用资源、Blender版本；额外只读取12份对应源码SHA、源码声明路由、依赖版本以及8个指定开关是否等于1。不枚举或输出完整环境变量，不导入生产应用，不执行HTTP写入，不写远端。路由AST存在不等于真实HTTP契约验收。失败即停止，不自动重试。

输出保存runtime.json和difference.json，逐文件区分missing/different/identical。需要把该实时证据及SHA绑定至后续发布计划；在此之前不填写猜测的镜像、Compose或回滚命令。

## 建议合并为一次审核的发布准备范围（本轮未执行）

1. 根据实时差异补齐正式打包清单及相应回归，不改变原SQL/冻结引擎/保护指纹。核对BASE镜像现有依赖是否满足，不默认联网安装或升级依赖。
2. 生成最小差异候选包，记录完整安装文件清单与SHA。保留实际全部Compose，仅计划追加app-server镜像及关闭开关覆盖；不修改原Compose，不重启数据库/MinIO。
3. 绑定本次新备份：旧镜像回滚标签、实际Compose组合及哈希、必要选定历史数据和数据库dump。dump格式核验不等于恢复测试，也不是全量数据或镜像备份。
4. 经明确批准后才CPU构建候选镜像和隔离试跑；网络关闭、独立试验目录、不挂可写生产数据，不使用GPU。验证真实导入/查询/报告契约、包内依赖和旧Room8能力兼容，不仅检查模块import。
5. 试跑通过后形成最终镜像ID+新备份SHA+Compose SHA+候选源码SHA绑定的审核。一次批准可以覆盖仅app-server切换、只读验收与满足安全条件时的应用回退，不包含任何任务或写入窗口。

## 默认关闭范围与上线验收

MODEL_ASSET_UPLOAD_ENABLED、MODEL_ASSET_DELETE_ENABLED、MODEL_SPATIAL_PROCESS_ENABLED、MODEL_SCENE_BUILD_ENABLED、ROOM_JOB_RENDER_ENABLED、ROOM_JOB_V15_ENABLED、ROOM_JOB_V15_CONTROLLED_ENABLED、ROOM_JOB_DIRECT_FINAL_ENABLED必须按实际开关核对并在本次计划保持关闭。前端ROOM_ASSET_UPLOAD_ENABLED、ROOM_ASSET_DELETE_ENABLED、ROOM_SPATIAL_PROCESS_ENABLED、ROOM_SCENE_BUILD_ENABLED及现有GPU提交相关开关也不自动开启。

只读上线后检查GET /api/model-assets/options、资产列表、真实错误中文提示和追踪编号；复验旧Room8 sources/spatial-context、V1/V15已有任务报告及视频Range。若生产尚无新资产，列表为空是正常结果，不能把隔离试验登记复制进生产冒充正式上传。

完整生产新导入链路仍需单独受控授权：限定一份扫描ZIP、一个独立资产ID及一次必要的CPU构建；核对上传SHA、点位格式、原坐标、静态或空间模式、产物下载。不能因为代码发布通过就自动开放该窗口，也不能同时开始GPU渲染。另一份独立真实扫描仍需另行验收。

## 回退原则

仅在持有原维护锁、无活动项目任务、当前镜像/Compose与已批准计划一致时，回退app-server到新备份绑定的旧镜像与原Compose组合。不执行数据库恢复，不删除新资产，不改MinIO或历史文件。验收失败但已有活动任务或运行状态不符时停止，报告真实阶段和回执，不强行回退。

本轮新增4项审核工具测试通过：确定性源码包/日志、SHA拒绝时不SSH、只读探针语法及不导入生产应用、模拟差异报告不产生部署批准。测试不接触远端，75份冻结源码校验通过。当前仍缺实时差异回执，不能称“最终部署审核通过”。

## 第16步实时回执绑定结果

已读取用户返回的inspect-1f2b6fb59b2540ef91fcd904d93e87fd/runtime.json，其SHA为1e879c646ddfebe9f162bec6471b08207bff75839e642608b2cf0ae92dfc5823。镜像ID与上述历史快照一致，实际10份Compose的路径及各自SHA已绑定，app-data仍为/data/zhaojy/burnroom-data/app-data→/app/data的可写bind。8个指定写入/渲染开关均关闭；活动项目任务、无效状态文件、Blender/GPU进程均为零。此为空闲时点证据，执行前仍须复查。

差异明确为：backend/api/main.py与backend/paths.py两份已有文件不同；其余10份新资产API、服务、CPU监督器、Blender脚本和配置在运行镜像缺失。FastAPI0.103.1、Pydantic2.3.0、Uvicorn0.23.2、httpx0.27.2与本地要求一致，不据此安排联网升级。源码路由清单为空，符合新API文件缺失；尚未做真实HTTP端点契约验证。

本地已补齐deploy/scripts/build.ps1的新资产模块显式清单，Blender脚本以单文件条目加入，不要求不存在的backend/blender/__init__.py。保留UTF-8 BOM及CRLF；PowerShell AST解析通过。仅修改本地打包清单，未执行正式打包、镜像构建或部署。6项审核工具测试通过，75份冻结源码不变。

最新绑定产物：release/out/model-asset-release-review/review-c7f40156b4ec47e2baccd13f6a2c4632/bound-2adf38c56c954a87809868c107c44f31/bound-review.json，SHA 1a7c5f4c2e10265c82376f78483b02ac41ffe9c2351c0e840eb35563ea4c7169。该文件记录12项before/after SHA、实际镜像与Compose、关闭开关和本地打包脚本SHA；candidate_image_id为空，backup_complete、cpu_trial_complete、execution_approved、deployment_approved均为false，不是执行许可。

额外只读检查确认旧SQL换行阻塞尚在：工作区001_rooms.sql原始SHA为6721529b13b05a8e7c8f5b2ee081261fa63b65e00bbdd7c51cb098ced782c064，不满足冻结校验；仅在内存将CRLF转LF后的SHA与Git HEAD中的原始SHA都等于f87b9e6d1c6513fa7f8fe00c0fa2d3674796cd136cdc5b4c9080967fe97e5668。Git属性text=set/eol=lf但实际工作区字节仍为CRLF。未修改SQL、Git设置或保护常量，也不绕过检查，因此完整正式打包目前仍受阻。

剩余准备按依赖顺序：处理既有SQL工作区换行阻塞（需遵循用户对SQL不可擅改的约束）；对两份不同的已有接入文件进行实际内容差异审查，不能仅凭SHA就认定只改了导入语句；随后准备绑定这份运行状态的新备份及候选隔离CPU试跑材料。备份/远端镜像构建/试跑和生产切换均未因本次只读回执而获批，不启动任何新任务。
