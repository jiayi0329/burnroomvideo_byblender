# 阶段性发布与基线记录

## 场景导入v2：隔离存储技术验收，非生产发布

独立PostgreSQL16、MinIO及API测试容器使用5份合成源文件，通过迁移指纹/角色权限、对象回读SHA、发布事务回滚、幂等及重复场景摘要恢复、最近五条查询。回执`release/out/scene-storage-trials/review-a3374004179a/receipt.json`，SHA`6841ceba478dc8a48a22d0e98b88dfb8c6533ca0ee3c9f233e9b9031c7feb150`。临时容器/网络清理成功，生产运行配置不变；未运行厂商下载、工作器、Blender或GPU。不据此宣称生产导入闭环完成。候选仅本地准备，未构建/部署；原首次CRLF计划校验失败证据保留。

## 2026-12-15 真实扫描静态CPU技术验收（隔离，未发布）

一次真实全扫描静态构建产出BLEND/GLB，9204三角形及22点信息核对通过，本地输出SHA匹配。未更新生产或进行GPU渲染。map_Ka警告、transmissionFactor=1仍需浏览器只读核验，不宣称材质视觉通过，见[记录](STATIC_SCAN_ACCEPTANCE.md)。

## 2026-12-15 纯静态扫描导入（本地实现，未发布）

新增static_scan严格请求分支、原文件复制/来源指纹及无工程假设的Blender静态分支，网页独立确认单位与任务范围。65项后端、74项前端单元和类型检查/Lint/构建通过；不沿用旧合成CPU试验的视觉结论。真实执行尚待新包审核，见[说明](STATIC_SCAN_IMPORT.md)。

## 2026-12-15 既有真实CPU产物浏览器检查（本地，未发布）

专属只读页加载已下载GLB的真实字节，按SHA/大小校验；Edge纹理、坐标和操作检查通过，截图留存。73项前端单元、8项旧浏览器契约、1项实际产物测试与类型检查/Lint/构建通过；未触发远端API、构建或渲染。范围仍限小型合成资产，用户视觉认可未记录，见[记录](MODEL_SCENE_BUILD_ACCEPTANCE.md)。

## 2026-12-15 小型合成场景CPU真实构建（隔离验收，未发布）

一次真实Blender 4.2.0构建输出BLEND/GLB，保存重载、纹理与几何/UV检查通过，本地SHA复核完成。生产镜像/Compose未切换，无数据库/MinIO/GPU渲染操作。技术通过不等于视觉、真实扫描或网页生产联调通过；[验收记录](MODEL_SCENE_BUILD_ACCEPTANCE.md)。

## 2026-12-15 独立CPU场景构建接口（本地实现，未发布）

新增文件任务API、独立CPU监督器与Blender脚本、固定资源预算、源/配置/代码/输出SHA保护、网页确认/查询/报告下载及GLB入口；复用原互斥锁，不启动火灾渲染。150项后端、72项前端、8项离线浏览器及类型检查/Lint/构建通过，真实Blender构建尚待审核执行。未部署或修改生产数据，见[说明](MODEL_SCENE_BUILD.md)。

## 2026-12-15 新资产空间上下文（本地实现，未发布）

新增上传点位结构核验、XY归属、工程高度、所选点XY在实际裁切网格上的低位投影，以及独立核验记录、原键恢复和网页报告下载。140项后端回归、70项前端单元、8项离线浏览器测试及类型检查/Lint/构建通过。未部署或处理真实用户扫描，不执行Blender/GPU，不修改冻结基线或生产数据。新资产仍不可渲染。见[说明](MODEL_SPATIAL_CONTEXT.md)。

## 2026-12-15 空间配置版本与CPU派生输出（本地实现，未发布）

独立新资产处理页接通空间版本、CPU裁切、派生OBJ预览/下载及报告；不套用Room8数据。133项后端、68项前端、8项离线浏览器测试及类型检查/Lint/构建通过。未部署、未执行Blender、未写生产数据库或MinIO。见[范围及限制](MODEL_SPATIAL_PROCESSING.md)。

## 2026-12-14 上传资产接口第一批（本地实现，未发布）

新增独立ZIP/GLB文件资产登记与HTTP/代理/UI，支持校验、预览、下载、确认后的逻辑删除和未知结果原键保留；原Room8/V15不变。123项后端、66项前端、8项离线浏览器测试和类型检查/Lint/构建通过；测试使用明确标注的合成ZIP/GLB，真实Three.js解码通过，不冒充真实扫描或生产联调。未部署、未调用Blender、未写数据库或MinIO。见[说明](MODEL_ASSET_IMPORT.md)。

## 2026-12-14 受控参数批次2（本地开发，未发布）

参数协议v2新增火舌高度0.75—1.25倍、发光0.5—1.5倍、主要蔓延时长5—9秒，保留黑烟和曝光。独立effects模块连接实际几何/材质与双时钟，默认值恒等，镜头5秒和18秒输出固定。未部署、未运行Blender/GPU、未改生产或提交Git；真实视觉效果仍待单独批准验证。

