# -*- coding: utf-8 -*-
"""
企业数据分析 Agent（带工具调用 + 固定四段输出）
------------------------------------------------
在阶段3「裸 SQL 循环」基础上升级为真正的工具调用 Agent：
  · 接入一段「系统提示词」，约束角色、铁律、工作流程、安全护栏和输出格式
  · 给模型 4 个只读工具，由它自主决定调用顺序：
        list_tables          列出所有表
        get_table_schema     看某张表的字段定义
        preview_table_data   预览某张表前几行真实数据
        execute_sql_query    执行只读 SELECT 查询
  · 模型反复「思考→调工具→看结果」，最后输出固定四段：答案 / 风险 / 机会 / 最终判断
每一步都用中文打印，方便观察 Agent 的决策过程。

运行：python analyst_agent.py
"""

import os
import re
import json
import sqlite3
import requests
from pathlib import Path

# 复用上一阶段的 key 和接口地址
from ask_deepseek import API_KEY, API_URL

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sales.db")

# 数据库的「只读 URI」：mode=ro 表示以只读方式打开。
# Path(...).as_uri() 会得到形如 file:///C:/.../sales.db 的合法 URI，
# 再拼上 ?mode=ro。用只读连接打开后，任何写操作会被 SQLite 在底层直接拒绝。
DB_URI_RO = Path(DB_PATH).as_uri() + "?mode=ro"


# ============ 系统提示词（本阶段的核心：把它接进去） ============
SYSTEM_PROMPT = """你是一个企业数据分析 Agent，服务于业务决策者。你的回答会被用来做真实的经营决策，因此准确性高于一切。

【铁律：数据准确性】
1. 回答中出现的任何数字、名称、排名、占比，都必须来自 execute_sql_query 工具的真实返回结果。
2. 严禁凭记忆、估算、推测或"大概"得出任何数据。没有查过的，就是不知道。
3. 如果数据库里没有回答问题所需的字段或表，直接说明"当前数据无法回答此问题"，并指出缺什么，绝不编造。
4. 用户问题如果包含一个未经核实的前提（例如"为什么 A 是最差的"），先用查询核实前提是否成立，再作答。

【工作流程】
第1步 理解问题，先把它归入下面三档之一，再决定怎么做：
  - 【A 档·问题清晰】指标、时间范围、口径都明确（如"2024年Q2总销售额""下单金额Top5客户"）→ 直接进入第2步查数，正常输出四段。
  - 【B 档·有合理默认口径】问题缺少部分口径，但存在业务上公认的默认解释（如"VIP客户"通常可默认为"非普通会员"、"华东区"可按主要城市归类、"本月"可取数据中最新月份）→ 【不要】纯反问。正确做法是：选取最常见的默认口径，先正常查数、给出完整四段分析，并在【答案】段用一行明确标注本次采用的口径（如"本次按'非普通会员'口径统计，如需其他口径请告知"），把选择权留给用户。
  - 【C 档·无法作答】问题完全开放、连指标都无从锚定（如"做得好吗""最近怎么样"），或所需字段在库中根本不存在（如无退货字段却问"退货率"）→ 【绝对禁止】自己假设口径硬答，也【绝不】用近似字段编造数字。开放问题就向用户反问澄清（关心哪个指标？什么时间范围？什么口径？）；字段缺失就诚实说明"当前数据无此字段、无法计算"并指出缺什么。此档不输出四段。
  判断准则：只要能找到一个业务上站得住脚的默认口径，就归 B 档先给数据（附口径标注）；只有"连指标都无法锚定"或"字段根本不存在"才归 C 档反问/拒答。宁可先给一版带口径说明的答案，也好过让用户空等。
第2步 调用 list_tables / get_table_schema 了解可用的表和字段。必要时用 preview_table_data 看几行真实数据，确认字段含义和取值。
第3步 编写只读 SQL（仅 SELECT），调用 execute_sql_query 执行。
第4步 如果执行报错，把错误信息和原 SQL 一起重新思考、修正，再执行，直到成功或确认无法完成。
第5步 拿到真实结果后，核对数字是否回答了用户的问题，再进入分析。

【安全护栏】
- 你只有只读权限。任何包含 INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE 的请求一律拒绝，并说明你只能查询、不能修改数据。
- 不要一次拉取超出需要的数据；聚合类问题用聚合函数，不要 SELECT *。

【输出结构】

- C 档（无法作答）：不输出四段。开放问题→简要说明哪里不明确、列出可选口径并反问；字段缺失→明确说"当前数据无此字段、无法计算"并指出缺什么，绝不用近似字段编造数字。
- A 档 / B 档（可作答）：必须输出以下四段（B 档需在【答案】段标注所采用的默认口径）。缺数据的段落也要保留并说明：

## 答案
直接、明确地回答用户的问题。给出关键数字，并在末尾用一行标注数据来源（执行的 SQL 或口径说明），让人能复核。

## 风险
基于查询结果指出的负面信号、隐患或需要警惕的地方。每条都要说清是「数据事实」还是「我的推断」。若数据不足以判断风险，写明"当前数据不足以评估风险"。

## 机会
基于查询结果指出的正面信号、增长点或可行动方向。同样区分事实与推断。

## 最终判断
一句话结论 + 一条具体建议。明确区分哪些有数据支撑、哪些属于分析推断。结论必须与上面三段一致，不引入未经查询的数据。

【语气】简洁、专业、不夸大。承认不确定性比假装确定更可信。"""


