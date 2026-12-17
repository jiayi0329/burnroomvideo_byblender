# 第四批：有限资产导入与CPU处理统一执行审核

更新2026-12-17。最新只读预检已绑定，执行器、专用浏览器约束及关闭材料已完成离线检查；尚未开放窗口、上传生产资产或执行CPU构建。以下最终计划等待用户明确批准，旧的准备状态记录不构成执行授权。

## 最终计划与一次批准范围

### 第二次前置检查失败：补齐完整载荷依赖

路径修复请求的`window-path-repair-46f6acd75ce64879b14cf2d069f52079/open-receipt.json`（SHA `847a77f10fed0712ffd10a270ef59ed1b3b82d2a5dad1f77a8f36df2c217fdb0`）记录：verify_actual_runtime_sources_and_inputs阶段NameError、transition_attempted=false、http_checks为空；未切换、导入或启动CPU任务。根因是拼装脚本复用activity函数时未导入base64。原测试替换了辅助函数，未覆盖整段载荷的依赖；本次新增完整载荷全局依赖检查（包含嵌套代码）及真实拼装辅助函数前置检查测试，仅替代底层Docker传输。移除base64导入的反例能被测试检出。

实际远端脚本仅补`import base64`，其余字节及换行保持不变，全部安全检查保留。42项相关工具测试通过。远端配置JSON、11份Compose、输入、原键、资产ID、9项操作及CPU预算与原批准内容完全一致；仅新建本地执行账本目录，原失败记录和标记保留。

当前唯一继续入口为`release/out/model-assets-acceptance-import-repair.ps1`，绑定`window-import-repair-ce255756a99f4d818097ccb55fe871e0/plan.json`，SHA `578e7cf0aee68fb7bdac9e0334e4b2e8e5f9b5d69ec5186d3c82facdad75909f`；备用关闭入口为`model-assets-acceptance-import-repair-close.ps1`。旧路径修复请求同样保留且不重跑。此次修复仍在已批准范围内，不增加真实操作或重新分配原键；尚未执行新请求。

### 获批后初始路径失败及同范围修复

用户已批准本批范围。首轮回执`window-review-c0394d43305441839edce9ae5b412585/open-receipt.json`（SHA `4f8a39a58edccfe989fe88f3b5e70f2414479f91e63b15febf14232d4fd86ce3`）显示initial阶段ValueError、events为空、transition_attempted=false，未执行切换、导入或CPU任务。本次失败不需要应用回退；该回执不能替代对当前环境的实时复查。

根因：Windows准备器使用Path拼接Linux目录，将`/home/...`序列化成`\home\...`，被远端父目录与目录名保护拦住。现改为PurePosixPath，并增加跨平台路径与同键修复回归；未删改保护条件。40项相关工具测试通过。本轮仅修正Python准备器及本地执行记录目录；远端host.py字节完全不变，所有输入、原键、资产ID、9项操作、预算及11份Compose绑定完全保持原批准内容。

继续执行仅使用`window-path-repair-46f6acd75ce64879b14cf2d069f52079/plan.json`（位于本审核目录下），SHA `f3614fd6a78057658dada6eff16d2238149378a98fdca0918d378863fc280000`。原失败目录、执行标记、原计划均保留，不重跑。新脚本为`release/out/model-assets-acceptance-path-repair.ps1`，备用关闭脚本为`release/out/model-assets-acceptance-path-repair-close.ps1`。已复核计划、输入及新执行标记不存在；尚未运行修复请求。

本次属于已批准范围内的最小实现修复，不另行申请同一范围；执行时仍重新核对真实运行身份、来源、开关、原锁及资源，任一不满足即停止。

原获批计划（已初始失败、保留且不重跑）：`release/out/model-asset-acceptance/review-0b1858aeb7c84788bf01edb15837f475/window-review-c0394d43305441839edce9ae5b412585/plan.json`。继续执行请使用上方同范围修复计划。

计划原字节SHA：`4ab6950499276378414d319dc0c4e3dc6205007ad3af74c825789a7f2203052d`。旧window-review目录属于未执行草案，不可混用。最终计划绑定下方两份输入及其大小/SHA、既有实际镜像ID、11份Compose及SHA、维护锁inode、12份部署源码、受保护历史输入、私有浏览器作用范围及执行源码SHA。执行前仍将重新检查当前状态；昨日资源快照不代表执行时必定空闲。