## 2026-12-14 受控参数批次1（仅本地，未发布）

新增独立`v15_controlled`：黑烟密度0.75—1.25倍、曝光-0.5—0.5 EV，参数核对不创建任务，变更后重新确认，实际任务沿用原幂等与GPU安全机制。100项后端、60项前端单元、6项离线浏览器回归及类型检查/Lint/构建通过，75份冻结源码核验不变。没有新Blender、GPU、数据库或部署操作；不代表真实参数视觉验收。见[说明](ROOM8_CONTROLLED_PARAMETERS.md)。

## 2026-12-14 用户认可网页新V15成片并整理交付（7.1C㉙）

用户明确认可任务20261213T144225Z_06ab5751的新视频，SHA17f5b18019d78fe9121c22f6f74ca66ae37a6b0bf9dc95bbe1c8fe4835e396ee。技术代码已由用户提交64dfb8df；本轮只将用户认可与11份交付文件独立存入本地Git忽略归档，清单SHA82167966cb33d7b2d78574ea5d78d192ff99e63a1edd542853053b64dcfdab3f，不修改原运行回执/原视觉基线。导师认可未记录，服务器审核文件未同步，不宣称网页审核状态已改变。PR及版本文本见ROOM8_V15_WEB_DELIVERY；建议标签尚未创建，没有自动提交Git、部署或追加GPU任务。

## 2026-12-14 首次网页V15真实任务技术闭环完成（7.1C㉘）

用户从专用持久浏览器确认提交20261213T144225Z_06ab5751，新版/api/room-jobs异步返回任务并展示真实进度，最终432/432帧、18秒、24fps、1280×720；耗时4783.826秒。状态awaiting_visual_review，7项技术校验passed，新MP4 SHA17f5b18019d78fe9121c22f6f74ca66ae37a6b0bf9dc95bbe1c8fe4835e396ee、2,278,923字节。新视频的真实Edge完整播放/暂停/拖动、刷新恢复、Range206及API/浏览器下载SHA通过，无写请求或控制台错误；55单元、5离线浏览器、类型/Lint/构建通过。

终态后用户按既有批准安全关闭环境窗口，本地及服务器提交均关闭；关闭回执SHA20d5368ec0846f7ed69d267034da1f803923e63f8b087ef6a17f76cfd450e0b5，同029a04c9镜像、10份Compose保留。旧键、失败记录及V1/R3/原实验归档未覆盖，无追加GPU任务。人工视觉审核尚未记录，技术闭环不是导师效果认可，也不是任意模型/自由参数功能验收。

本地证据data/test-reports/v15-completed-237eb15d1a34461fa3f9c26ccdc58302/acceptance.json，SHA7920225b4ea4c52192b7cf886eb6b9c6df0fd46a2b7eae4f18c9c17a129de817，包含新MP4、报告、两张独立截图及浏览器下载副本。未提交Git、未公网部署。本轮不重复模型资源验收，沿用㉔证据；新MP4播放/下载无需MinIO本地隧道。

## 2026-12-13 目录适配补丁后的网页只读验收（7.1C㉔）

用户恢复MinIO本地隧道后，4项真实Edge测试全部通过；新增失败V15任务/错误报告只读恢复及无媒体误用/无隐式重试检查。空间摘要、真实GLB及操作、14点、3张检查图、历史V1完整播放/Range/下载和1440/390布局通过，无业务写请求及控制台错误。55项单元、5项离线浏览器、类型/Lint/生产构建通过。证据data/test-reports/room8-web-post-deploy-db3f25fdd855488389b1c34bcbb3ddb6/acceptance.json，SHA5efe00e6d747161196a1cd349ebc2e5884b04ac0775f7aa9ae77d836d1205e25，7张截图已独立存档。未启用提交或创建任务，没有新V15成片；V1历史媒体验收不能代替新V15 GPU闭环。完整状态见PROJECT_STATUS/ROOM8_V15_WEB。

## 2026-12-13 V15源场景外执行目录适配补丁上线（7.1C㉓）

用户明确批准后仅更新app-server，镜像burnroom-app:v15-output-fix-31e5dd1fe86e，实际ID sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1。原八份Compose按序保留并追加独立镜像覆盖，共九份；渲染/V15提交保持关闭。完整回执execution-fix-deployment-fbcc170acd0b4c049ef17907b85f2914/deployment-receipt.json，SHA 29a296e2cde21c6edca83e74d2d9005cc6f5c40bc69530a2ef522c076c2499a4；服务器20项只读HTTP检查通过（历史V1视频HEAD/Range、空间摘要、报告、GLB与3张检查图SHA等），未触发回退，输入未变，无GPU、数据库修改或公网部署。

