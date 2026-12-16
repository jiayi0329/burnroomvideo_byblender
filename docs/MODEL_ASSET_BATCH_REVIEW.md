# 第18步：新备份、候选镜像与隔离CPU接口试跑合并审核

2026-12-16。当前材料与离线验证已完成，尚未执行远端备份、镜像构建或试跑。本审核不含生产切换、开放上传/处理窗口、实际Blender构建、GPU任务或数据库恢复。

## 绑定材料

本次只使用release/out/model-asset-release-review/batch-review-1a4e4f8f8a434e9988dff96c20195bf6/plan.json，SHA为007d693321568f191705a9e13c585157ffde2733c51e8b97ea425770d01acb6c。此前本地验证生成的其他batch-review目录不是本次执行计划。

计划绑定第17步12文件候选上下文（SHA 3d146095405e9880b04593c1772e64a4c377958d417a0941c715328d9b75c2ee）、两份接入文件的真实差异结论、第16步实际镜像ID和10份Compose及各自SHA、原锁inode/权限、原启动器SHA、全部执行器源码、远端载荷和试跑素材SHA。修改任一材料必须重新准备计划，不能直接沿用本次SHA。

预期基础镜像ID：sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1。候选标签：burnroom-app:model-assets-3d146095405e；候选实际镜像ID仍为空，只有获批构建完成后才能记录。execution_approved、backup_complete、cpu_trial_complete目前均为false。

## 一次批准拟覆盖的操作

1. 重新只读核验镜像、Compose、挂载、原锁、原启动器、新资产模块安装差异、8个关闭开关、无活动项目任务、无Blender/GPU进程、显存查询状态、内存和磁盘。状态与计划不一致即停止，不自动修复。
2. 以只读方式打开原GPU锁文件并持有维护互斥锁；不删除、重建或改权限。后续持锁阶段再次检查运行状态。
3. 复用已维护备份载荷和prepare_deploy.sh（SHA 9d2fe6a0c6239b5a14e530fbbf434de8fde676b70b16c3469b8e633e567698cb），创建私有备份目录、旧镜像回滚标签、当前应用包、实际10份Compose、数据库custom dump及选定历史文件归档；验证dump格式，不恢复。选定输入14份，加已有V1任务的5份交付记录/视频；不是全量数据卷或所有V15视频/432帧备份，V15既有完整归档不覆盖。
4. 校验新备份回执、各备份文件SHA及回滚镜像ID后，在生产工作目录旁新建独立model-asset-batch目录，写入候选上下文与隔离试跑素材。候选镜像仅FROM精确旧镜像ID并COPY已审核12文件，8个开关设为0，无RUN、依赖安装或网络下载。标签已存在即停止，不覆盖旧候选镜像。
5. 创建一个带唯一标签的临时runc容器，执行无监听端口的ASGI CPU接口试跑。无网络、GPU设备或可写生产挂载，根文件系统只读，4核、8GiB内存/同额swap上限、256进程、256MiB tmpfs；只读挂载试跑素材、可写挂载新建临时数据目录。试跑超时120秒，构建命令超时180秒，整个SSH执行上限1800秒。试跑数据预算2GiB，为完成后检查；未声称是磁盘配额。COPY构建不是模拟计算，不将容器的4核8GiB限制解释为Docker守护进程的硬限制。
6. 复查生产镜像/Compose/开关/受保护输入保持不变，保存备份及CPU回执、镜像ID和日志。仅清理本次唯一标签的临时容器；超时仅停止该容器，不操作app-server或其他进程。保留目录和镜像供审查，不自动重试。

## CPU试跑实际覆盖

使用候选镜像真实backend.api.main应用，不启动Uvicorn端口，也不连接数据库或MinIO。

- 关闭开关下查询实际options，合法上传请求被拒绝。
- 在只读挂载的既有真实扫描副本中查询登记、已有CPU构建及报告，实际读取BLEND/GLB并校验SHA和大小，检查GLB HEAD。
- 仅在临时目录内部开启文件上传/删除/空间处理，验证一个小型合成扫描ZIP的登记、同键复用、字节校验、点位、空间配置版本与CPU裁切报告。
- 使用同一真实GLB字节，在临时目录验证仅预览登记、下载字节相同、禁止进入扫描构建及逻辑删除。
- CPU场景构建和所有GPU开关始终关闭，真实构建请求应拒绝。既有真实BLEND来自此前获批试验，本次不新造模型、报告、视频或构建结果。
- 验证75份冻结源码、12份安装源码、原真实登记不变；记录真实trace/request ID及操作日志。不将合成写入数据称为生产导入成功。

