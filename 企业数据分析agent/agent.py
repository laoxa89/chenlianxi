# -*- coding: utf-8 -*-
"""
核心 Agent 循环：自然语言 -> SQL -> 执行 -> 出错自动修正重试
-----------------------------------------------------------
输入一句中文问题，函数会：
  1. 读取数据库的表结构（schema）
  2. 把「表结构 + 问题」交给大模型，让它生成 SQL
  3. 执行这条 SQL
  4. 如果执行报错，把错误信息发回给模型让它修正，再重试
  5. 直到成功（或达到最大重试次数）
每一步都用中文打印出来，方便观察整个过程。

运行：python agent.py
"""

import os
import re
import sqlite3
import requests

# 复用上一阶段脚本里的 key 和接口地址，避免重复填写
from ask_deepseek import API_KEY, API_URL

# 数据库文件路径（与本脚本同目录）
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sales.db")


def get_schema(conn):
    """读取数据库里所有表的建表语句（CREATE TABLE ...），拼成一段文本给模型看"""
    rows = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND sql IS NOT NULL"
    ).fetchall()
    return "\n\n".join(r[0] for r in rows)


def call_llm(messages):
    """把一段对话发给 DeepSeek，返回它回复的纯文本"""
    resp = requests.post(
        API_URL,
        headers={
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "model": "deepseek-chat",
            "messages": messages,
            "stream": False,
            "temperature": 0,          # 温度设 0，让 SQL 生成更稳定、可复现
        },
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def clean_sql(text):
    """模型有时会用 ```sql ... ``` 包裹，这里把围栏和多余空白去掉，只留纯 SQL"""
    text = text.strip()
    # 去掉 ```sql 或 ``` 开头、``` 结尾的代码围栏
    text = re.sub(r"^```(?:sql)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    return text


def ask_database(question, max_retries=3):
    """核心函数：把中文问题变成 SQL 并执行，出错自动让模型修正重试"""
    print("=" * 60)
    print(f"【问题】{question}")

    conn = sqlite3.connect(DB_PATH)

    # 第 1 步：读取表结构
    schema = get_schema(conn)
    print("\n【第1步·读取表结构】数据库里有这些表：")
    print(schema)

    # 准备给模型的对话：system 设定规则，user 给出表结构和问题
    messages = [
        {
            "role": "system",
            "content": (
                "你是一个 SQLite 专家。根据给出的表结构，把用户的中文问题转换成"
                "一条可直接执行的 SQLite 查询语句。只输出 SQL 本身，不要任何解释、"
                "不要 markdown 代码块。"
            ),
        },
        {
            "role": "user",
            "content": f"表结构如下：\n{schema}\n\n问题：{question}",
        },
    ]

    # 第 2 步起：生成 SQL -> 执行 -> 出错则修正重试
    for attempt in range(1, max_retries + 1):
        print(f"\n【第2步·第{attempt}次让模型生成SQL】")
        raw = call_llm(messages)
        sql = clean_sql(raw)
        print(f"模型给出的 SQL：\n{sql}")

        print(f"\n【第3步·执行SQL（第{attempt}次尝试）】")
        try:
            cur = conn.execute(sql)
            result = cur.fetchall()
            print("✅ 执行成功！查询结果：")
            for row in result:
                print("   ", row)
            conn.close()
            return result
        except Exception as e:
            error_msg = str(e)
            print(f"❌ 执行报错：{error_msg}")

            # 把出错的 SQL 和错误信息发回给模型，请它修正
            messages.append({"role": "assistant", "content": sql})
            messages.append({
                "role": "user",
                "content": (
                    f"上面这条 SQL 执行时报错了，错误信息是：{error_msg}。"
                    f"请修正后重新只输出一条正确的 SQL。"
                ),
            })
            print("   已把错误发回给模型，准备让它修正后重试……")

    conn.close()
    print(f"\n⛔ 重试 {max_retries} 次仍未成功，放弃。")
    return None


if __name__ == "__main__":
    ask_database("总销售额是多少")
