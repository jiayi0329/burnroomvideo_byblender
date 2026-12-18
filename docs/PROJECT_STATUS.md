# 项目状态与下一步

2026-12-17 ????????????????KK-Y1RwtQm8g89???SHA34ae7b9909b26f24d4e6df76277f17c3201e88d63ea9814859b9f1b8c6b61bf8?4?????scan.zip??SHA???????OBJ?168??????30??????56?????3?????????????????????????????OBJ/MTL/??????????????????API?????release/out/vendor-source-browser-preview??????????????????????????????????????????Blender???????????????????????????????????????????????????1003????

2026-12-17第二次本地源验证仍未下载：报告SHA0472dd5423e424776a1682815c376e1f5b9b42b185922d55edd7ac89e2ad8425已核验，getSceneObj HTTP200/业务1003/success=false，用户确认与成功只读诊断使用同一授权码。授权/权限仅为关键词提示，公开API文档未找到1003明确定义，根因未定。静态核对发现请求路径/sceneCode/授权头构造一致，已知顺序差异是诊断先列表、旧验证直接OBJ。现将本地入口对齐为同进程同授权的列表(page1,size1)→单次OBJ→点位→直接下载，作为受控顺序对照而非已修复根因；任步拒绝即停。44项相关测试通过。新计划release/out/vendor-local-validation/review-a021a9af523a496d83b6deddad4587b3/plan.json，SHA2f874aa64d88a52d503d1c726b291d5fca80932027eb5d99fb9037543fca80f9；两次旧失败及标记保留，尚未执行。若对齐流程仍1003，恢复入口拒绝再生成同类计划，需厂商确认访问条件。

2026-12-17只读诊断回执SHAf369aa11dd84e2609e0cc96177c0e2d081143e9d03a87576c3c31fd7d420d161已核验：getSceneList/getSceneObj/getScenePointInfo本次均接受HTTP200，授权输入无首尾空格，无下载/登记/生产修改；不能据此确定上一次拒绝根因。已绑定旧无下载失败回执及原单次标记，生成同场景/同文件/同预算的新人工发起本地验证计划release/out/vendor-local-validation/review-7664474e1bd54bcb8b9d2178663a9bba/plan.json，SHA2b972bfe58a69fc17c548ad7cb76f151b908ffb4bd31f74f1134d05fe2743348。恢复入口要求原失败确无source/ZIP、诊断精确匹配并全部通过，旧计划/标记不清理；41项相关测试通过。尚未执行新下载，不是自动重试或正式导入。

2026-12-17选定场景本地源验证首次停止：候选报告SHA27ad7aa279b0e89dc65c0561a599742cb7d5dadadc880ed164ebe061ad219374已核对；resolve_model_and_points阶段约394ms出现vendor_api_rejected，未进入下载阶段，源文件列表为空、没有登记/Blender/GPU/生产修改。当前历史日志不足以区分getSceneObj或getScenePointInfo，也没有保留业务码，不能归因为授权错误或模型不兼容。已保留原计划和单次标记，新增VendorResponseError安全诊断及vendor_api_diagnose只读工具，逐接口一次、拒绝即停，保存HTTP/业务码/分类提示但不存厂商正文或授权。37项相关测试通过；尚未实际执行诊断，不重新准备或重跑源下载。

2026-12-17用户已查看全景图并选定KK-Y1RwtQm8g89；不改原预览证据，将其作为独立场景选择确认。已准备一次本地源文件兼容性验证，固定3个模型文件名、3个scanner_pose_device_v1点位和精确下载主机；复用同一fetch_scan_bundle实现与原ZIP校验，不调用正式import_scene、不绕过Linux登记/原锁检查、不改DATA_ROOT或创建登记。最多128MiB模型、至少1GiB本地余量，独立目录及单次标记，失败不重试。报告检查实际源/解包字节SHA、OBJ/MTL/纹理与UV、点位结构，单位/边界/起火点仍未核验。98项相关后端/工具回归通过；计划release/out/vendor-local-validation/review-31c46a9ffc904054aed441e61d2e47c0/plan.json，SHA50d78a83f055d0a0c9633853b23460f1989594fd630a11704edec05e8d1a774a。未获取三维源文件、登记生产资产或执行构建/渲染；下一步用户终端隐藏授权后直接从云端获取并本地验证，无需手工打包上传。

2026-12-17用户暂缓正式云端导入，要求先判断场景是否适合。已新增本机全景图选择预览工具，针对KK-Y1RwtQm8g89最多取3张图片生成离线画廊，不取OBJ/MTL/纹理模型、不登记或启动CPU/GPU。授权在用户终端隐藏输入；精确主机、HTTPS/DNS、体积/尺寸及重定向限制保持，报告和日志不存签名链接。26项相关离线测试及1项合成PNG真实浏览器本地解码检查通过；等待用户运行获取真实图片，不能先判定场景适用性。后续优先看场景，再决定是否继续正式导入。详见[场景预览步骤](VENDOR_CLOUD_IMPORT.md)。

2026-12-17云端真实只读核验通过：用户在终端隐藏输入授权后，首列表读取20项；明确选择场景KK-Y1RwtQm8g89，返回mesh.mtl、mesh.obj、texture1.jpg及3个scanner_pose_device_v1点位，下载主机为4dkk.4dage.com。已核对本地只读报告SHA `724712a34795790653e7cfe56408e61454c35db504f308d481a8e0f5e44e3cd3`；无模型下载、资产登记、渲染或生产修改。此结果证明该授权可查询本场景元数据，不等于文件字节/下载权限/几何/UV/点位空间对应已验证。下一步围绕该唯一场景准备有限真实云端导入审核，固定主机与文件范围，获取实际字节后校验SHA、引用、材质和坐标；不自动部署或启动CPU/GPU处理。

2026-12-17云端导入第二步只读工具已准备：新增vendor_cloud_probe隐藏授权输入、逐页场景列表和用户明确sceneCode预检，默认不复用环境旧key，非交互终端拒绝回显降级；临时只开读取、关闭导入/上传/构建/渲染，不改持久配置。不下载模型或登记资产，报告和关联日志脱敏保存在独立本地目录。8项工具专项加11项厂商功能回归共19项通过，含失败不重试、环境恢复、未选择不自动查询场景、凭证不落盘及厂商回显脱敏。等待用户在终端隐藏输入真实授权码执行；尚无真实账号或目标场景核验结果。见[云端只读步骤](VENDOR_CLOUD_IMPORT.md)。

2026-12-17云端导入第一步本地完成：新增四维看看场景分页查询、sceneCode文件/点位预检、受限后端下载与原有扫描校验/独立登记、一次性原请求回执恢复；网页从场景资源库进入，保留ZIP/GLB原入口。授权只读取DK_APPKEY，默认查询/导入关闭，精确HTTPS下载域名、原锁、活动任务和磁盘检查；不调用登录/带看或渲染API。77项后端功能回归、2项规范路径/启动检查、99项前端单元、11项离线浏览器、类型/Lint/构建通过。旧迁移/发布扩大检查有8失败2错误，其中SQL CRLF只读诊断已确认LF内容与Git及保护常量一致，未改保护规则。未配置真实授权、调用厂商业务接口、部署或提交Git。下一步本机终端安全配置授权码，仅场景列表及指定sceneCode元数据只读实测，核对下载主机、大小和点位schema，再审核有限真实导入。详见[云端导入](VENDOR_CLOUD_IMPORT.md)。

2026-12-17完整网页只读体验复验完成：用户恢复MinIO19000隧道，单独补跑历史Room8 GLB/点位/检查图及当前成果专项1项通过，约40.7秒；真实字节SHA、模型交互、图像切换、视频播放/Range/下载、响应式检查通过。与前次6项合计7项分次全部通过，零API写请求，无新上传/删除/CPU/GPU/部署/Git提交。本机隧道仍须保持运行。下一步是另一份真实扫描的独立验收及受控参数的实际渲染验证；未将只读功能通过解释为自动层高、新资产火灾渲染或参数视觉验收通过。详见[网页体验复验](WEB_WORKSPACE_REMEDIATION.md)。

2026-12-17完整网页操作体验只读复验首轮6/7通过：真实新资产页面、V15成片及下载、失败任务恢复、空间摘要、V1成果、四页桌面/窄屏布局均通过；历史Room8 GLB与检查图专项因本机MinIO19000隧道未运行返回502，待用户恢复后补跑，不改服务。已新增独立5184只读验收配置，非GET/HEAD API被拦截，类型和Lint通过；尚未将该专项或人工视觉审核标记通过。见[网页复验记录](WEB_WORKSPACE_REMEDIATION.md)。

2026-12-17第四批分段技术收尾完成：获批的单个测试GLB登记DELETE返回200，delete_verified/closed_verified/original_bytes_retained均为true；实际Compose最后为本次close.yml，所有门禁关闭。原扫描资产、CPU任务及BLEND/GLB实际SHA保留，V1/V15读取和Range复验通过，无新上传/CPU/GPU/数据库操作。成功回执SHA `0bcfa468496d99e70e3fc1c76ccf6e0ed83e27b8c5c24ce08412196505261b58`。用户后续重复运行同命令被原单次标记在SSH前拦截，没有二次DELETE；不得清除标记重跑。此前上传/处理/构建与只读浏览器预览下载证据，加本次后端删除，构成分段技术核验；不等于单次九操作浏览器批次全部通过或浏览器删除按钮已实际验收。下一步为真实页面人工检查、另一份扫描独立验收及受控参数渲染验证，后两项尚未执行。

2026-12-17第四批已完成真实扫描ZIP/预览GLB上传、空间裁切预检、独立配置版本和上下文核验、一次房间派生CPU构建。原任务build-7a7a91d09374a5ebf277d42c6d89391d技术完成；原批次因等待提示文字超时停止并安全关闭窗口。之后只读浏览器续验1项通过，实际派生GLB加载、BLEND/GLB大小与SHA、报告下载、刷新恢复均通过，零写请求。收尾再次确认上传/删除/CPU提交均关闭，预览GLB登记仍为preview_only，原操作账本8/9。删除登记尚未执行，不标记整批九项全部通过。真实边界为Room8源副本的2×2米测试ROI，不代表另一份新扫描或人工视觉审核通过。下一步将剩余一次删除登记作为独立受控收尾，不重跑原上传或CPU构建；后续再验证第二份真实扫描及受控参数渲染。见[最新验收记录](MODEL_ASSET_ACCEPTANCE_WINDOW_REVIEW.md)。

2026-12-17第四批第二次执行在运行源/活动检查阶段NameError停止，完整回执确认未切换、未导入或启动CPU。原因是拼装执行脚本缺少activity依赖的base64导入；已只补该导入并新增整段载荷全局依赖和实际辅助函数检查，42项相关工具测试通过。新修复计划578e7cf0…909f保留原配置、全部键/ID/9操作/预算，失败标记均保留；尚未执行import-repair请求，仍沿用用户已批准范围。见[第四批第二次修复](MODEL_ASSET_ACCEPTANCE_WINDOW_REVIEW.md)。

2026-12-17第四批获批执行在initial阶段被路径保护拦住：Windows Path误把Linux目标目录输出为反斜杠；完整回执确认未尝试切换、无导入或CPU任务。已改为PurePosixPath，40项相关工具回归通过；同范围修复计划f3614fd6…0000保留全部原键、资产ID、输入、9操作、预算及远端host.py字节，原失败标记不删除。尚未运行新请求，等待用户终端执行新修复脚本，继续实时前置检查。见[第四批修复记录](MODEL_ASSET_ACCEPTANCE_WINDOW_REVIEW.md)。

2026-12-17网页第四批最终执行审核完成：真实只读预检SHA2526eabd…7ff4无阻塞，已绑定实际镜像与全部11份Compose、原锁和输入。专用5183入口限定9次固定写操作及最多一次CPU构建，含受保护关闭/失败收口。94项前端单元、38项相关工具、9项离线浏览器及类型/Lint/构建通过。最终计划SHA4ab69504…052d等待用户批准；未开启窗口、上传生产资产或启动Blender/GPU。完整范围见[第四批统一审核](MODEL_ASSET_ACCEPTANCE_WINDOW_REVIEW.md)。

2026-12-16网页整改第四批准备中：已在独立本地目录封装固定真实扫描ZIP与既有GLB（原输入SHA未变），提出本扫描点位0附近2×2米局部兼容性测试区，纯几何裁切1601三角形；非Room8历史边界或真实层高识别。新增只读运行预检CLI及5项专项测试，28项相关工具测试通过。预期仅一次房间派生CPU构建；尚无SSH实时回执、窗口执行批准或任何生产写入。下一步用户终端执行固定SHA只读预检，详见[第四批审核准备](MODEL_ASSET_ACCEPTANCE_WINDOW_REVIEW.md)。

2026-12-16网页整改第三批完成：模拟页新增实际参数来源与提交摘要，修正旧键场景/蔓延时序混用问题，细化禁用与恢复提示；成果页分开视频、报告、报告内配置摘要和模型下载来源。89项单元、9项离线浏览器、2项真实只读浏览器检查及类型/Lint/构建通过；真实已有V15报告及配置摘要下载已验收，零API写请求。未部署、渲染或提交Git。下一批准备有限资产窗口统一审核，不代表新资产生产处理或调参视觉已通过。见[网页整改记录](WEB_WORKSPACE_REMEDIATION.md)。

2026-12-16网页整改第二批基础交互完成：新增边界本地校验/XY草图、原待核对草稿恢复与已有版本载入、人工工程净高摘要、点位前置条件、CPU构建禁用原因和空状态。85项单元、9项离线浏览器测试通过；最终空间专项另复验1项通过，类型/Lint/构建通过。无生产写请求、部署或CPU/GPU执行。真实表面叠加和自动高度证据尚未实现，截图为合成输入交互验证；下一批为模拟和成果页整理，详见[网页整改清单](WEB_WORKSPACE_REMEDIATION.md)。

2026-12-16网页整改第一批：已实现四页流程导航、当前对象来源、基础字号与表单统一、上传能力状态分层、历史高度能力边界说明及裁切入口指引。79项单元、8项离线浏览器、2项真实只读浏览器测试及类型检查/Lint/构建通过。详细操作/API清单与剩余项见[网页整改清单](WEB_WORKSPACE_REMEDIATION.md)。仅本地前端修改，不开放写入、不部署或提交Git；下一批为空间配置与处理体验，不宣称自动高度判定已实现。

2026-12-16第20步完成：用户恢复MinIO隧道后，真实Room8 GLB/点位/全部检查图及当前V15成果浏览器复验通过，无页面/控制台错误或API写请求；模型交互及文件SHA核对正常。加上此前新资产页面及V15成片两项，共3项真实浏览器测试分别通过。仅修正一条过期测试文案，未改业务代码。下一步第21步准备有限资产导入与CPU处理窗口的统一审核；尚未授权生产新资产导入或构建。见[验收记录](MODEL_ASSET_LIVE_READONLY_ACCEPTANCE.md)。

2026-12-16第20步部分完成：本机5173网页恢复，真实既有V15视频浏览器验收1项及生产新资产接口/页面只读验收1项通过，无API写请求。生产新资产列表为空且提交关闭；未导入或构建。19000隧道未运行，等待用户恢复后复验历史GLB/检查图；不宣称新资产完整生产链路已通过。见[生产网页只读验收](MODEL_ASSET_LIVE_READONLY_ACCEPTANCE.md)。

2026-12-16第19步实际完成：获批仅app-server更新成功，实际候选ID为sha256:00921b2aac9e42bab56638ff523ab6f6994c5a7ca8890168d7854dfc1b148924，保留10份原Compose并追加独立覆盖。完整部署回执确认deployed及readonly_acceptance_passed为true、rollback_performed为false，28条HTTP检查记录完成；原输入未变，未导入新资产、未使用GPU、未渲染或修改数据库。回执位于release/out/model-asset-release-review/app-update-review-10fb3ebf370e491c9af1912aa2571c3d/execution-2bf8c246151f4377b4c1ae8166508625/deployment-receipt.json，SHA ef5f791514087d9d7afdbcbf22a533da32b418217f58eb37ab1e989f16c1d9fa。下一步第20步：网页只读联调；生产新资产上传与构建尚未验收，提交开关继续关闭。

2026-12-16第19步：app-server更新、只读验收及受控回退执行器完成，35项离线测试通过；最终计划绑定实际候选ID、CPU/备份回执及10份Compose。未执行生产切换，8个提交开关保持关闭，等待单独批准，见[最终审核](MODEL_ASSET_APP_UPDATE_REVIEW.md)。

2026-12-16第18步实际完成：仅CPU试跑成功，候选镜像sha256:00921b…8924主应用导入、21次接口请求、2份真实BLEND/GLB校验和75份冻结源通过；备份/镜像均复用，生产运行未变，未部署/渲染或写数据库。第19步已建立绑定候选ID及备份/Compose的审核草案，待补受保护执行器和离线检查后申请仅app-server切换。见[第19步草案](MODEL_ASSET_APP_UPDATE_REVIEW.md)。

第18步CPU-only计划已准备：只读恢复确认候选镜像实际ID sha256:00921b…8924及权限原因，备份和生产状态有效。新计划仅复用镜像进行一次隔离CPU接口试跑，绑定1009账户组并修正新挂载权限，明确禁止新备份/镜像构建；25项相关测试通过，等待批准，尚未执行。见[CPU-only审核范围](MODEL_ASSET_BATCH_REVIEW.md)。

第18步续接实际镜像构建已通过，CPU试跑在打开/review/driver.py时Permission denied，接口代码未运行。已本地修正新临时挂载的同组权限、容器用户组及PYTHONPATH；22项相关测试通过。尚未重做试跑，先只读取回已构建镜像ID及UID/GID/权限证据，再准备仅CPU试跑计划，不重复备份/构建。生产未切换。

第18步续接计划已准备：只读恢复确认现有备份全部对象及14份指定归档输入校验通过、生产未变、失败候选镜像不存在；绑定备份回执SHA 08c2174c…f34。新计划仅构建修正候选镜像＋一次隔离CPU接口试跑，不重新备份或切换生产。21项相关测试通过，等待修正计划批准，尚未执行。详见[合并审核中的续接范围](MODEL_ASSET_BATCH_REVIEW.md)。

2026-12-16第18步首次获批远端执行：新备份已完成，候选构建因BuildKit将FROM sha256:…当作仓库名而失败，CPU试跑未开始。已本地改为本地镜像标签并保留前后ID/层继承校验，18项相关测试通过；未重跑或切换生产。下一步只读取回备份回执并核验，准备复用该备份的构建/试跑续接计划。详见[合并审核失败与修正记录](MODEL_ASSET_BATCH_REVIEW.md)。

2026-12-16第18步：已完成新备份＋候选CPU镜像构建＋隔离CPU接口试跑的合并执行器、绑定计划和中文审核。15项相关离线测试通过，同一CPU脚本本地实际ASGI 21次请求通过；远端未执行。计划绑定12文件候选、实际10份Compose、原锁和8关闭开关，试跑4核8GiB/无网络GPU/无可写生产挂载，不启动Blender构建。等待用户批准本批；生产切换仍需后续审核。见[合并审核](MODEL_ASSET_BATCH_REVIEW.md)。

2026-12-16第17步：已在Git历史恢复与生产SHA匹配的main.py/paths.py，确认差异仅为新资产路由接入与模块/打包映射。12文件app-only候选上下文已生成，9项相关测试通过；未构建镜像或部署。SQL工作区不变，已在独立核验目录验证Git原字节；候选补丁不携带SQL，整包build.ps1原SQL保护仍保留。后续准备合并的新备份＋候选CPU构建/试跑审核，见[候选补丁说明](MODEL_ASSET_CANDIDATE_REVIEW.md)。

第16步实时回执已绑定：生产缺10份新资产文件、2份接入文件不同，实际镜像及10份Compose已记录，8开关关闭且无活动任务/GPU进程。本地补齐正式打包模块清单，6项工具测试和PowerShell语法通过。旧SQL工作区CRLF与冻结原始SHA不匹配，HEAD/LF版本匹配；未改SQL或保护常量，正式打包仍阻塞。最新绑定材料仍无备份、候选镜像ID或执行授权，详见[发布审核](MODEL_ASSET_RELEASE_REVIEW.md)。

