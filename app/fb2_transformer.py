"""
Трансформация FB2 -> Telegraph-страницы.

Парсит FB2 (raw bytes), маппит элементы в Telegraph-ноды, режет контент на
страницы по лимиту и строит навигационный футер.

Telegraph поддерживает только: a, aside, b, blockquote, br, code, em,
figcaption, figure, h3-h6, hr, i, iframe, img, li, ol, p, pre, s, strong, u,
ul, video (нет h1/h2).
"""

import gzip
import io
import json
import xml.etree.ElementTree as ET
import zipfile
import zlib
from typing import Any, Dict, List, Optional, Tuple

from .constants import TELEGRAPH_PAGE_CONTENT_LIMIT
from .i18n import t

XLINK_HREF = "{http://www.w3.org/1999/xlink}href"
HEADING_TAGS = {"h3", "h4", "h5", "h6"}
KEEP_EMPTY_TAGS = {"br", "hr", "img"}
# Место под футер Next, резервируемое при разбиении на страницы.
FOOTER_RESERVE_BYTES = 512
# Оценка роста одной ссылки-сноски при переписывании на абсолютный URL.
LINK_EXPAND_BYTES = 96


def local(tag: str) -> str:
    """Возвращает имя тега без namespace-префикса."""
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _node(tag: str, children: Optional[List[Any]] = None, attrs: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    node: Dict[str, Any] = {"tag": tag}
    if attrs:
        node["attrs"] = attrs
    if children is not None:
        node["children"] = children
    return node


# ===== Парсинг и метаданные =====


def _unwrap(raw: bytes) -> bytes:
    """Распаковывает ZIP-архив (Flibusta отдаёт .fb2.zip) или gzip."""
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            fb2_names = [n for n in archive.namelist() if n.lower().endswith(".fb2")]
            target = fb2_names[0] if fb2_names else archive.namelist()[0]
            return archive.read(target)
    if raw[:2] == b"\x1f\x8b":
        return gzip.decompress(raw)
    return raw


def parse_fb2(raw: bytes) -> ET.Element:
    """Парсит FB2, распаковывая ZIP/gzip и учитывая кодировку (fallback cp1251)."""
    data = _unwrap(raw)
    if data[:3] == b"\xef\xbb\xbf":
        data = data[3:]
    try:
        return ET.fromstring(data)
    except ET.ParseError:
        return ET.fromstring(data.decode("cp1251", errors="replace"))


def extract_metadata(root: ET.Element) -> Dict[str, str]:
    """Извлекает название книги и имя первого автора."""
    title = ""
    author = ""
    for elem in root.iter():
        tag = local(elem.tag)
        if tag == "book-title" and not title:
            title = "".join(elem.itertext()).strip()
        elif tag == "author" and not author:
            parts = []
            for child in elem:
                if local(child.tag) in ("first-name", "middle-name", "last-name"):
                    parts.append("".join(child.itertext()).strip())
            author = " ".join(p for p in parts if p).strip()
    return {"title": title, "author": author}


# ===== Inline-трансформация =====


def _href(elem: ET.Element) -> Optional[str]:
    return elem.get(XLINK_HREF) or elem.get("href")


def transform_inline(elem: ET.Element) -> List[Any]:
    """Преобразует содержимое элемента в список inline-детей (текст/ноды)."""
    children: List[Any] = []
    if elem.text:
        children.append(elem.text)
    for child in elem:
        tag = local(child.tag)
        if tag in ("strong", "b"):
            children.append(_node("strong", transform_inline(child)))
        elif tag in ("em", "i"):
            children.append(_node("em", transform_inline(child)))
        elif tag == "code":
            children.append(_node("code", transform_inline(child)))
        elif tag == "a":
            href = _href(child)
            children.append(_node("a", transform_inline(child), {"href": href} if href else None))
        elif tag in ("sup", "sub", "strikethrough"):
            children.extend(transform_inline(child))
        elif tag in ("br", "empty-line"):
            children.append(_node("br"))
        elif tag == "image":
            pass  # нет usable URL — пропускаем
        else:
            children.extend(transform_inline(child))
        if child.tail:
            children.append(child.tail)
    return children


def _heading_children(elem: ET.Element) -> List[Any]:
    """Дети заголовка: строки <p> соединяются <br> (иначе 'АвторЗаголовок')."""
    children: List[Any] = []
    first = True
    for child in elem:
        if local(child.tag) == "p":
            if not first:
                children.append(_node("br"))
            children.extend(transform_inline(child))
            first = False
        else:
            children.extend(transform_inline(child))
    if not children and elem.text:
        children.append(elem.text)
    return children


def _inline_text(elem: ET.Element) -> str:
    """Плоский текст элемента (для строк стихов/ячеек таблиц)."""
    return "".join(elem.itertext()).strip()


# ===== Блочная трансформация =====


def transform_section(section: ET.Element) -> List[Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    for child in section:
        tag = local(child.tag)
        if tag == "title":
            nodes.append(_node("h4", _heading_children(child)))
        elif tag == "subtitle":
            nodes.append(_node("h5", _heading_children(child)))
        elif tag == "p":
            nodes.append(_node("p", transform_inline(child)))
        elif tag == "section":
            nodes.extend(transform_section(child))
        elif tag in ("cite", "blockquote", "epigraph"):
            nodes.append(_node("blockquote", _heading_children(child)))
        elif tag in ("poem", "stanza"):
            nodes.extend(transform_poem(child))
        elif tag == "empty-line":
            nodes.append(_node("br"))
        elif tag == "hr":
            nodes.append(_node("hr"))
        elif tag == "image":
            pass
        elif tag == "table":
            nodes.extend(flatten_table(child))
        elif tag == "annotation":
            pass
        elif tag in ("sup", "sub", "strikethrough"):
            nodes.append(_node("p", transform_inline(child)))
        else:
            inner = transform_inline(child)
            if inner:
                nodes.append(_node("p", inner))
    return nodes


def transform_poem(poem: ET.Element) -> List[Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    for child in poem:
        tag = local(child.tag)
        if tag == "stanza":
            nodes.append(_stanza_node(child))
        elif tag == "v":
            nodes.append(_node("p", [_inline_text(child)]))
        elif tag == "title":
            nodes.append(_node("h5", _heading_children(child)))
        else:
            inner = transform_inline(child)
            if inner:
                nodes.append(_node("p", inner))
    return nodes


def _stanza_node(stanza: ET.Element) -> Dict[str, Any]:
    children: List[Any] = []
    first = True
    for elem in stanza.iter():
        if local(elem.tag) == "v":
            if not first:
                children.append(_node("br"))
            children.append(_inline_text(elem))
            first = False
    return _node("p", children)


def flatten_table(table: ET.Element) -> List[Dict[str, Any]]:
    rows: List[str] = []
    for tr in table.iter():
        if local(tr.tag) != "tr":
            continue
        cells = [_inline_text(cell) for cell in tr if local(cell.tag) in ("td", "th")]
        cells = [c for c in cells if c]
        if cells:
            rows.append(" | ".join(cells))
    return [_node("p", [row]) for row in rows]


def transform_body(body: ET.Element) -> List[Dict[str, Any]]:
    nodes: List[Dict[str, Any]] = []
    for child in body:
        tag = local(child.tag)
        if tag == "title":
            nodes.append(_node("h3", _heading_children(child)))
        elif tag == "section":
            nodes.extend(transform_section(child))
        elif tag == "epigraph":
            nodes.append(_node("blockquote", _heading_children(child)))
        elif tag == "image":
            pass
        elif tag == "annotation":
            pass
        elif tag == "p":
            nodes.append(_node("p", transform_inline(child)))
        elif tag in ("poem", "stanza"):
            nodes.extend(transform_poem(child))
        elif tag == "table":
            nodes.extend(flatten_table(child))
        elif tag == "empty-line":
            nodes.append(_node("br"))
        elif tag == "hr":
            nodes.append(_node("hr"))
        else:
            inner = transform_inline(child)
            if inner:
                nodes.append(_node("p", inner))
    return nodes


def _parse_notes(notes_body: ET.Element) -> Dict[str, Dict[str, Any]]:
    """Сноски из <body name="notes"> -> {key: {anchor, nodes}}.

    Каждая сноска рендерится как <h4>anchor</h4> + <p>текст</p>. Telegraph
    сохраняет id только у заголовков (h3/h4) и берёт его из текста заголовка,
    поэтому якорь = текст h4 (номер сноски).
    """
    notes: Dict[str, Dict[str, Any]] = {}
    auto = 0
    for section in notes_body:
        if local(section.tag) != "section":
            continue
        note_id = section.get("id")
        anchor = ""
        children: List[Any] = []
        for child in section:
            ctag = local(child.tag)
            if ctag == "title" and not anchor:
                anchor = _inline_text(child).strip()
            elif ctag == "p":
                children.extend(transform_inline(child))
                children.append(_node("br"))
            elif ctag == "section":
                children.extend(transform_inline(child))
        if children and isinstance(children[-1], dict) and children[-1].get("tag") == "br":
            children.pop()
        if not children:
            continue
        if not anchor:
            auto += 1
            anchor = str(auto)
        h4 = _node("h4", [anchor], {"id": anchor})
        key = note_id or anchor
        notes[key] = {"anchor": anchor, "nodes": [h4, _node("p", children)]}
    return notes


def transform_to_nodes(root: ET.Element) -> List[Dict[str, Any]]:
    """Основной контент (без сносок)."""
    body = next((c for c in root if local(c.tag) == "body" and (c.get("name") or "") != "notes"), None)
    if body is None:
        return []
    return _clean(transform_body(body))


def extract_notes(root: ET.Element) -> Dict[str, Dict[str, Any]]:
    """Сноски из <body name="notes"> -> {id: p-нода}."""
    notes = next((c for c in root if local(c.tag) == "body" and (c.get("name") or "") == "notes"), None)
    return _parse_notes(notes) if notes is not None else {}


def build_footnote_pages(
    notes_map: Dict[str, Dict[str, Any]], page_limit: int
) -> Tuple[List[List[Dict[str, Any]]], Dict[str, Tuple[int, str]]]:
    """Все сноски в конце книги, разбитые на страницы (может быть много).

    Returns:
        (страницы сносок, link_map) где link_map сопоставляет и id сноски, и
        её якорь-номер с (локальный индекс страницы, якорь).
    """
    if not notes_map:
        return [], {}
    nodes: List[Dict[str, Any]] = []
    for note in notes_map.values():
        nodes.extend(note["nodes"])
    pages = split_into_pages(nodes, page_limit, reserve=FOOTER_RESERVE_BYTES)

    anchor_page: Dict[str, int] = {}
    for idx, page in enumerate(pages):
        for node in page:
            if node.get("tag") == "h4":
                anchor = (node.get("attrs") or {}).get("id")
                if anchor:
                    anchor_page[anchor] = idx

    link_map: Dict[str, Tuple[int, str]] = {}
    for key, note in notes_map.items():
        anchor = note["anchor"]
        if anchor in anchor_page:
            link_map[key] = (anchor_page[anchor], anchor)
            link_map[anchor] = (anchor_page[anchor], anchor)
    return pages, link_map


def _rewrite_node(node: Any, link_map: Dict[str, Tuple[int, str]], created: List[Dict[str, Any]]) -> None:
    if isinstance(node, dict):
        if node.get("tag") == "a":
            attrs = node.get("attrs") or {}
            href = attrs.get("href", "")
            if isinstance(href, str) and href.startswith("#"):
                frag = href[1:]
                if frag in link_map:
                    page_idx, anchor = link_map[frag]
                    attrs["href"] = f"{created[page_idx]['url']}#{anchor}"
                    node["attrs"] = attrs
        for child in node.get("children", []):
            _rewrite_node(child, link_map, created)
    elif isinstance(node, list):
        for child in node:
            _rewrite_node(child, link_map, created)


def rewrite_note_links(
    content: List[Dict[str, Any]], link_map: Dict[str, Tuple[int, str]], created: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Заменяет ссылки-сноски (#id) на абсолютные ссылки на страницу сноски."""
    for node in content:
        _rewrite_node(node, link_map, created)
    return content


def _clean(nodes: List[Any]) -> List[Any]:
    """Убирает пробельные текстовые узлы и пустые контейнеры."""
    result: List[Any] = []
    for node in nodes:
        if isinstance(node, str):
            if node.strip():
                result.append(node)
            continue
        if "children" in node:
            node["children"] = _clean(node["children"])
            if not node["children"] and node["tag"] not in KEEP_EMPTY_TAGS:
                continue
        result.append(node)
    return result


# ===== Разбиение на страницы =====


def _byte_len(nodes: List[Any]) -> int:
    return len(json.dumps(nodes, ensure_ascii=False).encode("utf-8"))


def _count_note_refs(node: Any, note_pages: Optional[Dict[str, Any]]) -> int:
    """Сколько ссылок-сноок (#id) внутри блока."""
    count = 0

    def walk(item: Any) -> None:
        nonlocal count
        if isinstance(item, dict):
            if item.get("tag") == "a":
                href = (item.get("attrs") or {}).get("href", "")
                if isinstance(href, str) and href.startswith("#") and note_pages and href[1:] in note_pages:
                    count += 1
            for child in item.get("children", []):
                walk(child)
        elif isinstance(item, list):
            for child in item:
                walk(child)

    walk(node)
    return count


def _extra_len(nodes: List[Any], note_pages: Optional[Dict[str, Any]], expand: int) -> int:
    if not note_pages or not expand:
        return 0
    return sum(_count_note_refs(n, note_pages) for n in nodes) * expand


def split_into_pages(
    nodes: List[Dict[str, Any]],
    limit: int = TELEGRAPH_PAGE_CONTENT_LIMIT,
    reserve: int = 0,
    note_pages: Optional[Dict[str, Any]] = None,
    expand: int = 0,
) -> List[List[Dict[str, Any]]]:
    """Режет ноды на страницы, не заканчивая страницу заголовком.

    ``reserve`` — сколько байт оставить под навигационный футер, который
    дописывается после создания страниц (иначе editPage падает с
    CONTENT_TOO_BIG).

    ``note_pages``/``expand`` — бюджет под рост ссылок-сноок при последующем
    переписывании на абсолютные URL (см. ``rewrite_note_links``): каждый
    ``#id`` на странице увеличит её размер примерно на ``expand`` байт.
    """
    budget = max(limit - reserve, 1)
    pages: List[List[Dict[str, Any]]] = []
    current: List[Dict[str, Any]] = []
    for node in nodes:
        if current and _byte_len(current + [node]) + _extra_len(current + [node], note_pages, expand) > budget:
            if current[-1].get("tag") in HEADING_TAGS and len(current) > 1:
                moved = current.pop()
                pages.append(current)
                current = [moved]
            else:
                pages.append(current)
                current = []
        current.append(node)
    if current:
        pages.append(current)
    return pages


# ===== Навигационный футер =====


def build_nav_footer(prev_url: Optional[str], next_url: Optional[str], context) -> Dict[str, Any]:
    """Строит футер со ссылкой Next (Prev не нужен — Telegraph даёт свою навигацию)."""
    children: List[Any] = []
    if next_url:
        children.append(_node("a", [t("telegraph.next", context)], {"href": next_url}))
    return _node("p", children)


# ===== Публичное API =====


def transform_fb2(
    raw: bytes, page_limit: int = TELEGRAPH_PAGE_CONTENT_LIMIT
) -> Tuple[Dict[str, str], List[List[Dict[str, Any]]], Dict[str, Tuple[int, str]]]:
    """Парсит FB2 и возвращает (метаданные, страницы, link_map).

    Сноски собираются в конце книги и разбиваются на страницы; ссылки-сноски
    остаются как ``#id`` и переписываются на абсолютные после создания страниц
    (см. ``rewrite_note_links``). link_map сопоставляет id/якорь сноски с
    (индекс страницы, якорь).
    """
    root = parse_fb2(raw)
    metadata = extract_metadata(root)
    nodes = transform_to_nodes(root)
    notes_map = extract_notes(root)

    main_pages = split_into_pages(
        nodes,
        page_limit,
        reserve=FOOTER_RESERVE_BYTES,
        note_pages=notes_map,
        expand=LINK_EXPAND_BYTES,
    )
    footnote_pages, link_map_local = build_footnote_pages(notes_map, page_limit)

    offset = len(main_pages)
    link_map = {key: (idx + offset, anchor) for key, (idx, anchor) in link_map_local.items()}
    all_pages = main_pages + footnote_pages
    result = [_clean(page) for page in all_pages]
    return metadata, result, link_map
