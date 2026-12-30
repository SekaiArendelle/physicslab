# 通过`physicslab`使用物实网络API

## 网络传输行为

API 请求、头像下载和图片上传共用基于 `urllib3` 的传输层。它不保存登录
Cookie；认证仍由各 API 的请求头携带，连接池不保存某个 `User` 的认证信息。

* **连接复用**：按 TLS 证书验证模式隔离连接池，每个主机、每种模式最多同时
  使用 16 条连接；等待空闲连接最多 30 秒。
* **超时**：底层 GET/JSON POST 默认连接与读取超时为 30 秒，multipart 上传
  为 60 秒。这里的读取超时是等待数据的间隔，不是整个调用的总时限。
  底层 `timeout=None` 关闭连接／读取超时，但不关闭连接池等待超时。
* **重试**：底层不因连接失败、HTTP 状态或 `Retry-After` 自动重试。
  迭代器的 `max_retry` 表示首次调用之后最多重试的次数，默认 `0`；`None`
  表示不限次数，不推荐。迭代器仅重试暂时性连接／超时故障以及
  HTTP 429、500、502、503、504，并使用 0.25 秒起、最多 4 秒的指数退避。
  HTTP 400/401/403/404、证书错误和业务响应错误会直接抛出。
* **重定向**：最多跟随 3 次同源重定向；跨主机、跨端口或跨协议重定向
  均被拒绝，避免转发认证信息或上传内容。POST 在 301/302/303 后改为 GET，
  在 307/308 后保留方法和请求体。跟随重定向不等同于失败重试。
* **响应与异常**：响应完整读取并解压后返回；HTTP 错误保留状态码、响应头
  和响应体，业务 API 再解释其含义。缺失头像仍抛出 `IndexError`。
  传输异常属于 `urllib3.exceptions.HTTPError`；业务错误仍是
  `physicslab.errors.ResponseFail`，不再使用 requests 的异常类型。
* **代理与 TLS**：不会自动读取环境变量中的代理设置。普通 HTTPS 请求默认
  验证证书；头像 CDN 原有的显式关闭验证行为暂时保留，此次改动不改变
  HTTP/HTTPS 默认选择，也不代表所有端点均已升级到 HTTPS。

当前 `async_` 接口仍通过工作线程调用同一阻塞传输层，不是原生异步 HTTP
客户端。请求体和响应体在内存中处理，不提供大文件流式上传／下载。

## class User

`User`类是对一个真实的物实用户的封装

* 匿名用户登录:

```python
from physicslab import web
user = web.anonymous_login()
```

* 通过邮箱密码登录:

```python
from physicslab import web
user = web.email_login(YOUR_EMAIL, YOUR_PASSWORD)
```

* 通过`Token`, `AuthCode`登录:

```python
from physicslab import *
user = web.token_login(
    token=YOUR_TOKEN,
    auth_code=YOUR_AUTH_CODE,
)
```

* 通过《量子物理》本地的登录缓存登录(无需邮箱密码):

```python
from physicslab import web
from physicslab import quantum_physics
user = web.preference_login(quantum_physics.get_preference_path())
```

> 注: 该方式要求本机(Windows)装有《量子物理》并登录过CIVITAS账号; 若缓存的凭证已失效, 服务器会返回认证错误, 请改用邮箱密码登录。

一个`User`的对象有以下属性:

* is_binded: 该账号是否绑定了邮箱或第三方关联账号
* user_id: 用户id
* gold: 金币
* level: 等级
* device_id: 硬件指纹
* avatar_region
* decoration
* nickname: 用户昵称
* signature: 用户签名
* avatar: 当前头像的索引
* avatar_region
* decoration
* verification
~~为什么有些属性没写是什么意思呢? 因为我也不知道()~~

`User`类也提供了一些方法, 这些方法是对物实网络api的封装:
> 注: 以`async_`开头的方法为协程风格的api

详见 [API Reference - Web User](api/web_user.md)