2026-12-15第16步：已准备12份源码的确定性审查包、逐文件生产差异只读清点入口及中文发布/回滚草案，4项工具离线测试通过。发现正式build.ps1清单缺少新资产模块；尚未修改正式打包或执行部署。实时镜像/Compose/源码/关闭开关仍待SSH回执绑定，当前不是最终可执行发布计划。见[新资产发布审核](MODEL_ASSET_RELEASE_REVIEW.md)。

2026-12-15第15步：使用既有真实扫描副本及真实FastAPI路由，完成选择资产→查询构建→模型预览→报告和BLEND/GLB实际下载→刷新恢复的本地浏览器联调，文件SHA一致，写请求为零且可关联操作日志。75项前端、25项后端、1项真实API浏览器测试通过；尚非生产新资产流程验收，未构建或部署。见[只读完整链路验收](MODEL_ASSET_READONLY_FLOW.md)。

2026-12-15第11步：获批真实扫描纯静态CPU构建完成，独立资产/任务产出BLEND和GLB，9204三角形、22点位元数据、坐标/UV/纹理及重载技术检查通过，本地SHA复核完成。约3.570秒、子进程峰值约342MiB。生产运行状态未变，临时容器已清理；0渲染帧。发现map_Ka不支持警告和GLB transmissionFactor=1，浏览器显示/视觉仍待核验，见[真实静态验收](STATIC_SCAN_ACCEPTANCE.md)。

2026-12-15第10步：纯静态候选包已封装并绑定Room8所用原始场景四份真实源SHA，9204三角形/22点，不裁切、不配置火源或屋顶。新包约791325字节，最新只读运行预检无阻塞。最终计划SHA06de4e5a4110c0c2608057e9b03669254ab9e83941eff0b75de588960adb4eda，执行批准仍为false；待用户明确批准一次隔离CPU构建，并确认本次沿用历史米制、不缩放。未上传、未构建或部署。13项审核工具测试通过，75份冻结源码不变。

2026-12-15第9步：纯静态扫描导入模式完成本地开发，直接从已校验扫描ZIP构建，不要求房间/起火/屋顶；新增人工单位确认，保持原锁/监督器/指纹和独立任务。65项相关后端、74项前端单元与类型检查/Lint/构建通过。未执行真实静态Blender、生产导入或部署，下一步封装新候选并完成一次Room8真实源静态CPU审核，见[说明](STATIC_SCAN_IMPORT.md)。

2026-12-15第8步：Room8四份真实原文件已只读核验并下载独立本地副本，SHA均与历史相符。实际OBJ/MTL引用、纹理、9204三角面及完整UV通过；历史裁切比对6835三角形一致。新增独立旧点位适配，22点编号/XYZ/旋转保留，原文件不变。未正式导入或执行Blender。隔离CPU方案还需纯静态入口，不能以历史火灾参数填充现有必填空间配置，见[兼容性记录](REAL_SCAN_COMPATIBILITY.md)。

2026-12-15第7步：已下载的真实CPU试验GLB通过Edge浏览器只读技术检查，纹理、10三角形/30UV顶点、坐标包围盒和旋转/平移/缩放/复位/全屏/窄屏正常。控制台错误与生产API请求均0；未重新构建，人工视觉认可未记录。73项前端单元、8项原浏览器契约、1项实际产物浏览器测试及类型检查/Lint/构建通过。下一步审核代表性真实扫描资产CPU构建，见[验收记录](MODEL_SCENE_BUILD_ACCEPTANCE.md)。

2026-12-15第6步：获批的一次隔离小型CPU构建真实完成，BLEND重载、几何/UV/纹理、GLB自包含检查通过。端到端约2.124秒，子进程峰值约305MiB，0渲染帧；成果已只读恢复至本地短目录并核对SHA。生产运行状态不变，临时容器清理完成。仅合成资产技术验收，不是浏览器视觉或真实扫描验收。下一步只读检查已有GLB浏览器显示，见[记录](MODEL_SCENE_BUILD_ACCEPTANCE.md)。

2026-12-15接口第4步：本地实现独立CPU场景构建任务、202异步受理/原键复用、Linux监督器、BLEND重载/打包纹理/GLB导出脚本、报告/下载/网页预览入口。默认提交关闭；150项后端、72项前端、8项浏览器及类型检查/Lint/构建通过。真实Blender API及新产物尚未执行验收，不代表新资产可渲染。未部署、未运行Blender/GPU、未提交Git。见[CPU构建说明及受控验证范围](MODEL_SCENE_BUILD.md)。下一步应审核一次隔离CPU构建，先验证实际工程和GLB。

2026-12-15接口第3步：本地补齐上传点位格式核验、XY内部/边界/外部归属、人工工程高度及起火XY到真实裁切网格的低位投影，核验记录独立保存并可网页查询/下载。旧服务能力缺失时不启用界面；默认写入开关仍关闭。未部署、未执行Blender/GPU、未提交Git；核验记录不是空间人工批准，不自动进入V15。见[空间上下文说明](MODEL_SPATIAL_CONTEXT.md)。下一步为独立CPU场景构建和BLEND/GLB派生接口。

2026-12-15接口第2步：新增扫描资产专属空间配置页、配置版本持久保存、CPU裁切OBJ/材质纹理副本/配置/ZIP输出和可下载处理报告；复用原键、SHA及操作日志。133项后端、68项前端、8项离线浏览器测试及类型检查/Lint/构建通过。尚未进行远端部署、真实扫描处理、Blender或GPU验证，不自动成为渲染输入。见[空间处理说明](MODEL_SPATIAL_PROCESSING.md)。

2026-12-14接口优先：暂停参数GPU验证，先实现两类上传资产。当前ZIP/GLB上传、文件安全/SHA校验、独立持久登记、原坐标预览、下载和逻辑删除已本地完成；ZIP停在待空间配置，GLB仅预览且不应用Room8透射修正，不开放裁切/渲染。登记保存在独立文件目录，并非已写PostgreSQL。123项后端、66项前端、8项离线浏览器及类型检查/Lint/构建通过，75份冻结源码校验不变。未上传真实用户文件至服务器，未部署/执行Blender/提交Git。下一批接新资产空间配置与房间处理，最终再统一渲染。见[接口清单](MODEL_ASSET_IMPORT.md)。

2026-12-14批次2：本地受控参数扩展为五项，新增火舌高度、火焰发光和主要蔓延时长。默认倍率1/时长7秒保持原V15进程；时长变化统一作用于贴地火势、火舌及烟源启动，镜头/视频18秒不变。新适配在独立模块，不改冻结源码；真实Blender节点/回调及视觉尚待验证，不代表已经上线。具体范围见[受控参数说明](ROOM8_CONTROLLED_PARAMETERS.md)。

2026-12-14批次1本地完成：新增独立V15受控黑烟密度倍率与曝光补偿、配置核对API、签名快照、独立worker适配及网页控件。100项后端、60项前端单元、6项离线浏览器测试、类型检查/Lint/构建通过，75份冻结源码指纹保持一致。未部署、未开启提交、未运行Blender/GPU；实际节点兼容性及视觉效果待下一批隔离验证。范围和合并审核计划见[受控参数说明](ROOM8_CONTROLLED_PARAMETERS.md)。模型导入等其他功能仍未接入。

2026-12-14第7.1C㉙用户已明确认可本次新成片，进入成功版本整理。本地新增独立用户认可归档data/archives/room8-v15-web-success/20261213T144225Z_06ab5751/acceptance-ed9f3768a0dd452fb907704acaf83ef8，11份文件校验完成，清单SHA82167966cb33d7b2d78574ea5d78d192ff99e63a1edd542853053b64dcfdab3f，绑定任务、配置a7ad9bff及新MP4 SHA17f5b180。没有改写原技术报告或旧基线；导师认可未记录，服务器visual_review.json未同步，故网页人工审核状态仍可能未记录。

用户已自行提交技术闭环代码64dfb8df66252ea824300ff74108a207628442ea，分支feature/room8-v15-web-flow；本轮未commit/push/tag/merge，新增交付文档ROOM8_V15_WEB_DELIVERY含可复制PR和版本说明。代码/75份冻结源指纹已核验，提交仍关闭，未部署/渲染/改数据库。下一阶段先确定受控真实参数契约与独立新预设，再接网页控件；不直接放行演示滑块、不改已认可V15入口，B2门禁不变。

2026-12-14第7.1C㉘：首次真实网页V15技术闭环完成。用户网页任务20261213T144225Z_06ab5751已awaiting_visual_review，432/432帧，18秒/24fps/1280×720，耗时4783.826秒（约79分44秒），无错误。7项技术检查均passed，新MP4实际字节2,278,923、SHA17f5b18019d78fe9121c22f6f74ca66ae37a6b0bf9dc95bbe1c8fe4835e396ee，已只读下载本地副本；不是V1或原独立实验归档。人工视觉审核仍not_recorded，未代替用户/导师认可。

用户已执行此前批准的终态关闭，完整回执browser-v15-window-execution-d3ca7391ff404537bd108b69d844d257/window-receipt.json已与请求及实际10份Compose核验，SHA20d5368ec0846f7ed69d267034da1f803923e63f8b087ef6a17f76cfd450e0b5，末项v15-window-e8c80efe509e438f832ed34e980e74d3/close.yml。当前服务器及本地提交均关闭，同029a04c9镜像保留；旧键/失败任务及新任务证据未覆盖，未新增GPU任务或改数据库。

新增新V15成片真实Edge验收通过：报告/432帧、18秒完整播放、暂停/9秒定位、刷新恢复、HEAD、两段Range206、API及浏览器下载SHA、无误播V1、无业务写请求/控制台错误。55单元、5离线浏览器、类型/Lint/生产构建通过；3D分包约1MiB提示仍在。证据data/test-reports/v15-completed-237eb15d1a34461fa3f9c26ccdc58302/acceptance.json，SHA7920225b4ea4c52192b7cf886eb6b9c6df0fd46a2b7eae4f18c9c17a129de817，含本地新MP4及2张独立截图。本轮模型/检查图不重测（19000隧道读取重置），此前㉔模型验收保留；新视频链路不依赖MinIO隧道。

下一步为用户观看本任务新视频、独立人工视觉确认，再整理成功版本及提交说明（未提交Git）。尚不宣称任意模型导入、自由滑块参数、正式档或任意房间渲染已接通；这些是后续独立开发范围。

第7.1C㉗后续实际进度：第三次GET已进入rendering，5/432帧、耗时约125秒、error_code=null，尚无可用视频；job-latest.json已保存到同一证据目录。此次已越过原engine_preparation失败点并产生真实帧进度，不等于整片技术/视觉验收通过。本地提交关闭，继续保持服务器任务运行，终态后再关闭远端窗口与验收新MP4。

2026-12-13第7.1C㉗：用户已从专用浏览器提交真实新V15任务20261213T144225Z_06ab5751，18秒/24fps/1280×720/432帧，配置SHA a7ad9bff136e7768bd85741261c89292e68cebd2e6bb711628434e305cec6c00；提交trace951fd883-4fe9-4a77-a80f-2431417a6538/request277b192cab8f490e9ce15ec972aa9a79。助手未POST，已立即关闭本地V15入口（R3仍关闭），新review reservation已存在且旧键/旧失败任务保留。服务器窗口保持开启，禁止中断活动任务。

两次只读查询分别约35秒和89秒，实际state=preparing、phase=engine_preparation、0/432帧、error_code=null，视频pending。任务接收不等于已确认GPU首帧或渲染成功；证据data/test-reports/v15-browser-job-a0847559f69b479188b730e6eeeb6650的job/report/job-followup.json。下一步只读观察真实首帧/进度，失败则保存精确错误不自动重试，终态才允许执行已准备的受保护服务器close计划。

2026-12-13第7.1C㉖补记：用户确认200后，实际MinIO健康200、真实GLB SHA、已登记来源/资产及服务器V15启用均已GET核验；无活动任务、新review尚未保留键、旧reservation字节不变。本地V15按钮恢复为1，R3仍0，新review仍bd6d0689…；已更新私有browser-handoff并记录handoff_ready_after_real_asset_check阶段。当前等待用户在专用持久Edge刷新、核对配置并确认提交唯一一次任务，助手未POST/生成键。此前隧道阻塞已解除，不重开服务器窗口；取得job_id后先关闭本地提交入口，任务终态后才执行服务器close。

2026-12-13第7.1C㉖窗口实际启用并核验：browser-v15-window-execution-0a681bc3d3e24e77b96a481732092f9e/window-receipt.json，SHA54ac84504bf7ab308e0a395760aa30fd87166b88a87fac1c462f5903dbd58f53；同029a04c9镜像、实际10份Compose，新增v15-window-d247cec67caa4ca380d60450bb21cefe/enable.yml。预检4卡均45454MiB空闲/利用率0，12GiB空间门禁通过，是预检快照非持续空闲保证；窗口未提交任务。已准备实际enable回执绑定的close计划window-close-plan-b31fc6f8a849491588b44a004dd8f013.json，SHA990c1784686715c67cabc4ee8fe09a999efac002aed392e0d1135d9cf648855e，未执行。

专用持久Edge配置目录及打开脚本已创建，旧浏览器及reservation未变。本地新review编号为bd6d0689…。用户回复隧道恢复后，19000健康复检在沙箱内外均ConnectionRefused；专用窗口已请求打开但模型复验未通过，因此本地V15提交已临时重新关闭（服务器窗口仍开启），无活动任务、新review未保留任何键。保持专用浏览器，等待实际MinIO健康200/模型SHA通过后再恢复本地按钮，不重复开启服务器窗口、不重新申请已批准GPU范围，也不提前提交。

2026-12-13第7.1C㉖：用户明确批准本次同镜像环境窗口、专用持久浏览器确认单个18秒V15任务及终态安全关闭。已复核㉕任务SHA bd6d0689、启用计划SHA1104d0d0与当前执行器描述一致，未有执行标记，原reservation字节未变，专用浏览器目录尚未创建。已准备同审核目录enable-reviewed-window.ps1，仅调用原受保护窗口执行器，不POST/GPU。尚未实际启用窗口；等待用户终端输入SSH密码，成功回执核验后才配置本地新review和专用浏览器入口。无需重复申请本次已批准范围，失败不得盲重试或追加任务。

2026-12-13第7.1C㉕一次独立网页V15任务审核已准备：browser-v15-task-review-5c1a9ceb78ca4e26973c5efc8e407004/task-review.json，SHA bd6d06898f8afb97ded5ebebfb6d55f637769c1b1c3d663667709c3f11ab0a5c；启用计划window-enable-plan-55690e45228a4e3b96014e277fb252f4.json，SHA1104d0d04d6dd2e06a99ec0fee2e47c0a08e0ca922b931f1b6595c4197d61ede。新版工具绑定已部署029a04c9、实际9份Compose、源/安装SHA，增加12GiB余量门禁，保留原锁/GPU检查。真实GET确认固定18秒配置及无活动项目任务，未执行本轮GPU空闲检查或开启窗口。

已只读保存旧本机reservation SHA和三次失败任务，未证明旧服务器幂等索引绑定、也不重放旧键。计划获批后使用专用持久Edge配置文件及新review编号，原浏览器和localStorage不清除；本机单键保护不冒充全服务器配额，其他客户端须暂停。新增11项、相关26项离线测试通过，无本轮前端业务改动。当前新键未生成、无POST/新任务/环境重建/GPU；等待一次环境窗口+用户网页确认单个V15任务+终态安全关闭的明确批准。历史耗时约78分17秒仅作预算。

2026-12-13第7.1C㉔网页只读复验完成：本地5173已启动，用户恢复19000隧道并健康检查200；4项真实Edge测试全部通过（新增V15失败任务/报告恢复、无V1媒体借用/重试保护），GLB旋转/平移/缩放/复位/全屏、14点、3图SHA、11顶点/13内部点/边界32/历史22、V1完整播放/暂停/拖动/Range206/下载及1440/390响应式通过，无业务写请求或浏览器控制台错误。模型截图贴图清楚，仍不把包围盒包含当逐面点位投影验收。55项单元、5项离线浏览器、类型/Lint/生产构建通过；三维分包约1MiB警告仍在。新增仅live回归测试，没有前端业务代码改动。

证据data/test-reports/room8-web-post-deploy-db3f25fdd855488389b1c34bcbb3ddb6/acceptance.json，SHA 5efe00e6d747161196a1cd349ebc2e5884b04ac0775f7aa9ae77d836d1205e25，7张截图已独立归档。当前失败V15仍20261211T085501Z_ade67a53/0帧/v15_execution_failed/无视频，历史V1只作为对照；修复已上线不改写旧任务。客户端/服务器提交均关闭，无GPU/POST/数据库修改或部署操作。下一步只准备新九份Compose下的一次新V15任务审核，保留旧键/失败记录，不自动重放或换键；真实GPU仍单独批准。

2026-12-13第7.1C㉓实际app-server更新成功，已核验完整本地回执及请求绑定：execution-fix-deployment-fbcc170acd0b4c049ef17907b85f2914/deployment-receipt.json，SHA 29a296e2cde21c6edca83e74d2d9005cc6f5c40bc69530a2ef522c076c2499a4。实际镜像burnroom-app:v15-output-fix-31e5dd1fe86e、ID029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1，原八份Compose加v15-patch-update-0de1d00169224c71adf7008cf65ac468/app-image.override.review.yml，共九份。20项服务器只读HTTP检查通过，包含关闭开关、来源、V1视频HEAD/Range206、空间摘要、报告、点位、GLB及3张检查图字节SHA。未回退，输入未变，提交保持关闭；未GPU、数据库修改或公网部署。

目录适配修复现已上线，但尚未创建/验证新V15渲染任务，历史失败任务保留。下一步网页端只读复验，确认浏览器资源、任务与报告读取；再基于新九份Compose和现有提交键记录单独审核一次新GPU任务，不复用旧窗口/旧键重试或把V1视频验收当新V15成功。

2026-12-13第7.1C㉒最终应用更新审核已准备：execution-fix-deploy-review-6182d567690d47ba896a74f87fdfdb34/plan.json，SHA f31a696539c555a63d1ff846c630a9009c348d76de7b6be4b0038c21815efaad，候选实际ID029a04c9已绑定真实CPU及新备份。新增execution_deploy执行器复用未变的受保护应用切换/只读验收/回退载荷，保留实际八份Compose并追加新镜像覆盖，保持提交关闭，无构建/拉取/GPU/数据库恢复动作。新增8项、相关27项离线测试通过，覆盖实际候选、计划漂移、单次/未知结果、八份Compose及成功/失败/忙锁/回退门禁。部署审核单为中文，可能短暂中断内网API/视频；尚未获批或执行本次生产更新。

2026-12-13第7.1C⑳真实候选构建/CPU隔离试跑成功，㉑本地回执已核验：execution-fix-cpu-execution-8768a6419a314a4a860e0dad14f36105/cpu-trial-receipt.json，本地SHA 4e0cfb4a9e30276dad23d5b4283a812c6e84f05403f6cc38c7cc7ac4c73fe9e0，服务器原字节SHA（不含响应追加的remote_receipt）a12278477ff8aa61fec6e1bee83b1a60762dba4f5875f134349d7830c9cc9cb8。候选burnroom-app:v15-output-fix-31e5dd1fe86e，实际ID sha256:029a04c9b486eff245a411aecff9355a98c119e6a446e874d7fe40fb465e9ee1。耗时14.42秒，172份安装、75份冻结源码、真实CPU prepare、原场景目录拒绝和源指纹检查通过；备份和请求配置匹配。生产/输入未变，无GPU、数据库修改或服务重建。当前修复仍只在候选镜像，未上线；下一步固定该实际ID，准备仅app-server更新及受控应用回退的最终审核，生产切换与新GPU任务均需另批。

