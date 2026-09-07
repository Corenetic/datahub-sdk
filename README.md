# Corenetic DataHub SDK

Corenetic DataHub（凝珠阁）具身智能数据平台的官方 Python 客户端和开发工具库。

- 发布包：`corenetic-datahub`
- 导入包：`corenetic.datahub`
- Python：3.10+

## 安装

```bash
pip install corenetic-datahub
```

## 快速开始

```python
import corenetic.datahub as dh

client = dh.login()  # 默认读取 CORENETIC_DATAHUB_TOKEN

for dataset in client.datasets.iter(keyword="robot"):
    print(dataset["name"])

demo = client.dataset("demo")
detail = demo.get().first()
files = demo.metas.list(folder="/", order_field="name")
```

也可以显式配置：

```python
from corenetic.datahub import DataHubClient

client = DataHubClient(
    server="https://datahub.corenetic.ai",
    token="your-token",
    organization_id=1,
)
client.login()
```

`DataHubClient` 初始化时会记录 SDK 版本、健康检查结果和客户端网络信息。需要认证的
操作会在首次调用前验证 token；建议应用启动时显式调用 `login()`。

## 面向对象结构

- `DatasetCollection`：`client.datasets`，数据集集合及自动分页遍历。
- `DatasetResource`：`client.dataset(name)`，一个已选中的数据集。
- `DatasetMetaCollection`：`dataset.metas`，DataHub 中的索引 Meta 集合。
- `DatasetFileCollection`：`dataset.files`，OSS 中的原始文件集合。

集合使用 `Collection` 命名，因为它们既有增删改查能力，也实现了迭代协议；
`DatasetResource` 保留 `Resource` 命名，因为它确实代表单个数据集。

## 数据集操作

```python
client.datasets.create(
    {
        "name": "demo",
        "displayName": "Demo",
        "visibility": "PRIVATE",
        "dataType": "FOLDER",
    }
)

dataset = client.dataset("demo")
dataset.update_tags(["robot", "training"])
dataset.update_quality_tags(["reviewed"])
dataset.update_property({"scene": "warehouse"})
```

## 元数据与文件上传

`metas` 管理 DataHub 索引；`files` 通过 DataHub STS 凭证直接操作 OSS 原始文件。

```python
dataset = client.dataset("demo")

dataset.metas.create_folder("images")
dataset.metas.upload(
    "/data/frame.jpg",
    object_key="images/frame.jpg",
    folder="images",
    property={"camera": "front"},
)

dataset.metas.append_property("frame.jpg", {"reviewed": True})
dataset.files.exists("dataset-prefix/frame.jpg")
dataset.files.list(prefix="images/")
dataset.files.rename("images/old.jpg", "images/new.jpg")
dataset.files.delete("images/new.jpg", meta_name="new.jpg")
```

大文件上传使用 OSS V2 Uploader 的分片和断点续传能力。STS 凭证临近过期时自动刷新；
不存在对象的查询结果默认缓存 60 秒。

## 流式与异步遍历

`iter()`/`iter_pages()` 返回生成器并自动翻页，适合大型数据集；直接迭代集合采用相同机制。
`list()` 只获取一个 API 分页，OSS `files.list()` 则会物化完整结果。

```python
# 自动分页遍历全部数据集
for dataset in client.datasets:
    print(dataset["name"])

# 自动分页遍历索引 Meta
for metadata in client.dataset("demo").metas.iter(page_size=100):
    print(metadata["name"])

# 流式遍历 OSS 原始文件
for file_object in client.dataset("demo").files.iter(prefix="images/"):
    print(file_object["key"])
```

异步生成器不会阻塞 asyncio 事件循环：

```python
async for dataset in client.datasets.aiter(page_size=100):
    print(dataset["name"])

async for file_object in client.dataset("demo").files.aiter():
    print(file_object["key"])
```

当前阿里云 OSS Python V2 SDK 仅提供同步客户端，SDK 使用 `asyncio.to_thread` 桥接其
paginator。HTTP API 同样保持统一依赖，不额外引入 aiohttp；这样可以避免维护两套连接池和
错误处理逻辑。完整示例见 `examples/`：

- `basic.py`
- `iterate.py`
- `async_iterate.py`
- `upload_and_manage.py`

## 环境变量

```bash
CORENETIC_DATAHUB_ENDPOINT=https://datahub.corenetic.ai/
CORENETIC_DATAHUB_TOKEN=your-token
CORENETIC_DATAHUB_CACHE=/mnt/.datasets
CORENETIC_DATAHUB_NOT_FOUND_CACHE_TTL=60
CORENETIC_DATAHUB_LOG_LEVEL=INFO
CORENETIC_DATAHUB_LOG_FORMAT=json
```

SDK 日志写入 `/tmp/log/corenetic-datahub.log`，按天滚动并保留最近 3 天。Token 在日志中
只保留最后 5 位。

## 开发与打包

```bash
python3.10 -m venv ../.venv
../.venv/bin/pip install -e '.[dev]'
../.venv/bin/pytest
../.venv/bin/python -m build
```

构建产物位于 `dist/`，通过内部 PyPI 平台发布：

```bash
pip install dist/corenetic_datahub-*.whl
```

