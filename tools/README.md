# 诊断与手工集成

第7.1C⑬：room8_v15_new_task_window绑定已部署补丁的七份Compose及旧键missing证据，默认仅计划；启用追加第八份环境覆盖，关闭必须有实际enable回执。复用原锁和GPU空闲预检，本工具不生成键/POST任务。见[独立任务审核](../docs/ROOM8_V15_NEW_TASK_REVIEW.md)。

第7.1C⑫：room8_v15_pending_review默认只读GET并生成七份Compose下的阻塞任务草稿；收到原浏览器的SHA诊断导出后，显式--record路径 --inspect-key才SSH只读核对索引。无POST/清键/索引写入入口。见[旧键审核](../docs/ROOM8_V15_PENDING_REVIEW.md)。

第7.1C⑨：room8_v15_patch_deploy默认生成绑定实际CPU镜像与新备份的最终应用计划；显式批准才允许仅app-server切换及门禁满足的应用回退。v15_patch_deploy_payload复用原HTTP/资产/Compose helper函数，不执行旧构建状态机。见[最终审核](../docs/ROOM8_V15_PATCH_DEPLOY_REVIEW.md)。

第7.1C⑧：room8_v15_patch_trial默认审核新备份绑定的CPU构建/试跑计划，显式批准才SSH；v15_patch_trial_payload为惰性载荷，保留原锁、六份Compose与新备份校验，不重建生产服务或使用GPU。见[CPU审核](../docs/ROOM8_V15_CPU_TRIAL_REVIEW.md)。

第7.1C⑦：room8_v15_patch_backup默认校验已审核材料；显式--execute-approved-backup --submissions-paused仅执行新备份，严格回执与单次标记，无候选构建、服务切换或渲染。SSH密码仅在用户终端输入。

第7.1C⑥：room8_v15_patch_materials默认只生成本地备份、CPU构建/试跑和六份Compose部署/回滚材料，无SSH或部署动作；v15_patch_cpu是惰性隔离容器脚本。新备份及CPU回执到齐前，部署模板不可执行。见[执行材料审核](../docs/ROOM8_V15_PATCH_EXECUTION_REVIEW.md)。

第7.1C⑤：room8_v15_patch_review默认生成只含一个V15服务文件的确定性候选包，绑定关闭回执、六份Compose及安装清单；显式--inspect-runtime才进行SSH只读核验，不具备部署或GPU任务入口。复用操作日志，详见[补丁审核](../docs/ROOM8_V15_LAUNCH_FIX_REVIEW.md)。

第7.1C：integration/room8_v15_task_review只GET本机状态并生成未确认草稿；room8_v15_window默认生成审核计划，显式授权后才允许同镜像环境窗口变更，v15_window_payload为惰性远端载荷。复用operation_logging、原GPU锁、实际Compose与输入指纹，不提交GPU任务。关闭必须绑定实际启用回执，并拒绝活动任务。见[中文审核单](../docs/ROOM8_V15_TASK_REVIEW.md)。

第7.1B：`python -B -m tools.integration.room8_v15_deploy`默认只生成审核计划；计划绑定包、新备份、执行器及payload SHA，显式批准/计划SHA/提交暂停缺一不可。维护锁、只读验收、app-only及受控回退边界见[最终审核单](../docs/ROOM8_V15_DEPLOY_REVIEW.md)。本地专项通过不等于真实部署/回滚通过。

第7.1入口：`python -B -m tools.integration.room8_v15_release`做本地隔离组包及CPU检查，只复制匹配SHA的原字节，不转换换行；`--inspect-runtime`为显式SSH只读探测，需用户终端认证。无部署/GPU执行命令。见[中文审核单](../docs/ROOM8_V15_RELEASE_REVIEW.md)。

`python -B -m tools.integration.room8_v15 --help`提供V15已确认基线的源码验证、关闭授权的CPU打包、证据归档及只读挂载核验；没有渲染/部署/API提交子命令。私有输入和成果不进Git。操作、边界与提交顺序见[Room8 V15基线](../docs/ROOM8_V15_BASELINE.md)。

逐文件用途见[根清单](../README.md#完整文件清单)，现行资产流程见[房间指南](../docs/rendering/room_assets.md)。app兼容入口和根test_4dkankan已移除，只使用tools正式路径。

diagnostics用于上游户型探测/脱敏、对齐报告、材质/UV/高度、断面/墙面及可选绘图；Blender子目录F8-A只做原模型导入检查，不裁切/渲染。共用分析函数在render_engine/geometry/floorplan_alignment，报告外壳留在tools。Z轴/高度和487点依据继续保留，不重新设为Room8物理确认前置。

integration/probe_scene_api是手工联网检查，不属于自动回归或生产包；默认不请求，须显式--allow-network和注入DK_APPKEY。导入不自动加载.env，输出不包含真实场景、签名URL或凭证。当前可用`python -m tools.integration.probe_scene_api --help`只看帮助。

普通分析应在完整源码/安装包中运行。probe和F8-A实际源脚本可独立使用；不要复制已移除的兼容入口到/tmp。工具只在显式调用时生成独立诊断，不把技术报告等同于人工语义/画面通过。

发布白名单包含10份诊断Python，排除integration及私有返回包、JSON/图片/模型；额外脚本不因在tools目录就自动发布。原流程全文见[主题归档](../docs/archive/20261111_process/README.md)。
