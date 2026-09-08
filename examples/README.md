使用参考样例

# 数据集

## 1. 遍历数据集

```bash
(.venv)  ~$ python examples/iterate_datasets.py 

-------------------------------- datasets --------------------------------
dataset: coco2017_fruit-dev IMAGE
dataset: check_data_process MULTI
dataset: test2 IMAGE
dataset: ds04 IMAGE
dataset: testhema IMAGE
dataset: ds_03 IMAGE
dataset: ds_02 ThreeD
dataset: ds_01 MCAP      

```

## 2. 遍历数据集索引文件、原始文件

```bash
(.venv)  ~$ python examples/iterate.py check_data_process

--------------------------------索引文件 metas --------------------------------
meta: uploads/ FOLDER {}
meta: lj_test.kv MULTI {'owner': 'sdk', '@type': 'com.alibaba.fastjson2.JSONObject', 'reviewed': True, 'source': 'sdk-example'}
meta: 1760942132652_dbexport_251241124_output/ FOLDER {}
meta: 01-登录-方式.jpg_output/ FOLDER {}
meta: 01-登录-方式.jpg.zip MULTI {'@type': 'com.alibaba.fastjson2.JSONObject'}
meta: 1760942132652_dbexport_251241124.zip MULTI {'@type': 'com.alibaba.fastjson2.JSONObject'}
meta: bootstrap-5.0.2-dist.zip MULTI {}
meta: test_tube2_lj.zip MULTI {}


-------------------------------- 原始文件 files --------------------------------
object: 01-登录-方式.jpg.zip 143749
object: 01-登录-方式.jpg_output/ 0
object: 01-登录-方式.jpg_output/01-登录-方式.jpg.json 4874
object: 01-登录-方式.jpg_output/01-登录-方式.jpg_cropped.json 364
object: 01-登录-方式.jpg_output/01-登录-方式.jpg_cropped/ 0
object: 1760942132652_dbexport_251241124.zip 50454
object: 1760942132652_dbexport_251241124_output/ 0
object: 1760942132652_dbexport_251241124_output/1760942132652_dbexport_251241124.json 5234
object: 1760942132652_dbexport_251241124_output/1760942132652_dbexport_251241124_cropped.json 400
object: 1760942132652_dbexport_251241124_output/1760942132652_dbexport_251241124_cropped/ 0
object: 20260211/ 0
object: 20260211/test_tube2_lj.zip 427942747
object: 20260211/test_tube2_lj_output/ 0
object: 20260211/test_tube2_lj_output/test_tube2_lj.json 4664
object: 20260211/test_tube2_lj_output/test_tube2_lj_cropped.json 352
object: 20260211/test_tube2_lj_output/test_tube2_lj_cropped/ 0
object: bootstrap-5.0.2-dist.zip 1319049
object: lj_test.kv 13
object: test_tube2_lj.zip 427942747
object: uploads/ 0
object: uploads/飞书20250516-165715.mp4 3555982
directory: 01-登录-方式.jpg_output/
directory: 1760942132652_dbexport_251241124_output/
directory: 20260211/
directory: uploads/

```

## 3. 更新数据集【质量标签】


```bash
(.venv)  ~$ python examples/update_quality_tags.py check_data_process high,L2

dataset: check_data_process
quality_tags: ('high', 'L2')
```



# 数据集Meta、File

## 1.  上传本地文件到数据集

```bash
(.venv)  ~$  python examples/upload_and_manage.py check_data_process ~/Downloads/飞书20250516-165715.mp4

created meta: FileMeta(name='uploads/飞书20250516-165715.mp4', id=None, filename='飞书20250516-165715.mp4', description=None, file_type='MULTI', format='mp4', size=3555982, data_url='oss://corenetic-datahub-dev/check_data_process/uploads/飞书20250516-165715.mp4', cloud_data_url='oss://corenetic-datahub-dev/check_data_process/uploads/飞书20250516-165715.mp4', folder='/uploads/', thumbnail='oss://corenetic-datahub-dev/check_data_process/uploads/飞书20250516-165715.mp4', snapshot='oss://corenetic-datahub-dev/check_data_process/uploads/飞书20250516-165715.mp4', dataset_id=29, domain_id=1, property={'source': 'sdk-example'}, system_property={}, md5='b8d2cca9bb637ba4458fb94c81015a28', version=None, created_at=None, updated_at=None)
exists: True
OSS metadata: {}
OSS metadata: {'reviewed': 'true'}

```

## 2. 读取索引文件信息

```bash
(.venv)  ~$ python examples/file_meta_read.py check_data_process uploads/飞书20250516-165715.mp4

name: uploads/飞书20250516-165715.mp4
file_type: MULTI
folder: /uploads/
size: 3555982
property: {'reviewed': 'true'}
```

## 3. 写内容到数据集的文件(区别与本地文件)

```bash
(.venv)  ~$ python examples/file_write_content.py check_data_process --folder=/ --filename=lj_test.kv --content="this is text."

created meta: FileMeta(name='lj_test.kv', id=None, filename='lj_test.kv', description=None, file_type='MULTI', format='kv', size=13, data_url='oss://corenetic-datahub-dev/check_data_process/lj_test.kv', cloud_data_url='oss://corenetic-datahub-dev/check_data_process/lj_test.kv', folder='/', thumbnail='oss://corenetic-datahub-dev/check_data_process/lj_test.kv', snapshot='oss://corenetic-datahub-dev/check_data_process/lj_test.kv', dataset_id=29, domain_id=1, property={'source': 'sdk-example', 'kind': 'memory-write'}, system_property={}, md5='aa3f8b068561cef0f9ccc69d6c0342ab', version=None, created_at=None, updated_at=None)
exists: True
content: this is text.
```

## 4. 读取文件内容

```bash 
(.venv)  ~$ python examples/file_read_content.py check_data_process lj_test.kv --text 

path: lj_test.kv
size: 13
this is text.
```

## 5. 更新meta扩展属性(kv)、基于kv进行搜索


```bash
(.venv)  ~$ python examples/update_file_meta_property.py check_data_process lj_test.kv

after update: {'stage': 'draft', 'source': 'sdk-example', 'age': 5}
after append: {'owner': 'sdk', 'stage': 'draft', 'reviewed': True, 'source': 'sdk-example', 'age': 5}
after remove: {'owner': 'sdk', 'reviewed': True, 'source': 'sdk-example', 'age': 5}

------------search metas with filter --------------------------------
meta: lj_test.kv {'owner': 'sdk', '@type': 'com.alibaba.fastjson2.JSONObject', 'reviewed': True, 'source': 'sdk-example', 'age': 5}

```

[搜索过滤表达式语法](../README.md#meta.property支持的数据类型、搜索过滤表达式)