2026-12-13第7.1C⑱真实新备份完成并核验：execution-fix-backup-2b88f11f0f074c478a0de5f0386d9a6f/backup-receipt.json，本地SHA 8b4fdfa41da48457f2d3161ced5519d3534bc2d962e3373d1889a8299bbcc161、服务器原字节SHA fd9d85da9af3cc73380c802e9f737da6792a4f5391362d5f57caed2349d2558a；目录/data/zhaojy/burnroom-data/deploy-backups/20261213T020214Z-707572，回退标签rollback-20261213T020214Z-707572，29份保护文件和八份Compose。数据库dump仅格式检查，未恢复测试，不是全卷或完整镜像导出。运行镜像/Compose/源输入未变，未GPU/部署。

第7.1C⑲已绑定该备份，生成execution-fix-cpu-review-bb0938b42087400e8e09c1e175603162/plan.json，SHA 5db9a918477e3e41d1f45a80f51f4665751f66aca9c426e359987e4a5584159e；候选v15-output-fix-31e5dd1fe86e，包SHA b0854fffab7c7167d2b3d3cf11f8e7fd28c13d62e041a595923f78592aa2b0e8。新执行器保留原维护锁、备份/镜像/资源/生产不变检查，只更新白名单模块与真实CPU准备验收字段；默认本地计划。新增7项、相关37项离线回归通过。尚未批准/执行本次候选构建与CPU容器试跑，不包含生产切换或GPU。

2026-12-13第7.1C⑱：用户明确批准仅本次新备份。新增execution_backup执行器绑定cf54e68c审核SHA 5d7f0fc5c9950ac007d2a633860bec8417c7c27cf24e068994801b2aa51b8114、实际八份Compose、关闭回执和29份指定保护文件；复用已审核备份载荷，不改旧工具/旧批准。默认本地核验通过，只有--execute-approved-backup与--submissions-paused同时提供才SSH；独占执行标记、未知结果回执、不自动重试及原日志均保留。新增6项、相关26项离线测试通过。尚未执行真实新备份，等待用户终端输入SSH密码；不包含构建、部署、GPU或Git提交。

2026-12-13第7.1C⑰窗口已实际关闭：new-task-window-execution-f5ed17652c7e478b87f2b480dcdbf50c/window-receipt.json，SHA b19f6a67b77f191986e4ffad58471c2b3b89b189749a7b5f12e6f5e29cdbac49；镜像f9c73846不变，实际八份Compose末项为v15-window-8830b896c62b49e08228313d42b2f840/close.yml，render_enabled=false、无GPU提交/数据库修改。此前“仍开启”为关闭前快照，不再代表当前回执状态。

已绑定新关闭回执及最新失败任务4文件SHA，生成execution-fix-review-cf54e68c90604d21baa7277e150c415a/closed-bound-review.json，SHA 5d7f0fc5c9950ac007d2a633860bec8417c7c27cf24e068994801b2aa51b8114。仅新备份审核材料复用原备份载荷，精确绑定八份Compose、当前应用回退镜像，保护29份指定V1/V15及三次失败任务文件；不是全卷备份或数据库恢复测试。部署/回退命令模板现绑定实际八份Compose顺序，仍受新备份/CPU回执和独立批准阻塞。新增关闭回执拒绝回归后相关40项通过；没有执行新备份、构建、部署、GPU或Git提交，等待仅新备份的明确批准。

2026-12-13第7.1C⑰真实只读结果已核验：execution-fix-inspect-9f457f78d9f74bddb935649cabc2446f/runtime.json，SHA ce9e54d16fb1a6f999e001c664d29b624cdd6753f047e4acbcc55cb3d198c2bf。实际f9c73846镜像、八份Compose及172份安装通过；11份状态文件中无活动任务/异常状态，渲染进程0，最新失败任务仍failed。服务器窗口仍enabled（本地入口关闭不等于服务器已关闭）。此前已批准的close计划8fd137d5与当前执行器描述完全一致、SHA e28434da5ac0f518d6aa2ace2dd4f48809b292b517cde568d8386cb29cdc3ad6，尚无execution-requested标记；已准备同目录close-reviewed-window.ps1便捷调用原受保护执行器，未实际执行。下一步用户终端输入SSH密码安全关闭窗口，取得实际close回执后再绑定新备份/候选CPU审核，不重试失败任务。

2026-12-11第7.1C⑰：新增独立execution_review审核入口，保留旧审核工具及其批准SHA。已生成execution-fix-review-598ccd576b2348ff97d83f57049dac63：单文件room_v15_runtime.py候选包SHA b0854fffab7c7167d2b3d3cf11f8e7fd28c13d62e041a595923f78592aa2b0e8；审核单SHA 2cb6b7dd82e8ce1f167c2dc3e7199eedea977adf6b3c0c3fb4c98a6b5d77a02b。包含CPU真实prepare载荷、CPU/构建命令草稿及部署/回退阻塞模板，均不可执行；新关闭状态、新备份、实际候选镜像ID及CPU回执未绑定。CPU预算2核/4GiB/512MiB临时盘/180秒、无GPU无网络、数据盘只读；输出双份空间建议至少12GiB。当前仅发现旧enable回执，不能声称服务器窗口已关闭；已请用户人工SSH运行新--inspect-runtime，读取实际开关、7/8份Compose、活动任务、172份安装及失败任务4文件SHA。新增11项、相关37项离线测试通过。没有执行备份、构建、部署或GPU。

2026-12-11第7.1C⑯（仅本地修复）：真实任务20261211T085501Z_ade67a53已创建后在engine_preparation失败，0帧；用户提供的v15_engine.log明确为run_visual.prepare拒绝场景内movie-output，非火烟参数问题。此前CPU试跑只覆盖组包，未覆盖真正的引擎prepare。本地提交已关闭，原键、失败任务与窗口证据保留，不重放或换键。

适配层现将冻结包逐文件校验后复制至DATA_ROOT/v15-executions/全新execution目录，保留独占v15_execution.json关联原任务与配置签名；逐帧SHA校验后采集至原任务，终态采集日志并沿用原成果校验。冻结75文件、源资产、R3/V1及原输出隔离/GPU锁/NVIDIA检查均未修改。使用真实本地Room8副本直接调用冻结story18_prepare：原场景内路径仍被拒绝，外部路径CPU准备通过，源SHA不变；证据data/test-reports/v15-external-cpu-65b5b5afbbab4d4bac2670501d4755d2/acceptance.json。未运行Blender、SSH、部署、数据库操作或Git提交，不代表真实GPU链路验收。

相关任务/API报告/分镜/冻结基线共112项离线测试通过（V15专项31项，含9项新增及1项更新）；git diff --check通过。没有前端改动，不重复运行前端构建作为后端修复证据。

待办：复核并关闭既有服务器提交窗口（尚无关闭回执）；准备包含room_v15_runtime.py的全新补丁与CPU试跑审核，不复用旧候选/计划SHA。部署及新的GPU任务分别按范围审核。外部工作目录保留诊断/复现证据，不自动删除；工作区与任务副本约需两份输出存储，部署预算应计入。

第⑭项预先准备的close计划（仅本地未执行）：new-task-window-review-8fd137d51db143a7a6f4f12d51c15e6c/plan.json，SHA e28434da5ac0f518d6aa2ace2dd4f48809b292b517cde568d8386cb29cdc3ad6；绑定6c4166ab实际enable回执。只能在任务终态且锁/活动检查通过时执行，不得为了关提交开关中断运行任务。

第7.1C⑭窗口已开启并核验：6c4166ab回执SHA4cea074197bad52de18ae205947853c6e8a2651f0dd30a2c167a9fe0a79e4921，实际八份Compose、f9c73846镜像不变、GPU预检空闲（各卡45454MiB空闲/0%为当时快照）。实时GET确认V15固定契约启用、API无活动任务。已按授权启用本地V15及审核ID3d399322，R3本地仍关闭；单键保留文件尚不存在、未由助手POST或生成正式键。下一步用户在原浏览器刷新、确认一次独立18秒任务并单击提交；收到job_id后关闭本地入口，任务终态且安全条件满足再关闭服务器窗口。不得重跑enable。

第7.1C⑬审核准备完成：新增seven-Compose独立任务窗口（复用原维护/GPU空闲门禁，启闭时实际8份组合），绑定f9c73846补丁和旧键missing证据。前端增加审核ID下的持久单键/配置SHA保留、并发换键拒绝、已受理V15不可生成第二键；代理失败复用日志。本机开关未开启、正式任务键未生成。55前端单元、5离线浏览器、类型/Lint/构建及窗口/旧键相关21工具通过。最终计划new-task-window-review-6aca22dae2894bd58bf566c317bbcea2，SHA3d399322a7f24e9489a13424138ad9a8d91dcddb04f1b2a68db7172ea88ea17c。待明确批准同镜像环境窗口+一个新键/一次18秒V15任务+终态关闭，未GPU/部署/提交Git。见ROOM8_V15_NEW_TASK_REVIEW。

第7.1C⑫实际诊断：用户导出missing，origin为127.0.0.1:5173，原键SHA/payload均null；文件SHA98de5bff706c7861dab03020b445002a7235dd158fd986c8b5f2e2f5c2a1f8cd。真实API复核无活动项目任务，两条V15仍failed/0帧/api_launcher_failed，提交仍关闭。不能据此推断服务器索引不存在或证明原键归属，也不能将关闭网页当丢失原因。已保存missing-key-result-a1f9f156be9e4b5ea1aca148ccfd5c5f/review.json（SHA15fdb3b0b38885b3b3d60798c60d4107f4f49bf1a4e821572051a3a2db817bab），禁止重放旧键，未生成新键或提交。后续应按“原键不可用”准备并单独批准一次独立新任务及七份Compose窗口，不反复要求导出同一缺失记录。

第7.1C⑫导出按钮修正：移除依赖有效pending的禁用条件，允许当前浏览器无记录时导出缺失/异常/受限诊断，保留原存储、原键和服务器状态；CLI拒绝将非valid诊断当成旧键。51前端单元、5工具、1项浏览器下载专项及类型/Lint/构建通过。用户仍需刷新原浏览器并下载文件提供路径，实际索引核查未完成，无任务POST。

2026-12-11模型预览修复及7.1C⑫准备：真实GLB扫描材质transmission=1，网页现在为独立材质副本设0，保持原文件/纹理/UV/灯光/曝光。真实截图贴图明显恢复，前后证据room8-preview-fix-386228d7e2f54b7989e784dbbfae6fb2。48前端单元、4离线浏览器、真实live模型1项、类型/Lint/构建通过；4工具专项及相关16通过。新增网页只读导出旧键SHA/配置入口与七份Compose只读核对工具，生成confirm_render=false阻塞草稿6d6f7b3c。尚未取得用户原浏览器导出记录，旧键实际索引核对未完成，不能换键重发；待用户提供下载文件路径。提交仍关闭，无GPU/POST/生产变更。详见ROOM8_V15_PENDING_REVIEW。

2026-12-11第7.1C⑪网页只读复验完成：启动本地5173、用户恢复19000隧道后，三项真实Edge浏览器测试分别通过。核验11顶点/13内部点/门口32/历史22、GLB旋转平移缩放复位全屏、14点、3张检查图SHA、V1完整24秒播放/暂停/定位/Range206/下载SHA及1440/390响应式；无业务写请求或控制台错误。证据data/test-reports/room8-web-readonly-7addf11ad49448a895126fe4748cf476/acceptance.json，SHA44c399a814a7f8e86e54915c2683a58f947e8412f0cc5cbe43c44d8de86e222f，4张截图已独立保存。截图仍明显偏暗；包围盒内14/14不等于逐面空间核验。网页视频是V1历史对照；真实V15仍仅两条失败0帧任务，没有新V15视频。服务器/本地提交均关闭，无GPU/POST/部署/DB操作。下一步7.1C⑫核对用户浏览器旧提交键及真实任务证据，基于新七份Compose准备一次任务审核；本轮隔离浏览器测试不代表已读取用户原浏览器localStorage。

2026-12-11第7.1C⑩应用补丁部署成功已核验：首次执行7c562cd1回执deployed=true，SHA256 6d12c5f5b7d572db56c64118920198e2537bc09b5a7d9c9cbc763c214ff1ce6b；当前镜像burnroom-app:v15-launch-fix-2feac9d60729、ID f9c73846，实际七份Compose。172安装SHA及20项只读HTTP检查通过，GLB/3张检查图字节、空间/点位、V1报告/HEAD/Range核验；原输入不变，未回滚/GPU/DB修改。实时options确认总渲染/V15/私有根均关闭。后续FileExistsError仅为本地重复执行保护，不能删除标记或重跑。旧六份/原9d镜像预检不再代表当前运行态。下一步网页只读复验，并基于新七份Compose准备一次V15网页任务审核；先核对旧请求键，不盲目重发。

2026-12-11第7.1C⑨最终审核完成（未部署）：新增patch_deploy与惰性载荷，绑定实际f9c73846候选、CPU成功8af1a8a1、新备份f3514fce及当前六份Compose。仅应用切换、关闭渲染、全量安装/输入和只读API验收；失败时原锁与空闲/身份/备份门禁满足才仅回退应用。12项新专项、56项相关离线通过。最终计划launch-fix-deploy-review-f53b286ad2cc465788318aaea5a6b6f5，SHA abca9ad0792e759dc08450a26ffd52a6cd788b0359ac564de4200f264fc3e78e。尚未批准/执行应用切换，无GPU/DB/MinIO/Git操作；见ROOM8_V15_PATCH_DEPLOY_REVIEW。

2026-12-11第7.1C⑧真实CPU试跑完成：64743e5e回执SHA256 8af1a8a1ce1389a5f555f9ecc70248dfe56cdd8c97853351557d1c8839de8ed6已核对；候选burnroom-app:v15-launch-fix-2feac9d60729，镜像ID sha256:f9c73846f83f44759b2b9ada0a5c27ee6b17771208ceff18fa415710d58676ad。172安装文件、14保护输入、75冻结源、原嵌套隔离门禁、新assemble真实输入及432帧schedule通过；总阶段耗时1.865秒。生产/输入未变，无GPU/DB/服务切换。远端回执在v15-launch-fix-trial-ae22efc388da40ccbfccc63a9315ee9f目录。下一步7.1C⑨绑定实际CPU回执与新镜像ID，准备仅app-server更新及受控回滚最终计划，另行批准后才执行；不等于新网页任务或视觉验收通过。

2026-12-11第7.1C⑧：重复执行错误对应原标记00640e4f；首次实际在备份/基础镜像校验停止，未构建/启动CPU容器。发现本地回执CRLF SHA f3514fce被误用为Linux LF文件SHA，已分开绑定远端writer精确输出SHA f52f4302及原本地SHA，保留精确字节和JSON双校验，不改原文件/常量。相关44项离线通过。新计划31997db4，SHA ede39ce18edae5e3ee50a05f27c4e4bd48e30c8dc35325f3377f98ab8977bed2；旧标记保留，新计划未执行，沿用仅一次CPU阶段的既有授权，无GPU/生产切换。

第7.1C⑧审核准备完成：新备份f3514fce绑定当前六份Compose及76223ac7候选；新增patch_trial与惰性载荷，默认仅计划，显式批准/暂停/计划SHA才SSH。原锁、备份全产物/标签、候选白名单、CPU限额和生产前后不变检查齐备；9项专项及相关共43项离线通过。最终计划launch-fix-cpu-review-1e46732a4fc943269ea61dddab786ee3，SHA479f03a448aa60fbf3d91881686cb470951917f5140f5a14c42d35a27ab05b9d。当前未构建/试跑/部署，需单独批准仅CPU候选构建与一次隔离试跑。见ROOM8_V15_CPU_TRIAL_REVIEW。

第7.1C⑦新备份已完成并核验：launch-fix-backup-32c38198800f47b1af9870d666b7fef1/backup-receipt.json SHA256 f3514fce341c1c04988f26aa98661d1e8ee09526cd106158f298f8ced67af2a8；六份Compose逐项匹配，25份选定保护文件。远端备份20261210T151903Z-203298，回滚镜像burnroom-app:rollback-20261210T151903Z-203298，数据库dump仅格式检查、未恢复演练；不是全卷或完整镜像备份。回执确认应用/Compose/输入不变，无GPU或服务重建。下一步7.1C⑧绑定此新备份审核CPU候选构建/隔离试跑；当前未执行，不含生产切换授权。

第7.1C⑦：用户批准仅新备份。新增room8_v15_patch_backup，绑定668f55ce材料及其全部文件/当前六份Compose，默认本地校验，显式双标志才SSH执行已审核备份；单次标记、防盲重跑、未知结果保留及回执至少25文件/六份Compose匹配。6项专项通过；真实备份仍待用户终端执行，不包含CPU、部署或GPU授权。

第7.1C⑥离线验收：115项相关后端/工具通过。本轮最终材料为launch-fix-materials-197e07e2958e482b8a4b65fae1fedf95/materials-review.json，SHA256 668f55cef4204683be6b7f3104e17403458d0d6ea9b63faef4cefe3d20ac7012；仅本地准备，下一步先批准新备份，之后再审CPU试跑及最终切换，不自动扩大授权。

第7.1C⑥材料准备：新增patch_materials与惰性v15_patch_cpu，生成新备份请求/载荷、CPU构建及隔离命令、关闭image覆盖和六份Compose部署/回滚模板。绑定8d5e2a4b只读报告、1ba592b2关闭回执和76223ac7单文件候选；新备份纳入两条失败任务的6份指定文件，选定总数至少25，不是全卷/全V15缓存备份。CPU计划2核/2GiB/256MiB tmpfs/180秒、无网络无GPU、只读真实输入及临时同构目录；部署模板executable=false，待实际新备份与CPU回执。未远端备份/构建/试跑/部署。详见ROOM8_V15_PATCH_EXECUTION_REVIEW。

第7.1C⑤只读复验通过：launch-fix-inspect-8d5e2a4b677f435da908c4deb3bf75ab/runtime.json，SHA256 e88a559cfde087d8ffd2bde669fa2a9ce04eb107bf2349aa248674ec5dd36775。当前镜像及六份Compose匹配；检查10份状态，活动任务0、无效状态0、渲染进程0，14份保护输入通过，数据盘剩余16190222360576字节。此次只读，无远端写入或渲染；不是持续空闲/GPU空闲保证。下一步准备绑定此证据的新备份、CPU隔离试跑及六份Compose部署/回滚材料；尚未备份或部署补丁。

第7.1C⑤第二次预检：1bd722d0在container_activity_and_inputs阶段返回127，说明已越过镜像/六份Compose校验，容器命令未成功执行。新工具错误使用python别名；已改成既有成功window载荷相同的/usr/bin/python3，不猜测新安装路径、不安装或创建别名。补丁预检12项及窗口9项共21项通过，含绝对解释器、base64参数、127脱敏及不重试回归。错误摘要现在直接附在CLI异常中，仍待用户终端复验；未远端重跑或修改服务。

第7.1C⑤只读预检修正：f3140c84仅记录ValueError，原报告不能定位具体失败阶段。静态核对确认新检查器错误地将清单送stdin，而复用ACTIVITY_PROBE要求argv[1]的base64清单；已修正调用，新增失败阶段、固定错误码、退出码和脱敏输入错误信息。11项专项通过，覆盖真实载荷控制流、参数传递、运行身份漂移、输入失败和活动任务仍拒绝；不删除保护、不重跑服务器。候选单文件补丁不受检查器修正影响，仍待用户终端只读复验。

2026-12-10第7.1C⑤：切回feature/room8-v15-web-flow并apply此前stash（备份保留），修复代码已恢复。关闭回执1ba592b2及其SHA已绑定；新最小候选76223ac7仅替换room_v15_service，镜像拟v15-launch-fix-2feac9d60729，尚未构建。103项后端/工具、46项前端单元、类型/Lint/构建通过，75冻结源未改。新增patch_review默认本地打包及显式SSH只读检查，不具备部署入口。需当前六份Compose只读复核、新备份、CPU隔离验收及新部署/回滚计划，不能沿用旧四/五份执行计划。未部署/渲染/提交Git。见[最小补丁审核](ROOM8_V15_LAUNCH_FIX_REVIEW.md)。