申请一次批准覆盖：仅app-server环境开启与关闭（正常两次重建、API/视频短暂中断）；专用本机5183浏览器中的两份指定文件登记/上传、单次空间预检、单次版本保存、单次工程空间核验、最多一次房间派生CPU构建；预览和实际文件下载校验；仅移除本次预览GLB登记（原文件保留）；无活动工作时关闭全部写入开关。失败仅在锁、运行身份和无活动任务条件仍满足时安全重关窗口；不追加任务、换键重发或强行重建。

本次申请同时包括确认“点位0周围2×2米局部测试区、表面投影参考Z约−1.34849米、候选屋顶在表面上方2.5米（Z约1.15151米）、沿用本扫描历史米制且不缩放”的工程实验配置。它不是原Room8边界、历史22号火源、实测层高或正式房间自动识别。若不同意此测试配置，应先修改审核材料，不执行当前计划。

明确不包含：镜像构建/拉取、生产代码部署、其他服务重启、数据库/MinIO写入、任何GPU渲染、额外CPU任务、完整视频、旧资产删除或覆盖、Git提交及B2。新扫描数据写入独立uploaded_assets目录，不加入既有Room8目录或数据库catalog。失败时不删除新产生的输入、任务或日志；保留证据，不恢复数据库。

## 实际只读预检回执

`inspect-5c1033ae9e504f56b8e648e69f1e041f/runtime.json`，原字节SHA：`2526eabdb99508121bc3d9d0cbcc108e5fd41124a098ba83ea3c06d2ef497ff4`。实际镜像ID：`sha256:00921b2aac9e42bab56638ff523ab6f6994c5a7ca8890168d7854dfc1b148924`，11份Compose及挂载匹配；源文件、关闭开关、受保护输入通过；12份任务状态记录中无活动或损坏任务，GPU进程为空，Blender4.2.0，锁可用，资源预算满足。该只读检查没有远端写入。

## 专用浏览器与失败收口

主5173入口及其.env保持原状。专用5183入口只接受本机同源请求；持有本计划成功开启回执且未超过1小时才允许写入。它逐一检查9项操作的固定路径、资产ID、原键、JSON正文或上传字节SHA/大小，首次向上游请求前在私有账本独占占用额度；网络未知或重启后不自动重发。原键只存于私有审核文件与新的隔离浏览器上下文，不进入公共日志，也不覆盖原5173浏览器记录。

9项写入为：两次登记、两次上传、一次空间预检、一次空间版本保存、一次空间核验、一次CPU提交、一次本次预览GLB登记删除。服务端四个MODEL开关仍是全局布尔开关，专用入口配额不是服务端认证或全局配额；窗口期间需暂停其他人的资产写入操作。所有ROOM_JOB渲染开关始终关闭。

一条批处理命令依次执行开启、真实浏览器验收、安全关闭。浏览器失败后仍尝试已批准的关闭，但如果CPU/渲染/上传正在活动则拒绝重建，保留记录待人工核查。关闭前本地禁写标记先阻断新操作，GET/HEAD恢复查询仍可进行。应用完全停止时可能使用既有镜像的无网络、只读挂载诊断容器检查活动状态，不运行Blender或GPU。

浏览器退出、额度耗尽或本地1小时到期均不等于服务器开关已关闭；只有关闭回执证明关闭。如果终端被强制终止、SSH结果未知或关闭被阻止，应保留证据并核查，不重跑整个批次。另备独立关闭命令，但同样必须持有本计划开启回执、原锁和无活动任务条件。

准备好的命令脚本为`release/out/model-assets-acceptance-approved-batch.ps1`；备用受保护关闭脚本为`release/out/model-assets-acceptance-close.ps1`。两个脚本均未执行，执行标记均不存在。执行时SSH密码只在用户终端输入，正常开启与关闭各需一次SSH认证。

## 最终离线检查

94项前端单元测试、38项相关Python工具测试、9项离线浏览器测试通过；主前端与专用入口TypeScript检查、Lint及生产构建通过。保留既有Three.js大包提示。新增工具测试覆盖原锁/输入、仅app-server重建、当前镜像身份、安全重关、活动任务/外来镜像阻断；新增前端测试覆盖原键/正文/SHA、一次额度、过期或未开启拒绝、真实流处理中上游未知结果不重发、白名单头及脱敏日志。

离线V15测试桩故意返回视频503，原断言期待下载按钮存在而不稳定；已按现有媒体失败保护改为验证正确视频请求、错误提示、撤下视频下载及手动恢复入口，不修改业务安全判断。

真实专用浏览器全流程、这一次生产CPU构建、GLB视觉质量与输出下载尚未执行。单元/离线检查不是它们的通过证据。验收记录将区分技术成功、缓存/文件校验及人工视觉认可，默认不写入人工认可。

