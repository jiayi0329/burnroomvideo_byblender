# 第17步：新资产候选补丁与接入差异核验

日期：2026-12-16。本轮只做本地源码恢复、字节校验、候选构建上下文准备和离线测试，未进行任何远端操作。候选包不是已构建镜像，不是部署许可。

## 两份已有接入文件已核实

依据第16步服务器runtime.json中的源码SHA，在本地Git历史中恢复匹配字节，并重新计算SHA，而非按提交名称推测生产代码。恢复文件只用于内容比较；对照时统一换行以排除显示噪声，原始字节SHA仍单独记录。

| 文件 | 匹配Git提交 | 真实内容差异 |
| --- | --- | --- |
| backend/api/main.py | 57b53f1541a988961ed12993a85105a49fcecd69 | 新增model_assets路由导入和app.include_router，共两处添加；旧路由和执行逻辑未移除 |
| backend/paths.py | 7a469533d66ca3d516f4cdcc7876e81322399363 | 新增7项模块位置映射及资产API、Blender脚本、处理配置的打包路径；原路径函数和迁移保护常量未改变 |

全部内容差异保存在候选目录entrypoint-diff.json，含生产SHA、本地SHA、匹配提交和字节形式。生产SHA分别为fac64b3e0200e6cfbe14c39f3e9f8e60e679e147891d10ab3f63f7898e91357c、9d2959735361e7496c1862b15c6f3dfef1e6308fb43cb7058c006bef637a2cdb。没有重新SSH或猜测远端文件内容。

## SQL处理范围

工作区SQL仍保持原字节6721529b13b05a8e7c8f5b2ee081261fa63b65e00bbdd7c51cb098ced782c064。Git HEAD中的SQL字节SHA与冻结值f87b9e6d1c6513fa7f8fe00c0fa2d3674796cd136cdc5b4c9080967fe97e5668一致，并验证工作区与该版本仅有CRLF/LF差异。只在新建sql-evidence目录写入已批准的Git原字节，写后重新校验；不修改工作区SQL、Git设置或保护常量。任意真实SQL内容变化或Git原字节指纹不匹配均停止。

本次app-server增量候选包不含SQL或数据库迁移，因此这条补丁路径不需要改动、复制或执行生产SQL。deploy/scripts/build.ps1整包路径中的原始SQL保护仍保留，未执行完整整包打包，不宣称整包CRLF阻塞已解除。

## 本次候选产物

目录：release/out/model-asset-release-review/candidate-28f0bd47ed8b4fd2a77c2878d7bd1f83/。

- candidate-review.json SHA：11c85559c9f823a1f9e2422e05d12bfe350672d0bbbb55d80852988a4da3db45。
- candidate-context.tar.gz SHA：3d146095405e9880b04593c1772e64a4c377958d417a0941c715328d9b75c2ee。
- 包内严格为Dockerfile和install下12份第16步已审核文件，无SQL、私有模型、环境文件、数据库、历史视频、前端验收服务或测试缓存。
- Dockerfile精确FROM生产快照镜像ID sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1；仅COPY这12份文件，8个写入/渲染开关ENV=0，无RUN、联网安装或依赖升级。
- 绑定同一份实际Compose清单及各自SHA、app-data挂载、12份安装文件SHA和75份冻结源校验。不更新冻结引擎、V1/V15资产或任务。
- backup_complete、cpu_trial_complete、execution_approved、deployment_approved均为false，candidate_image_id为null。此次runtime为第16步快照，未来任何执行前必须重新核对实际运行状态。

新增tools/integration/model_asset_candidate_prepare.py为本地准备入口，无SSH、Docker、部署或任务执行能力。源码SHA、Git原始SQL、运行回执SHA及关闭开关不满足时立即停止。使用既有operation_logging记录阶段、耗时及失败，核验输出位于Git忽略目录。

## 验证与下一批审核范围

9项相关离线测试通过（3项候选准备、6项发布审核）：SQL字节保护及拒绝真实变更、生产源码必须SHA精确匹配、候选包严格文件集合且不携带SQL、原文件不变、日志、确定性包、回执SHA及关闭开关拒绝。该测试没有构建镜像，没有运行Blender或GPU。

下一批建议合并审核“新备份＋候选CPU镜像构建＋一次隔离CPU试跑”，减少逐条批准；生产切换仍放在试跑回执返回之后审核。具体执行器和当次新备份绑定完成前不要求用户批准空泛操作。

准备的执行边界为：维护锁、无活动项目任务、实时镜像/Compose/输入SHA复查；新备份保持旧镜像回滚标签、实际Compose和选定历史输入，不执行恢复；候选构建不联网、不安装依赖；隔离试跑runc、无GPU/网络/公开端口、只读根目录、最多4核8GiB，临时独立数据目录，不挂可写生产数据。测试覆盖新资产路由挂载、ZIP/GLB校验、只读查询/报告/文件SHA及写开关拒绝；不能只检查import。独立临时测试数据不登记到生产。

此后仅app-server更新需绑定实际候选镜像ID和新备份SHA，保持8个开关关闭，依实际全部Compose追加候选镜像覆盖。上传/空间处理/CPU构建窗口及任何GPU任务都不随应用切换自动获批。
