# 第5项：任务详情与只读运行报告

2026-12-09。本地实现与离线测试；未部署、未提交渲染、未修改数据库或历史成果。报告不替代真实浏览器、GPU或导师视觉验收。

## 入口

`GET /api/room-jobs/{job_id}/report?scene_code=SCENE&room_id=Room8`

使用真实job_id和场景命名空间读取文件，不查询数据库、不重新运行Blender/FFmpeg、不写任务状态或审核记录。支持历史R3和后续API创建的V15任务；未将原V15实验归档伪造成新API任务。原任务查询、视频GET/HEAD及Range接口保持。

| 分组 | 字段与证据边界 |
| --- | --- |
| `identity` | scene_code、room_id、job_id、asset_version；只有原请求实际记录了layout_version_id才返回，旧任务不猜主键 |
| `configuration` | 请求对应的style、preset、camera、fps、分辨率、时长、总帧数和配置SHA；V15另有baseline_id，不返回原始快照或相机坐标 |
| `runtime` | 现有状态、完成帧数/总数、百分比、已记录耗时；有有效阶段记录才返回phase，不按预计耗时伪造进度或ETA |
| `technical` | 执行时记录的worker/输入/帧序列/视频检查，加当前视频字节验证；缺失检查为not_recorded，不把未记录写成通过 |
| `human_review` | 与技术校验分开；默认not_recorded，基线确认、历史R3审批不自动批准新任务 |
| `video` | verified才返回现有同源视频URL、SHA与大小；缺失/损坏返回invalid及有限中文提示，不改写历史任务 |
| `resources` | 只返回已有的采样次数、RSS、CPU秒和GPU占用峰值；缺失为not_recorded，GPU为设备采样总量、非进程独占或瞬时峰值 |
| `failure` | 终止任务的白名单错误码、中文说明、已记录阶段和异常类型；未知原始异常不公开，状态推导的兜底码标明terminal_state_fallback |
| `trace` | 当前report_request与原submission的trace/request分别显示；旧记录缺ID时省略，不把本次查询ID伪装成原提交ID |
| `operations` | 本任务协调器有限结构化事件，不返回原始日志、路径、凭证、正文或签名URL |

快照签名、命名空间或请求/技术记录绑定冲突时409；缺任务404，非法ID/Room9为422。读取末尾复核快照未变化，避免组合不同快照。已完成视频损坏时报告仍能返回明确的交付问题，但原播放接口继续拒绝，不放宽视频校验。

`technical.status=passed`仅表示已有执行检查及当前视频字节符合现有交付规则。读取报告不会逐张重验所有PNG或重新解码；完整帧序列及解码检查在执行完成时进行。摄像机检查任务的视频项为not_applicable，不要求不存在的MP4。

## 新V15任务阶段、错误与证据

协调器沿用created/preparing/rendering/encoding/awaiting_visual_review及failed/interrupted状态，仅增加实际phase记录：父子交接、输入复核、进程启动、引擎准备、逐帧渲染、编码、结果复核、成果就绪。不新增独立状态机。

启动失败、策略撤回、输入复核失败、引擎启动/执行失败、超时、结果证据错误和中断分别记录有限错误码及阶段。POST记录实际request_id和选中的layout_version_id；后台沿用真实上下文。重复请求不触发新任务，报告GET也不会自动重试GPU。

完成后`validation_report.json`绑定本任务快照签名，记录实际完成的六类检查与有限资源摘要；它不是人工审核。任务范围内的`operations/*.jsonl`复用公共日志组件。只读接口最多返回40条白名单事件，最多读取8个分片、每片尾部64KiB，标明截断；过滤其他job/scene、无效字段和自由文本。旧任务没有该目录时返回不可用，不代表服务器不存在其他原始日志。

## 人工审核只读协议

本轮没有审核写入接口、登录、RBAC或数据库审核写入。预留识别本任务目录中的`visual_review.json`：

| 字段 | 规则 |
| --- | --- |
| schema_version | 整数1 |
| job_id | 当前任务ID |
| snapshot_signature | 当前任务配置签名 |
| video_sha256 | 已验证的当前视频SHA |
| status | approved或rejected |
| reviewer | 非空有限字符串，仅返回reviewer_recorded，不公开姓名/原值 |
| reviewed_at | 有时区的ISO时间 |

这里只定义文件证据读取契约，不自动创建真实审核文件。正式审核记录的创建流程仍需后续明确批准。有效记录同时返回`identity_authenticated=false`和job_local_file来源，不代表账号认证或任何GPU授权；审核状态不影响技术检查结果。绑定错误、缺视频或读取中变更为invalid_record；只有旧approval.json时为unverified_record，不移用旧R3审批。

## 代码与验证

新增`backend/services/room_job_report.py`及`tests/backend/test_room_job_report.py`，登记API/模块/打包与测试清单；协调器和提交服务只扩充新记录，原引擎、视觉配置、数据库迁移和历史文件不改。报告请求复用公共操作日志，记录关联、耗时与失败，不记录私有JSON。

专项测试包含真实ASGI路由、文件读取/签名/视频字节验证、结构化日志过滤、人工记录绑定与缺失/损坏/并发快照拒绝；渲染与SQL/进程用替身，合成视频及PNG不是实际媒体或视觉验收。全工作区既有SQL/R1字节与PowerShell策略阻塞继续单列，不能把专项通过写成全部后端通过。最新结果见PROJECT_STATUS。

第6项网页现已在本地接入：选中任务后显示配置、实际阶段、技术校验、人工记录、错误追踪与有限事件，以report.human_review为准；报告失败或视频invalid时撤回播放下载，旧列表human_acceptance仅保留历史兼容行为。见[网页清单](ROOM8_V15_WEB.md)。真实服务和GPU联调仍待后续批准。
