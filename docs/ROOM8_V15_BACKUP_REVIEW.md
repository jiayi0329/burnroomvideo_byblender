# 第7.1B：本次仅备份批准单

本次备份已获用户批准并返回成功回执backup-request-0f126b9a85f0473481da5ed88b582cf0。已在backup-bound-dafc70db338a46aaae321d9c8ab68594/binding.json交叉绑定回执/原请求SHA、真实预检、4份Compose SHA、候选包SHA及实际回滚镜像burnroom-app:rollback-20261209T154746Z-4191931；回滚覆盖文本SHA与备份回执一致。仅核对本地证据，尚未重新读取远端备份文件；部署前须再次校验。数据库仅做dump格式检查，未恢复演练。下一步是受保护部署执行器与离线检查，仍需单独批准应用更新和受控回退，不含GPU。

绑定真实预检：remote-inspect-61bf200723b547a3b765b5d45debf418；SHA256为580f56cecba8045ee7c3b790c8123740ccafc3fe547609bc7adcf84fa5a17f04。4份实际Compose路径与内容SHA、旧镜像ID、Python/Blender和pg_dump16.15已取得；不是部署或GPU批准。

## 已准备与验证

入口tools.integration.room8_v15_backup；独立payload来自此前已接受的备份机制，现绑定本次回执，不再执行release/out旧配置脚本。默认仅计划，不连接SSH。发布/备份专项19项通过，包含原键绑定、默认不执行、缺少暂停确认拒绝、预检漂移拒绝、失败回执保留、不重试及关联日志；没有真实数据库/GPU测试。

## 仅备份授权范围

- 先暂停本项目所有提交入口，再复查实际旧镜像、4份Compose SHA、持久挂载、活动状态与Blender/FFmpeg/协调器进程；拒绝不匹配、活动或异常状态。
- 使用已绑定SHA的prepare_deploy.sh，创建新私有备份目录（0700/文件0600）与旧镜像回滚标签；不切换运行镜像。
- 保存应用目录备份、全部4份实际Compose原始字节、PostgreSQL custom-format dump；校验非空、SHA及pg_restore --list。先静默确认既有数据库名/角色与受控助手兼容，不猜测密码；不打印环境变量或凭证。
- 保存14份当前受保护输入（Room8资产/点位/边界及V15的8份私有code输入），加上历史V1的状态、manifest、耗时、视频回执及MP4共19份指定文件，重新检查原SHA。完整432帧V15归档保留原位，本次不复制或重新核验全序列。
- 备份后再次复查活动状态、镜像、Compose和原文件不变；检查回滚标签指向预期旧镜像，输出真实backup-receipt.json。
- 仅保存回滚命令文本及关闭R3/V15提交的覆盖文件，不执行回滚。

不包含：app-server重建、服务停止/切换、GPU任务、MinIO操作、数据库迁移/恢复、原始文件删除/覆盖、完整数据卷备份或完整镜像导出。dump格式检查不是数据库恢复演练；同盘备份不是异地备份。

## 命令

只查看计划（已经本地执行通过）：

```powershell
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.room8_v15_backup
```

以下命令**仅在用户明确批准本次备份，并确认所有本项目新提交已暂停后**才执行，SSH密码仅在用户终端输入：

```powershell
& '.\release\out\backend-test-env\python.exe' -B -m tools.integration.room8_v15_backup --execute-approved-backup --submissions-paused
```

失败不自动重跑，不清理部分备份。返回backup_complete=false或出现异常时保留请求及回执供审核。用户不能确认提交暂停时，不运行执行命令。

## 后续审批

备份回执通过后才能据实际backup_directory、rollback_image、4份Compose和包SHA完成最终app-server更新执行器及受控回滚审核。当前仍不放行部署。扩大回归的既有SQL/R1字节与PowerShell策略问题继续单列；不得以备份成功替代工作区全回归通过。网页GPU任务属于之后7.1C，仍单独批准。
