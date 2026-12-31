"""YAO Ui 自有免费壁纸库核心模块 v1（独立于 Seelen 主体，可自测）。

范围：本地库扫描/分类/收藏/定时轮换、Wallhaven/Bing 免费源拉取（免账号）、
Wallpaper Engine 可选探测（优雅降级，scene 不解析私有格式）、动态壁纸暂停策略。
不接 Lume 账号/付费壁纸库，不绕付费墙。仅标准库。
"""
from __future__ import annotations

import hashlib
import json
import os
import random
import time
import urllib.request
from dataclasses import dataclass, field, asdict
from pathlib import Path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".webm", ".gif"}
WEB_EXTS = {".html", ".htm"}


def classify(path: str | Path) -> str:
    ext = Path(path).suffix.lower()
    if ext in IMAGE_EXTS:
        return "image"
    if ext in VIDEO_EXTS:
        return "video"
    if ext in WEB_EXTS:
        return "web"
    return "unknown"


@dataclass
class Wallpaper:
    path: str
    kind: str
    source: str = "local"          # local / wallhaven / bing / wallpaper-engine
    license_note: str = "用户自有文件"
    favorite: bool = False
    tags: list = field(default_factory=list)
    size: int = 0

    @property
    def id(self) -> str:
        return hashlib.sha1(self.path.encode()).hexdigest()[:12]


class LocalLibrary:
    """本地壁纸库：扫描、分类、收藏（持久化 JSON）、定时轮换、多屏分配。"""

    def __init__(self, state_file: str | Path):
        self.state_file = Path(state_file)
        self.items: dict[str, Wallpaper] = {}
        self._load_state()

    def _load_state(self):
        self._favorites: set[str] = set()
        if self.state_file.exists():
            try:
                data = json.loads(self.state_file.read_text(encoding="utf-8"))
                self._favorites = set(data.get("favorites", []))
            except (ValueError, OSError):
                self._favorites = set()

    def _save_state(self):
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(
            json.dumps({"favorites": sorted(self._favorites)}, ensure_ascii=False),
            encoding="utf-8")

    def scan(self, folder: str | Path, recursive: bool = True) -> int:
        folder = Path(folder)
        if not folder.is_dir():
            return 0
        added = 0
        walker = folder.rglob("*") if recursive else folder.glob("*")
        for p in walker:
            if not p.is_file():
                continue
            kind = classify(p)
            if kind == "unknown":
                continue
            wp = Wallpaper(path=str(p), kind=kind, size=p.stat().st_size)
            wp.favorite = wp.id in self._favorites
            if wp.id not in self.items:
                added += 1
            self.items[wp.id] = wp
        return added

    def by_kind(self, kind: str) -> list[Wallpaper]:
        return [w for w in self.items.values() if w.kind == kind]

    def set_favorite(self, wp_id: str, fav: bool = True) -> bool:
        if wp_id not in self.items:
            return False
        self.items[wp_id].favorite = fav
        (self._favorites.add if fav else self._favorites.discard)(wp_id)
        self._save_state()
        return True

    def favorites(self) -> list[Wallpaper]:
        return [w for w in self.items.values() if w.favorite]


class Rotator:
    """定时轮换：间隔秒数、收藏优先、避免连续重复、多屏分别取图。"""

    def __init__(self, library: LocalLibrary, interval_secs: int = 1800,
                 favorites_only: bool = False, seed: int | None = None):
        self.library = library
        self.interval_secs = max(10, interval_secs)
        self.favorites_only = favorites_only
        self._rng = random.Random(seed)
        self._last_id: str | None = None
        self._next_at: float = 0.0

    def _pool(self) -> list[Wallpaper]:
        pool = self.library.favorites() if self.favorites_only else list(self.library.items.values())
        return [w for w in pool if w.kind == "image"] or pool

    def due(self, now: float | None = None) -> bool:
        return (now if now is not None else time.time()) >= self._next_at

    def next(self, now: float | None = None) -> Wallpaper | None:
        pool = self._pool()
        if not pool:
            return None
        candidates = [w for w in pool if w.id != self._last_id] or pool
        pick = self._rng.choice(candidates)
        self._last_id = pick.id
        self._next_at = (now if now is not None else time.time()) + self.interval_secs
        return pick

    def assign_monitors(self, monitor_count: int) -> list[Wallpaper | None]:
        pool = self._pool()
        if not pool or monitor_count <= 0:
            return [None] * max(0, monitor_count)
        shuffled = pool[:]
        self._rng.shuffle(shuffled)
        return [shuffled[i % len(shuffled)] for i in range(monitor_count)]


