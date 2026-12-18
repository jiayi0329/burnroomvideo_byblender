# Burnroom：单房间火灾演示系统

2026-12-17新增[四维看看云端导入](docs/VENDOR_CLOUD_IMPORT.md)：按sceneCode查询模型与点位，确认后由后端获取并登记独立扫描资产，复用现有校验/预览/空间处理。当前仅本地开发及离线验证，未配置真实授权或部署；不使用带看roomId，不自动启动渲染。

新资产接口第4步（本地）：[独立CPU构建与BLEND／GLB派生](docs/MODEL_SCENE_BUILD.md)，默认提交关闭，真实Blender构建尚待验证。

新资产接口第3步（本地）：[点位、工程层高与起火落点核验](docs/MODEL_SPATIAL_CONTEXT.md)，不自动开放渲染。

2026-12-15本地接口进度：新扫描资产已支持独立空间配置版本、CPU裁切派生OBJ、配置与处理报告下载及网页预览；尚未部署或接入新模型渲染。范围、开关和验收边界见[空间处理说明](docs/MODEL_SPATIAL_PROCESSING.md)。

更新：2026-11-13。工程基线已进入main；源码已结束兼容期，只保留backend、render_engine、tools、deploy、tests等正式路径，没有app/release源码或test旧包。Room8 V1已阶段性出片，暂不重渲染；新路径与操作日志在3be7124完成服务器最小验收，本场景真实数据库导入及关系/API核对也已通过。

输入灾后扫描、户型及全景相机点位，输出独立房间资产和程序化火灾视频。它是演示/复盘辅助，不是CFD、真实起火原因认定或已完成的灾前重建。

## 先看这里

2026-12-14最新接口批次：按用户要求先补业务接口、渲染后置。首批ZIP/GLB上传、格式与SHA校验、独立文件登记、预览、原文件下载及逻辑删除已本地实现；新增`backend/api/model_assets.py`及`backend/services/model_assets.py`，网页从场景资源库进入。ZIP待空间配置，GLB仅预览，不复制Room8坐标/边界/22号点。123项后端、66项前端、8项离线浏览器及类型检查/Lint/构建通过，未部署或执行Blender。能力、限制、文件职责及后续接口顺序见[上传资产接口](docs/MODEL_ASSET_IMPORT.md)。

2026-12-14受控参数后续批次：五项滑块和独立渲染适配已本地实现（黑烟、曝光、火舌高度、火焰发光、主要蔓延时长），105项后端/60项前端/6项离线浏览器回归通过。尚未部署或进行真实Blender验证，提交开关保持关闭。具体默认值、限制和验证边界见[受控参数说明](docs/ROOM8_CONTROLLED_PARAMETERS.md)。

2026-12-14批次1：新增独立V15受控黑烟密度和曝光参数，本地开发与离线验证；尚未部署或进行新参数Blender视觉验收。固定V15和75份冻结源码保持原指纹。参数、文件职责与下一批合并审核边界见[受控参数说明](docs/ROOM8_CONTROLLED_PARAMETERS.md)。

2026-12-14当前交付：Room8 V15首次真实网页任务20261213T144225Z_06ab5751已完成432帧/18秒，真实进度、报告、播放/拖动/下载闭环通过，用户已认可新成片。本地和服务器提交均关闭。技术代码锚点为用户提交64dfb8df，用户认可另存本地交付档案，未冒充导师认可或服务器审核同步。PR及版本说明见[网页闭环交付记录](docs/ROOM8_V15_WEB_DELIVERY.md)。下文各日期为研发历史，不作为当前授权。

2026-12-09后续：用户要求贴地蔓延朝后续火舌位置推进并同步时间。V14独立原型以单源四邻域引导场统一贴地/火舌时间，旧黑烟场保留，9秒主火体几何不变；34项相关离线测试通过，尚未新渲染，不能宣称斜坡视觉问题已解决。见PROJECT_STATUS。

2026-12-09：用户指定的111111.png经SHA确认就是V08的9秒Combined原图，当前方向改为恢复该连片大火、保留V09侧缘黑烟。独立V13复用原大火构建与参数，早期保留V11火舌，停用V12幕墙；24项相关离线测试通过，尚未真实渲染。见PROJECT_STATUS。

2026-12-08后续：用户已确认V11单火舌，独立V12开始开发贴面燃烧层与连续火带，保留原火舌/黑烟/机位。39项离线测试通过，无新GPU图；真实支撑候选约19.96㎡，高差边缘仍使低位载体分成多个部分，不能宣称已实现全Room8连片大火。当前证据和下一轮6/9秒视觉核验范围见PROJECT_STATUS。

2026-12-08：用户否决12秒短片早期锥形火体，当前转为独立V11火焰形态修正；保留V09黑烟与机位，原R3火舌作为可见主体，旧高包络降为低位连接层。仅代码及离线验证，候选落点偏移的表面高度、Blender适配与视觉仍待核验；下述成片技术通过记录不代表效果验收通过。见PROJECT_STATUS。

2026-12-04当前方向：冻结用户已选择的V09侧缘版程序化火焰与黑烟＋EEVEE。经用户确认构图及授权，独立12秒/24fps/1280×720短片已真实生成，288帧、完整解码及130份附件SHA核验通过，用户/导师视觉审核待定，证据见PROJECT_STATUS及RELEASES。主配置保持默认关闭，批准范围绑定私有执行包，不修改旧R3启动器或指纹。Mantaflow证据保留、不追加烘焙；B2须导师认可A且用户明确授权后启动，B1仓库外独立并行。既有网页/API/数据库/MinIO及历史资产不变。

| 想了解什么 | 文档 |
| --- | --- |
| 产品范围与验收 | [PRD](docs/PRD.md) |
| 当前链路和目标系统 | [Architecture](docs/ARCHITECTURE.md) |
| 进度/下一步/未验收项 | [项目状态](docs/PROJECT_STATUS.md) |
| 11月19日现场冲刺 / 按钮及放行清单 | [演示操作清单](docs/DEMO_20261119.md) |
| Room8 V1及工程验收、部署回退 | [发布基线](docs/RELEASES.md) |
| ID/版本/文件/数据库/MinIO关系 | [数据规范](docs/DATA_ASSET_SPEC.md) |
| 房间资产 / R3样式 / 动画运行 | [资产](docs/rendering/room_assets.md) · [R3](docs/rendering/style.md) · [动画](docs/rendering/animation.md) |
| 真实数据库导入结果与维护 | [PostgreSQL](docs/database.md) |
| 老师要求的按钮/API/任务执行日志 | [日志实现与验收边界](docs/OBSERVABILITY.md) |
| 后续开发必须遵守的约束 | [AGENTS](AGENTS.md) · [CLAUDE](CLAUDE.md) |
| 旧实验与迁移过程 | [主题归档](docs/archive/20261111_process/README.md) |

## 当前能力与限制

### Mantaflow简化原型：执行与审核

第一阶段配置为`configs/experiments/mantaflow_prototype_v01.json`：3×3×2.7m域，最长边64格，名义64×64×58、体素4.6875cm；顶板底面Z=2.2m、厚0.14m，front通风、其余域边界碰撞。这是简化试验箱，不是Room8层高。单个0.5×0.5×0.18m Fire+Smoke源，0.25秒开始烟、0.75秒开始燃料，燃料1.2、温差控制1.5、向上初速度0.8m/s。Volume Info的density/flame/temperature分别驱动烟密度、发光与黑体颜色；密度倍率1.5、发光8、艺术温度映射1000–2400K，不是实测事故温度。

6秒/12fps、帧1–73（72时间间隔，实际求解子步数未知），关闭高分辨率Noise，MODULAR/OpenVDB缓存。只计划1/3/6秒三张640×360、64采样EEVEE图。预算上限：4线程、进程组RSS采样阈值8GiB、缓存4GiB、启动空余磁盘至少6GiB；构建90秒、烘焙900秒、三图渲染300秒。0.5秒采样存在延迟，不是操作系统硬配额。CPU时间、内存、缓存及GPU实际耗时/显存尚未测量，不把上限当实测。复用原GPU锁、冲突检查、温度保护与NVIDIA图形验证。

本机可执行的离线命令，不启动Blender：

```powershell
& .\release\out\backend-test-env\python.exe -B -m experiments.run_mantaflow --action plan
& .\release\out\backend-test-env\python.exe -B -m unittest tests.engine.test_mantaflow_prototype -q
```

下一轮Linux审核模板（本轮未执行）：先将独立源码放在私有实验目录，不覆盖生产/app。CPU构建可用默认关闭配置；真实模拟/渲染须用户明确批准后另建私有授权配置、生成新计划，核对其精确snapshot SHA。默认配置直接bake/render会拒绝，不能仅加命令参数越过开关。所有阶段一次性，不自动重试。

```bash
python3 -B -m experiments.run_mantaflow --action plan --config <reviewed-private-config.json> --output-root /app/data/experiments/mantaflow-prototype --data-root /app/data
python3 -B -m experiments.run_mantaflow --action build --snapshot <new-run>/snapshot.json
python3 -B -m experiments.run_mantaflow --action bake --snapshot <new-run>/snapshot.json --approved-snapshot-sha <exact-SHA256> --confirm-experiment
python3 -B -m experiments.run_mantaflow --action render --snapshot <new-run>/snapshot.json --approved-snapshot-sha <exact-SHA256> --confirm-experiment
```

产物分别为prototype.blend/build-receipt、cache和baked.blend/cache-receipt、独立进程重载后的render-receipt及三张PNG；另有Blender日志、公共结构化操作日志、资源采样和CPU时间。缓存校验包括源码/配置绑定、文件SHA、非空VDB及重载density/flame字段。这些技术成功不等于视觉认可。MODULAR分离烘焙与着色复验；REPLAY依赖播放，不用于本实验；ALL捆绑阶段不利定位，首轮不开放。OpenVDB是缓存格式，不是其他模拟方法。

第二阶段仅提供`dynamic_emitter`和`install_dynamic_source`候选：既有四邻域到达场生成薄的连续发射网格，烟/火两个来源共享单源传播顺序，无逐格流源、无可见V07火体。逐帧回调更新网格并标记依赖图；handler不随blend持久化，后续烘焙进程须重注册。当前执行器拒绝dynamic_emission/Room8，不声称动态源已影响缓存。第一阶段通过后，需固定源/动态源两份独立缓存的空间对照；若无差异、断连或异常则停止。最小替代候选为少量相邻宽火带源分段激活，另审后实现，不退回V07或每格一个流源。

本机无Blender：CPU场景构建、API运行、真实模拟、缓存重载、EEVEE图片与视觉均未验收。Blender 4.2官方RNA已静态核对；运行时字段缺失、枚举不支持或参数被钳位立即失败，不删检查。三张静态图不足以证明翻腾运动，后续需单独批准少量相邻帧或运动预览。未通过前不进入Room8。本轮未获得可读取的真实火灾照片文件，只依据用户文字目标。

CPU构建首轮已在远端Blender 4.2尝试，失败于Flow创建后的依赖图更新，内部异常为NoneType.getDataPointer，缓存采样0字节。修正后CPU构建将域/源/顶板的流体修改器保持休眠以避免半配置求值；仅另行批准的bake分支整体启用。没有关闭GPU锁或授权检查，也未增加隐式烘焙。24项专项/62项相关离线测试通过，真实修正复验待完成；不能把休眠场景构建成功当作求解器或缓存成功。

后续修正版CPU复验已通过：Blender 4.2成功保存prototype.blend（482976字节，SHA ed4667c4b9ba176070f3fdcd81a9fb6c96f96167b3de3a240529651def101063），启动器约1.005秒，进程峰值RSS约289MiB；依旧无缓存、无模拟和渲染。构建/保存路径可用，模拟求值、缓存重载和视觉仍未验证。6秒简化模拟及三图的独立执行包待用户再次批准，不复用旧CPU构建快照改签运行；以此补充为当前状态。

