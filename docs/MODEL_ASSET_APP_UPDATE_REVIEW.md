# 第19步：新资产app-server更新最终审核

## 获批执行结果

2026-12-16完整本地回执已核对：deployed=true、readonly_acceptance_passed=true、rollback_performed=false、inputs_unchanged=true，实际镜像ID与审核计划一致。28条HTTP检查记录包含切换前后检查；新资产options及列表200，V15报告200、视频Range206及HEAD200。未使用GPU、修改数据库、渲染或导入新资产。

回执：`release/out/model-asset-release-review/app-update-review-10fb3ebf370e491c9af1912aa2571c3d/execution-2bf8c246151f4377b4c1ae8166508625/deployment-receipt.json`；原字节SHA：`ef5f791514087d9d7afdbcbf22a533da32b418217f58eb37ab1e989f16c1d9fa`。trace_id：`asset-update-78925655274c47be9ad1e1b14537b5eb`。以下准备状态描述为执行前审核记录；本次执行已经完成，禁止重跑该单次计划。下一步进行网页只读验收，不将接口上线解释为生产新资产导入已完成。

2026-12-16。第18步隔离CPU接口试跑实际通过；第19步受保护执行器、只读HTTP验收及应用回退材料已完成，35项相关离线测试通过。尚未执行生产切换，等待用户单独批准。

## 最终绑定计划与授权范围

计划：`release/out/model-asset-release-review/app-update-review-10fb3ebf370e491c9af1912aa2571c3d/plan.json`。

计划原字节SHA：`c1e5e9605006b1328866fa56cd67c9a00698700db8b9357dc9a97c7aca739774`。配置、远端执行器及本地执行源码均绑定SHA；候选实际ID、CPU回执、备份回执和全部10份Compose与SHA均写入计划。执行标记尚不存在。

申请一次批准：复查实际运行身份、原维护锁、备份及候选镜像、无活动任务；保留全部10份实际Compose并追加仅app-server镜像和8个关闭开关的覆盖文件；仅重建app-server；执行GET/HEAD只读验收；失败时仅在运行身份仍匹配、锁仍有效且没有活动任务的条件下回退应用。API与视频读取可能短暂中断。

不重新构建镜像或备份，不启动Blender/GPU，不导入新资产、不开放上传/删除/处理/构建/渲染提交，不修改数据库或MinIO、不恢复数据库、不重建其他服务、不提交Git。若app-server停止，维护工具可能启动原镜像的无网络只读诊断容器，生产数据只读挂载，仅检查任务活动；这不是新的处理任务。

执行入口：`tools.integration.model_asset_app_update`；准备好的单次启动脚本为`release/out/model-assets-approved-app-update.ps1`，尚未运行。若失败保留回执和执行标记，禁止直接重跑或删除标记。

只读验收核对新资产options与列表、旧Room8空间摘要、V1和实际历史成功V15任务及报告、视频HEAD和单字节Range；要求视频SHA切换前后一致，记录真实request_id/trace_id。旧版本没有可选controlled配置字段时不误判失败；存在时仍必须关闭。新资产列表为空属于合法结果，不冒充生产导入已经通过。

## 已核实的真实结果

CPU回执：batch-review-1242c99b0ec34150bc890f6f457404ae/execution-b1144e1fc5284ff397c02e860e7e3646/batch-receipt.json，原字节SHA f0cee1c92a78395e2ba35652ba0d7d01b688897e326beb0df7b7a8f95d1bafd9。

- 候选标签burnroom-app:model-assets-f3e1ea98b3f8，实际ID sha256:00921b2aac9e42bab56638ff523ab6f6994c5a7ca8890168d7854dfc1b148924。
- 真实主应用在隔离容器内成功导入，21次实际ASGI请求完成，request_id均存在且唯一。包含200/201成功、预期403关闭拒绝、预期409 GLB不允许场景构建；这些预期拒绝不记为试跑失败。
- 已有真实BLEND/GLB两个输出的字节/SHA校验通过，GLB HEAD通过；临时合成ZIP/GLB登记、同键、上传校验、点位、空间处理和下载/删除检查通过。
- 75份冻结源码核验通过。未启动新的Blender构建、GPU任务或数据库访问；所有写入只在隔离临时目录。
- backup_reused、candidate_reused及runtime_unchanged均为true。deployed、production_rebuilt、gpu_used、database_modified、render_started均为false。原锁、关闭开关及生产状态的核对发生在试跑结束时；未来切换前必须再次检查。

远端回执路径/home/zhaojy/burnroom-prod/model-asset-batch-5f8025f9d2284b3dad07fb4942918b7d/batch-receipt.json。CPU试跑通过不代表新资产已登记到生产、完整网页生产链路或真实新资产火灾渲染已经验收。

## 已绑定的下一步材料

release/out/model-asset-release-review/app-update-draft-1b61f9fc709e483aac35e9248836908b/包含本地CPU验收摘要与app-update-draft.json，并记录本地核验操作日志。草案绑定候选实际ID、CPU回执SHA、12份安装源码SHA、原运行镜像/10份Compose及各自SHA、app-data挂载和8个关闭开关。

复用备份/data/zhaojy/burnroom-data/deploy-backups/20261216T031417Z-1356131，回执SHA 08c2174c15d9c569846d4474cafa13f1897b46362cf5d16c2b024d79ae9f6f34，回滚标签burnroom-app:rollback-20261216T031417Z-1356131。备份是应用回退、数据库dump及选定历史文件，不是全量数据卷或镜像导出；database_restore_tested=false，不安排恢复数据库。

## 拟提交批准的最小范围

准备好执行器后，一次批准拟覆盖：持原维护锁并复查镜像/Compose/候选标签实际ID、备份文件SHA、原输入和无活动项目任务；保留实际全部10份Compose，追加只影响app-server候选镜像与8个关闭开关的独立覆盖；仅重建app-server；做只读验收；失败且无活动项目任务、运行身份仍匹配时，只回退应用镜像/Compose。不改原Compose，不重建PostgreSQL/MinIO，不改数据库或历史资产。

候选镜像已构建通过，本阶段不重新构建、不升级依赖、不运行Blender/GPU。禁止自动开放上传、删除、空间处理、CPU构建和任何渲染提交。前端开发服务和服务器API发布分别记录，不把本地验收入口当作已部署正式网页。

## 更新后只读验收清单

| 检查 | 应有结果 |
| --- | --- |
| /api/model-assets/options | 200，新接口及静态扫描能力可查询；上传/删除/空间处理/CPU构建提交关闭 |
| /api/model-assets | 200，返回实际文件登记；生产尚无新资产时空列表正常 |
| 原Room8 options、sources、空间摘要 | 真实读取成功，原资产版本与边界信息不变，渲染开关关闭 |
| 已有V1/V15任务和报告 | 原任务可查询，真实字段及技术/人工审核状态不被改写 |
| 已有视频Range | 小范围读取206，Content-Range匹配，不生成或替换视频 |
| 安全运行记录 | 真实trace/request ID、明确失败阶段；日志不输出凭证或完整签名URL |

验收仅GET/HEAD，不提交上传、处理或渲染任务。生产没有新资产时不复制试验登记冒充导入；生产新资产完整链路留待下一批限定一份ZIP和一次必要CPU构建的受控窗口。

## 当前执行状态

最终执行器和离线检查已完成，35项测试通过，计划SHA已核对，尚未执行生产切换或回退。等待用户单独批准上述范围。
