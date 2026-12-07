"""IP 代理池（轻量版，移植自 finance-ontology-v2/core/proxy）。

与参考实现的差异：
- 无 Django/PostgreSQL：状态存 data/ashare/proxy_state.json
- 代理来源：ASHARE_PROXY_API（返回纯文本 ip:port 列表的接口）或
  ASHARE_PROXY_FILE / data/ashare/proxies.txt（每行一个代理）
- 只在"限流/连接被拒"时使用代理：直连优先，失败后取最快可用代理重试一次
- 连续失败 3 次的代理自动移除；成功次数与响应时间参与排序

用法：
    pool = ProxyPool.from_env()          # 未配置任何代理源时返回 None
    ctx = proxy_context(pool)            # akshare/requests 走 HTTP_PROXY 环境变量
    text = http_get(url, proxy=p)        # urllib 显式指定代理

命令行（可选，用于刷新/验证代理）：
    python3 scripts/ashare/proxy_pool.py --refresh --crawl
"""

from __future__ import annotations

import http.client
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PROXY_FILE = REPO_ROOT / "data" / "ashare" / "proxies.txt"
DEFAULT_STATE_FILE = REPO_ROOT / "data" / "ashare" / "proxy_state.json"

MAX_FAIL_COUNT = 3
VERIFY_URL = "https://qt.gtimg.cn/q=sh000001"
VERIFY_TIMEOUT = 5.0

_proxy_env_lock = threading.RLock()
_POOL_CACHE: ProxyPool | None = None
_POOL_CACHE_LOCK = threading.Lock()

_PROXY_RE = re.compile(
    r"^(?:(?P<scheme>https?|socks5)://)?"
    r"(?P<host>\d{1,3}(?:\.\d{1,3}){3}):(?P<port>\d{1,5})$"
)


# ── 解析与错误判定 ──────────────────────────────────────────────


def parse_proxy_list(text: str) -> list[str]:
    """解析代理列表文本：每行 ip:port 或 scheme://ip:port，忽略注释与空行。"""
    out: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = _PROXY_RE.match(line)
        if not m:
            continue
        scheme = m.group("scheme") or "http"
        out.append(f"{scheme}://{m.group('host')}:{m.group('port')}")
    return out


def is_rate_limit_error(exc: BaseException) -> bool:
    """判断异常是否属于限流/连接被拒，值得换代理重试。"""
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (403, 429, 503)
    if isinstance(
        exc,
        (
            ConnectionResetError,
            ConnectionAbortedError,
            TimeoutError,
            socket.timeout,
            http.client.RemoteDisconnected,
        ),
    ):
        return True
    text = f"{type(exc).__name__}: {exc}".lower()
    return any(
        key in text
        for key in (
            "remote end closed",
            "connection aborted",
            "timed out",
            "too many requests",
            "rate limit",
            "429",
        )
    )


# ── 代理池 ─────────────────────────────────────────────────────


