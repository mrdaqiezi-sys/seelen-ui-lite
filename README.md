# YAO Ui

YAO Ui 是 [Seelen UI](https://github.com/eythaann/Seelen-UI)（作者 eythaann，AGPL-3.0）的二开 fork，自己用。非原创，原项目署名与许可证完整保留。

本仓库采用补丁仓方式：只存放二开补丁 `yao-ui.patch` 与 CI workflow，构建时克隆上游固定 commit `63c14f8`（v2.9.0）后 apply 补丁。

## 轻量化改动

- 动态壁纸默认关（不建全屏 WebView）
- 性能模式 Minimal（关窗口动画/重特效），平铺动画关
- 遥测整删（原版默认开且无开关，每 10 分钟外连）
- 云备份同步、季节活动默认关；GameMode 挂起 WebView
- apps-menu 改 lazy，flyouts 默认禁用；通知/语言轮询降频
- yao-dark 实色主题（无透明/无模糊/无动画），默认中文
- 改名 YAO Ui，更新源指向本仓库 Release（签名密钥待备）

常驻 WebView 估算单屏 3 个（原版约 7 个），待真机实测。

## 构建

GitHub Actions `build.yml`：push 或手动触发，windows-2025 runner 克隆上游、apply 补丁、构建 NSIS 安装包并上传 artifact。签名密钥未备，构建关闭 updater artifacts 且 `--no-sign`，暂不发 Release。
