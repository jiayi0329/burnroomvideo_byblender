# 第7.1C⑤：V15启动失败最小补丁审核

最新只读验收通过：launch-fix-inspect-8d5e2a4b677f435da908c4deb3bf75ab/runtime.json，SHA256 e88a559cfde087d8ffd2bde669fa2a9ce04eb107bf2349aa248674ec5dd36775。实际镜像和六份Compose身份/内容匹配，10份状态中无活动任务、无无效状态，渲染进程0，保护输入14份通过，剩余磁盘16190222360576字节。无远端写入或渲染。该结果仅为检查时快照，不是NVIDIA设备空闲检查或后续执行授权。部署前仍需新备份、CPU隔离试跑与最终计划，实际切换前重复受保护核查。

第二次只读检查1bd722d0明确在container_activity_and_inputs失败、退出127；前置运行身份/Compose校验已通过。调用中另有python别名遗漏，现与成功维护载荷统一为/usr/bin/python3。新增回归强制核对完整探针argv、127不回退重试，预检12项与窗口9项共21项通过。CLI直接附脱敏失败摘要，不需要只凭路径猜测。以上是检查工具修正，不改变候选包、原指纹或服务器。

预检修正补记：第一次launch-fix-inspect-f3140c84报告仅有ValueError，无法判断远端具体抛错点。核查发现检查器把输入清单传stdin，但原ACTIVITY_PROBE只读argv[1]的base64清单；现已按原契约传参，并记录脱敏failed_stage/error_code/command_exit_code。11项专项通过，含载荷实际执行替身；仍保留镜像、Compose、保护输入及活动门禁。未远端重跑、未更改候选补丁或线上服务。

日期：2026-12-10。已恢复feature/room8-v15-web-flow及此前stash修复；stash备份保留。本文是代码及候选包审核，**不是部署放行单**。未上传、构建镜像、重建服务、改数据库或提交新GPU任务。

## 现状与根因证据

服务器关闭回执为window-execution-1ba592b282474d108269c3aca1c239b9/window-receipt.json，SHA256为445076cfb379b670f8d73a8f04ad589c523caaa392e8823861dec146a85d5cc5。已核对实时options中的render_enabled=false、V15 enabled=false、private_inputs_configured=false。

线上两条失败任务20261210T113540Z_6d208a7e、20261210T113542Z_5d16e44c均0/432帧。后者报告ValueError/api_launch。尚未取得远端异常正文，不能声称掌握服务器抛错行。

源码与离线真实打包器复现确认：

- backend/services/room_v15_service.py的assemble原来输出到scene下面的render_jobs/job/packages。experiments/story18_package.py的prepare禁止output_root位于points父目录scene内，抛出Separate package output required。这是安全隔离约束，不能删掉。
- 同文件submit原来在assemble之后才写幂等索引。组装失败时索引缺失，因此相同键仍可创建新的失败目录。此前成功路径测试替换了assemble，遗漏实际目录布局。

## 最小补丁

部署只替换backend/services/room_v15_service.py：

1. 在独立CPU临时目录调用原packager，通过路径约束后复制到新预留任务的独立packages目录。临时目录正常及异常退出均清理；不修改冻结packager及原资产。授权控制文件仍走原服务端规则与validate。
2. 创建任务后、组装前，在GPU锁内保存原键索引及api_request。后续同键返回原任务，即使状态为failed也不新建任务。组装成功后更新配置签名与索引记录，原异步交接、GPU锁和NVIDIA验证保持。

此补丁不会自动修复两条历史失败任务缺失的索引，不删除失败任务，不改旧任务状态或数据库记录。旧键不能被宣称已经安全补齐；再次真实提交的键处理必须先核对旧请求证据并单独审核，不让用户自行清空浏览器存储换键。

前端保留409中文说明及已完成V15视频优先选择；这些是本地网页修改，不包含在本次服务器单文件补丁镜像中。固定18秒/432帧参数与V15视觉素材均不变。