修复此前网页V15任务在engine_preparation阶段因输出位于源场景内而被拒绝的问题：独立持久执行区、校验采集真实帧及成果，保留冻结75份视觉源码和原安全门禁。前置新备份29文件/八份Compose已核验，候选真实CPU准备14.42秒通过。该发布不是新GPU渲染验收；没有新V15视频，旧失败任务仍保留，后续网页只读复验和单独GPU授权待办。

## 2026-12-11 应用补丁后的网页只读复验（7.1C⑪）

真实浏览器三项测试通过：空间边界/点位、V1媒体完整播放/Range/下载、GLB/模型操作/检查图及桌面手机响应式。无业务写请求或控制台错误，提交开关保持关闭。证据data/test-reports/room8-web-readonly-7addf11ad49448a895126fe4748cf476/acceptance.json及4张截图，SHA44c399a814a7f8e86e54915c2683a58f947e8412f0cc5cbe43c44d8de86e222f。GLB偏暗仍未解决，包围盒检查不等于完整点位几何校验；视频是历史V1，V15新任务尚未完成，不宣称真实新GPU网页闭环通过。详见ROOM8_V15_WEB。

## 2026-12-09 Room8 V15 18秒短片获用户确认（非生产发布）

movie-03实际完成432帧、1280×720、24fps、18秒，完整解码、输入及161份下载附件SHA核验通过；视频SHA `1f4fd165f52323c0a28c0c261c95fc25ddc94225b564cf889e413fa83ab3bfd2`。用户已确认该视觉版本，导师验收尚未记录。V1/R3、原始资产及原运行回执保持不变，无Mantaflow缓存。

后续第1—3项整理：独立用户确认记录与本地162份证据副本已保存到Git忽略目录；75份源码/预设和8份私有输入指纹见`configs/experiments/room8_v15_baseline.json`。分支`baseline/room8-v15-18s`已创建，工作期间外部提交`1eedff0`已保存大部分源码，最终挂载修正/清单/文档仍待用户补充提交；Codex未commit/push/tag。完整432帧及全部583份原文件已复制到核验过的持久挂载中新目录，原输入未变；首次路径校验失败在写入前停止，按只读证据修正app-data路径后成功，未修改挂载或服务。worker按实际成功字节提取，runner仅更换prepare导入以版本化原保护逻辑；新包默认关闭授权，68项相关离线测试通过，尚未重新GPU验收，不是线上升级。细节见[基线与复现说明](ROOM8_V15_BASELINE.md)。

## 2026-12-04 Room8独立12秒短片生成（待视觉审核）

用户确认机位并批准完整短片后，movie-02真实完成288张独立时间采样PNG及H264 MP4：1280×720、24fps、12秒，ffprobe及完整解码通过，输入未变，130份下载附件SHA一致。成片SHA为78565438ec11cb9dde40b6773784d379956226aeb75f0a67b279acc863f1e961。总执行约26分24秒，GPU已用显存采样最高1898MiB、进程组RSS约691.8MiB。4秒切镜机位及每帧时钟均核验，9秒后的72帧哈希不同；不等同整段运动或导师效果认可。私有证据位于release/out/room8-shortfilm-render/movie-02/download；MP4及9张关键帧已取回，全部288张PNG保留远端独立目录。visual_approved=false，未接网页/生产任务API，未部署、提交Git或修改历史V1/R3；B2未启动。

## Room8 12秒短片准备（非成片发布）

用户选定当前V09侧缘视觉，冻结材质/参数，新增独立分镜CPU计划、相机适配与24fps唯一时间采样契约。110项相关离线测试与3项预览包检查通过；CPU三组线框布局已检查。仅准备3/6秒两张镜头预览包，9秒引用已有确认图；完整288帧/720p视频未批准或生成，没有部署、数据库变更或历史覆盖。原程序化方案无需Mantaflow缓存/烘焙；B2仍关闭。详情见PROJECT_STATUS与configs/experiments/room8_shortfilm_v01.json。

更新：2026-11-07。只记录经过证明的交付与限制；不把 PRD 文档版本或 V6–V9 路线图当成产物标签。

## 2026-11-18：只读空间摘要生产更新与网页接通

用户明确批准仅app-server更新及受控应用回退，不含GPU任务。先完成真实预检、CPU隔离ASGI GET及限定备份，再于北京时间11:36完成应用更新。

