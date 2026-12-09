# 第7.1项：V15发布与回滚审核单

补充：已收到真实预检remote-inspect-af20e6588eb5458485ace178f9776957，旧镜像/挂载、8份私有输入及资产/边界通过，活动任务0、GPU无进程；只是该时刻快照。已生成maintenance-review-0d27e9692067424e819c6d575fa553f4下的本次中文材料、4份实际Compose命令数组与SHA清单。尚缺Compose内容SHA、pg_dump工具核验、新备份回执和受保护执行器最终适配，当前不放行部署。只读探测新增前两项查询，不执行dump、不读取容器环境或操作服务；旧backup-spatial/deploy-approved脚本固定旧组合，不能直接重跑。

2026-12-09。当前为7.1A本地审核包与回归；7.1B远端更新、7.1C网页GPU任务未执行。保留第4—6项成果，不开展7.2滑块或新模型上传。本文件不构成部署授权。

## 选定候选

| 项目 | 实际记录 |
| --- | --- |
| 分支 / 运行提交 | feature/room8-v15-web-flow / 357de52f9f01ccced1d2d07bab39f6bdea5bcb3d |
| 本地目录 | release/out/v15-release-review/candidate-a6ef4f211c2c446b94f034cd72cdc6ba/ |
| 发布包 | 上述目录内candidate.tar.gz，358334字节 |
| 包SHA256 | 8f1d3bf3838c62f8050e8739abc7a635c5e0718f48778004047cbc3290c1c850 |
| 拟用镜像名 | burnroom-app:v15-web-359bb469cd08，尚未在服务器构建 |
| 历史原镜像 | burnroom-app:spatial-readonly-aded5eb08095 |
| 原镜像预期ID | sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae，必须重新远端核对 |

包内有172份安装文件、files.sha256.json、build-provenance.json、Dockerfile.review、候选及回滚Compose覆盖草案。目录另有release-review.json、构建/导入日志及最终解封检查。不含8份私有输入、模型、纹理、视频、数据库dump或凭证。本次审核工具、测试与文档修正待用户提交；工具自身SHA已记录。重打包可能改变包SHA或候选标识，必须重新审核，不能按“最新包”选择。

## 两套指纹如何同时保留

- 正式R1要求LF，V15冻结R1要求CRLF，SHA不同。
- `/app/backend`、`/app/render_engine`、`/app/configs/render`保留正式API、旧R3入口和原SQL/R1/R2/R3校验。
- `/app/v15-runtime`独立保存全部75份V15冻结源与基线清单；`/app/experiments`仅提供相同冻结字节的CPU帮助模块。
- 后端runtime_source_root优先选独立目录；目录异常时关闭能力或拒绝，不回退另一套来源。源验证、任务打包与manifest绑定都使用该根，R3预检仍用原project_root。
- **本次不转换换行**：43份直接复制匹配冻结SHA的Git blob，其余32份复制匹配SHA的现存工作区字节。找不到原字节就停止。不修改批准SHA、冻结清单、SQL、R3/V1/V15资产或Git设置。
- 标准build.ps1在Git归档副本实际运行，保留全部原保护；只有构建子进程使用ExecutionPolicy Bypass，不改变系统策略，也不把副本写回工作区。

## 本地检查结果

1. 正式发布脚本打包成功；解包后SQL、正式引擎和V15的75份指纹同时通过。
2. 解包CPU导入：options=200，V15 code_available=true、enabled=false、private_inputs_configured=false；缺任务report=404。
3. 最终tar再次解封，172份安装文件逐份SHA与清单一致，Python源码逐份compile通过。普通Python没有执行Blender模块，不代表远端Blender API兼容已验收。
4. 专项134项通过：隔离组包、严格字节复制、日志、API/报告/R3行为、GPU锁与设备保护替身、V15基线及动画。日志见data/test-reports/v15-release-targeted-final.log。测试中的Blender/视频/锁均为替身，没有真实GPU执行。
5. 扩大后端/部署回归233项：217通过、11失败、4错误、1真实DB opt-in跳过。报告data/test-reports/v15-release-backend-deploy-01.json及同名log。失败涉及既有工作区SQL/R1字节与PowerShell策略；不能宣称全回归通过。
6. 专项曾因Windows TEMP短路径与生产规范路径不一致而失败；只将测试夹具根目录resolve，保留保护断言和生产实现，复验通过。

日志继续复用operation_logging，关联trace、阶段、结果和耗时。新入口默认只做本地组包，显式--inspect-runtime才连接SSH；不存在部署或GPU执行子命令。

## 部署前条件与只读预检

必须补齐：当前镜像/全部实际Compose/工作目录及挂载核验、8份私有输入与Room8资产/点位/candidate SHA、Blender/Python版本、磁盘、活动项目任务及GPU快照。历史回执不能替代当前探测。私有输入候选目录来自已确认的完整归档code目录，不从浏览器传入。

```powershell
Set-Location C:\Project\burnroomvideo_byblender
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.room8_v15_release --inspect-runtime
```

此命令仅SSH、docker ps/inspect、现有容器内指定文件只读核验、Blender版本及nvidia-smi查询，不读取环境变量/数据库/私有JSON内容，不上传或创建远端日志。密码仅在用户终端输入，失败不自动重试。test-fixtures下回执是离线替身，不作真实证据。

后续需单独批准维护窗口与新备份：保存旧镜像回滚标签、实际全部Compose、必要应用/输入快照及数据库dump，检查备份完整性。旧11月备份不能替代本次新备份；本轮未执行备份或恢复演练。

## 拟部署步骤：本轮不执行

1. 审核本次工具/测试/文档提交及选定包SHA；根据新探测和备份回执完成执行脚本最终审核。
2. 关闭所有提交入口，复核活动任务与原锁，上传选定包到独立新目录并校验SHA。
3. 仅以已核验旧镜像为基底CPU构建，不安装依赖；检查源文件与容器内Python导入。
4. 保留实际所有Compose，只追加app-server镜像覆盖。候选覆盖将ROOM_JOB_RENDER_ENABLED及ROOM_JOB_V15_ENABLED都设0，不改数据库、MinIO、其他服务或挂载。
5. 私有输入目录是否配置须在最终审批列明；当前包不设置该目录。原通用deploy.ps1会自动选择包并覆盖目录，本次不直接使用。
6. 先只读验收options/sources、历史任务、空间摘要、report、GLB/检查图及历史视频GET/HEAD/Range206。前端留在本机，不部署公网。不把旧V15实验归档伪装成新API任务。

## 失败与受控回滚

- 构建/指纹/导入失败：停止，保留旧app-server及候选目录，不切换。
- 切换后只读验收失败：确认无活动项目任务，才允许仅将app-server退回已备份旧镜像；保留实际Compose组合，使用rollback-image.override.review.yml继续关闭两项提交开关。
- 活动任务、镜像/挂载漂移、回滚条件不满足：停止自动操作并人工审核；不杀他人GPU进程、不恢复数据库dump、不回退数据卷或历史资产。
- 回退后检查旧API/资源/视频。旧API缺report时新版网页显示报告不可用并停用媒体，不伪造成功。
- 回滚覆盖草案通过离线保护检查，**实际回滚脚本需结合新现场信息最终审核，未在服务器执行或演练**。

部署批准只能包含app-server更新与受控回退，不包含GPU。7.1B只读验收通过后，7.1C仍单独申请一次真实网页V15任务。全量回归、当前远端、新备份和执行脚本的未决条件未消除前，不能宣布可直接部署。
