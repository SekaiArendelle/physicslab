# 类型检查与运行时校验

physicslab 使用 Python 3.14 的类型语法，通过 **Ruff + Pyright** 做静态检查。
这些工具是开发依赖，不会随库安装为运行时依赖。发行包包含 `py.typed`，供使用者的类型检查器读取内联注解。

## 开发命令

在仓库根目录运行：

```sh
uv sync
uv run ruff check physicslab tests
uv run ruff format --check physicslab tests
uv run pyright
```

修改代码后，只对修改过的 Python 文件执行格式化。CI 的静态检查任务与在线集成测试独立。

Pyright 检查 `physicslab/` 和 `tests/typing/`，默认使用 `basic` 模式，并将非穷尽的 `match` 报为错误。
枚举、共享类型定义、异常和 HTTP 传输模块启用了 `strict`。这不意味着整个项目已经达到严格类型覆盖：
不同接口的 JSON 字段仍需按业务逐步建模，不能将一个动态响应字典当作已完整验证的数据结构。
`tests/typing/contracts.py` 是只由静态检查器分析、不实际发起请求的类型契约示例。

## 公开导出

顶层包以及电路、元件集合、天体、电磁门面使用显式导入和静态 `__all__`。
公开名称包括领域类、元件、实验创建/加载函数及相关枚举；顶层还提供坐标类型、异常、发布和本地应用工具。
新增公开 API 时应同时更新导入、`__all__` 和导出测试，而不是从 `dir()` 自动收集名称。

这次清理不兼容历史上的意外导出：`json`、`pathlib`、`Self`、`final`、`cast` 等实现依赖，
以及内部存档构造函数和类型标签不再通过门面提供。请从标准库或实际定义模块导入需要的工具；
社区接口通过 `physicslab.web` 使用。坐标存档字符串解析函数仍可从 `physicslab.coordinate_system` 导入。
子模块可通过完整模块路径访问，但不因此成为门面的星号导出项；顶层明确导出的 `web` 除外。

## 使用标准类型语法

- 使用 `str | None`、`list[str]`、`dict[str, int]` 等内置语法。
- 使用 `type` 声明类型别名，使用 Python 3.14 支持的类型参数语法声明泛型。
- 从 `typing` 直接导入 `Literal`、`TypedDict` 等；从 `collections.abc` 导入 `Callable`、`Iterator` 等。
  不再通过私有模块 `physicslab._typing` 转发标准库类型。
- `async def` 的返回注解描述 **await 后的结果**，而不是再包一层 `Awaitable`：

```python
from physicslab.web.api import async_get_avatar


async def read_avatar(target_id: str) -> bytes:
    return await async_get_avatar(target_id, 0, "users", "full")
```

通用异步调用和重试包装器使用 `ParamSpec`，保留被包装函数的参数与结果类型，而不是丢失为无参数约束的 `Callable`。

## 有限分派与外部输入

有限选项使用 `Enum` 或 `Literal`，并通过 `match` 表达分派：

```python
from physicslab.enums import GetUserMode


def lookup_key(mode: GetUserMode) -> str:
    match mode:
        case GetUserMode.by_id:
            return "ID"
        case GetUserMode.by_name:
            return "Name"
```

不要为有限内部类型随意添加兜底分支，以免新增枚举成员时漏掉处理而静态检查仍通过。
需要显式声明不可能到达的分支时，使用标准库 `typing.assert_never`，而不是自行维护检查框架。
旧的 `errors.unreachable()` 和 `UnreachableError` 暂时保留以兼容调用者，库内部不再调用该辅助函数。

存档中的模型 ID 则是**开放的外部数据**：遇到不支持的 ID，应抛出 `InvalidSavError`，不能将其视作不可能发生的内部状态。
JSON 解码后的对象结构、凭据字段、远程实验类型等仍需运行时检查；HTTP POST 响应必须是 JSON 对象。

## 类型约束与业务约束分开

类型注解约束调用方提供的类型，不会让 Python 自动执行参数检查。
本次迁移有意移除了大量仅重复注解的 `isinstance` / `TypeError` 和类型断言：
例如参数已经是 `str`，就不再在每个函数入口重复检查它是否是字符串。

**兼容性说明：**违反公开类型注解的调用不再保证抛出原来定制的 `TypeError`，也不保证在所有副作用之前报错。
使用静态检查定位这些错误；不要依赖错误类型参数曾经触发的特定异常文本或执行顺序。

以下检查仍属于运行时职责，不能因为已经有类型注解就删除：

- 数值范围、非空要求、允许的选项、重试次数和工作线程数等业务规则；
- 存档/JSON/本地文件等外部输入的数据结构与字段检查；
- 实验类型、元件归属、连线合法性等领域约束；
- 根据合法联合类型采取不同处理的分派，以及算术/比较运算符对不支持的操作数返回 `NotImplemented`；
- Python 中 `bool` 属于 `int` 子类，但端口号和超时值不接受布尔值的额外领域规则。

不要用 `assert isinstance(...)`、大量 `cast` 或关闭诊断来代替删除的入口类型检查。
当前线程池实现没有在这次类型迁移中替换。