| 项目 | 实际结果 |
| --- | --- |
| 当前镜像 | `burnroom-app:spatial-readonly-aded5eb08095` |
| 当前镜像ID | `sha256:c009543fba4c67b0cd8e8d8594056fcbf24733c765197bb9c490c244254ed5ae` |
| 原镜像/保留标签 | 原ID `sha256:0b7262e615a2c1848384092c666465863b5886c18282476428a8bbadf8665d98`；保留为`burnroom-app:rollback-20261118T032041Z-3892466` |
| 实际Compose | 原base、GPU及57b53f1验收override三文件全部保留，追加`/home/zhaojy/burnroom-prod/spatial-readonly-aded5eb08095/app-image.override.yml`，仅覆盖image |
| 更新方式 | 基于保留旧镜像，只COPY已隔离核验的空间服务与room_jobs路由两模块；无apt/pip/下载，不改引擎/预设/迁移 |
| 候选包SHA | `90e54b603fdafab1149c2b07f91e85e650274eabec96f249a8cab025d36de76d`；10123字节；不是先前完整后端包 |
| 只读线上验收 | options、sources、原V1任务及新spatial-context均200；原V1单字节Range206；两模块SHA及原7份输入指纹一致；未触发回退 |
| 部署trace_id | `spatial-deploy-e6851df3be6e4f9f9e2448b81ad527b7` |
| 摘要request_id | `ecb56d7290a147f39ef43c0b83e5f7d7` |
| 远端回执 | `/home/zhaojy/burnroom-prod/spatial-readonly-aded5eb08095/deployment-receipt-55ee8c8b.json` |
| 限定备份 | `/data/zhaojy/burnroom-data/deploy-backups/20261118T032041Z-3892466`；部署代码/配置、实际三份Compose、数据库dump、指定Room8/V1共12文件、旧镜像回滚标签 |
| 备份局限 | dump仅格式检查，未恢复试验；非全数据盘/全部帧/MinIO全量备份或完整镜像导出 |
| 本机网页 | 空间摘要开关已启用，GPU提交明确关闭；真实11顶点边界、13内部点、门口32及历史22号只读显示、刷新/重取和1440/390布局已验收 |

后续维护必须以当前**四份**Compose组合与新镜像为准，不能用旧三份组合当作当前配置。只有经审批的回退才使用原三份加备份rollback-image.override；不是恢复数据库或覆盖数据盘。

摘要仅证明冻结文件、资产/点位/起火点的一致性，不是建筑语义或逐点人工审核。目录点位人工review_kind缺失时明确显示algorithm_status的算法归属，不捏造人工结论。V1仍是原24秒归档，本轮未生成新视频、使用GPU或修改数据库记录。最后一次GPU只读核验为4个其他用户计算进程，真实新片仍需安全空闲窗口及独立批准。完整运行报告接口和浏览器新任务闭环尚未验收；不将只读更新当作19日完整闭环已达成。

本轮最终验证：类型检查、Lint、29项单元测试、生产构建、3项默认离线Edge测试、22项后端空间摘要专项通过。3项真实只读Edge用例均已验收：新空间图逐点坐标/刷新/重取/响应式；原V1指定任务恢复/播放暂停/12秒定位/整段播放/Range206/下载SHA；GLB与相机操作/14点/三张检查图SHA/V1及1440/390布局。GLB复验曾因本机19000隧道关闭返回502，用户恢复后补跑通过，不掩盖该中间失败。无浏览器运行/控制台错误或API写请求。构建仍有约1MiB三维分包提示，不影响构建通过。

## Room8 V1 演示基线

| 字段 | 值/结论 |
| --- | --- |
| 产品状态 | 用户接受为阶段性演示，保留已知问题，暂不重新渲染 |
| 基线源码提交 | 6725223dd6a1502bfe144411b6c94575be0ac210 |
| 整理分支 | chore/room8-v1-baseline |
| Git tag | 本轮检查尚无指向该提交的标签；建议名 room8-v1-demo，未代用户创建或推送 |
| 场景 / 房间 | KK-EEz16cmU14 / Room8 |
| 基础资产版本 | 20261102T025550Z-7f677509 |
| 正式任务 / 批次 | 20261105T040552Z_91f5fb7d / 20261105T040552Z_2a5151 |
| 配置 | app/room_fire_round3.json，原艺术/传播配置冻结 |
| 视频 | fire_final.mp4；24秒，1280×720，24fps，576帧；H.264/yuv420p/faststart |
| 相机 | 全帧独立 Room8_Overview，ORTHO；有效正交尺度约16.217573 |
| 时序 | 内部13点，22号0秒，其余层1.5/3秒；32/42排除 |
| 地板/几何 | floor_z=-1.35m工程近似，11顶点，零外扩；6835源房间三角形+9演示地板面 |
| 实际渲染器 | NVIDIA L20/PCIe/SSE2，OpenGL，驱动580.178.04 |

### 文件指纹与来源

```text
candidate.json
5093a409ef38a278b70b1f342c5dc0da5876a3a039a5e761cc766a4821bfc2d0
room.blend
3123e1373296c866602f683a22c80d80d4ac1507cf4a86243ee44a4852f3bce1
room.glb
519c4ee5a12e5e1177c0e9babcbe3c1444b8d95909bf3c9aaaef0e72ff740fd1
room_fire_round3.json
af9854a21f47e840c837b9299584d4d7d9fd74dfa4fac19251e91873369d4202
fire_final.mp4
c339c91d12709797b43989c680474286e5b2641a64de160d3fde7902267404dd
```

