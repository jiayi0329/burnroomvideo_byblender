# 测试入口与验收口径

2026-12-14第7.1C㉘：新增真实新V15成片专项，验证已知新任务432帧/18秒/720p、真实报告、刷新恢复、完整播放/暂停/9秒定位、HEAD/Range、API与浏览器实际下载文件SHA；仅GET/HEAD、无浏览器错误，不创建任务或写人工审核。该专项1项通过，55单元/5离线浏览器/类型/Lint/生产构建通过。更新原模型综合用例为同资产当前已完成V15优先、V1回退，避免继续硬编码工作台24秒V1；本轮19000重置，未运行完整5项live或重复模型检查，沿用㉔证据。新成片2张截图在后续离线测试清理test-results前已独立归档。

2026-12-13第7.1C㉕：test_v15_browser_task新增11项，覆盖九/十份Compose绑定、实际enable证明、固定配置只读准备/旧reservation不变、关闭门禁、GET白名单、显式批准、未知结果/单次标记、GPU锁/磁盘余量、前端源码绑定及成功/失败日志。与旧新任务窗口、新部署工具共26项通过；不代表新环境窗口或GPU任务已经执行。

2026-12-13第7.1C㉔：frontend/e2e-live/room8.spec.ts新增真实V15失败任务/报告查询、刷新和重载、错误码一致、无V1媒体误用、无POST/浏览器错误的回归。4项真实浏览器通过；另外55单元、5离线浏览器、类型/Lint/构建通过。真实截图7张独立保存于data/test-reports/room8-web-post-deploy-db3f25fdd855488389b1c34bcbb3ddb6，避免后续离线测试清理覆盖。不读取用户原浏览器存储；没有创建新GPU任务。

2026-12-13第7.1C㉒：test_v15_execution_deploy新增8项，覆盖默认不SSH、批准/暂停门禁、计划漂移、真实CPU/候选ID验证、两种回执字节绑定、单次成功/未知结果日志、八份Compose顺序和原未变载荷的受控回退（含忙锁/活动任务阻止回退）。与旧patch_deploy及新execution_trial共27项通过。Windows上的fcntl替身验证控制流，不能代替Linux维护锁或真实切换验收。

2026-12-13第7.1C⑲：test_v15_execution_trial新增7项，验证保留原维护锁及资源门禁的候选载荷、默认仅本地计划、显式批准/暂停前置、描述符绑定、备份漂移、未知结果与重复执行拒绝及失败日志；与新备份/审核和旧trial共37项通过。没有Docker构建、CPU容器执行或生产切换。

2026-12-13第7.1C⑱：test_v15_execution_backup新增6项，覆盖默认不SSH/暂停提交门禁、材料漂移、单次执行及关联成功日志、超时未知结果保留/失败日志、八份Compose及29文件回执和远端失败回执保留。与execution_review和旧patch_backup共26项通过，均为离线替身，不是真实备份结果。

2026-12-13第7.1C⑰：新增关闭回执三项回归，覆盖实际八份Compose保持、开关/回退/镜像漂移拒绝、Compose SHA/顺序漂移拒绝。execution_review共14项，与旧窗口/审核/材料合计40项通过；未以此替代真实备份或CPU试跑。

2026-12-11第7.1C⑰：test_v15_execution_review新增11项候选归档确定性/单文件范围、CPU隔离及真实prepare载荷、默认不SSH、7/8份Compose开关分类、漂移/忙停止、未知结果不重试、成功/失败日志及材料指纹测试；与旧窗口/补丁审核/材料共37项通过。只读检查和CPU试跑均以替身测试，尚未取得新远端检查或CPU运行回执。新审核包默认不可执行，不能复用旧部署批准。

2026-12-11第7.1C⑯：运行test_room_v15_jobs、test_room_jobs、test_room_job_report、test_story18和test_story18_baseline共112项通过。V15新增9项覆盖独立执行目录/重叠拒绝/不可重复/复制损坏与重定向、只采集完整SHA帧、记录回退拒绝、日志与终态发布；原协调器测试也更新为外部执行及回收链路，使用进程/GPU/SQL替身，不代表真实渲染。另以真实本地Room8副本直接运行冻结story18_prepare，验证旧场景内输出仍被拒绝、新外部输出CPU准备通过、75份冻结源码及源资产未变。私有证据data/test-reports/v15-external-cpu-65b5b5afbbab4d4bac2670501d4755d2/acceptance.json；没有Blender、SSH、SQL或远端部署。

第7.1C⑬：test_v15_new_task_window新增7项7/8份Compose、missing证据、回执/计划漂移、默认不SSH、未知结果及单次标记回归，相关21项通过。前端submissionReservation.test.ts覆盖临时单键文件、并发和代理阻断/脱敏日志；55项单元、5项离线浏览器通过，无真实GPU提交。

第7.1C⑫：test_v15_pending_review新增4项固定payload/原contract指纹、SHA导出及额外字段拒绝、默认阻塞不SSH、日志/嵌套只读载荷编译检查，相关16项通过。前端新增预览副本保护及导出不清键/不请求网络测试；真实用户旧键仍需导出后核查。