## 候选包及指纹

私有输出目录：release/out/v15-release-review/launch-fix-review-954722f2135f4287a9766b1c93e648a2。

| 项目 | 值 |
| --- | --- |
| 候选文件 | candidate.tar.gz |
| 候选SHA256 | 76223ac74134ecf413f593e623ed7353a4e04b9a0de3c39dba380ab3b37f7760 |
| 候选镜像名，尚未构建 | burnroom-app:v15-launch-fix-2feac9d60729 |
| 基础镜像 | burnroom-app:v15-web-359bb469cd08 |
| 必须核验的基础镜像ID | sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0 |
| 旧服务文件SHA | 57e3c2aa8b30783ae259c776f6002443f5039ce53d6c19813ce6916f2a99993c |
| 新服务文件SHA | 2feac9d60729ea70487a7c05792667af22f4c5000f758172999d51bb9b27185b |

包中仅Dockerfile.review、单个install文件、patch-manifest.json。Dockerfile只继承旧镜像并COPY一个文件、设定关闭开关，不安装依赖、不含RUN。基础标签可变，因此以后执行器必须先核验实际镜像ID，不能仅信标签。

review.json另绑定关闭回执、实际六份Compose顺序/内容SHA、原172份安装文件及仅一处更新后的完整期望清单。包内manifest保留准备时状态，外部review.json附包SHA；不得把review.json修改为approved来代替执行授权。

## 已完成验证

- 103项后端及工具回归通过：包括真实packager目录隔离、失败后同键返回原任务、成功后原键复用、路径门禁、异步交接和失败日志。
- 46项前端单元、类型检查、Lint、生产构建通过。3D构建分块大于500kB告警仍存在。
- 75份冻结源码校验通过；未修改R3/V1、冻结V15、SQL、批准常量或Git设置。
- 新包确定性、单文件范围、关闭开关、错误镜像/回执拒绝、默认不SSH、操作日志及失败不重试均有离线测试。

此前扩大回归的SQL/R1字节及PowerShell策略问题未因此解决。不把上述离线结果等同于远端CPU隔离验收、真实GPU任务或视觉验收。

## 部署前尚需完成的步骤

1. 只读复核当前六份Compose、镜像ID、保护输入、活动任务与进程。入口：`python -B -m tools.integration.room8_v15_patch_review --inspect-runtime`；需要用户仅在自己的SSH终端输入密码。默认不带该参数只生成本地审核包，不连接服务器。
2. 新建本次补丁的备份和回滚标签，保存当前六份Compose、两条失败任务及其请求证据、现有V1/V15保护清单和必要数据库dump。12月9日备份早于失败任务，不能冒充本次完整备份；不得用旧四份Compose执行器强行适配。
3. 在无网络、无GPU的CPU隔离环境检验新镜像实际Python3.10导入及真实Room8输入打包，不POST任务、不触碰历史目录。仅代码编译不能替代这一步。
4. 生成新的部署/回滚执行计划并明确批准后才切换：保留当前六份Compose，追加仅image且关闭渲染的覆盖，只重建app-server，短暂中断API和视频。必须重新取得原维护锁并复核活动任务。不能复用旧五份Compose开启计划或旧应用部署计划。
5. 切换后只读验收options、sources、空间摘要、历史任务、报告及V1视频Range；新旧安装差异仅一个文件，保护输入不变。失败时仅在无活动任务/进程且持有锁条件下回退当前9d276a88应用镜像和审核过的关闭配置。环境未知时停止人工核查，不能盲重建。
6. 部署只读验收通过之后，另行审核一次真实V15网页任务。未包含在本次代码补丁准备中，不恢复两条失败任务续跑，不启动额外GPU任务。

## 当前结论

本地修复、测试与候选包完成；新备份、远端CPU隔离试跑、受保护部署执行器的新计划和最终上线批准仍未完成。当前保持提交关闭。不部署、不提交Git、不接B2、不改变MinIO或数据库结构。