2026-12-10第7.1C启动失败核查：窗口3f2f641b已成功开启。真实GET历史发现20261210T113540Z_6d208a7e和20261210T113542Z_5d16e44c两条V15失败记录，均0/432帧、api_launcher_failed；后者报告error_type=ValueError、phase=api_launch。未读取到远端异常正文，不能宣称已取得服务器堆栈。本地已复现：冻结packager禁止在points所在scene内输出，而API原先在scene下job/packages打包；原幂等索引又在组装之后才落盘，组装失败后同键可再次预留任务。修复仅在本地：临时隔离打包再复制到新任务，创建任务后先落幂等索引，新增真实packager与失败重试/日志回归；83项相关后端、11项前端提交测试及类型/Lint/构建通过。本地V15提交已关闭，未修线上或重试。已绑定实际enable回执生成安全关闭计划；补丁上线需新的变更审核，旧开启/部署计划不得重跑。详见ROOM8_V15_TASK_REVIEW。

2026-12-10第7.1C准备完成：新增受控任务审核与环境窗口执行器，绑定已部署镜像、五份Compose、新备份和输入指纹；默认只生成计划，不SSH或提交。相关131项及专项13项离线通过，前端45项单元、4项浏览器、类型/Lint/构建通过。已实现同资产技术完成V15视频优先选择，历史V1明确标注。尚未开启服务器/本地提交、未运行新GPU任务；需单独批准环境窗口、一次固定V15任务和终态后安全关闭。范围及预算见[第7.1C审核单](ROOM8_V15_TASK_REVIEW.md)。

2026-12-10第7.1B网页只读验收完成：真实浏览器3项通过（空间摘要、V1任务/播放/Range下载、GLB/点位/检查图/响应式）；无业务写请求和控制台错误。修复成果页JobReportPanel的React key属性展开警告，本地类型/Lint、43项单元和生产构建通过。只读开关保持、未创建GPU任务；模型预览截图仍偏暗，未宣称视觉质量/逐面点位对齐通过。证据见frontend/test-results及ROOM8_V15_WEB。下一步7.1C受控V15任务准备与单独批准，尚未启用渲染或完成新视频网页闭环。

2026-12-10第7.1B实际部署成功已核实：本地app-update-8f574d9fab8e44f8a3fc0d5a71741695/deployment-receipt.json通过successful_receipt核验；13:56（UTC+8）完成，镜像burnroom-app:v15-web-359bb469cd08，ID sha256:9d276a88e00844438dee5c6143963b13d48ab0eb10242680d720d45164102de0。用户后续只读诊断9ff72332与该镜像及第五份Compose匹配；随后的f8c3a665执行因仍绑定旧镜像而在切换前拒绝，并非部署失败需要重跑。成功回执记录options/sources、V1任务、空间摘要/report、点位/资产200，视频HEAD200/Range206，GLB和3张检查图实际字节SHA通过。原输入不变、无回滚/GPU/数据库修改。禁止重跑旧部署/旧镜像预检，不重写历史绑定放行。下一步网页端只读验收及7.1C任务启用方案，GPU仍未授权。

第7.1B权限阻塞修正：用户批准应用更新后，第一次在切换前PermissionError停止；84097af0只读预检确认root所有0644维护锁可读不可写。执行器改为只读打开同一现有inode并取得原LOCK_EX，未改远端权限或绕过锁。36项离线通过，新计划SHA bcbb3c523063b1a0f070966cac0f3ef2b383350d83ad171305abaa7c6f411c30；旧计划失效，等待用户终端执行更新命令，GPU仍关闭。

2026-12-10第7.1B执行器本地收尾：新增room8_v15_deploy/v15_deploy_payload及17项专项，绑定候选8f1d3bf3、新备份198b547c、实际4份Compose和回滚镜像；宿主机持原GPU锁，CPU检查后仅重建app-server、关闭两项提交、只读验收，安全条件满足才回退。发布/备份/部署共36项离线通过，未执行远端操作。最终计划app-update-review-0586ac76ebde4f23a8e9ca79cd4633c8/approval-plan.json，SHA b40ef4911f321409c2cc4867992c7df3b92d51f1cebfec84cf24fca9687f1c48；任何输入/执行器变化使计划失效。扩大回归既有失败继续单列，不称全绿。详见ROOM8_V15_DEPLOY_REVIEW。下一步仅申请app-server更新及受控回退批准；GPU仍关闭。

第7.1B新备份绑定完成：backup-request-0f126b9a85f0473481da5ed88b582cf0成功，远端备份20261209T154746Z-4191931；实际回滚标签burnroom-app:rollback-20261209T154746Z-4191931。本地binding.json已交叉核对回执/请求、预检、4份Compose SHA、旧镜像ID、回滚覆盖SHA及候选tar。未执行部署/回滚或远端重查，仍待受保护执行器离线验收和单独应用更新批准。详见ROOM8_V15_BACKUP_REVIEW。

第7.1B仅备份待批准：真实预检61bf2007取得4份Compose SHA、唯一postgres与pg_dump16.15。新增room8_v15_backup及静态payload，绑定该回执SHA、旧镜像和14份输入；默认计划模式、不连接SSH。备份/发布专项19项通过。执行将保存新应用/数据库dump/4份Compose/19份指定Room8-V1-V15文件及旧镜像标签，复核前后状态；不部署、渲染、恢复DB或操作MinIO，完整V15帧归档仅保留原位。详见ROOM8_V15_BACKUP_REVIEW。尚未执行真实备份，待明确批准和提交暂停确认。

第7.1B准备：真实只读预检af20e658通过，实际4份Compose/旧镜像、8份私有输入、Room8资产及边界已核验；未备份或部署。已生成maintenance-review-0d27e9692067424e819c6d575fa553f4的本次中文审核材料与精确Compose命令数组，绑定预检文件SHA及候选tar SHA。因缺4份Compose内容SHA、数据库备份工具核验及新备份回执，最终放行仍阻塞；补充只读探测后才适配受保护备份/部署/回滚执行器。未运行旧版固定环境脚本，未启动GPU、修改DB或提交Git。见ROOM8_V15_RELEASE_REVIEW。

2026-12-09继续第7.1A：用户已提交357de52f，包含V15独立运行目录及后端适配。审核工具修正为仅复制完全匹配冻结SHA的原字节，不做LF/CRLF转换；43份来自Git blob，32份来自已核验工作区。新候选burnroom-app:v15-web-359bb469cd08在本地生成，172份文件解封SHA、75份冻结源、正式SQL/引擎、API CPU导入均通过，未在服务器构建。专项134项通过；扩大后端/部署233项中217通过、11失败、4错误、1真实DB跳过，既有SQL/R1字节及PowerShell策略阻塞未改。测试TEMP根路径规范化修正不涉及生产/冻结源码。中文包路径、SHA、备份/部署/回滚条件见[发布审核单](ROOM8_V15_RELEASE_REVIEW.md)。当前未部署、备份、GPU渲染或提交Git；下一步先新一轮远端只读预检，再审核7.1B，之后单独批准7.1C。12月15日前优先Room8真实闭环，滑块和新模型能力按后续独立阶段推进，不提前宣称完成。

2026-12-09第6项完成本地网页适配：V15固定18秒/24fps/1280×720/432帧、5秒切镜，来源取实际sources，独立开关、配置确认、原键恢复与重复点击保护；保留R3测试档。任务页接入第5项报告，显示配置SHA、实际阶段、技术分项、独立人工记录、资源/错误与有限事件，区分原提交和报告请求ID；报告失败或视频invalid即撤回播放下载，不使用旧列表URL补位。类型检查、Lint、43项单元、4项隔离浏览器与生产构建通过；三维分包约1MiB提示仍在。测试夹具不代表真实API/GPU或媒体验收。未部署、改实际env/数据库/MinIO、执行GPU或提交Git，75份冻结源保护仍保留。下一步为第7项发布与联调审核；详细操作及当前边界见[ROOM8_V15_WEB](ROOM8_V15_WEB.md)。以下第4/5项记录保留为历史阶段。

2026-12-09 第5项任务详情/报告完成本地实现。新增GET /api/room-jobs/{job_id}/report（scene_code命名空间、Room8），兼容历史R3与后续V15 API任务；只读配置、进度、技术证据、独立人工记录、视频校验、有限资源/错误/操作事件，不查DB、不重渲染、不改任务或历史回执。保留旧查询/视频默认校验，报告读取对损坏视频给出invalid且不发布URL，原播放接口仍拒绝。真实POST request_id及选中layout_version_id只在新记录中保存，报告将submission与本次report_request区分；旧字段缺失不推造。V15协调器增实际phase、有限失败码、任务范围公共日志及绑定签名的validation_report，复用原状态机与引擎，不改冻结视觉源。人工记录默认not_recorded；只读识别绑定本job/配置/视频的visual_review.json，姓名/notes不公开、identity_authenticated=false，不提供写入接口、不授予GPU或B2权限；旧R3审批不自动移用。

第5项新增20项报告专项，连同第4项V15/R3及相关引擎回归共150项通过；75份冻结源核验通过。全后端报告data/test-reports/job-report-backend-final.json：204项，197通过、3失败、3错误、1真实DB opt-in跳过；仍为既有SQL/R1 checkout换行字节及PowerShell策略阻碍，未改受保护文件、常量或Git/系统设置。另在一次性临时夹具中使用Git已批准SQL/R1字节、仅子进程执行策略，实际构建/解包后导入并核验report路由及缺任务404，通过；报告data/test-reports/job-report-isolated-canonical-package.json。不代表工作区全回归或真实服务/GPU验收通过。新服务已登记后端/build清单，新增报告契约见docs/ROOM_JOB_REPORT.md。

本轮未部署、提交真实GPU、改DB/MinIO或历史成果、提交Git、开发B2；原V15实验归档未伪造成API任务，真实V15报告仍待受控联调。下一步为第6项网页接入任务详情/报告与V15提交闭环；当前前端尚未修改。

2026-12-09 第4项V15任务API适配完成本地实现，分支feature/room8-v15-web-flow。POST /api/room-jobs新增v15/story18/storyboard与固定baseline_id组合，18秒/24fps/1280×720/432帧、5秒切镜，不接受自由参数/路径或旧R3审批；旧R3字段、幂等指纹与正式档规则保持。独立ROOM_JOB_V15_ENABLED和服务端私有输入目录默认未设置，沿用全局关闭策略；options新增profiles.v15但不公开目录。新服务在原GPU锁内检查登记来源、75份源/8份私有输入、资产/点位/candidate SHA及原预检，建立新job/签名包/幂等索引，父锁释放后通过原go/PID交接异步运行，不等待成片才返回。协调器只调度冻结story18_runner，复用其锁/设备/NVIDIA/资源/指纹检查，读取实际frames.jsonl适配既有状态，全部视频证据通过后发布独立MP4。GET/HEAD视频Range和无DB历史读取沿用现有接口；新任务人工审核仍not_recorded。完整报告接口与前端V15适配尚未实施，见docs/ROOM8_V15_API.md。

新增20项V15后端测试，连同41项旧任务API及69项相关引擎/冻结回归，共130项通过；进程/SQL/GPU均为替身，不是真实API或GPU验收。75份冻结源核验仍通过，实验代码/配置、R3/V1、SQL及预设未改。仅测试夹具处理Windows TEMP 8.3别名、按原SHA恢复到临时打包字节后验证，不改生产路径保护或批准常量。扩大后端报告data/test-reports/v15-api-backend-final02.json：184项，177通过、3失败、3错误、1真实DB opt-in跳过；已只读确认SQL/R1工作区CRLF与Git已批准LF文本一致，以及PowerShell执行策略阻挡打包，未修复受保护文件或改系统/Git设置。另在一次性临时夹具中使用Git已批准SQL/R1字节和仅子进程ExecutionPolicy，通过实际后端打包/解包导入及缺V15源时能力关闭检查；不代表工作区全量回归通过。两份新服务登记到后端清单/build.ps1，实验目录未自动加入生产包。

本轮无提交/push、部署、真实数据库/MinIO操作、GPU任务或网页改动。V15实际服务开关/私有输入部署、迁移入口GPU回归和浏览器闭环仍待后续审核；不自动进入B2。下一项为第5项任务详情/运行报告契约，之后第6项网页适配。

2026-12-09 用户确认V15当前视觉版本并批准只做第1—3项。第1项：新增公开指纹清单configs/experiments/room8_v15_baseline.json（75份源码/预设、8份私有输入），单独记录用户确认，不改原visual_approved=false回执，不宣称导师认可。162份本地证据副本保存在data/archives/room8-v15-18s/v15-f7816a9b38c94031bcf53693b61213b8。远端583份原文件及全部432帧已持久归档到/app/data/archives/room8-v15-18s/archive-cc9a67e8ceda462c89f410c918ff264d，原输入未变，视频与原回执SHA及trace复核一致，本地另存remote-archive-receipt.json。实际挂载由只读inspect核验，首次期望少app-data层导致安全停止；修正限定值后完成复制，不改挂载/原文件/数据库/服务。

第2项：已创建并切换baseline/room8-v15-18s，分支起点95cbcb7；工作期间外部提交1eedff0已保存大部分源码，Codex未执行commit/push/tag。最终挂载修正、指纹、测试与文档共9份变更尚待用户补充提交；之后再从实际冻结提交创建feature/room8-v15-web-flow，避免遗漏未提交V15。第3项：成功运行worker原字节提取到experiments/blender_story18_worker.py，runner提取到experiments/story18_runner.py且仅替换prepare导入，新包装器在签名前保持原staged六份保护；通用planner和R3常量未改。新增CPU打包/归档CLI不依赖out脚本，私有输入显式路径+SHA提供，重Clone不包含模型或视频。新包approved=false，不能启动渲染；隔离目录冷启动验证75份源、原引擎保护路径、432帧契约与授权拒绝。68项相关离线测试通过（新增10项），迁移入口尚未再次GPU验收。本轮无新增渲染、部署、DB/MinIO/API操作，不进入第4—8项或B2。基线说明及提交范围见docs/ROOM8_V15_BASELINE.md。

2026-12-09 V15 movie-03真实18秒短片执行成功，exit_code=0、inputs_unchanged=true、full_decode_passed=true。取回目录release/out/room8-story18/movie-03/download，161份附件SHA核验一致；432帧全局时刻/进度与动态双时钟/实际机位记录一致，120帧4.958333秒仍局部、121帧5秒切总览；末帧17.958333秒，12—18秒144帧PNG指纹互异。9个CPU场景生命周期时刻通过，解码日志为空；MP4为1280×720/H264/yuv420p/24fps/432帧/18秒，2276276字节，SHA 1f4fd165f52323c0a28c0c261c95fc25ddc94225b564cf889e413fa83ab3bfd2。主执行4696.622秒（约78分17秒）；4395次采样中RSS峰值753197056字节、GPU总占用峰值1902MiB，均非瞬时峰值或进程专属GPU用量。

已查看3秒、5秒、12秒与末帧实际PNG：初期存在可辨火舌与烟羽，5秒总览仍为局部燃烧，12秒与末帧为连片大火及顶部黑烟；后期未见整体熄灭。尚未依据完整播放确认过渡自然性及节奏，visual_approved=false，待用户观看成片。文件movie-output/a2-16b7d958118e4aa48acd95c51807aa30/room8_story18.mp4；未追加GPU、修改火烟参数、部署或提交Git。

2026-12-09 V15 movie-02真实执行在首帧前失败：只读GPU/资产预检通过，Blender日志报AttributeError: module 'experiments.blender_visual' has no attribute 'composition'，发生在blender_story18.apply(0)绑定阶段，未生成PNG；不是SSH密码或GPU占用问题。实际composition由冻结构造器局部导入并捕获在闭包中，不是该模块属性。修复独立适配器：构建前临时绑定真实所属visual_composition.composition以供闭包捕获，退出即恢复；取消不存在的模块属性绑定，原火烟源及材质不改。新增构造闭包/0、9、18秒及倒序求值/构造异常恢复与关联日志回归，58项相关离线测试、4项执行包检查通过，尚未完成修复后的真实Blender验证。

已冻结新包release/out/room8-story18/movie-03，仍使用release/out/room8-story18.py --execute-approved-story18；保留movie-02失败日志、防重标记和原包，不续跑或修改旧签名。获批输出规格18秒/24fps/1280×720/432帧、火烟风格和资源阈值不变。新worker在首张GPU渲染前先做CPU场景生命周期检查（含切镜前后、12秒、18秒及倒回0秒），检查闭包/时钟/机位，不追加GPU样帧；失败仍立即停止。尚未重新SSH执行，不部署或提交Git。

2026-12-09 用户认可V14预览效果但认为传播太快，批准按18秒脚本生成短片。新增V15独立时钟/场景适配器/432帧契约与关闭授权的源配置，不改冻结火烟源、材质图、原始资产或R3/V1。视频0—2秒初期烟雾，2—5秒局部小火，5—12秒扩张，12—18秒持续大火；5秒切既有总览。进度映射(视频秒→旧V14秒)：0→0、2→1.5、5→4、12→8、18→12；材质噪声、火舌形变按视频秒运行。烟源启动时刻按逆映射延后，烟团发射间隔/上升速度/扩张/寿命仍用实际年龄；顶层与侧缘积烟激活按进度秒。独立场景仅移交旧EffectFlow/EffectNoise两条材质时钟曲线的控制权，遇到其他动画拒绝删除；不是全片慢放，不重复缓存或静帧。

执行包release/out/room8-story18/movie-02已冻结，入口release/out/room8-story18.py --execute-approved-story18；仅18秒、24fps、1280×720、432帧（末帧17.958333秒）、64采样、96体积步/tile=2，原GPU锁/活动任务/设备与输入SHA/NVIDIA验证、资源采样、关联日志、FFmpeg/ffprobe完整解码保留。4线程、3小时停止上限、RSS8GiB/GPU总占用4GiB/输出5GiB阈值，启动需5GiB空闲；按前一预览实测粗估1—2小时，非耗时保证。56项相关离线测试及4项执行包检查通过；真实输入CPU烟团检查至18秒通过，不代表Blender/API或新时间线视觉已验收。movie-01为未执行准备包，movie-02补齐旧12秒材质时钟移交后冻结；尚未SSH或启动GPU，需用户终端输入密码。不部署、提交Git或追加其他渲染。

2026-12-09 V14 4秒过渡预览真实执行完成：release/out/v14-preview/clip-02/download内147份附件SHA复核一致，48帧请求与全局4—7.916667秒时间表一致、48个PNG指纹互异，5.5秒/7秒火体网格SHA与此前实际样帧一致，总览机位逐帧一致、原烟场标记保持。MP4为H264、960×540、12fps、48帧/4秒，远端完整解码通过；视频SHA d0cd255adc7ec05b15ffba32fe7c707c1778b75e65db57e07c70cdb5efbb02c2。执行总560.791秒，逐帧render调用合计293.956秒；517次资源采样中RSS峰值708603904字节、GPU总占用峰值1476MiB（非进程专属或瞬时峰值）。视频位于movie-output/a2-c0b6606636dc43ed8e956e87501dc726/v14_transition_preview.mp4。已查看取回的5.5/6/7.916667秒PNG，燃烧范围逐步扩大、后期恢复连片大火与黑烟，但中期仍有较直的火场侧面；尚未据播放进行动态自然性验收，visual_approved=false。等待用户观看短片确认传播是否仍生硬，不自动追加GPU或完整12秒片，不改参数/部署/提交Git。

2026-12-09 用户要求先做短片试验，已冻结V14独立预览包release/out/v14-preview/clip-02，入口release/out/v14-preview.py --execute-approved-preview。仅截取全局4—8秒，4秒/12fps/48张独立渲染PNG、960×540、64采样、96体积步/tile=2；实际采样4—7.916667秒，编码时长4秒，不循环静帧。已确认火焰/黑烟/总览机位及底层配置源字节不变，逐帧绝对时间求值；在5.5秒、7秒核对主火体网格SHA与V14实际样帧一致。复用原GPU锁、活动任务/设备/输入校验、NVIDIA渲染器验证、FFmpeg编码/完整解码和关联日志；独立48帧契约不放宽原288帧正式片契约。4线程、15分钟总执行上限、RSS 8GiB/GPU总占用4GiB/输出2GiB阈值，失败停止且保留防重标记。48项相关离线测试及4项执行包检查通过，不代表动态视觉通过；尚未SSH执行，需用户在终端输入密码。clip-01为未执行准备包，clip-02统一整数/浮点秒字符串后冻结，确保7秒指纹检查实际命中。未生成视频、未部署或提交Git。