第7.1C⑨：test_v15_patch_deploy新增12项计划/CPU证据/双平台SHA、单次保护、日志及部署主体切换/回退门禁测试；相关56项离线通过。临时主体替身不代表线上回滚演练，真实切换及GPU仍待独立批准。

第7.1C⑧：test_v15_patch_trial新增9项计划/备份漂移、默认不SSH、成功失败日志、未知结果、单次标记和维护锁忙等回归，相关共43项离线通过。模拟fcntl仅为Windows上的门禁控制流测试，不能当作真实Linux锁验收。

第7.1C⑦：test_v15_patch_backup新增6项默认不SSH、暂停提交前置、材料漂移、成功/失败日志、25文件/六份Compose回执及超时不重试测试；均为临时替身，不是真实备份证据。

第7.1C⑥：test_v15_patch_materials有7项本地材料、SHA、日志、输入门禁、六份Compose参数、CPU隔离及失败任务证据只读收集测试。禁止把静态载荷编译/离线替身当成远端CPU或GPU验收。

第7.1C⑤：test_v15_patch_review新增7项补丁包确定性、单文件及关闭开关、回执/镜像拒绝、默认不联网和失败日志回归。相关后端/工具共103项通过，前端46项通过；未执行远端CPU试跑或新GPU任务。

第7.1C：test_v15_task_review及test_v15_window共13项覆盖未确认草稿、默认无SSH、计划/回执漂移、活动门禁、原锁、未知结果不重试及日志；私有证据使用临时夹具。相关工具/后端131项通过。离线替身不代表窗口已执行或GPU视觉通过。

2026-12-10第7.1B：test_v15_deploy为17项离线检查，与备份5项、发布14项共36通过。覆盖计划/包/备份绑定、实际Compose顺序、活动/挂载门禁、维护锁顺序、关闭渲染、HEAD/资产SHA/来源限制、SSH未知结果不重试及日志；不执行Docker、真实SSH/HTTP或回滚演练。全工作区既有回归失败另列，不改保护常量。

2026-12-09第7.1A：新增test_v15_release，验证严格原字节、R3/V15目录隔离、文件归档安全、关闭提交的候选/回滚覆盖、只读SSH边界及关联日志；专项134项通过，扩大后端/部署233项仍有11失败/4错误/1跳过，不能写为全绿。Windows TEMP夹具仅规范化路径，生产保护未改。详见[发布审核单](../docs/ROOM8_V15_RELEASE_REVIEW.md)。

