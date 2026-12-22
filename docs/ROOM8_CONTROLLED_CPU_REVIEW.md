# Room8受控参数CPU兼容检查准备

首次真实CPU试跑失败已定位：Blender4.2启动后、火烟构建前，冻结`blender_story18.construct`报告`18s preset must be guarded`；CPU准备脚本未复刻正式runner对control.files的快照guard合并。修复仅在独立CPU驱动中增加逐文件SHA验证、拒绝冲突、合并完整任务包guard并重新签名；冻结引擎和原检查不改。新增真实临时文件回归覆盖缺失guard补齐、签名、文件篡改/冲突拒绝。28项专项离线回归通过，尚未重新运行Blender。旧试跑目录`/tmp/controlled-v15-cpu-sj037_yt`及单次标记保留。后续执行与恢复日志使用release/out下短路径，避免Windows深层日志目录问题；首次FileNotFoundError与路径长度有关的判断仍待新路径实际运行核验。再次真实试跑须单独确认，不自动重试。

执行器准备完成：`tools.integration.controlled_v15_cpu`仅在显式`--execute-approved-cpu`及计划/执行材料SHA一致时执行一次；保留独占请求标记，失败不自动重试。上传公共源码及检查脚本到独立/tmp目录；用现有镜像ID、runc、断网、只读根文件系统、4CPU、8GiB及256 PID上限创建临时容器，不构建镜像。原数据挂载只读，仅嵌套挂载原GPU锁文件可写，复用原`gpu_lock`更新锁元信息并向CPU Blender子进程传FD。独立工作目录写入、上限1GiB；Blender限600秒，容器总限780秒，失败终止本次唯一容器并保留日志。前后复核镜像与Compose，逐份复核14份输入；不更新应用、数据库或提交开关。11组参数使用全新场景，电影control保持approved=false，不生成432帧授权。默认火舌/发光恒等、重复几何/发光/烟密度及实际时间回调检查已加入，真实Blender结果仍待单独批准执行。24项离线回归通过，不能替代Blender或视觉验收。

2026-12-18输入清点回执已复核：SHA`3d9c8cd95c4132fb9e01b0552d4e460bbb7ab5cc0f8d8b714ea92733132f53a7`，14份全部一致、运行镜像/Compose未变，无远端写入或Blender。新增独立`render_engine/controlled_v15/cpu_probe.py`草案，不纳入六份生产适配文件；依赖单独CPU审批、无GPU容器及原锁FD。检查真实构建、节点、时钟、曝光和重复烟密度求值，未实现或证明完整视觉及几何验收。20项专项离线检查通过。草案位于本次review目录`cpu-materials-01/draft-plan.json`，仍明确阻塞于独立容器监督器、锁传递和明确执行审批；尚无可运行的获批CPU命令。

2026-12-18。仅准备与只读清点；尚未批准、启动Blender或部署。

当前运行报告SHA：`185d63c5b5d332a9357827062d692e2b3042bf4e30704ceefc37c705c7582a51`。实际镜像`burnroom-app:model-assets-f3e1ea98b3f8`，ID`sha256:00921b2aac9e42bab56638ff523ab6f6994c5a7ca8890168d7854dfc1b148924`；Compose共13份，绑定其顺序及SHA。报告显示Blender4.2.0、项目活动任务/Blender/GPU进程均为零，非持续空闲保证。

已通过本地冻结源码校验；下一步只读核对8份私有V15输入、5份资产绑定及candidate.json，共14份原文件。`tools.integration.controlled_v15_inputs`绑定实际运行报告与Compose，远端仅docker ps/inspect/exec Python读取文件SHA；无复制、写入、创建容器、构建或渲染。运行状态或任何SHA变化即停，无自动重试。私有文件内容不进入公共日志。

入口与预检工具6项离线测试通过，覆盖SHA拒绝在SSH前停止、只读结果/日志、远端脚本语法及材料隔离。真实14份当前SHA尚待用户终端执行，不能称资产绑定已完成。

后续CPU执行须单独审核：沿用实际镜像和原维护锁、运行冲突检查，不暴露GPU，数据只读挂载，独立输出；4线程、8GiB、600秒，零渲染帧。验证11组签名参数的真实节点、回调、默认恒等、跳帧及重复求值。当前未提供可执行CPU批准命令，不开放网页提交。
