# 第7.1B：受保护执行器最终审核

实际结果补记：已找到成功执行8f574d9fab8e44f8a3fc0d5a71741695，2026-12-10T05:56:15Z完成（北京时间13:56）。本地deployment-receipt.json通过绑定校验；远端回执为/home/zhaojy/burnroom-prod/v15-web-359bb469cd08-8f574d9fab8e44f8a3fc0d5a71741695/deployment-receipt-f2f0cc9b.json。镜像ID为sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0，与随后只读诊断9ff72332一致。服务端只读验收及资产字节SHA通过，无回滚、GPU或数据库修改；尚不代表浏览器和新GPU任务验收。后续因仍预期旧镜像而拒绝的执行不应重跑或改保护条件绕过。下文批准前记录仅为历史；GPU仍未授权。

2026-12-10权限修正：首次执行在切换前因root:root/0644锁文件不可写停止，transition_attempted=false，无容器切换。只读预检84097af0确认该文件可读、备份回执可读写。现改为只读打开已有锁文件，继续同inode非阻塞LOCK_EX，不修改权限/内容或创建新锁；内核实际加锁失败仍停止。36项离线通过，远端实际加锁尚待执行。新计划app-update-review-67af870ff65643fead8b8e9dcb3556b7/approval-plan.json，SHA bcbb3c523063b1a0f070966cac0f3ef2b383350d83ad171305abaa7c6f411c30；下文旧计划已失效。沿用用户已批准的仅app-server更新与受控回退范围，不包含GPU。

2026-12-10。完成本地开发与离线检查，**尚未批准或执行部署**。之前的“仅备份”批准不延伸到本次服务更新。未进行GPU任务、数据库修改、MinIO写入或公网部署。

## 精确绑定

| 对象 | 值 |
| --- | --- |
| 候选镜像名 | burnroom-app:v15-web-359bb469cd08，尚未远端构建 |
| 候选tar SHA | 8f1d3bf3838c62f8050e8739abc7a635c5e0718f48778004047cbc3290c1c850 |
| 备份目录 | /data/zhaojy/burnroom-data/deploy-backups/20261209T154746Z-4191931 |
| 新备份回执SHA | 198b547c61ad2064ebb6bf5408f9cc849ad9c9a5a1758efa5c1400668f0bb30a |
| 实际回滚标签 | burnroom-app:rollback-20261209T154746Z-4191931 |
| 旧镜像ID | sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae |
| 审核计划 | release/out/v15-release-review/app-update-review-0586ac76ebde4f23a8e9ca79cd4633c8/approval-plan.json |
| 计划SHA | b40ef4911f321409c2cc4867992c7df3b92d51f1cebfec84cf24fca9687f1c48 |

计划固定候选包、备份回执、绑定记录、执行器源码、远端payload、活动探测与CPU检查代码的SHA。任何变化必须重新生成、复验并审核计划；不能用旧批准执行新代码。实际4份Compose路径/顺序/内容SHA全部保留在binding.json和执行清单中，不采用“最新包”或旧版固定配置脚本。

## 执行器行为

入口：`tools.integration.room8_v15_deploy`。默认只生成本地审核计划，不连接SSH。实际执行须显式提供已批准计划及SHA、应用更新标志和提交暂停确认；密码只由用户在终端输入。当前没有执行授权。

1. 本地核验tar、172份文件清单、备份回执/原请求/绑定记录及4份Compose SHA。
2. 远端重查唯一app-server、旧镜像ID、挂载及RW属性、Compose内容、项目活动状态、渲染/编码/协调器进程和14份原输入SHA。检查远端备份全部产物SHA、回执与回滚标签。
3. 宿主机取得原`.room_animation_gpu.lock`同一inode的非阻塞内核锁，跨越app-server重建持有，finally关闭。锁忙立即停止；不删除或截断锁文件。原room-jobs启动器仍使用该锁。旧Legacy入口依赖维护窗口禁止提交，不能把文件锁当成对旧API的全面访问控制。
4. 若候选镜像标签已存在则停止人工审核，不覆盖；为本次request_id新建私有发布目录。只上传已固定的tar到该目录，不覆盖旧安装目录。
5. CPU构建继承已核验旧镜像，不拉取、不安装依赖；使用runc/无网络/隐藏NVIDIA设备的临时CPU容器核对172份文件和Python3.10实际导入。检查失败不切换。
6. 临切换再次复核状态、原文件与Compose，使用原4份Compose加候选覆盖，仅`up app-server`，固定`--no-deps --no-build --pull never`。不修改数据库、MinIO、其他服务或挂载。
7. ROOM_JOB_RENDER_ENABLED和ROOM_JOB_V15_ENABLED均保持0，不配置新的私有输入根目录。本次不调用旧/api/render，也不创建新版渲染任务。
8. 只读核对options（两项渲染关闭及V15规格）、sources、原V1任务、空间摘要、report、14个点位、历史MP4单字节Range206和HEAD。通过原catalog签名，只在服务器回环9000读取GLB/检查图并核对实际长度/SHA，拒绝重定向及外部源，不记录签名URL。
9. 切换后核验新镜像/实际5份Compose/源SHA/活动状态，保存阶段、耗时、trace/request、HTTP结果与真实回执。不以测试夹具代替线上结果。

## 失败与回滚

- 切换前任何检查或构建失败：停止，旧服务保持原状。
- 已尝试切换后验收失败：重新检查原Compose、挂载、当前镜像范围、无活动任务、原输入和回滚覆盖SHA、回滚镜像ID，全部满足才仅回退app-server。回退仍关闭两项room-jobs提交。
- 候选无法运行时，只允许用旧镜像启动不接GPU、只读数据挂载、无网络的CPU容器检查活动状态；无法确认则不回滚，标记需人工审核。
- 有活动任务或原状态漂移即停止，不杀进程、不恢复DB dump、不回退数据卷、不删除日志或候选目录。
- SSH超时或响应无法解析标记outcome-unknown，保留request_id；远端可能仍在运行，禁止盲目重试。先只读读取远端进度/回执。
- 回退后的旧版可能缺report，不能把旧API能力误判为V15验收成功。真实回滚未演练，本轮只完成离线检查。

## 实际验证

发布14项、备份5项、执行器17项，共36项离线专项通过，覆盖真实候选覆盖文件比较、包漂移、计划漂移、活动/挂载/Compose/源漂移拒绝、锁顺序、关闭提交、HEAD、资源源限制/SHA、结果未知不重试及日志。Docker/SSH/HTTP均为替身或纯函数检查，未执行真实容器变更。

修正了覆盖文件比较中的过度转义，新增真实候选回归；未修改SQL、批准SHA或R3/V1/V15冻结文件。此前扩大回归233项的11失败/4错误/1跳过仍单列：工作区SQL/R1字节与PowerShell策略问题没有被本轮测试“豁免”。候选包原标准构建、解封后172/75份SHA及CPU导入的已通过证据继续保留。见[原审核单](ROOM8_V15_RELEASE_REVIEW.md)。

## 待用户明确批准的范围

维护窗口内：重新检查、上传固定包、CPU构建与检查、仅重建app-server、上述只读验收，以及满足安全条件时的应用回退。API/视频会短暂中断。保持本项目所有提交暂停。

**不包括GPU任务、参数滑块、新模型处理、数据库迁移/恢复、MinIO开放、B2或公网部署。** 获批后才提供绑定此计划SHA的执行命令。7.1C真实网页任务仍需之后单独批准。