8 份运行源码的字节指纹与任务 config_snapshot 中的 codes 全部匹配；经换行规范化后的内容也与 6725223、149fff4、d0c5f15 的相应源码一致。**原远端执行提交号没有记录**，不得将11月7日的基线提交写成11月5日的原始运行提交。新文档提交后也不改写这份代码对应关系。

### 实测性能

| 指标 | 远端实测 |
| --- | --- |
| 任务总时间 | 360.542秒，约6分0.5秒 |
| Blender进程 | 348.744秒 |
| 576次render调用合计 | 231.063秒 |
| 每帧均值 / 中位数 / P90 | 0.401 / 0.317 / 0.323秒 |
| 最慢帧 | 首帧50.495秒，不能仅凭该值认定具体初始化瓶颈 |
| 编码 / 探测 / 完整解码 | 9.215 / 0.747 / 0.258秒 |
| GPU采样 | 69次，约5秒间隔；GPU 0利用率峰值95%，显存1142MiB，温度56°C |

其他三卡采样利用率为0%，不是四卡并行渲染。指标为整卡采样，不是独占进程计量。总时间包含启动、场景、文件I/O、状态与视频处理；逐帧合计不能替代总时间。该结果只适用于这次Room8配置。

### 验收与尚缺证据

- 服务端基础blend重载、贴图、点位和坐标验证通过；GLB导出为自包含文件。没有把GLB结构检查等同于浏览器展示验收。
- 成片视频回执记录576帧/24秒/720p及整段解码通过；本地下载文件SHA一致。用户已播放查看。
- 本地归档核验129项通过；本地MP4检查为容器/样本表/文件边界检查，没有重新调用解码器或Blender。
- 原始 status 为 awaiting_visual_review，基础validation保留早期ready_for_fire_effects=false；原证据不改写。用户对V1演示的阶段性接受在本发布记录中另行表达，不伪造旧审批文件。
- 原始576张PNG帧未下载；4份R3原始参考文件未下载：sample_manifest.json、requested_config.json、overview_3.5s.png、repair_report.json。任务快照记录其SHA与机位参考，但不等于已保存原文件。

### 私有归档位置与恢复范围

私有本地根：`release/out/baseline-backups/20261107T082810Z_708ce646/`，由Git忽略，不能提交整个目录。

独立包：`verification_runs/20261107T084523Z_92e4711d/private-room8-v1.zip`，23,172,580字节，SHA256为 `7014ae7657abe5eaf9669d60c34a5970bbe4e2b4f887e20dcad60d0fa788f375`。

包保存24份收到的资产/任务文件，以及从指纹一致的本地副本补齐的candidate、8份源码与R3配置；另附核验清单。包外 verification.json 补充归档自身指纹，archive-catalog.sha256.json 记录本地文件清单。此前Git bundle、源码ZIP和140份私有数据的备份仍保留。

这是关键交付物基线，不含本地原帧续跑包，也不等于服务器镜像、数据库、MinIO的完整恢复备份。恢复到新目录再检查，不能将包直接解压覆盖当前场景。公开仓库只保存本脱敏记录，不携带真实户型或报告内容。

### 已知限制与后续版本

火焰生命周期偏短、后段烟雾主导；Hybrid未实现；火烟体积没有墙面几何遮罩；平层地板是工程近似；灾前重建未实现；其他房间未验证。此处登记问题，不触发V1重渲染。

下一次修改样式、时序、相机、裁切或源码应创建新任务并记录新指纹。后续main合并与tag不改变已交付资产/任务ID，也不宣称既有V1来自更新后的源码。

## 2026-11-12 工程基线服务器验收

证据来源为用户在远程SSH执行并回传的输出。本次验证目录迁移、操作日志及现有服务兼容性，不重新生成Room8 V1完整视频，不改写上面的原始发布证据。

### 代码与安装包

| 项目 | 核验结果 |
| --- | --- |
| 源码 | chore/room8-v1-baseline，3be7124e039cc64ad577cb6e3975253729fe26a4 |
| 包名 | burnroom-deploy-package-v1.0.0-20261112-150934814-ba781485.tar.gz |
| 包大小 / SHA256 | 327443字节；dec4aed391de55b9267b5d212324d103c4264e2de5e2eae396b95b36006d8c96；服务器sha256sum检查OK |
| 验收镜像 | burnroom-app:acceptance-3be7124，OCI revision与上述源码一致 |
| 应用入口 | uvicorn backend.api.main:app；使用新路径backend及render_engine |
| 本地回归 | 329项：327通过、2跳过，runner总耗时171.003秒；真实PG集成与可选Matplotlib跳过 |
| 安装包复核 | 136个文件，其中103份源码与工作区字节一致；安装包日志回归26项通过 |

### 远端结果与范围

