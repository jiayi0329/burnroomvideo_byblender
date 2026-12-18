# 四维看看云端导入（本地开发版）

2026-12-17 ????????????????KK-Y1RwtQm8g89???SHA34ae7b9909b26f24d4e6df76277f17c3201e88d63ea9814859b9f1b8c6b61bf8?4?????scan.zip??SHA???????OBJ?168??????30??????56?????3?????????????????????????????OBJ/MTL/??????????????????API?????release/out/vendor-source-browser-preview??????????????????????????????????????????Blender???????????????????????????????????????????????????1003????

## 最新真实证据：2026-12-17

第二次源验证失败已精确定位到getSceneObj：HTTP200、code=1003、success=false、未获取任何文件，用户确认多次使用同一个授权码。category_hint不是厂商正式错误码定义；官方公开apis.md仅在点位示例坐标中包含1003数字片段，没有给出该业务码明确解释，不能断言是授权过期、用户输错或限流。

静态检查诊断与源获取使用同一vendor_json、相同模型路径/sceneCode/Authorization构造，观察到的流程差异为诊断先查列表而旧源获取直接查OBJ。已将本地验证对齐到已成功的诊断顺序（page1,size1列表预检→一次OBJ→一次点位→使用本次链接直接下载），同进程同一份授权，不重新查询模型链接；这是一轮顺序对照，不证明厂商要求先查列表或已解决1003。44项相关回归通过，新计划`release/out/vendor-local-validation/review-a021a9af523a496d83b6deddad4587b3/plan.json`，SHA`2f874aa64d88a52d503d1c726b291d5fca80932027eb5d99fb9037543fca80f9`，绑定第二次失败SHA`0472dd5423e424776a1682815c376e1f5b9b42b185922d55edd7ac89e2ad8425`及已有成功诊断；原记录不清除，下载/登记/GPU范围不扩大。尚未执行。若对齐顺序仍1003，不再生成同类恢复计划，转厂商核实。

后续只读诊断全部接受：`release/out/vendor-api-diagnose/diagnose-d0913602b56a4e069420edb22edb1c75/diagnostic-report.json`，SHA`f369aa11dd84e2609e0cc96177c0e2d081143e9d03a87576c3c31fd7d420d161`。三个API均HTTP200，返回dict/list/list，输入无首尾空格；此为本次可读结果，不证明先前失败是何原因。

新人工恢复计划绑定该诊断、原失败及原计划/单次标记，仍限原场景3份模型及3个原点位，预算不变；`prepare_recovery`只接受明确无源文件/无ZIP/无登记的vendor_api_rejected失败，拒绝存在部分数据、失败诊断、其他场景或SHA变化。生成新目录而不清除旧标记，每份计划一次、失败不自动重试，不授权服务器或正式资产登记。41项相关测试通过；新计划`release/out/vendor-local-validation/review-7664474e1bd54bcb8b9d2178663a9bba/plan.json`，SHA`2b972bfe58a69fc17c548ad7cb76f151b908ffb4bd31f74f1134d05fe2743348`，尚未执行。

本地源验证失败回执已核对：`release/out/vendor-local-validation/review-31c46a9ffc904054aed441e61d2e47c0/candidate/validation-report.json`，SHA`27ad7aa279b0e89dc65c0561a599742cb7d5dadadc880ed164ebe061ad219374`。解析模型/点位阶段厂商业务拒绝，尚无源文件。旧记录没有精确接口或业务码，不能根据该结果判断授权已失效、权限、限流、场景状态或几何不兼容。原单次标记不删除，旧下载计划不重跑。

新工具`python -B -m tools.integration.vendor_api_diagnose --allow-network --scene-code KK-Y1RwtQm8g89`只查询getSceneList/getSceneObj/getScenePointInfo，每个一次，遇首个拒绝停止；隐藏输入授权，不下载、不登记、不渲染。VendorResponseError只携带白名单接口、HTTP状态、数值业务码、success布尔和分类提示；分类来自错误关键词，仅为hint，不等于已确认根因。原始message、下载链接与凭证不落报告或日志。未来本地候选失败报告也保存此安全字段。37项相关工具/厂商离线回归通过，等待用户执行真实只读诊断。

