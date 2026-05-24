import ipaddress
import json
import re
import socket
from html import unescape
from urllib.parse import quote, urlparse

import httpx

from app.models.watch import WatchSourceRepository

DEFAULT_BAIDU_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Cache-Control": "max-age=0",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "sec-ch-ua": '"Chromium";v="120", "Not A(Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}


def build_url(template: str, keyword: str, page_offset: int) -> str:
    kw = quote(keyword)
    url = (
        template.replace("{keyword}", kw)
        .replace("{关键字}", kw)
        .replace("{page}", str(page_offset))
        .replace("{页码}", str(page_offset))
    )
    return url


def _is_private_host(host: str) -> bool:
    if not host:
        return True
    if host in ("localhost", "127.0.0.1"):
        return True
    try:
        for info in socket.getaddrinfo(host, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                return True
    except (socket.gaierror, ValueError):
        pass
    return False


def validate_fetch_url(url: str, allowed_host: str) -> tuple[bool, str]:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False, "仅允许 http/https 协议（SSRF 防护）"
    host = (parsed.hostname or "").lower()
    allowed = (allowed_host or "").lower()
    if not host or host != allowed:
        return False, f"目标主机 {host} 不在白名单 {allowed} 内"
    if _is_private_host(host):
        return False, "禁止访问内网或本地地址（SSRF 防护）"
    return True, ""


def fetch_page(url: str, headers: dict, timeout: float = 20.0) -> tuple[bool, str, str]:
    try:
        with httpx.Client(follow_redirects=True, timeout=timeout) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            return True, resp.text, ""
    except Exception as e:
        return False, "", str(e)


def parse_baidu_news(html: str, limit: int = 20) -> list[dict]:
    """解析百度搜索结果页中的新闻条目。"""
    items = []
    blocks = re.findall(
        r'<div[^>]*class="[^"]*\bresult\b[^"]*"[^>]*>(.*?)</div>\s*(?=<div[^>]*class="[^"]*\bresult\b|<!--\s*footer)',
        html,
        flags=re.S | re.I,
    )
    if not blocks:
        blocks = re.findall(
            r'<div[^>]*class="[^"]*c-container[^"]*"[^>]*>(.*?)</div>\s*<div[^>]*class="[^"]*c-container',
            html,
            flags=re.S | re.I,
        )
    for block in blocks:
        if len(items) >= limit:
            break
        m_link = re.search(
            r'<h3[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*(?:title="([^"]*)")?[^>]*>(.*?)</a>',
            block,
            flags=re.S | re.I,
        )
        if not m_link:
            m_link = re.search(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', block, flags=re.S)
        if not m_link:
            continue
        href = unescape(m_link.group(1).strip())
        if href.startswith("/"):
            continue
        title_raw = m_link.group(3) if m_link.lastindex and m_link.lastindex >= 3 else m_link.group(2)
        title = _strip_tags(title_raw or m_link.group(2) or "")
        if not title or len(title) < 4:
            continue
        m_abs = re.search(
            r'class="[^"]*c-abstract[^"]*"[^>]*>(.*?)</',
            block,
            flags=re.S | re.I,
        )
        summary = _strip_tags(m_abs.group(1)) if m_abs else ""
        items.append({"title": title[:500], "url": href[:2000], "summary": summary[:2000]})
    return items[:limit]


def _strip_tags(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text or "")
    text = re.sub(r"\s+", " ", text)
    return unescape(text).strip()


def collect_from_source(
    source: dict,
    keyword: str,
    page_count: int,
    items_per_page: int,
    batch_id: str,
) -> tuple[int, list[str]]:
    """
    按数据源规则采集。返回 (写入条数, 日志消息列表)。
    """
    logs: list[str] = []
    total_saved = 0
    page_step = int(source.get("page_step") or 10)
    headers = {**DEFAULT_BAIDU_HEADERS, **(source.get("headers") or {})}

    parser = source.get("parser_type") or "baidu_news"
    allowed_host = source.get("allowed_host") or ""

    for page_index in range(max(1, page_count)):
        page_offset = page_index * page_step
        url = build_url(source["url_template"], keyword, page_offset)
        ok, msg = validate_fetch_url(url, allowed_host)
        if not ok:
            logs.append(f"[{source['name']}] 第{page_index + 1}页: {msg}")
            continue

        ok, html, err = fetch_page(url, headers)
        if not ok:
            logs.append(f"[{source['name']}] 第{page_index + 1}页请求失败: {err}")
            continue

        if parser == "baidu_news":
            parsed = parse_baidu_news(html, limit=items_per_page)
        else:
            parsed = parse_baidu_news(html, limit=items_per_page)

        if not parsed:
            logs.append(f"[{source['name']}] 第{page_index + 1}页未解析到数据（可能需更新 Cookie）")
            continue

        rows = [
            {
                "source_id": source["id"],
                "source_name": source["name"],
                "keyword": keyword,
                "title": p["title"],
                "url": p["url"],
                "summary": p.get("summary", ""),
                "page_offset": page_offset,
                "batch_id": batch_id,
            }
            for p in parsed
        ]
        from app.models.watch import WatchDataRepository
        n = WatchDataRepository.insert_batch(rows)
        total_saved += n
        logs.append(f"[{source['name']}] 第{page_index + 1}页(pn={page_offset}) 入库 {n} 条")

    return total_saved, logs


def run_collection(keyword: str, source_ids: list[int], page_count: int, items_per_page: int) -> dict:
    from app.models.watch import WatchDataRepository

    if not keyword or not keyword.strip():
        return {"status": "error", "message": "请输入采集关键字"}
    if not source_ids:
        return {"status": "error", "message": "请至少选择一个采集源"}

    batch_id = WatchDataRepository.new_batch_id()
    total = 0
    all_logs: list[str] = []

    for sid in source_ids:
        source = WatchSourceRepository.get_by_id(sid)
        if not source or not source.get("is_active"):
            all_logs.append(f"跳过无效或未启用的数据源 id={sid}")
            continue
        n, logs = collect_from_source(
            source, keyword.strip(), page_count, items_per_page, batch_id
        )
        total += n
        all_logs.extend(logs)

    return {
        "status": "success",
        "message": f"采集完成，共入库 {total} 条",
        "total": total,
        "batch_id": batch_id,
        "logs": all_logs,
    }
