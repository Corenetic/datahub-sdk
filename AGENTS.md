# 凝珠阁SDK

CoreneticDataHub (简称 datahub / dh) 是具身智能数据平台“凝珠阁”的官方客户端和开发工具库。

## 整体风格

基于面向对象方式来划分API，参考Kubenetes Fabric8 Java 客户端风格. 不要死板的基于operationId来实现，要重新思考。

## 服务端API定义

具体读取`api.json`。


## 整体划分

### 1. 健康检查

| 不需要token

GET: /health  
返回: 期望httpcode=200

SDK初始化的时候要打印健康检查情况。

### 2. 客户端相关（Client）

| 不需要token

- 本sdk版本号(内置，不需要api)
- api/v1/client/versions 获取所有客户端最新版本
- api/v1/client/version  客户端版本检查
- /api/v1/meta/network  获取client网络信息


SDK初始化的时候要打印自身的版本号、网络信息。


### 3. 全局的一些基础信息

| 需要token登录

- /api/v1/tags

### 4. 用户相关（User）

| 需要token登录

#### 获取用户基本信息

- /api/v1/user/info

#### login()


login是独立包装出来的一个函数，逻辑包含：
- /api/v1/user/info 进行验证token。进行任何需要token的api操作前进行的一个验证（可以是sdk应用方启动的时候进行一次）。
- 设置全局默认参数
  - domainId=1  (这样后续需要这个参数的api都使用这个全局的默认值来操作，不需要api入参支持了)
  - server
  - token
  - 

入参支持：读取顺序(从高到低)：入参、系统环境变量、默认值
- server: (可选), 默认`https://datahub.corenetic.ai`
- token:  (可选)，默认系统环境变量`${CORENETIC_DATAHUB_TOKEN}`


这些信息写入日志文件(token隐藏，只保留后5位)。


### 5. 数据集管理（Dataset）- 管控功能

| 需要token登录

- POST /api/v1/datasets/list: 获取数据集列表（支持搜索过滤）
- POST /api/v1/datasets： 创建数据集
- GET /api/v1/datasets/{datasetName}: 获取数据集详情
- PUT /api/v1/datasets/{datasetName}: 更新数据集（全量字段更新）, 在这个基础上在扩展独立的更新函数tags、qualityTags、property。


更新数据集都需要INFO到日志中。

### 6. 数据集索引文件管理（DatasetFileMeta）- 管控功能

只能管控到索引的文件列表。

| 需要token登录

- GET /api/v1/dataset:{datasetName}/metas: 获取文件列表（支持搜索过滤），orderFiled取值范围[id|name|filename|size], orderDirection取值范围[asc|desc] ;
- GET /api/v1/dataset:{datasetName}/meta?metaName=: 获取文件文件元信息详情.
- POST /api/v1/dataset:{datasetName}/meta/folder: 创建目录
- POST /api/v1/dataset:{datasetName}/meta: 创建文件元数据信息
- 文件信息中的kv信息(实际字段对应`Map<String, Object> property`字段)的修改：
 - 全量修改：POST /api/v1/dataset:{datasetName}/meta/kv?metaName=
 - 单个移除：POST /api/v1/dataset:{datasetName}/meta/kv/remove?metaName=
 - 单个追加：POST /api/v1/dataset:{datasetName}/meta/kv/append?metaName=
- 文件上传：先通过`GET /api/v1/datasets:{datasetName}/metas/sts`获取aliyun-oss上传的STS信息，然后调用aliyun-oss-sdk进行上传文件(支持单个小文件、单个大文件/分片上传、多个文件)。


| `JSONObject`就是对应类型`Map<String, Object>`


新增文件&Meta的逻辑是（这里整体封装为一个函数方便客户端使用）：
1. 获取STS信息。
2. 通过aliyun-oss-sdk 上传文件内容。
3. 调用`POST /api/v1/dataset:{datasetName}/meta` 创建文件元数据信息。


所以`GET /api/v1/datasets:{datasetName}/metas/sts`应该参考aliyun-oss-sdk封装为独立的sts_credentials_provider。


添加、删除文件、目录、kv等都需要INFO到日志中。


### 7. 数据集原始文件管理和读写（DatasetFile）

可以管理和读写所有原始的数据文件，等同与aliyun-oss-sdk操作。

- 列举文件：基于STS + aliyun-oss-sdk列出文件。(https://help.aliyun.com/zh/oss/developer-reference/list-objects-using-oss-sdk-for-python-v2)
  - [列举根目录下的所有子目录]
  - [列举指定目录下所有文件]
- [判断文件是否存在](https://help.aliyun.com/zh/oss/developer-reference/determine-whether-the-file-exists-using-oss-sdk-for-python-v2), 本地一定要支持缓存，这样不存在的文件就不会重复请求阿里云，缓存失效时间60秒（系统环境变量可配置）。
- [管理文件元数据](https://help.aliyun.com/zh/oss/developer-reference/manage-object-metadata-using-oss-sdk-for-python-v2) 这个应该和`/api/v1/dataset:{datasetName}/meta/kv` 统一为一个函数操作，这样索引数据库和oss原生数据文件中都有这个kv了。
- [重命名文件](https://help.aliyun.com/zh/oss/developer-reference/rename-file-using-oss-sdk-for-python-v2) 使用拷贝管理器（Copier）重命名文件.
- [删除文件](https://help.aliyun.com/zh/oss/developer-reference/delete-file-using-oss-sdk-for-python-v2)
  

添加、删除文件都需要INFO到日志中。


### 8. 模型管理

具体查看[docs/模型.md], 其它API不要进行开发。


## SDK支持的系统环境变量


```
#凝珠阁服务地址
CORENETIC_DATAHUB_ENDPOINT=https://datahub.corenetic.ai/
#凝珠阁认证token
CORENETIC_DATAHUB_TOKEN=7ebb5fa2c9694931ad857cb9d5724c09
#数据集缓存目录
CORENETIC_DATAHUB_CACHE=/mnt/.datasets
#SDK日志等级
CORENETIC_DATAHUB_LOG_LEVEL=debug
CORENETIC_DATAHUB_LOG_FORMAT=json
```

## 关于Token

统一使用 header[Authorization]="Bearer ${CORENETIC_DATAHUB_TOKEN}"


## 日志文件


SDK本身的日志文件放到 /tmp/log/corenetic-datahub.log

按天自动滚动，保留最近3天日志。


# 相关参考

- [aliyun-oss-sdk 使用STS临时访问凭证](https://help.aliyun.com/zh/oss/developer-reference/2-0-manual-preview-version/) 


# 开发相关

- 本地开发的环境变量已写入`.env`， 请使用这个配置进行开发读取数据、验证、写代码。
- python: 3.10版本
- 依赖安装`../.venv`

最终可以打包为whl文件。