用户已查看全景并明确选择KK-Y1RwtQm8g89。下一步先做开发侧本地源文件兼容性验证，不等同正式网页导入：`tools/integration/vendor_local_validation.py`绑定原元数据报告及3张全景图实际SHA，生成计划；执行时隐藏授权，只允许该场景、原3个文件、3个原格式点位和4dkk.4dage.com。共享fetch_scan_bundle重新核对元数据后下载最多128MiB模型字节，保留点位data、ZIP和原字节清单，再运行原validate_zip/点位适配及解包SHA复验。输出独立本地候选，无资产ID、后台登记、Blender/CPU/GPU任务或服务器写入，不修改原Linux正式导入的运行平台/互斥约束。只需要用户运行安全授权命令，不要求用户手工下载打包再上传。

本地执行需要至少1GiB余量，单次标记在联网前写入；失败保留候选和报告，不自动重试或清理。几何/UV/材质校验通过仍不等于单位、空间边界、起火落点或火灾渲染就绪。98项相关后端/工具回归通过。计划`release/out/vendor-local-validation/review-31c46a9ffc904054aed441e61d2e47c0/plan.json`，SHA`50d78a83f055d0a0c9633853b23460f1989594fd630a11704edec05e8d1a774a`；三维字节尚未实际取得。

用户当前要求先确认场景内容、暂缓正式导入。已准备`tools/integration/vendor_scene_preview.py`：隐藏输入授权后仅调用getScenePanorama，固定场景码、最多3张PNG/JPEG、每张12MiB（合计最多36MiB）、64MP尺寸上限、120秒主要下载预算；只允许此前观察到的精确主机4dkk.4dage.com与HTTPS公开地址，不转发授权到图片主机、不跟随重定向。若实际全景图使用其他主机则停止并报告主机名，不自动扩大许可。独立本地目录保存原图、SHA、头部尺寸与离线index.html；不下载OBJ、不登记资产、不构建或渲染，也不改生产。

运行：`python -B -m tools.integration.vendor_scene_preview --allow-network --scene-code KK-Y1RwtQm8g89`。完成后打开输出JSON中的gallery路径，点击原图可放大；也可将已保存的真实图片交给助手继续检查。无Pillow等新依赖，图片头校验不冒充完整解码；报告将browser_decode_verified保持false，直到真实浏览器/人工查看。本地合成PNG的离线页面已由真实浏览器成功解码、无外部网络；另26项预览/只读/厂商相关离线测试通过。真实场景图片尚未获取，不能提前判断其是否适合火灾演示。

本机只读授权查询和单场景元数据检查已通过。场景`KK-Y1RwtQm8g89`返回`mesh.mtl`、`mesh.obj`、`texture1.jpg`、3个`scanner_pose_device_v1`点位，下载主机`4dkk.4dage.com`。报告为`release/out/vendor-cloud-probe/probe-53164134a175480eb702b393e4c1b351/readonly-report.json`，实际SHA核对为`724712a34795790653e7cfe56408e61454c35db504f308d481a8e0f5e44e3cd3`。没有下载模型、登记资产、构建、渲染或修改生产。

仅场景元数据读取已经验证；签名链接实际交付、文件大小/字节SHA、OBJ/MTL/纹理引用与几何/UV、点位空间对应仍待有限真实导入验证。3个扫描点不等于3个房间或3个起火点，也不保证完整地面或可燃区域。后续只允许使用精确主机白名单，不自动增加其他域名；真实授权码仍不进入仓库或聊天。

2026-12-17。已实现代码与离线测试，未部署、未配置真实授权、未调用厂商业务接口、未导入真实云端资产。现有ZIP/GLB上传与Room8任务继续独立。