2026-11-30最新实测：candidate-02已完成批准的6秒顺序烘焙、缓存重载及1/3/6秒三图；缓存200.53MiB，73帧VDB完整，30份取回附件SHA一致，NVIDIA L20验证通过。自然火焰与黑烟视觉尚未通过：火体仍偏淡橙模糊，烟层不易辨认。下一步只建议基于同一缓存做有限的字段/着色诊断，不自动重烘焙或迁移Room8。详见PROJECT_STATUS及私有release/out/mantaflow-minimal-review/candidate-02/visual-review/index.html；前述“尚未模拟”均为历史阶段状态。

后续A6/B6/C6同缓存真实对照已完成（release/out/mantaflow-abc-review/candidate-01/visual-review/index.html）：A关闭烟消光仍模糊，C仅改色未改善轮廓，B在原背景下烟不易辨认；缓存与场景控制保持一致。没有证据把问题唯一归因于烟、色阶或模拟分辨率。建议只用一张同缓存A6的tile2控制进一步区分EEVEE采样影响，不自动追加、重烘焙或迁移Room8。视觉未通过，Combined关闭。

- Room8：独立裁切/UV材质贴图保留、13内部点BFS、R3火烟、独立overview、NVIDIA GPU动画、MP4与回执已远端跑通。正式视频24秒/1280×720/24fps/576帧；当次约6分钟，证据和限制见发布基线。
- XY人工核验为6条房间记录、22个点位，不是6个有效渲染房间；22客厅、32门口、42户型外、Room11无效。仅Room8有完整资产/视频验收。
- PostgreSQL本场景已导入版本1：6条房间记录、5条有效、22点，人工关联及查询核对通过；Room8指定6份交付已上传MinIO并登记，重复登记、任务关系和视频签名Range读取通过。
- 新版Room8/R3任务API已部署57b53f1：来源/旧任务查询、4秒48帧NVIDIA短片（80.125秒）、新旧视频Range及同键复用通过；新短片待人工审核，完整trace未提取。前端、权限及东莞公网展示尚未完成。
- 公共HTTP/主要CLI/Room8关联日志已实现；远端HTTP和Room8单帧GPU任务日志已核验。新版API完整操作JSONL及真实前端按钮日志另行验收。
- floor_z=-1.35m是平层工程近似；火焰生命周期偏短、后段烟为主，Hybrid、复杂积顶、火烟按墙裁切及灾前重建仍待解决。V1保留，不为文档整理重渲染。

## 分类标准和实际调用链

按职责分：Backend提供接口/数据编排，Engine处理几何/传播/效果/视频，Tools核验输入，Tests验证功能，Deploy打包/部署，Configs保存公共预设，Docs说明规则。按用途再区分正式实现、Legacy、诊断、测试、当前规范、历史资料和私有产物。是否保留依据引用/测试/证据，不按名字随意删文件。

```text
Legacy HTTP：backend.api.main → legacy F6/F7/F8-C → 场景根output.mp4 → 旧MinIO分享
房间资产：核验/review → geometry面级裁切 → candidate → Blender F8-B → 基础blend/GLB与检查图
Room8视频：jobs安全启动器 → Blender F8-E + R3/内部BFS → PNG → 编码/解码验证 → 独立任务MP4
```

F8-A是原OBJ导入检查，B是独立资产，C是旧视频，D是静帧，E是动画worker。业务Python不得import bpy；只在Blender进程运行专用脚本，任务从jobs启动器创建。旧POST /api/render会处理场景根旧视频，不能替代Room8入口。

源码指纹现在是26份引擎Python和3份公共预设，共29份；没有旧兼容脚本/配置副本。旧28/40文件或V1原任务不能用新代码改签续跑。R1/R2/R3是三个不同版本，仍各保留一份，默认R3。

## 常用操作与执行位置

本地PowerShell、完整项目、已安装依赖的Python：

```powershell
python -B -m tests.run_regression --list
python -B -m tests.run_regression
python -B -m tests.run_regression --group engine
python -m render_engine.jobs.run_room_animation --help
python -m backend.cli.import_rooms --help
.\deploy\scripts\build.ps1
```

本机已有隔离解释器可用`release/out/backend-test-env/Scripts/python.exe`代替python。操作日志实现已纳入离线回归；结果见tests/README.md。先前基线303项（301通过、2跳过）及9项F6/F7合成逻辑为历史证据，不代替远端验收。默认回归不运行真实timeline写入、真实数据库或手工API，跳过不算通过。

WinSCP负责上传明确版本安装包/核验输入、下载产物；不在远端编辑代码。远程SSH进入已有Compose目录，按当前指南执行原环境核验、资产/渲染或数据库操作。deploy.ps1会连接SSH/SCP、备份并解压；构建/重建、导入和渲染须分别安排，本页不自动执行。禁止本地启动Docker/服务器。

## 私有数据和产物（不在Git文件清单中）

| 位置/文件 | 代表什么 |
| --- | --- |
| data/<scene>/；服务器app-data；容器/app/data | 实际扫描、核验、房间资产和任务；三者通过SHA/版本核对，不凭mtime认定正式版本 |
| mesh.obj / MTL / 贴图 / points.json / 全景图 | 原始完整模型、材质、相机姿态和拓扑 |
| diagnostics/<类型>/<版本> | 户型探测、alignment_report、overlay、review、导入/高度/断面证据 |
| rooms/<room>/<asset_version>/candidate.json、asset/ | 裁切候选及基础room.blend/room.glb、manifest/validation、检查图 |
| style_round*/<版本>/ | 各轮独立样帧、effective_settings、sample_manifest和展示副本 |
| render_jobs/<run_id>/ | 配置快照、room_timeline、帧、状态、尝试日志、视频和回执 |
| config_snapshot / render_manifest / timing_report / video_receipt | 任务冻结输入、实际帧/相机/产物、耗时及视频技术检查，不能混用 |
| PostgreSQL数据盘 | 场景/房间/点位/人工关系/文件/任务摘要；SQL文件不是实际数据 |
| MinIO数据盘 | 已上传对象，磁盘文件存在不等于已上传/已登记；签名不让内网地址自动公网可达 |
| release/out/ | 被忽略的安装包、测试环境/报告、迁移前备份和V1归档；不是保留两套正式源码 |

每个manifest须结合所在目录判断含义；JSON运行状态不是人工验收。原模型、review、基础房间和旧视频不覆盖；恢复先到独立目录，不修改历史SHA。

## 下一步

2026-11-18最新：19日前现场真实浏览器闭环优先，登录/RBAC/公网/Grafana等延后。真实空间摘要已完成隔离、备份、批准的app-server更新及网页验收；本机摘要开启，GPU提交仍关闭。下一步协调安全GPU空闲窗口并单独批准一次test短片，验收新任务/进度/新MP4闭环；受控提交离线通过不等于已真实出片。具体状态与逐按钮操作见[演示清单](docs/DEMO_20261119.md)。

工程基线、本场景数据导入及Room8产物登记已验收，任务API核心路径已通过。网页已接通Room8真实GLB、14个关联点、三张检查图、V1视频、11顶点边界及历史起火点；运行、SSH隧道及验收见[前端说明](frontend/README.md)。第二房间、生命周期/Hybrid、权限与公网展示各自排期。

登记与API在`feat/room8-web-registration-api`完成，前端从同步提交f2fc0ef派生`feature/frontend-mvp`开发。首批822528a、第二批57b53f1的历史验收边界不变。前端只读连接新版API；GLB/检查图经本机受限代理与用户SSH隧道读取，视频走后端Range接口。2026-11-18仅空间摘要应用更新获批并完成，当前镜像`spatial-readonly-aded5eb08095`、实际四份Compose及备份/回退见[发布记录](docs/RELEASES.md)。未创建新任务或改写归档V1，未部署公网。

main合并、标签、部署和真实数据写入不自动执行。当前源码提交号不冒充V1原远端checkout；完整交付与缺失附件以RELEASES为准。

## 完整文件清单

下面逐项列出本次整理后可提交的文件（含待提交文档），不包含Git内部目录、被忽略数据/缓存和本地工具环境。后续新增/删除文件应同步本表；归档原文只供追溯。目录README只维护专项边界，不重复本总表。

清单共 **398** 个文件。