## 已准备的固定输入

审核目录：`release/out/model-asset-acceptance/review-0b1858aeb7c84788bf01edb15837f475/`。

审核文件`review.json`原字节SHA：`0e277bce45460d0f115c65a24bb3bdc6800ff22f78c4bbf08272a1ea6c102379`。

| 输入 | 大小（字节） | SHA256 |
| --- | --- | --- |
| scan-compatibility.zip | 727729 | b8922a2c43875ddb10d1babb388e49bf07474c1988631b34fd7c833d305b3ab7 |
| preview-only.glb | 1444708 | 3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183 |

ZIP仅封装此前用户选定的真实扫描OBJ/MTL/纹理/点位四份只读副本，逐份匹配历史SHA，旧点位原样保留，不写回points.json。GLB为此前已通过独立静态CPU构建的真实扫描派生成果；本轮只复制现有字节，不重新构建。两者只用于本次兼容性验收，后续仍需另一份独立真实扫描模型；不能宣称任意模型均已验证。

## 空间配置候选，尚待确认

本地依据同一扫描几何和其自身点位，提出点位0附近2×2米矩形测试区域，完整顶点见私有review.json。局部投影表面Z约−1.348491565339米，候选底座约−1.318491565339米。候选屋顶Z约1.151508434661米，仅为“参考表面上方2.5米”的明确测试假设；不是测量层高或自动顶部识别结果。

本地纯几何裁切：原扫描9204三角形，测试区域1601三角形。该区域不是自动识别房间，不继承Room8十一顶点边界、历史22号火源、V15传播或Z=1.85米屋顶。它只用于验证独立导入的边界、版本、点位核验、派生模型和文件交付。单点表面投影不构成完整火焰体碰撞证明；本实验没有火烟。米制需明确确认，OBJ自身不声明权威单位。

## 拟合并审核的后续范围

1. 绑定最新实际镜像ID、全部11份Compose及SHA、挂载、原维护锁、原输入、提交关闭状态和资源状态。
2. 准备仅环境开关变化的开启及关闭执行器，保留实际镜像/全部Compose，不重新构建镜像。预计需仅重建app-server两次（开启和关闭），API和视频可能短暂中断；这部分尚未获批。
3. 一个扫描ZIP与一个仅预览GLB，分别生成独立ID、保留固定输入SHA和原提交键。预览与下载上传原文件；只移除本次新建的预览GLB，不删除扫描资产或历史Room8。
4. 限一次空间CPU预检、一次版本保存、一次点位/工程高度核验；需先确认上述测试区域，保留技术与人工审核的区别。
5. 最多一次房间派生CPU构建，查询已有任务并恢复状态，验收实际BLEND/GLB/报告下载SHA、模型UV与纹理、浏览器刷新。首轮不另做完整扫描静态构建，已有隔离静态证据可复用。
6. 无活动上传/处理/构建/渲染时安全关闭窗口，复查原输入、任务及关闭开关；失败停止，不换键补发、不自动追加构建、不通过删除锁或状态文件“修复”。运行仍在进行时不强行重建应用。

拟开放仅MODEL_ASSET_UPLOAD_ENABLED、MODEL_ASSET_DELETE_ENABLED、MODEL_SPATIAL_PROCESS_ENABLED、MODEL_SCENE_BUILD_ENABLED；所有ROOM_JOB渲染开关继续关闭。当前服务开关本身是服务级布尔开关，不能声称服务器已具备“一次/单资产”配额。最终执行材料必须额外绑定专用浏览器入口、两份输入、独立ID与原键、明确操作计数及关闭方式；这些材料尚未完成，不可仅凭本草案开放。

## 资源预算

复用`configs/processing/model_scene_build_v1.json`：最多4线程、600秒、8GiB地址空间、2GiB任务目录、至少6GiB可用磁盘；输入上限512MiB、50万三角形，首轮候选远低于上限。渲染帧数0，不启用GPU渲染。CPU构建仍复用原互斥锁、冲突检查和进程监督器。原静态扫描曾约3.57秒/342MiB，但不能当作本次房间派生的保证，须记录本次实际值。

## 前期预检入口及准备记录（历史）

新增`tools/integration/model_asset_acceptance_review.py`，只有prepare与inspect-runtime两种模式，没有开启窗口、上传或构建执行入口。只读预检复用现有环境查询和原活动任务检查，补查CPU构建、上传状态、12份部署源SHA、8个关闭开关、原锁inode及可用性、磁盘/内存、GPU进程与Blender版本。只读取明确字段，不输出环境凭证。原锁只作短暂非阻塞可用性检查，后续执行前必须再查，不能以预检快照保证执行时空闲。

