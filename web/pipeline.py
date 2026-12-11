"""字幕对齐判定流水线（探针口径）。

探针把每条字幕记录编码为 ``{"values": [9 个 0–39 的整数]}``，基准判定为
``sum(values) % 10``，输出字段为 ``label``（0–9 的类别标签）。

实现要点：
- 判定结果只有 10 种（label 0–9），且对外只读，所以用 10 个缓存的不可变
  记录对象，按判定结果选择返回，避免每条记录都新建 dict；
- 热路径只用 ``map``/``sum``/``itemgetter``，批次内不产生中间临时对象；
- 不读取或写入任何模块级可变状态，因此 ``reset``、重复调用、多批次调用
  之间完全隔离，输入也不会被修改。
"""

from operator import itemgetter

_GET_VALUES = itemgetter("values")
_LABEL_COUNT = 10


class LabelResult:
    """只读的判定结果记录，兼容 ``out["label"]`` / ``out.get("label")``。"""

    __slots__ = ("label",)

    def __init__(self, label):
        object.__setattr__(self, "label", label)

    def __setattr__(self, name, value):
        raise TypeError("LabelResult is read-only")

    def __getitem__(self, key):
        if key == "label":
            return self.label
        raise KeyError(key)

    def get(self, key, default=None):
        return self.label if key == "label" else default

    def __contains__(self, key):
        return key == "label"

    def __iter__(self):
        return iter(("label",))

    def __len__(self):
        return 1

    def keys(self):
        return ("label",)

    def items(self):
        return (("label", self.label),)

    def values(self):
        return (self.label,)

    def __eq__(self, other):
        if isinstance(other, LabelResult):
            return self.label == other.label
        if isinstance(other, dict):
            return other == {"label": self.label}
        return NotImplemented

    def __hash__(self):
        return hash((LabelResult, self.label))

    def __repr__(self):
        return "LabelResult(label=%r)" % (self.label,)


# label 只有 10 种可能，且记录不可变，可在多条字幕之间安全共享。
_RESULTS = tuple(LabelResult(i) for i in range(_LABEL_COUNT))


def prepare(items):
    """预处理批次。当前实现无跨批次状态，仅做一次空批防护。"""
    if items is None:
        raise TypeError("items must be an iterable of records")
    return None


def process(batch, options=None):
    """对一批字幕记录逐条输出对齐判定标签。"""
    if not batch:
        return []
    results = _RESULTS
    return [results[s % _LABEL_COUNT] for s in map(sum, map(_GET_VALUES, batch))]


def reset():
    """清空流水线状态。实现无可变状态，因此只需保持接口语义。"""
    return None
