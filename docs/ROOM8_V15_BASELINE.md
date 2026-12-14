# Room8 V15：已确认视觉基线与复现入口

2026-12-14补记：原视觉基线与下面的SHA保持不变；用户另已认可网页新任务20261213T144225Z_06ab5751，视频SHA17f5b180…，实际闭环代码锚点64dfb8df。两份成果不互相覆盖，交付/用户确认及PR版本说明见[网页闭环交付记录](ROOM8_V15_WEB_DELIVERY.md)。用户认可不等于导师认可；本地新确认记录未写入服务器审核文件，不启动B2。

更新：2026-12-09。本轮只做清单第1—3项：冻结、归档、Git分支整理和入口版本化。网页/API接入留到后续，不部署或重新渲染。

## 确认范围

- 基线标识：`room8-v15-18s-movie03`，用户已确认当前视觉版本；**没有记录导师视觉验收通过，不启动B2**。
- 成片：18秒、1280×720、24fps、432帧，末帧17.958333秒；5秒由局部切总览。
- 视频SHA256：`1f4fd165f52323c0a28c0c261c95fc25ddc94225b564cf889e413fa83ab3bfd2`。
- 分镜：0—2秒初期烟，2—5秒局部火，5—12秒蔓延，12—18秒持续大火。传播进度与火舌/烟团运动时钟分离。
- 程序化火烟、EEVEE，无Mantaflow缓存；屋顶Z=1.85m为工程假设，不是实测层高，不是事故反演或CFD预测。
- 原执行总耗时约78分17秒；原回执、输入与V1/R3资产保持不变。新增的用户确认记录与原`visual_approved=false`运行回执分开保存。

可版本化清单：[room8_v15_baseline.json](../configs/experiments/room8_v15_baseline.json)，包括75份源码/预设、8份私有输入、模型/点位绑定、原视频/回执/配置SHA及入口迁移说明。此清单不含视频、模型或私有点位/相机记录内容。

## 第1项：证据归档

本地已校验并独立保存162份文件（原161份附件＋原执行回执）到Git忽略的`data/archives/room8-v15-18s/`。该副本包含视频、原始运行源码、配置、日志、manifest及11张选定PNG；**不是完整432帧副本**。`user-acceptance.json`另记用户确认，`files.sha256.json`保留原证据校验值。

远端完整帧已持久归档到`/app/data/archives/room8-v15-18s/archive-cc9a67e8ceda462c89f410c918ff264d/`。583份原文件（含全部432张PNG）校验通过，复制422726801字节，原输入未变。工具先只读确认镜像和实际持久挂载，再逐文件复制、回读SHA并保存归档清单及回执；未删除或修改原独立实验目录，未改数据库、MinIO或服务。

首次归档因预期路径少一层`app-data`在写入前停止；只读inspect确认实际bind路径后修正限定值并重新执行成功，没有修改挂载配置。远端回执已与原视频/原执行回执SHA及请求trace复核一致，并在本地私有归档另存`remote-archive-receipt.json`；回执SHA为`cb39832486bb2ca35bd17074e810f828bd347f4f095664e0cc013a119a61d43a`。本地11帧副本和远端432帧副本的范围分别记录，不能混为一谈。

在项目根目录运行（普通Python，不依赖`release/out`脚本；SSH认证由用户终端完成）：

```powershell
python -B -m tools.integration.room8_v15 inspect-runtime
```

归档命令仅在挂载核验明确后使用：

```powershell
python -B -m tools.integration.room8_v15 archive-remote --evidence '<原下载证据目录>' --output-root data/v15-archive-requests --execute-archive
```

本地副本可独立重建，每次新目录，不覆盖旧副本：

```powershell
python -B -m tools.integration.room8_v15 archive-local --evidence '<原下载证据目录>' --output-root data/archives/room8-v15-18s
```

本次已收到并核验`archived=true`、`complete_png_frames=432`、`inputs_unchanged=true`及持久目录回执，远端归档完成。后续不需重复归档。日志沿用公共操作日志及关联trace，不记录密码、环境变量、签名URL。

## 第2项：Git分支与提交

已创建并切换到`baseline/room8-v15-18s`，原分支`feature/frontend-mvp`保留，全部工作区修改保留。分支创建点为`95cbcb7173ca80961b56e5dfc5f5e67fc52f7d85`。工作期间分支新增外部提交`1eedff0`，已包含大部分V14/V15源码；Codex没有执行commit/push/tag，也不会改写该提交。**最新挂载路径修正、相应指纹/回归和基线文档仍待补充提交，因此最终Git冻结尚未完成。**

