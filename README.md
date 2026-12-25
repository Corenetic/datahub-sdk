# Corenetic DataHub SDK

Corenetic DataHub（凝珠阁）具身智能数据平台的官方 Python 客户端和开发工具库。

- 发布包：`corenetic-datahub`
- 导入包：`corenetic.datahub`
- Python：3.10+

## 安装

> 前提提交：自己应用的虚拟环境
> ```
> python3 -m venv .venv
> source .venv/bin/activate
> ```


```bash
pip install corenetic-datahub --index-url https://pypi.yuanluo.cloud/simple/ --extra-index-url https://pypi.org/simple --trusted-host pypi.yuanluo.cloud

# MCP（Cursor / OpenAI Codex）
pip install 'corenetic-datahub[mcp]'

pip list |grep corenetic-datahub

pip show corenetic-datahub
```

MCP 安装与配置见 [`docs/mcp-plugin/install/INSTALL.md`](docs/mcp-plugin/install/INSTALL.md)。

## Tab 补全

```bash
# bash
eval "$(corenetic-auth completion bash)"
eval "$(corenetic-dataset completion bash)"
eval "$(corenetic-model completion bash)"
eval "$(corenetic-train completion bash)"
eval "$(corenetic-trigger completion bash)"

# zsh
eval "$(corenetic-auth completion zsh)"
eval "$(corenetic-dataset completion zsh)"
eval "$(corenetic-model completion zsh)"
eval "$(corenetic-train completion zsh)"
eval "$(corenetic-trigger completion zsh)"
```

> 使用内网加速下载公共依赖
> `pip install aiohttp --index-url https://pypi.corenetic.ai/simple/ --trusted-host pypi.corenetic.ai`


## 快速开始

```python
import corenetic.datahub as dh

client = dh.login()  # 默认读取 CORENETIC_DATAHUB_TOKEN

for dataset in client.datasets.search(owner_account="jian.li"):
    print(dataset.name, dataset.data_type)

demo = client.dataset("demo") #获取dataset详情
detail = demo.refresh() #二次获取dataset详情
files = demo.metas.list(folder="/", order_field="id") #遍历数据集根目录中的文件
```

也可以显式配置：

```python
from corenetic.datahub import DataHubClient

client = DataHubClient(
    server="https://api-droplethub.yuanluo.cloud",
    token="your-token"
)
client.login()
```

`DataHubClient` 初始化时会记录 SDK 版本、健康检查结果和客户端网络信息。需要认证的
操作会在首次调用前验证 token；建议应用启动时显式调用 `login()`。

## 面向对象结构

- `DatasetCollection`：`client.datasets`，用于构造数据集查询。
- `Dataset`：数据集字段模型，同时也是 Meta 和 OSS 操作的资源入口。
- `DatasetMetaCollection`：`dataset.metas`，DataHub 中的索引 Meta 集合。
- `DatasetFileCollection`：`dataset.files`，OSS 中的原始文件集合。

`client.datasets.search(...)`、`dataset.metas.search(...)` 和
`dataset.files.search(...)` 返回可复用的搜索对象；搜索对象实现 Python 的同步及异步
迭代协议。早期名称 `DatasetResource` 保留为 `Dataset` 的兼容别名。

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

dataset = client.dataset("check_data_process")
updated = dataset.update_quality_tags(["high", "L2"])
current = updated.first() or dataset.refresh()
print(current.name, current.quality_tags)  # check_data_process ('high', 'L2')
```

## 元数据与文件上传

`metas` 管理 DataHub 索引；`files` 通过 DataHub STS 凭证直接操作 OSS 原始文件。

```python
dataset = client.dataset("demo")

dataset.metas.create_folder("images")

dataset.metas.upload(
    local_file,
    file_name=f"{local_file.name}",
    folder="images",
    property={"source": "sdk-example"},
)

dataset.metas.append_property("images/frame.jpg", {"reviewed": True})
dataset.files.exists("images/frame.jpg")
dataset.files.list(folder="images/")
dataset.files.rename("images/old.jpg", "images/new.jpg")
dataset.files.delete("images/new.jpg", meta_name="images/new.jpg")
dataset.metas.write("hello datahub", meta_name="notes/hello.txt")
dataset.metas.write("hello datahub", folder="notes", file_name="hello.txt")
print(dataset.files.read_text("notes/hello.txt"))
```

大文件上传使用 OSS V2 Uploader 的分片和断点续传能力。STS 凭证临近过期时自动刷新；
不存在对象的查询结果默认缓存 60 秒。

更完整的 CLI / SDK 说明见 [`docs/数据集.md`](docs/数据集.md) 与 `examples/README.md`。

## 模型操作

仅封装 `docs/模型.md` 中列出的能力（不包含模型创建/编辑等 UI 专属接口）：

```python
client = dh.login()

for model in client.models.search(keyword="ai_skill"):
    print(model.name, model.source)

model = client.model("ai_skill_finetune_platform")
print(model.refresh().display_name)
for version in model.versions.list():
    print(version.version, version.source)

artifacts = model.artifacts("v1").first_or_raise()
for item in artifacts.artifacts:
    print(item.path, item.size, item.directory)

