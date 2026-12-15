# 纯静态扫描导入模式

2026-12-15，第9步本地实现。只依赖已校验的独立扫描ZIP，不要求空间版本、房间边界、参考地面、屋顶或起火点，不裁切模型，不启动火烟。GLB上传资产仍仅预览。

同一POST /api/model-assets/{asset_id}/scene-builds新增严格请求分支：

```json
{"mode":"static_scan","units":"metres","units_confirmed":true,"confirmed":true}
```

仍须Idempotency-Key，异步返回202及独立任务ID。额外字段（包括version、review_id、ignition_point_id、roof_z_m）拒绝；必须人工确认单位，不从OBJ自动推断，不自动缩放。原房间派生请求保持原契约和浏览器提交键槽，不迁移或清除已有请求记录。静态模式使用独立键槽。

监督器复用原互斥锁、活动任务检查、单次执行标记、父进程握手、4线程/8GiB/600秒预算及SHA检查。原始登记文件全部核验并复制至新任务input目录，包含原points.json。点位视图由独立适配层生成，源文件不改；源文件清单、点位内容及适配模块代码均绑定快照。登记资产与派生输出保持独立ID/目录，不覆盖Room8历史数据。

Blender脚本的静态分支只创建扫描网格，保存真实XYZ/UV/材质/纹理及点位来源元数据；不创建EngineeringContext、火源Empty或假设屋顶轮廓。元数据中的polygon、ignition、roof_z均为null。报告记录static_scan模式，校验静态对象和重载元数据，仍不开放火灾渲染或自动批准空间/视觉审核。生成法线的既有限制仍在，不能宣称原始法线保留。

网页在独立扫描资产页显示“纯静态扫描导入”，只有后端声明static_scan_available才出现；默认提交开关关闭，沿用MODEL_SCENE_BUILD_ENABLED与ROOM_SCENE_BUILD_ENABLED。无需先保存空间配置，先勾选单位确认，再勾选仅构建静态资产。技术成功后才显示产物下载/GLB预览。

本地验证：65项相关后端、74项前端单元，类型检查/Lint/构建通过；已有房间分支保留。实际Blender静态分支及真实Room8源导入尚未执行，不把旧合成场景构建结果当成本分支验收。

下一步封装包含新模式及旧点位适配的新候选包，绑定已核验Room8四份原文件SHA和独立静态请求。重新读取服务器镜像、Compose、原锁及活动任务后，完成一次真实静态CPU构建的最终审核；执行需另行批准。只导出BLEND/GLB/报告，不设置历史22号起火点、传播参数或屋顶高度，不进入生产导入或V15火灾任务。