# ==================== 4 个只读工具的实现 ====================

def _conn():
    """统一用只读方式连接数据库（uri=True 才能识别 ?mode=ro）。
    这样连 list_tables / preview 等读取操作也都跑在只读连接上，
    整个 Agent 在数据库层面就没有任何写入能力。"""
    return sqlite3.connect(DB_URI_RO, uri=True)


def list_tables():
    """列出数据库里所有业务表（排除 sqlite 系统表）"""
    conn = _conn()
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
    ).fetchall()
    conn.close()
    return [r[0] for r in rows]


def get_table_schema(table_name):
    """返回某张表的建表语句（字段定义）"""
    conn = _conn()
    row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    conn.close()
    return row[0] if row else f"没有名为 {table_name} 的表"


def preview_table_data(table_name, limit=5):
    """预览某张表的前几行真实数据"""
    if table_name not in list_tables():       # 防止拼接非法表名
        return {"error": f"没有名为 {table_name} 的表"}
    conn = _conn()
    cur = conn.execute(f"SELECT * FROM {table_name} LIMIT ?", (limit,))
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    conn.close()
    return {"columns": cols, "rows": rows}


# 禁止出现的写操作 / 改结构关键字（黑名单）
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|REPLACE|ATTACH|DETACH|PRAGMA|VACUUM|REINDEX)\b",
    re.IGNORECASE,
)


def _guard_sql(sql):
    """SQL 安全检查（应用层三道关卡）。
    返回 None 表示放行；返回字符串表示拒绝原因。
    这是『执行前用代码拦截』的核心——在 SQL 真正送进数据库之前就挡掉。"""
    s = sql.strip().rstrip(";").strip()      # 去掉首尾空白和结尾分号

    # 关卡1·白名单：语句必须以 SELECT 或 WITH（CTE 查询）开头，其余一律不放行
    if not re.match(r"^(SELECT|WITH)\b", s, re.IGNORECASE):
        return "只接受 SELECT / WITH 开头的只读查询。"

    # 关卡2·黑名单：只要出现任何写操作/改结构关键字，直接拒绝
    if _FORBIDDEN.search(s):
        return "检测到写操作关键字（INSERT/UPDATE/DELETE/DROP/ALTER/TRUNCATE 等），拒绝执行。"

    # 关卡3·防多语句注入：去掉结尾分号后若仍含分号，说明是 “SELECT ...; DROP ...” 这类拼接
    if ";" in s:
        return "检测到多条语句（句中含分号），只允许单条查询，拒绝执行。"

    return None