2026-12-09 V14 5.5秒/7秒两张真实样帧完成：candidate-02 rendered=true、exit_code=0、inputs_unchanged=true，23份附件SHA一致，总54.306秒，单帧调用约6.636/6.948秒，机位均Story_overview。新到达场body网格指纹、27个引导位置根部时刻、原烟雾计数/时间、过渡材质及渲染时钟均按预期通过；5.5秒早期/参考各50%，7秒仅参考火体。7秒记录早期生成13组但render启用0组，参考生成/启用均11组，未把生成数伪称可见数。原图release/out/v14-guided-stills/candidate-02/download/outputs/a2-889d7b04e29f4e64bebb9351a0cf274a/key-5.5s.png与key-7s.png。

已观察画面：新引导场确实改变中期覆盖，5.5秒为局部扩张火场、7秒为较大连片燃烧，原黑烟保持。5.5秒前沿仍有较直切面，不能宣称斜面/生硬传播已完全解决；静帧不证明前沿运动与火舌可见出现逐帧自然同步。visual_approved=false，等待用户看图；不自动生成预览片/全片、不追加GPU、部署或提交Git，9秒已确认图及历史资产不变。

2026-12-09 用户要求开始渲染V14中期样帧，按上一阶段核验目标限定为5.5秒/7秒两张Combined，已准备release/out/v14-guided-stills/candidate-02及release/out/v14-guided-stills.py --execute-approved-guided-stills。960×540、64采样、96体积步/tile=2、4线程、180秒总超时，无视频/其他时刻。以已真实核验的V13四帧包为父包，加入受快照SHA保护的V14配置/适配器；原火舌/材质/黑烟/机位源字节不改。逐帧核验新到达场火体网格SHA、过渡权重、27个引导位置的根部就绪时刻、原烟雾计数/时序、渲染后时钟和机位。对象生成数量与render启用标志分开记录，均不等同像素可见性；修正该记录标注后冻结candidate-02，candidate-01为未执行准备版本。保留原GPU空闲/任务预检、锁/指纹/NVIDIA验证及失败停止。34项相关测试、4项执行包离线检查通过，尚未启动远端，等待用户终端输入SSH密码；不追加GPU任务、不部署或提交Git。

2026-12-09 用户要求贴地蔓延沿时间轴后续火舌位置推进，并与火舌生成同步。新增独立V14 guided_fire_timeline/blender_guided_timeline及配置，不修改R3/V1或已确认V13源。沿原火舌时间先后构建Room8边界内四邻域引导路径，旁支连接到该路径；每个网格均有严格更早的父节点，仍只有22号初始种子。贴地/主火体与早期、参考火舌共用同一火焰到达场；火舌启动取其根部插值网格四角最大到达时间，不在未连通远处单独点火。旧时间顺序只是引导，已提前经过的位置按实际前沿重新排表并记录，不为了保留旧秒数再次点火。最终绘制形状/根部缩放可能使实际可见火舌晚于该阈值，需真实核验，不能把CPU时间表等同逐帧可见性。

真实输入CPU报告release/out/v14-guided-front/plan-38141015c5b74c79a56fabfb64625102/report.json及bindings.json：27个引导位置（早期15、参考12），9个位置已被较早路径经过，单源父链检查通过，全部火焰网格到8秒就绪；9秒主火体float32网格SHA与已确认真实9秒图一致。构建适配器仅在隔离Blender场景构建期间临时绑定新火场/固定火舌布局，原黑烟构建明确传入旧场，绑定在正常/失败退出时恢复；无需改冻结渲染源或GPU安全检查。34项相关测试通过（新增8项），含父链/顺序重排、共享根部时刻、黑烟原场、9秒主火体不变、构建绑定恢复及关联日志。尚未生成新GPU执行包或运行Blender，不宣称斜坡/生硬边缘已消除；下一轮需在新适配器下用少量中期真实样帧检查方向/可见时间与自然程度，不提交Git。

2026-12-09 V13四张过渡样帧真实执行完成：candidate-01 rendered=true、exit_code=0、inputs_unchanged=true，25份取回附件SHA一致，总70.687秒，3.958333/4/5.5/7秒单帧调用约3.377/2.496/5.804/7.000秒。渲染后48帧+0.5子帧、49/67/85整数帧及时刻/烟时间核验一致；前一张Story_ignition，后三张Story_overview，逐时刻火体float32网格SHA、实际材质/密度/发光、权重均通过既定预期。证据release/out/v13-transition-stills/candidate-01/download/outputs/a2-c863290433d6467f87c9f4850d62e635内四张原始PNG。

已查看真实画面：3.958秒为局部上冲小火，4秒总览仍是同一早期小火状态；5.5秒出现扩展中的较大火场，7秒为大片连片大火及上方黑烟。中段未观察到整体熄灭或明显亮度塌陷，无V12浅白幕墙。4秒切总览导致火源像素尺寸明显缩小，需要用户审查构图衔接；静帧不证明连续播放时的运动平滑、增速或遮挡变化自然。visual_approved=false等待用户看图，未据此自动生成预览视频/12秒全片，未追加GPU、部署或提交Git。已确认9秒图、火烟源及历史基线保持不变。

2026-12-09 用户明确批准过渡样帧，独立执行包release/out/v13-transition-stills/candidate-01及release/out/v13-transition-stills.py --execute-approved-transition-stills已冻结，仅3.9583333333333335/4/5.5/7秒四张960×540、64采样、96体积步、tile=2、4线程、180秒总超时，无视频或额外帧。以已核验9秒实际包为父包，仅派生staged worker与四时刻配置，V13火烟算法/材质/机位源码保持字节一致；新worker使用frame_set(integer,subframe)处理切镜前半帧并在渲染后核对actual_seconds/smoke_seconds。每时刻分别预计算早期/参考火体的float32网格SHA、预期材质密度/发光及过渡权重；烟时序期望来自明确标记的CPU绝对时间求值，不作为伪造API/任务响应。保留原GPU空闲/活动任务预检、锁/NVIDIA、输入SHA、四图数量与机位验证。26项相关专项及4项执行包离线检查通过；真实GPU尚未执行，等待用户终端输入SSH密码。旧9秒执行包和防重标记保留；失败停止、不自动重跑，不部署或提交Git。

2026-12-09 用户要求检查早期小火到V13已确认9秒大火的过渡。完成真实输入CPU诊断release/out/v13-transition-check/audit-6178dddc85704ae7891e41b6d7bb1a2c/report.json，原渲染源码/配置/9秒回执SHA未变；26项相关测试通过，新增重复中间帧/倒序跳帧/4秒及7秒权重边界检查。3.958333秒与4秒均为早期100%/参考0%，5.5秒为50%/50%，6秒约25.93%/74.07%，7秒后为参考100%；9秒CPU火体网格指纹与实际已确认图一致。相机在4秒准确切换而不重置全局时间；早期可生成火舌组3/4/5.5/6秒约1/3/11/12，7秒后早期对象隐藏、原参考火体持续求值。

检查尚不能替代视觉验收：同时缩放密度和发光不保证中间画面等亮，需检查5.5秒是否偏暗或双层叠加。切镜前末帧3.958333秒对应原12fps场景第48帧+0.5子帧；旧静帧worker的round(seconds*fps)只在先前整数时刻正确，未来过渡样帧须在独立staged worker使用frame_set/subframe并核验渲染后实际秒数，不修改冻结旧worker或误取4秒。建议最小真实复验仅3.958333/4/5.5/7秒四张960×540、64采样；本次没有得到新增GPU明确授权，没有执行渲染或声称过渡视觉已通过，未修改已确认火场/黑烟，不提交Git。

2026-12-09 V13仅9秒Combined真实核验完成：candidate-02执行rendered=true、exit_code=0、inputs_unchanged=true，22份附件SHA逐份一致，总39.951秒、单帧调用8.197秒，机位Story_overview。实际body网格float32/面序SHA 8de2f5631af420e7f1c7cc5a5fe351915aaa2a029cadb3b9f39d2f4890233273与参考期望一致，A2_CF_body绑定、密度约1.1、发光8，reference_weight=1/early_weight=0，无V12对象，当前V09黑烟时序校验通过。原图release/out/v13-nine-still/candidate-02/download/outputs/a2-e9afab5275f24473bf9fcdae34801e7e/key-9s.png。图像已恢复大片相连的橙黄燃烧主体与局部火舌，上方为当前较浓黑烟；相比用户V08参考，部分顶部/中央火舌受新黑烟遮挡，不能宣称像素一致。技术恢复通过，visual_approved=false，等待用户确认是否作为后期定版；早期/4—7秒过渡尚无真实复验，不自动生成视频或追加GPU，不部署/提交Git。

2026-12-09 用户批准仅一张9秒Combined核对。独立执行包release/out/v13-nine-still/candidate-02及release/out/v13-nine-still.py --execute-approved-nine-still已冻结：9秒一张、960×540、64采样、96体积步、tile=2、4线程、180秒上限，无视频。使用原参考大火＋当前V09侧缘黑烟，不加载V12模块。保留原GPU空闲/任务预检、锁、输入SHA及NVIDIA验证；新快照在签名前加入V13/原V08配置保护，worker校验9秒reference_weight=1、early_weight=0、原A2_CF_body实际绑定/密度1.1/发光8，并以float32顶点及多边形序列SHA对照原几何，避免只凭状态字段认定恢复成功。烟时序期望引用原9秒真实回执。早期55组排除仅为未来过渡阶段约束，本次晚期恢复原参考火场，不把旧V11低位落位子集误称为后期完整布局。25项相关专项与4项执行包离线检查通过，当前尚未启动GPU，待用户终端输入SSH密码。candidate-01为未执行准备版本，candidate-02修正标记字段后冻结；不删除旧标记、不自动重跑、不部署或提交Git。

2026-12-09 用户明确指定111111.png中的连片火场，烟雾保留当前方案。桌面文件SHA 0654d5a483626fb4aaf1572d5fa068d27a08165c733c44cd7d9594f9510a7691，与release/out/v08-black-smoke-review/cd9-01/D/outputs/a2-ab59312ebafd45af80bb7807d4eb35dd/key-9s.png完全一致。V08与当前V09侧缘预设差异仅在烟雾扩展/元数据；conflagration、conflagration_material、visual_composition、冻结R3预设在两份真实源包中SHA相同。因此恢复原参考大火实现，不继续将V12幕墙调成主效果。

新增room8_reference_fire_v13.json与blender_reference_fire：0—4秒保留已确认V11小火舌，4—7秒按相同全局时间交叉过渡，7—12秒采用原V08/V09大火几何/材质/参数；当前V09侧缘黑烟原求值器保留，V12构建器不调用。参考大火高度2.45m、密度1.1、主发光8、初期最低发光10均取原预设，不重新调参。早期仅为过渡副本，晚期恢复原body材质绑定；倒序跳帧会先还原绑定，避免污染历史材质参数。画像参照仅指定后期火场，4—7秒过渡是新配置候选，尚无真实图证明衔接。24项相关离线测试通过（6项新专项），检查来源SHA、火烟预设一致性、时序、全权重不衰减、跳帧绑定与关联日志。未运行Blender/GPU；原参考图采用V08旧烟，恢复图使用当前更浓黑烟，不能宣称像素一致或视觉已通过。下一轮建议仅9秒Combined一张，单独取得GPU授权后验证，再决定过渡帧；不直接生成视频、不改生产或提交Git。

2026-12-08 V12两张真实样帧完成且视觉不通过：candidate-02执行rendered=true、exit_code=0、inputs_unchanged=true，23份附件SHA一致，总53.943秒；6/9秒调用约10.738/5.801秒，机位均Story_overview。实际记录确认火带材质Volume连接、零正密度底值、密度0.45/发光8、旧平面连接层隐藏，支撑面积14.359/19.960㎡及10/15个火带载体生效。这些均不是视觉通过依据。原图release/out/v12-two-stills/candidate-02/download/outputs/a2-d8340873734d4dc9bcfac74ed4993c94/key-6s.png与key-9s.png显示浅白/粉橙色直立幕墙、明显锯齿/多边形上边缘及叠层条带，遮盖原R3细节，仍不符合自然连片大火。图像与源码说明闭合等值线载体轮廓主导视觉；尚未通过分项对照量化几何、体积叠加与着色各自贡献，不将原因唯一归为曝光或密度。不继续放大面积或盲目调亮，不据此生成视频；V11单火舌认可保持，新V12火带尚未获认可。黑烟、原资产、生产服务及历史R3/V1不改，未追加GPU或提交Git。

2026-12-08 用户要求审核V12的6秒/9秒真实样帧，准备独立执行包release/out/v12-two-stills/candidate-02及release/out/v12-two-stills.py --execute-approved-two-stills。仅两张960×540/64采样/96体积步/tile=2/4线程、180秒总超时，55组继续停用；V11已确认火舌与V09黑烟源包字节保留。以已真实渲染的V11包为父包，在隔离worker调用V12构建器，配置在新快照签名前加入SHA保护；6/9秒烟时序期望取自既有真实回执，不伪造运行结果。原GPU空闲/活动任务预检、锁/NVIDIA、两图数量与机位/指纹校验不变。另记录实际火带材质节点连接/零正密度底值/贴面面积/旧连接层隐藏，但这些不代替视觉判断。39项相关测试与4项执行包离线检查通过；candidate-01为未执行的准备版本，candidate-02修正日志范围文字后冻结，均未启动渲染。当前等待用户终端输入SSH密码执行；不追加视频、不部署或提交Git。

2026-12-08 用户确认V11单火舌形态，转向贴地燃烧与大面积火场。新增独立ground_fire、blender_ground_fire、room8_ground_fire_v12.json与专项测试；已确认V11火舌、V09黑烟、机位及历史源文件不改。V12复用原单源到达时间，近水平扫描面只作为配置高度区间[-1.4,-0.7]m内的假设可视化支撑，不当作真实可燃地面。按局部表面Z落位，排除被更高扫描几何遮挡的低面；遇高差>0.1m不虚构斜坡连接。火场分为0.1m贴面燃烧层、由到达时间等值线生成的厚翻腾火带（非每网格独立火柱）、原V11可见R3火舌。火带宽度/高度/增长与共享世界噪声独立控制，体积密度无正底值，不恢复高耸全屋均匀橙色包络。新构建适配器要求V12配置及扫描输入被签名快照保护，无独立GPU入口。

真实输入CPU报告release/out/v12-ground-fire-offline/plan-04a44d3b2fa2489ea6bd79afe2610e8b/report.json：原XY传播支持域30.76㎡，筛选和高差边缘排除后候选绘制域19.96㎡；3/6/9秒激活支撑面积约0.395/14.359/19.960㎡。9秒100%仅指新19.96㎡分母，不代表整个Room8覆盖；0.1m网格估算火带投影并集3/6/9秒约0.24/10.70/14.40㎡，不是实际可见火焰面积。低位载体在4/6/9秒有2/3/5个连通部分，扫描高差间的连续火场仍未证明，不以大面积数字冒充连片验收。9/12秒几何SHA不同、面积保持；原输入/V11形态源SHA未变。39项相关离线测试通过（其中V12新增13项），含遮挡低面拒绝、无支撑/竖墙排除、边界/绝对时间/材质实际节点及关联日志；Blender节点为替身，未运行Blender。新火带材质/多高度视觉/拼接、GPU成本及最终大火效果均待真实6秒/9秒受控样帧验证；CPU通过不等于视觉达标。GPU授权保持关闭，不部署、不接网页/B2、不提交Git。

2026-12-08 V11两张真实样帧完成：candidate-01执行rendered=true、exit_code=0、inputs_unchanged=true，23份附件SHA一致，总39.803秒，3秒/6秒单帧渲染调用约2.747/3.820秒；实际机位Story_ignition/Story_overview通过，记录确认1/12组V11火舌、连接层0.07m、旧高包络移除，55组停用。证据release/out/v11-two-stills/candidate-01/download/outputs/a2-a4c468fc76994f07a1e9a1c8085b73db/key-3s.png和key-6s.png。实际观察：3秒具有可辨认黄橙火舌、旧锥/坡面包络显著减弱；6秒黑烟仍在，但火舌主要集中右侧且呈分簇/竖直柱状，未形成用户要求的大面积连续火场，不能宣称视觉达标。搬移/排除对布局覆盖的影响已在画面中显现，后续应基于真实可支持区域重新设计相邻火带连接，不盲目复制更多高火柱或恢复高橙色包络。visual_approved=false，等待用户看图；未追加GPU/视频、部署或Git提交。

2026-12-08 用户要求“进行样帧”，按此前3秒/6秒两张及明确55停用范围准备独立执行包release/out/v11-two-stills/candidate-01；执行脚本release/out/v11-two-stills.py --execute-approved-two-stills。960×540、64采样、96体积步、tile=2、4线程、180秒总超时，完整视频不在范围。保留layout-05机位、V09黑烟及原资产；在新/tmp包内仅派生实验worker/launcher以签入recipe与落位清单SHA，并调用V11构建适配器，旧运行包/签名不改。原GPU锁、冲突预检、NVIDIA校验、两图数量/机位与烟时序核验保留；V11火舌数量/低位连接层/实际R3材质另记证据，旧composition仅为隐藏实现的历史元数据，不作新火体几何证明。26项相关专项和3项执行包离线检查通过，含实际候选配置委托构建、SHA绑定、UTF8、失败trace与重复执行拒绝。当前未启动远端渲染，待用户终端输入SSH密码；任一失败停止且不自动重试，不额外渲染、部署或提交Git。

2026-12-08 剩余根部只读批量核查完成：第6组找到移动约1.20m的候选（XY=-1.821281539568,-0.4544356233111001，R3分支索引1，XY比例上限0.6）；第39组移动约1.96977m（XY=-1.621281539568,-2.2544356233111005，分支索引3，上限0.45）。均不抬高底座、不提前起火。第55组在2m/0.1m网格范围内仍无符合当前统一低位底座约束的落点，不能把这一结果解释为整个区域不存在地面。原布局草案保留complete=false与blocked_ids=[55]。证据release/out/v11-remaining-roots/audit-8210dcd2d73a46e59118cbc8b620f3ca/report.json；0/1/3/4/6/9/12秒对已支持子集的根部采样未发现穿插、悬浮或无支持，非整网格碰撞证明。

另存最小样帧候选release/out/v11-safe-still-candidate/candidate-181fcdbbe49f4f0d8e0b370b38433774，明确excluded_groups=[55]、full_original_layout_supported=false、render_authorized=false。此处complete=true只表示这份显式排除55组的15组子集已形成完整落位清单，不代表原始所有组已修好或获批渲染。第25组此前1.91m候选仅合入新草案，不覆盖原报告/布局。合并子集3秒/6秒根部采样通过，17项相关测试通过；移位、分支选择和55停用对可见覆盖/火舌风格均待真实小样审查。原扫描、V09黑烟、R3/V1及生产系统未改，无GPU渲染或Git提交。下一步可准备带明确55停用范围的3秒/6秒静帧执行包，仍需单独GPU授权。

2026-12-08 第25组扩大邻域只读核查完成：独立脚本release/out/audit-group25-wider.py在半径2m、步长0.1m的网格上按距离排序，检查1152个中心后找到候选XY=(-1.521281539568,-2.0544356233111003)，距原XY=(-3.421281539568,-1.8544356233111001)约1.91050m；这是受测试网格/约束下的最近通过点，不声称连续空间全局最优。原R3四分支中仅分支索引1通过密集根部支持检查，最大XY比例0.8；扫描表面Z=-1.348491565339，根部Z=-1.318491565339，约3cm间隙，无抬高底座。起火阈值仍5.333333秒，没有提前；CPU在5.5/6/9/12秒各产生1组，根部样本未发现穿插、悬浮或缺失支持，5.3秒尚无火舌。17项相关专项通过。