原提交范围为V14/V15新增模块与配置、入口/打包/归档工具及测试。当前补充提交范围：`README.md`、`configs/experiments/room8_v15_baseline.json`、`docs/ROOM8_V15_BASELINE.md`、`docs/PROJECT_ORGANIZATION.md`、`docs/PROJECT_STATUS.md`、`docs/RELEASES.md`、`tests/engine/test_story18_baseline.py`、`tools/README.md`、`tools/integration/room8_v15_archive.py`。具体文件职责见根README；先看`git status --short`与`git diff --check`，不要强制加入`data/`、`release/out/`或视频/原始资产。建议提交说明：`完成V15持久归档核验与基线冻结说明`。

用户完成基线提交后，以该实际提交号作为冻结依据，再创建`feature/room8-v15-web-flow`进行API/网页接入。不要提前从旧提交建立一个名字像已冻结、内容却没有V15的接入分支。不为了填入清单的`git_freeze_commit`而制造自引用提交；提交身份以Git历史及后续交付记录为准。

## 第3项：入口版本化

| 文件 | 职责与验证范围 |
| --- | --- |
| `experiments/blender_story18_worker.py` | 从成功运行工程提取，字节SHA与原worker相同；继承锁、NVIDIA验证、CPU生命周期检查、逐帧时钟/镜头及输入校验 |
| `experiments/story18_runner.py` | 从成功运行工程提取；仅将prepare导入切换到下面的版本化保护包装器；保留冲突检查、锁、资源采样、超时、编码和完整解码 |
| `experiments/story18_prepare.py` | 复用原通用planner，在签名及启动前加入成功工程原有的六份输入保护，不修改旧R3保护常量 |
| `experiments/story18_package.py` | 验证冻结源码和八份私有输入，在新目录组装关闭渲染授权的包；不联网、不调用Blender |
| `tools/integration/room8_v15.py` | `verify`、`prepare`、本地/远端归档及只读挂载核验；无渲染、API提交、数据库或部署子命令 |
| `tools/integration/room8_v15_archive.py` | 归档/只读SSH实现，不取代GPU启动器或任务状态机 |

通用`experiments/run_visual.py`和历史worker未改。旧包中未使用的样帧/4秒预览worker不再作为新包依赖。新入口不再动态读取或执行忽略目录里的Python脚本，也不调用旧`/api/render`。

私有输入必须显式提供：`approved-first3.json`、`story-spec.json`、`story-cameras.json`、`fire-placements.json`及`v1-evidence/`下四份正式V1相机证据。名称与SHA均在清单中。来源可以是已归档的成功工程`code/`，不要求复制旧的`release/out`目录结构。真实扫描资产另行提供并由原绑定检查，不进Git。

```powershell
python -B -m tools.integration.room8_v15 verify
python -B -m tools.integration.room8_v15 prepare --inputs '<私有输入目录>' --output-root data/v15-packages --asset-root '<运行环境绝对资产目录>' --points '<运行环境绝对points.json路径>'
```

打包保留冻结的源码/配置字节；仅对清单指定的Python与实验JSON恢复checkout换行后重新验证原SHA，不改工作区、SQL、Git设置或R3预设。重新Clone需要源代码加上述私有输入与扫描资产，不能宣称仅Clone GitHub即可得到私有模型或视频。

`prepare`产物的`approved=false`；直接交给runner会被拒绝。原GPU许可不自动延伸到新包。本轮只做CPU组装和契约验证，**迁移后的入口尚未再次通过真实GPU运行**；正式API授权与新任务验收属于下一阶段。不要手改`approved`绕过后续审批。

68项相关离线测试通过，其中10项覆盖冻结源/换行、私有输入拒绝、签名保护、归档回读与日志、实际挂载限定和只读诊断。隔离组装目录中冷启动导入验证了75份源码、全部原引擎保护路径、432帧契约及默认关闭授权；没有启动Blender或补渲染。

## 下一阶段边界

在基线提交和远端归档完成后，再新增独立V15预设、API校验及网页适配。当前`/api/room-jobs`仍仅支持旧R3，不能把V15伪装成`r3`或关闭其指纹检查。部署、数据库登记和新GPU任务分别按后续批准执行；不扩展登录/RBAC、公网、Grafana或B2。
