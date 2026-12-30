# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: release-v2-readonly.spec.ts >> 真实发布后：空间配置点击读取，保持工程假设标注
- Location: e2e-live\release-v2-readonly.spec.ts:20:1

# Error details

```
Test timeout of 20000ms exceeded.
```

# Page snapshot

```yaml
- generic [ref=e3]:
  - complementary [ref=e4]:
    - link "火灾可视化平台首页" [ref=e5] [cursor=pointer]:
      - /url: /scenes
      - generic [ref=e9]:
        - strong [ref=e10]: 火灾可视化平台
        - generic [ref=e11]: 空间 · 火灾 · 可视化
    - generic [ref=e12]: 工作空间
    - navigation "主导航" [ref=e13]:
      - link "场景资源库 数据与资产" [ref=e14] [cursor=pointer]:
        - /url: /scenes
        - generic [ref=e19]:
          - strong [ref=e20]: 场景资源库
          - generic [ref=e21]: 数据与资产
      - link "火灾处理与渲染工作台 房间 → 火烟 → 视频" [ref=e22] [cursor=pointer]:
        - /url: /workbench
        - generic [ref=e25]:
          - strong [ref=e26]: 火灾处理与渲染工作台
          - generic [ref=e27]: 房间 → 火烟 → 视频
      - link "视频结果 进度 · 播放 · 下载" [ref=e28] [cursor=pointer]:
        - /url: /results
        - generic [ref=e31]:
          - strong [ref=e32]: 视频结果
          - generic [ref=e33]: 进度 · 播放 · 下载
    - generic [ref=e38]:
      - strong [ref=e39]: 基线保护
      - generic [ref=e40]: 不改写原始资产与 R3 配置
  - generic [ref=e41]:
    - banner [ref=e42]:
      - generic [ref=e43]:
        - text: 工作空间
        - generic [ref=e46]: 火灾处理与渲染工作台
      - generic "显示最近一次元数据读取结果，不代表持续心跳" [ref=e47]:
        - text: 真实服务读取失败
        - button "重新获取" [ref=e55] [cursor=pointer]
        - text: 本地开发
    - main [ref=e57]:
      - alert [ref=e58]:
        - strong [ref=e59]: 服务端返回错误，请凭追踪编号排查
        - paragraph [ref=e60]: 尚无可用资源。 请确认前端/API连接；GLB与检查图另需保持MinIO隧道运行。连接恢复后点击顶部“重新获取”，不会自动创建或重试渲染任务。
        - code [ref=e61]: 追踪编号：02ccfd91-a38e-4d43-bd64-58f3f1ca5fb9
      - generic [ref=e62]:
        - generic [ref=e64]:
          - generic [ref=e65]: 工作流程 / 02
          - heading "火灾处理与渲染工作台" [level=1] [ref=e66]
          - paragraph [ref=e67]: 先确认房间，再核对火烟参数和视频设置。
        - navigation "工作台步骤" [ref=e68]:
          - button "1. 房间处理" [ref=e69] [cursor=pointer]
          - button "2. 火灾渲染参数" [disabled] [ref=e70]
          - button "3. 视频设置" [disabled] [ref=e71]
        - generic [ref=e72]:
          - generic [ref=e73]:
            - paragraph [ref=e74]: 请先选择已登记房间
            - generic [ref=e75]:
              - generic [ref=e76]:
                - generic "预览内容" [ref=e77]:
                  - button "三维模型" [pressed] [ref=e78] [cursor=pointer]
                - button "全屏" [disabled] [ref=e82]
              - generic [ref=e89]:
                - heading "三维模型待接入" [level=2] [ref=e90]
                - paragraph [ref=e91]: 请先连接并选择已登记的真实资源。
              - generic [ref=e92]:
                - generic [ref=e93]: 鼠标旋转 · 右键平移 · 滚轮缩放
                - button "视角复位" [disabled] [ref=e94]
                - button "重新获取" [disabled] [ref=e98]
            - paragraph [ref=e104]: 此处查看扫描模型；浏览器视角不会改变成片机位，火烟不在浏览器中实时模拟。
          - region "当前步骤设置" [ref=e105]:
            - heading "房间处理" [level=2] [ref=e106]
            - generic [ref=e107]: 选择房间
            - combobox "选择房间" [disabled] [ref=e108]:
              - option "暂无可用房间" [selected]
            - paragraph [ref=e109]: 尚未取得当前房间模型。
            - region "空间检查项目与结果" [ref=e110]:
              - heading "空间检测" [level=3] [ref=e111]
              - button "一键检测" [disabled] [ref=e112]
              - paragraph [ref=e113]: 点击一键检测后显示结果；以下项目只读。
              - generic [ref=e114]:
                - generic [ref=e115]:
                  - text: 房间边界
                  - textbox "房间边界" [ref=e116]
                - generic [ref=e117]:
                  - text: 参考地面高度
                  - textbox "参考地面高度" [ref=e118]
                - generic [ref=e119]:
                  - text: 工程屋顶高度
                  - textbox "工程屋顶高度" [ref=e120]
                - generic [ref=e121]:
                  - text: 工程净高
                  - textbox "工程净高" [ref=e122]
                - generic [ref=e123]:
                  - text: 扫描点位
                  - textbox "扫描点位" [ref=e124]
                - generic [ref=e125]:
                  - text: 起火参考区域
                  - textbox "起火参考区域" [ref=e126]
                - generic [ref=e127]:
                  - text: 自动地板／顶面识别
                  - textbox "自动地板／顶面识别" [ref=e128]
                - generic [ref=e129]:
                  - text: 实测净高
                  - textbox "实测净高" [ref=e130]
                - generic [ref=e131]:
                  - text: 火源低位落点／穿模
                  - textbox "火源低位落点／穿模" [ref=e132]
              - status [ref=e133]: 空间信息服务暂不可用。
            - generic [ref=e134]:
              - checkbox "确认使用当前已登记房间" [disabled] [ref=e135]
              - text: 确认使用当前已登记房间
            - status [ref=e136]: 请先完成空间检查，再确认当前房间。
        - generic [ref=e137]:
          - button "上一步" [disabled] [ref=e138]
          - generic [ref=e139]: 1 / 3 · 房间处理
          - button "下一步" [disabled] [ref=e140]
      - generic [ref=e141]:
        - generic [ref=e142]: 燃境 BurnScape · 实验室科研原型
        - generic [ref=e143]: 程序化视觉演示，非 CFD 火灾动力学仿真
```