<details>
<summary>experiments：独立视觉实验（51份，不在生产R3保护清单/部署包）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [experiments/__init__.py](experiments/__init__.py) | 独立实验包边界 | CPU离线 |
| [experiments/continuous_field.py](experiments/continuous_field.py) | 单源四邻域到达时间、凹边界/障碍、未来火烟状态接口 | CPU离线，不能渲染 |
| [experiments/visual_state.py](experiments/visual_state.py) | 连续时间裁切/房间裁切、焊接闭合火烟及屋顶层几何 | CPU，无CFD |
| [experiments/scenario_timeline.py](experiments/scenario_timeline.py) | 绝对时间分镜、火烟单元事件及几何覆盖面积报告 | CPU，非物理预测 |
| [experiments/visual_composition.py](experiments/visual_composition.py) | 连续支持上的不规则R3火舌簇、卷曲烟柱及活动边界适配 | CPU，视觉待实测 |
| [experiments/visual_review.py](experiments/visual_review.py) | A—E对照配置与正交构图拟合 | CPU，不授权渲染 |
| [experiments/conflagration.py](experiments/conflagration.py) | 连续大火主体高度场、平滑阶段及稀疏表面细节 | CPU，视觉待实测 |
| [experiments/conflagration_material.py](experiments/conflagration_material.py) | 旧共享空间火体、消光黑烟与逐时材质检查 | V06/V07历史对照，视觉未通过，退出主线 |
| [experiments/mantaflow_plan.py](experiments/mantaflow_plan.py) | 简化原型契约、帧/预算计划、连续薄发射面、缓存指纹 | CPU；不读取Room8、不启动Blender |
| [experiments/blender_mantaflow.py](experiments/blender_mantaflow.py) | Blender 4.2气体域、单源、顶板、字段材质、动态发射候选回调 | API运行/缓存效应待真实验证 |
| [experiments/run_mantaflow.py](experiments/run_mantaflow.py) | 默认离线计划；独立构建/烘焙/重载渲染、原锁及资源监测 | 烘焙/渲染默认关闭，拒绝Room8/第二阶段执行 |
| [experiments/mantaflow_worker.py](experiments/mantaflow_worker.py) | 继承锁的Blender进程、分阶段回执及非零缓存字段检查 | 未真实执行；不代表视觉通过 |
| [experiments/mantaflow_diagnostics.py](experiments/mantaflow_diagnostics.py) | 字段范围、火烟重叠、连通性、空间/高度分布、近顶面积与A/B/C单因素方案 | CPU；不把静态分布解释为完整运动 |
| [experiments/blender_mantaflow_diagnostics.py](experiments/blender_mantaflow_diagnostics.py) | 原材质节点/镜头/灯光/EEVEE审计、现有缓存字段读取及分项材质候选 | 无烘焙/渲染操作；温度含义分开记录 |
| [experiments/mantaflow_inspect_worker.py](experiments/mantaflow_inspect_worker.py) | 继承原锁的只读Blender探针，1/3/6秒CPU统计，原缓存/场景前后SHA校验 | 尚待真实只读核验；不保存原BLEND |
| [experiments/mantaflow_abc_worker.py](experiments/mantaflow_abc_worker.py) | 原缓存A6/B6/C6独立材质渲染，固定机位/曝光/灯光/采样，原缓存前后SHA校验 | 独立GPU授权与原锁必需；不烘焙、不保存原场景 |
| [experiments/blender_visual.py](experiments/blender_visual.py) | 独立Blender集合、材质/屋顶/相机和绝对时间适配 | 尚未Blender视觉验收 |
| [experiments/run_visual.py](experiments/run_visual.py) | 默认CPU计划；后续独立批准后复用GPU锁的关键帧入口 | 不接生产API |
| [experiments/blender_worker.py](experiments/blender_worker.py) | 继承锁与指纹/NVIDIA检查的独立关键帧worker | 禁止直接绕过启动器 |
| [experiments/smoke_billows.py](experiments/smoke_billows.py) | V09到达场驱动稀疏烟源、绝对时间上升/碰顶扩展、边界及烟团预算 | 程序化视觉，非流体模拟，未真实渲染 |
| [experiments/blender_smoke_billows.py](experiments/blender_smoke_billows.py) | 独立体积烟团、零密度软边、共享噪声及生命周期；关闭旧烟罩 | Blender节点与视觉待验收 |
| [experiments/smoke_volume_field.py](experiments/smoke_volume_field.py) | V10烟团核合并、密度饱和/平滑、房间掩码、单体积载体与浮点切片 | CPU视觉密度场，非流体模拟 |
| [experiments/blender_smoke_field.py](experiments/blender_smoke_field.py) | 单一烟体、共享密度浮点纹理、显式Z插值和统一散射/吸收 | 无独立渲染入口；Blender实际输出待验收 |
| [experiments/upper_smoke.py](experiments/upper_smoke.py) | V09原烟团不变，仅对已到顶烟团新增上层扩展，数量/高度/独立预算 | 非物理烟量，数量与不透明度分开 |
| [experiments/blender_upper_smoke.py](experiments/blender_upper_smoke.py) | 共享原V09烟雾网格及材质，新增有界上层对象池及数量回执 | 默认渲染关闭，真实效果待复验 |
| [experiments/ceiling_coverage.py](experiments/ceiling_coverage.py) | 由原传播路径计算全房间顶部到达图及覆盖采样，拒绝不可达区域 | 不是物理预测/像素可见率 |
| [experiments/blender_covered_smoke.py](experiments/blender_covered_smoke.py) | 保留V09烟团，增加真实多边形边界内的顶部连贯烟层 | 独立体积，非平面贴图；真实渲染待验收 |
| [experiments/edge_smoke.py](experiments/edge_smoke.py) | 固定参考视角下的前沿/两端烟层下沿、边界带及到达时间控制 | 绝对时间、CPU投影检查，非物理预测 |
| [experiments/blender_edge_smoke.py](experiments/blender_edge_smoke.py) | 保留V09烟团与顶部层，新增相连的侧缘烟体；原光学系数不变 | 非平面幕布，真实GPU/视觉待验收 |
| [experiments/shortfilm_plan.py](experiments/shortfilm_plan.py) | 冻结已选视觉、12秒分镜/时钟、持续燃烧检查及CPU线框布局 | 纯CPU，无渲染入口 |
| [experiments/blender_shortfilm.py](experiments/blender_shortfilm.py) | 独立镜头/输出适配、保留材质12fps时钟、实际扫描遮挡门禁 | 仅供受控Blender进程调用，非GPU启动器 |
| [experiments/r3_front_fire.py](experiments/r3_front_fire.py) | 原R3火舌/低位连接层、活动根部与边界检查 | CPU候选，不代表视觉通过 |
| [experiments/front_fire_surface_audit.py](experiments/front_fire_surface_audit.py) | 冻结真实扫描根部投影/悬浮/穿插的只读检查与报告 | 采样非完整碰撞，不启动GPU |
| [experiments/front_fire_placement.py](experiments/front_fire_placement.py) | 扫描支持根部的固定XY/原R3分支计划与输入绑定 | 未解决组明确阻塞，不统一抬高 |
| [experiments/blender_r3_front_fire.py](experiments/blender_r3_front_fire.py) | 委托冻结场景/烟，隔离替换可见火焰 | 构建适配，无GPU启动入口 |
| [experiments/ground_fire.py](experiments/ground_fire.py) | 扫描支撑高度、贴面燃烧及到达时间等值火带 | 不将支撑面当真实燃料，CPU候选 |
| [experiments/blender_ground_fire.py](experiments/blender_ground_fire.py) | 保留V11火舌/黑烟，加入无正密度底值的世界噪声火带 | 受快照保护的Blender构建适配，无渲染CLI |
| [experiments/blender_reference_fire.py](experiments/blender_reference_fire.py) | V13恢复用户指定V08大火，保留当前黑烟与早期V11火舌 | 来源/快照保护，无GPU入口 |
| [experiments/guided_fire_timeline.py](experiments/guided_fire_timeline.py) | 后续火舌位置引导单源前沿、贴地/火舌统一时刻 | 原烟场保留，顺序冲突明确报告 |
| [experiments/blender_guided_timeline.py](experiments/blender_guided_timeline.py) | 隔离构建中绑定同步火场，保留原黑烟与形态 | 临时绑定必恢复，无GPU入口 |
| [experiments/preview_contract.py](experiments/preview_contract.py) | V14全局4—8秒、48帧独立预览契约与视频核验 | 不放宽正式片契约，离线不渲染 |
| [experiments/story18_clock.py](experiments/story18_clock.py) | V15传播进度/动态双时钟与烟源启动重排 | 烟团保留实际年龄，原源码不改 |
| [experiments/blender_story18.py](experiments/blender_story18.py) | 独立18秒Blender场景时钟适配 | 保留火烟材质，非渲染入口 |
| [experiments/story18_contract.py](experiments/story18_contract.py) | 432帧、18秒/24fps/720p独立执行契约 | 原12秒与4秒契约不放宽 |
| [experiments/blender_story18_worker.py](experiments/blender_story18_worker.py) | 成功运行worker原字节版本化，生命周期/逐帧校验 | Blender专用，必须继承GPU锁 |
| [experiments/story18_runner.py](experiments/story18_runner.py) | 18秒独立任务启动、资源限制、编码/完整解码 | 需显式授权，非生产API |
| [experiments/story18_prepare.py](experiments/story18_prepare.py) | 签名前保留原staged六份输入保护 | 复用通用planner，不改R3 |
| [experiments/story18_package.py](experiments/story18_package.py) | 冻结源/私有输入验证与关闭授权的CPU打包 | 无SSH/渲染，不依赖out脚本 |
| [experiments/shortfilm_contract.py](experiments/shortfilm_contract.py) | 固定12秒授权/资源契约、实际机位、288帧及MP4核验 | 不导入Blender、不调用API |
| [experiments/run_shortfilm.py](experiments/run_shortfilm.py) | 独立短片GPU锁/冲突检查、资源监测、编码及完整解码 | 仅已批准且隔离的执行包，默认不运行 |
| [experiments/blender_shortfilm_worker.py](experiments/blender_shortfilm_worker.py) | 继承锁，逐帧绝对时间求值/渲染、NVIDIA和机位校验 | 不调整冻结火烟材质，不重烘焙 |

</details>