隔离素材压缩包约3.55MB，包含已有真实扫描副本及合成试验ZIP，只有获批后才复制到独立远端试跑目录，不登记到生产、不写MinIO或PostgreSQL。真实文件和执行材料位于Git忽略目录。

## 本轮已完成验证

15项相关离线测试通过，涵盖计划SHA、执行器和材料绑定、重复执行保护、错误scope先于任何子进程停止、恶意归档拒绝、资源及挂载限制、候选SQL隔离和冻结校验等。Linux专用fcntl只在Windows单元测试中替身，不替代真实远端锁。

同一CPU脚本已在本地实际应用上执行21次ASGI请求，回执data/bt/13d09624/local-trial-receipt.json，使用真实下载副本和临时合成登记。未启动Blender或GPU，未调用远端或生产数据。初次使用长路径失败，已保留失败目录并在短路径重验成功。

这只证明本地脚本及接口契约可运行。远端镜像构建、镜像内依赖、Linux运行及新备份仍须本次明确批准后真实验证，不以离线测试冒充已完成。

## 批准后执行方式

先暂停本项目提交，在项目根目录自己的PowerShell执行；SSH密码仅在终端输入：

```powershell
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.model_asset_batch --execute-approved-batch --submissions-paused --plan '.\release\out\model-asset-release-review\batch-review-1a4e4f8f8a434e9988dff96c20195bf6\plan.json' --plan-sha 007d693321568f191705a9e13c585157ffde2733c51e8b97ea425770d01acb6c
```

未经明确批准不执行该命令。已执行标记采用独占创建；重复调用只提示核对已有回执，不清标记、不再次SSH。连接中断视为结果未知，保留证据并先查询，不新建计划盲目重复。成功后返回新备份目录与回执SHA、候选实际镜像ID和CPU试跑证据，再准备仅app-server生产切换审核。

## 2026-12-16首次实际执行与构建修正

用户批准后首轮已执行，回执在batch-review-1a4e4f8f8a434e9988dff96c20195bf6/execution-944bf7fb80f94a3f875c0c2a5d338815/batch-receipt.json。新备份已完成，目录/data/zhaojy/burnroom-data/deploy-backups/20261216T031417Z-1356131；候选构建失败，CPU试跑未开始，无生产切换或渲染。原执行标记和失败目录不清除、不重跑整批。

真实build.log确认BuildKit把FROM sha256:029a04…解释为docker.io/library/sha256:029a04…仓库地址并尝试解析远端元数据，最终pull access denied。该失败由候选Dockerfile写法造成，不是SSH密码、源代码依赖或生产服务认证问题，不通过docker login或开放网络修复。

已在本地将候选FROM改为已有本地标签burnroom-app:v15-output-fix-31e5dd1fe86e，并保留预期实际镜像ID。执行载荷新增构建前、构建后本地标签→ID校验，以及候选RootFS层必须继承预期旧镜像层的校验。构建命令继续pull=false/network=none；构建失败改用check_returncode保留真正退出码。未删除任何锁、指纹或授权校验。

修正候选在candidate-f66d392a11fe42dcab0fe8505fcb84e7/candidate-review.json，SHA ad71a1dd6b3a0a33a8e5b645c731251573f4d29a774fe8bad720548c3358f035；上下文SHA f3e1ea98b3f8b29ca2fbf0fe818acaeb614f066340fc2767590138d42e8d4a0d。12份安装源不变，仅改镜像引用方式；18项相关离线测试通过。尚未重新真实构建，不能称BuildKit验证通过。

为复用已完成备份，新增只读恢复工具model_asset_batch_recover.py。它核对旧计划材料及执行标记，限定失败阶段和远端目录，只读取新备份回执、所有备份文件SHA、14份指定输入归档SHA、回滚镜像ID、失败build.log及当前只读运行快照。只把回执和日志保存到本地，不上传、不重新备份、不构建镜像、不执行旧载荷或删除标记。旧执行器源码已修正，诊断只验证旧计划保存材料，不要求用当前执行器重跑旧计划。

