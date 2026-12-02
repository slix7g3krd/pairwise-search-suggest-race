"""搜索联想核心模块。

修复目标：
- 响应按序号丢弃：乱序返回时，旧响应不得覆盖新结果。
- 排序按单一来源：只保留服务端热度顺序，本地不再按长度等重排。
- 回填按光标末尾：选中推荐词回填后，光标停在文本末尾。
- 请求按组合结束：中文输入法组合期间不发请求，组合结束后才触发。
- 失败按清空提示：网络失败时清空列表并给出提示，不保留上次结果。
- 缓存按查询键：以查询串为键缓存结果，命中直接复用。
"""

from collections import OrderedDict

__all__ = [
    "sug_seq_discard",
    "sug_single_sort",
    "sug_caret_end",
    "sug_ime_commit",
    "sug_clear_on_fail",
    "sug_cache_key",
    "load_suggest",
    "build_suggest",
    "render_suggest",
    "validate_suggest",
    "metrics_suggest",
    "audit_suggest",
    "fallback_suggest",
    "determinism_suggest",
    "replay_suggest",
]

_DEFAULT_ERROR_HINT = "网络异常，请稍后重试"


def _new_state():
    """构造一份干净的联想状态。"""
    return {
        "seq": 0,                    # 已发出请求的最大序号
        "applied": 0,                # 已应用响应的最大序号
        "items": [],                 # 当前展示的联想词（仅按服务端热度序）
        "query": "",                 # 当前查询串
        "composing": False,          # 是否处于输入法组合中
        "error": None,               # 失败提示文案
        "cache": OrderedDict(),      # query -> items，按查询键缓存
        "discarded": False,          # 最近一次响应是否被丢弃
        "discarded_count": 0,        # 累计丢弃的旧响应数
        "from_cache": False,         # 最近一次结果是否来自缓存
        "should_fetch": False,       # 当前是否允许发起请求
    }


def _as_state(state):
    return state if isinstance(state, dict) else _new_state()


def sug_seq_discard(state=None, seq=None, payload=None):
    """响应按序号丢弃。

    只应用序号大于已应用序号的响应；乱序到达的旧响应直接丢弃，
    不得覆盖更新的结果。
    """
    state = _as_state(state)
    if seq is None:
        return state
    if seq <= state.get("applied", 0):
        state["discarded"] = True
        state["discarded_count"] = state.get("discarded_count", 0) + 1
        return state
    state["applied"] = seq
    state["discarded"] = False
    if payload is not None:
        state["items"] = sug_single_sort(payload)
        state["error"] = None
    return state


def sug_single_sort(items=None):
    """排序按单一来源。

    展示顺序只认服务端热度：带 rank 的按 rank 排，否则原样保留
    服务端返回顺序；本地不得再按长度等规则重排，避免顺序抖动。
    """
    if not isinstance(items, (list, tuple)):
        return []
    items = list(items)
    if items and all(isinstance(it, dict) and "rank" in it for it in items):
        return sorted(items, key=lambda it: it["rank"])
    return items


def sug_caret_end(text=None, picked=None):
    """回填按光标末尾。

    选中推荐词回填输入框后，光标停在文本末尾而不是开头。
    返回 {"value": 回填文本, "caret": 光标位置}。
    """
    if picked is None:
        picked = text
    value = "" if picked is None else str(picked)
    return {"value": value, "caret": len(value)}


def sug_ime_commit(state=None, composing=None, query=None):
    """请求按组合结束。

    中文输入法组合（composition）期间不发出联想请求，避免列表闪烁；
    组合结束（composing=False）后才允许触发请求。
    """
    state = _as_state(state)
    if composing is None:
        return state
    state["composing"] = bool(composing)
    if query is not None:
        state["query"] = str(query)
    state["should_fetch"] = (not state["composing"]) and bool(state.get("query"))
    return state


def sug_clear_on_fail(state=None, error=None):
    """失败按清空提示。

    网络失败时清空联想列表并设置提示文案，不保留上次结果，
    避免用户误以为旧结果是当前查询的最新结果。
    """
    state = _as_state(state)
    if error is None:
        return state
    state["items"] = []
    state["error"] = error if isinstance(error, str) else str(error)
    return state


