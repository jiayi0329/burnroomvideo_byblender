# 独立CPU场景构建：BLEND／GLB

2026-12-15接口第4步：本地接口、独立监督器、Blender专用脚本及网页链路已实现。随后完成一次小型合成场景的真实隔离CPU构建，技术检查通过，见[实际验收记录](MODEL_SCENE_BUILD_ACCEPTANCE.md)。尚未部署，也未验收真实扫描模型或浏览器视觉，不能将小型成功解释为生产处理可用。

## 入口与任务契约

在新扫描资产的空间核验记录下使用“独立CPU场景构建”。输入只能是该资产已保存的空间版本、核验记录及明确确认；不接受任意文件路径、自由脚本、预算、Room8坐标或渲染参数。GLB预览资产不能进入此流程。

| 前缀 `/api/model-assets/{asset_id}` | 方法 | 行为 |
| --- | --- | --- |
| `/scene-builds` | POST | 确认并登记任务，返回202及独立build任务ID，不等待Blender完成 |
| `/scene-builds` | GET | 查询该资产实际任务列表 |
| `/scene-builds/{job_id}` | GET | 查询状态、阶段、耗时、错误编号及可用产物 |
| `/scene-builds/{job_id}/report` | GET | 技术完成后读取构建报告 |
| `/scene-builds/{job_id}/files/scene.blend` | GET | SHA校验后下载工程 |
| `/scene-builds/{job_id}/files/scene.glb` | GET/HEAD | SHA校验后下载或浏览器预览 |

POST为 `{version, review_id, confirmed:true}`，必须有Idempotency-Key。同键同配置返回原任务（包括原失败结果），不同配置409；同资产存在created/preparing任务时拒绝换键创建。浏览器保留原键及任务ID，未知结果不换键重发。没有自动失败重试、覆盖续跑或强制解锁功能。

options.scene_build返回能力、固定预算和提交开关。后端`MODEL_SCENE_BUILD_ENABLED=1`、Linux监督环境与blender可用，并且本地代理`ROOM_SCENE_BUILD_ENABLED=1`时才允许网页提交。两个开关默认关闭，本轮未改变真实环境。该开关独立于上传和空间配置写入开关。它不是公网权限系统，也不是GPU渲染授权。

网页对活动任务每4秒查询真实状态；失败停止轮询，用户可手动查询。刷新后查询任务可恢复结果，不重新构建。技术完成且文件校验通过后才显示BLEND/GLB、报告下载及三维预览。新GLB不使用Room8专属透射修正。原始日志保存在私有任务目录，网页不把console当操作日志。

## 独立文件与安全约束

目录：`DATA_ROOT/uploaded_assets/{asset_id}/scene_builds/build-<原键SHA前32位>/`。

- configuration.json：绑定资产ID、空间版本、核验记录、父报告/核验报告/源ZIP SHA、预算、构建代码SHA及请求上下文，带完整配置指纹。
- input/：仅复制已登记且复核通过的裁切OBJ、MTL及纹理；保持相对引用，不覆盖源文件。
- worker-request.json：独立构建输入与工程假设，不能指定外部输出路径。
- output/：scene.blend、scene.glb与checks.json。
- status.json：复用既有created/preparing/awaiting_visual_review/failed状态词，不混入Room8渲染任务历史或另造GPU进度。
- build-report.json与report.sha256：技术成功后的输入、代码、配置、产物指纹及检查/资源证据。
- execution.started、launch.json、launcher.log、blender.log：单次执行、父进程交接与失败证据；不自动清理或重用失败目录。

异步API通过独立Python监督器启动Blender，明确父管道握手及PID匹配，禁止把内部CLI当公共绕过入口。CLI为`backend.cli.run_model_build`，专用脚本为`backend/blender/model_asset_build.py`；没有提供跳过预约/确认的直接执行命令。

监督器重核代码、配置、源ZIP、全部登记原文件、父空间输出和核验报告。复用原`gpu_lock`与活动任务/Blender进程检查：CPU构建也保守占用同一互斥锁，避免与现有渲染争用；不删锁、不改权限、不停止其他任务。持有源资产元数据锁防并发改写；已有活动构建时拒绝逻辑删除源资产。CPU构建不连接数据库或MinIO。