结果在release/out/v11-group25-wider/audit-707ec8d4ebdc43f4937c35c152a5816a/report.json及late-time-check.json；proposed-placements.json仅为待审核候选，原方案/资产/recipe指纹保持不变，未实际替换落位。约1.91m的移动会改变火舌空间分布，不视为微小位置修正，也不意味着该处真实可燃；全网格碰撞及视觉未验收。第6/55/39组仍阻塞，完整清单complete=false，执行入口不会接受。原6秒问题的5组现各有候选处理方案，不等同全片布局通过。未GPU渲染、部署或提交Git。

2026-12-08 V11根部修正：新增front_fire_placement，基于真实扫描三角面投影及密集根部内部采样寻找固定XY落位；不抬高底座，不把家具表面默认作为燃料。按0.8m局部搜索预算，允许相邻火舌交叠但不重合中心；保留有支持的原R3分支，设置固定XY缩放上限≥0.35，根部只在连续场已激活区域发射。修正不会按帧搬动火源或提前点火。原6秒失败的9/4/10/18组已找到通过方案：9组保留原XY、选择支持分支；4/10组XY平移0.2m，18组平移0.1m，均不改变根部Z。第25组在0.8m内没有通过方案，仍阻塞，未假称全部5组已修好；扩大核查还发现其他后期组6/55/39有同类阻塞。完整候选complete=false，装载器拒绝执行。

私有方案release/out/v11-root-placement/plan-4de88dc2c2a24e5bbd905dda96dd96ec/placements.json，corrected-subset-audit.json中仅已支持子集的3秒/6秒采样通过；它不代表包含阻塞组的完整方案通过。17项根部修正/表面/V11专项通过。Blender适配器现在要求带快照SHA保护的完整落位清单；缺失、未完成、候选/recipe指纹不匹配均拒绝构建。没有修改V09烟、历史资产或生产服务，无GPU渲染或Git提交。下一步需明确第25组应缩减/取消还是在更大邻域重新选取有效地面，不自动穿墙、抬高或隐藏未解决问题。

2026-12-08 V11落点只读核验：真实candidate.json SHA与冻结配置一致。新增front_fire_surface_audit及4项拒绝回归，与9项火舌专项共13项通过；报告release/out/v11-front-fire-surface-audit/audit-d921047f0ef74c69b775e4f9d3a2a856/surface-audit.json。历史22号及偏移候选XY的投影表面均约Z=-1.348491565339m；实际火舌根部Z=-1.318491565339m（原候选底座+适配器额外0.015m），总偏移为表面上方3cm，不是1.5cm。3秒起火组100个根部采样均有支持、无低于表面；这是采样检查，不是完整三角网格碰撞/视觉验收。6秒10组中部分根部低于局部扫描面，最深约0.45174m，且存在无投影支持采样，两帧整体门禁失败，未准备可执行GPU包、未启动渲染。门禁仅为本地审计CLI，尚未宣称接入真实GPU启动器。下一步应区分地面/家具/墙面，在明确低位支持面上限制或重新布置火舌根部；不直接把所有火源抬到最高扫描面，也不将扫描物件默认判定为可燃物。扫描/配置/历史版本不改，不提交Git。

2026-12-08 用户否决movie-02早期锥/坡面发光包络的火焰形态：此前编码/技术通过不代表视觉通过，当前短片视觉未验收。新增独立V11候选r3_front_fire、blender_r3_front_fire及room8_r3_front_fire_v11.json，原V09、R3/V1、完整短片和启动器均未修改。新适配器在隔离内存场景中委托原构建器保留扫描、机位、照明与V09烟，再隐藏旧高火体/火舌，用原R3 tongue_specs/flame_mesh和原volume_material生成上冲火舌；连续包络仅保留约7.3cm高、密度0.18、发光0.8的连接层。火舌密度/发光回归原R3的1.4/11及原闪烁，候选早期高度0.95m、后期2.75m，持续绝对时间求值，不沿用8秒衰减熄灭。火舌根部要求处于到达场活动区，上部倾斜可越过相邻未燃地面但不得越过房间边界，不恢复扫描点独立点火。

真实Room8 CPU核查发现原22号XY处完整根部无法通过四邻域插值支持检查，不能通过关闭约束强行生成；固定选择邻近支持区候选XY=(-1.621281539568,0.3455643766889)，距历史点0.31623m，传播场种子仍为22号原XY。候选局部起火阈值2.42308秒，符合先烟后火，但尚需核对偏移位置扫描表面高度/底座穿模，不称落点已实测批准。实际CPU在3/4/6/9/12秒生成1/3/10/13/13组R3火舌，最高约0.788/1.242/2.482/2.756/2.745m（含底座偏移）；这些不是渲染可见高度或连续大火视觉证明。证据release/out/v11-front-fire-offline/geometry-report.json。9项专项通过，含真实Room8私有证据条件回归；此前40项相关回归通过。本轮无Blender/GPU运行，无新图或视频；适配器Blender API、火舌/连接层/黑烟叠加与连续性均待小范围真实验收，不接网页、不部署、不提交Git。

2026-12-04 首段完整Room8短片movie-02真实执行完成：rendered=true、exit_code=0、inputs_unchanged=true，130份取回附件SHA逐份一致。MP4为12秒/24fps/1280×720/H264/yuv420p，共288帧，ffprobe计数及完整解码通过；SHA 78565438ec11cb9dde40b6773784d379956226aeb75f0a67b279acc863f1e961，1403798字节。总执行约1583.66秒（26分24秒），逐帧渲染调用累计958.78秒；1474次资源采样中，进程组RSS最高725417984字节（约691.8MiB）、GPU已用显存最高1898MiB，均为采样值非瞬时峰。取回路径release/out/room8-shortfilm-render/movie-02/download/movie-output/a2-d5d41beb95c8435aabcd72ed3fc8a977；全部288张PNG仍在远端隔离目录/tmp/room8-shortfilm-2equ1hwb/movie-output/a2-d5d41beb95c8435aabcd72ed3fc8a977/frames，本地有9张序列关键帧、冻结源码和日志。第97帧4秒准确切Story_overview；末帧11.958333秒，9秒后72张PNG哈希均不同。已观察3秒/4秒/末帧，前期局部火烟、切镜和后期连续火场/黑烟均存在；未据此宣称整段运动或导师视觉验收通过，visual_approved=false，等待用户播放审阅。不追加GPU、不修改历史基线、不部署、不提交Git。

2026-12-04 用户确认两张分镜构图并明确批准直接生成短片。已新增独立shortfilm_contract/run_shortfilm/blender_shortfilm_worker及专项回归；86项相关离线测试、3项完整执行包检查通过。正式执行包release/out/room8-shortfilm-render/movie-02绑定layout-05已验收机位、原V09侧缘版火烟和输入指纹：12秒/24fps/1280×720/64采样、96体积步、tile=2，共288个唯一时刻；4秒切总览，9秒后保持该镜头与持续变化的火烟。独立入口保留GPU锁/冲突/NVIDIA校验，新增本地及远端一次执行标记、3小时上限、4线程、RSS 8GiB、GPU显存4096MiB及输出5GiB的采样停止检查；不改旧启动器或批准指纹。渲染后逐帧核验机位/时钟/PNG/SHA、后期重复帧，再进行H264编码、ffprobe及完整解码。全部PNG留远端隔离目录，本地取回MP4、9张序列关键帧、可复现源码包及日志/指纹。当前等待用户终端输入SSH密码运行release/out/room8-shortfilm-execute.py --execute-approved-shortfilm，未启动GPU、尚无新MP4，不部署、不写数据库/MinIO、不提交Git。

2026-12-04 分镜预览layout-05重试成功：用户终端执行后取回23份附件，逐份SHA校验一致，rendered=true、exit_code=0、inputs_unchanged=true。3秒实际相机Story_ignition（32mm，低火目标位于画面中心附近），6秒Story_overview（正交尺度13.746986），渲染后机位校验通过，旧回调接管问题已在本次真实Blender执行中消除。单帧渲染调用约2.236/3.207秒，总执行37.064秒。原始图在release/out/room8-shortfilm-preview/layout-05/download/outputs/a2-e6773bda0b78416c9d9624b6019865ed。视觉观察：3秒火源已居中附近，左侧真实扫描结构仍占较大画幅，早期烟羽对比偏弱；6秒房间主体与连片火焰、上升黑烟均可辨。仅完成两张机位预览，visual_approved=false，等待用户审查；0/1秒、切镜相邻帧、12秒及整段运动尚未真实验收，不追加GPU或完整短片。

2026-12-04 分镜预览重复执行排查：layout-03上次已生成3秒、6秒PNG，但后置机位校验失败（Storyboard camera differs: target），不能算新机位验收通过。重复启动遇到execution-requested.json属于正常防重保护，保留标记和全部失败证据。根因是Blender渲染重新求值时，原实验帧回调将相机切回旧机位。仅修改blender_shortfilm相机适配器，精准替换对应效果闭包的单个回调，先求值原火烟再选择分镜相机，保留其他回调及12fps/子帧时间；找不到唯一回调即失败停止。9项分镜离线测试及3项重试包检查通过，尚未经真实Blender复验。独立重试包release/out/room8-shortfilm-preview/layout-05仅含3秒/6秒两张、960×540、64采样、180秒上限，等待用户明确批准重试；本轮未执行GPU、未修改火烟材质或历史基线，不生成完整视频、不提交Git。

用户已暂定接受最新V09侧缘版火焰/黑烟用于后续编排，当前优先级切换为12秒短片；停止调整视觉算法/材质，不把该选择解释为导师A4认可或B2启动。本轮冻结edge-d9-01的实际图SHA3f8a79ab18f12c8749ea9f7465769620c0cc1a65149de4d3176a77dffdad15ec、配置与54份原包文件，22份结果附件校验一致。新增shortfilm_plan/blender_shortfilm、room8_shortfilm_v01.json及8项专项；110项相关离线回归和3项镜头预览包检查通过。程序化绝对时间，无Mantaflow缓存，不烘焙。

分镜为0—4秒固定中近景、4—9秒已确认总览、9—12秒继续该总览：前段只将瞄准高度1.25→0.65m、24→32mm，原位置不变，CPU低火目标投影中心且候选扫描射线无阻挡；总览完全沿用实际9秒机位，房间地板/工程屋顶包围盒占宽70.9%、高86.0%。0.5秒起烟、1.5秒起火阈值，3/4/6/9秒火体支持域约0.448/3.001/20.243/30.760㎡，最后网格起火阈值8.076923秒；9—12秒支持域不缩小、CPU形态和烟团状态SHA继续变化，不调用旧R3局部年龄8秒衰减灭火曲线。实际视频运动仍待验收。

目标24fps/1280×720/288帧，第97帧=4秒，第96帧=3.958333秒；保留3.916667秒检查，12秒另作端点诊断，不编码第289帧。效果材质原12fps时钟保持，以半帧+绝对秒采样生成24fps唯一输出，避免重定时旧FCurve改变视觉。持续到12秒/9秒前传播完成/剪辑12秒为独立校验契约，不伪称新增燃料时长参数。镜头预览包release/out/room8-shortfilm-preview/layout-02仅3秒局部和6秒总览两张960×540/64采样，9秒复用已确认真实图；原锁/预检/指纹/NVIDIA/超时仍保留，主预设GPU开关关闭。尚未新渲染镜头或生成MP4；正式288帧仍需明确批准。

预算为冷启动9秒样帧10.3078秒按像素外推约87.96分钟，非整片实测；规划45—150分钟、建议3小时硬上限/4线程/RSS8GiB/GPU2—4GiB/至少5GiB空闲，正式监测runner待封装和审核。CPU线框布局已用本机无头Edge核验，不冒充Blender预览。完整输出方案包含PNG/MP4/可复现场景工程、分镜JSON、逐帧SHA、资源与编码/解码日志；本轮未部署、提交Git或改生产服务。

侧缘版D9实际复验已完成：22份取回附件SHA一致、输入未变、Blender4.2/NVIDIA、exit=0，配置SHA18473342883309693f6ea737f9974f5bf45717a63f8455156cf089e45633a8a7。证据release/out/v09-combined-review/edge-d9-01/download；visual-review/index.html同机位对照原顶部层/侧缘版。调用及验证10.308秒、总36.546秒，GPU0显存采样最大684MB，非瞬时峰。运行记录显示528个侧缘样本激活，载体Z0.08–1.38、A2_EdgeSmoke的hide_render=false/Volume连接存在；这些字段不等于GPU逐点密度与有效消光已验证。

实际图片仍未满足明显覆盖前沿/两端的黑烟要求，新增侧缘主要使局部略暗，整图RGB平均绝对差0.4194/255（最大单通道差19），中央后部仍最浓。此前CPU相交率改善不能视为真实视觉通过。下一步应先对新增侧缘进行独立显影/材质输入与有效消光标定，区分体积实际密度、投影路径、强火焰发光的贡献；不继续凭CPU覆盖率加几何，不盲目复制更多烟团。尚无该独立诊断GPU授权；本轮只核验归档，未追加渲染或改代码/参数。

按用户“优先补前沿、两端烟羽连接和侧缘形态”授权，新增独立V09 edge_smoke候选与edge_smoke/blender_edge_smoke模块，原V09四倍烟团/顶部层/火焰/机位/曝光/光学系数不变。沿当前9秒参考机位的前沿与长轴两端建立宽0.85m的边界烟带；原始边索引0/1/2为前沿、3/10为两端，忽略短于2.5cm的测绘微边作为新烟源，房间几何本身不删改。下沿随空间共享轮廓非规则变化，前侧最大下垂1.1m、两端1.0m；全局载体Z约0.08–1.38，实际九秒最深底面约0.0985，和原顶层Z1.18–1.83交叠0.20m。室内核心区不下垂，不把整屋变成低位黑幕；单个3D体积、XY边界带数据、世界Z下沿遮罩和共享噪声，无额外独立起火源。4秒开始、8.5秒完成展开，且受原顶部到达时间激活门控，绝对时间求值。不修改密度/吸收以掩盖空间问题；原API、GPU锁、R3/V1及历史配置不变。

8项新专项、102项相关离线测试通过。真实输入CPU计划release/out/v09-edge-smoke-plans/a2-ef1d3f63560a4443a5a7cb6c9e0eb27d完成，rendered=false。同机位、同橙色亮区25976抽样视线的CPU比较见release/out/v09-edge-smoke-projection/candidate-03/audit.json：未相交率69.34%→35.88%，新增8694条视线可进入烟体，屋顶相交或侧缘加权路径>0.05m占60.61%。这是几何/路径估算，不含GPU材质、真实遮挡顺序或发光积分，不能当作图像覆盖率/视觉通过；仍有约35.9%亮区视线未穿过烟体，不声称所有面积已达标。实验配置默认render_authorized=false，尚未真实构建/渲染该侧缘材质；下一轮需单独批准一张9秒Combined检查边缘是否接上、是否过平滑或形成过黑幕。未部署、提交Git或接入B2。

全顶部覆盖候选D9真实执行完成，确为新版config SHA b256bb07a07dafa38b2ffe5f6ad44586385c69bd547afbb49f6d05a6a71911e2；22份附件SHA一致、输入未变、exit=0，调用及验证10.022秒、总34.243秒。证据release/out/v09-combined-review/full-ceiling-d9-01/download，visual-review/index.html同机位对照四倍烟量版。运行记录显示1317/1317顶面样本激活、A2_CeilingContinuity连接Volume、hide_render=false，但没有GPU逐点采样或消光贡献证明。实际视觉仍不足：浓黑烟主要中央后部，两端和前侧未明显被连贯烟层覆盖，不能把CPU/运行数据100%称为视觉全覆盖。两图并非相同文件；RGB平均绝对差约0.767/255，变化有限。应区分连续烟层实际消光、纹理/时间输入与火焰/相机遮挡后再修正，不继续单纯增加烟团数量。尚未视觉验收，本轮仅核验与归档，无追加GPU或代码/配置调参。

用户要求四倍烟量进一步覆盖所有顶部面积。新增独立full_ceiling_smoke候选：保留V09四倍版572团烟和原火焰/机位/曝光，增加单一薄厚体积烟层，载体按真实11顶点边界闭合，投影面积31.9691㎡；复用几何载体辅助函数，不启用V10合并密度材质。现有烟团仍供翻卷细节，连续烟层补齐两端、前沿、墙边和角部，不再仅围绕原烟团中心0.3m复制。顶部Z=1.18–1.83m，厚0.65m，屋顶Z=1.85仍为工程假设；上下渐变、V09色彩/散射/吸收风格、密度增益0.45，噪声最低0.35供连贯底层而非全房间高度雾罩。由原单源路径生成59×25只读到达纹理（数字数据，不是烟图）：2.75秒起顶层扩散，9秒完成，不能早于原烟羽到顶；不可达区域拒绝，不跨房间边界。原扫描几何碰撞/门口真实烟流未新增物理验证。

真实Room8输入CPU计划完成于release/out/v09-full-ceiling-plans/a2-76001b4200714acd865c13e3b1e0fb01，835可达点、1317个有效顶面采样；6秒完全激活约51.40%、9秒100%，这是程序化采样/几何覆盖，不是实际渲染像素或视觉验收。8项新专项和94项相关离线回归通过，包含时间连续性/完整多边形闭合/纹理节点参数/不可达拒绝及关联日志。主预设render_authorized=false；本轮未启动GPU、部署或提交Git，样帧仍待另批，不复用已消费的四倍D9执行命令。实际EEVEE到达纹理、顶层厚度/边缘是否清楚及火焰遮挡需新9秒Combined验证。

V09上层约四倍烟量D9真实样帧已完成：22份附件SHA一致、原输入未变、Blender4.2/NVIDIA、exit=0。实际回执为原142团+新增430团=572团，4.028倍；新增包络Z约1.06–1.84m，沿用A2_BillowSmoke材质和原网格，不含V10合并场。单帧调用及验证4.643秒、总26.231秒，GPU0显存采样最大1474MB，非瞬时峰。证据release/out/v09-combined-review/upper4x-d9-01/download；visual-review/index.html并列原量/加量的同机位原始PNG，实际相机参数逐项相同。上层黑烟更厚、更连续，下部大片火焰和局部火舌仍可见，中央及后部高火舌遮挡增多；视觉待用户审查，不擅自判导师验收通过或继续调参。只此一张，未追加GPU/视频、部署或Git提交。

用户接受V09烟雾并要求数量增加至约3–5倍、位于火焰上层，再生成Combined。新增独立V09 upper_smoke_4x预设与upper_smoke/blender_upper_smoke：原142烟团、火焰、相机、曝光、灯光和V09材质保持不变；仅对已经到顶的烟团派生上层烟，按绝对时间渐显/分散，独立新增对象预算840（原168预算不改），总池1008共享原网格/材质。真实Room8九秒CPU计数142+430=572，为4.028倍；新增包络原始Z约1.06–1.84m，工程屋顶仍1.85m，烟层下界配置1.05m。原烟羽连接保留，高火舌仍与顶部烟局部重叠，不声称完全分离；每个新增烟团不透明度增益0.65，数量四倍不等于整体不透明度或物理烟质量四倍。7项新专项及86项相关离线回归通过。独立单张D9执行包release/out/v09-combined-review/upper4x-d9-01，960×540/64采样/96体积步/tile2，180秒超时，重新预检、原GPU锁和NVIDIA验证不变；主预设render_authorized=false。用户本轮授权该组合样帧，仍需终端人工SSH认证；尚未实际渲染，不扩展为视频。历史V09/V10结果、R3/V1和生产不变，不提交Git。

2026-12-03按用户要求回到实际冻结V09烟雾，已完成与原连续火焰组合的D9单张真实样帧。复用原V09包47份冻结文件，仅改comparison_mode为D、visual.mode为combined、key_times为[9]及相应执行范围；未使用V10密度场、未回写历史配置或资产。4项执行包离线检查含原V09代码的真实输入CPU计划通过。远端D9的22份附件SHA一致、inputs_unchanged=true、exit=0，Blender4.2/NVIDIA L20；调用及验证3.873秒、总25.480秒，GPU0显存采样最大674MB。证据release/out/v09-combined-review/d9-01/download，visual-review/index.html并列原V09仅烟与组合原图。实际显示大片连续橙色火体与局部火舌，上方黑烟清楚、后部火舌局部被烟遮挡，烟团/黑核特征仍存在。仅完成组合呈现，不等于导师视觉验收或烟雾问题已解决，等待用户审查。仅此一张，无追加GPU/视频、部署或Git提交。

