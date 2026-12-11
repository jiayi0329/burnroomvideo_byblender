# 第7.1C⑫：旧提交键核对及V15任务审核准备

实际结果补记：用户已提供Downloads/room8-pending-submission.json，SHA98de5bff706c7861dab03020b445002a7235dd158fd986c8b5f2e2f5c2a1f8cd，record_state=missing、origin=http://127.0.0.1:5173、key_sha256/payload=null。因此当前副本无法做服务器原键索引查找，不能标为binding=matched或推断index不存在。真实API再次确认两条V15失败任务均0帧，无活动项目任务；这不是实时GPU进程空闲证明，渲染仍关闭。

核对记录在release/out/v15-release-review/missing-key-result-a1f9f156be9e4b5ea1aca148ccfd5c5f/review.json，SHA15fdb3b0b38885b3b3d60798c60d4107f4f49bf1a4e821572051a3a2db817bab。旧键不可用时不盲重放、不手工补写索引。下一步另行审核“明确独立新任务”的新键授权、七份Compose窗口、即时空闲预检和仅一次浏览器提交；目前未生成新键。若用户另有原浏览器数据可继续查找，但不将反复导出同一missing状态作为推进前提。关闭页面一般不清除localStorage，无法仅凭missing断言丢失原因。

导出按钮修正：用户实际页面没有有效pending时，旧按钮被禁用，导致无法继续诊断。现导出仅在操作忙碌时禁用；即使无有效记录也能下载record_state=missing/invalid_format/storage_unavailable诊断，附browser_origin、不包含原始异常记录或原键、不改变存储。valid仍导出原键SHA及原配置。CLI只接受valid旧键用于服务器核查，其他诊断不会伪造可核验键。51项前端单元、5项工具、类型/Lint/构建通过；另1项真实浏览器引擎隔离测试实际验证按钮可点、文件下载/内容、无localStorage修改及无API写请求，未使用用户原浏览器。

2026-12-11。前置补丁已部署、网页只读复验通过。本阶段只读核对旧键，准备未确认的任务草稿；不清除浏览器记录、不写服务器索引、不提交或重试GPU任务。

## 网页偏暗修复与证据

真实GLB的扫描材质包含KHR_materials_transmission.transmissionFactor=1，metallicFactor=0、roughness约0.9，且保留baseColorTexture。在当前网页环境中透射造成墙面显著偏暗。ModelCanvas原先只克隆场景树、共享缓存材质；现由previewScene为每种材质建立独立副本，仅对正透射的Physical材质设transmission=0。纹理、UV、几何、颜色、粗糙度、灯光与曝光保持，原GLB/OBJ/BLEND和缓存材质不写入。

真实页面截图已人工查看，墙体贴图和细节明显可辨。前后原始截图在data/test-reports/room8-preview-fix-386228d7e2f54b7989e784dbbfae6fb2/before.png、after.png，SHA记录于同目录preview-fix.json。源GLB SHA仍为519c4ee5a12e5e1177c0e9babcbe3c1444b8d95909bf3c9aaaef0e72ff740fd1。网页明确标注材质校正仅用于预览，不能用此显示配置替代冻结渲染材质。

验证：前端48项单元、4项离线浏览器、类型检查、Lint和生产构建通过；真实live模型测试1项通过（42.4秒），含真实GLB、14点、3张图、操作/全屏、历史V1播放/Range/下载及1440/390布局。源字节SHA通过，无业务写请求或控制台错误。原3D大包构建告警仍在；不宣称点位逐面投影或新V15视频验收通过。

## 用户原浏览器的只读导出

右侧“受控渲染配置”新增可折叠“旧提交记录只读核对”，按钮“导出旧提交核对文件”。必须在之前提交失败的同一个浏览器/配置文件、同一个地址打开：127.0.0.1与localhost拥有不同localStorage，不能互相替代。

导出room8-pending-submission.json；有效记录包含原键SHA256、原固定payload和已存追踪/任务号，缺失/异常时只输出诊断状态及当前origin。不含原键或原始异常正文，不访问网络、不生成新键、不修改或清除存储。“未检测到”不证明服务器无任务；应保留原数据并核对是否用了其他浏览器/地址。

导出交互复用现有recorder的pending_export事件和测试；可信前端上报仍未接入，不能宣称完成持久按钮审计。

## 服务器核对入口及边界

tools.integration.room8_v15_pending_review默认只GET本机状态/options/sources并生成本地阻塞草稿；绑定已成功部署的f9c73846镜像及实际七份Compose。没有POST、激活或部署入口。

收到用户下载文件实际路径后，先验证SHA格式、只读声明、原V15固定payload及实际来源，后端请求指纹补充FastAPI原有approval_job_id=null再按原contract计算。只有显式提供--record与--inspect-key，才通过用户终端SSH只读检查：

1. 当前镜像/七份Compose精确匹配，保护输入和活动状态通过。
2. 读取.room_job_requests/原键SHA.json，不使用原键，不生成或修改索引。
3. 报告索引缺失、匹配或不匹配；读取两条历史失败任务的状态/失败元数据及api_request/api_launch存在性，不修改文件。

命令模板：`python -B -m tools.integration.room8_v15_pending_review --record "下载文件实际路径" --inspect-key`。密码只在终端输入。不能把此模板当作任务提交命令。

旧实现组装失败时可能尚未写索引。若missing，不能仅凭相同配置认定原键绑定到某条失败任务；若mismatch也必须停止。任何新任务/新键决定需独立审核，不能自行清除旧键来“修复”409。若matched则先查看实际绑定任务，不自动重发，即使状态failed也保留其归属。

## 当前任务草稿与阻塞

草稿：release/out/v15-release-review/pending-key-review-6d6f7b3c7d1c4d31b2503c881b88fc2c/review.json；来自真实API的Room8及资产版本，18秒/24fps/1280×720/432帧、V15/story18/storyboard，confirm_render=false。服务器与本机提交均保持关闭。

本轮没有读取用户原浏览器localStorage，目前未收到导出文件，old_key_record_available=false、key_audit_complete=false；该草稿不能批准直接执行，也不能声称旧键已核对完毕。7.1C⑫准备已完成，实际旧键索引核对仍等待用户文件与SSH。

新增工具4项专项、连同部署门禁16项离线通过，覆盖后端请求指纹、原键/额外参数拒绝、默认不SSH/未确认草稿、只读载荷语法及日志。测试不替代真实索引核对。未修改生产代码、数据库、MinIO、渲染资产或Git提交，未创建GPU任务。