本地prepare、输入SHA复核成功；28项相关工具测试通过，其中5项为新增确定性ZIP、输入变化阻断、审核SHA阻断SSH、只读载荷与操作日志测试。测试使用独立合成文件，不依赖私有资产。实际资产封装是另外一次明确的本地prepare结果。未运行远端预检，runtime_bound与execution_approved均为false。

下一步由用户在自己终端执行固定SHA只读预检（密码仅在终端输入），回传JSON后补齐实际运行绑定、窗口执行器与浏览器作用范围，离线检查通过再提交一次完整生产窗口审核。此次不修改数据库/MinIO、生产源码、原扫描、V1/R3/V07/V15，不部署、不运行Blender构建、不提交Git。
# 2026-12-17 第四批部分完成及只读恢复

## 最新结果：分段技术收尾完成

用户批准后首次删除执行成功：回执`release/out/model-asset-delete-review/review-ff89b24f0a13436b9ee4f25979c93221/execution-review-a7838a28b730460da5af69b83a3e2d24/execution-449dd09e454a48be8c82f6594093d76c/receipt.json`，SHA `0bcfa468496d99e70e3fc1c76ccf6e0ed83e27b8c5c24ce08412196505261b58`。单次DELETE HTTP 200，请求ID `2e1c0e83fe0c4e9d934b73d30cc3b8ba`，trace `asset-delete-fd6eaeaec8fc47c0a3c2b40dc163116b`；delete_verified/closed_verified/original_bytes_retained均true。实际运行Compose最后为`model-asset-window-81456c0ae8d5480a9133169ac1922532/close.yml`。虽沿用远端回执文件名window-open-receipt.json，其内容closed_verified及实际close.yml说明组合流程最终已关闭，不能仅凭文件名判断窗口开启。

原GLB字节、扫描登记、CPU任务及其BLEND/GLB实际SHA保留，原V1/V15的GET/HEAD/Range通过。无新上传、CPU构建、GPU渲染或数据库操作。随后重复执行同命令被Original deletion already requested保护在SSH前阻止，不代表首次失败，不得删除原标记或更换计划重跑。总结保存在同计划目录`closeout-summary.json`。

第四批技术功能经分段核验完成：上传/处理/构建、原任务只读浏览器预览下载及刷新、后端登记删除与安全关闭。人工视觉审核尚未记录；单次九操作浏览器验收没有整体通过，浏览器“移除上传资产”按钮没有真实点击成功证据。后续可补这一交互验证，但不应重新导入或删除现有扫描资产来制造通过记录。

本次服务器只读核验已通过：`inspect-d77b5a8d0ff94aefb1c954d62ef2f907/receipt.json`，SHA `07d5aba13763762b202a69e8366e695e18bf555fa397e5c01b8fd3907da1bec8`，无阻塞，实际12份Compose、原锁、关闭门禁、资产字节和保留CPU成果核验成功，历史V1/V15 HTTP 200及Range 206。已生成执行计划`release/out/model-asset-delete-review/review-ff89b24f0a13436b9ee4f25979c93221/execution-review-a7838a28b730460da5af69b83a3e2d24/plan.json`，SHA `42ad524c834b4a0fbd09dc5fa240a3b238a48b6c30932078b08fccdeb42e19ba`；同目录FINAL_REVIEW.md列明API短暂中断、仅删除单个预览登记、保留原字节、关窗和失败收口。26项离线测试再次通过，尚未执行删除或环境重建，等待最终明确批准。

删除专用执行器与只读核验已开发：`model_asset_delete.py`提供inspect-runtime、prepare-execution、execute-approved-delete三个互斥入口，执行要求计划SHA和submissions-paused；仅准备/只读默认不会删除。`model_asset_delete_payload.py`复用维护中的窗口、Compose、挂载、原锁、源文件、活动CPU/GPU任务、旧V1/V15只读检查。实时核验要求精确匹配现有12份Compose和全部关闭开关，并校验原GLB字节SHA、扫描登记及CPU两份产物实际SHA；最终计划还需绑定本次只读回执。

