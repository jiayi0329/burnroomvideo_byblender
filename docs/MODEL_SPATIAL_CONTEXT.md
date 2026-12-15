# 新资产点位、层高与起火位置核验

2026-12-15第8步新增独立旧扫描点位适配：支持device+pose.translation，并保留源编号/坐标/旋转，不改原文件；冲突或混合格式拒绝。此为对下文首版仅id+position支持范围的扩展，见[真实源兼容性记录](REAL_SCAN_COMPATIBILITY.md)。

后续第4步已完成本地CPU构建接口与离线验证，真实执行仍需审核，见[BLEND/GLB派生说明](MODEL_SCENE_BUILD.md)。

2026-12-15接口第3步。本地开发与离线契约验证，不代表远端部署、真实扫描空间验收或可提交渲染。沿用已保存的空间版本，原OBJ/MTL/纹理、源ZIP、旧版本报告均不覆盖。

## 网页操作与含义

扫描ZIP校验后进入该资产的房间处理页，在已保存空间版本下点击“读取点位与已保存核验”。填写原始坐标系的参考地面Z、假设屋顶Z、边界容差，选择本资产自己的起火参考点；明确确认后点击“核验并保存空间上下文（CPU）”。可下载报告，刷新后再次读取已保存记录。修改任一字段撤销确认。

没有默认地面、屋顶或起火点。不使用Room8边界、22号位置或Z=1.85米。层高为屋顶Z减地面Z，仅是用户指定工程假设，不声称真实测量结果；当前范围0.2—20米。默认边界容差0.02米，可在0.001—0.1米内调整，并写入快照。

点位文件第一版明确支持 `{"points":[{"id":"point-A","position":[x,y,z]}]}` 或同内容的顶层数组。1—10000项，唯一可打印ID（字符串或整数归一化字符串），有限XYZ绝对值不超过1000000米；不猜测其他字段、变换或单位。原上传批次允许非空JSON，不等于已通过本步语义校验，格式不支持时明确422。

归属为二维多边形内/边界/外；边界点不强制当作门或内部点。另列扫描点Z是否位于人工高度范围，不把扫描点当地面、家具或真实可燃物。

起火点取所选扫描点的XY，在该版本实际裁切三角网格上进行投影；只考虑法线与竖直方向夹角不超过60度的表面（两种绕序均可），候选Z在用户参考地面±0.15米。无候选拒绝；候选表面Z跨度超过0.05米拒绝，不自动猜楼层。候选底座为投影Z+0.03米，必须低于假设屋顶。此判断不是语义地面识别，不证明家具合理性、火源足迹支撑或全网格无穿模，报告保留明确警告。

## 接口与独立持久化

前缀 `/api/model-assets/{asset_id}`：

| 路径 | 方法 | 行为 |
| --- | --- | --- |
| `/spatial-points` | GET | 校验上传点位并读取原始XYZ及文件SHA |
| `/spatial-versions/{version}/reviews` | GET | 读取该版本的已完成空间核验记录 |
| 同上 | POST | 核验并保存，要求Idempotency-Key及明确确认 |
| `/spatial-versions/{version}/reviews/{review_id}` | GET | 下载/读取核验报告 |

POST字段：confirmed、height_basis=engineering_assumption、floor_z_m、roof_z_m、boundary_tolerance_m、ignition_point_id。额外字段、布尔数值、非有限值拒绝。

记录保存在原空间版本的 `reviews/review-<原键SHA前32位>/`，使用源资产元数据锁与独立pending目录原子发布。报告绑定父报告SHA、源ZIP SHA、点位SHA、规范配置SHA、实际投影结果、归属、请求编号和耗时；独立sha256.txt用于读取时完整性复核。父版本、原输入变化时拒绝读取，不静默沿用旧结果。未完成pending目录不列出。

同键同配置复用结果，不同配置409；未知网络结果保留浏览器原键及配置，可点击“恢复原待核对配置”并重新确认后原键核对。明确422拒绝才允许修正配置。没有自动创建渲染任务或自动重试。

## 能力、日志与下一步

options通过 `spatial_context_api_available` 声明本批能力；旧服务缺该字段时显示未就绪。写入仍要求后端MODEL_SPATIAL_PROCESS_ENABLED与本地ROOM_SPATIAL_PROCESS_ENABLED，默认关闭；只读点位与报告无需开启CPU写入。

日志复用model.spatial：read_uploaded_points、check_height_points_and_ignition、save_context_review、list_context_reviews、read_context_review，代理沿用frontend.spatial_operation。记录真实关联ID、结果、失败及耗时，不写点位正文、配置正文或提交原键。

本步不设置spatial_approved/render_enabled为真，不修改资产生命周期，不写PostgreSQL/MinIO，不调用Blender。不包含交互式画边界、自动高度识别或三维点位叠加。这些仍需后续独立实现/验证。

下一步是独立CPU场景构建与BLEND/GLB派生流程：先定义任务输入、资源预算、材质保留及报告，再审核有限实际构建。新资产渲染适配另行开发，不能直接送入固定Room8 V15任务。