<details>
<summary>frontend：本地中文前端（70份，不含本机env、私有截图及日志）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [frontend/.gitignore](frontend/.gitignore) | 依赖、构建及测试报告忽略规则 | 本地前端 |
| [frontend/.oxlintrc.json](frontend/.oxlintrc.json) | 前端静态检查规则 | 本地前端 |
| [frontend/.prettierignore](frontend/.prettierignore) | 格式化排除规则 | 本地前端 |
| [frontend/.prettierrc.json](frontend/.prettierrc.json) | 源码格式规范 | 本地前端 |
| [frontend/README.md](frontend/README.md) | 本地运行、验证及后续接入边界 | 本地前端 |
| [frontend/components.json](frontend/components.json) | shadcn/ui别名与主题配置 | 本地前端 |
| [frontend/local/readonly-proxy.ts](frontend/local/readonly-proxy.ts) | 受限读取/资产代理及默认关闭的test提交、SHA验证及脱敏关联日志 | 本机Vite，不是生产网关 |
| [frontend/e2e/controlled-job.spec.ts](frontend/e2e/controlled-job.spec.ts) | 隔离确认提交、任务号恢复、真实契约轮询及断线保护回归 | 离线浏览器夹具，非真实GPU证据 |
| [frontend/src/features/jobs/submission.ts](frontend/src/features/jobs/submission.ts) | test白名单、提交前保存幂等键、超时不自动重发及真实任务号保存 | 本地前端，默认禁用真实提交 |
| [frontend/local/submission-reservation.ts](frontend/local/submission-reservation.ts) | 本机审核ID下持久保留一个键/配置SHA | 上游请求前，默认不开启 |
| [frontend/src/features/jobs/submissionReservation.test.ts](frontend/src/features/jobs/submissionReservation.test.ts) | 单键并发、换键拒绝及代理失败日志 | 临时文件/上游替身 |
| [frontend/src/features/jobs/pendingDiagnostic.ts](frontend/src/features/jobs/pendingDiagnostic.ts) | 原浏览器旧键SHA及配置只读导出 | 不清键、不请求API |
| [frontend/src/features/jobs/pendingDiagnostic.test.ts](frontend/src/features/jobs/pendingDiagnostic.test.ts) | 不输出原键、不写存储或请求网络 | 离线测试 |
| [frontend/src/features/jobs/submission.test.tsx](frontend/src/features/jobs/submission.test.tsx) | 提交白名单/日志/未知响应原键复用与重复点击回归 | 离线测试 |
| [frontend/src/features/jobs/TestSubmissionPanel.tsx](frontend/src/features/jobs/TestSubmissionPanel.tsx) | 真实受控配置摘要、明确确认、机位及单次请求锁 | 本地前端 |
| [frontend/src/features/jobs/useJob.ts](frontend/src/features/jobs/useJob.ts) | 指定任务GET轮询、错误停止、手动重取及切换隔离 | 本地前端 |
| [frontend/src/features/jobs/v15.ts](frontend/src/features/jobs/v15.ts) | V15固定能力契约与默认关闭校验 | 本地前端 |
| [frontend/src/features/jobs/videoSelection.ts](frontend/src/features/jobs/videoSelection.ts) | 同版本已完成真实V15视频优先及版本标签 | 不伪造归档任务 |
| [frontend/src/features/jobs/videoSelection.test.ts](frontend/src/features/jobs/videoSelection.test.ts) | 视频选择和错误资产隔离 | 离线测试 |
| [frontend/src/features/jobs/report.ts](frontend/src/features/jobs/report.ts) | 报告归属、状态、数值及同任务视频地址校验 | 本地前端 |
| [frontend/src/features/jobs/useReport.ts](frontend/src/features/jobs/useReport.ts) | 报告轮询、取消、手动重取及旧响应隔离 | 本地前端 |
| [frontend/src/features/jobs/JobReportPanel.tsx](frontend/src/features/jobs/JobReportPanel.tsx) | 技术/人工记录、采样资源、错误与有限事件展示 | 本地前端 |
| [frontend/src/features/jobs/report.test.tsx](frontend/src/features/jobs/report.test.tsx) | 报告归属、失效媒体保护及请求隔离回归 | 离线测试 |
| [frontend/e2e/v15-flow.spec.ts](frontend/e2e/v15-flow.spec.ts) | V15确认、独立开关、任务恢复、报告及窄屏流程 | 离线浏览器夹具，非真实GPU证据 |
| [frontend/src/features/resources/SpatialPanel.tsx](frontend/src/features/resources/SpatialPanel.tsx) | 核对版本/GLB/点位后显示归档边界、真实成员及历史起火点 | 本地只读前端，真实接口已验收 |
| [frontend/src/features/resources/SpatialPanel.test.tsx](frontend/src/features/resources/SpatialPanel.test.tsx) | 摘要门禁、GLB不匹配拒绝及换版本清图回归 | 离线测试 |
| [frontend/playwright.live.config.ts](frontend/playwright.live.config.ts) | 显式真实资源浏览器验收配置 | 本机Edge/已连接隧道 |
| [frontend/e2e-live/room8.spec.ts](frontend/e2e-live/room8.spec.ts) | GLB/点位/三图、V1历史、新V15成片/失败报告及响应式 | 显式只读联网测试，不提交任务 |
| [frontend/src/features/resources/ResourceProvider.tsx](frontend/src/features/resources/ResourceProvider.tsx) | 真实来源、资产、点位、历史读取及刷新 | 本地前端 |
| [frontend/src/features/resources/ResourceProvider.test.tsx](frontend/src/features/resources/ResourceProvider.test.tsx) | 断线保留、恢复身份与缺少配置回归 | 离线测试 |
| [frontend/src/features/resources/context.ts](frontend/src/features/resources/context.ts) | 跨页资源与连接状态上下文 | 本地前端 |
| [frontend/src/features/resources/contracts.ts](frontend/src/features/resources/contracts.ts) | 真实响应校验与点位坐标适配 | 本地前端 |
| [frontend/src/features/resources/contracts.test.ts](frontend/src/features/resources/contracts.test.ts) | 响应拒绝、坐标与代理日志脱敏回归 | 离线测试 |
| [frontend/src/features/room-preview/ModelCanvas.tsx](frontend/src/features/room-preview/ModelCanvas.tsx) | R3F/Drei真实GLB、点位、相机控制及空间检查 | 浏览器WebGL |
| [frontend/src/features/room-preview/previewScene.ts](frontend/src/features/room-preview/previewScene.ts) | 网页独立材质副本校正扫描透射 | 原GLB/纹理/UV不变 |
| [frontend/src/features/room-preview/previewScene.test.ts](frontend/src/features/room-preview/previewScene.test.ts) | 缓存材质/共享纹理及几何保护 | 离线测试 |
| [frontend/src/features/room-preview/PointInspector.tsx](frontend/src/features/room-preview/PointInspector.tsx) | 点位只读选择、原始/GLB坐标及图例 | 本地前端 |
| [frontend/src/features/room-preview/PointInspector.test.tsx](frontend/src/features/room-preview/PointInspector.test.tsx) | 点位详情、选择取消与空数据回归 | 离线测试 |
| [frontend/src/features/room-preview/RoomPreview.test.tsx](frontend/src/features/room-preview/RoomPreview.test.tsx) | 媒体失败追踪、重取及资源切换回归 | 离线测试 |
| [frontend/e2e/workspace.spec.ts](frontend/e2e/workspace.spec.ts) | 真实浏览器中文交互与响应式验收 | 本地前端 |
| [frontend/index.html](frontend/index.html) | 中文应用文档入口 | 本地前端 |
| [frontend/public/favicon.svg](frontend/public/favicon.svg) | 本地品牌图标，避免浏览器默认图标404 | 浏览器静态资源 |
| [frontend/package-lock.json](frontend/package-lock.json) | 锁定前端依赖 | 本地前端 |
| [frontend/package.json](frontend/package.json) | 依赖与开发/检查脚本 | 本地前端 |
| [frontend/playwright.config.ts](frontend/playwright.config.ts) | 本机Edge浏览器检查配置 | 本地前端 |
| [frontend/src/App.test.tsx](frontend/src/App.test.tsx) | 导航、参数、状态与无真实请求回归 | 本地前端 |
| [frontend/src/App.tsx](frontend/src/App.tsx) | 统一布局与四页路由 | 本地前端 |
| [frontend/src/components/PageHeading.tsx](frontend/src/components/PageHeading.tsx) | 页面标题与操作区域 | 本地前端 |
| [frontend/src/components/StatusPanel.tsx](frontend/src/components/StatusPanel.tsx) | 统一资源状态、错误与追踪展示 | 本地前端 |
| [frontend/src/components/TaskMonitor.tsx](frontend/src/components/TaskMonitor.tsx) | 任务流程占位，不生成运行进度 | 本地前端 |
| [frontend/src/components/ui/button.tsx](frontend/src/components/ui/button.tsx) | shadcn风格Radix/CVA按钮 | 本地前端 |
| [frontend/src/features/room-preview/RoomPreview.tsx](frontend/src/features/room-preview/RoomPreview.tsx) | 真实模型/检查图/视频切换、错误重取、全屏与下载 | 本地前端 |
| [frontend/src/features/simulation/ParameterPanel.tsx](frontend/src/features/simulation/ParameterPanel.tsx) | 演示参数草稿、校验、差异与重置 | 本地前端 |
| [frontend/src/index.css](frontend/src/index.css) | 深色工业主题与响应式布局 | 本地前端 |
| [frontend/src/lib/api/client.test.ts](frontend/src/lib/api/client.test.ts) | 请求拒绝、脱敏、关联与无重试回归 | 本地前端 |
| [frontend/src/lib/api/client.ts](frontend/src/lib/api/client.ts) | 默认关闭的只读请求适配与安全错误 | 本地前端 |
| [frontend/src/lib/api/contracts.ts](frontend/src/lib/api/contracts.ts) | 现有业务身份与请求字段类型 | 本地前端 |
| [frontend/src/lib/telemetry/operations.test.ts](frontend/src/lib/telemetry/operations.test.ts) | 事件关联、失败脱敏与传输隔离回归 | 本地前端 |
| [frontend/src/lib/telemetry/operations.ts](frontend/src/lib/telemetry/operations.ts) | 本地事件契约，默认无接收和持久化 | 本地前端 |
| [frontend/src/lib/utils.ts](frontend/src/lib/utils.ts) | 组件样式合并工具 | 本地前端 |
| [frontend/src/main.tsx](frontend/src/main.tsx) | React挂载入口 | 本地前端 |
| [frontend/src/pages/ResultsPage.tsx](frontend/src/pages/ResultsPage.tsx) | 任务与成果中心 | 本地前端 |
| [frontend/src/pages/RoomProcessingPage.tsx](frontend/src/pages/RoomProcessingPage.tsx) | 房间处理工作台 | 本地前端 |
| [frontend/src/pages/SceneLibraryPage.tsx](frontend/src/pages/SceneLibraryPage.tsx) | 场景资源库 | 本地前端 |
| [frontend/src/pages/SimulationPage.tsx](frontend/src/pages/SimulationPage.tsx) | 火灾模拟工作台 | 本地前端 |
| [frontend/tsconfig.app.json](frontend/tsconfig.app.json) | 应用TypeScript配置 | 本地前端 |
| [frontend/tsconfig.json](frontend/tsconfig.json) | TypeScript项目引用 | 本地前端 |
| [frontend/tsconfig.node.json](frontend/tsconfig.node.json) | 构建配置TypeScript检查 | 本地前端 |
| [frontend/vite.config.ts](frontend/vite.config.ts) | React/Tailwind插件、别名及本机预览 | 本地前端 |
| [frontend/vitest.config.ts](frontend/vitest.config.ts) | 离线组件与日志契约测试配置 | 本地前端 |

</details>

<details>
<summary>根目录（10份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [.dockerignore](.dockerignore) | Docker构建白名单，排除私有数据和凭证；不等于Git忽略规则 | 配置/规则 |
| [.gitattributes](.gitattributes) | Shell/SQL固定LF；R1/R2/R3分别固定原批准换行，保护跨平台字节指纹 | 配置/规则 |
| [.gitignore](.gitignore) | 不提交私有data、安装包、备份、凭证及缓存 | 配置/规则 |
| [AGENTS.md](AGENTS.md) | 接续开发工具读取的规则，固定新API/CLI/前端/后台操作日志与测试要求 | 文档/约束 |
| [CLAUDE.md](CLAUDE.md) | 进程隔离、数据保护、远端环境、编码、打包和Git硬约束 | 文档/约束 |
| [Dockerfile](Dockerfile) | 应用镜像依赖与backend.api.main:app启动命令；本地不运行Docker | 配置/规则 |
| [README.md](README.md) | 项目入口、分类标准、全部文件用途及当前运行边界；本清单在此统一维护 | 文档/约束 |
| [docker-compose.yml](docker-compose.yml) | 根开发服务配置；生产使用deploy模板，当前不拆服务 | 配置/规则 |
| [requirements-diagnostics.txt](requirements-diagnostics.txt) | 可选Matplotlib诊断绘图依赖，与生产镜像分离 | 配置/规则 |
| [requirements.txt](requirements.txt) | 生产Python固定依赖，本文档整理不调整版本 | 配置/规则 |

</details>