2026-12-03 V10仅烟9秒实际复验完成，22份取回附件SHA一致、输入未变，Blender 4.2/NVIDIA L20、exit=0；单帧调用及验证8.768秒、总23.120秒，GPU0显存采样最大1432MB（非瞬时峰）。证据release/out/v10-smoke-review/c9-01/download；visual-review/index.html并列V09/V10同机位原始PNG。运行记录确认单一烟体、59×500浮点密度纹理、Volume输出连接，密度SHA与本地CPU一致；这些记录不等于GPU逐点采样正确性证明。视觉仍未通过：分簇黑块减弱，但烟体过度平滑、重新接近雾层，竖向烟羽和顶部翻卷/明暗层次不足。不能将支持域连通视为烟效果通过，也不能单凭图片把问题唯一归因于材质或网格。下一步应先区分核合并/平滑与实际纹理采样、细节调制的贡献，再决定结构修正；不继续盲目加黑，不进入组合图或视频。本轮仅验收，未追加GPU任务或修改实验代码；R3/V1及生产服务不变。

2026-12-03用户依据两张室内烟羽/积烟参考图要求消除V09九秒图的分簇黑块。V09实际仅烟3/9秒已成功：23份附件SHA一致、输入未变、NVIDIA L20、总20.66秒；图像显示上升烟羽但九秒分簇明显，视觉未通过。原结果保留release/out/v09-smoke-review/c3-c9-01。新V10独立候选不再将每团烟作为单独椭球体积叠加吸收：将同一到达场驱动的烟团核先合并为一个三维密度场，经饱和和有限平滑后由单一房间内体积统一采样/着色；上升烟羽与碰顶积烟共享该场。共享噪声仅调制局部密度，无单团径向遮罩/高对比阈值；不是直接恢复均匀烟罩，也不是新增Mantaflow烘焙。原火焰、相机、曝光、灯光、V09参数与旧配置不改，R3/V1/V07/V08/V09历史配置和资产不变。

新增smoke_volume_field.py、blender_smoke_field.py、v10配置及专项测试；实验构建器/CPU计划仅增加显式merged_smoke分支。真实输入835点CPU计划通过，证据release/out/v10-merged-smoke-plans/a2-67149a9ed5c84bda8143c274bac9e05b，rendered=false。密度网格59×25×20、约0.16m，仅为程序化视觉采样；线性浮点数据纹理59×500、RGBA约0.45MiB，不是烟雾照片、VDB或物理模拟。核宽1.4、密度饱和增益0.7、平滑2遍、共享噪声幅度0.65；六邻域密度>0.08支持域在6/9秒各1个连通分量，3秒2个、主体占92.55%，不代表画面可见覆盖率或视觉已通过。密度上限约0.9985，重叠不再无限叠加消光。11项专项及79项相关离线回归通过；包括节点替身、边界、单对象与关联日志，未运行Blender。真实EEVEE浮点切片采样/运动/遮挡与最终烟层仍待GPU实测，可能仍过平滑或模糊，不能据CPU连通性宣称达标。GPU授权关闭；旧V09批准不自动扩展到V10。下一轮建议仅审核V10仅烟9秒一张，再决定局部和组合图；不追加渲染、不部署、不提交Git。

2026-12-02用户提供fire_final.mp4，否决V08的雾罩形态。本地读取24秒/24fps参考并抽帧观察：参考烟体有局部源头、竖向膨胀烟团及明暗轮廓；不是要求复刻参考里的多点独立点火。独立V09保留V07火焰、现有到达场、机位/曝光/灯光；新增smoke_billows与Blender适配器，默认关闭渲染。稀疏烟源来自已核验到达场，不按每个网格复制烟柱；烟团绝对时间上升/膨胀，碰工程屋顶Z=1.85后扁平扩展，边界内保守约束。旧填充烟体、旧烟层及R3附加烟柱在V09内存场景中隐藏，避免雾罩叠加；旧配置行为保留，冻结R3/V1及V07/V08配置未改。

V09初始候选：烟源间距1.1m/最多14源，每0.55秒释放，寿命6秒，上升1.25m/s，初始半径0.22m/增长0.16m/s/上限0.85m，碰顶水平速度0.35m/s、烟层半厚0.30m；软边0.32、噪声3.2/对比3.0、散射0.65/吸收1.1、炭灰色(0.11,0.12,0.13)。这些是视觉参数，非预测值。零边界密度和可降至零的噪声替代旧正密度雾底，保留散射以显示受光明暗，不继续只增大吸收。168对象池；Room8真实输入CPU计划通过835点，3/6/9秒8/73/142烟团，其中1/19/86已到顶。证据release/out/v09-billow-smoke-plans/a2-de9720233caa47cdb1f2cb895e130276，rendered=false。10项新专项、68项相关离线测试通过；节点为模拟替身，实际Blender API、烟团运动、叠加遮挡和最终外观仍待真实复验。尚不能宣称解决雾感，仍可能出现烟团重复/重叠过厚或扫描几何穿插。旧GPU锁、指纹、NVIDIA验证及单独授权保持；本轮未运行Blender或GPU，不部署/提交Git。下一轮建议先仅烟3秒与9秒，再按实际图片决定是否批准组合9秒，不自动渲染短片。

2026-12-02 V08 C9/D9真实测试完成：44份取回附件SHA一致、输入未变，未生成视频。C9调用及验证约1.873秒、总12.543秒；D9约3.771秒、总25.394秒，GPU0显存采样最大678MB；C短帧采样未捕获占用峰，不能以4MB当渲染峰值。证据release/out/v08-black-smoke-review/cd9-01，visual-review/index.html并排引用V07/V08原始PNG。视觉观察：仅烟明显更浓黑，组合图上方暗烟带清楚、下方火场与局部火舌仍可见；上部火舌变暗、后部遮挡增加，用户视觉审核待定，不自动进一步调参。火焰配置/原源码不变不等于组合后的像素亮度不变。仅获批两张静帧，短片未执行、需另行确认。

2026-12-02用户选择V07程序化火烟/EEVEE，认可火焰、要求烟更浓黑。桌面1111.png与V07 C9 SHA一致，2222.png与B9一致；均为9秒分项图，尚无V07组合短片。独立新增room8_continuous_a_v08_black_smoke.json：烟色(0.012,0.014,0.018,1)→(0.006,0.007,0.009,1)，散射0.16→0.10，烟羽吸收0.85→1.8，烟层吸收0.95→1.5；其余有效配置与V07相同。原V07配置和40份历史渲染源码未变。6项专项及58项相关离线测试通过，含所有阶段几何、火焰控制不变及材质实际输入检查；默认GPU授权关闭，未产生新图或短片，不能宣称更浓黑烟已验收。更浓烟可能遮挡火焰，应先9秒烟雾与烟火组合预览，再确定短片。Mantaflow分支/数据保留但不追加任务；本轮不部署、不提交Git、不改生产服务或V1/R3。

2026-11-30同缓存A6/B6/C6真实对照完成：9份取回附件SHA一致，三帧第73帧控制（机位/曝光/灯光/背景/体积采样等）完全一致，原缓存与baked.blend前后未变，无重烘焙。证据release/out/mantaflow-abc-review/candidate-01/download；visual-review/index.html直接并列原组合6秒与A/B/C原始PNG。三图渲染调用及验证累计3.086秒，GPU0采样显存最大875MB、利用率2%、温度41℃，进程组RSS采样最大808.88MiB；都是采样值，短任务未必捕获瞬时峰。

实际判断：A无烟消光仍模糊，不能再把烟吸收作为唯一根因；C仅改色后更红，未改善轮廓，颜色映射本身不足以解决形态；B原背景下烟仍很难辨认，但只读数据已证实近顶烟密度，不能说模拟没产烟。尚未量化64格与EEVEE tile8对模糊各自的贡献，不能声称哪一项是唯一主因。当前视觉未通过，Combined/Room8不启动。建议下一步仅一张同缓存A6的tile8→2单变量控制，保持其他设置不变；若仍模糊再判断是否模拟场本身受限。烟的对比度控制另行设计，不在本次自动追加。静帧不证明运动自然性，本轮未改材质或启动新GPU任务。

2026-11-30 A/B/C同缓存对照已实现并冻结待GPU批准：真实只读探针完成，证据release/out/mantaflow-cache-inspection/42958df5a129496798a6e63e0265ed6c。三时刻Flame范围0–0.98926；有效火焰RNA Temperature约1.515–2.984，符合1.5+1.5*Flame，原0–1钳位对这些RNA样本全部达上限。该结果不等同GPU节点逐点采样，不能把RNA推导温度与VDB存储temperature/heat混为独立实测温度。3/6秒顶板下约2.060–2.200m带内存在烟密度，Density>0.05的水平面积约7.90/8.21㎡，顶板以上密度为0；这是烟已接近顶板并广泛铺开的数据证据，不是完整运动验收。速度仅保留原生数值，不冒充m/s。EEVEE实值tile=8、体积步64、体积阴影关闭，曝光-0.35、AgX。

仅提出原缓存第73帧A6/B6/C6三图，640×360/64采样，保留tile8/步64、原背景/灯光/机位/曝光。A：Flame*8发光、固定橙色、无密度；B：原Density*1.5与原烟色，无发光；C：A的强度不变，仅换成Blackbody(1000+1400*Flame)艺术颜色。C不冒称物理温度或已修复GPU Temperature读取。原顶板按旧渲染相同方式内存隐藏；缓存碰撞不变。新worker逐项比对原场景控制、缓存字段与SHA，无烘焙/保存入口；Combined、Cycles、tile精度试验、其他时间及Room8均排除。执行包release/out/mantaflow-abc-review/candidate-01/approval-review.json，尚未渲染；拟4线程、RSS采样1.5GiB、三图总120秒上限，缓存不下载/不修改。失败即停，不自动转其他模式。GPU执行仍需用户明确批准。

2026-11-30同缓存诊断：新增纯CPU字段统计、Blender节点/EEVEE审计、只读缓存worker及分项材质候选。只读探针对既有candidate-02的1/3/6秒读取density/flame/temperature/heat/velocity（不可读时显式缺失），核对73帧缓存与baked.blend的SHA；在独立临时目录输出，不烘焙/渲染/保存原场景。尚待用户终端完成SSH认证并运行CPU探针，不能编造空间统计或宣称顶板积烟已验证。源码核查：RNA temperature_grid由flame及flame_ignition/flame_max_temp推导，heat_grid另有0.5缩放，不是独立实测温度。原0–1夹断映射有颜色压缩风险，但实际夹断比例及EEVEE值待探针。A6固定色纯Flame发光、B6原密度材质关闭发光、C6仅将A颜色换成Flame驱动的艺术黑体色；同机位/曝光/灯光/分辨率/缓存。Temperature直接着色变体须确认shader单位，Combined/Cycles/采样控制均非默认渲染。真实GPU仍待另批；本轮未改原模拟或旧渲染源码。

2026-11-30 Mantaflow简化实验candidate-02技术链路完成：73帧VDB及73份配置文件，缓存210272634字节（200.53MiB），远端逐文件SHA核验、独立进程重载及1/3/6秒非零density/flame字段通过，三张640×360/64采样NVIDIA L20图已取回，30份附件SHA复核一致。真实缓存保留远端/tmp/mf-simple-approved-pohe7xjp/code/release/out/simple-experiment/mf-a1a7ff92b067456598c16ad0a36f5462/cache，未下载整份VDB；证据在release/out/mantaflow-minimal-review/candidate-02/download。日志Bake Data耗时85.41秒，worker总85.689秒、CPU累计289.267秒、进程峰RSS434.04MiB；渲染调用及验证累计2.173秒，GPU0采样显存最大776MB/利用率15%，非真实瞬时峰。没有超限或日志异常。

视觉仍未通过：火焰有上升且3/6秒轮廓不同，但淡橙模糊体积感仍强，黑烟与顶板下水平积烟不清楚；三张静帧不能证明翻腾运动或碰顶流向。模拟/缓存/EEVEE运行已证实，不能据此宣称效果明显优于V07或可直接迁移Room8。建议仅用现有缓存做一次有针对性的字段空间检查及火/烟分项着色复验，不重新烘焙或无限调源参数；追加真实渲染需另批。动态传播驱动缓存尚未验证，Room8、视频、B2与网页均未启动。本轮只核验与归档，不改火烟配置或追加远端任务。

2026-11-30简化真实实验candidate-01已停止：CPU构建通过，bake进程在调用fluid.bake_data之前因Cache path mismatch退出；缓存采样0字节，render未启动，没有图片或有效模拟缓存，不能判断Mantaflow视觉优劣。已在取回的BLEND中查见//cache；原代码以Path.resolve误解Blender相对路径。独立实验改为先bpy.path.abspath再严格比对当前run/cache，并在baked.blend重载后再次检查；不重写意外目录、不删除校验。26项专项/64项相关离线测试通过，真实修复未验收。candidate-01证据保留，candidate-02同配置、预算及三图范围的新包已冻结，等待用户明确批准一次复验；不自动重试或迁移Room8。

2026-11-28修正版CPU构建复验通过：Blender 4.2保存482976字节prototype.blend，SHA为ed4667c4b9ba176070f3fdcd81a9fb6c96f96167b3de3a240529651def101063；独立证据目录release/out/mantaflow-cpu-build/2cd0f522766e4937944bab10c825c86d。原型以流体修改器休眠状态保存，构建API/保存路径通过，不代表求解器或缓存验证。启动器耗时约1.005秒，Blender进程峰值RSS约289MiB，缓存0字节，无烘焙/渲染。下一轮6秒简化模拟与1/3/6秒三图执行包已冻结于release/out/mantaflow-minimal-review/candidate-01，等待用户明确批准；不含动态源、Room8或视频。下文“修正版待CPU复验”为历史阶段状态。

2026-11-28 CPU构建首轮实测：SSH、镜像及GPU预检通过，Blender 4.2在创建Flow后立即view_layer.update时抛出NoneType.getDataPointer/SystemError，未保存prototype.blend；资源记录cache_bytes=0，未发起bake或render。独立实验修正为先禁用流体修改器求值再配置RNA，CPU构建保存休眠场景；只有已批准的bake分支才整体启用求值，原GPU锁、指纹、资源检查及授权门槛不变。24项专项/62项相关离线测试通过，但修正后的真实CPU构建仍待复验，不宣称API或视觉通过。失败证据保留于release/out/mantaflow-cpu-build/fbb3afe174f14ca48cf1f0ab55858fe6。

2026-11-28：A主实验改为Mantaflow Fire+Smoke。新增独立简化场景构建/分阶段入口、默认关闭的64格6秒配置、连续薄发射候选、缓存指纹及离线测试。仅实际运行CPU计划和离线测试；本机无Blender，场景构建/API运行、真实烘焙、缓存重载、GPU渲染与视觉均未验收。第二阶段动态Flow的缓存影响待第一阶段通过后验证，第三阶段Room8未执行。V07退出主线；原资产、生产服务、数据库和API未变。预算与命令见根README，真实模拟仍需用户再次确认。

## 2026-11-24：A2可见效果代码与CPU验证（尚未执行Blender）

新增独立v02实验配置、连续体积包络纯函数、Blender适配器、受控入口及worker。到达场在相邻网格间插值并按时间裁切，再按真实房间多边形裁切，焊接为火焰/烟羽/烟层各一个闭合壳体；不为每个网格生成独立火柱。闭合或边连通检查失败即拒绝输出；狭窄的一节点通道可能被保守省略，需后续视觉检查/细化网格。持续燃烧、世界坐标共享4D噪声、先烟后火、渐升烟体和接顶后按独立速度扩张的烟层均有代码；屋顶full/cutaway/outline三模式不改变烟层计算。不是CFD，尚无新图片或视频证明外观。

已使用真实冻结7文件运行默认CPU入口，835可达点，0/1/3/6/9/12秒几何计划通过闭合/连通检查。最终计划位于release/out/a2-v02-plans/a2-141f1cb7264c4dd28a37f1cb97f38289，rendered=false。0秒全部为空，1秒仅烟，3秒开始存在火焰及顶面烟层。22号底座计算与向下射线一致；±0.2m九点中三点在房间外，其他六点低位表面约-1.34849157m，未证明全传播区无家具穿插。虚拟屋顶Z=1.85仅工程候选。GLB transmission=1作为疑点保留，构建器打开原BLEND并复用原材质/UV，不修改OBJ/GLB/贴图，尚未在Blender内重新审查材质。

35项专项通过：新增/原实验15项及旧传播、R3配置、原保护清单等20项。包含确定性/先烟后火/闭合边计数/边界/屋顶模式独立性、重复输出隔离、输入改变拒绝、渲染未批准时不启动子进程及关联日志。Blender适配仅做无bpy导入和静态编译，不能宣称Blender API或视觉已验收。

SQL只读诊断：工作区确切等于HEAD的LF→CRLF转换，逻辑内容无差异，字节SHA仍不符合冻结值。core.autocrlf=true来自系统配置，但.sql显式eol=lf应优先，不能认定当前Git设置单独导致；可能旧检出或编辑器转换，写入者尚不可知。未改SQL/属性/配置/保护常量，因此不宣称扩大回归已通过。

入口：python -B -m experiments.run_visual --candidate <candidate.json> --asset <asset目录> --points <points.json> --output-root <独立目录>。默认仅CPU快照与几何计划；拒绝输出到源场景或其父目录。--config覆盖曝光、烟参数、屋顶高度/模式、camera与mode。v1机位需--reference-samples且原参考/修复报告和图片指纹核验通过，否则拒绝近似替代；当前本地未补齐原参考，不声称公平机位已构建。低位/顶面机位可做CPU计划，但可见性未渲染确认。

下一轮经单独批准后，在远端Linux独立完整代码副本创建批准配置（render_authorized=true），保持原R3/V1不变，再使用相同入口加--render-keyframes --confirm-gpu-experiment。仅允许最多六个0..12秒时刻及不超过960×540分辨率；先检查GPU空闲窗口、其他用户占用与活动任务，复用原gpu_lock/busy_processes并将同一锁FD传给worker，源码/资产前后核验、实际NVIDIA图形渲染器检查。无占用证据时拒绝，不直接调用worker或旧/api/render。此命令本轮未执行，不代表已获GPU授权；目前也不生成MP4。

建议最小视觉验收先做低位镜头0秒无效果、1秒烟、3秒烟火三帧；通过后再批6/9/12秒，随后另批屋顶剖视与V1机位对照。屋顶轮廓/烟层、暗度、火焰形态、穿插及GPU成本均待实际图像确认；GPU测试、部署、数据库、B2与Git提交本轮均未进行。

## 2026-11-24：A1静态证据与A2连续场原型

当前唯一核心是A连续火灾传播；B2须用户明确传达导师认可A后才启动，B1由其他助手在仓库外独立并行。旧19日网页冲刺属于历史计划，不再支配开发顺序。

本轮读取11月17日下载的冻结Room8副本，未连接远端、启动Blender或渲染。候选6835三角面：22号原始相机XYZ=(-1.921281539568,0.2455643766889,-0.094068)，同XY竖直射线命中Z=-1.348491565339及1.813801315587；低位底座候选为前者+0.015m，即-1.333491565339。是候选三角面的静态投影，不等于Blender求值后无穿插的视觉确认。区域先限11顶点边界；家具/障碍与低位可燃掩码仍待人工确认。

0.5m网格136个内部列均命中候选几何，顶部Z最小/中位/最大=0.6168558075671/1.813801315587/2.211620467085，不能当作统一天花板。初始虚拟屋顶工程候选Z=1.85（相对-1.35参考面高3.2m），靠近上包络中位数，仅作假设，未获视觉批准；显示方式为独立轮廓/剖切，不修改基础资产。原上部几何如何遮挡镜头留待独立展示副本检查。