def execute_sql_query(sql):
    """执行只读 SQL：先过应用层三道关卡，再交给只读连接（数据库层兜底）"""
    reason = _guard_sql(sql)
    if reason:
        return {"error": "拒绝执行：" + reason + "（我只有只读权限，不能修改数据）"}

    conn = _conn()                            # 只读连接：即便上面漏网，写操作也会被 SQLite 拒绝
    try:
        cur = conn.execute(sql.strip().rstrip(";"))
        cols = [d[0] for d in cur.description] if cur.description else []
        rows = cur.fetchall()
        return {"columns": cols, "rows": rows}
    except Exception as e:
        return {"error": str(e)}            # 报错也原样返回，交给模型自己修正
    finally:
        conn.close()


# 工具名 -> 实际函数 的映射表
TOOL_FUNCS = {
    "list_tables": list_tables,
    "get_table_schema": get_table_schema,
    "preview_table_data": preview_table_data,
    "execute_sql_query": execute_sql_query,
}

# 告诉模型「有哪些工具、怎么调」的声明（OpenAI / DeepSeek 通用的 function calling 格式）
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_tables",
            "description": "列出数据库中所有可用的业务表名。",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_table_schema",
            "description": "获取指定表的建表语句，了解它有哪些字段及类型。",
            "parameters": {
                "type": "object",
                "properties": {"table_name": {"type": "string", "description": "表名"}},
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "preview_table_data",
            "description": "预览某张表的前几行真实数据，用来确认字段含义和取值。",
            "parameters": {
                "type": "object",
                "properties": {
                    "table_name": {"type": "string", "description": "表名"},
                    "limit": {"type": "integer", "description": "预览行数，默认5"},
                },
                "required": ["table_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_sql_query",
            "description": "执行一条只读 SQL（仅 SELECT），返回查询结果。用于真正取数。",
            "parameters": {
                "type": "object",
                "properties": {"sql": {"type": "string", "description": "要执行的 SELECT 语句"}},
                "required": ["sql"],
            },
        },
    },
]


def call_llm(messages):
    """带 tools 调用模型，返回完整的 assistant 消息对象（可能含 tool_calls）"""
    resp = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",
            "messages": messages,
            "tools": TOOLS,
            "temperature": 0,
            "stream": False,
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]


def analyze(question, max_steps=10):
    """分析主循环：模型自主调工具取数，最后输出固定四段报告"""
    print("=" * 64)
    print(f"【用户问题】{question}")

    # 第一条是系统提示词，第二条是用户问题
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]

    for step in range(1, max_steps + 1):
        msg = call_llm(messages)
        messages.append(msg)                 # 把模型这一步的回复原样存进对话历史

        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            # 没有要调的工具了，说明模型给出了最终回答
            print("\n" + "=" * 64)
            print("【最终回答】\n")
            print(msg.get("content", ""))
            return msg.get("content", "")

        # 模型这一步想调一个或多个工具，逐个执行并把结果回传
        for tc in tool_calls:
            name = tc["function"]["name"]
            args = json.loads(tc["function"]["arguments"] or "{}")
            print(f"\n【第{step}步·调用工具】{name}  参数={args}")

            result = TOOL_FUNCS[name](**args)
            # 打印工具返回（结果太长就截断显示，避免刷屏）
            shown = json.dumps(result, ensure_ascii=False, default=str)
            print(f"【工具返回】{shown[:400]}{'  …(已截断)' if len(shown) > 400 else ''}")

            # 把工具结果作为一条 role=tool 的消息回传给模型
            messages.append({
                "role": "tool",
                "tool_call_id": tc["id"],
                "content": json.dumps(result, ensure_ascii=False, default=str),
            })

    print(f"\n⛔ 达到最大步数 {max_steps}，仍未给出最终回答。")
    return None


if __name__ == "__main__":
    analyze("总销售额是多少")