def sug_cache_key(state=None, query=None, items=None):
    """缓存按查询键。

    以查询串为键缓存联想结果；命中缓存直接复用，未命中且给了
    结果时写入缓存。
    """
    state = _as_state(state)
    cache = state.setdefault("cache", OrderedDict())
    if query is None:
        return state
    query = str(query)
    if query in cache:
        state["items"] = list(cache[query])
        state["from_cache"] = True
        state["error"] = None
    else:
        state["from_cache"] = False
        if items is not None:
            cache[query] = sug_single_sort(items)
    return state


def load_suggest(source=None):
    """加载初始状态；可传入字典覆盖默认配置。"""
    state = _new_state()
    if isinstance(source, dict):
        state.update(source)
    return state


def build_suggest(state=None, query=None):
    """构建一次联想请求：分配递增序号并记录查询串。"""
    state = _as_state(state)
    state["seq"] = state.get("seq", 0) + 1
    if query is not None:
        state["query"] = str(query)
    state["should_fetch"] = (not state.get("composing", False)) and bool(
        state.get("query")
    )
    return state


def render_suggest(state=None):
    """渲染当前联想列表：按服务端顺序原样输出，附带失败提示。"""
    state = _as_state(state)
    return {
        "items": list(state.get("items", [])),
        "error": state.get("error"),
        "query": state.get("query", ""),
    }


def validate_suggest(state=None):
    """校验状态一致性：序号不回退、组合中不展示请求结果。"""
    if not isinstance(state, dict):
        return False
    if state.get("applied", 0) > state.get("seq", 0):
        return False
    if state.get("composing") and state.get("should_fetch"):
        return False
    if state.get("error") and state.get("items"):
        return False
    return True


def metrics_suggest(state=None):
    """统计指标：请求数、已应用数、丢弃数、缓存规模、缓存命中。"""
    state = _as_state(state)
    return {
        "seq": state.get("seq", 0),
        "applied": state.get("applied", 0),
        "discarded_count": state.get("discarded_count", 0),
        "cache_size": len(state.get("cache", {})),
        "items": len(state.get("items", [])),
        "from_cache": bool(state.get("from_cache", False)),
    }


def audit_suggest(state=None):
    """审计不变量，返回问题列表（空列表表示通过）。"""
    problems = []
    if not isinstance(state, dict):
        return ["state-not-a-dict"]
    if state.get("applied", 0) > state.get("seq", 0):
        problems.append("applied-ahead-of-seq")
    if state.get("error") and state.get("items"):
        problems.append("error-with-stale-items")
    if state.get("composing") and state.get("should_fetch"):
        problems.append("fetch-during-composition")
    cache = state.get("cache", {})
    if any(not isinstance(k, str) for k in cache):
        problems.append("cache-key-not-query-string")
    return problems


def fallback_suggest(state=None, error=None):
    """降级：失败时清空列表并给出默认提示。"""
    state = _as_state(state)
    state["items"] = []
    state["error"] = error if isinstance(error, str) else _DEFAULT_ERROR_HINT
    return state


def determinism_suggest(state=None):
    """确定性：相同输入产生相同输出，排序只依赖服务端序号。"""
    if isinstance(state, dict):
        items = state.get("items", [])
    elif isinstance(state, (list, tuple)):
        items = state
    else:
        items = []
    return sug_single_sort(items)


def replay_suggest(events=None):
    """重放：按事件序列重建状态，用于复现竞态与组合输入场景。

    事件类型：request / response / ime / fail / pick。
    """
    state = _new_state()
    if not isinstance(events, (list, tuple)):
        return state
    for ev in events:
        if not isinstance(ev, dict):
            continue
        kind = ev.get("type")
        if kind == "request":
            state = build_suggest(state, ev.get("query"))
        elif kind == "response":
            state = sug_seq_discard(state, ev.get("seq"), ev.get("items"))
        elif kind == "ime":
            state = sug_ime_commit(state, ev.get("composing"), ev.get("query"))
        elif kind == "fail":
            state = sug_clear_on_fail(state, ev.get("error", _DEFAULT_ERROR_HINT))
        elif kind == "pick":
            filled = sug_caret_end(picked=ev.get("picked"))
            state["query"] = filled["value"]
            state["caret"] = filled["caret"]
    return state
