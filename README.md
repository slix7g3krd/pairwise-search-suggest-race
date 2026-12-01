# pairwise-search-suggest-race

## 领域

应用开发

## 主题

联想请求竞态与回填光标

## 说明

响应按序号丢弃、排序按单一来源、回填按光标末尾。

## 目录

- `full/__init__.py`
- `full/suggest.py`：15 个待实现函数，当前全部抛出 `NotImplementedError`
- `tests/test_suggest.py`：15 个参数化用例
- `conftest.py`：把仓库根目录加入 `sys.path`

## 运行

```bash
python -m pytest -q
```

初始状态：15 个用例全部失败。