# ---------- 免费源（免账号，标注来源） ----------

def _fetch_json(url: str, timeout: int = 15) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "YAO-Ui/0.1 (free wallpaper client)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_wallhaven(query: str = "", limit: int = 10, fetcher=_fetch_json) -> list[Wallpaper]:
    """Wallhaven 公开 API 免 key 查 SFW。来源与授权标注随条目返回。"""
    from urllib.parse import quote
    url = ("https://wallhaven.cc/api/v1/search?purity=100&sorting=toplist"
           f"&q={quote(query)}")
    data = fetcher(url)
    out = []
    for item in data.get("data", [])[:limit]:
        out.append(Wallpaper(
            path=item.get("path", ""), kind="image", source="wallhaven",
            license_note=f"Wallhaven 公开图，作者页 {item.get('url','')}，使用遵循原作者授权",
            size=int(item.get("file_size", 0) or 0)))
    return out


def fetch_bing_daily(fetcher=_fetch_json) -> list[Wallpaper]:
    """Bing 每日一图公开接口。"""
    url = "https://www.bing.com/HPImageArchive.aspx?format=js&idx=0&n=8&mkt=zh-CN"
    data = fetcher(url)
    out = []
    for img in data.get("images", []):
        out.append(Wallpaper(
            path="https://www.bing.com" + img.get("url", ""), kind="image",
            source="bing",
            license_note=f"Bing 每日一图：{img.get('copyright','')}，仅作个人桌面使用"))
    return out


# ---------- Wallpaper Engine 可选探测 ----------

STEAM_WORKSHOP_REL = Path("steamapps/workshop/content/431960")  # WE 的 Steam appid


def detect_wallpaper_engine(steam_roots: list[str | Path] | None = None,
                            exists=os.path.isdir) -> dict:
    """探测 Steam 工坊 WE 目录。未装返回 available=False 优雅降级，不报错。"""
    if steam_roots is None:
        steam_roots = [r"C:\Program Files (x86)\Steam", r"D:\Steam", r"E:\Steam"]
    for root in steam_roots:
        workshop = Path(root) / STEAM_WORKSHOP_REL
        if exists(str(workshop)):
            return {"available": True, "workshop_dir": str(workshop)}
    return {"available": False, "workshop_dir": None,
            "note": "未探测到 Wallpaper Engine，走免费源与本地库"}


def import_we_workshop(workshop_dir: str | Path) -> list[Wallpaper]:
    """导入已订阅壁纸：视频/网页/图片可由 YAO Ui 播放；scene 只登记为
    we-scene（调用 WE 本体播放、YAO Ui 做切换/暂停控制），不解析私有 pkg。"""
    base = Path(workshop_dir)
    out: list[Wallpaper] = []
    if not base.is_dir():
        return out
    for item_dir in sorted(p for p in base.iterdir() if p.is_dir()):
        meta = {}
        project = item_dir / "project.json"
        if project.exists():
            try:
                meta = json.loads(project.read_text(encoding="utf-8", errors="ignore"))
            except ValueError:
                meta = {}
        wtype = str(meta.get("type", "")).lower()
        if wtype == "scene":
            out.append(Wallpaper(
                path=str(item_dir), kind="we-scene", source="wallpaper-engine",
                license_note="WE 场景壁纸：调用 WE 本体播放，不解析私有格式"))
            continue
        for p in sorted(item_dir.iterdir()):
            if p.is_file() and classify(p) != "unknown":
                out.append(Wallpaper(
                    path=str(p), kind=classify(p), source="wallpaper-engine",
                    license_note="用户已订阅的 WE 工坊壁纸，个人使用"))
                break
    return out


# ---------- 动态壁纸暂停策略 ----------

@dataclass
class DynamicPolicy:
    enabled: bool = False          # 默认关
    max_fps: int = 30              # 限帧
    pause_on_fullscreen: bool = True
    pause_on_battery: bool = True
    muted: bool = True

    def should_play(self, *, fullscreen_app: bool = False, on_battery: bool = False,
                    we_active: bool = False) -> bool:
        if not self.enabled:
            return False
        if we_active:
            return False           # 与 WE 二选一，防双开吃占用
        if self.pause_on_fullscreen and fullscreen_app:
            return False
        if self.pause_on_battery and on_battery:
            return False
        return True

    def frame_interval_ms(self) -> float:
        return 1000.0 / max(1, min(self.max_fps, 60))