| 检查 | 实际结果 | 不能据此宣称 |
| --- | --- | --- |
| 后端与配置 | GET / 返回200、Backend is running、appkey_loaded=true | 所有业务API均已实测 |
| HTTP操作日志 | trace=acceptance-3be7124-http；start/success落盘，耗时7.936ms，无损坏行 | 真实前端按钮链路已完成 |
| 数据库应用账号 | check_catalog返回ok、role=burnroom_app、tables_checked=8 | 6房间/22点及人工关联已导入 |
| Room8预检 | 固定基础资产、点位、R3参考及29份源码/配置保护通过 | 其他房间已通用验证 |
| 新版Blender入口 | camera_check / test / overview，输出3.5秒单帧，总耗时56.260秒 | 新版代码已完成576帧复测，或该耗时代表稳态逐帧速度 |
| 实际渲染器 | NVIDIA L20/PCIe/SSE2，NVIDIA Corporation，OpenGL 4.6.0，驱动580.178.04；software_rendering_suspected=false | 四卡并行或独占GPU |
| 任务日志 | start 3、accepted 1、success 3、progress 1；prepare、worker、job_attempt均success，malformed_lines=0 | 完整视频编码/失败恢复已在本次远端重测 |
| 旧视频分享 | 用户反馈Range读取返回206；测试经服务器localhost:9000并保留签名Host | 公网、校园网或浏览器连通性已重新验证；新版Room8已登记MinIO |

单帧任务为`20261112T075439Z_b67eb9b7`，attempt为`20261112T075439Z_a346fc`。任务目录：

```text
/app/data/KK-EEz16cmU14/rooms/Room8/render_jobs/20261112T075439Z_b67eb9b7/
```

检查图为`keyframes/overview_3.5s.png`，状态保留`awaiting_visual_review`；尚无本次检查图的明确人工视觉通过反馈。任务日志trace为`b489b65c38114040b13dbc48f0ad65eb`，位于该attempt的`operations/`。服务操作日志位于`/app/data/logs/operations/`。

基础资产仍为`20261102T025550Z-7f677509/asset`；配置为`/app/configs/render/room_fire_round3.json`。固定R3参考为该资产版本下`style_round3/20261104T020954Z_a023be3c/sample_manifest.json`。没有修改第三轮艺术参数、数据库数据、原始模型或历史视频。

### 当前部署组合与回退

只重建了app-server容器，PostgreSQL和MinIO保持原服务。Runtime为nvidia，NVIDIA EGL/GLX库可加载；数据挂载继续为`/data/zhaojy/burnroom-data/app-data -> /app/data`，原环境配置保留。

验收代码解压位置：`/home/zhaojy/burnroom-prod/acceptance-3be7124-20261112T072559Z-2542924/burnroom-deploy-package`。

**当前运行依赖三份Compose文件**：原`docker-compose.yml`、原`docker-compose.gpu.yml`，以及下列override；override仅替换应用镜像及新路径启动命令，不含凭证：

```text
/home/zhaojy/burnroom-prod/acceptance-3be7124-20261112T072559Z-2542924/app-image.override.yml
```

原Compose的latest镜像没有改标签。后续重建/更新app-server需保留三文件组合；仅运行原Compose的up可能切回旧镜像。以下命令仅供后续维护，**在远程SSH的原Compose目录执行**，不因阅读文档自动运行：

```bash
accept_override="/home/zhaojy/burnroom-prod/acceptance-3be7124-20261112T072559Z-2542924/app-image.override.yml"
docker compose -p burnroom-deploy-package -f docker-compose.yml -f docker-compose.gpu.yml -f "$accept_override" config --quiet
```

部署前保护脚本执行成功，回传备份目录`/data/zhaojy/burnroom-data/deploy-backups/20261112T072324Z-2543781`及旧镜像标签`burnroom-app:rollback-20261112T072324Z-2543781`。脚本的数据库备份受运行条件控制；本次没有提供dump大小/指纹或隔离恢复结果，不能据此宣称数据库恢复已验收。

若需回退，先冻结新任务并核对无活动任务，建立独立rollback override，仅设置`services.app-server.image`为上述旧镜像标签。使用原base、GPU及rollback三文件，**不叠加验收override的新路径command**，先config检查，再只对app-server执行`up -d --no-deps --force-recreate --pull never`。旧入口由原配置/旧镜像提供；不清空数据盘、数据库或其他容器。该回退路径已记录，尚未实际执行恢复演练。

### 结论与下一步

新路径、HTTP日志、应用账号目录检查、新版Room8单帧GPU及任务日志、旧视频Range读取的最小服务器验收通过。检查图人工审核仍独立保留；本次不代替原V1的完整视频验收。

下一步提交本次文档记录，复核main最新状态与差异后，由用户审阅并决定合并main；不以真实数据库导入或前端完成作为本轮合并前置条件。之后依次进行真实数据导入、新版MinIO登记、Room8/R3任务API和最小网页。尚未执行merge、tag或新完整视频渲染。

## 2026-11-13 真实数据库导入验收