官方契约来源：[接入信息](https://docs.4dkankan.com/#/product/openapi/README)、[API列表](https://docs.4dkankan.com/#/product/openapi/apis)，本轮读取公开文档。场景模型使用sceneCode，不是带看roomId；查询读取getSceneList、getSceneObj及getScenePointInfo，Authorization使用后端DK_APPKEY。不调用账号密码登录、带看、标注修改或渲染API。

## 网页流程

场景资源库 → 从四维看看云端导入 → 查询授权场景/输入sceneCode → 核对文件及点位 → 明确确认导入 → 后端下载、打包、原有校验及独立资产登记 → 进入该资产空间配置。

查询只返回场景名称/码、文件名、下载主机名和点位数量，不返回下载签名URL或授权码。授权、窗口、下载主机未就绪时禁用提交。原请求在POST前以独立幂等键和确定性import_id保留；断线、失败或结果未知不换键、不重试，只查询原ID。完成请求经后端GET复核后，可由用户将原键/ID保存到本地历史槽，再准备另一场景；未知/失败请求没有清理绕过按钮。

## 本地API

| 接口 | 用途 | 成功/失败 |
| --- | --- | --- |
| GET /api/vendor-cloud/options | 检查能力 | 仅显示授权是否配置，不暴露值；查询/导入默认关闭 |
| GET /api/vendor-cloud/scenes/page/{page} | 分页列表，每页20项 | 固定厂商域名；失败返回脱敏错误及请求追踪 |
| GET /api/vendor-cloud/scenes/{sceneCode} | 文件、点位预检 | 不下载模型或登记资产；返回主机名供核验白名单 |
| POST /api/vendor-cloud/imports | 显式confirmed=true及Idempotency-Key，一次导入 | 完成返回新asset_id；失败留receipt及原请求，禁止自动重试 |
| GET /api/vendor-cloud/imports/{import_id} | 恢复原结果 | completed/failed/unconfirmed描述该请求回执，不另造渲染任务状态机 |

## 安全与范围

- 仅后端读取DK_APPKEY。前端不接收密码或厂商Token，不在localStorage保存厂商凭证。
- DK_CLOUD_READ_ENABLED控制真实查询；DK_CLOUD_IMPORT_ENABLED、MODEL_ASSET_UPLOAD_ENABLED及本地ROOM_CLOUD_IMPORT_ENABLED共同控制导入。现有实际环境未改。
- 下载仅HTTPS、精确DK_DOWNLOAD_HOSTS白名单、443端口、公开DNS地址；不跟随重定向，不向下载主机发送Authorization，不接收浏览器提供的下载URL。真实下载主机尚未核验，不能预先开放任意域名。
- 首版最多32个模型文件、合计128MiB模型字节、4MiB单个API响应；180秒主要下载预算、单连接10秒/读20秒，网络阻塞可能在下一次读取检查时结束。下载后打包/几何解析另计，不承诺整个HTTP在精确180秒内结束。
- 首版接收单个OBJ、单个MTL、PNG/JPEG纹理的平铺文件列表，并保留厂商点位data为独立points.json。子目录依赖、仅ZIP链接、缺纹理、压缩专有格式均不静默改写，校验不通过即停。deep-time等未支持点位结构明确拒绝，不猜测坐标。
- 复用原gpu_lock进行导入期间互斥和check_idle，锁用于资源/维护互斥，不启动GPU；检查剩余磁盘至少1GiB，容纳源副本、打包和登记/解包副本。真实导入仅Linux后端开放，Windows可执行真实只读查询；Windows离线导入测试以模拟锁/运行平台验证流程，不宣称Linux实锁已真实运行。
- vendor_imports/import-ID独立保存原请求、下载源副本、ZIP及回执；uploaded_assets/asset-ID复用原登记、SHA、OBJ/UV/材质/纹理校验与状态。没有写Room8、RoomSource、数据库或MinIO，不套用22号点、11顶点边界及1.85米屋顶。
- 发生登记后校验失败，保留validation_failed资产和导入receipt；外层中断若未写receipt则恢复为unconfirmed，不假装可重跑。
- 操作日志复用vendor.cloud阶段与frontend.vendor_cloud代理JSONL，含时间/耗时/结果/trace/request；不记原键、凭证、原始厂商响应或签名URL。浏览器本地持久请求槽不等于可信前端日志上报。

## 文件

- backend/services/vendor_cloud.py：固定厂商客户端、受限下载、原点位适配、一次导入与回执。
- backend/api/vendor_cloud.py：独立契约及错误映射；main挂载，backend/paths.py纳入规范打包。
- frontend/src/features/resources/CloudImport.tsx：云端查询/预检/确认/原请求恢复；SceneLibraryPage挂载。
- frontend/local/model-asset-proxy.ts：指定云端路由、同源/双侧开关、限定转发和日志。
- tests/backend/test_vendor_cloud.py、CloudImport.test.tsx、frontend/e2e/cloud-import.spec.ts：全部合成数据及模拟厂商传输，不是账号/下载权限验收。

## 下一步真实验证

本机只读工具已准备：`tools/integration/vendor_cloud_probe.py`，运行`python -B -m tools.integration.vendor_cloud_probe --allow-network`。在交互终端隐藏输入授权码（不写命令行或环境文件），显示一页最多20个场景，再提示输入sceneCode；回车则只读列表，不自动选择。可用`--page`选择页，`--scene-code`明确单个目标，`--list-only`限制仅列表。只有显式`--use-env`才复用现有DK_APPKEY；非交互输入默认拒绝，不允许getpass降级为回显。

运行期仅在子进程临时开启查询并关闭导入/上传/构建/渲染门禁，结束恢复进程内原环境；不修改本机持久配置或服务器。只读取三个已定义厂商查询API，不获取模型字节、不跟随下载链接，不执行SSH、登记、Blender、GPU或数据库操作。本地`release/out/vendor-cloud-probe/probe-ID/readonly-report.json`保存选定场景的脱敏文件名/主机名/点位schema、计数、trace和SHA，不保存授权、签名URL、原始响应或全部场景名称。日志复用vendor.cloud.probe阶段及现有厂商读取日志。失败保留报告、不自动重试，未真实运行前不能标记账号权限或模型兼容性通过。

1. 用户在本机终端安全配置授权码，不粘贴到聊天，不入Git；先仅场景列表及指定场景元数据查询。
2. 取得真实sceneCode、相机类型、点位schema、文件列表和下载主机，核对支持范围、大小及授权。
3. 依据结果准备有限真实导入审核及正式发布材料；未审核不部署或开放窗口。
4. 使用新独立ID完成导入、预览、原文件SHA、空间配置及必要CPU构建；不自动启动火灾渲染。

## 本轮验证结果

- 后端相关功能回归77项通过（含11项新增厂商模拟/ASGI测试），另2项规范模块位置与启动不连接/不启动检查通过。
- 前端99项单元测试及11项离线浏览器测试通过（包含云端成功导入、断线后仅恢复原请求、1440/390宽度），类型检查、Lint与生产构建通过。构建保留既有Three.js大包警告。
- 浏览器证据：`release/out/cloud-import-offline/final-browser/`。截图明确是合成场景/模拟API，不是厂商账号或真实模型验收。
- 扩大运行旧迁移/发布测试23项时，8项失败、2项错误：SQL工作区SHA为6721529b…2c064，79处CRLF；只读归一LF后与Git HEAD和保护常量f87b9e6d…e5668完全一致。另有旧路由精确集合断言、扫描Blender专用脚本的过期bpy禁令、PowerShell执行策略造成的打包/失败模拟限制。未改SQL、保护常量、Git设置或系统执行策略，未宣称整套发布测试通过；正式发布前须单独解决或说明这些阻塞。