在项目根目录自己的PowerShell运行下面命令，密码仅在终端输入：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\release\out\model-assets-readonly-recovery.ps1"
```

返回JSON后，绑定真实备份回执SHA和当前状态，准备仅继续候选构建＋CPU试跑的修正计划；不重复备份，不将旧计划批准无条件扩展到新指纹的自动重试。

## 已核验备份与构建/试跑续接审核

恢复回执recovery-9e4d1e9aa5244226a55bb1e457f8ab2d/recovery.json SHA为58693bc455df9f5820299bcdfa4c7aaa8fc680b6d7304c20fb9e63ca9157468a。所有备份目录文件SHA通过，14份指定输入的归档内容SHA通过；备份包含19份选定历史文件，并非全量卷。回滚镜像ID匹配，运行镜像/10份Compose不变，旧失败候选镜像不存在。绑定远端backup-receipt.json的原字节SHA为08c2174c15d9c569846d4474cafa13f1897b46362cf5d16c2b024d79ae9f6f34。

已生成新的独立续接计划batch-review-63765e599ed9428dbebd9a6bcc561d2e/plan.json，SHA 28b86eb831dbb68e097ed07071b0f365fc2f9b38ddcfbaa1a2fb41cd3b860ff8，scope为resume_candidate_build_cpu_trial；new_backup_authorized=false，使用上述既有备份，不提供backup-host.py执行材料。原批次标记、失败目录和备份均保留。

续接仅覆盖：重新核验生产状态/关闭开关/原锁；核验原备份回执SHA、每个备份文件SHA、回滚镜像、当前14份源输入；在新独立目录使用已修正FROM本地标签的候选上下文，构建一次burnroom-app:model-assets-f3e1ea98b3f8并严格校验基础镜像标签ID及层继承；运行同样一次4核8GiB/无网络GPU/无可写生产挂载的CPU接口试跑。候选实际镜像ID仍未生成。

不创建新备份，不再执行pg_dump或回滚tag，不运行Blender，不切换生产，不启用生产写入。必须用单独的--execute-approved-resume参数；旧批次执行参数不能启动续接计划。备份失效、状态变化、候选标签已存在或任意校验失败即停，不回退到重新备份或自动重试。

21项相关离线测试通过，新增核对续接材料不包含备份载荷、不能给续接授权新备份、旧执行参数不能发起续接且不调用SSH。计划及执行器SHA校验通过，尚未发起新执行。此前21次本地ASGI接口脚本证据仍有效，未据此宣称真实镜像构建通过。

等待本次修正计划明确批准。批准后在项目根目录运行已准备但尚未执行的脚本：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\release\out\model-assets-approved-resume.ps1"
```

SSH密码只在终端输入。运行时本项目提交继续暂停；失败保留输出，不重跑原批次或本脚本。生产app-server切换仍需下一阶段独立审核。

## 续接实际构建通过、CPU入口权限失败

用户批准后执行到isolated_cpu_api_trial_no_blender，候选构建、标签ID及层继承检查已通过，备份未重做。回执为batch-review-63765e599ed9428dbebd9a6bcc561d2e/execution-bccc497c88194767bb34bf561e77b9fb/batch-receipt.json；独立目录/home/zhaojy/burnroom-prod/model-asset-batch-8d6ff10288824a66b91752dcd6de5b55。实际stderr为/usr/bin/python3无法打开/review/driver.py，Permission denied，接口代码尚未开始运行。

原载荷以SSH账户、umask077写入临时材料，却未明确容器访问该账户材料的身份。cap-drop ALL也删除了root的DAC绕过能力，不能依赖容器默认root读取另一个UID的0700目录/0600文件。此为试跑器权限设计缺口，不是新资产API或真实扫描校验失败。

本地修正只针对以后新建的试跑目录：review目录0750、文件0640，trial-data目录0770，校验材料UID/GID属于当前SSH账户及其组；容器显式user=0:该组，保证可以读取镜像内root持有的代码，也能通过组访问私有挂载。cap-drop ALL、no-new-privileges、只读根、无网络/GPU和资源限制均保留。不加DAC_OVERRIDE，不设777，不修改生产或旧失败目录的权限。

