# 第7.1C⑥：新备份、CPU试跑与部署/回滚材料

第7.1C⑦真实备份结果：用户终端执行成功，本地回执launch-fix-backup-32c38198800f47b1af9870d666b7fef1/backup-receipt.json的SHA256为f3514fce341c1c04988f26aa98661d1e8ee09526cd106158f298f8ced67af2a8，已核验25份选定文件、六份Compose SHA匹配。远端目录/data/zhaojy/burnroom-data/deploy-backups/20261210T151903Z-203298；实际回滚标签burnroom-app:rollback-20261210T151903Z-203298。dump格式已检查、未恢复测试；无GPU/服务重建/原输入改变。下述“待备份”是此前准备记录：现在仅备份阶段完成，CPU构建/试跑及部署仍待各自审核批准。

第7.1C⑦补记：用户已明确批准仅执行新备份，不包含CPU构建/试跑或服务切换。新增room8_v15_patch_backup入口绑定本材料SHA与所有文件，默认仅校验、不SSH；须同时--execute-approved-backup和--submissions-paused才执行备份。6项专项通过，覆盖材料漂移、关闭授权、六份Compose/25文件回执、关联日志、失败/超时保存和单次标记阻止盲重跑。尚待用户在终端输入SSH密码执行，未记录真实备份成功。

已批准备份命令：`python -B -m tools.integration.room8_v15_patch_backup --execute-approved-backup --submissions-paused`。运行前确认所有客户端提交暂停。执行前写本地backup-execution-requested.json，任何失败或认证中断也不自动删除；结果未知须检查远端再决定新计划。新备份回执核验完成后，另行审核CPU阶段。

2026-12-10。当前仅完成本地材料准备，远端备份、镜像构建、CPU试跑、生产切换均未执行。本文件不授予执行权限，也不包含GPU渲染授权。既有渲染开关保持关闭。

## 本次证据绑定

| 对象 | 绑定 |
| --- | --- |
| 只读成功报告 | launch-fix-inspect-8d5e2a4b677f435da908c4deb3bf75ab/runtime.json |
| 报告SHA256 | e88a559cfde087d8ffd2bde669fa2a9ce04eb107bf2349aa248674ec5dd36775 |
| 关闭回执SHA256 | 445076cfb379b670f8d73a8f04ad589c523caaa392e8823861dec146a85d5cc5 |
| 单文件候选SHA256 | 76223ac74134ecf413f593e623ed7353a4e04b9a0de3c39dba380ab3b37f7760 |
| 当前基础镜像ID | sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0 |
| 拟构建镜像，尚未存在验证 | burnroom-app:v15-launch-fix-2feac9d60729 |

最新材料目录位于release/out/v15-release-review/launch-fix-materials-197e07e2958e482b8a4b65fae1fedf95；materials-review.json SHA256为668f55cef4204683be6b7f3104e17403458d0d6ea9b63faef4cefe3d20ac7012。旧7218564f材料缺少最终构建命令模板，已被本材料取代。

生成入口：`python -B -m tools.integration.room8_v15_patch_materials`，只写本地Git忽略目录，不连接SSH。材料清单逐一记录SHA；修改后必须重建审核材料，不能改approved字段放行。

## 一：新备份材料

文件：backup-request.review.json、backup-host.review.py。

采用已核验的维护备份helper及原备份载荷，不改原实现；新增前置只读收集两条失败任务的指定文件SHA，再把它们纳入原保护清单。所有容器Python调用使用已验证的/usr/bin/python3；保护探针仍使用base64命令行参数契约。

预期保存：

- 当前应用部署包、旧镜像回滚标签及实际六份Compose，各自SHA。
- PostgreSQL自定义格式dump，使用pg_restore --list检查格式；不恢复数据库，不宣称已完成恢复演练。
- 原14份保护输入与V1指定5份记录/视频。
- 两条失败任务20261210T113540Z_6d208a7e、20261210T113542Z_5d16e44c各3份文件：status.json、config_snapshot.json、api_failure.json。要求状态仍failed、文件无重定向且不超过1MiB；只保存，不改历史任务。

合计至少25份选定文件。不等于全数据卷备份，不复制全部432帧V15归档，不伪称包含未记录的api_request或幂等索引。历史V15完整归档继续保留原位置。

