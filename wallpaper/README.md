# YAO Ui 壁纸模块 v1（核心逻辑，独立于 Seelen 主体）

- `yao_wallpaper.py`：本地库扫描/分类/收藏持久化/定时轮换/多屏分配；Wallhaven/Bing 免费源拉取（免账号，条目带来源与授权标注）；Wallpaper Engine 可选探测（未装优雅降级，scene 只登记调用控制、不解析私有 pkg）；动态壁纸暂停策略（默认关/全屏暂停/电池暂停/与 WE 二选一/限帧 30）。
- `tests/test_yao_wallpaper.py`：11 个自测，`python3 -m unittest discover -s tests -v`。
- 未完成：接入 Seelen 主体 UI 与实际设壁纸（Windows API）、下载缓存、真机占用实测、WE 真机探测（姚总未装）。
- 不接 Lume 付费库，不绕付费墙。
