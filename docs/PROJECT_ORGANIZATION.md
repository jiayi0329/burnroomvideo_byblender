# 当前目录分类与依赖规则

2026-12-09第6项：frontend/features/jobs集中管理R3/V15固定提交、报告契约和请求隔离，local代理维持同源及独立开关；测试夹具仅位于测试文件。操作清单见[ROOM8_V15_WEB](ROOM8_V15_WEB.md)。不将私有V15归档或实验输出打入前端dist。

2026-12-09补充：已确认的Room8 V15视觉基线与版本化执行入口见[ROOM8_V15_BASELINE](ROOM8_V15_BASELINE.md)。仍是独立实验包，不自动加入生产白名单；tools/integration负责CPU打包与私有归档，不作为Engine依赖。新增入口不读取release/out脚本；真实输入通过显式路径和SHA提供，Git基线提交及远端持久归档状态单独记录。

更新：2026-11-11。只保留新路径，没有app、release源码或test旧包。逐文件用途以[根README](../README.md)为准；七批兼容与去重过程在[历史记录](archive/20261111_process/engineering_history.md)，不再要求保留副本。

## 分类标准

职责分Backend、Engine、Tools、Tests、Deploy、配置、文档；用途分实际实现、Legacy、诊断、测试、公共预设、历史资料和私有产物。不因文件名带diagnose删除，不因可传房间ID宣称多房间已验证。

| 目录 | 当前职责 | 边界 |
| --- | --- | --- |
| backend | API、数据连接、导入、Legacy编排 | 不import bpy，不把旧API当新版房间任务 |
| backend/database/migrations | 唯一SQL位置 | 已应用迁移不可改；目录改名不重建库 |
| render_engine/geometry | 来源/坐标/指纹、对齐、面级裁切 | 不依赖诊断CLI或数据库 |
| render_engine/propagation、effects | BFS、展示分量、火烟曲线/几何 | 不访问HTTP/数据库，不擅自调R3 |
| render_engine/blender | B资产、D静帧、E动画及辅助 | bpy仅在Blender进程执行 |
| render_engine/jobs | 启动、锁、编码、续跑、报告 | 固定输入版本，真实NVIDIA上下文校验 |
| render_engine/legacy | 原F6/F7/F8-C | 保留旧功能，不替代Room8入口 |
| tools | 户型/高度/断面诊断和手工API | 历史依据保留；显式运行才联网/写诊断 |
| tests | 四组回归及隔离集成 | 不默认发现真实数据写入；用例只有一份 |
| deploy | 唯一发布脚本和生产模板 | 根Dockerfile/开发Compose有效，产物release/out忽略 |
| configs/render | R1/R2/R3各一份 | R3默认，R1/R2回归，内容不同 |
| docs | 当前规范/指南与archive | 历史命令不作当前指令 |

frontend已建立四页中文界面并只读接入Room8真实GLB、扫描点位、检查图、V1视频及历史。features/resources校验身份与数据，room-preview负责R3F/Drei，local/readonly-proxy只在本机Vite代理读取并校验资产SHA；不直接连库、不取得MinIO管理凭证、不改生产服务。可信按钮日志接收及任务提交待接入。运行和验收见frontend/README.md。

## 依赖与版本

Backend可复用引擎纯函数；Engine不得反向依赖Backend/tools。诊断可用只读核心和Backend纯build_plan，不自动连库。包初始化不启动服务、建表或导入bpy。

旧worker为render_engine/legacy/F8_blender_render.py，工作目录显式为安装根。Room8用jobs启动器及独立输出；保留由源点位数据根推导的共享锁位置，不能移动缓存而产生互不排斥的锁根。

render_engine.paths登记26份Python和3份预设，共29份；打包白名单随路径维护。新代码/位置不重签旧任务，原28/40文件任务及V1用归档版本。模型、状态、核验、视频不因代码改名移动。

新增公共函数须核查运行、工具、测试、AST定位、打包和文档引用。按职责拆模块，不重新建立兼容副本，不把不同功能堆成大脚本。提交按职责拆分；部署、导入、渲染、main合并分别授权与验收。
2026-12-09第4项补充：backend/services增加room_v15_service与room_v15_runtime，分别负责固定API预留/读适配及预留任务的冻结引擎调度；登记到backend.paths和build.ps1后端模块清单。实验源与私有输入仍不自动随普通生产包部署，缺失时V15能力关闭。原Engine与视觉基线不改，步骤与部署边界见ROOM8_V15_API.md。
2026-12-09第5项补充：backend/services/room_job_report负责只读任务报告，已登记backend.paths及build.ps1后端清单，API仅新增GET报告；新人工文件只读协议不创建写入入口。实验源/SQL/DB结构不变。单一职责、字段白名单及后续前端边界见ROOM_JOB_REPORT.md。