测试实体只有tests一份，分backend/engine/tools/deploy；legacy包含原F6/F7的合成与私有场景回归，integration的真实timeline测试会写文件，须显式开关。公共源码定位和工具白名单在tests根。逐文件用途见[根清单](../README.md#完整文件清单)。

本地PowerShell、完整项目和已有依赖的Python：

```powershell
python -B -m tests.run_regression --list
python -B -m tests.run_regression
python -B -m tests.run_regression --group engine
python -B -m tests.run_regression --group backend --group tools
```

本机可用release/out/backend-test-env/Scripts/python.exe替代python。--list不导入测试；分组去重。--report写新JSON报告，已存在就拒绝；失败返回非零。使用显式清单，不以全仓库discover替代。默认入口拒绝ROOM_DB_INTEGRATION=1和ROOM_TIMELINE_INTEGRATION=1，不因继承环境而误操作。

2026-11-11操作日志实现后，全量离线回归329项：327通过、2项跳过；测试执行169.423秒，含加载的runner总耗时171.003秒。新增26项位于backend/test_operation_logging和engine/test_room_operation_logging，覆盖请求/CLI/任务关联、异常与取消、脱敏、线程/进程分片、轮转、响应后后台耗时、输出隔离和日志故障。报告为本地忽略产物release/out/operation-logging-final-offline-20261111.json。跳过为未启用真实PostgreSQL、未安装可选Matplotlib，不算通过。先前fd3b372对应303项及9项F6/F7合成逻辑仍保留为历史证据；本轮未重复运行私有场景。测试环境Python3.13.3/Pydantic2.10.6不替代远端原依赖，生产requirements未改。

常规回归使用合成数据、HTTP/DB/进程/Blender对象替身和临时PowerShell/tar；不运行真实Blender/GPU、Docker、SSH/SCP或生产服务。模拟日志出现fire_final.mp4不代表新成片。

2026-11-13首批Room8产物登记完成后，最终全量离线回归359项：357通过、2跳过，unittest执行119.768秒。新增30项位于backend/test_room_registration，覆盖只读计划、原R3与签名、数据库证据绑定、边界点排除、专用桶策略、完整回读SHA、拒绝覆盖、事务/幂等/失败重试、锁/中断、日志脱敏及跨平台不可变字节。报告：release/out/room-registration-release-offline-20261113.json。另在临时目录中用真实V1归档副本只读构造6份登记清单通过，没有访问数据库/MinIO；不算远端发布或新增视频解码验收。

本次回归发现分支checkout会改变原SQL和R1的换行，已恢复为Git中原批准字节并设置.gitattributes；R2/R3保留各自原批准CRLF字节。既有SQL/预设哈希常量未改，不能通过更新校验值掩盖输入漂移。

2026-11-13新版任务API最终全量离线回归400项：398通过、2跳过，unittest执行127.895秒，runner总耗时129.454秒；报告release/out/room-jobs-api-final-offline-20261113.json。新增41项在backend/test_room_jobs，覆盖受控参数、提交开关、幂等、GPU/活动状态冲突、父子握手时序、失败保留、审核策略、数据库摘要、文件历史、Range/HEAD、SHA和日志关联/脱敏。打包回归实际导入新后端模块并验证原路由保留。跳过项目与上批相同；Windows另覆盖stat/fstat的ctime差异，Linux仍保留ctime检查。

全量通过后将视频GET/HEAD拆为两个路由登记以避免OpenAPI operationId重复，API和既有入口兼容性46项针对性回归再次通过（6.743秒），包含Schema标识唯一性断言；接口行为和允许方法不变。

另使用私有归档内原V1快照/回执/视频做新读取逻辑的只读兼容核对，SHA、24秒/720p/576帧、overview和参考机位记录通过；未重新解码、调用数据库/MinIO、启动Blender或改写旧证据。新增API尚未远端部署，离线Mock进程成功不等于真实任务出片。

每次功能/缺陷修改新增相应测试并标注PRD/Architecture、输入输出、环境、副作用和命令。功能测试保留语义断言；目录变更需覆盖实际导入、CLI、AST定位、完整包及失败保护，不能只改预期使测试通过。新增API/CLI/后台/前端动作按[日志契约](../docs/OBSERVABILITY.md)覆盖关联、耗时、失败和脱敏。

真实PostgreSQL集成须显式启用且使用隔离schema/事务；真实timeline测试会改源场景文件，不能在V1目录误跑。远端GPU/GLB/视频/浏览器视觉、应用账号权限、恢复和重复导入分别验收，不以离线替身代替。历史记录见[测试归档](../docs/archive/20261111_process/testing_history.md)。

## 2026-11-17空间摘要回归

新测试tests/backend/test_room_spatial_context使用临时合成文件、真实ASGI路由与替身，不代表Room8原文件验收。覆盖成功/只读、冻结签名、SHA/身份/坐标/成员/边界拒绝、读取中变更、历史源码guard保留、日志关联与脱敏。

本机新增隔离解释器位于release/out/backend-test-env/python.exe（不在Scripts子目录），所有环境和报告均Git忽略。为避免Windows临时路径短名及本机脚本策略干扰，可只对测试进程设置：

```powershell
$env:TEMP = "$PWD/release/out/test-temp"
$env:TMP = $env:TEMP
$env:PSExecutionPolicyPreference = 'Bypass'
./release/out/backend-test-env/python.exe -B -m tests.run_regression
```

先确保test-temp已创建，且从项目根运行。不永久更改系统执行策略。测试中的Blender、SSH、数据库、MinIO均为替身；模拟出片日志不是本次真实渲染。

最终全量420项：418通过、2项跳过（真实PostgreSQL与可选Matplotlib），本次runner测试耗时85.217秒；空间摘要专项20项通过。最终报告：release/out/spatial-context-verified-regression.json。前端类型/Lint/构建、21项单元测试与2项默认离线浏览器测试通过。没有执行真实渲染或新接口远端验收。
## 2026-12-09 第4项V15 API回归

新增并登记tests.backend.test_room_v15_jobs，使用临时文件及SQL/进程/GPU替身检查固定请求、默认关闭、资产/边界与私有输入指纹、幂等、父锁释放后交接、策略撤回、实际记录进度适配、结果发布/Range及日志关联。PNG头、视频字节和NVIDIA字段均为明确测试夹具，不作为真实渲染、解码或GPU验收。

Windows临时目录8.3别名仅在测试夹具中规范为resolve路径，不改生产目录保护。冻结worker/参考配置测试使用CPU打包器恢复并校验原SHA后的临时字节流，仍拒绝任何内容/指纹变更；不修改冻结文件或批准常量。当前工作区全后端回归还有SQL/R1换行字节与PowerShell策略阻碍，报告不得写成全通过，详见PROJECT_STATUS和ROOM8_V15_API。
## 2026-12-09 第5项报告专项

tests.backend.test_room_job_report新增20项并登记回归组，检查R3/V15报告只读、缺失/损坏媒体、技术/人工状态隔离、审核绑定、trace来源、操作事件截断/脱敏、异常字段与快照读取中变化。使用真实ASGI和临时夹具，合成视频不是媒体解码或视觉验收。报告/旧任务/V15与相关引擎共150项目标通过；全后端仍有既有SQL/R1换行及PowerShell策略阻塞，详细计数见PROJECT_STATUS，不能宣称全通过。未执行真实数据库、GPU或部署。
