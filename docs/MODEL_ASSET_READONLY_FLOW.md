# 第15步：已有真实资产完整只读联调

2026-12-15，在本地启动现有FastAPI资产路由和前端实际组件，使用data/cpu/d1c222a5/f中已下载的真实扫描登记及CPU构建成果。没有接口替身或重新生成产物，没有连接生产数据库、MinIO或远端服务。本次是既有真实副本联调，不是新模型正式导入或生产发布验收。

独立资产asset-18377ff92c610d2a39d1f9a02aa94105，任务build-195ed36f8d38d520b049b2776a2a57d1，保持技术完成、人工视觉审核未记录。未设置房间边界、起火点或屋顶，也未使新资产可渲染。

| 页面操作 | 实际接口 | 验证结果 |
| --- | --- | --- |
| 选择room8-source-copy.zip | GET /api/model-assets 与 /options | 显示真实登记及SHA |
| 进入该扫描资产空间配置 | GET /api/model-assets/{asset_id} 与 /options | 独立资产上下文；写入关闭 |
| 查询CPU构建任务 | GET /api/model-assets/{asset_id}/scene-builds | 返回已有真实构建及技术结果；无POST |
| 查看派生GLB预览 | HEAD/GET …/scene-builds/{job_id}/files/scene.glb | 真实贴图及网页副本透射修正可见 |
| 下载CPU构建报告 | GET …/scene-builds/{job_id}/report | 浏览器实际保存JSON，outputs与原回执一致 |
| scene.blend / scene.glb | GET …/scene-builds/{job_id}/files/{name} | 浏览器实际保存文件，逐一SHA一致 |
| 刷新后查询 | 同一资产查询接口 | 能恢复已有构建及下载入口 |

BLEND为2501952字节，SHA eaedcaafab3efc1fb2f5570cfdb32e11dd79634a9376d0687c5187594c6a29aa；GLB为1444708字节，SHA 3b76655d1c1a973207b195222a0c942c8ac47bc0cbd1842e7b9f9930e12fb183。JSON下载4110字节；下载对象不是新任务或新成果。

截图、下载副本和含脱敏trace_id/request_id的evidence.json保存在data/cpu/d1c222a5/asset-flow/，不进Git。浏览器无非GET/HEAD请求、无pageerror或console error，登记record.json前后SHA一致。查询及下载关联现有操作日志，日志回归检查通过。原有THREE.Clock弃用warning仍存在，不影响本轮加载。

本地只读验收入口最初使用HTTP流式包装造成HEAD日志incomplete_response，已改为纯ASGI写请求拦截；HEAD/GET成功及POST拒绝有专门日志测试，不修改公共请求日志实现。未关闭或绕开现有SHA、安全校验或任务开关。

## 手动查看

两个独立PowerShell窗口，均保持运行。从项目根目录启动后端：

```powershell
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.model_asset_readonly --data-root '.\data\cpu\d1c222a5\f'
```

另一个窗口进入frontend启动验收前端：

```powershell
Set-Location 'C:\Project\burnroomvideo_byblender\frontend'
npm.cmd run dev:asset-flow
```

浏览器访问http://127.0.0.1:4177/verification/asset-flow.html。该页面复用ModelAssetLibrary和UploadedRoomProcessing，不替换5173的正常工作台；仅复用已有下载证据目录，不代表正式服务已更新。只能本机访问，所有写请求在后端拒绝，前端代理写入开关也关闭。端口被占用应先核对已有进程，不自动结束未知服务。

自动联调命令在frontend目录执行npm.cmd run test:asset-flow，会启动本地两个服务并在测试结束后关闭。测试需要既有真实下载目录；缺失时应停止，不生成替代数据。只读入口新增代码、独立Vite/Playwright配置和验收页面均不进入正式构建入口。

## 检查与剩余范围

75项前端单元测试、25项相关后端测试、1项真实API浏览器完整链路、类型检查、Lint及生产构建通过；75份冻结V15源码校验通过。构建仍有Three.js相关大包提示。

未新增构建、Blender或GPU任务，未部署、改生产数据库/MinIO或提交Git。未完成另一份真实扫描验收，也未验证新资产火灾渲染。下一步应核对生产候选能力差异，准备受控发布审核；正式导入/处理窗口须另行批准，不因本地通过自动启用。