# 上传本地目录 / 单个文件（自动获取 STS、必要时创建版本）
model.upload("./local-model-dir", "v2")
model.upload_file("v2", "./weights.bin", object_key="ckpt/weights.bin")

# 下载整版本 / 单个文件
model.download("v1", "./downloads")  # → ./downloads/${modelName}/${modelVersion}/
model.download_file("v1", "ckpt/weights.bin", "./weights.bin")

# 删除产物
model.delete_artifact("v2", "ckpt/weights.bin")
```

## 命令行

安装 whl / editable 后提供两个入口。模型 CLI 采用：

- `version`：版本子命令组（list/latest/create/delete）
- `ls` / `tree` / `rm`：版本内产物列表、树形查看与删除（`artifacts` / `delete-artifact` 为兼容别名）
- `upload` / `download`：支持目录与单文件

```bash
# 数据集
corenetic-dataset list --keyword robot
corenetic-dataset get check_data_process
corenetic-dataset update-quality-tags check_data_process high,L2
corenetic-dataset metas check_data_process --folder uploads
corenetic-dataset upload check_data_process ./a.mp4 --folder uploads

# 模型
corenetic-model list --keyword ai_skill
corenetic-model get ai_skill_finetune_platform
corenetic-model version list ai_skill_finetune_platform
corenetic-model version latest ai_skill_finetune_platform
corenetic-model ls ai_skill_finetune_platform v1
corenetic-model tree ai_skill_finetune_platform v1
corenetic-model upload ai_skill_finetune_platform v2 ./local-model-dir
corenetic-model upload ai_skill_finetune_platform v2 ./weights.bin --key ckpt/weights.bin
corenetic-model download ai_skill_finetune_platform v1 ./downloads
corenetic-model download ai_skill_finetune_platform v1 ./weights.bin --file ckpt/weights.bin
corenetic-model rm ai_skill_finetune_platform v2 ckpt/weights.bin
```

### Tab 补全

依赖已包含 `argcomplete`。在 shell 中执行一次：

```bash
# bash
eval "$(corenetic-model completion bash)"
eval "$(corenetic-dataset completion bash)"

# zsh
eval "$(corenetic-model completion zsh)"
```

认证默认读取 `CORENETIC_DATAHUB_TOKEN` / `CORENETIC_DATAHUB_ENDPOINT`，也可用 `--token` / `--server`。

## 模型训练任务

训练任务 SDK 入口为 `client.training`，CLI 为 `corenetic-train`：

```bash
# 生成模板、纯本地校验、提交
corenetic-train job generate training-job.yaml
corenetic-train job submit --file training-job.yaml --dry-run
corenetic-train job submit --file training-job.yaml

# 查询与类似 top 的刷新界面
corenetic-train job ls --status QUEUED,RUNNING
corenetic-train job status TASK_UID
corenetic-train job status TASK_UID --watch

# 生命周期和日志
corenetic-train job stop TASK_UID
corenetic-train job destroy TASK_UID
corenetic-train job rm TASK_UID
corenetic-train job logs TASK_UID --tail 200 --follow

# 集群
corenetic-train cluster stats
corenetic-train cluster dashboard
corenetic-train cluster node
```

所有命令支持全局 `--json`，详细说明与 SDK 示例见
[`docs/训练任务.md`](docs/训练任务.md) 和 `examples/training_job.py`。

## 流式与异步遍历

搜索对象在进入 `for`/`async for` 时才发送请求，并自动翻页，适合大型数据集。
`list()` 仍可用于只取一页或需要立即物化 OSS 结果的场景。

```python
# 构造条件时不发请求，进入 for 后才按页加载
datasets = client.datasets.search(keyword="check", page_size=100)
for dataset in datasets:
    print(dataset.name, dataset.display_name)

dataset = client.dataset("demo")

# 自动分页遍历索引 Meta
for metadata in dataset.metas.search(folder="images", page_size=100):
    print(metadata.name, metadata.file_type)

# OSS 返回 DatasetFile，path 是数据集内相对路径，不包含根目录 "demo/"
for file_object in dataset.files.search(folder="images/"):
    print(file_object.path, file_object.size)

for directory in dataset.files.directories():
    print(directory.path)
```

异步生成器不会阻塞 asyncio 事件循环：

```python
async for dataset in client.datasets.search(page_size=100):
    print(dataset.name)

async for file_object in client.dataset("demo").files.search():
    print(file_object.path)