<details>
<summary>backend：后端实现（32份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [backend/README.md](backend/README.md) | 后端接口、任务API契约和本地/远端能力及验收边界 | 文档/约束 |
| [backend/__init__.py](backend/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/adapters/__init__.py](backend/adapters/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/adapters/minio/__init__.py](backend/adapters/minio/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/adapters/minio/s3_io.py](backend/adapters/minio/s3_io.py) | MinIO下载/上传、产物检查、7天预签名及可选桶策略 | 普通Python |
| [backend/adapters/minio/room_objects.py](backend/adapters/minio/room_objects.py) | Room8独立私有桶、版本key上传及流式SHA回读，拒绝覆盖不同内容 | 普通Python |
| [backend/adapters/postgres/__init__.py](backend/adapters/postgres/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/adapters/postgres/database.py](backend/adapters/postgres/database.py) | PostgreSQL延迟连接、显式迁移/应用账号授权，不随服务启动执行 | 普通Python |
| [backend/adapters/postgres/room_asset_repository.py](backend/adapters/postgres/room_asset_repository.py) | 校验户型/review/点位绑定，以事务登记房间资产和任务输入输出关系 | 普通Python |
| [backend/adapters/postgres/room_job_repository.py](backend/adapters/postgres/room_job_repository.py) | 校验已登记基础资产和R3参考，以原表及场景锁建立/同步任务摘要 | 普通Python |
| [backend/api/__init__.py](backend/api/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/api/main.py](backend/api/main.py) | FastAPI主实现：健康、场景获取、Legacy时间线/渲染/状态/分享和流水线 | 普通Python |
| [backend/api/room_api.py](backend/api/room_api.py) | /api/catalog房间、点位、资产查询及签名；数据库整数ID语义 | 普通Python |
| [backend/api/room_jobs.py](backend/api/room_jobs.py) | /api/room-jobs受控创建、来源/选项、状态/历史及视频GET/HEAD接口 | Backend/ASGI |
| [backend/cli/__init__.py](backend/cli/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/cli/check_catalog.py](backend/cli/check_catalog.py) | 应用账号权限与已导入场景目录的只读核验 | 普通Python |
| [backend/cli/import_rooms.py](backend/cli/import_rooms.py) | 核验输入构造关系计划；默认preview，--apply写库，上传另行明确 | 普通Python |
| [backend/cli/log_timeline.py](backend/cli/log_timeline.py) | 只读JSONL时间线、HTTP子集统计及独立Markdown输出 | 普通Python/本地或远端CLI |
| [backend/cli/register_room_assets.py](backend/cli/register_room_assets.py) | 已完成Room8交付的独立登记入口；预览/显式上传写库、互斥锁、失败回执及重试 | 普通Python/CLI |
| [backend/cli/run_room_job.py](backend/cli/run_room_job.py) | 内部独立启动进程；验证API预留和父进程握手后调用安全动画入口 | 普通Python/内部CLI |
| [backend/database/migrations/001_rooms.sql](backend/database/migrations/001_rooms.sql) | scenes等八张业务表的唯一初始迁移；文件名/内容保持不变 | 数据库迁移 |
| [backend/paths.py](backend/paths.py) | 安装根、Legacy worker和SQL定位；不可变迁移指纹校验 | 普通Python |
| [backend/services/__init__.py](backend/services/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [backend/services/observability.py](backend/services/observability.py) | 已有Legacy生命周期/失败/状态/GPU监控；不是完整请求追踪 | 普通Python |
| [backend/services/request_logging.py](backend/services/request_logging.py) | 纯ASGI请求/异常/取消追踪、响应ID及后台耗时区分 | Backend/ASGI中间件 |
| [backend/services/room_registration.py](backend/services/room_registration.py) | 只读构造Room8登记清单，验证基础资产、冻结R3、视频回执和历史签名 | 普通Python |
| [backend/services/room_job_service.py](backend/services/room_job_service.py) | 文件任务查询/幂等预留、GPU冲突检查、进程交接及摘要同步；不直接调用Blender | 普通Python |
| [backend/services/room_v15_service.py](backend/services/room_v15_service.py) | 固定V15契约、默认关闭、源码/资产预检、异步预留与视频证据适配 | 本地离线实现，未部署 |
| [backend/services/room_v15_runtime.py](backend/services/room_v15_runtime.py) | 预留交接、场景外独立执行、校验采集实际帧及成果 | 冻结引擎/原锁保留；目录修复已离线验证，未新GPU验收 |
| [backend/services/room_job_report.py](backend/services/room_job_report.py) | R3/V15只读报告、技术/人工区分、追踪与有限事件 | 无DB/GPU/审核写入，未部署 |
| [backend/services/room_spatial_context.py](backend/services/room_spatial_context.py) | 历史任务空间摘要与数据指纹核验，未部署 | 普通Python/只读 |
| [backend/services/room_video.py](backend/services/room_video.py) | 回执SHA核对缓存和单Range/HEAD MP4流式响应，拒绝证据不一致 | 普通Python |

</details>

<details>
<summary>render_engine：渲染引擎（27份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [render_engine/README.md](render_engine/README.md) | 引擎分层、B/D/E/Legacy职责和完整包/指纹要求 | 文档/约束 |
| [render_engine/__init__.py](render_engine/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/blender/F8_prepare_room_asset.py](render_engine/blender/F8_prepare_room_asset.py) | F8-B：保存/重载独立基础blend、验证点位/材质、导出GLB及三视图 | 仅Blender |
| [render_engine/blender/F8_room_animation.py](render_engine/blender/F8_room_animation.py) | F8-E：安全启动器创建任务后执行的绝对时间动画worker | 仅Blender |
| [render_engine/blender/F8_room_demo.py](render_engine/blender/F8_room_demo.py) | F8-D：既有资产展示检查和R3六张静帧；不提供动画入口 | 仅Blender |
| [render_engine/blender/F8_room_fire_style.py](render_engine/blender/F8_room_fire_style.py) | Bpy火烟节点、灯光、渲染设置与实际参数回读；非任务入口 | 仅Blender |
| [render_engine/blender/F8_room_helpers.py](render_engine/blender/F8_room_helpers.py) | B/D/E共用网格/逐角UV、展示截断、镜头及射线辅助；非任务入口 | 仅Blender |
| [render_engine/blender/__init__.py](render_engine/blender/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/effects/__init__.py](render_engine/effects/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/effects/room_fire_config.py](render_engine/effects/room_fire_config.py) | art/events/quality校验、固定种子火舌/烟柱网格与时间曲线 | 普通Python |
| [render_engine/geometry/__init__.py](render_engine/geometry/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/geometry/floorplan_alignment.py](render_engine/geometry/floorplan_alignment.py) | 18个共用只读户型解析、坐标变换、点归属和对齐分析函数 | 普通Python |
| [render_engine/geometry/prepare_room_candidate.py](render_engine/geometry/prepare_room_candidate.py) | 组织核验与实际裁切，写独立candidate.json及工程近似依据 | 普通Python |
| [render_engine/geometry/room_clip_geometry.py](render_engine/geometry/room_clip_geometry.py) | 凹多边形面级裁切，插值保留原Z、逐角UV与材质 | 普通Python |
| [render_engine/geometry/room_source_inputs.py](render_engine/geometry/room_source_inputs.py) | 模型/贴图/人工review/导入证据的输入绑定及指纹核验 | 普通Python |
| [render_engine/geometry/room_source_io.py](render_engine/geometry/room_source_io.py) | 只读OBJ/MTL、顶点/面/逐角UV/材质、坐标逆变换、路径和SHA | 普通Python |
| [render_engine/jobs/__init__.py](render_engine/jobs/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/jobs/room_animation_job.py](render_engine/jobs/room_animation_job.py) | 配置快照/来源保护、续跑、绝对状态、帧/视频验证、耗时与审批契约 | 普通Python |
| [render_engine/jobs/operation_logging.py](render_engine/jobs/operation_logging.py) | 标准库JSONL分片、脱敏、上下文/span及CLI/子进程关联 | 共享普通Python/Blender Python |
| [render_engine/jobs/run_room_animation.py](render_engine/jobs/run_room_animation.py) | 普通Python任务启动器：预检/锁/冲突、Blender、GPU、编码和失败保留 | 普通Python |
| [render_engine/legacy/F6_detect.py](render_engine/legacy/F6_detect.py) | 原F6烧损图像评分与起火点识别，旧HTTP仍使用 | 普通Python |
| [render_engine/legacy/F7_spread.py](render_engine/legacy/F7_spread.py) | 原F7拓扑BFS与旧timeline，不与Room8内部BFS混写 | 普通Python |
| [render_engine/legacy/F8_blender_render.py](render_engine/legacy/F8_blender_render.py) | F8-C旧全场景worker，操作场景根output.mp4；不能替代Room8新入口 | 仅Blender |
| [render_engine/legacy/__init__.py](render_engine/legacy/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/paths.py](render_engine/paths.py) | 安装根、R3/worker定位及29份正式源码/预设指纹清单 | 普通Python |
| [render_engine/propagation/__init__.py](render_engine/propagation/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [render_engine/propagation/room_demo_plan.py](render_engine/propagation/room_demo_plan.py) | 展示连接分量、房间内部诱导子图BFS及渐变包络，无Hybrid | 普通Python |

</details>

<details>
<summary>configs：公共预设与实验配置（25份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [configs/experiments/room8_continuous_a_v01.json](configs/experiments/room8_continuous_a_v01.json) | A2独立配置、候选种子/工程屋顶、私有边界引用、渲染关闭 | 未批准视觉效果/不兼容R3入口 |
| [configs/experiments/room8_continuous_a_v02.json](configs/experiments/room8_continuous_a_v02.json) | 火烟/烟层/屋顶、三种模式、实验机位和冻结输入绑定 | 渲染授权关闭 |
| [configs/experiments/room8_continuous_a_v03.json](configs/experiments/room8_continuous_a_v03.json) | 冻结R3材质节点适配、先烟/低位蔓延/持续大火阶段、独立背景对照 | 仅离线验证，渲染授权关闭 |
| [configs/experiments/room8_continuous_a_v04.json](configs/experiments/room8_continuous_a_v04.json) | 12秒假设情景脚本、4秒切正式V1总览、阶段及范围计算 | 仅离线验证，渲染授权关闭 |
| [configs/experiments/room8_continuous_a_v05.json](configs/experiments/room8_continuous_a_v05.json) | 加速假设传播、实际R3火舌/烟柱、三机位；已完成独立获批D模式四帧 | 整体视觉未通过，默认授权关闭 |
| [configs/experiments/room8_continuous_a_v06.json](configs/experiments/room8_continuous_a_v06.json) | 独立连续大火体、稀疏细节与黑烟消光；已完成B9/C9 | 视觉未通过，默认授权关闭 |
| [configs/experiments/room8_continuous_a_v07.json](configs/experiments/room8_continuous_a_v07.json) | 同几何/机位/质量的材质修正，保留历史对照 | B9/C9已渲染未视觉通过，默认授权关闭 |
| [configs/experiments/mantaflow_prototype_v01.json](configs/experiments/mantaflow_prototype_v01.json) | 3×3×2.7m、64格、6秒简化实验；单源、顶板和通风 | simulation/render授权均关闭 |
| [configs/experiments/room8_continuous_a_v08_black_smoke.json](configs/experiments/room8_continuous_a_v08_black_smoke.json) | V07已认可火焰不变，仅加深黑烟色与吸收、降低散射 | 独立候选、默认渲染关闭，视觉未验收 |
| [configs/experiments/room8_continuous_a_v09_billow_smoke.json](configs/experiments/room8_continuous_a_v09_billow_smoke.json) | 保留火焰/相机/曝光，替换烟罩为上升烟团及碰顶扩展 | 仅离线通过，渲染关闭 |
| [configs/experiments/room8_continuous_a_v10_merged_smoke.json](configs/experiments/room8_continuous_a_v10_merged_smoke.json) | 保留V09控制，新增合并核宽/密度饱和/平滑及纹理预算 | V10独立候选，默认渲染关闭 |
| [configs/experiments/room8_continuous_a_v09_upper_smoke_4x.json](configs/experiments/room8_continuous_a_v09_upper_smoke_4x.json) | V09材质/火焰不变，9秒约4倍烟团，上层新增而非密度乘四 | 独立候选及单帧执行包，主配置渲染关闭 |
| [configs/experiments/room8_continuous_a_v09_full_ceiling_smoke.json](configs/experiments/room8_continuous_a_v09_full_ceiling_smoke.json) | 保留四倍上层烟量，顶部沿轮廓铺开，9秒完成覆盖 | 仅CPU计划通过，主配置渲染关闭 |
| [configs/experiments/room8_continuous_a_v09_edge_smoke.json](configs/experiments/room8_continuous_a_v09_edge_smoke.json) | 前侧/两端下沿连接及轮廓、固定机位参考、渐进展开 | 独立候选，默认GPU关闭 |
| [configs/experiments/room8_shortfilm_v01.json](configs/experiments/room8_shortfilm_v01.json) | 选中视觉SHA、三阶段两机位、24fps/288帧/720p及独立校验契约 | GPU预览与完整视频主开关均关闭 |
| [configs/experiments/room8_r3_front_fire_v11.json](configs/experiments/room8_r3_front_fire_v11.json) | 冻结V09绑定及V11火舌/低位连接候选 | GPU授权关闭，不改变历史预设 |
| [configs/experiments/room8_ground_fire_v12.json](configs/experiments/room8_ground_fire_v12.json) | 支撑面工程范围、燃烧层/火带/共享噪声参数 | GPU授权关闭，视觉待真实验证 |
| [configs/experiments/room8_reference_fire_v13.json](configs/experiments/room8_reference_fire_v13.json) | 用户参考图/火源代码SHA与当前烟雾绑定、4—7秒过渡 | 关闭GPU，后期沿用原大火参数 |
| [configs/experiments/room8_guided_timeline_v14.json](configs/experiments/room8_guided_timeline_v14.json) | 位置引导、1.5秒起火/8秒完成与旁支参数 | 关闭GPU，人为视觉节奏 |
| [configs/experiments/room8_story18_v15.json](configs/experiments/room8_story18_v15.json) | 18秒分镜、5秒切镜与传播时间映射 | 源配置关闭渲染授权 |
| [configs/experiments/room8_v15_baseline.json](configs/experiments/room8_v15_baseline.json) | 用户确认、75份源码与8份私有输入指纹 | 不含私有内容，无导师验收记录 |
| [configs/render/README.md](configs/render/README.md) | 三份公共预设的用途、当前默认与批准指纹约束 | 文档/约束 |
| [configs/render/room_fire_round1.json](configs/render/room_fire_round1.json) | 第一轮风格配置，历史对比/回归，非默认 | 配置/规则 |
| [configs/render/room_fire_round2.json](configs/render/room_fire_round2.json) | 第二轮尺寸/厚度/烟柱配置，历史回归，非默认 | 配置/规则 |
| [configs/render/room_fire_round3.json](configs/render/room_fire_round3.json) | 当前R3批准艺术基线，默认；内容冻结 | 配置/规则 |

</details>

<details>
<summary>tools：诊断与手工集成（39份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [tools/README.md](tools/README.md) | 诊断/手工联网入口和历史依据，不重复根文件总表 | 文档/约束 |
| [tools/__init__.py](tools/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tools/diagnostics/__init__.py](tools/diagnostics/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tools/diagnostics/analyze_floorplan.py](tools/diagnostics/analyze_floorplan.py) | 调用只读核心，输出alignment_report、CSV和overlay.html | 普通Python |
| [tools/diagnostics/blender/F8_inspect_room_import.py](tools/diagnostics/blender/F8_inspect_room_import.py) | F8-A：原OBJ导入坐标/UV/材质/贴图检查，不裁切/渲染 | 仅Blender |
| [tools/diagnostics/blender/__init__.py](tools/diagnostics/blender/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tools/diagnostics/diagnose_room_sections.py](tools/diagnostics/diagnose_room_sections.py) | 组织采样断面、连续性/墙面证据、图和人工检查报告 | 普通Python |
| [tools/diagnostics/inspect_room_asset.py](tools/diagnostics/inspect_room_asset.py) | 材质/UV/坐标及竖直高度采样核验，保留历史物理问题 | 普通Python |
| [tools/diagnostics/probe_floorplan.py](tools/diagnostics/probe_floorplan.py) | 上游户型API探测/脱敏、受限下载与包检查；联网须显式运行 | 普通Python |
| [tools/diagnostics/room_section_geometry.py](tools/diagnostics/room_section_geometry.py) | 断面求交、上下表面连续性、边界及墙面偏差分析纯函数 | 普通Python |
| [tools/diagnostics/room_section_plots.py](tools/diagnostics/room_section_plots.py) | 可选Matplotlib断面/采样平面图与HTML索引 | 普通Python |
| [tools/integration/__init__.py](tools/integration/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tools/integration/probe_scene_api.py](tools/integration/probe_scene_api.py) | 手工场景API连接检查，--allow-network才请求；只输出脱敏状态/数量 | 普通Python |
| [tools/integration/room8_v15.py](tools/integration/room8_v15.py) | V15验证/CPU打包/归档/只读挂载核验CLI | 显式操作日志，无渲染/部署命令 |
| [tools/integration/room8_v15_release.py](tools/integration/room8_v15_release.py) | V15隔离审核包、原字节校验、显式远端只读探测 | 不部署、不渲染 |
| [tools/integration/room8_v15_backup.py](tools/integration/room8_v15_backup.py) | 本次回执绑定、默认计划、单独批准的备份入口 | 不部署、不渲染 |
| [tools/integration/v15_backup_payload.py](tools/integration/v15_backup_payload.py) | 备份/活动检查静态payload，导入不执行 | 无服务切换或数据库恢复 |
| [tools/integration/room8_v15_deploy.py](tools/integration/room8_v15_deploy.py) | 固定包/备份/计划SHA，默认仅审核、显式批准应用更新 | 无GPU提交或DB恢复 |
| [tools/integration/room8_v15_task_review.py](tools/integration/room8_v15_task_review.py) | 只读查询与受控任务审核草稿 | 不提交 |
| [tools/integration/room8_v15_window.py](tools/integration/room8_v15_window.py) | 环境窗口审核、显式启用及回执绑定关闭 | 待批准 |
| [tools/integration/room8_v15_patch_review.py](tools/integration/room8_v15_patch_review.py) | 单文件关闭候选、显式SSH只读核验 | 不部署或提交任务 |
| [tools/integration/room8_v15_patch_materials.py](tools/integration/room8_v15_patch_materials.py) | 六份Compose的新备份/CPU/部署回滚材料 | 仅本地准备 |
| [tools/integration/room8_v15_patch_backup.py](tools/integration/room8_v15_patch_backup.py) | 批准的新备份、材料SHA与单次执行保护 | 不部署/构建/渲染 |
| [tools/integration/room8_v15_patch_trial.py](tools/integration/room8_v15_patch_trial.py) | 新备份绑定CPU候选试跑计划与受控入口 | 默认不SSH、不切换生产 |
| [tools/integration/room8_v15_patch_deploy.py](tools/integration/room8_v15_patch_deploy.py) | 实际候选ID/新备份/CPU回执绑定的应用更新计划 | 默认不SSH，GPU关闭 |
| [tools/integration/room8_v15_pending_review.py](tools/integration/room8_v15_pending_review.py) | SHA导出验证、七份Compose旧键只读核对及阻塞草稿 | 不提交/清键/写索引 |
| [tools/integration/room8_v15_new_task_window.py](tools/integration/room8_v15_new_task_window.py) | 旧键缺失后新任务的七份Compose窗口审核 | 默认本地计划，不生成键/POST |
| [tools/integration/room8_v15_execution_review.py](tools/integration/room8_v15_execution_review.py) | 目录适配补丁候选、阻塞审核材料及实际窗口只读核验 | 默认本地；无构建/部署/渲染动作 |
| [tools/integration/room8_v15_execution_backup.py](tools/integration/room8_v15_execution_backup.py) | 实际八份Compose下获批新备份的单次执行器 | 默认仅核验，显式批准/暂停参数才SSH |
| [tools/integration/room8_v15_execution_trial.py](tools/integration/room8_v15_execution_trial.py) | 绑定新备份的目录适配候选构建/CPU试跑审核 | 默认本地计划，不切换生产或使用GPU |
| [tools/integration/room8_v15_execution_deploy.py](tools/integration/room8_v15_execution_deploy.py) | 绑定实际候选ID及八份Compose的最终应用更新审核 | 默认本地，独立批准后仅app更新及受控回退 |
| [tools/integration/room8_v15_browser_task.py](tools/integration/room8_v15_browser_task.py) | 九份Compose下独立网页任务审核与获批窗口操作 | 默认只读准备，不POST/生成任务键/启动GPU |
| [tools/integration/v15_execution_cpu.py](tools/integration/v15_execution_cpu.py) | 目录适配候选的真实输入冻结引擎CPU准备载荷 | 惰性，独立容器试跑须另审，不运行Blender |
| [tools/integration/v15_patch_deploy_payload.py](tools/integration/v15_patch_deploy_payload.py) | 仅应用切换、只读验收及门禁回退 | 惰性，不构建/恢复DB |
| [tools/integration/v15_patch_trial_payload.py](tools/integration/v15_patch_trial_payload.py) | CPU构建/隔离试跑、原锁与生产不变检查 | 惰性，无GPU |
| [tools/integration/v15_patch_cpu.py](tools/integration/v15_patch_cpu.py) | 候选隔离容器中真实输入打包诊断 | 惰性，无GPU执行 |
| [tools/integration/v15_window_payload.py](tools/integration/v15_window_payload.py) | 同镜像环境覆盖与原锁、活动门禁 | 不提交GPU任务 |
| [tools/integration/v15_deploy_payload.py](tools/integration/v15_deploy_payload.py) | 维护锁、app-only更新、只读验收与受控回退payload | 导入不执行，未部署 |
| [tools/integration/room8_v15_archive.py](tools/integration/room8_v15_archive.py) | 私有证据副本、全432帧持久归档与回读SHA | 固定镜像/挂载校验，不删原文件 |

</details>

<details>
<summary>tests：测试（92份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [tests/engine/test_continuous_field.py](tests/engine/test_continuous_field.py) | 单源/四邻域/凹边界/不可达/确定性/时序/日志/离线配置回归 | 不运行Blender/GPU |
| [tests/engine/test_continuous_visual.py](tests/engine/test_continuous_visual.py) | 包络闭合/边界/时序/屋顶模式、独立计划/指纹/授权/日志回归 | 不启动Blender |
| [tests/engine/test_visual_review.py](tests/engine/test_visual_review.py) | 加速单源、R3真实网格、活动边界、三镜头及A—E对照隔离 | CPU，不代表视觉验收 |
| [tests/engine/test_conflagration.py](tests/engine/test_conflagration.py) | 连续主体独立性、平滑过渡、参数作用及黑烟模拟节点连接 | 离线，不代表视觉验收 |
| [tests/engine/test_mantaflow_prototype.py](tests/engine/test_mantaflow_prototype.py) | 原型预算/阶段门禁、连续发射、缓存篡改拒绝、安全停止和操作日志 | 离线，不声称Mantaflow/动态缓存/视觉通过 |
| [tests/engine/test_mantaflow_diagnostics.py](tests/engine/test_mantaflow_diagnostics.py) | 合成网格空间索引/高度/温度关系、字段缺失、A/B/C节点隔离和无渲染探针 | 离线；不代替实际缓存统计 |
| [tests/engine/test_room8_black_smoke.py](tests/engine/test_room8_black_smoke.py) | V08仅改烟4项参数、火焰/几何不变、有效材质输入和授权关闭 | CPU/模拟节点，不证明实际黑烟效果 |
| [tests/engine/test_smoke_billows.py](tests/engine/test_smoke_billows.py) | V09烟源/绝对时间/边界/碰顶/连续过渡/闭合网格/节点连接/关联日志 | CPU及模拟节点，不等于视觉验收 |
| [tests/engine/test_smoke_volume_field.py](tests/engine/test_smoke_volume_field.py) | V10合并密度、凹边界/饱和/跳帧/切片/单对象/材质与关联日志 | 离线替身，不证明烟层真实外观 |
| [tests/engine/test_upper_smoke.py](tests/engine/test_upper_smoke.py) | 上层数量/时序/边界/材质复用/独立上限/日志 | CPU和Blender替身，不等于视觉通过 |
| [tests/engine/test_ceiling_coverage.py](tests/engine/test_ceiling_coverage.py) | 全顶部采样/几何覆盖/时序/不可达拒绝/节点参数和关联日志 | 不等于真实画面处处可见 |
| [tests/engine/test_edge_smoke.py](tests/engine/test_edge_smoke.py) | 前沿/两端选择、内部留空、上下衔接、时间/边界/节点及日志 | CPU及节点替身，不代替真实图像 |
| [tests/engine/test_shortfilm_plan.py](tests/engine/test_shortfilm_plan.py) | 分镜冻结/24fps唯一采样/半帧时钟/持续燃烧/镜头适配及日志 | 未生成正式视频 |
| [tests/engine/test_r3_front_fire.py](tests/engine/test_r3_front_fire.py) | V11根部/边界/高度/绝对时钟、烟保护与真实输入条件回归 | 非Blender/视觉验收 |
| [tests/engine/test_ground_fire.py](tests/engine/test_ground_fire.py) | V12支撑、遮挡拒绝、边界/时钟/节点连接和真实输入条件回归 | 离线，不代替视觉验收 |
| [tests/engine/test_reference_fire.py](tests/engine/test_reference_fire.py) | V13参考来源、过渡/跳帧/晚期参数恢复及日志 | 离线替身，无新渲染 |
| [tests/engine/test_guided_fire_timeline.py](tests/engine/test_guided_fire_timeline.py) | V14父链/时间表/原烟场/绑定恢复与日志 | 无真实Blender或GPU |
| [tests/engine/test_preview_contract.py](tests/engine/test_preview_contract.py) | 48帧全局时钟、视频格式、帧指纹与重复帧拒绝 | 离线文件夹具，无编码或GPU |
| [tests/engine/test_story18.py](tests/engine/test_story18.py) | 双时钟、烟团实际年龄、曲线保护与18秒契约 | 离线替身，非视觉验收 |
| [tests/engine/test_story18_baseline.py](tests/engine/test_story18_baseline.py) | 冻结源/换行/私有输入/签名/归档日志与挂载保护 | 不连SSH、不运行Blender |
| [tests/engine/test_front_fire_surface_audit.py](tests/engine/test_front_fire_surface_audit.py) | 无表面/穿插/悬浮拒绝与低位偏移检查 | 离线几何采样 |
| [tests/engine/test_front_fire_placement.py](tests/engine/test_front_fire_placement.py) | 未完成清单/输入漂移/重复身份拒绝、XY上限与表面索引 | 不运行Blender |
| [tests/engine/test_shortfilm_execution.py](tests/engine/test_shortfilm_execution.py) | 完整短片范围/资源停止、帧完整性、机位漂移、编码契约与日志 | 离线替身，不代替真实短片验收 |
| [tests/README.md](tests/README.md) | 当前分组回归命令、测试约定、依赖和真实集成开关 | 文档/约束 |
| [tests/__init__.py](tests/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tests/backend/__init__.py](tests/backend/__init__.py) | 登记该职责组的离线模块清单，供tests/suites.py汇总 | 包/测试组登记 |
| [tests/backend/test_backend_migration.py](tests/backend/test_backend_migration.py) | 后端正式路径、启动隔离、SQL/账号/旧worker、完整包与API保持 | 离线测试/替身 |
| [tests/backend/test_catalog_deployment.py](tests/backend/test_catalog_deployment.py) | 目录与旧下载隔离、应用账号、部署及旧功能可用性 | 离线测试/替身 |
| [tests/backend/test_room_api.py](tests/backend/test_room_api.py) | catalog房间/点位/资产接口、分页和错误处理 | 离线测试/替身 |
| [tests/backend/test_operation_logging.py](tests/backend/test_operation_logging.py) | API/CLI追踪、失败/脱敏、并发/轮转及时间线离线回归 | 离线测试/替身 |
| [tests/backend/test_room_database.py](tests/backend/test_room_database.py) | 合成导入/人工结论保护及显式真实PostgreSQL事务集成 | 离线测试/替身 |
| [tests/backend/test_room_registration.py](tests/backend/test_room_registration.py) | 登记清单、私有桶/SHA回读、输入绑定、事务/重试/锁及日志脱敏 | 离线测试/替身 |
| [tests/backend/test_room_spatial_context.py](tests/backend/test_room_spatial_context.py) | 空间摘要指纹、边界、点位及脱敏日志回归 | 离线/合成文件 |
| [tests/backend/test_room_jobs.py](tests/backend/test_room_jobs.py) | 任务参数/幂等/冲突/握手/失败保留、文件历史、Range及日志关联回归 | 离线测试/替身 |
| [tests/backend/test_room_v15_jobs.py](tests/backend/test_room_v15_jobs.py) | V15固定配置/策略/幂等/交接/进度适配与Range | 临时文件与进程/SQL/GPU替身 |
| [tests/backend/test_room_job_report.py](tests/backend/test_room_job_report.py) | 只读报告/追踪/媒体拒绝/审核绑定/事件脱敏 | 合成证据，非真实媒体或GPU验收 |
| [tests/backend/test_v6_share.py](tests/backend/test_v6_share.py) | 预签名/已有产物、旧分享API、缓存及GPU温度保护 | 离线测试/替身 |
| [tests/deploy/__init__.py](tests/deploy/__init__.py) | 登记该职责组的离线模块清单，供tests/suites.py汇总 | 包/测试组登记 |
| [tests/deploy/test_canonical_layout.py](tests/deploy/test_canonical_layout.py) | 唯一正式路径、SQL/R3、29文件指纹及旧40文件任务拒绝 | 离线测试/替身 |
| [tests/deploy/test_migration_cleanup.py](tests/deploy/test_migration_cleanup.py) | 离线注册/报告及部署状态保护、必需模板/入口和产物隔离 | 离线测试/替身 |
| [tests/deploy/test_release_safety.py](tests/deploy/test_release_safety.py) | 临时PowerShell/tar打包、秘密排除、外部命令失败阻断 | 离线测试/替身 |
| [tests/engine/__init__.py](tests/engine/__init__.py) | 登记该职责组的离线模块清单，供tests/suites.py汇总 | 包/测试组登记 |
| [tests/engine/test_blender_room_helpers.py](tests/engine/test_blender_room_helpers.py) | 合成Blender辅助，UV/材质/坐标/镜头及源码保护 | 离线测试/替身 |
| [tests/engine/test_engine_migration.py](tests/engine/test_engine_migration.py) | 正式引擎CLI/导入、完整源码清单、安装包及旧任务拒绝 | 离线测试/替身 |
| [tests/engine/test_prepare_room_asset.py](tests/engine/test_prepare_room_asset.py) | 基础保存/重载、点位对应、剖面及检查图逻辑 | 离线测试/替身 |
| [tests/engine/test_room_animation.py](tests/engine/test_room_animation.py) | 任务隔离/锁、绝对时间、帧/编码/报告/续跑与失败保留 | 离线测试/替身 |
| [tests/engine/test_room_operation_logging.py](tests/engine/test_room_operation_logging.py) | Room8任务/worker关联、失败保留、日志故障及输出隔离 | 离线测试/替身 |
| [tests/engine/test_room_animation_camera.py](tests/engine/test_room_animation_camera.py) | overview/closeup独立相机、构图、有效机位证据及只读旧报告 | 离线测试/替身 |
| [tests/engine/test_room_animation_final.py](tests/engine/test_room_animation_final.py) | 直接正式出片门禁、576帧/总览/冻结风格及完整解码保护 | 离线测试/替身 |
| [tests/engine/test_room_candidate.py](tests/engine/test_room_candidate.py) | 凹多边形裁切、UV/Z、工程近似、版本隔离与源文件保护 | 离线测试/替身 |
| [tests/engine/test_room_demo.py](tests/engine/test_room_demo.py) | 静帧展示与材质节点替身，不等于真实渲染效果验收 | 离线测试/替身 |
| [tests/engine/test_room_demo_plan.py](tests/engine/test_room_demo_plan.py) | 展示连接分量、内部子图BFS和渐变包络 | 离线测试/替身 |
| [tests/engine/test_room_fire_config.py](tests/engine/test_room_fire_config.py) | 配置、四色/密度分离、火舌几何和事件排除策略 | 离线测试/替身 |
| [tests/engine/test_room_fire_round2.py](tests/engine/test_room_fire_round2.py) | 第二轮火体尺寸/厚度、烟柱/吸收/成长及回归 | 离线测试/替身 |
| [tests/engine/test_room_fire_round3.py](tests/engine/test_room_fire_round3.py) | 第三轮曝光/光照/烟可读性回读及风格冻结 | 离线测试/替身 |
| [tests/engine/test_room_fire_style.py](tests/engine/test_room_fire_style.py) | 实际设置回读、缺失/截断拒绝和静帧门禁 | 离线测试/替身 |
| [tests/engine/test_room_gpu_rendering.py](tests/engine/test_room_gpu_rendering.py) | NVIDIA证据/软件渲染拒绝、final GPU门禁及生产模板；非实机性能测试 | 离线测试/替身 |
| [tests/engine/test_room_source_inputs.py](tests/engine/test_room_source_inputs.py) | review/贴图/导入证据与输入指纹、路径隔离 | 离线测试/替身 |
| [tests/engine/test_room_source_io.py](tests/engine/test_room_source_io.py) | 合成OBJ/MTL、逐角UV/材质、数值/索引与原始Z | 离线测试/替身 |
| [tests/engine_paths.py](tests/engine_paths.py) | AST回归定位实际引擎/后端/诊断源码，不再使用旧app路径 | 离线测试/替身 |
| [tests/integration/__init__.py](tests/integration/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tests/integration/test_api.py](tests/integration/test_api.py) | 真实timeline API集成，会写真实文件；须ROOM_TIMELINE_INTEGRATION=1 | 显式真实集成 |
| [tests/legacy/__init__.py](tests/legacy/__init__.py) | Python包初始化/职责边界；不自动启动服务、连库或渲染 | 包/测试组登记 |
| [tests/legacy/test_f6.py](tests/legacy/test_f6.py) | 旧F6合成图像/边界及私有全景场景回归；未纳入默认全模块执行 | 含私有数据回归 |
| [tests/legacy/test_f7.py](tests/legacy/test_f7.py) | 旧F7合成BFS及私有points回归；未纳入默认全模块执行 | 含私有数据回归 |
| [tests/run_regression.py](tests/run_regression.py) | 显式离线回归入口、分组/列表/报告、真实集成环境拒绝及非零失败码 | 离线测试/替身 |
| [tests/suites.py](tests/suites.py) | 四组测试模块与必需入口清单，去重；不自动发现全仓库 | 离线测试/替身 |
| [tests/tool_paths.py](tests/tool_paths.py) | 临时发布测试使用的10份诊断源码白名单 | 离线测试/替身 |
| [tests/tools/__init__.py](tests/tools/__init__.py) | 登记该职责组的离线模块清单，供tests/suites.py汇总 | 包/测试组登记 |
| [tests/tools/test_analyze_floorplan.py](tests/tools/test_analyze_floorplan.py) | 房间多边形、坐标候选、边界/外部/重叠归属 | 离线测试/替身 |
| [tests/tools/test_diagnostics_migration.py](tests/tools/test_diagnostics_migration.py) | 诊断正式CLI、惰性依赖、报告失败保留及包导入 | 离线测试/替身 |
| [tests/tools/test_inspect_room_asset.py](tests/tools/test_inspect_room_asset.py) | 材质/UV/竖直交点与高度采样，Blender检查静态约束 | 离线测试/替身 |
| [tests/tools/test_probe_floorplan.py](tests/tools/test_probe_floorplan.py) | 假API/脱敏/下载地址和大小限制/压缩包与错误分类 | 离线测试/替身 |
| [tests/tools/test_room_sections.py](tests/tools/test_room_sections.py) | 断面/连续性/墙面证据，含可选Matplotlib端到端绘图 | 离线测试/替身 |
| [tests/tools/test_tools_migration.py](tests/tools/test_tools_migration.py) | 共享核心、正式工具导入、手工API允许开关/脱敏和完整包 | 离线测试/替身 |
| [tests/tools/test_v15_release.py](tests/tools/test_v15_release.py) | V15原字节、隔离组包、审核覆盖和只读探测/日志保护 | 离线测试/替身 |
| [tests/tools/test_v15_backup.py](tests/tools/test_v15_backup.py) | 备份默认关闭、绑定、失败保留及日志 | 离线替身，无真实备份 |
| [tests/tools/test_v15_deploy.py](tests/tools/test_v15_deploy.py) | 计划/包漂移、活动/挂载门禁、只读验收与日志 | 离线替身，无真实部署 |
| [tests/tools/test_v15_task_review.py](tests/tools/test_v15_task_review.py) | 真实契约草稿与默认关闭保护 | 离线夹具 |
| [tests/tools/test_v15_window.py](tests/tools/test_v15_window.py) | 窗口计划、回执、门禁和失败日志 | 不运行远端 |
| [tests/tools/test_v15_patch_review.py](tests/tools/test_v15_patch_review.py) | 确定性单文件包、关闭回执及日志回归 | 离线，无部署 |
| [tests/tools/test_v15_patch_materials.py](tests/tools/test_v15_patch_materials.py) | 新材料/SHA/六份Compose/CPU隔离与日志 | 离线替身 |
| [tests/tools/test_v15_patch_backup.py](tests/tools/test_v15_patch_backup.py) | 新备份材料/回执/单次保护与失败日志 | 离线，无SSH |
| [tests/tools/test_v15_patch_trial.py](tests/tools/test_v15_patch_trial.py) | CPU计划/备份门禁、原锁忙与失败日志 | 离线替身 |
| [tests/tools/test_v15_patch_deploy.py](tests/tools/test_v15_patch_deploy.py) | 最终计划、未知结果、应用切换/回退与日志 | 临时替身，无线上变更 |
| [tests/tools/test_v15_pending_review.py](tests/tools/test_v15_pending_review.py) | 原contract指纹、导出校验、阻塞与只读载荷 | 离线替身 |
| [tests/tools/test_v15_new_task_window.py](tests/tools/test_v15_new_task_window.py) | 新窗口7/8份Compose、回执和原GPU门禁回归 | 离线，无真实启用 |
| [tests/tools/test_v15_execution_review.py](tests/tools/test_v15_execution_review.py) | 目录补丁确定性、CPU隔离、只读窗口核验及失败日志 | 离线替身，无真实SSH/Docker |
| [tests/tools/test_v15_execution_backup.py](tests/tools/test_v15_execution_backup.py) | 八份Compose备份、29文件、单次保护及关联日志 | 离线替身，无真实备份 |
| [tests/tools/test_v15_execution_trial.py](tests/tools/test_v15_execution_trial.py) | 目录候选CPU载荷、原锁/资源门禁、计划与备份漂移 | 离线替身，无构建/CPU容器执行 |
| [tests/tools/test_v15_execution_deploy.py](tests/tools/test_v15_execution_deploy.py) | 实际候选/CPU门禁、八份Compose、单次执行及回退 | 离线替身，无真实应用更新 |
| [tests/tools/test_v15_browser_task.py](tests/tools/test_v15_browser_task.py) | 九/十份Compose、旧键保留、单次窗口及阶段日志 | 离线替身，无真实窗口/GPU任务 |

</details>

<details>
<summary>deploy：发布工具与模板（7份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [deploy/README.md](deploy/README.md) | 本地/SSH/WinSCP职责、唯一发布路径、保护与回退边界 | 文档/约束 |
| [deploy/docker-compose.gpu.yml](deploy/docker-compose.gpu.yml) | 只针对app-server的GPU覆盖，清除旧gpus请求并请求图形能力 | 配置/规则 |
| [deploy/docker-compose.prod.yml](deploy/docker-compose.prod.yml) | 生产应用/MinIO/PostgreSQL服务、NVIDIA环境及持久化挂载 | 配置/规则 |
| [deploy/prod.env.example](deploy/prod.env.example) | 无真实凭证的生产变量模板；不能覆盖远端已用密码 | 普通Python |
| [deploy/scripts/build.ps1](deploy/scripts/build.ps1) | 本地PowerShell白名单打包与SQL/预设指纹保护，输出release/out | 发布工具 |
| [deploy/scripts/deploy.ps1](deploy/scripts/deploy.ps1) | 本地SSH/SCP上传、远端备份检查与解压；不是自动获准执行 | 发布工具 |
| [deploy/scripts/prepare_deploy.sh](deploy/scripts/prepare_deploy.sh) | 远端Legacy/Room8活动状态阻断、配置/镜像/数据备份，不启动渲染 | 发布工具 |

</details>

<details>
<summary>docs：当前规范与指南（31份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 当前三条链路、组件/数据/进程边界与尚未实现的目标架构 | 文档/约束 |
| [docs/DATA_ASSET_SPEC.md](docs/DATA_ASSET_SPEC.md) | 场景/房间/版本/任务ID、存储位置、指纹、上传登记及恢复规则 | 文档/约束 |
| [docs/OBSERVABILITY.md](docs/OBSERVABILITY.md) | 公共HTTP/主要CLI/Room8关联日志、时间线、耗时、脱敏及远端最小验收/前端待验收边界 | 文档/约束 |
| [docs/PRD.md](docs/PRD.md) | 产品目标、MVP、验收及日志/真实导入/网页的实施优先级 | 文档/约束 |
| [docs/DEMO_20261119.md](docs/DEMO_20261119.md) | 19日演示冲刺、逐按钮/API/成功失败/联调状态和部署/GPU独立门槛 | 文档/验收清单 |
| [docs/PROJECT_ORGANIZATION.md](docs/PROJECT_ORGANIZATION.md) | 职责/用途分类和依赖方向；逐文件表只在根README维护 | 文档/约束 |
| [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) | 已完成/部分完成/待实施、限制及后续门禁，不追加每轮代码流水账 | 文档/约束 |
| [docs/README.md](docs/README.md) | 当前需求、架构、状态、指南与归档的阅读索引 | 文档/约束 |
| [docs/RELEASES.md](docs/RELEASES.md) | Room8 V1固定资产/任务/配置/视频/性能/缺失项；原运行路径保持历史含义 | 文档/约束 |
| [docs/ROOM8_V15_BASELINE.md](docs/ROOM8_V15_BASELINE.md) | V15用户确认、私有归档、分支提交与可复现入口 | 区分原执行成功、迁移验证及待办 |
| [docs/ROOM8_V15_API.md](docs/ROOM8_V15_API.md) | 第4项固定任务契约、开关、异步交接与验收边界 | 本地实现，非部署/真实GPU验收 |
| [docs/ROOM_JOB_REPORT.md](docs/ROOM_JOB_REPORT.md) | 第5项报告、技术/人工审核边界及有限操作事件协议 | 只读、本地实现 |
| [docs/ROOM8_V15_WEB.md](docs/ROOM8_V15_WEB.md) | V15网页操作、提交保护与报告媒体验收边界 | 固定V15真实闭环已验收，后续任务另批 |
| [docs/ROOM8_V15_WEB_DELIVERY.md](docs/ROOM8_V15_WEB_DELIVERY.md) | 新任务用户认可、交付证据、PR及版本说明 | 本地认可不冒充服务器同步/导师认可 |
| [docs/ROOM8_V15_TASK_REVIEW.md](docs/ROOM8_V15_TASK_REVIEW.md) | 第7.1C窗口、单次任务及安全关闭审核 | 待明确批准 |
| [docs/ROOM8_V15_LAUNCH_FIX_REVIEW.md](docs/ROOM8_V15_LAUNCH_FIX_REVIEW.md) | 启动失败补丁、六份Compose及新备份前提 | 本地准备，不是部署放行 |
| [docs/ROOM8_V15_PATCH_EXECUTION_REVIEW.md](docs/ROOM8_V15_PATCH_EXECUTION_REVIEW.md) | 新备份、CPU试跑、应用部署/回滚材料 | 分阶段另行批准 |
| [docs/ROOM8_V15_CPU_TRIAL_REVIEW.md](docs/ROOM8_V15_CPU_TRIAL_REVIEW.md) | 新备份绑定的CPU试跑范围/预算/失败处理 | 待单独批准 |
| [docs/ROOM8_V15_PATCH_DEPLOY_REVIEW.md](docs/ROOM8_V15_PATCH_DEPLOY_REVIEW.md) | 实际镜像ID与新备份绑定的应用更新/回退最终审核 | 未执行，待单独批准 |
| [docs/ROOM8_V15_PENDING_REVIEW.md](docs/ROOM8_V15_PENDING_REVIEW.md) | 网页预览修复及旧键导出、只读核对和任务阻塞 | 待原浏览器真实记录 |
| [docs/ROOM8_V15_NEW_TASK_REVIEW.md](docs/ROOM8_V15_NEW_TASK_REVIEW.md) | 旧键不可用后的一个独立任务/新键与窗口审核 | 未授权/未渲染 |
| [docs/ROOM8_V15_RELEASE_REVIEW.md](docs/ROOM8_V15_RELEASE_REVIEW.md) | 第7.1包、测试、部署前条件和回滚审核 | 中文，未批准部署 |
| [docs/ROOM8_V15_BACKUP_REVIEW.md](docs/ROOM8_V15_BACKUP_REVIEW.md) | 本次仅备份批准范围、回执绑定和执行命令 | 备份已完成，不含部署 |
| [docs/ROOM8_V15_DEPLOY_REVIEW.md](docs/ROOM8_V15_DEPLOY_REVIEW.md) | 执行器精确计划、维护锁、只读验收与回退范围 | 本地专项通过，待部署批准 |
| [docs/rendering/continuous_visual_review.md](docs/rendering/continuous_visual_review.md) | A2三帧根因、V04/V05参数、允许视觉域、对照及四帧审核边界 | 视觉未验收，不授权GPU |
| [docs/rendering/conflagration_review.md](docs/rendering/conflagration_review.md) | V06分项实图结论、V07局部修正与后续验收边界 | combined暂停，不授权追加GPU |
| [docs/database.md](docs/database.md) | PostgreSQL当前路径、真实导入前备份/预览/人工关系/幂等与恢复计划 | 文档/约束 |
| [docs/rendering/animation.md](docs/rendering/animation.md) | 完整代码包、overview动画、GPU证据、逐帧观察、视频验收及续跑 | 文档/约束 |
| [docs/rendering/room_assets.md](docs/rendering/room_assets.md) | 核验→面级裁切→基础blend/GLB→展示检查及平层近似边界 | 文档/约束 |
| [docs/rendering/style.md](docs/rendering/style.md) | 独立可读的当前R3参数/效果/六样帧指南；不需要先读R1/R2 | 文档/约束 |
| [docs/frontend_spatial_metadata.md](docs/frontend_spatial_metadata.md) | 边界/起火点文件来源、严格指纹契约及已实施的只读摘要验收范围 | 当前规范/约束 |

</details>

<details>
<summary>docs/archive：历史资料（14份）</summary>

| 文件路径 | 用途 | 属性/运行环境 |
| --- | --- | --- |
| [docs/archive/20261107_pre_baseline/CLAUDE.md](docs/archive/20261107_pre_baseline/CLAUDE.md) | 原始开发约束快照，当前约束见根CLAUDE | 历史资料 |
| [docs/archive/20261107_pre_baseline/PRD_V1.1.md](docs/archive/20261107_pre_baseline/PRD_V1.1.md) | 整理前原始需求快照，非当前任务 | 历史资料 |
| [docs/archive/20261107_pre_baseline/README.md](docs/archive/20261107_pre_baseline/README.md) | 原始开发/部署说明快照，旧冷启动命令不执行 | 历史资料 |
| [docs/archive/20261107_pre_baseline/README_ARCHIVE.md](docs/archive/20261107_pre_baseline/README_ARCHIVE.md) | 2026-11-07原始快照边界，保留旧链接语义 | 历史资料 |
| [docs/archive/20261107_pre_baseline/architecture.md](docs/archive/20261107_pre_baseline/architecture.md) | 整理前原始架构快照，非当前架构 | 历史资料 |
| [docs/archive/20261107_pre_baseline/manifest.json](docs/archive/20261107_pre_baseline/manifest.json) | 整理前原始文档来源/逐文件SHA，不改写 | 历史资料 |
| [docs/archive/20261111_process/README.md](docs/archive/20261111_process/README.md) | 合并来源、当前替代指南和历史内容读取方式 | 历史资料 |
| [docs/archive/20261111_process/animation_history.md](docs/archive/20261111_process/animation_history.md) | 原动画/相机/正式出片/GPU四份过程合并，旧命令仅追溯 | 历史资料 |
| [docs/archive/20261111_process/database_history.md](docs/archive/20261111_process/database_history.md) | 旧数据库部署、权限、导入操作原文，现行入口见docs/database.md | 历史资料 |
| [docs/archive/20261111_process/engineering_history.md](docs/archive/20261111_process/engineering_history.md) | 七批/去重和旧状态/架构/目录规范六份原文合并 | 历史资料 |
| [docs/archive/20261111_process/manifest.json](docs/archive/20261111_process/manifest.json) | 19份来源路径/提交/Git blob/原SHA和规范化范围，六份合并文档SHA | 历史资料 |
| [docs/archive/20261111_process/render_style_history.md](docs/archive/20261111_process/render_style_history.md) | R1/R2/R3三份原始风格记录合并，不作为当前调参指令 | 历史资料 |
| [docs/archive/20261111_process/room_assets_history.md](docs/archive/20261111_process/room_assets_history.md) | 原导入/高度断面/候选/展示四份过程合并 | 历史资料 |
| [docs/archive/20261111_process/testing_history.md](docs/archive/20261111_process/testing_history.md) | 原测试追溯和各批测试记录，不作为当前包路径说明 | 历史资料 |

</details>