证据为用户回传的远程SSH输出。既有验收镜像`burnroom-app:acceptance-3be7124`未重建。当前本地main及origin/main指向f29d662，已包含上述工程基线记录；本次不再执行Git合并或修改原Room8 V1证据。

生产库burnroom首次导入成功：场景KK-EEz16cmU14，layout_version_id=1，6条房间、5条有效、22点，xy_verified=true，输出assets=29。相同输入再次apply复用版本1，返回reused=true、review_preserved=true。burnroom_app目录检查ok；关键人工关联及房间列表API与[数据库验收表](database.md#本次实际验收)一致。

导入前备份目录：`/home/zhaojy/burnroom-prod/db-backups/20261113T062919Z-2763655/`，保存dump、archive-list、两份核验输入及restore.log。用户显示dump约31KB，pg_restore --list可读取；恢复到独立`burnroom_verify_20261113063131_2763655`退出码0，业务表8、迁移1，场景/房间/点位均0。没有恢复覆盖生产库，备份及验证库保留。

| 文件 | 用户实测SHA256 |
| --- | --- |
| burnroom.dump | e3f9d5e686a223d1fd814cd84a86bcdd559b23e96640ee32d4abefff6c4d25b9 |
| alignment_report.json | 95bdfd18aa233a718b6f21114fd84f3bd102dee68ea07561e46860c6c0114b8b |
| review.json | 883de043a2a8106b8daac1299fe99a7f598ddfc200eeb4c91fbaffdb8c95bfdc |

这是导入前备份恢复、实际导入、幂等、人工关系和API查询的验收；未做生产故障回滚、导入后全库恢复或全部原文件重新验SHA，导入日志trace也未单独提取。未启动渲染、上传MinIO或变更R3配置；29份输入文件索引不代表Room8模型/视频登记完成。下一步为新版Room8产物上传核对与关系登记。

## 2026-11-13 Room8产物上传与登记验收

证据来自用户回传的远程SSH输出。开发分支为feat/room8-web-registration-api；源码已提交822528a。实际执行的是独立代码包，不冒充服务镜像已升级：

- 包：burnroom-deploy-package-v1.0.0-20261113-151113333-67a9f9fb.tar.gz，347144字节。
- SHA256：5a36693d3b054017c36cc5765939eb51824386e944a37b4579aca62f2871135a；用户服务器校验OK。
- 容器代码目录：/tmp/room8-registration.81IX4m。后台服务仍是验收镜像burnroom-app:acceptance-3be7124；本次没有重建容器或部署整个分支。
- 资产版本仍为20261102T025550Z-7f677509，文件任务仍为20261105T040552Z_91f5fb7d，未重新渲染。

| 检查 | 远端实际结果 |
| --- | --- |
| 首次登记 | layout_version_id=1，database_room_id=6，database_job_id=1，file_count=6，reused_job=false，upload_status=verified，registration_status=registered |
| 再次登记 | 同一数据库任务1，reused_job=true，仍verified/registered；上传器逐对象回读验证后复用 |
| 数据库资产 | room_blend 1、room_glb 1、room_preview 3、room_video 1；6份均有bucket/key |
| 任务关系 | SQL任务1为done；实际渲染输入1份room.blend、视频输出1份；GLB及三视图仅关联房间 |
| 查询与签名 | 既有catalog资产列表及share接口可用；视频资产ID=64，七天签名有效期604800秒 |
| 视频读取 | 服务器localhost:9000连接，保留签名Host，Range bytes=0-0返回206、video/mp4、1字节 |

首次回执：`/app/data/KK-EEz16cmU14/rooms/Room8/registrations/20261113T105526Z_09bb04ba/registration_receipt.json`。

重复登记回执：同一registrations根下`20261113T113520Z_9d510484/registration_receipt.json`。两次独立保存，未覆盖原任务证据。模型/三视图使用burnroom-room-assets，视频使用burnroom-room-outputs；与旧桶分离，不改变Legacy分享策略。

本次验收证明6份指定交付的上传回读、数据库关联、重复登记和服务器侧签名Range读取；不代表所有运行报告/原帧已上传，不是新增完整视频渲染/解码或浏览器整段播放验收，不证明公网可达。CLI关联日志已实现并指定持久化目录，但此次未单独提取完整trace或注入远端失败；不能将这些列为已实测。当前库的登记前备份命令已提供，用户未回传该备份的具体路径及校验输出，不将其与前一节已验证的导入前备份混同。

第一批完成；同一分支下一批为新版Room8/R3任务API，再下一批为最小网页及真实按钮日志。既有catalog查询/分享不等于已有任务创建API。新分支未合并main，本条只补验收记录。

## 2026-11-13 新版Room8任务API部署与短片验收

证据来自用户回传的远程SSH输出。源码提交57b53f1541a988961ed12993a85105a49fcecd69，分支feat/room8-web-registration-api。部署包为burnroom-deploy-package-v1.0.0-20261113-202352919-9eeb2310.tar.gz，366962字节，SHA256为ec5e436bb1ca3199a4de8dcb2b4d0fabc10b70f74bc10f95c0c15fa0a700ad09，服务器sha256sum校验OK。

构建镜像burnroom-app:room-jobs-57b53f1，用户检查Revision与上述提交一致，Cmd为uvicorn backend.api.main:app。先解压到独立acceptance-room-jobs-57b53f1目录，再按原base、GPU文件及新app-image.override.yml三文件切换app-server，原prod.env、数据挂载、数据库及MinIO服务保留。独立目录的完整时间戳路径未回传，不推测填写。

部署前备份：/data/zhaojy/burnroom-data/deploy-backups/20261113T123831Z-2823904；回退镜像：burnroom-app:rollback-20261113T123831Z-2823904。保护脚本成功输出上述路径，活动渲染检查OK；本次没有回传备份内容指纹/数据库恢复结果，不能替代前文已做的导入前恢复验收。

| 检查 | 实际结果 |
| --- | --- |
| 健康/开关 | 健康正常且appkey_loaded=true；最初两个开关均false，显式启用后render_enabled=true、direct_final_enabled=false |
| 已登记来源 | scene=KK-EEz16cmU14、Room8、layout_version_id=1、database_room_id=6、blend_asset_id=59、asset_version=20261102T025550Z-7f677509 |
| 原V1任务读取 | 20261105T040552Z_91f5fb7d，overview、24秒/720p/24fps/576帧，technical_complete=true，耗时360.54199667694047秒，video_available=true |
| 原V1视频Range | 新后端video接口返回206、video/mp4 |
| 新任务创建 | POST返回202，file_job_id=20261113T125240Z_20263360、database_job_id=2、reused=false，初始created状态 |
| 新任务技术完成 | awaiting_visual_review，technical_complete=true，48/48帧，4秒/960×540/12fps，overview/R3，video_available=true、error_code=null |
| 实测耗时 | total_seconds=80.12485336186364；api_launcher.log显示done、48帧、80.125秒；这是本次尝试总时间，不是逐帧平均或纯GPU耗时 |
| 实际图形后端 | NVIDIA L20/PCIe/SSE2，NVIDIA Corporation，OpenGL 4.6.0 NVIDIA 580.178.04，device_type=NVIDIA，available=true，software_rendering_suspected=false |
| 新短片Range | 后端video接口返回206、video/mp4 |
| 同键同请求重试 | 返回原file_job_id、database_job_id=2、reused=true及相同完成结果，没有分配新任务号 |

新任务目录：/app/data/KK-EEz16cmU14/rooms/Room8/render_jobs/20261113T125240Z_20263360/；产物fire_short.mp4。attempt=20261113T125240Z_6a2e5d，GPU证据位于attempts/<attempt>/renderer.json。新测试输出独立保存，原Room8 V1资产、R3和24秒视频未替换。

提交响应X-Trace-ID及submission_trace_id为room8-api-test-57b53f1-01，首次X-Request-ID为91c85a8b63864606bc035714336a6596；启动日志串联相同文件任务与attempt。尚未分别提取服务/attempt的操作JSONL，不能宣称完整trace、请求统计或SQL结束摘要已远端核对。API返回database_job_id=2不等于已单独查询该SQL行的最终状态或产物关联。

本次验收限定于新版API成功创建到短片技术完成、实际GPU、旧/新视频Range及同键复用。历史列表/分页、并发冲突、异参幂等拒绝、失败/中断恢复、HEAD/If-Range、数据库故障与完整日志链有本地测试，本次未单独远端演练。新短片human_acceptance仍为not_recorded，未回传浏览器整段播放/视觉审核或新回执/耗时报告的原文件；未自动上传MinIO，未通过新版API执行正式576帧。80.125秒不能直接外推为正式视频预计耗时。

后续维护以实际容器标签com.docker.compose.project.config_files记录的base、GPU及本次新版override组合为准，不再沿用11月12日的旧acceptance override来更新应用。可在远程SSH原Compose目录只读查询：

```bash
docker inspect "$(docker compose ps -q app-server)" --format '{{index .Config.Labels "com.docker.compose.project.config_files"}}'
```

第二批核心成功路径验收通过，下一步为第三批Room8最小网页，优先显示已登记预览和原V1视频，再接受控提交/进度/播放与按钮日志。保留当前任务及缺口，不为前端开发自动追加测试渲染、执行Git合并或打标签。
# 2026-12-15：新资产真实副本只读链路联调

第15步完成本地真实FastAPI/网页选择、已有CPU构建查询、扫描副本材质预览、报告及BLEND/GLB下载和刷新恢复；实际文件SHA与隔离构建一致，关联请求日志。75前端单元、25相关后端、1真实API浏览器测试及类型检查/Lint/构建通过。未执行新构建/渲染/生产发布或Git提交，生产验收和另一真实扫描仍待完成。详见[验收说明](MODEL_ASSET_READONLY_FLOW.md)。
