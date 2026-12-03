# 项目约定

## Python 函数注释

以 `src/shandong_renshe/models/envelope.py` 中 `build_req_id` 的文档字符串为参考。首行用中文说明函数用途，空一行后按函数签名顺序为每个参数写 `:param 参数名: 说明`。参数有来源、格式或取值范围要求时，在对应说明中写清楚。有返回值时，用 `:return: 说明` 描述返回值及其格式。

全局常量或共享状态使用一行简短中文注释说明用途、单位或取值含义。

## 报文模型与字段校验

- 字段声明参考 `models/envelope.py` 的 `RequestHeader`，复用 `models/esb.py` 的 `EsbModel`。成员名保留协议拼写。JSON 输入支持成员名及下划线别名，默认输出使用成员名，拒绝多余字段。
- 必填字段使用 `Field(..., description="中文说明")`。可选字段使用可空类型并显式给出默认值，例如 `signature: str | None = Field(default=None, pattern=r"^[0-9a-fA-F]{64}$", description="报文的 SM3 十六进制摘要")`。省略和显式传入 null 均应通过，默认 JSON 输出保留该字段为 null。
- 按接口原文核对字段名、必填性、长度、格式及代码表。区分定长和最大长度；文档与示例冲突时记录待确认项。代码表复用 `models/enums.py`，保留协议规定的大小写。字段的中文 description 写明业务含义，必要时说明来源或格式。
- 平台请求头和响应头复用 `models/envelope.py`；各接口业务体放在 `models/business.py`。验证时覆盖两种命名输入、必填项缺失、可选项省略及 null、长度边界和默认 JSON 输出。
- `150-0254` 请求体先对照山东卡商 V0.2 的公共入参表、接口入参表和示例，核对 `ssds`、`xtlb`、`jbr`、`ksbh`、`hsmin`、`serviceCode`、`credential`。按当前基线校验后原样透传卡商提交的完整 `hsmin`；保留大小写、前导零和分隔符。凭证字段设置 `repr=False`，日志中禁止输出凭证和密钥。恒宝 `api_key` 的映射及 HSM 索引仍待对方确认。

## docs/ 目录结构

`docs/` 是山东人社卡商对接的技术资料库。目录规则如下：

```
docs/
├── *.docx              ← 原始 Word 文档（只读参考，勿改动）
├── md/                 ← 由 docx 读取转换生成的 Markdown 文档
├── images/             ← 所有图片（扁平化存放，不分子目录）
└── assets/             ← 从 docx 提取的嵌入资源（jar / java / vsdx / 嵌套 docx）
```

**目录约定：**

1. **`docs/` 根目录**：只放原始 `.docx` 文件。
2. **`docs/md/`**：只放"读取 docx 后生成的" `.md` 文档，文件名与原 docx 同名（仅后缀改为 `.md`）。
3. **`docs/images/`**：所有图片扁平化存放，文件名用 `<文档编号>-<原文件名>` 前缀避免重名（如 `1-image1.png`、`2-image1.png`）。
4. **`docs/assets/`**：存放从 docx 里 OLE 嵌入提取的资源文件（demo 源码 `.java`、依赖 `.jar`、流程图 `.vsdx`、嵌套 `.docx` 等）。

**路径引用约定：**

- `md/` 内的文档引用图片用相对路径 `../images/xxx.png`，引用资源用 `../assets/xxx`。
- 全部使用相对路径，保证整个 `docs/` 文件夹复制或打包后，图片和资源仍能正常打开。

**当前 docs/ 内容清单：**

| 路径 | 说明 |
|---|---|
| `docs/*.docx`（7 个） | 卡商对接原始文档：1-数据交换技术规范、2-硬加密接入说明、3-加密机方案、4-外部系统调用接口说明，及安全网关配置、安徽省接口标准、山东一体化接口文档等 |
| `docs/md/*.md`（6 个） | 上述 docx 转换生成的 Markdown（含 4-完整版 与 安徽农业中转服务） |
| `docs/images/`（11 张 png） | docx 中提取的截图 |
| `docs/assets/`（6 个） | NetSignTest.java、WbFwdyDemo.java、netsignapi.jar、IJCAJCE-...JDK6.jar、接口调用流程图.vsdx、测试 demo docx |

> 注意：文档 3、4 的 docx 内嵌了 OLE 对象，光看正文会漏掉 demo 源码和依赖包，这些已提取到 `docs/assets/`，阅读时应一并参考。
