# 导入版本到处理资产的受控登记

2026-12-23：本地代码及离线测试完成，未部署、未执行真实登记。

用户流程：导入结果 → 进入工作台 → 核对处理资产 → 勾选登记确认 → 确认登记 → GET核对最终结果 → 打开独立空间配置。登记不会生成房间或火烟；后续裁切与构建仍是独立操作。

## 接口与门禁

- `GET /api/vendor-cloud/v2/imports/{import_id}/processing-target`只读查询。返回来源版本、manifest SHA、登记状态及登记开关，不创建资产。
- 同路径`POST`只接受`version_id`、`manifest_sha256`、`confirmed:true`，必须携带原始`Idempotency-Key`。成功201，返回独立asset ID、是否复用、`creates_render_task:false`。
- 后端要求`DK_CLOUD_V2_ENABLED=1`及独立`SCENE_PROCESSING_REGISTER_ENABLED=1`；本机代理还要求`ROOM_PROCESSING_REGISTER_ENABLED=1`。这些新开关默认关闭，本轮未开启。
- 未确认、原任务未完成、版本/SHA不符、原文件缺失或指纹变化时停止。完整扫描/房间/渲染能力不由登记成功自动授予。

## 数据与隔离

后端`scene_processing_registration.py`读取v2任务已有的`DATA_ROOT/{scene_code}/scan_imports/{import_id}/files`。数据库仅查询导入记录；MinIO、厂商API、Blender和正式任务接口均不调用。若本地文件已丢失，即使MinIO有对象也停止，不自动下载补齐。

先核对manifest字节SHA与数据库版本；文件清单必须完全一致，逐项验证下载/校验/存储状态、大小、SHA及路径。拒绝重名、越界路径及符号链接重定向。数量最多2048项，源总量最多MAX_UPLOAD减1MiB，单文件128MiB，manifest解析上限8MiB。新ZIP采用存储模式，避免重新压缩造成异常压缩比；仍完整复用现有ZIP/OBJ/MTL/纹理校验。新包最多256MiB，磁盘需为新包和解包文件预留约两倍源大小，另计已有源及失败证据。本接口无Blender子进程，属于有界同步文件操作，不代表GPU授权。

目标ID由import ID及manifest SHA确定；源版本、manifest SHA保存在`source_import`。在新暂存目录生成独立`original.bin`和校验后文件，最后发布新目录。原始下载、Room8历史资产和现有登记不覆盖。目标专用独占锁防并发；已有合格登记复用并验证原包，不改写已有record。失败暂存证据保留，不自动删除或重试。没有新增数据库表或数据库绑定写入，持久映射在独立文件登记内；不能声称新资产已在PostgreSQL资产表完成登记。

网页在POST前保留原键和来源摘要。响应不确定时只允许GET核对，不自动换键或重发；GET确认同一版本、同一manifest的ready结果后才归档本地原请求。若GET仍未登记，须核查失败证据后单独恢复，不直接删除浏览器记录。

## 验证与后续

离线覆盖实际合成扫描包登记、复用、来源不改、门禁、版本/manifest/文件变化、路径、锁、严格确认及脱敏日志；浏览器使用接口替身验证一次POST后只读核对、跳转及无构建提交，不代替真实登记验收。

发布前需将新模块、路由及代理纳入候选包，绑定实际运行镜像、备份与回退材料；另行批准部署及单资产登记窗口。执行时明确允许的import ID、版本、manifest SHA及输出预算，不批量登记；默认保持CPU构建与GPU渲染关闭。