class ProxyPool:
    """文件持久化的代理池：取最快代理、反馈成功/失败、失败 3 次移除。"""

    def __init__(self, proxies: list[str] | None = None, state_file: Path | None = None):
        self.state_file = Path(state_file) if state_file else DEFAULT_STATE_FILE
        self._lock = threading.RLock()
        self._proxies: dict[str, dict] = {}
        self._load()
        for addr in proxies or []:
            self.add(addr)

    # ── 加载/保存 ──

    def _load(self) -> None:
        try:
            raw = json.loads(self.state_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        for addr, meta in (raw.get("proxies") or {}).items():
            self._proxies[addr] = {
                "elapsed": float(meta.get("elapsed", 0.0)),
                "fail": int(meta.get("fail", 0)),
                "success": int(meta.get("success", 0)),
                "last_used": meta.get("last_used"),
            }

    def _save(self) -> None:
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            payload = {"proxies": self._proxies}
            self.state_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        except OSError as exc:
            print(f"警告: 代理池状态保存失败（{exc}）", file=sys.stderr)

    # ── 增删查 ──

    def add(self, addr: str, elapsed: float = 0.0) -> str:
        normalized = _normalize(addr)
        with self._lock:
            self._proxies.setdefault(
                normalized,
                {"elapsed": float(elapsed), "fail": 0, "success": 0, "last_used": None},
            )
            self._save()
        return normalized

    def has(self, addr: str) -> bool:
        return _normalize(addr) in self._proxies

    def fail_count(self, addr: str) -> int:
        return self._proxies.get(_normalize(addr), {}).get("fail", 0)

    def success_count(self, addr: str) -> int:
        return self._proxies.get(_normalize(addr), {}).get("success", 0)

    def available(self) -> bool:
        return self.get(candidate_only=True) is not None

    def get(self, candidate_only: bool = False) -> str | None:
        """取响应最快、最久未用的可用代理；candidate_only 时不更新使用时间。"""
        with self._lock:
            candidates = [
                (addr, meta)
                for addr, meta in self._proxies.items()
                if meta.get("fail", 0) < MAX_FAIL_COUNT
            ]
            if not candidates:
                return None
            addr, meta = min(
                candidates,
                key=lambda item: (item[1].get("elapsed", 0.0), item[1].get("last_used") or ""),
            )
            if not candidate_only:
                meta["last_used"] = time.strftime("%Y-%m-%dT%H:%M:%S")
                self._save()
            return addr

    def report_success(self, addr: str, elapsed: float = 0.0) -> None:
        with self._lock:
            meta = self._proxies.get(_normalize(addr))
            if meta is None:
                return
            meta["success"] = meta.get("success", 0) + 1
            meta["fail"] = 0
            if elapsed > 0:
                n = meta["success"]
                meta["elapsed"] = round((meta["elapsed"] * (n - 1) + elapsed) / n, 3)
            self._save()

    def report_failure(self, addr: str) -> None:
        with self._lock:
            key = _normalize(addr)
            meta = self._proxies.get(key)
            if meta is None:
                return
            meta["fail"] = meta.get("fail", 0) + 1
            if meta["fail"] >= MAX_FAIL_COUNT:
                self._proxies.pop(key, None)
            self._save()

    # ── 来源 ──

    def refresh_from_text(self, text: str) -> int:
        """从文本列表补充代理，返回新增数量。"""
        added = 0
        for addr in parse_proxy_list(text):
            if not self.has(addr):
                self.add(addr)
                added += 1
        return added

    def refresh_from_api(self, url: str, timeout: float = 10.0) -> int:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = resp.read().decode("utf-8", errors="replace")
        return self.refresh_from_text(text)

    @classmethod
    def from_env(cls, state_file: Path | None = None) -> ProxyPool | None:
        """按 ASHARE_PROXY_API → ASHARE_PROXY_FILE → data/ashare/proxies.txt 顺序加载。"""
        pool = cls(state_file=state_file)
        api = os.environ.get("ASHARE_PROXY_API")
        file_env = os.environ.get("ASHARE_PROXY_FILE")
        if api:
            try:
                pool.refresh_from_api(api)
            except OSError as exc:
                print(f"警告: 代理 API 拉取失败（{exc}），改用文件源", file=sys.stderr)
        if file_env and Path(file_env).exists():
            pool.refresh_from_text(Path(file_env).read_text(encoding="utf-8"))
        elif DEFAULT_PROXY_FILE.exists():
            pool.refresh_from_text(DEFAULT_PROXY_FILE.read_text(encoding="utf-8"))
        if not (api or file_env or DEFAULT_PROXY_FILE.exists()) and not pool._proxies:
            return None
        return pool


def get_proxy_pool() -> ProxyPool | None:
    """进程级单例；未配置代理源时返回 None（保持原直连行为）。"""
    global _POOL_CACHE
    if _POOL_CACHE is None:
        with _POOL_CACHE_LOCK:
            if _POOL_CACHE is None:
                _POOL_CACHE = ProxyPool.from_env()
    return _POOL_CACHE


def reset_proxy_pool_cache() -> None:
    """测试用：清空单例缓存。"""
    global _POOL_CACHE
    _POOL_CACHE = None


# ── 代理上下文与限流回退 ───────────────────────────────────────


@contextmanager
def env_proxy(addr: str):
    """临时设置 HTTP_PROXY/HTTPS_PROXY，供 akshare/requests 等读环境变量的库使用。"""
    with _proxy_env_lock:
        old_http = os.environ.get("HTTP_PROXY")
        old_https = os.environ.get("HTTPS_PROXY")
        os.environ["HTTP_PROXY"] = addr
        os.environ["HTTPS_PROXY"] = addr
    try:
        yield
    finally:
        with _proxy_env_lock:
            if old_http is None:
                os.environ.pop("HTTP_PROXY", None)
            else:
                os.environ["HTTP_PROXY"] = old_http
            if old_https is None:
                os.environ.pop("HTTPS_PROXY", None)
            else:
                os.environ["HTTPS_PROXY"] = old_https


@contextmanager
def proxy_context(pool: ProxyPool | None):
    """取一个代理并在上下文中生效；无代理时保持直连。"""
    addr = pool.get() if pool else None
    if not addr:
        yield None
        return
    try:
        with env_proxy(addr):
            yield addr
        pool.report_success(addr)
    except Exception:
        pool.report_failure(addr)
        raise


def run_with_proxy_retry(call, pool: ProxyPool | None = None):
    """先直连执行 call(None)；限流/连接错误且有代理时，换代理重试一次。

    call 接收 proxy url 或 None，返回结果：
        akshare:  with env_proxy(p) if p else nullcontext(): ...
        urllib:   http_get(url, timeout, proxy=p)
    """
    try:
        return call(None)
    except Exception as exc:
        if pool is None or not is_rate_limit_error(exc):
            raise
        addr = pool.get()
        if not addr:
            raise
        try:
            result = call(addr)
        except Exception:
            pool.report_failure(addr)
            raise
        pool.report_success(addr)
        return result


def verify_proxy(addr: str, url: str = VERIFY_URL, timeout: float = VERIFY_TIMEOUT) -> float | None:
    """用验证地址测一次代理，返回耗时（秒）；失败返回 None。"""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": addr, "https": addr}))
    start = time.monotonic()
    try:
        with opener.open(req, timeout=timeout) as resp:
            resp.read(64)
    except (OSError, urllib.error.URLError):
        return None
    return round(time.monotonic() - start, 3)


# 免费代理源（与参考项目一致；仅在显式 --crawl 时使用）
FREE_PROXY_SOURCES = (
    (
        "89ip",
        (
            "https://www.89ip.cn/index_1.html",
            "https://www.89ip.cn/index_2.html",
        ),
    ),
    (
        "ip3366",
        (
            "http://www.ip3366.net/?stype=1&page=1",
            "http://www.ip3366.net/?stype=3&page=1",
        ),
    ),
)
_IP_PORT_RE = re.compile(r"(\d{1,3}(?:\.\d{1,3}){3})\D{1,40}?(\d{2,5})")


def crawl_free_proxies(timeout: float = 10.0) -> list[str]:
    """抓取免费代理源，返回去重后的 ip:port 列表（未验证）。"""
    found: dict[str, None] = {}
    for _name, urls in FREE_PROXY_SOURCES:
        for url in urls:
            try:
                req = urllib.request.Request(
                    url, headers={"User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"}
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    text = resp.read().decode("utf-8", errors="replace")
            except OSError:
                continue
            for host, port in _IP_PORT_RE.findall(text):
                found.setdefault(f"http://{host}:{port}", None)
    return list(found)


def _normalize(addr: str) -> str:
    addr = addr.strip()
    if "://" not in addr:
        addr = f"http://{addr}"
    return addr


def _main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="代理池维护：刷新/验证/查看状态")
    parser.add_argument("--refresh", action="store_true", help="从 API/文件刷新代理列表")
    parser.add_argument("--crawl", action="store_true", help="抓取免费代理源（需配合 --verify）")
    parser.add_argument("--verify", action="store_true", help="逐个验证并写入存活代理")
    parser.add_argument("--show", action="store_true", help="显示当前池状态")
    args = parser.parse_args(argv)

    pool = ProxyPool()
    if args.refresh:
        api = os.environ.get("ASHARE_PROXY_API")
        if api:
            print(f"从 API 拉取: {api}")
            print(f"新增 {pool.refresh_from_api(api)} 个")
        if DEFAULT_PROXY_FILE.exists():
            print(
                f"新增 {pool.refresh_from_text(DEFAULT_PROXY_FILE.read_text(encoding='utf-8'))} 个"
            )
    if args.crawl:
        candidates = crawl_free_proxies()
        print(f"抓取到 {len(candidates)} 个候选")
        for addr in candidates:
            pool.add(addr)
    if args.verify:
        total = alive = 0
        for addr in list(pool._proxies):
            total += 1
            elapsed = verify_proxy(addr)
            if elapsed is None:
                pool.report_failure(addr)
            else:
                pool.report_success(addr, elapsed)
                alive += 1
        print(f"验证 {total} 个，存活 {alive} 个")
    if args.show or not (args.refresh or args.crawl or args.verify):
        print(json.dumps(pool._proxies, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(_main())