## 构建内容

专用脚本要求Blender 4.2。使用OBJ导入获取MTL材质节点，再按派生OBJ的原始XYZ/UV建立扫描网格，避免导入轴变换引入偏移；核对float32坐标与实际三角形数。原法线已在上游裁切时未保留，本步重新生成，不声称原法线不变。

独立EngineeringContext集合保存假设屋顶轮廓和起火候选Empty，标为非实测、非碰撞代理；不补建家具，不创建火烟或真实屋顶。BLEND保存原坐标与上下文元数据，打包引用纹理，保存后重载并核对几何/UV指纹、材质槽及打包图像。GLB仅导出扫描网格，使用标准Y-up；原(x,y,z)映射(x,z,-y)。不通过全局曝光或材质替换掩盖导出问题。

技术检查包括BLEND头、重载一致性、纹理打包、GLB自包含、UV和材质存在性、输出SHA及源输入不变；不是视觉审核。报告记录GLB transmissionFactor供后续显示诊断，不擅自改动原材质。

脚本设计参考官方[Blender 4.2 OBJ/保存算子](https://docs.blender.org/api/4.2/bpy.ops.wm.html)及[导出算子](https://docs.blender.org/api/4.2/bpy.ops.export_scene.html)。RNA/打包/导出在实际服务镜像中的兼容性仍待真实执行，不能以语法检查替代。

## 首轮资源预算

固定配置见configs/processing/model_scene_build_v1.json，纳入任务代码指纹。

| 项目 | 上限/策略 |
| --- | --- |
| 输入 | 最多500000个三角形、512MiB派生资产输入 |
| Blender线程 | 最多4，配合OMP/BLAS线程变量 |
| 地址空间 | 子进程RLIMIT_AS硬限8GiB；不等同8GiB可用物理内存承诺 |
| 内存记录 | 1秒RSS采样、退出子进程rusage峰值；明确采样不是精确瞬时峰值 |
| 时间 | Blender监督超时600秒；输入复制/指纹核验另计；另设累计CPU时间硬限 |
| 磁盘 | 启动前至少6GiB空闲，任务目录采样上限2GiB，单文件硬限2GiB；不是文件系统硬配额 |
| GLB | 复用现有预览文件校验，上限128MiB、位置数据预算等；超出则失败，不静默降低模型质量 |
| GPU/渲染 | 渲染帧数0；无render/bake调用，无图片、视频或烟火模拟 |

任何异常停止并保留证据。监督器异常退出时可能留下preparing状态，必须人工核查PID/日志/锁，不自动判成功或重发任务。继承原锁FD可避免仍在运行的Blender被第二个渲染任务抢占；不宣称断电/磁盘故障下自动恢复。

## 当前验证与下一轮

离线验证：150项后端回归、72项前端单元、8项浏览器契约测试，类型检查、Lint及生产构建通过。后端使用小型合成文件和显式进程/产物替身，验证202受理、同键复用、失败保留、代码/输入防漂移、资源冲突、超时停止、下载SHA及活动任务删除保护；浏览器验证确认、查询、报告下载和窄屏。没有启动真实Blender，未生成可供视觉验收的新BLEND或GLB。既有三维共享包体积提示仍存在。

建议下一轮先审核一个隔离CPU构建：小型合成扫描ZIP、一个已保存空间版本及核验记录、单个build任务、按以上预算输出一个BLEND和一个GLB，不渲染。审核需绑定实际服务器镜像、配置/代码SHA、独立挂载目录、原锁权限及无活动任务。通过API/网页提交，不直接调用内部CLI。先检查工程重载、纹理、坐标和浏览器GLB，再决定真实扫描模型预算。

生产打包、备份、候选镜像/原Compose验证及服务切换仍需独立审核；PACKAGE_FILES已登记新模块、专用脚本和固定配置，但本轮未修改或运行部署脚本，不代表当前生产发布包已更新。新模型的正式渲染源登记/火烟适配、人工空间与视觉审核仍未完成，不能直接套入固定Room8 V15。