```

OSS 异步遍历使用 `alibabacloud_oss_v2.aio.AsyncClient` 及其 aiohttp 连接池和异步
paginator；生成器正常耗尽或取消时会关闭异步客户端。若需要提前 `break`，可使用
`contextlib.aclosing()` 包装生成器以立即释放连接。DataHub HTTP API仍统一使用 httpx。
完整示例见 `examples/`，说明见 `examples/README.md`。

## 关于目录的删除

1. 删除目录会递归删除目录中的所有文件（含子目录）；
2. 删除是异步进行，时间较长，在此期间请不要在相同目录上传文件，以免造成数据不一致；
3. 删除任务一旦提交，不可取消，请知悉。

## 运行示例

`examples/` 下的脚本会自动读取仓库根目录的 `.env`（不覆盖已有的环境变量）：

```bash
../.venv/bin/python examples/basic.py
```

如果想在自己的 shell 里手动注入配置，注意 `source .env` 只会创建 shell 变量，不会导出给
Python 子进程，必须配合 `set -a`：

```bash
set -a; source .env; set +a
```

## 环境变量

```bash
CORENETIC_DATAHUB_ENDPOINT=https://api-droplethub.yuanluo.cloud/
CORENETIC_DATAHUB_TOKEN=your-token
CORENETIC_DATAHUB_CONFIG=~/.config/corenetic/datahub.yaml   # 可选，覆盖默认配置文件路径
CORENETIC_DATAHUB_CACHE=/mnt/.datasets
CORENETIC_DATAHUB_NOT_FOUND_CACHE_TTL=60
CORENETIC_DATAHUB_LOG_LEVEL=INFO
CORENETIC_DATAHUB_LOG_FORMAT=json
CORENETIC_DATAHUB_DEBUG=1   # CLI 打印完整堆栈
```

凭证优先级：**命令行参数 > 环境变量 > 配置文件 YAML > 默认 endpoint**。  
可用 `corenetic-auth login` 写入 `~/.config/corenetic/datahub.yaml`。

SDK 日志写入 `/tmp/log/corenetic-datahub.log`，按天滚动并保留最近 3 天。Token 在日志中
只保留最后 5 位。

## MCP（Cursor / Codex）

```bash
pip install corenetic-datahub \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud
pip install 'corenetic-datahub[mcp]' \
  --index-url https://pypi.yuanluo.cloud/simple/ \
  --extra-index-url https://pypi.org/simple \
  --trusted-host pypi.yuanluo.cloud

corenetic-auth login
corenetic-mcp plugin install --host cursor
corenetic-mcp plugin install --host codex
corenetic-mcp plugin print
# Host 拉起 MCP：直接配置 command=corenetic-mcp（无需 uvx）
```

详见 [`docs/mcp-plugin/install/INSTALL.md`](docs/mcp-plugin/install/INSTALL.md)。

--------------

# Examples

[README Examples](examples/README.md)

--------------

# meta.property支持的数据类型、搜索过滤表达式


## 支持的数据类型

- 类型：`字符串`， 支持的操作:  相等`=`、不相等`!=`， 其中值`null`(空)是特殊字符；
- 类型：`数字`， 支持的操作: 相等`=`, 不等`!=`, ' 大于`>`， 小于`<`， 大于等于`>=`， 小于等于`<=`；
- 通用：存在`exists(name)`

**示例说明**


meta.property字段数据示例:
```json
{
  "ip": "192.168.11.2",
  "data_type": "MCAP",
  "device_id": "L5d1ZN2KsA5v",
  "dataset_id": "366",
  "episode_id": "1914",
  "assignment_id": "asg_local_1788415955076115240",
  "datahub_job_id": "52aed3ac70c1f7cbbab4-1788420752068458016"
}
```

查询条件输入示例：
- 纯文本相等比较：`device_id = "L5d1ZN2KsA5v"`
- 纯文本不相等比较：`device_id != "L5d1ZN2KsA5v" && device_id != null`
- 纯数字比较： `episode_id >= 1915`
- 多条件组合：`ip="192.168.11.2" && device_id="L5d1ZN2KsA5v" && episode_id >= 1915`
- 多条件组合：`ip="192.168.11.2" || (device_id="L5d1ZN2KsA5v" && episode_id < 1910)`

--------------------------------

# 开发工作区

- 定义：面向人工介入（调试、验证、补数、重跑）的常驻交互环境，是自动化链路的旁路补充。
- 组成：从「计算镜像」列表选用镜像；挂载多个数据集（读写）；执行命令自定义，Web 页面默认填充 sleep infinite 保活；提供 SSH / WebIDE 接入；可在内部主动发起触发器。
- 边界：不属于数据处理主链路，不承接 Trigger 的自动回调；生命周期由「静默回收」独立治理。

主动触发文件的算子服务回调方法：
```
eval "$(corenetic-trigger completion bash)"
 
 # 公司内网凝珠阁需要执行这一步：
 export CORENETIC_DATAHUB_ENDPOINT=https://datahub.corenetic.ai
 
 # 触发所有相关算子服务
 corenetic-trigger --datasetName check_data_process --metaName a-test-algo-callback-011.zip
 
 # 指定具体的`算子服务ID`
 corenetic-trigger --datasetName check_data_process --metaName a-test-algo-callback-011.zip --serviceId 10
 ```

----------------------------


# Droplethub-SDK 开发与打包

```bash
python3 -m venv ../.venv
source ../.venv/bin/activate
pip install -e '.[dev]'
pytest
python -m build
#PYTHONPATH=src ../.venv/bin/ruff check . && PYTHONPATH=src ../.venv/bin/ruff format --check . && PYTHONPATH=src ../.venv/bin/pytest
```

构建产物位于 `dist/`，通过内部 PyPI 平台发布：

```bash
pip install dist/corenetic_datahub-*.whl
```


