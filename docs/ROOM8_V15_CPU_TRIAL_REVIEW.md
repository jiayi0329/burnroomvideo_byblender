# 第7.1C⑧：绑定新备份的候选CPU试跑审核

2026-12-11真实结果：用户按31997db4新计划执行成功；本地launch-fix-cpu-execution-64743e5e154048d6b4f03a48a7a0829e/cpu-trial-receipt.json的SHA为8af1a8a1ce1389a5f555f9ecc70248dfe56cdd8c97853351557d1c8839de8ed6，已与批准配置、新备份及候选包交叉核验。实际镜像ID sha256:f9c73846f83f44759b2b9ada0a5c27ee6b17771208ceff18fa415710d58676ad。CPU记录172安装、14输入、75冻结源通过，嵌套隔离与真实package validate通过、432帧schedule；事件总耗时1.865秒，不是内存峰值测量。远端日志/回执位于/home/zhaojy/burnroom-prod/v15-launch-fix-trial-ae22efc388da40ccbfccc63a9315ee9f。生产及输入未改变，无GPU、渲染、数据库或服务切换。CPU阶段已完成，不要重跑。下文此前准备/待执行内容为历史；正式应用切换仍需7.1C⑨独立计划与批准。

2026-12-11执行核查及修正：旧计划1e46732a的标记指向00640e4f首次执行。回执明确停止在verify_new_backup_and_base_image，candidate_image_id=null，未到独立目录/构建/试跑阶段；随后重跑因FileExistsError被本地阻止，8f0b8ad6仅为空目录。没有删除任何标记或重跑远端。

本地复现备份回执序列化差异：Windows副本有33个CRLF，固定SHA仍为f3514fce341c1c04988f26aa98661d1e8ee09526cd106158f298f8ced67af2a8；原审核Linux备份writer精确使用json.dumps(result,indent=2)，对应LF文本SHA为f52f4302b466df259b88132b3ecd439e498c0c6b5db6b97a9dfe9777d89795b2。原载荷错误地使用本地SHA比对远端字节。现为两份表示分别绑定固定SHA，远端仍要求原始字节精确匹配且JSON内容相等，不规范化远端文件、不接受任选指纹。实际远端原始SHA仍由新试跑先决校验确认；不修改回执、SQL或原保护常量。

最终修正计划：release/out/v15-release-review/launch-fix-cpu-review-31997db45d944526bd0e3cb4ae6f99fb/plan.json，SHA256 ede39ce18edae5e3ee50a05f27c4e4bd48e30c8dc35325f3377f98ab8977bed2。此前1e46732a、8c430388计划不再执行。新增Linux/Windows回执表示回归，相关44项离线通过；失败阶段细分为备份目录、远端回执、产物、基础/回滚标签、候选标签，回执返回两份SHA用于核查。沿用用户已批准的一次CPU构建/试跑范围，首次尚未进入构建阶段；新计划仍无生产切换或GPU授权，待用户手动执行，不自动重试。

2026-12-10。本轮只完成本地开发、材料绑定和离线测试，没有连接SSH、构建候选镜像或运行CPU容器，没有切换app-server，也没有GPU或数据库操作。此前“批准”仅覆盖新备份，本阶段需要新的明确批准。

## 固定输入及范围

| 对象 | 本次绑定 |
| --- | --- |
| 新备份回执 | launch-fix-backup-32c38198800f47b1af9870d666b7fef1/backup-receipt.json |
| 备份回执SHA256 | f3514fce341c1c04988f26aa98661d1e8ee09526cd106158f298f8ced67af2a8 |
| 备份目录 | /data/zhaojy/burnroom-data/deploy-backups/20261210T151903Z-203298 |
| 实际回滚标签 | burnroom-app:rollback-20261210T151903Z-203298 |
| 当前镜像ID | sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0 |
| 候选镜像名，尚未构建 | burnroom-app:v15-launch-fix-2feac9d60729 |
| 候选包SHA256 | 76223ac74134ecf413f593e623ed7353a4e04b9a0de3c39dba380ab3b37f7760 |
| 当前组合 | 关闭回执绑定的实际六份Compose，顺序与SHA均不变 |