备份前后重新核验运行身份、六份Compose、原输入、任务与进程；数据库服务/工具由原helper核验。任何变化停止，不自动清理或重试。执行后必须检查新回执及产物SHA，才可把新回滚标签代入后续计划。12月9日旧备份不能替代此次备份。

备份预算沿用维护工具单个命令300秒、总执行上限建议1800秒。现有镜像仅增加本地回滚标签；无镜像全量导出、无服务重建、无GPU操作。

## 二：CPU构建及隔离试跑材料

文件：build-command.review.json、cpu-trial-command.review.json、cpu-trial.review.py。

构建前必须取得新备份回执，复核基础标签对应固定9d276a88镜像ID、候选标签尚不存在、原GPU维护锁可取得且无活动任务。候选仅3个普通文件，须精确白名单解包到新目录；不得覆盖旧包。构建模板使用--pull=false、--network=none，Dockerfile无RUN或依赖安装，超时300秒。构建后再次校验基础镜像ID并记录新镜像ID。

CPU容器命令已生成结构化参数数组：--runtime runc、--network none、--read-only、NVIDIA_VISIBLE_DEVICES=void、数据盘只读挂载；限制2CPU、2GiB内存、128进程、256MiB /tmp，试跑超时180秒。解释器固定/usr/bin/python3，日志落容器/tmp，退出随容器销毁。不得直接把材料中的命令拿到生产容器内运行。

试跑内容：

1. 校验完整172份安装文件（仅一个服务文件变化）及14份输入；验证75份冻结源码。
2. 只复制真实points.json至临时scene-copy，校验复制前后SHA一致；模型仍从只读真实资产读取。
3. 在临时scene/rooms/Room8/render_jobs/cpu-only中构造与线上相同的嵌套。先确认冻结packager仍拒绝scene内部输出，再调用新assemble验证隔离打包及复制逻辑、control SHA和432帧schedule。
4. 完成后再次验证只读输入，没有启动Blender、FFmpeg、API服务或数据库连接，也不创建正式任务。

为通过原授权校验，仅在该无网络、无GPU的短命CPU容器进程设置V15环境标志；不会改变app-server或启用生产提交。试跑不调用submit，因此只能证明实际输入的打包与校验链路，不能代替真实API/幂等/数据库/GPU验收。

## 三：部署及回滚材料

文件：deployment.review.json、app-image.override.review.yml、rollback-image.override.template.yml。

当前deployment.review.json明确executable=false，因为新备份和CPU回执均尚不存在。部署参数保留六份实际Compose顺序，追加第七份image覆盖，只重建app-server，带--no-deps、--no-build、--pull never；显式关闭总渲染、V15及私有输入。API和视频预计短暂中断。不改原Compose、其他服务或挂载。

待两份回执完成后再生成最终执行器计划：绑定候选、新镜像ID、执行器及载荷SHA、新备份、真实回滚标签与覆盖文件SHA。切换前持有原维护锁同一inode并重复身份/任务/进程/保护输入检查。旧四份、五份Compose计划禁止复用。

切换后只读验收options关闭、sources、空间摘要、任务报告、V1视频HEAD/Range、GLB及检查图。安装172份SHA与原输入必须一致，仅服务文件变化。未做真实GPU任务前不能宣称新任务闭环完成。

失败回滚只允许应用级回退：重新确认无活动任务/进程、持有原锁、实际镜像属于审核范围、原六份Compose和回滚覆盖SHA不变，才重建app-server到新备份保存的9d276a88镜像。不得恢复数据库、删除失败任务或修改历史状态。SSH结果未知或条件不满足时停止人工核验，不自动反复重建。

## 审核与执行顺序

离线验证：本轮材料专项7项，连同补丁/窗口/任务准备及相关后端共115项通过，日志在data/test-reports/v15-patch-materials.log。载荷已编译、命令参数/SHA/日志和保护条件经替身检查；没有真实备份、候选镜像或CPU试跑回执。

1. 审核并批准仅新备份；执行后核验回执。
2. 绑定新备份，审核并批准CPU候选构建/隔离试跑；生产app-server不切换。
3. 基于两份实际回执完成最终部署/回滚计划，另行批准app-server更新。
4. 只读上线验收通过后，再单独审核一次网页GPU任务。旧失败请求键缺失证据需先核对，不盲目换键重发。

本轮仅材料与离线检查；没有执行上述远端步骤，不提交Git、不改SQL或冻结V1/R3/V15，不接B2。