试跑入口仅对新输出采用umask007，使最终JSON回执可由SSH账户同组读取；公共操作日志原0600实现不改。另固定workdir=/app及PYTHONPATH=/app，避免用/review/driver.py直接启动时缺少包搜索路径。试跑失败保留真正子进程退出码，避免仅返回通用ValueError。

22项相关离线测试通过，尚未进行修正后的真实CPU试跑。只读恢复工具已支持本次CPU阶段失败，可读取候选实际镜像ID、镜像默认用户、层继承、临时文件UID/GID/模式、stderr及已存在备份。先运行下面的只读命令，取得这些真实证据后，再绑定只重做CPU试跑的计划；不重复镜像构建或备份：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\release\out\model-assets-cpu-readonly-recovery.ps1"
```

该诊断不创建容器、不上传、不chmod、不重建镜像、不改生产。旧失败标记和目录继续保留。

## 权限真实证据与仅CPU试跑审核

只读恢复回执recovery-8b9195090fbd41778b3c76e1a147db10/recovery.json SHA为c36b770d03e71dba9d6e3333dfe48d4d685d39a00b97a7d98a9058280a8aabbf。确认原review、driver.py、trial.json、trial-data均属于UID/GID1009，目录0700、文件0600；候选镜像默认用户为空即root，但cap-drop ALL使其不能绕过另一UID的私有权限。因此打开入口失败的原因已有实际权限及配置证据。

候选实际镜像ID为sha256:00921b2aac9e42bab56638ff523ab6f6994c5a7ca8890168d7854dfc1b148924，标签burnroom-app:model-assets-f3e1ea98b3f8；基础层验证通过，生产状态和备份仍有效。

本次仅CPU试跑计划：batch-review-1242c99b0ec34150bc890f6f457404ae/plan.json，SHA 534e2a605f4bfe98a73263dc497362f2deb82b97b561eb16b65cba429c50b0c7。scope=trial_existing_candidate_only，existing_image_id绑定上述实际ID，trial_identity=1009:1009；new_backup_authorized=false，candidate_build_authorized=false，无备份执行载荷。生产切换、GPU、Blender授权均为false，execution_approved仍为false。

执行时重新核验原锁、关闭开关、生产镜像/Compose/源输入和备份SHA；核验已有候选标签→实际ID及基础层继承。只新建独立review/trial-data目录；仅给这些新目录设置0750/0640/0770同组权限，以user=0:1009、cap-drop ALL运行同一镜像ID。旧失败目录及生产权限不改。容器保留4核8GiB、120秒、无网络/GPU/可写生产挂载及只读根限制，固定PYTHONPATH=/app。临时输出采用umask007，既有公共日志0600策略不变。

严格跳过docker build、备份helper、pg_dump和镜像tag创建，只复用已完成成果。必须使用专用--execute-approved-trial-only参数；之前的batch/resume执行参数不能启动这个计划。旧执行标记不删除，任何失败停止，保留日志和目录。

25项相关离线测试通过，覆盖仅CPU计划必须绑定已有镜像/账户、禁止构建授权、旧执行参数不能启动，以及原权限、安全边界和指纹测试。尚未做修正后的真实CPU试跑，不能宣称接口已在镜像中验收。

待用户明确批准仅本次CPU试跑后，在项目根目录执行：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\release\out\model-assets-approved-cpu-only.ps1"
```

执行前本项目提交保持暂停，SSH密码仅在自己的终端输入。成功后返回CPU回执、已复用镜像ID和生产未变的检查证据，再进入app-server切换审核。

## 第18步实际完成

用户批准CPU-only后，完整回执execution-b1144e1fc5284ff397c02e860e7e3646/batch-receipt.json校验通过，SHA f0cee1c92a78395e2ba35652ba0d7d01b688897e326beb0df7b7a8f95d1bafd9。候选主应用成功导入，21次实际接口请求、2份真实模型文件及75份冻结源码校验完成，cpu_trial_complete=true。备份和候选镜像均复用，没有重新备份/构建；生产运行状态未变，无Blender/GPU或数据库访问。已保存本地核验日志及第19步绑定草案，详见[app-server更新审核草案](MODEL_ASSET_APP_UPDATE_REVIEW.md)。