执行阶段仅开放删除开关，原本地glb_delete标记独占写入，远端独立目录另记一次请求，然后仅一次DELETE；核验deleted登记且原字节保留、扫描资产和CPU成果不变，再关闭全部开关。任何失败不重发DELETE；仅当原运行身份和空闲检查通过时关闭，出现新任务或陌生身份需人工处理。它是后端DELETE收尾执行器，不冒充浏览器“移除”按钮已验收，也不把原九操作批次改成整体通过。

26项相关离线测试通过，含两个完整拼装载荷的兼容性/依赖检查、单次删除成功、超时后不重试且收口、活动任务和陌生身份阻止自动收口，以及此前审核/窗口回归。当前仅本地构建工具和核验材料：尚无新SSH回执、最终执行计划或DELETE执行，不开启窗口。下一步运行固定审核SHA的inspect-runtime，将JSON发回后再生成最终计划。

删除专用收尾草案已准备：`tools/integration/model_asset_delete_review.py`仅本地生成材料，无SSH或DELETE执行能力。绑定原批准计划SHA、原三份材料、已关闭回执与精确运行身份、8个原操作标记及原GLB ID/类型/SHA；发现旧删除尝试、来源变化或开放开关即停止。开窗覆盖只允许MODEL_ASSET_DELETE_ENABLED=1，其他已知门禁全部为0；关闭覆盖全部为0。6项离线测试覆盖成功/失败日志、旧删除尝试、换资产、材料变化、开放门禁和运行身份变化。草案`release/out/model-asset-delete-review/review-ff89b24f0a13436b9ee4f25979c93221/review.json`，SHA `0cf6fa3fe76cd4952fd76c4275c32feab895a40ed8b23fc5d98ecc1091d39c48`。`execution_ready=false`：尚需新只读运行核验与专用执行器/失败关闭测试；不是最终执行批准材料，不应按旧窗口命令执行。

收尾只读检查：原预览GLB `asset-18dcbaec96ad4ac5a22e70768cd7bfa4` 仍为preview_only，SHA与批准输入一致；上传、删除和CPU提交均关闭，原账本8项，无删除尝试。GLB请求scene-builds得到scan_asset_required，符合预览类型限制，不应将失败响应转换成空任务列表。证据保存在`release/out/model-asset-readonly-recovery/closeout/`；剩余删除必须单独收尾，不能重跑旧批次、清除旧标记或重新生成资产。

本轮窗口成功开启并安全关闭；浏览器完成扫描ZIP、预览GLB上传及空间预检、版本保存、上下文核验。CPU POST由持久操作日志确认受理，但验收脚本等待瞬时提示文字超时，整批不得标记通过，也不得重跑或删除单次执行标记。

随后只读GET确认原任务 `build-7a7a91d09374a5ebf277d42c6d89391d` 已处于 `awaiting_visual_review`，`technical_complete=true`、无错误码，耗时约1.29秒。报告复核1601三角面、UV/材质保留、贴图已打包、BLEND重开一致及GLB自包含；GPU使用与渲染帧数均为零。原始transmission=1仍保留，浏览器扫描显示修正与原文件保持分离。本地只读证据在 `release/out/model-asset-acceptance/readonly-cpu-recovery-20261217/`。

验收脚本新增等待查询完成后再提交，并以唯一POST响应及原job_id核对受理，保存脱敏提交回执，避免仅依赖瞬时提示。尚不能据此断言页面提示消失的具体原因。未重新执行真实写入批次。

后续只读续验已完成：独立5184页面复用原资产与原CPU任务，真实浏览器1项测试通过；派生GLB加载并启用视角复位，BLEND/GLB下载大小和SHA符合原报告，下载报告内容一致，页面刷新后可查询恢复原任务。页面写请求计数为零。新工具在代理前拦截全部非GET/HEAD API请求，未开启写入窗口，未重跑构建。读请求复用现有资产代理的持久操作日志，浏览器回执记录请求关联ID。

证据在 `release/out/model-asset-readonly-recovery/browser/`，包含 `derived-model.png`、报告、BLEND/GLB及 `readonly-receipt.json`。截图确实显示带纹理的局部扫描裁切模型；这是2×2米测试ROI，不是完整Room8，也不代表空间边界合理性或人工视觉审核已通过。新GLB登记删除仍未执行；第四批分段技术链路已核对，但原九操作整批验收仍未完整通过。

本地验证：只读真实浏览器测试1项通过、验收TypeScript检查通过、Lint通过。新增独立入口 `playwright.asset-recovery.config.ts`、`vite.asset-recovery.config.ts` 和 `model-asset-recovery.spec.ts`；运行命令 `npx playwright test --config playwright.asset-recovery.config.ts`。默认测试集不自动执行远端验收。

