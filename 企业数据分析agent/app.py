# -*- coding: utf-8 -*-
"""
企业数据分析 Agent —— Streamlit 网页界面
----------------------------------------
把阶段4/5 的 analyst_agent 包成一个网页：
  · 顶部一个输入框填问题
  · 点「开始分析」后，下面显示 Agent 的四段回答（答案/风险/机会/最终判断）
  · 另外用一个可折叠区展示 Agent 的思考与取数过程（调了哪些工具、跑了什么 SQL）

运行命令（在 sales-db 目录下）：
    streamlit run app.py
"""

import io
import contextlib

import streamlit as st

# 复用分析 Agent 的核心函数；analyze 会返回最终的四段 markdown 文本
from analyst_agent import analyze

# 页面基本设置
st.set_page_config(page_title="企业数据分析 Agent", page_icon="📊", layout="centered")

st.title("📊 企业数据分析 Agent")
st.caption("用大白话提问，Agent 会自动查询 SQLite 销售库，给出「答案 / 风险 / 机会 / 最终判断」四段分析。")

# 输入框
question = st.text_input(
    "请输入你的问题：",
    placeholder="例如：总销售额是多少？什么东西卖得好？哪个城市销售额最高？",
)

# 几个示例问题，点一下自动填入（提升体验）
st.write("示例：")
cols = st.columns(3)
examples = ["总销售额是多少", "什么东西卖得好", "哪个城市销售额最高"]
for col, ex in zip(cols, examples):
    if col.button(ex):
        question = ex

# 点击按钮、或选了示例后开始分析
if st.button("开始分析", type="primary") or (question and question in examples):
    if not question.strip():
        st.warning("请先输入一个问题。")
    else:
        with st.spinner("Agent 正在查数据库、思考中……（首次可能需要十几秒）"):
            # 把 analyze 内部的 print 过程捕获下来，放进折叠区展示
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                answer = analyze(question)
        process_log = buf.getvalue()

        # 可折叠：Agent 的思考与取数过程
        with st.expander("🔍 查看 Agent 的思考与取数过程（调用了哪些工具、跑了什么 SQL）"):
            st.code(process_log, language="text")

        # 主区：四段回答
        st.divider()
        if answer:
            st.markdown(answer)          # 四段 markdown 会自动渲染成带标题的段落
        else:
            st.error("Agent 没能给出最终回答（可能达到最大步数限制），请换个问法再试。")