GLB静态解析确认扫描材质连接baseColorTexture，两个primitive均有UV，内嵌JPEG SHA与candidate所记录texture1.jpg一致（ecdff59f…4cd26）；同时存在KHR_materials_transmission.transmissionFactor=1，是需要后续对照的外观疑点，不据此修改原材质或断言BLEND同样透明。历史validation重载/贴图检查通过，但本轮未重开BLEND；完整原OBJ/MTL不在当前data目录，未重新核对原大文件。无火烟对照拟锁定V1参考机位/曝光-0.35及原三灯，另做曝光+0.5档副本；V1精确相机须读取原参考，不自行估算。新低位镜头与顶面剖视另列，不能混称同机位对比。

新增experiments独立计算包、实验配置和测试，未纳入生产打包/CODE_FILES，也未改变R3启动器。实现单源四邻域Dijkstra到达时间、凹多边形边约束、阻塞/不可达排除、确定性、先烟后火状态及持续燃烧支持。真实边界0.2m原型835点均可达，未加入障碍，不能当成已批准燃料图。支持域是离散网格，不是已渲染连续火焰；完整网格/体积火烟、烟层、屋顶几何和可执行渲染入口均未实现。私有证据在release/out/a1-static-audit-20261124.json；原7份副本前后SHA一致。

扩大离线回归190项初跑有6失败/1错误：一项因实验误入受保护引擎目录（已移至独立experiments并复验原保护测试）；其余涉及已有SQL字节指纹阻断，不修改SQL/保护常量，不能宣称全量通过。针对新实验7项、旧传播/配置/R3和原引擎保护清单共27项复验全部通过。SQL工作区为79个CRLF、SHA=6721529b…2c064；HEAD为LF、SHA=f87b9e6d…7e5668（与批准值一致），Git可因换行规范化显示干净，但字节保护仍会拒绝。保留该阻断，不擅自改SQL或跳过测试。回归中的Blender/视频/GPU字样来自既有离线替身，不是真实渲染。

下一步先审查种子投影、工程屋顶和传播允许区域，再单独批准六时刻关键帧；不直接启动12秒短片、不接网页/B2、不部署、不提交Git。

## 2026-11-18 当前最高优先级：19日前现场真实网页闭环

最新：11:36已按用户批准仅更新app-server为`burnroom-app:spatial-readonly-aded5eb08095`（镜像ID c009543f…），实际四份Compose组合、部署回执及回退边界见[RELEASES](RELEASES.md)。线上options/sources/V1任务/空间摘要200、视频Range206、源码/原7文件SHA一致，无回退、无GPU/数据库变更。本机已开启只读空间摘要，提交明确为0；真实浏览器11顶点/13内部点/门口32/历史22号及逐点坐标、刷新/重取/响应式通过。目录点位算法归属与人工标注已区分。类型/Lint/29单元/生产构建/3离线浏览器通过，后端空间专项22通过。3项真实只读浏览器用例均通过；中途GLB因隧道关闭返回502，恢复后已补验GLB/全部相机操作/14点/三图SHA/V1整段播放与Range下载/1440和390布局，无浏览器错误或API写请求。新GPU任务、完整报告和新片闭环仍未完成。

用户已明确批准`burnroom-app:spatial-readonly-aded5eb08095`仅app-server更新及受控应用回退，明确不含GPU任务。一次SSH的执行脚本已准备，8项离线保护回归通过；当前等待用户终端密码执行及远端回执，尚不能标记生产已更新或新接口线上通过。已批准包SHA保持不变，GPU提交/数据库变更/公网仍未授权。执行条件、短暂API中断及失败回退边界见演示清单。

11:20限定生产备份真实完成（`backup-20261118T032043Z-9bae67d3`）：数据库dump格式通过、Room8/V1指定12文件归档、旧镜像回滚标签与三份实际Compose保留，原运行镜像/Compose/输入未变。数据库未恢复验证，非全数据盘/MinIO/帧备份或镜像导出。已准备并离线核对两模块增量候选包，目标`burnroom-app:spatial-readonly-aded5eb08095`，尚未上传/远端构建/切换，需用户明确批准仅app-server更新与受控回退。详细包SHA/范围/维护影响见演示清单及私有中文审核单。GPU任务继续关闭。

11:07真实CPU隔离试跑已通过（`isolate-20261118T030752Z-20270e8d`）：GET200、11顶点/13内部点/门口32/历史22号起火点、7份原文件前后不变、16条独立关联日志。当前两份源码SHA与受测版本一致；只是独立exec内存ASGI试验，不是线上接口已切换。仅备份脚本与回滚审核材料已准备，复用现有备份助手并绑定实际三份Compose；4项离线保护测试通过。备份/恢复仍未执行，执行前须人工暂停项目提交。不会干预4个其他用户GPU进程，部署与GPU测试均仍待单独批准。备份范围/局限及命令见演示清单。

11:01最新回执`preflight-20261118T030153Z-0034bd72`已确认4个不同GPU计算PID均属于其他用户且不在app-server容器，不再重复排查或干预。项目状态及7份原文件核验仍正常。已准备独立Python子进程的CPU空间摘要ASGI GET核验脚本：新模块只在内存装载，日志仅写独立/tmp目录，禁止该核验进程写其他文件/启动外部进程/连接网络；5项离线测试通过，远端执行仍需用户终端密码。隔离试跑不替代生产接口部署。GPU测试、生产备份与镜像切换仍未执行。

最新远端预检（北京时间10:57，回执`preflight-20261118T025705Z-10e30f31`）：实际镜像及三份Compose与预期一致；7份指定原文件SHA一致；8份任务状态无活动/损坏，容器内无渲染进程。GPU查询成功，返回4条计算PID记录（旧版未去重、归属未知），因此全局空闲条件不成立，新GPU测试继续关闭。解释器修正已真实生效为`/usr/bin/python3`。已补充只读PID去重/归属诊断并通过8项离线测试；不得终止未知进程或绕过现有全GPU占用保护。CPU隔离试跑、备份/回滚准备及生产切换尚未执行。

以用户本轮明确授权为准，先不部署。年底规划中的登录、RBAC、管理员、公网网关、Grafana及复杂限流延后；当前冲刺/按钮/API/失败提示/真实联调状态见[演示操作清单](DEMO_20261119.md)。

本地已实现：Room8/R3/test受控配置与后端options核对、明确确认、同源白名单POST代理（默认关闭）、点击锁、提交前存储幂等键、响应不明保留原键与原配置、异步job_id导航、真实GET轮询/错误停止/手动重取/刷新恢复、技术与人工审核独立显示。空间摘要显示组件已实现，需与GLB SHA、版本和点位坐标/集合一致才绘图；默认关闭，未冒充线上已接通。演示滑块与真实提交分离，不允许正式档。

离线验收：类型检查、Lint、27项单元测试、3项Edge浏览器测试及生产构建通过；浏览器提交/轮询使用隔离测试输入，不是GPU出片证据。必要后端回归164项：163通过、1项按既有条件跳过，不连接真实数据库或渲染。三维分包仍有约1MiB体积提示。

本轮只读options确认现有API可达、render_enabled=true、direct_final_enabled=false、test=4秒/12fps/960×540及overview/closeup；本机提交与空间摘要开关均为false。用户恢复MinIO本机19000隧道后，真实GLB/点位/三图/V1完整只读浏览器复验通过；这些仍是已归档资源，不推断为本轮新任务验收。

尚未完成：隔离只读试跑、当前活动任务检查、生产备份/回滚准备、部署批准与切换、新空间接口线上验收、单次GPU批准、浏览器新建真实任务及新MP4验收、受限运行报告展示。没有这些证据，19日完整业务闭环仍未达成。未改后端/引擎/R3/数据库/部署配置，未渲染、未部署、未提交Git。

本轮另通过1项真实Edge只读V1复验（不依赖MinIO隧道）：指定任务恢复/刷新、播放/暂停、12秒定位、整段24秒播放、单字节Range206、下载及SHA一致，未发出API写请求、无浏览器运行/控制台错误。这仍是原归档V1，不是本轮新生成短片。

隧道恢复后的第2项真实Edge只读复验通过：GLB与三张检查图SHA、14/14点位包围盒检查、点位选择与坐标显示、模型旋转/平移/缩放/复位/全屏、V1播放/Range/下载、1440/390布局、无浏览器运行/控制台错误及API写请求。点位包围盒检查仍不等同于边界/人工建筑语义核验。SSH的`-N`隧道认证后保持等待是正常行为，现场演示须保留窗口。

更新：2026-11-13。当前规范从[根README](../README.md)进入；历史过程见[工程归档](archive/20261111_process/engineering_history.md)。工程基线已进入main；用户在服务器完成本场景真实数据导入及核对，版本1。部署、备份与验收证据见[发布记录](RELEASES.md)；Room8 V1未重新渲染。

## 交付状态

| 项目 | 状态与证据 | 剩余边界 |
| --- | --- | --- |
| Room8单房间链路 | 裁切/资产、13点BFS、R3火烟、总览GPU动画与MP4已远端跑通 | 仅Room8已验证，V1有已知限制，暂不重渲染 |
| 正式视频 | 24秒/720p/24fps/576帧；L20实际约6分钟 | 不承诺其他场景同耗时；不是4卡并行 |
| 基线保护 | 关键资产/视频/配置/报告已核验、SHA与私有归档已保存 | 原帧和4份R3参考附件未下载，不是完整灾难恢复包 |
| 正式源码去重 | fd3b372：唯一新路径，SQL为backend/database；3be7124已通过远端最小验收，当前main含f29d662 | 完整视频沿用原V1证据，标签另行决定 |
| 代码回归 | 操作日志实现后329项：327通过、2项跳过，runner总耗时171.003秒；新增26项日志回归 | 真实PostgreSQL/可选Matplotlib未运行；本地Python3.13/Pydantic2.10.6不代替远端原依赖；先前9项F6/F7合成结果为历史证据 |
| 首批登记回归 | 359项：357通过、2跳过；新增30项；真实V1副本只读计划通过；随后由用户完成远端登记验收 | 离线结果与远端证据分开，不代表新增渲染或远端失败注入 |
| 任务API回归/远端 | 最终400项：398通过、2跳过，新增41项；57b53f1已部署并由API生成4秒48帧GPU短片，80.125秒 | 同键复用/新旧视频Range通过；完整trace、远端故障注入及视觉审核未核对 |
| 文档 | 根清单、三份当前指南、主题归档和日志规则已整理 | 新增模块同步清单，历史归档与V1发布证据不改写 |
| 户型/点位 | 本场景6条房间记录、22点XY已核验 | 不是6个有效渲染房间；Room11无效，32门口，42户型外 |
| PostgreSQL | 真实导入版本1：6房间/5有效/22点；追加Room8指定交付6份，数据库任务1及输入/输出关联核对通过 | 仅本场景和指定产物；未演练生产故障恢复 |
| MinIO | 两个专用私有桶已完成Room8指定6份交付上传回读及重复登记；视频资产64签名Range返回206 | 原帧/完整报告及本次API测试短片未上传；浏览器整段播放未重新验收 |
| 全链路日志 | 公共组件、全HTTP中间件、主要CLI与Room8追踪已实现；远端HTTP及GPU单帧任务关联日志已落盘验收 | 真实按钮未验收；诊断tools、全部静帧入口和监控网页未接入 |
| 新版任务API | 已部署57b53f1，来源/旧任务查询、test创建→GPU出片、Range及同键复用已远端核对 | 当前显式开启提交，直接正式出片关闭；历史分页/冲突/故障/完整trace待远端核验，无队列、HTTP取消/续跑或自动上传 |
| 网页 | 四页精简及Room8真实GLB/14点/三张检查图/V1视频/历史只读接入完成 | 边界与实际起火点缺少接口；提交及持久化按钮日志待接入，不调用旧渲染API |
| 第二房间/东莞入口 | 未验证/未部署 | 可传room_id不等于通用验收；公网认证/存储待确认 |

## 已知限制

Room8采用floor_z=-1.35m工程近似，未确认真实地板/平台/吊顶/墙厚，也未完成灾前重建。各点相对激活约8秒火焰退场，后半段以烟为主；Hybrid、复杂积顶和按墙体裁切火烟未实现。点位在房间内不等于火烟体积不越界，仍需人工视觉检查。

文件状态是任务运行依据，数据库只管理关系/摘要。新版锁不能原子阻止旧API或其他用户非协作任务；维护期需冻结提交。登录、权限和公网交付未完成，内部MVP不能直接公开暴露。

## 后续顺序与门禁

| 顺序 | 交付 | 验收条件 |
| --- | --- | --- |
| 1 已完成 | 基线保护、去重、文档、操作日志与服务器最小验收 | 离线回归及3be7124远端证据见发布记录；单帧图仍待人工审核 |
| 2 已完成 | 工程基线进入main | 本地及origin/main为f29d662；tag另行决定 |
| 3 已完成 | 本场景真实数据库导入 | 版本1；导入前备份恢复、6房间/22点、人工关系、幂等和API核对通过 |
| 4 已完成 | 新版Room8指定6份交付登记MinIO | 上传回读、重复登记、数据库关系及服务器签名Range读取已验收，见发布记录 |
| 5 核心路径已验收 | Room8/R3任务API，57b53f1 | 来源/旧任务、4秒48帧NVIDIA出片、80.125秒、Range、同键复用；其余边界见RELEASES |
| 6 进行中 | 前端骨架及Room8真实资源只读预览已落地 | 下一步补足边界/起火点元数据，再接受控提交与按钮日志；不自动重渲染 |
| 后续 | 第二房间、生命周期、Hybrid、权限、东莞展示 | 独立任务，不混入文档或自动重渲染V1 |

工程基线与真实导入已完成；后续改动按任务提交和验收，不自动合并或部署。V1资产/任务绑定不随新提交改写；标签另行决定。

登记与任务API在feat/room8-web-registration-api完成。首批822528a通过独立/tmp目录登记；第二批57b53f1部署及测试任务20261113T125240Z_20263360（attempt=20261113T125240Z_6a2e5d、database_job_id=2）的验收范围保持不变。

2026-11-16：从同步提交f2fc0ef派生的feature/frontend-mvp已实现第一阶段中文前端。四页覆盖六个业务模块；参数仅为本地演示草稿，未接通功能禁用并标记待接入。类型检查、Lint、生产构建、11项离线回归与2项Edge浏览器检查通过；1440/390像素四页无横向溢出、无运行时异常或业务API请求。日志只完成事件/请求契约与脱敏关联回归，没有可信接收/存储/查询或真实按钮全链路验收。下一阶段接真实GLB、点位、检查图与原V1视频，再接受控任务。未修改引擎、R3、数据库、生产部署或既有API；未执行渲染、Git提交或推送。


## 2026-11-16：真实Room8只读前端验收

四页UI已精简：180px主导航、统一连接状态、真实来源/资产列表、大三维视口、折叠参数及默认折叠诊断。参数仍为本地演示草稿，所有写操作灰色禁用。

本次只读实测：172.25.76.201:8000新版options/sources/catalog/jobs可达。SSH握手及主机密钥匹配正常，自动批处理认证因无密钥失败；用户随后在自己的终端密码认证成功，并保持127.0.0.1:19000→服务器127.0.0.1:9000隧道。未修改SSH、防火墙、Docker或生产服务。

实际读取：scene=KK-EEz16cmU14，Room8，asset_version=20261102T025550Z-7f677509；数据库房间ID由sources动态解析，未写死。GLB及三张检查图经本机代理校验登记大小与SHA，原V1任务20261105T040552Z_91f5fb7d的视频24秒/576帧通过整段播放、12秒定位、Range206、整文件SHA与浏览器下载验收。14个实际关联点按(x,z,-y)转换一次，14/14位于模型包围盒内；不等同于墙面/地板人工核验。

类型检查、Lint、生产构建、14项离线测试、2项默认离线浏览器测试及1项显式真实资源浏览器验收通过。真实验收含旋转/平移/缩放/复位/全屏、三图、V1视频和1440/390布局。三维资源按需加载，构建存在约1MiB三维分包提示，不属于构建失败。

缺口：新版接口未提供已核验房间边界多边形、实际起火点、GPU摘要及完整报告；不推断补造。新任务/自由参数/可信按钮日志接收/公网仍未开放。原V1文件、R3、引擎、数据库及既有API均未变；未创建渲染任务，未提交或推送Git。

## 2026-11-16：只读工作台完善与空间元数据核对

从用户已提交的5f10c9e继续，工作区开始时干净。新增真实点位选择/高亮、原始和GLB坐标、图例与资源版本详情。刷新失败保留上次数据并标注非实时，恢复按业务身份匹配版本；增加读取超时、取消和媒体失败重取。三维改为按需绘制，Drei按模块引入，构建转换模块数由2147降至1897；三维分包仍约1MiB，不宣称下载体积已显著下降。

核对生成源码：candidate包含polygon_raw_xy/ignition_device，基础manifest包含裁切多边形、工程地板、坐标约定、candidate_sha256和文件指纹，任务快照inputs.timeline.start_point及guards可绑定特定历史任务。仅完成来源核对，未取得服务器原候选/manifest/快照进行独立实测；拟议摘要接口和校验门禁见frontend_spatial_metadata.md，当前没有新增后端路由或在网页伪画边界/起火点。

类型检查、Lint、生产构建、21项离线回归、2项默认浏览器检查通过。显式真实Room8浏览器验收通过，新增点位详情/版本信息核对，并复查模型操作、三图、V1完整播放/定位/Range/下载及响应式。没有创建新任务、自由调参、引擎/R3/数据库/生产配置变更、部署或Git提交。

## 2026-11-17：历史任务只读空间摘要（本地实现，未部署）

新增GET /api/room-jobs/{job_id}/spatial-context，仅依据明确任务及其冻结签名/数据指纹返回最小边界、起火点、成员和坐标摘要。核对manifest/candidate/GLB/原点位、成员/传播事件，读取结束重验数据SHA；拒绝路径错配、JSON重复键/非有限值和无效边界，不连接数据库、MinIO或调用渲染。原历史源码guard不换成当前代码，不修改旧签名。layout_version_id无文件证据时为null，返回alignment/review指纹与file_fingerprints_only，不猜主键；verified仅限file_consistency_only。

复用公共operation_logging关联trace/request/job及verify_snapshot/verify_asset/verify_membership/recheck_fingerprints阶段；服务和测试已登记到路径/打包白名单，build.ps1仅增加模块，不执行部署或改变生产Compose。前端本机只读代理允许新路由，但UI没有提前请求或绘制边界。

新电脑在忽略目录release/out/backend-test-env准备了Python3.11.9与requirements依赖，没有修改系统PATH或远端环境。测试前恢复SQL及R1工作区为其Git批准字节（仅换行恢复，无内容/校验值变更，R2/R3不改）；进程内TEMP/TMP使用项目test-temp避免8.3短路径，PowerShell脚本策略仅限离线测试进程。未修改生产数据库或已应用迁移。

生产服务器尚未部署新接口，也没有取得原candidate/manifest/快照的独立校验结果。后续先原文件只读验收、审核部署，再接网页边界/历史起火点；受控新任务另行安排。当前仍无新渲染、真实数据库写入、公网发布或Git提交。

本轮最终离线回归420项（418通过、2跳过），空间摘要专项20项通过；前端21项测试及2项默认浏览器测试、类型/Lint/构建通过。证据位于忽略目录release/out/spatial-context-verified-regression.json；服务器新接口、原文件指纹及其日志尚未验收。

2026-11-17服务器原文件副本核验：用户只读下载7份指定输入，修正pose.translation兼容后通过新服务校验，V1指纹一致。22项空间摘要专项通过，全量422项（420通过、2跳过）。审核包为burnroom-deploy-package-v1.0.0-20261117-175145789-22a9be86.tar.gz，383216字节，SHA256=dcd4fa37c5f5e7def9ca126b231e560e22bbc22b48622e892d87d448c7ce3392；含尚未提交的兼容修正，不冒充纯a695f778。用户已回传当前镜像room-jobs-57b53f1及实际三份Compose标签；部署计划保留三文件并追加仅image的第四覆盖，仅更新app-server。当前仍未上传、构建服务器镜像或切换服务，等待部署审核，网页边界/起火点尚未接入。