本轮最终审核计划位于release/out/v15-release-review/launch-fix-cpu-review-1e46732a4fc943269ea61dddab786ee3/plan.json，SHA256为479f03a448aa60fbf3d91881686cb470951917f5140f5a14c42d35a27ab05b9d。旧0c6fa268计划被替代，不应执行。

计划绑定配置、执行器文件、远端载荷、新备份回执及候选包指纹。新代码或输入改变后必须重新审核，不改保护常量放行。

## 执行器与保护

入口tools.integration.room8_v15_patch_trial，默认仅生成本地计划。远端载荷在v15_patch_trial_payload.py中惰性保存，无导入即执行。

获批后步骤固定：

1. 检查候选包SHA、精确3个普通文件白名单、Dockerfile和单个服务模块SHA。要求当前镜像、六份Compose及持久挂载完全匹配，保护输入不变、无活动任务/渲染进程、无异常状态文件。
2. 只读打开原GPU维护锁同一inode并取得LOCK_EX|LOCK_NB；锁忙即停，不创建、删除、截断或修改权限。
3. 在服务器核对新备份回执文本SHA/内容、全部产物SHA、回滚标签及基础标签均指向原9d276a88镜像。候选标签已存在则停，不覆盖或自动复用。
4. 新建独立/home/zhaojy/burnroom-prod/v15-launch-fix-trial-请求号目录，写入候选及私有日志。Dockerfile固定无RUN，只COPY一份后端文件并保持镜像默认渲染关闭；使用docker build --pull=false --network=none，超时300秒。
5. 再检查基础镜像ID，记录候选不可变镜像ID；实际CPU运行使用该ID，避免依赖可变标签。
6. 运行原审核命令：runc、无网络、无GPU、只读根文件系统、真实数据盘只读挂载；2CPU、2GiB内存、128进程、256MiB临时目录，超时180秒。2GiB限制仅作用CPU试跑容器，不是Docker构建守护进程的内存硬配额。SSH总超时900秒。
7. CPU内核验172份安装文件、14份输入和75份冻结源；在/tmp复制并校验points，构造相同scene/rooms/Room8/render_jobs嵌套，确认旧packager仍正确拒绝嵌套输出，再验证新assemble隔离打包、control指纹及432帧schedule。只在临时容器设置通过校验所需标志，不改变生产环境。
8. 再查生产镜像、Compose、挂载、活动状态及保护输入，回传CPU结果、阶段、耗时、新镜像ID和日志路径。

不会启动Blender或FFmpeg，不运行API服务器或POST，不连接数据库，不重新烘焙。候选镜像构建和CPU容器会产生新文件、镜像层及Docker临时容器，这些属于拟批准的本阶段写入，不属于只读检查。

## 失败处理与回执

不执行生产回滚，因为本阶段从不切换生产应用。失败保留候选目录、build.log、cpu-stdout.log、cpu-stderr.log及阶段回执，不自动删文件或重跑。

CPU容器超时只尝试停止本次新建且标签request_id完全一致的v15-cpu-请求号容器；不能停止其他容器或app-server。标签无法确认、SSH断开或构建超时导致结果未知时停止并人工检查。不能宣称Docker客户端超时就一定清理了全部后台工作。

本地执行前创建单次execution-requested.json标记，失败/未知结果也不自动删除。只有真实回执明确cpu_trial_complete、生产未变、输入未变、GPU/部署/数据库/渲染均false且指纹/追踪匹配，才记录本阶段通过。

## 本地验证与实际待验收

9项新专项覆盖默认不SSH、批准参数、计划漂移、新备份漂移、成功/失败日志、单次保护、未知结果、载荷校验及维护锁忙拒绝。与备份/材料/补丁/窗口合计43项离线通过。测试使用临时夹具和Docker/SSH替身，没有生成真实CPU试跑回执。

CPU试跑通过仅说明真实资产的打包与配置链路通过，不代表真实任务提交、数据库摘要、Blender API、GPU、视频或视觉验收通过。其后才准备应用切换最终计划并另行批准；新GPU网页任务仍单独审核。

## 待批准范围

仅批准：在独立目录上传此候选、CPU构建一个候选镜像、运行一次上述隔离CPU试跑及受控停止本次超时临时容器。不批准app-server重建或镜像切换、GPU、数据库写入/恢复、MinIO、历史资产修改或Git提交。
